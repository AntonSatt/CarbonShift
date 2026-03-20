"""Tests for the Azure provider resource mappers."""

import pytest

from carbonshift.core.models import CloudProvider, ResourceType, StorageType
from carbonshift.core.providers.azure import AzureProvider


@pytest.fixture
def provider() -> AzureProvider:
    return AzureProvider()


class TestMapLinuxVirtualMachine:
    def test_basic_vm(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_linux_virtual_machine",
            {
                "name": "web-vm",
                "size": "Standard_D4s_v5",
                "location": "eastus",
                "os_disk": [{"disk_size_gb": 64}],
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.provider == CloudProvider.AZURE
        assert spec.name == "web-vm"
        assert spec.vcpus == 4
        assert spec.memory_gb == 16.0
        assert spec.storage_gb == 64.0
        assert spec.region == "eastus"

    def test_gpu_vm(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_linux_virtual_machine",
            {
                "name": "gpu-vm",
                "size": "Standard_NC4as_T4_v3",
                "location": "westus2",
            },
        )
        assert spec is not None
        assert spec.gpu_count == 1
        assert spec.gpu_type == "nvidia-t4"

    def test_defaults(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_linux_virtual_machine",
            {
                "_provider_region": "eastus",
            },
        )
        assert spec is not None
        assert spec.vcpus == 2  # Standard_D2s_v5 default


class TestMapWindowsVirtualMachine:
    def test_basic_windows_vm(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_windows_virtual_machine",
            {
                "name": "win-vm",
                "size": "Standard_D8s_v5",
                "location": "westeurope",
                "os_disk": {"disk_size_gb": 256},
            },
        )
        assert spec is not None
        assert spec.vcpus == 8
        assert spec.storage_gb == 256.0
        assert spec.terraform_type == "azurerm_windows_virtual_machine"


class TestMapMssqlDatabase:
    def test_standard_sku(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_mssql_database",
            {
                "name": "app-db",
                "sku_name": "GP_Gen5_4",
                "max_size_gb": 500,
                "location": "eastus",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.vcpus == 4
        assert spec.storage_gb == 500.0

    def test_unknown_sku_defaults(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_mssql_database",
            {
                "name": "db",
                "sku_name": "Custom_Sku",
                "location": "eastus",
            },
        )
        assert spec is not None
        assert spec.vcpus == 2  # fallback


class TestMapPostgresqlFlexibleServer:
    def test_basic_postgres(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_postgresql_flexible_server",
            {
                "name": "pg-server",
                "sku_name": "GP_Standard_D4s_v5",
                "storage_mb": 65536,
                "location": "northeurope",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.vcpus == 4
        assert spec.storage_gb == 64.0  # 65536 / 1024


class TestMapStorageAccount:
    def test_storage_account(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_storage_account",
            {
                "name": "mystore",
                "_estimated_size_gb": 200,
                "location": "uksouth",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.STORAGE
        assert spec.storage_gb == 200.0
        assert spec.region == "uksouth"


class TestMapManagedDisk:
    def test_ssd_disk(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_managed_disk",
            {
                "name": "data-disk",
                "storage_account_type": "Premium_LRS",
                "disk_size_gb": 256,
                "location": "eastus",
            },
        )
        assert spec is not None
        assert spec.storage_type == StorageType.SSD
        assert spec.storage_gb == 256.0

    def test_hdd_disk(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_managed_disk",
            {
                "name": "backup-disk",
                "storage_account_type": "Standard_LRS",
                "disk_size_gb": 1000,
                "location": "eastus",
            },
        )
        assert spec is not None
        assert spec.storage_type == StorageType.HDD


class TestMapFunctionApp:
    def test_function_app(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_function_app",
            {
                "name": "my-func",
                "_estimated_invocations": 500000,
                "_estimated_memory_mb": 512,
                "location": "westeurope",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.SERVERLESS
        assert spec.lambda_memory_mb == 512.0
        assert spec.lambda_invocations_per_month == 500000


class TestMapLb:
    def test_load_balancer(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_lb",
            {
                "name": "web-lb",
                "_estimated_monthly_gb": 2000,
                "location": "eastus2",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.NETWORKING
        assert spec.monthly_data_transfer_gb == 2000.0


class TestMapNatGateway:
    def test_nat_gateway(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_nat_gateway",
            {
                "name": "nat",
                "location": "centralus",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.NETWORKING
        assert spec.monthly_data_transfer_gb == 500.0  # default


class TestMapCdnEndpoint:
    def test_cdn(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_cdn_endpoint",
            {
                "name": "cdn",
                "_estimated_monthly_gb": 10000,
                "location": "eastus",
            },
        )
        assert spec is not None
        assert spec.monthly_data_transfer_gb == 10000.0


class TestMapCosmosdbAccount:
    def test_cosmos(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_cosmosdb_account",
            {
                "name": "my-cosmos",
                "_estimated_throughput_ru": 4000,
                "location": "eastus",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.vcpus == 4  # 4000 // 1000


class TestMapRedisCache:
    def test_basic_redis(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_redis_cache",
            {
                "name": "cache",
                "capacity": 2,
                "family": "C",
                "location": "westus2",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.memory_gb == 2.0

    def test_premium_redis(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_redis_cache",
            {
                "name": "premium-cache",
                "capacity": 3,
                "family": "P",
                "location": "eastus",
            },
        )
        assert spec is not None
        assert spec.memory_gb == 18.0  # 3 * 6.0


class TestMapKubernetesCluster:
    def test_aks_cluster(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_kubernetes_cluster",
            {
                "name": "aks",
                "location": "westeurope",
                "default_node_pool": [
                    {
                        "vm_size": "Standard_D4s_v5",
                        "node_count": 3,
                    }
                ],
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.vcpus == 12  # 4 * 3
        assert spec.memory_gb == 48.0  # 16 * 3
        assert spec.instance_type == "Standard_D4s_v5"


class TestMapContainerGroup:
    def test_container_group(self, provider: AzureProvider):
        spec = provider.map_terraform_resource(
            "azurerm_container_group",
            {
                "name": "my-containers",
                "location": "eastus",
                "container": [
                    {"cpu": 2.0, "memory": 4.0},
                    {"cpu": 1.0, "memory": 2.0},
                ],
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.vcpus == 3
        assert spec.memory_gb == 6.0


class TestUnsupportedResource:
    def test_returns_none_for_unknown(self, provider: AzureProvider):
        result = provider.map_terraform_resource("azurerm_dns_zone", {})
        assert result is None
