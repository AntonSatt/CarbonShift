"""GCP cloud provider implementation."""

from collections.abc import Callable
from typing import Any

from carbonshift.core.data.grid_intensity import GCP_GRID_INTENSITY
from carbonshift.core.data.instance_types import GCP_INSTANCE_TYPES, InstanceSpec
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
    StorageType,
)
from carbonshift.core.providers.base import CloudProviderBase


class GCPProvider(CloudProviderBase):
    """GCP provider — maps Terraform google_* resources to ResourceSpec."""

    def get_regions(self) -> list[str]:
        return sorted(GCP_GRID_INTENSITY.keys())

    def get_carbon_intensity(self, region: str) -> float:
        intensity = GCP_GRID_INTENSITY.get(region)
        if intensity is None:
            raise ValueError(f"Unknown GCP region: {region}")
        return intensity

    def get_instance_spec(self, instance_type: str) -> InstanceSpec | None:
        return GCP_INSTANCE_TYPES.get(instance_type)

    def map_terraform_resource(
        self, tf_resource_type: str, tf_resource_config: dict[str, Any]
    ) -> ResourceSpec | None:
        mapper = _TF_RESOURCE_MAPPERS.get(tf_resource_type)
        if mapper is None:
            return None
        return mapper(tf_resource_config)


def _extract_region(config: dict[str, Any]) -> str:
    """Extract GCP region from resource config.

    GCP zone format is region-zone (e.g., us-central1-a → us-central1).
    """
    zone = str(config.get("zone", ""))
    if zone:
        # us-central1-a → us-central1
        parts = zone.rsplit("-", 1)
        if len(parts) == 2 and len(parts[1]) == 1 and parts[1].isalpha():
            return parts[0]
        return zone

    region = str(config.get("region", ""))
    if region:
        return region

    location = str(config.get("location", ""))
    if location:
        # Could be a zone or region
        parts = location.rsplit("-", 1)
        if len(parts) == 2 and len(parts[1]) == 1 and parts[1].isalpha():
            return parts[0]
        return location

    return str(config.get("_provider_region", "us-central1"))


def _map_compute_instance(config: dict[str, Any]) -> ResourceSpec:
    machine_type = config.get("machine_type", "e2-standard-2")
    spec = GCP_INSTANCE_TYPES.get(machine_type)

    # Boot disk size
    storage_gb = 0.0
    boot_disk = config.get("boot_disk")
    if isinstance(boot_disk, list) and boot_disk:
        init_params = boot_disk[0].get("initialize_params", {})
        if isinstance(init_params, list) and init_params:
            init_params = init_params[0]
        storage_gb = float(init_params.get("size", 10))
    elif isinstance(boot_disk, dict):
        init_params = boot_disk.get("initialize_params", {})
        if isinstance(init_params, list) and init_params:
            init_params = init_params[0]
        storage_gb = float(init_params.get("size", 10))

    return ResourceSpec(
        name=config.get("name", machine_type),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_compute_instance",
        instance_type=machine_type,
        vcpus=spec.vcpus if spec else 2,
        memory_gb=spec.memory_gb if spec else 8.0,
        gpu_count=spec.gpu_count if spec else 0,
        gpu_type=spec.gpu_type if spec else None,
        storage_gb=storage_gb,
        storage_type=StorageType.SSD,
    )


def _map_sql_database_instance(config: dict[str, Any]) -> ResourceSpec:
    tier = config.get("settings", {})
    if isinstance(tier, list) and tier:
        tier = tier[0]
    default_tier = "db-custom-2-8192"
    db_tier = str(tier.get("tier", default_tier)) if isinstance(tier, dict) else default_tier

    # Parse db-custom-N-M (vCPUs-memoryMB) or predefined tiers
    vcpus = 2
    memory_gb = 8.0
    if db_tier.startswith("db-custom-"):
        parts = db_tier.split("-")
        if len(parts) >= 4:
            vcpus = int(parts[2])
            memory_gb = int(parts[3]) / 1024.0
    elif db_tier.startswith("db-n1-standard-"):
        vcpus = int(db_tier.split("-")[-1])
        memory_gb = vcpus * 3.75
    elif db_tier.startswith("db-n1-highmem-"):
        vcpus = int(db_tier.split("-")[-1])
        memory_gb = vcpus * 6.5

    storage_gb = float(tier.get("disk_size", 10)) if isinstance(tier, dict) else 10.0

    return ResourceSpec(
        name=config.get("name", db_tier),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_sql_database_instance",
        instance_type=db_tier,
        vcpus=vcpus,
        memory_gb=memory_gb,
        storage_gb=storage_gb,
        storage_type=StorageType.SSD,
    )


