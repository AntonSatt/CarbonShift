"""Azure cloud provider implementation."""

from collections.abc import Callable
from typing import Any

from carbonshift.core.data.grid_intensity import AZURE_GRID_INTENSITY
from carbonshift.core.data.instance_types import AZURE_INSTANCE_TYPES, InstanceSpec
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
    StorageType,
)
from carbonshift.core.providers.base import CloudProviderBase


class AzureProvider(CloudProviderBase):
    """Azure provider — maps Terraform azurerm_* resources to ResourceSpec."""

    def get_regions(self) -> list[str]:
        return sorted(AZURE_GRID_INTENSITY.keys())

    def get_carbon_intensity(self, region: str) -> float:
        intensity = AZURE_GRID_INTENSITY.get(region)
        if intensity is None:
            raise ValueError(f"Unknown Azure region: {region}")
        return intensity

    def get_instance_spec(self, instance_type: str) -> InstanceSpec | None:
        return AZURE_INSTANCE_TYPES.get(instance_type)

    def map_terraform_resource(
        self, tf_resource_type: str, tf_resource_config: dict[str, Any]
    ) -> ResourceSpec | None:
        mapper = _TF_RESOURCE_MAPPERS.get(tf_resource_type)
        if mapper is None:
            return None
        return mapper(tf_resource_config)


def _extract_region(config: dict[str, Any]) -> str:
    """Extract Azure region from resource config.

    Azure Terraform resources use 'location' instead of 'availability_zone'.
    """
    location = str(config.get("location", ""))
    if location:
        return location.lower().replace(" ", "")

    return str(config.get("_provider_region", "eastus"))


def _map_linux_virtual_machine(config: dict[str, Any]) -> ResourceSpec:
    vm_size = config.get("size", "Standard_D2s_v5")
    spec = AZURE_INSTANCE_TYPES.get(vm_size)

    storage_gb = 0.0
    os_disk = config.get("os_disk")
    if isinstance(os_disk, list) and os_disk:
        storage_gb = float(os_disk[0].get("disk_size_gb", 30))
    elif isinstance(os_disk, dict):
        storage_gb = float(os_disk.get("disk_size_gb", 30))

    return ResourceSpec(
        name=config.get("name", vm_size),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_linux_virtual_machine",
        instance_type=vm_size,
        vcpus=spec.vcpus if spec else 2,
        memory_gb=spec.memory_gb if spec else 8.0,
        gpu_count=spec.gpu_count if spec else 0,
        gpu_type=spec.gpu_type if spec else None,
        storage_gb=storage_gb,
        storage_type=StorageType.SSD,
    )


def _map_windows_virtual_machine(config: dict[str, Any]) -> ResourceSpec:
    vm_size = config.get("size", "Standard_D2s_v5")
    spec = AZURE_INSTANCE_TYPES.get(vm_size)

    storage_gb = 0.0
    os_disk = config.get("os_disk")
    if isinstance(os_disk, list) and os_disk:
        storage_gb = float(os_disk[0].get("disk_size_gb", 127))
    elif isinstance(os_disk, dict):
        storage_gb = float(os_disk.get("disk_size_gb", 127))

    return ResourceSpec(
        name=config.get("name", vm_size),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_windows_virtual_machine",
        instance_type=vm_size,
        vcpus=spec.vcpus if spec else 2,
        memory_gb=spec.memory_gb if spec else 8.0,
        gpu_count=spec.gpu_count if spec else 0,
        gpu_type=spec.gpu_type if spec else None,
        storage_gb=storage_gb,
        storage_type=StorageType.SSD,
    )


def _map_mssql_database(config: dict[str, Any]) -> ResourceSpec:
    sku_name = config.get("sku_name", "S0")
    # Map common Azure SQL SKUs to approximate vCPU/memory
    sku_map: dict[str, tuple[int, float]] = {
        "S0": (1, 2.0),
        "S1": (1, 2.0),
        "S2": (1, 4.0),
        "S3": (2, 8.0),
        "P1": (2, 8.0),
        "P2": (4, 16.0),
        "P4": (8, 32.0),
        "P6": (16, 64.0),
        "GP_S_Gen5_2": (2, 10.2),
        "GP_Gen5_4": (4, 20.4),
        "GP_Gen5_8": (8, 40.8),
        "BC_Gen5_4": (4, 20.4),
        "BC_Gen5_8": (8, 40.8),
    }
    vcpus, memory_gb = sku_map.get(sku_name, (2, 8.0))

    return ResourceSpec(
        name=config.get("name", sku_name),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_mssql_database",
        instance_type=sku_name,
        vcpus=vcpus,
        memory_gb=memory_gb,
        storage_gb=float(config.get("max_size_gb", 250)),
        storage_type=StorageType.SSD,
    )


def _map_postgresql_flexible_server(config: dict[str, Any]) -> ResourceSpec:
    sku_name = config.get("sku_name", "GP_Standard_D2s_v3")
    # Extract VM size from sku name (e.g., "GP_Standard_D2s_v3" -> Standard_D2s_v3 -> lookup)
    parts = sku_name.split("_", 1)
    vm_part = parts[1] if len(parts) > 1 else sku_name
    spec = AZURE_INSTANCE_TYPES.get(vm_part)

    return ResourceSpec(
        name=config.get("name", sku_name),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_postgresql_flexible_server",
        instance_type=sku_name,
        vcpus=spec.vcpus if spec else 2,
        memory_gb=spec.memory_gb if spec else 8.0,
        storage_gb=float(config.get("storage_mb", 32768)) / 1024.0,
        storage_type=StorageType.SSD,
    )


