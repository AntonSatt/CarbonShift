"""Cost estimation for cloud resources.

Uses static pricing data as a baseline. Live pricing APIs (Phase 2.2+)
will override these when available.
"""

from __future__ import annotations

from carbonshift.core.data.coefficients import HOURS_PER_MONTH
from carbonshift.core.data.pricing import (
    AWS_CLOUDFRONT_PER_GB,
    AWS_DATA_TRANSFER_PER_GB,
    AWS_DYNAMODB_RCU_HOUR,
    AWS_DYNAMODB_STORAGE_GB_MONTH,
    AWS_DYNAMODB_WCU_HOUR,
    AWS_FARGATE_GB_HOUR,
    AWS_FARGATE_VCPU_HOUR,
    AWS_LAMBDA_PER_GB_SECOND,
    AWS_LAMBDA_PER_REQUEST,
    AWS_NAT_GATEWAY_HOURLY,
    AWS_NAT_GATEWAY_PER_GB,
    AWS_ONDEMAND_HOURLY,
    AWS_REGION_MULTIPLIER,
    AWS_STORAGE_PRICING,
)
from carbonshift.core.models import (
    CloudProvider,
    CostEstimate,
    ResourceSpec,
    ResourceType,
)


def estimate_cost(spec: ResourceSpec) -> CostEstimate:
    """Estimate monthly cost for a resource.

    Currently supports AWS only with static pricing.
    Returns a CostEstimate with monthly_usd=0 for unsupported providers.
    """
    if spec.provider != CloudProvider.AWS:
        return CostEstimate(resource_name=spec.name, monthly_usd=0.0, source="unsupported")

    monthly_usd = _estimate_aws_cost(spec)
    return CostEstimate(
        resource_name=spec.name,
        monthly_usd=round(monthly_usd, 2),
        source="static",
    )


def _estimate_aws_cost(spec: ResourceSpec) -> float:
    """Estimate monthly AWS cost based on resource type."""
    multiplier = AWS_REGION_MULTIPLIER.get(spec.region, 1.10)

    if spec.resource_type == ResourceType.COMPUTE:
        return _compute_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.STORAGE:
        return _storage_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.DATABASE:
        return _database_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.SERVERLESS:
        return _serverless_cost(spec)
    elif spec.resource_type == ResourceType.NETWORKING:
        return _networking_cost(spec, multiplier)
    return 0.0


def _compute_cost(spec: ResourceSpec, multiplier: float) -> float:
    """Cost for EC2, ECS Fargate, EKS nodes."""
    if spec.terraform_type == "aws_ecs_service":
        # Fargate pricing: per vCPU-hour + per GB-hour
        vcpu_cost = spec.vcpus * AWS_FARGATE_VCPU_HOUR * HOURS_PER_MONTH
        mem_cost = spec.memory_gb * AWS_FARGATE_GB_HOUR * HOURS_PER_MONTH
        return (vcpu_cost + mem_cost) * multiplier

    # EC2 or EKS nodes — use instance type pricing
    if spec.instance_type and spec.instance_type in AWS_ONDEMAND_HOURLY:
        hourly = AWS_ONDEMAND_HOURLY[spec.instance_type]
        # EKS node groups: multiply by node count (vcpus / per-node vcpus)
        if spec.terraform_type == "aws_eks_node_group":
            from carbonshift.core.data.instance_types import AWS_INSTANCE_TYPES

            node_spec = AWS_INSTANCE_TYPES.get(spec.instance_type)
            node_count = spec.vcpus // node_spec.vcpus if node_spec and node_spec.vcpus else 1
            return hourly * HOURS_PER_MONTH * node_count * multiplier
        return hourly * HOURS_PER_MONTH * multiplier

    # Fallback: rough estimate from vCPU count
    return spec.vcpus * 0.05 * HOURS_PER_MONTH * multiplier


