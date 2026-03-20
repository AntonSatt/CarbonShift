"""AWS cloud provider implementation."""

from collections.abc import Callable
from typing import Any

from carbonshift.core.data.grid_intensity import AWS_GRID_INTENSITY
from carbonshift.core.data.instance_types import AWS_INSTANCE_TYPES, InstanceSpec
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
    StorageType,
)
from carbonshift.core.providers.base import CloudProviderBase


class AWSProvider(CloudProviderBase):
    """AWS provider — maps Terraform aws_* resources to ResourceSpec."""

    def get_regions(self) -> list[str]:
        return sorted(AWS_GRID_INTENSITY.keys())

    def get_carbon_intensity(self, region: str) -> float:
        intensity = AWS_GRID_INTENSITY.get(region)
        if intensity is None:
            raise ValueError(f"Unknown AWS region: {region}")
        return intensity

    def get_instance_spec(self, instance_type: str) -> InstanceSpec | None:
        return AWS_INSTANCE_TYPES.get(instance_type)

    def map_terraform_resource(
        self, tf_resource_type: str, tf_resource_config: dict[str, Any]
    ) -> ResourceSpec | None:
        mapper = _TF_RESOURCE_MAPPERS.get(tf_resource_type)
        if mapper is None:
            return None
        return mapper(tf_resource_config)