def _map_storage_account(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "storage-account"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_storage_account",
        storage_gb=float(config.get("_estimated_size_gb", 100)),
        storage_type=StorageType.SSD,
    )


def _map_managed_disk(config: dict[str, Any]) -> ResourceSpec:
    storage_type_str = config.get("storage_account_type", "Premium_LRS")
    is_hdd = "Standard_LRS" in storage_type_str and "SSD" not in storage_type_str
    return ResourceSpec(
        name=config.get("name", "managed-disk"),
        resource_type=ResourceType.STORAGE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_managed_disk",
        storage_gb=float(config.get("disk_size_gb", 128)),
        storage_type=StorageType.HDD if is_hdd else StorageType.SSD,
    )


def _map_function_app(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "function-app"),
        resource_type=ResourceType.SERVERLESS,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_function_app",
        lambda_memory_mb=float(config.get("_estimated_memory_mb", 256)),
        lambda_invocations_per_month=int(config.get("_estimated_invocations", 100000)),
        lambda_avg_duration_ms=float(config.get("_estimated_duration_ms", 200)),
    )


def _map_lb(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "load-balancer"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_lb",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 1000)),
    )


def _map_nat_gateway(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "nat-gateway"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_nat_gateway",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 500)),
    )


def _map_cdn_endpoint(config: dict[str, Any]) -> ResourceSpec:
    return ResourceSpec(
        name=config.get("name", "cdn-endpoint"),
        resource_type=ResourceType.NETWORKING,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_cdn_endpoint",
        monthly_data_transfer_gb=float(config.get("_estimated_monthly_gb", 5000)),
    )


def _map_cosmosdb_account(config: dict[str, Any]) -> ResourceSpec:
    # Cosmos DB: approximate from throughput settings
    throughput = int(config.get("_estimated_throughput_ru", 400))
    estimated_vcpus = max(1, throughput // 1000)
    return ResourceSpec(
        name=config.get("name", "cosmosdb"),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_cosmosdb_account",
        vcpus=estimated_vcpus,
        memory_gb=estimated_vcpus * 4.0,
        storage_gb=float(config.get("_estimated_storage_gb", 10)),
        storage_type=StorageType.SSD,
    )


def _map_redis_cache(config: dict[str, Any]) -> ResourceSpec:
    capacity = int(config.get("capacity", 1))
    family = config.get("family", "C")
    # C-series: 250MB-53GB per node, P-series: 6-120GB
    if family.upper() == "P":
        memory_gb = capacity * 6.0
        vcpus = max(2, capacity)
    else:
        memory_gb = max(0.25, capacity * 1.0)
        vcpus = max(1, capacity)

    return ResourceSpec(
        name=config.get("name", "redis-cache"),
        resource_type=ResourceType.DATABASE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_redis_cache",
        vcpus=vcpus,
        memory_gb=memory_gb,
        storage_gb=0.0,
        storage_type=StorageType.SSD,
    )


def _map_kubernetes_cluster(config: dict[str, Any]) -> ResourceSpec:
    default_pool = config.get("default_node_pool")
    if isinstance(default_pool, list) and default_pool:
        default_pool = default_pool[0]
    elif not isinstance(default_pool, dict):
        default_pool = {}

    vm_size = default_pool.get("vm_size", "Standard_D2s_v5")
    node_count = int(default_pool.get("node_count", 3))
    spec = AZURE_INSTANCE_TYPES.get(vm_size)

    per_node_vcpus = spec.vcpus if spec else 2
    per_node_memory = spec.memory_gb if spec else 8.0

    return ResourceSpec(
        name=config.get("name", "aks-cluster"),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_kubernetes_cluster",
        instance_type=vm_size,
        vcpus=per_node_vcpus * node_count,
        memory_gb=per_node_memory * node_count,
    )


def _map_container_group(config: dict[str, Any]) -> ResourceSpec:
    containers = config.get("container", [])
    if isinstance(containers, dict):
        containers = [containers]

    total_cpu = 0.0
    total_memory = 0.0
    for c in containers:
        total_cpu += float(c.get("cpu", 1.0))
        total_memory += float(c.get("memory", 1.5))

    return ResourceSpec(
        name=config.get("name", "container-group"),
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AZURE,
        region=_extract_region(config),
        terraform_type="azurerm_container_group",
        vcpus=max(1, int(total_cpu)),
        memory_gb=total_memory,
    )


_TF_RESOURCE_MAPPERS: dict[str, Callable[[dict[str, Any]], ResourceSpec]] = {
    "azurerm_linux_virtual_machine": _map_linux_virtual_machine,
    "azurerm_windows_virtual_machine": _map_windows_virtual_machine,
    "azurerm_mssql_database": _map_mssql_database,
    "azurerm_postgresql_flexible_server": _map_postgresql_flexible_server,
    "azurerm_storage_account": _map_storage_account,
    "azurerm_managed_disk": _map_managed_disk,
    "azurerm_function_app": _map_function_app,
    "azurerm_lb": _map_lb,
    "azurerm_nat_gateway": _map_nat_gateway,
    "azurerm_cdn_endpoint": _map_cdn_endpoint,
    "azurerm_cosmosdb_account": _map_cosmosdb_account,
    "azurerm_redis_cache": _map_redis_cache,
    "azurerm_kubernetes_cluster": _map_kubernetes_cluster,
    "azurerm_container_group": _map_container_group,
}

SUPPORTED_RESOURCE_TYPES = set(_TF_RESOURCE_MAPPERS.keys())