def _storage_cost(spec: ResourceSpec, multiplier: float) -> float:
    """Cost for EBS, S3, EFS."""
    if spec.terraform_type == "aws_s3_bucket":
        rate = AWS_STORAGE_PRICING["s3-standard"]
    elif spec.terraform_type == "aws_efs_file_system":
        rate = AWS_STORAGE_PRICING["efs-standard"]
    elif spec.terraform_type == "aws_ebs_volume":
        rate = AWS_STORAGE_PRICING.get("gp3", 0.08)
    else:
        rate = AWS_STORAGE_PRICING.get("gp3", 0.08)
    return spec.storage_gb * rate * multiplier


def _database_cost(spec: ResourceSpec, multiplier: float) -> float:
    """Cost for RDS, DynamoDB, ElastiCache."""
    if spec.terraform_type == "aws_dynamodb_table":
        # Provisioned mode: WCU + RCU hourly + storage
        # We stored vcpus = (rcu+wcu)//1000, so reverse-estimate
        per_unit_hour = AWS_DYNAMODB_WCU_HOUR + AWS_DYNAMODB_RCU_HOUR
        cap_cost = (spec.vcpus * 1000) * per_unit_hour * HOURS_PER_MONTH / 2
        storage_cost = spec.storage_gb * AWS_DYNAMODB_STORAGE_GB_MONTH
        return (cap_cost + storage_cost) * multiplier

    is_elasticache = (
        spec.terraform_type == "aws_elasticache_cluster"
        and spec.instance_type
        and spec.instance_type in AWS_ONDEMAND_HOURLY
    )
    if is_elasticache:
        hourly = AWS_ONDEMAND_HOURLY[spec.instance_type]  # type: ignore[index]
        from carbonshift.core.data.instance_types import AWS_INSTANCE_TYPES

        node_spec = AWS_INSTANCE_TYPES.get(spec.instance_type)  # type: ignore[arg-type]
        node_count = spec.vcpus // node_spec.vcpus if node_spec and node_spec.vcpus else 1
        return hourly * HOURS_PER_MONTH * node_count * multiplier

    # RDS — uses db.* types, map to EC2 pricing (roughly similar)
    if spec.instance_type:
        ec2_type = spec.instance_type.removeprefix("db.")
        hourly = AWS_ONDEMAND_HOURLY.get(ec2_type, 0.0)
        if hourly > 0:
            # RDS is typically ~1.3-1.5x EC2 pricing
            instance_cost = hourly * 1.4 * HOURS_PER_MONTH * multiplier
            storage_cost = spec.storage_gb * AWS_STORAGE_PRICING.get("gp2", 0.10) * multiplier
            return instance_cost + storage_cost

    return 0.0


def _serverless_cost(spec: ResourceSpec) -> float:
    """Cost for Lambda."""
    if spec.lambda_invocations_per_month <= 0:
        return 0.0

    request_cost = spec.lambda_invocations_per_month * AWS_LAMBDA_PER_REQUEST
    gb_seconds = (
        (spec.lambda_memory_mb / 1024.0)
        * (spec.lambda_avg_duration_ms / 1000.0)
        * spec.lambda_invocations_per_month
    )
    compute_cost = gb_seconds * AWS_LAMBDA_PER_GB_SECOND
    return request_cost + compute_cost


def _networking_cost(spec: ResourceSpec, multiplier: float) -> float:
    """Cost for LB, NAT, CloudFront."""
    if spec.terraform_type == "aws_nat_gateway":
        fixed = AWS_NAT_GATEWAY_HOURLY * HOURS_PER_MONTH
        transfer = spec.monthly_data_transfer_gb * AWS_NAT_GATEWAY_PER_GB
        return (fixed + transfer) * multiplier

    if spec.terraform_type == "aws_cloudfront_distribution":
        return spec.monthly_data_transfer_gb * AWS_CLOUDFRONT_PER_GB

    # Load balancers: fixed hourly + data transfer
    fixed = 0.0225 * HOURS_PER_MONTH  # ALB base hourly
    transfer = spec.monthly_data_transfer_gb * AWS_DATA_TRANSFER_PER_GB
    return (fixed + transfer) * multiplier