def _map_aws_instance(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_instance to ResourceSpec."""
    instance_type = config.get("instance_type", "t3.micro")
    spec = AWS_INSTANCE_TYPES.get(instance_type)

    vcpus = spec.vcpus if spec else 2
    memory_gb = spec.memory_gb if spec else 8.0
    gpu_count = spec.gpu_count if spec else 0
    gpu_type = spec.gpu_type if spec else None

    # EBS root volume
    storage_gb = 0.0
    root_block = config.get("root_block_device")
    if isinstance(root_block, list) and root_block:
        storage_gb = float(root_block[0].get("volume_size", 8))
    elif isinstance(root_block, dict):
        storage_gb = float(root_block.get("volume_size", 8))

    return ResourceSpec(
        name=config.get("tags", {}).get("Name", instance_type),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_instance",
        instance_type=instance_type,
        vcpus=vcpus,
        memory_gb=memory_gb,
        gpu_count=gpu_count,
        gpu_type=gpu_type,
        storage_gb=storage_gb,
        storage_type=StorageType.SSD,
    )


def _map_aws_db_instance(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_db_instance to ResourceSpec."""
    instance_class = config.get("instance_class", "db.t3.micro")
    # db.X.Y -> X.Y for lookup
    ec2_equivalent = instance_class.removeprefix("db.")
    spec = AWS_INSTANCE_TYPES.get(ec2_equivalent)

    return ResourceSpec(
        name=config.get("identifier", instance_class),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_db_instance",
        instance_type=instance_class,
        vcpus=spec.vcpus if spec else 2,
        memory_gb=spec.memory_gb if spec else 8.0,
        storage_gb=float(config.get("allocated_storage", 20)),
        storage_type=StorageType.SSD
        if config.get("storage_type", "gp2") != "standard"
        else StorageType.HDD,
    )


def _map_aws_s3_bucket(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_s3_bucket to ResourceSpec.

    S3 doesn't have a provisioned size in Terraform — we use a default
    estimate that users can override.
    """
    return ResourceSpec(
        name=config.get("bucket", "s3-bucket"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_s3_bucket",
        storage_gb=float(config.get("_estimated_size_gb", 100)),
        storage_type=StorageType.SSD,  # S3 uses SSD-backed storage
    )


def _map_aws_lambda_function(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_lambda_function to ResourceSpec."""
    return ResourceSpec(
        name=config.get("function_name", "lambda"),
        resource_type=ResourceType.SERVERLESS,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_lambda_function",
        lambda_memory_mb=float(config.get("memory_size", 128)),
        # These would come from CloudWatch in Phase 2
        lambda_invocations_per_month=int(config.get("_estimated_invocations", 100000)),
        lambda_avg_duration_ms=float(config.get("_estimated_duration_ms", 200)),
    )


def _map_aws_lb(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_lb / aws_alb to ResourceSpec."""
    return ResourceSpec(
        name=config.get("name", "load-balancer"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_lb",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 1000)),
    )


def _map_aws_nat_gateway(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_nat_gateway to ResourceSpec."""
    return ResourceSpec(
        name=config.get("tags", {}).get("Name", "nat-gateway"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_nat_gateway",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 500)),
    )


def _map_aws_ebs_volume(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_ebs_volume to ResourceSpec."""
    volume_type = config.get("type", "gp3")
    storage_type = StorageType.HDD if volume_type in ("sc1", "st1", "standard") else StorageType.SSD

    return ResourceSpec(
        name=config.get("tags", {}).get("Name", "ebs-volume"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_ebs_volume",
        storage_gb=float(config.get("size", 20)),
        storage_type=storage_type,
    )


def _map_aws_efs_file_system(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_efs_file_system to ResourceSpec.

    EFS doesn't have a provisioned size — we use an estimate like S3.
    """
    return ResourceSpec(
        name=config.get("tags", {}).get("Name", "efs"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_efs_file_system",
        storage_gb=float(config.get("_estimated_size_gb", 50)),
        storage_type=StorageType.SSD,
    )


def _map_aws_dynamodb_table(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_dynamodb_table to ResourceSpec.

    DynamoDB is modelled as a database with compute proportional to
    provisioned capacity units.  For on-demand tables we use a default
    estimate.  Each 1000 WCU+RCU is approximated as ~1 vCPU.
    """
    billing_mode = config.get("billing_mode", "PROVISIONED")

    if billing_mode == "PAY_PER_REQUEST":
        # On-demand: use a conservative default
        estimated_vcpus = 2
    else:
        read_cap = int(config.get("read_capacity", 5))
        write_cap = int(config.get("write_capacity", 5))
        estimated_vcpus = max(1, (read_cap + write_cap) // 1000)

    return ResourceSpec(
        name=config.get("name", "dynamodb-table"),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_dynamodb_table",
        vcpus=estimated_vcpus,
        memory_gb=estimated_vcpus * 4.0,  # rough estimate
        storage_gb=float(config.get("_estimated_storage_gb", 10)),
        storage_type=StorageType.SSD,
    )


def _map_aws_elasticache_cluster(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_elasticache_cluster to ResourceSpec."""
    node_type = config.get("node_type", "cache.t3.micro")
    num_nodes = int(config.get("num_cache_nodes", 1))

    spec = AWS_INSTANCE_TYPES.get(node_type)
    vcpus = (spec.vcpus if spec else 2) * num_nodes
    memory_gb = (spec.memory_gb if spec else 6.38) * num_nodes

    return ResourceSpec(
        name=config.get("cluster_id", node_type),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_elasticache_cluster",
        instance_type=node_type,
        vcpus=vcpus,
        memory_gb=memory_gb,
        storage_gb=0.0,  # in-memory, no persistent storage
        storage_type=StorageType.SSD,
    )


def _map_aws_ecs_service(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_ecs_service to ResourceSpec.

    For Fargate launch type, uses the CPU/memory from the task definition.
    For EC2 launch type, the underlying instances are counted separately,
    so we return a lightweight estimate for the service overhead only.
    """
    launch_type = config.get("launch_type", "FARGATE")
    desired_count = int(config.get("desired_count", 1))

    if launch_type == "FARGATE":
        # Fargate CPU units: 256 (.25 vCPU) to 16384 (16 vCPU)
        cpu_units = int(config.get("_task_cpu", 256))
        memory_mb = int(config.get("_task_memory", 512))
        vcpus = max(1, (cpu_units * desired_count) // 1024)
        memory_gb = (memory_mb * desired_count) / 1024.0
    else:
        # EC2 launch type — instances counted via aws_instance
        vcpus = desired_count
        memory_gb = desired_count * 2.0

    return ResourceSpec(
        name=config.get("name", config.get("service_name", "ecs-service")),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_ecs_service",
        vcpus=vcpus,
        memory_gb=memory_gb,
    )


def _map_aws_eks_node_group(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_eks_node_group to ResourceSpec.

    Models the node group's compute capacity based on instance types
    and scaling configuration.
    """
    instance_types = config.get("instance_types", ["t3.medium"])
    instance_type = instance_types[0] if instance_types else "t3.medium"
    spec = AWS_INSTANCE_TYPES.get(instance_type)

    # Get desired node count from scaling_config
    scaling = config.get("scaling_config", {})
    if isinstance(scaling, list) and scaling:
        scaling = scaling[0]
    desired_size = int(scaling.get("desired_size", 2)) if scaling else 2

    per_node_vcpus = spec.vcpus if spec else 2
    per_node_memory = spec.memory_gb if spec else 8.0

    return ResourceSpec(
        name=config.get("node_group_name", "eks-nodes"),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_eks_node_group",
        instance_type=instance_type,
        vcpus=per_node_vcpus * desired_size,
        memory_gb=per_node_memory * desired_size,
    )


def _map_aws_cloudfront_distribution(config: dict[str, Any]) -> ResourceSpec:
    """Map aws_cloudfront_distribution to ResourceSpec."""
    return ResourceSpec(
        name=config.get("comment", config.get("id", "cloudfront")),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.AWS,
        region=_extract_region(config),
        terraform_type="aws_cloudfront_distribution",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 5000)),
    )


def _extract_region(config: dict[str, Any]) -> str:
    """Extract AWS region from resource config.

    Terraform resources don't always have region directly — it comes from
    the provider block. We check common locations and fall back to a default.
    """
    # Some resources have availability_zone
    az = str(config.get("availability_zone", ""))
    if az:
        # us-east-1a -> us-east-1
        return az[:-1] if az[-1].isalpha() else az

    # Direct region field (some resources have it)
    region = str(config.get("region", ""))
    if region:
        return region

    # Fall back — the parser should set this from the provider block
    return str(config.get("_provider_region", "us-east-1"))


# Map Terraform resource types to their mapping functions
_TF_RESOURCE_MAPPERS: dict[str, Callable[[dict[str, Any]], ResourceSpec]] = {
    "aws_instance": _map_aws_instance,
    "aws_db_instance": _map_aws_db_instance,
    "aws_s3_bucket": _map_aws_s3_bucket,
    "aws_lambda_function": _map_aws_lambda_function,
    "aws_lb": _map_aws_lb,
    "aws_alb": _map_aws_lb,
    "aws_nat_gateway": _map_aws_nat_gateway,
    "aws_ebs_volume": _map_aws_ebs_volume,
    "aws_efs_file_system": _map_aws_efs_file_system,
    "aws_dynamodb_table": _map_aws_dynamodb_table,
    "aws_elasticache_cluster": _map_aws_elasticache_cluster,
    "aws_ecs_service": _map_aws_ecs_service,
    "aws_eks_node_group": _map_aws_eks_node_group,
    "aws_cloudfront_distribution": _map_aws_cloudfront_distribution,
}

# Resource types we can handle
SUPPORTED_RESOURCE_TYPES = set(_TF_RESOURCE_MAPPERS.keys())
