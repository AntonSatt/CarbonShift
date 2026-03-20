"""Tests for GCP and Azure cost estimation."""

from carbonshift.core.calculators.cost import estimate_cost
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
)


class TestGCPComputeCost:
    def test_known_instance(self):
        spec = ResourceSpec(
            name="web",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_compute_instance",
            instance_type="n2-standard-4",
            vcpus=4,
            memory_gb=16.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 100
        assert cost.monthly_usd < 200
        assert cost.source == "static"

    def test_gke_nodes(self):
        spec = ResourceSpec(
            name="pool",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_container_node_pool",
            instance_type="e2-standard-4",
            vcpus=12,  # 3 nodes * 4
            memory_gb=48.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 200

    def test_cloud_run(self):
        spec = ResourceSpec(
            name="api",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_cloud_run_v2_service",
            vcpus=2,
            memory_gb=1.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 0


class TestGCPStorageCost:
    def test_gcs_bucket(self):
        spec = ResourceSpec(
            name="bucket",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_storage_bucket",
            storage_gb=1000,
        )
        cost = estimate_cost(spec)
        # 1TB * $0.020/GB = $20
        assert cost.monthly_usd == 20.0

    def test_filestore(self):
        spec = ResourceSpec(
            name="fs",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_filestore_instance",
            storage_gb=1024,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 100  # 1TB * $0.20/GB


class TestGCPDatabaseCost:
    def test_spanner(self):
        spec = ResourceSpec(
            name="spanner",
            resource_type=ResourceType.DATABASE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_spanner_instance",
            vcpus=4,
            memory_gb=16.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 1000  # Spanner is expensive

    def test_redis(self):
        spec = ResourceSpec(
            name="redis",
            resource_type=ResourceType.DATABASE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_redis_instance",
            vcpus=1,
            memory_gb=5.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 100


class TestGCPServerlessCost:
    def test_cloud_function(self):
        spec = ResourceSpec(
            name="func",
            resource_type=ResourceType.SERVERLESS,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_cloudfunctions2_function",
            lambda_memory_mb=512,
            lambda_invocations_per_month=1_000_000,
            lambda_avg_duration_ms=200,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 0
        assert cost.source == "static"


class TestGCPNetworkingCost:
    def test_cloud_nat(self):
        spec = ResourceSpec(
            name="nat",
            resource_type=ResourceType.NETWORKING,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_compute_router_nat",
            monthly_data_transfer_gb=500,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 50


class TestAzureComputeCost:
    def test_known_vm(self):
        spec = ResourceSpec(
            name="web",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_linux_virtual_machine",
            instance_type="Standard_D4s_v5",
            vcpus=4,
            memory_gb=16.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 100
        assert cost.monthly_usd < 200
        assert cost.source == "static"

    def test_aks_cluster(self):
        spec = ResourceSpec(
            name="aks",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_kubernetes_cluster",
            instance_type="Standard_D4s_v5",
            vcpus=12,  # 3 nodes
            memory_gb=48.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 300

    def test_container_group(self):
        spec = ResourceSpec(
            name="containers",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_container_group",
            vcpus=2,
            memory_gb=4.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 0


class TestAzureStorageCost:
    def test_storage_account(self):
        spec = ResourceSpec(
            name="store",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_storage_account",
            storage_gb=1000,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 10  # $0.0184/GB * 1000

    def test_managed_disk(self):
        spec = ResourceSpec(
            name="disk",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_managed_disk",
            storage_gb=256,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 10


class TestAzureDatabaseCost:
    def test_cosmos_db(self):
        spec = ResourceSpec(
            name="cosmos",
            resource_type=ResourceType.DATABASE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_cosmosdb_account",
            vcpus=2,
            memory_gb=8.0,
            storage_gb=10,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 0

    def test_redis_cache(self):
        spec = ResourceSpec(
            name="cache",
            resource_type=ResourceType.DATABASE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_redis_cache",
            vcpus=1,
            memory_gb=6.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 100


class TestAzureServerlessCost:
    def test_function_app(self):
        spec = ResourceSpec(
            name="func",
            resource_type=ResourceType.SERVERLESS,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_function_app",
            lambda_memory_mb=256,
            lambda_invocations_per_month=500000,
            lambda_avg_duration_ms=150,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 0


class TestAzureNetworkingCost:
    def test_nat_gateway(self):
        spec = ResourceSpec(
            name="nat",
            resource_type=ResourceType.NETWORKING,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_nat_gateway",
            monthly_data_transfer_gb=500,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 50

    def test_cdn(self):
        spec = ResourceSpec(
            name="cdn",
            resource_type=ResourceType.NETWORKING,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_cdn_endpoint",
            monthly_data_transfer_gb=5000,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 300


class TestRegionalMultiplier:
    def test_gcp_regional(self):
        spec_us = ResourceSpec(
            name="vm",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.GCP,
            region="us-central1",
            terraform_type="google_compute_instance",
            instance_type="n2-standard-4",
            vcpus=4,
            memory_gb=16.0,
        )
        spec_tokyo = spec_us.model_copy(update={"region": "asia-northeast1"})
        cost_us = estimate_cost(spec_us)
        cost_tokyo = estimate_cost(spec_tokyo)
        assert cost_tokyo.monthly_usd > cost_us.monthly_usd

    def test_azure_regional(self):
        spec_us = ResourceSpec(
            name="vm",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AZURE,
            region="eastus",
            terraform_type="azurerm_linux_virtual_machine",
            instance_type="Standard_D4s_v5",
            vcpus=4,
            memory_gb=16.0,
        )
        spec_brazil = spec_us.model_copy(update={"region": "brazilsouth"})
        cost_us = estimate_cost(spec_us)
        cost_brazil = estimate_cost(spec_brazil)
        assert cost_brazil.monthly_usd > cost_us.monthly_usd