def _map_storage_bucket(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "gcs-bucket"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_storage_bucket",
        storage_gb=float(config.get("_estimated_size_gb", 100)),
        storage_type=StorageType.SSD,
    )


def _map_compute_disk(config: dict[str, Any]) -> ResourceSpec:
    disk_type = config.get("type", "pd-balanced")
    is_hdd = disk_type == "pd-standard"
    return ResourceSpec(
        name=config.get("name", "compute-disk"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_compute_disk",
        storage_gb=float(config.get("size", 100)),
        storage_type=StorageType.HDD if is_hdd else StorageType.SSD,
    )


def _map_filestore_instance(config: dict[str, Any]) -> ResourceSpec:
    file_shares = config.get("file_shares")
    capacity_gb = 1024.0
    if isinstance(file_shares, list) and file_shares:
        capacity_gb = float(file_shares[0].get("capacity_gb", 1024))
    elif isinstance(file_shares, dict):
        capacity_gb = float(file_shares.get("capacity_gb", 1024))

    return ResourceSpec(
        name=config.get("name", "filestore"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_filestore_instance",
        storage_gb=capacity_gb,
        storage_type=StorageType.SSD,
    )


def _map_cloudfunctions2_function(config: dict[str, Any]) -> ResourceSpec:
    # Memory is in service_config block
    svc_config = config.get("service_config", {})
    if isinstance(svc_config, list) and svc_config:
        svc_config = svc_config[0]
    memory_str = (
        svc_config.get("available_memory", "256M") if isinstance(svc_config, dict) else "256M"
    )
    # Parse memory string like "256M", "1Gi", "512Mi"
    memory_mb = 256.0
    if isinstance(memory_str, str):
        mem_upper = memory_str.upper()
        if mem_upper.endswith("GI") or mem_upper.endswith("G"):
            memory_mb = float(mem_upper.rstrip("GI").rstrip("G")) * 1024
        elif mem_upper.endswith("MI") or mem_upper.endswith("M"):
            memory_mb = float(mem_upper.rstrip("MI").rstrip("M"))
    elif isinstance(memory_str, (int, float)):
        memory_mb = float(memory_str)

    return ResourceSpec(
        name=config.get("name", "cloud-function"),
        resource_type=ResourceType.SERVERLESS,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_cloudfunctions2_function",
        lambda_memory_mb=memory_mb,
        lambda_invocations_per_month=int(config.get("_estimated_invocations", 100000)),
        lambda_avg_duration_ms=float(config.get("_estimated_duration_ms", 200)),
    )


def _map_compute_forwarding_rule(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "forwarding-rule"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_compute_forwarding_rule",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 1000)),
    )


def _map_compute_router_nat(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "cloud-nat"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_compute_router_nat",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 500)),
    )


def _map_spanner_instance(config: dict[str, Any]) -> ResourceSpec:
    num_nodes = int(config.get("num_nodes", 1))
    processing_units = int(config.get("processing_units", num_nodes * 1000))
    # 1 node = 1000 processing units ≈ 2 vCPUs, 8GB RAM
    estimated_vcpus = max(1, (processing_units // 1000) * 2)
    estimated_memory = estimated_vcpus * 4.0

    return ResourceSpec(
        name=config.get("display_name", config.get("name", "spanner")),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_spanner_instance",
        vcpus=estimated_vcpus,
        memory_gb=estimated_memory,
        storage_gb=float(config.get("_estimated_storage_gb", 10)),
        storage_type=StorageType.SSD,
    )


def _map_redis_instance(config: dict[str, Any]) -> ResourceSpec:
    memory_size_gb = float(config.get("memory_size_gb", 1))
    return ResourceSpec(
        name=config.get("display_name", config.get("name", "redis")),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_redis_instance",
        vcpus=max(1, int(memory_size_gb)),
        memory_gb=memory_size_gb,
        storage_gb=0.0,
        storage_type=StorageType.SSD,
    )


def _map_container_node_pool(config: dict[str, Any]) -> ResourceSpec:
    node_config = config.get("node_config", {})
    if isinstance(node_config, list) and node_config:
        node_config = node_config[0]

    machine_type = (
        node_config.get("machine_type", "e2-standard-4")
        if isinstance(node_config, dict)
        else "e2-standard-4"
    )
    spec = GCP_INSTANCE_TYPES.get(machine_type)

    node_count = int(config.get("node_count", 3))
    per_node_vcpus = spec.vcpus if spec else 4
    per_node_memory = spec.memory_gb if spec else 16.0

    return ResourceSpec(
        name=config.get("name", "gke-node-pool"),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_container_node_pool",
        instance_type=machine_type,
        vcpus=per_node_vcpus * node_count,
        memory_gb=per_node_memory * node_count,
    )


def _map_cloud_run_v2_service(config: dict[str, Any]) -> ResourceSpec:
    # Cloud Run: extract from template containers
    template = config.get("template", {})
    if isinstance(template, list) and template:
        template = template[0]
    containers = template.get("containers", []) if isinstance(template, dict) else []
    if isinstance(containers, list) and containers:
        container = containers[0]
    elif isinstance(containers, dict):
        container = containers
    else:
        container = {}

    resources = container.get("resources", {})
    if isinstance(resources, list) and resources:
        resources = resources[0]
    limits = resources.get("limits", {}) if isinstance(resources, dict) else {}

    cpu_str = limits.get("cpu", "1000m")
    memory_str = limits.get("memory", "512Mi")

    # Parse CPU
    vcpus = 1
    if isinstance(cpu_str, str) and cpu_str.endswith("m"):
        vcpus = max(1, int(cpu_str[:-1]) // 1000)
    elif isinstance(cpu_str, (int, float)):
        vcpus = max(1, int(cpu_str))
    elif isinstance(cpu_str, str):
        vcpus = max(1, int(float(cpu_str)))

    # Parse memory
    memory_gb = 0.5
    if isinstance(memory_str, str):
        mem_upper = memory_str.upper()
        if mem_upper.endswith("GI") or mem_upper.endswith("G"):
            memory_gb = float(mem_upper.rstrip("GI").rstrip("G"))
        elif mem_upper.endswith("MI") or mem_upper.endswith("M"):
            memory_gb = float(mem_upper.rstrip("MI").rstrip("M")) / 1024.0
    elif isinstance(memory_str, (int, float)):
        memory_gb = float(memory_str) / (1024.0 * 1024.0 * 1024.0)

    # Scale by instance count
    scaling = template.get("scaling", {}) if isinstance(template, dict) else {}
    if isinstance(scaling, list) and scaling:
        scaling = scaling[0]
    min_count = int(scaling.get("min_instance_count", 1)) if isinstance(scaling, dict) else 1

    return ResourceSpec(
        name=config.get("name", "cloud-run-service"),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_cloud_run_v2_service",
        vcpus=vcpus * min_count,
        memory_gb=memory_gb * min_count,
    )


def _map_compute_global_forwarding_rule(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "global-forwarding-rule"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_compute_global_forwarding_rule",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 5000)),
    )


def _map_bigtable_instance(config: dict[str, Any]) -> ResourceSpec:
    clusters = config.get("cluster", [])
    if isinstance(clusters, dict):
        clusters = [clusters]

    total_nodes = 0
    for cluster in clusters:
        total_nodes += int(cluster.get("num_nodes", 1))
    total_nodes = max(1, total_nodes)

    # Each Bigtable node ≈ 2 vCPUs, 8GB RAM
    return ResourceSpec(
        name=config.get("display_name", config.get("name", "bigtable")),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.GCP,
        region=_extract_region(config),
        terraform_type="google_bigtable_instance",
        vcpus=total_nodes * 2,
        memory_gb=total_nodes * 8.0,
        storage_gb=float(config.get("_estimated_storage_gb", 100)),
        storage_type=StorageType.SSD,
    )


_TF_RESOURCE_MAPPERS: dict[str, Callable[[dict[str, Any]], ResourceSpec]] = {
    "google_compute_instance": _map_compute_instance,
    "google_sql_database_instance": _map_sql_database_instance,
    "google_storage_bucket": _map_storage_bucket,
    "google_compute_disk": _map_compute_disk,
    "google_filestore_instance": _map_filestore_instance,
    "google_cloudfunctions2_function": _map_cloudfunctions2_function,
    "google_compute_forwarding_rule": _map_compute_forwarding_rule,
    "google_compute_router_nat": _map_compute_router_nat,
    "google_spanner_instance": _map_spanner_instance,
    "google_redis_instance": _map_redis_instance,
    "google_container_node_pool": _map_container_node_pool,
    "google_cloud_run_v2_service": _map_cloud_run_v2_service,
    "google_compute_global_forwarding_rule": _map_compute_global_forwarding_rule,
    "google_bigtable_instance": _map_bigtable_instance,
}

SUPPORTED_RESOURCE_TYPES = set(_TF_RESOURCE_MAPPERS.keys())
