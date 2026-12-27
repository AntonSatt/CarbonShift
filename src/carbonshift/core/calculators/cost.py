"""Cost estimation for cloud resources.

Uses static pricing data as a baseline. Live pricing APIs
will override these when available.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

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
    AZURE_CDN_PER_GB,
    AZURE_CONTAINER_GB_SECOND,
    AZURE_CONTAINER_VCPU_SECOND,
    AZURE_COSMOS_RU_HOUR,
    AZURE_COSMOS_STORAGE_GB_MONTH,
    AZURE_FUNCTIONS_PER_EXECUTION,
    AZURE_FUNCTIONS_PER_GB_SECOND,
    AZURE_LB_HOURLY,
    AZURE_LB_PER_GB,
    AZURE_NAT_GATEWAY_HOURLY,
    AZURE_NAT_PER_GB,
    AZURE_ONDEMAND_HOURLY,
    AZURE_REDIS_PER_GB_HOUR,
    AZURE_REGION_MULTIPLIER,
    AZURE_STORAGE_PRICING,
    GCP_BIGTABLE_NODE_HOUR,
    GCP_BIGTABLE_STORAGE_GB_MONTH,
    GCP_CDN_PER_GB,
    GCP_FORWARDING_RULE_HOURLY,
    GCP_FUNCTIONS_PER_GB_SECOND,
    GCP_FUNCTIONS_PER_INVOCATION,
    GCP_LB_PER_GB,
    GCP_NAT_GATEWAY_HOURLY,
    GCP_NAT_PER_GB,
    GCP_ONDEMAND_HOURLY,
    GCP_REDIS_PER_GB_HOUR,
    GCP_REGION_MULTIPLIER,
    GCP_SPANNER_NODE_HOUR,
    GCP_STORAGE_PRICING,
)
from carbonshift.core.models import (
    CloudProvider,
    CostEstimate,
    ResourceSpec,
    ResourceType,
)

if TYPE_CHECKING:
    from carbonshift.core.clients.pricing import PricingClient


def estimate_cost(
    spec: ResourceSpec,
    pricing_client: PricingClient | None = None,
) -> CostEstimate:
    """Estimate monthly cost for a resource.

    When a ``pricing_client`` is provided, live pricing is attempted first.
    Falls back to static pricing on failure or when no client is given.
    """
    # Try live pricing first
    if pricing_client is not None and spec.instance_type:
        live = _try_live_pricing(spec, pricing_client)
        if live is not None:
            return live

    if spec.provider == CloudProvider.AWS:
        monthly_usd = _estimate_aws_cost(spec)
    elif spec.provider == CloudProvider.GCP:
        monthly_usd = _estimate_gcp_cost(spec)
    elif spec.provider == CloudProvider.AZURE:
        monthly_usd = _estimate_azure_cost(spec)
    else:
        return CostEstimate(resource_name=spec.name, monthly_usd=0.0, source="unsupported")

    return CostEstimate(
        resource_name=spec.name,
        monthly_usd=round(monthly_usd * spec.count * spec.hours_per_month / HOURS_PER_MONTH, 2),
        source="static",
    )


def _try_live_pricing(
    spec: ResourceSpec,
    pricing_client: PricingClient,
) -> CostEstimate | None:
    """Attempt live pricing lookup. Returns None on failure."""
    try:
        result = pricing_client.get_compute_hourly(
            spec.provider.value,
            spec.region,
            spec.instance_type,  # type: ignore[arg-type]
        )
        if result.source == "live" and result.hourly_usd > 0:
            monthly_usd = result.hourly_usd * spec.hours_per_month * spec.count
            return CostEstimate(
                resource_name=spec.name,
                monthly_usd=round(monthly_usd, 2),
                source="live",
            )
    except Exception:
        pass
    return None


# ===========================================================================
# AWS cost estimation
# ===========================================================================


def _estimate_aws_cost(spec: ResourceSpec) -> float:
    """Estimate monthly AWS cost based on resource type."""
    multiplier = AWS_REGION_MULTIPLIER.get(spec.region, 1.10)

    if spec.resource_type == ResourceType.COMPUTE:
        return _aws_compute_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.STORAGE:
        return _aws_storage_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.DATABASE:
        return _aws_database_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.SERVERLESS:
        return _aws_serverless_cost(spec)
    elif spec.resource_type == ResourceType.NETWORKING:
        return _aws_networking_cost(spec, multiplier)
    return 0.0


def _aws_compute_cost(spec: ResourceSpec, multiplier: float) -> float:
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


def _aws_storage_cost(spec: ResourceSpec, multiplier: float) -> float:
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


def _aws_database_cost(spec: ResourceSpec, multiplier: float) -> float:
    """Cost for RDS, DynamoDB, ElastiCache."""
    if spec.terraform_type == "aws_dynamodb_table":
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


def _aws_serverless_cost(spec: ResourceSpec) -> float:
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


def _aws_networking_cost(spec: ResourceSpec, multiplier: float) -> float:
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


# ===========================================================================
# GCP cost estimation
# ===========================================================================


def _estimate_gcp_cost(spec: ResourceSpec) -> float:
    """Estimate monthly GCP cost based on resource type."""
    multiplier = GCP_REGION_MULTIPLIER.get(spec.region, 1.10)

    if spec.resource_type == ResourceType.COMPUTE:
        return _gcp_compute_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.STORAGE:
        return _gcp_storage_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.DATABASE:
        return _gcp_database_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.SERVERLESS:
        return _gcp_serverless_cost(spec)
    elif spec.resource_type == ResourceType.NETWORKING:
        return _gcp_networking_cost(spec, multiplier)
    return 0.0


def _gcp_compute_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "google_cloud_run_v2_service":
        # Cloud Run: per-second billing for vCPU + memory
        from carbonshift.core.data.pricing import (
            GCP_CLOUD_RUN_GB_SECOND,
            GCP_CLOUD_RUN_VCPU_SECOND,
        )

        seconds_per_month = HOURS_PER_MONTH * 3600
        vcpu_cost = spec.vcpus * GCP_CLOUD_RUN_VCPU_SECOND * seconds_per_month
        mem_cost = spec.memory_gb * GCP_CLOUD_RUN_GB_SECOND * seconds_per_month
        return (vcpu_cost + mem_cost) * multiplier

    # Compute Engine or GKE nodes
    if spec.instance_type and spec.instance_type in GCP_ONDEMAND_HOURLY:
        hourly = GCP_ONDEMAND_HOURLY[spec.instance_type]
        if spec.terraform_type == "google_container_node_pool":
            from carbonshift.core.data.instance_types import GCP_INSTANCE_TYPES

            node_spec = GCP_INSTANCE_TYPES.get(spec.instance_type)
            node_count = spec.vcpus // node_spec.vcpus if node_spec and node_spec.vcpus else 1
            return hourly * HOURS_PER_MONTH * node_count * multiplier
        return hourly * HOURS_PER_MONTH * multiplier

    return spec.vcpus * 0.05 * HOURS_PER_MONTH * multiplier


def _gcp_storage_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "google_storage_bucket":
        rate = GCP_STORAGE_PRICING["gcs-standard"]
    elif spec.terraform_type == "google_filestore_instance":
        rate = GCP_STORAGE_PRICING["filestore-basic"]
    elif spec.terraform_type == "google_compute_disk":
        rate = GCP_STORAGE_PRICING.get("pd-balanced", 0.10)
    else:
        rate = GCP_STORAGE_PRICING.get("pd-balanced", 0.10)
    return spec.storage_gb * rate * multiplier


def _gcp_database_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "google_spanner_instance":
        nodes = max(1, spec.vcpus // 2)
        return nodes * GCP_SPANNER_NODE_HOUR * HOURS_PER_MONTH * multiplier

    if spec.terraform_type == "google_redis_instance":
        return spec.memory_gb * GCP_REDIS_PER_GB_HOUR * HOURS_PER_MONTH * multiplier

    if spec.terraform_type == "google_bigtable_instance":
        nodes = max(1, spec.vcpus // 2)
        node_cost = nodes * GCP_BIGTABLE_NODE_HOUR * HOURS_PER_MONTH
        storage_cost = spec.storage_gb * GCP_BIGTABLE_STORAGE_GB_MONTH
        return (node_cost + storage_cost) * multiplier

    # Cloud SQL
    if spec.instance_type and spec.instance_type in GCP_ONDEMAND_HOURLY:
        hourly = GCP_ONDEMAND_HOURLY[spec.instance_type]
        instance_cost = hourly * HOURS_PER_MONTH * multiplier
        storage_cost = spec.storage_gb * GCP_STORAGE_PRICING.get("pd-ssd", 0.17) * multiplier
        return instance_cost + storage_cost

    # Fallback for Cloud SQL custom tiers
    instance_cost = spec.vcpus * 0.05 * HOURS_PER_MONTH * multiplier
    storage_cost = spec.storage_gb * GCP_STORAGE_PRICING.get("pd-ssd", 0.17) * multiplier
    return instance_cost + storage_cost


def _gcp_serverless_cost(spec: ResourceSpec) -> float:
    if spec.lambda_invocations_per_month <= 0:
        return 0.0
    request_cost = spec.lambda_invocations_per_month * GCP_FUNCTIONS_PER_INVOCATION
    gb_seconds = (
        (spec.lambda_memory_mb / 1024.0)
        * (spec.lambda_avg_duration_ms / 1000.0)
        * spec.lambda_invocations_per_month
    )
    compute_cost = gb_seconds * GCP_FUNCTIONS_PER_GB_SECOND
    return request_cost + compute_cost


def _gcp_networking_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "google_compute_router_nat":
        fixed = GCP_NAT_GATEWAY_HOURLY * HOURS_PER_MONTH
        transfer = spec.monthly_data_transfer_gb * GCP_NAT_PER_GB
        return (fixed + transfer) * multiplier

    if spec.terraform_type == "google_compute_global_forwarding_rule":
        return spec.monthly_data_transfer_gb * GCP_CDN_PER_GB

    # Forwarding rules (load balancers)
    fixed = GCP_FORWARDING_RULE_HOURLY * HOURS_PER_MONTH
    transfer = spec.monthly_data_transfer_gb * GCP_LB_PER_GB
    return (fixed + transfer) * multiplier


# ===========================================================================
# Azure cost estimation
# ===========================================================================


def _estimate_azure_cost(spec: ResourceSpec) -> float:
    """Estimate monthly Azure cost based on resource type."""
    multiplier = AZURE_REGION_MULTIPLIER.get(spec.region, 1.10)

    if spec.resource_type == ResourceType.COMPUTE:
        return _azure_compute_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.STORAGE:
        return _azure_storage_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.DATABASE:
        return _azure_database_cost(spec, multiplier)
    elif spec.resource_type == ResourceType.SERVERLESS:
        return _azure_serverless_cost(spec)
    elif spec.resource_type == ResourceType.NETWORKING:
        return _azure_networking_cost(spec, multiplier)
    return 0.0


def _azure_compute_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "azurerm_container_group":
        seconds_per_month = HOURS_PER_MONTH * 3600
        vcpu_cost = spec.vcpus * AZURE_CONTAINER_VCPU_SECOND * seconds_per_month
        mem_cost = spec.memory_gb * AZURE_CONTAINER_GB_SECOND * seconds_per_month
        return (vcpu_cost + mem_cost) * multiplier

    # VMs or AKS nodes
    if spec.instance_type and spec.instance_type in AZURE_ONDEMAND_HOURLY:
        hourly = AZURE_ONDEMAND_HOURLY[spec.instance_type]
        if spec.terraform_type == "azurerm_kubernetes_cluster":
            from carbonshift.core.data.instance_types import AZURE_INSTANCE_TYPES

            node_spec = AZURE_INSTANCE_TYPES.get(spec.instance_type)
            node_count = spec.vcpus // node_spec.vcpus if node_spec and node_spec.vcpus else 1
            return hourly * HOURS_PER_MONTH * node_count * multiplier
        return hourly * HOURS_PER_MONTH * multiplier

    return spec.vcpus * 0.05 * HOURS_PER_MONTH * multiplier


def _azure_storage_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "azurerm_storage_account":
        rate = AZURE_STORAGE_PRICING["blob-hot"]
    elif spec.terraform_type == "azurerm_managed_disk":
        rate = AZURE_STORAGE_PRICING.get("StandardSSD_LRS", 0.075)
    else:
        rate = AZURE_STORAGE_PRICING.get("StandardSSD_LRS", 0.075)
    return spec.storage_gb * rate * multiplier


def _azure_database_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "azurerm_cosmosdb_account":
        # Provisioned throughput: vCPUs * 1000 ≈ RU/s
        ru_hundreds = (spec.vcpus * 1000) / 100
        throughput_cost = ru_hundreds * AZURE_COSMOS_RU_HOUR * HOURS_PER_MONTH
        storage_cost = spec.storage_gb * AZURE_COSMOS_STORAGE_GB_MONTH
        return (throughput_cost + storage_cost) * multiplier

    if spec.terraform_type == "azurerm_redis_cache":
        return spec.memory_gb * AZURE_REDIS_PER_GB_HOUR * HOURS_PER_MONTH * multiplier

    # SQL / PostgreSQL — use instance type pricing
    if spec.instance_type and spec.instance_type in AZURE_ONDEMAND_HOURLY:
        hourly = AZURE_ONDEMAND_HOURLY[spec.instance_type]
        instance_cost = hourly * 1.3 * HOURS_PER_MONTH * multiplier
        storage_cost = (
            spec.storage_gb * AZURE_STORAGE_PRICING.get("StandardSSD_LRS", 0.075) * multiplier
        )
        return instance_cost + storage_cost

    # Fallback
    instance_cost = spec.vcpus * 0.05 * HOURS_PER_MONTH * multiplier
    storage_cost = (
        spec.storage_gb * AZURE_STORAGE_PRICING.get("StandardSSD_LRS", 0.075) * multiplier
    )
    return instance_cost + storage_cost


def _azure_serverless_cost(spec: ResourceSpec) -> float:
    if spec.lambda_invocations_per_month <= 0:
        return 0.0
    request_cost = spec.lambda_invocations_per_month * AZURE_FUNCTIONS_PER_EXECUTION
    gb_seconds = (
        (spec.lambda_memory_mb / 1024.0)
        * (spec.lambda_avg_duration_ms / 1000.0)
        * spec.lambda_invocations_per_month
    )
    compute_cost = gb_seconds * AZURE_FUNCTIONS_PER_GB_SECOND
    return request_cost + compute_cost


def _azure_networking_cost(spec: ResourceSpec, multiplier: float) -> float:
    if spec.terraform_type == "azurerm_nat_gateway":
        fixed = AZURE_NAT_GATEWAY_HOURLY * HOURS_PER_MONTH
        transfer = spec.monthly_data_transfer_gb * AZURE_NAT_PER_GB
        return (fixed + transfer) * multiplier

    if spec.terraform_type == "azurerm_cdn_endpoint":
        return spec.monthly_data_transfer_gb * AZURE_CDN_PER_GB

    # Load balancer
    fixed = AZURE_LB_HOURLY * HOURS_PER_MONTH
    transfer = spec.monthly_data_transfer_gb * AZURE_LB_PER_GB
    return (fixed + transfer) * multiplier
