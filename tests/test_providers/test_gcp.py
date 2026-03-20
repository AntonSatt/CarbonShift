"""Tests for the GCP provider resource mappers."""

import pytest

from carbonshift.core.models import CloudProvider, ResourceType, StorageType
from carbonshift.core.providers.gcp import GCPProvider


@pytest.fixture
def provider() -> GCPProvider:
    return GCPProvider()


class TestMapComputeInstance:
    def test_basic_instance(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_instance",
            {
                "name": "web-server",
                "machine_type": "n2-standard-4",
                "zone": "us-central1-a",
                "boot_disk": [{"initialize_params": {"size": 50}}],
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.provider == CloudProvider.GCP
        assert spec.vcpus == 4
        assert spec.memory_gb == 16.0
        assert spec.storage_gb == 50.0
        assert spec.region == "us-central1"

    def test_gpu_instance(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_instance",
            {
                "name": "gpu-vm",
                "machine_type": "a2-highgpu-1g",
                "zone": "us-central1-c",
            },
        )
        assert spec is not None
        assert spec.gpu_count == 1
        assert spec.gpu_type == "nvidia-a100"

    def test_zone_to_region_extraction(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_instance",
            {
                "name": "test",
                "machine_type": "e2-standard-2",
                "zone": "europe-west1-b",
            },
        )
        assert spec is not None
        assert spec.region == "europe-west1"

    def test_defaults(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_instance",
            {
                "_provider_region": "us-central1",
            },
        )
        assert spec is not None
        assert spec.vcpus == 2  # e2-standard-2 default


class TestMapSqlDatabaseInstance:
    def test_custom_tier(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_sql_database_instance",
            {
                "name": "main-db",
                "region": "us-central1",
                "settings": [{"tier": "db-custom-4-16384", "disk_size": 100}],
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.vcpus == 4
        assert spec.memory_gb == 16.0
        assert spec.storage_gb == 100.0

    def test_predefined_tier(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_sql_database_instance",
            {
                "name": "small-db",
                "region": "us-west1",
                "settings": {"tier": "db-n1-standard-2", "disk_size": 50},
            },
        )
        assert spec is not None
        assert spec.vcpus == 2
        assert spec.memory_gb == 7.5  # 2 * 3.75


class TestMapStorageBucket:
    def test_bucket(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_storage_bucket",
            {
                "name": "my-bucket",
                "location": "us-central1",
                "_estimated_size_gb": 500,
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.STORAGE
        assert spec.storage_gb == 500.0
        assert spec.region == "us-central1"


class TestMapComputeDisk:
    def test_ssd_disk(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_disk",
            {
                "name": "data-disk",
                "type": "pd-ssd",
                "size": 200,
                "zone": "us-east1-b",
            },
        )
        assert spec is not None
        assert spec.storage_type == StorageType.SSD
        assert spec.storage_gb == 200.0

    def test_hdd_disk(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_disk",
            {
                "name": "archive-disk",
                "type": "pd-standard",
                "size": 1000,
                "zone": "us-central1-a",
            },
        )
        assert spec is not None
        assert spec.storage_type == StorageType.HDD


class TestMapFilestoreInstance:
    def test_filestore(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_filestore_instance",
            {
                "name": "shared-fs",
                "location": "us-central1-b",
                "file_shares": [{"capacity_gb": 2048}],
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.STORAGE
        assert spec.storage_gb == 2048.0


class TestMapCloudfunctions2Function:
    def test_cloud_function(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_cloudfunctions2_function",
            {
                "name": "my-func",
                "location": "us-central1",
                "service_config": [{"available_memory": "512M"}],
                "_estimated_invocations": 200000,
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.SERVERLESS
        assert spec.lambda_memory_mb == 512.0
        assert spec.lambda_invocations_per_month == 200000

    def test_memory_in_gi(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_cloudfunctions2_function",
            {
                "name": "big-func",
                "location": "us-central1",
                "service_config": {"available_memory": "2Gi"},
            },
        )
        assert spec is not None
        assert spec.lambda_memory_mb == 2048.0


class TestMapComputeForwardingRule:
    def test_forwarding_rule(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_forwarding_rule",
            {
                "name": "web-lb",
                "region": "us-central1",
                "_estimated_monthly_gb": 3000,
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.NETWORKING
        assert spec.monthly_data_transfer_gb == 3000.0


class TestMapComputeRouterNat:
    def test_cloud_nat(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_router_nat",
            {
                "name": "nat",
                "region": "europe-west1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.NETWORKING
        assert spec.monthly_data_transfer_gb == 500.0  # default


class TestMapSpannerInstance:
    def test_spanner(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_spanner_instance",
            {
                "name": "main-spanner",
                "display_name": "Main Spanner",
                "num_nodes": 3,
                "region": "us-central1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.vcpus == 6  # 3 nodes * 2


class TestMapRedisInstance:
    def test_redis(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_redis_instance",
            {
                "name": "cache",
                "display_name": "App Cache",
                "memory_size_gb": 5,
                "region": "us-central1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.memory_gb == 5.0


class TestMapContainerNodePool:
    def test_gke_node_pool(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_container_node_pool",
            {
                "name": "pool-1",
                "node_count": 4,
                "node_config": [{"machine_type": "n2-standard-8"}],
                "location": "us-central1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.vcpus == 32  # 8 * 4
        assert spec.memory_gb == 128.0  # 32 * 4
        assert spec.instance_type == "n2-standard-8"


class TestMapCloudRunV2Service:
    def test_cloud_run(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_cloud_run_v2_service",
            {
                "name": "api",
                "location": "us-central1",
                "template": [
                    {
                        "containers": [{"resources": {"limits": {"cpu": "2", "memory": "1Gi"}}}],
                        "scaling": [{"min_instance_count": 2}],
                    }
                ],
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.vcpus == 4  # 2 * 2 instances
        assert spec.memory_gb == 2.0  # 1Gi * 2 instances


class TestMapComputeGlobalForwardingRule:
    def test_global_forwarding(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_compute_global_forwarding_rule",
            {
                "name": "global-lb",
                "_estimated_monthly_gb": 8000,
                "_provider_region": "us-central1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.NETWORKING
        assert spec.monthly_data_transfer_gb == 8000.0


class TestMapBigtableInstance:
    def test_bigtable(self, provider: GCPProvider):
        spec = provider.map_terraform_resource(
            "google_bigtable_instance",
            {
                "name": "bt-instance",
                "display_name": "Main Bigtable",
                "cluster": [
                    {"num_nodes": 3},
                    {"num_nodes": 3},
                ],
                "_provider_region": "us-central1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.vcpus == 12  # 6 nodes * 2


class TestUnsupportedResource:
    def test_returns_none_for_unknown(self, provider: GCPProvider):
        result = provider.map_terraform_resource("google_pubsub_topic", {})
        assert result is None
