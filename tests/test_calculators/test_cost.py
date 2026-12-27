"""Tests for the cost calculator."""

from carbonshift.core.calculators.cost import estimate_cost
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
)


class TestComputeCost:
    def test_ec2_known_instance(self):
        spec = ResourceSpec(
            name="web",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_instance",
            instance_type="m5.xlarge",
            vcpus=4,
            memory_gb=16.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 100  # m5.xlarge ~$140/mo
        assert cost.monthly_usd < 200
        assert cost.source == "list"

    def test_regional_multiplier(self):
        spec_east = ResourceSpec(
            name="web",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_instance",
            instance_type="t3.medium",
            vcpus=2,
            memory_gb=4.0,
        )
        spec_tokyo = spec_east.model_copy(update={"region": "ap-northeast-1"})

        cost_east = estimate_cost(spec_east)
        cost_tokyo = estimate_cost(spec_tokyo)
        assert cost_tokyo.monthly_usd > cost_east.monthly_usd

    def test_fargate_pricing(self):
        spec = ResourceSpec(
            name="api",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_ecs_service",
            vcpus=2,
            memory_gb=4.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 50
        assert cost.monthly_usd < 200

    def test_eks_nodes(self):
        spec = ResourceSpec(
            name="workers",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_eks_node_group",
            instance_type="m5.large",
            vcpus=8,  # 4 nodes * 2 vCPU
            memory_gb=32.0,
        )
        cost = estimate_cost(spec)
        # 4 nodes * ~$70/mo = ~$280
        assert cost.monthly_usd > 250
        assert cost.monthly_usd < 350

    def test_server_not_sold_in_the_region_has_no_cost(self):
        spec = ResourceSpec(
            name="gpu",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            region="eu-north-1",
            instance_type="t2.micro",
            vcpus=1,
            memory_gb=1.0,
        )
        assert estimate_cost(spec).monthly_usd == 0


class TestStorageCost:
    def test_s3_bucket(self):
        spec = ResourceSpec(
            name="assets",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_s3_bucket",
            storage_gb=1000,
        )
        cost = estimate_cost(spec)
        # 1TB * $0.023/GB = $23
        assert cost.monthly_usd == 23.0

    def test_ebs_volume(self):
        spec = ResourceSpec(
            name="data",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_ebs_volume",
            storage_gb=500,
        )
        cost = estimate_cost(spec)
        # 500GB * $0.08/GB = $40
        assert cost.monthly_usd == 40.0

    def test_efs(self):
        spec = ResourceSpec(
            name="shared",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_efs_file_system",
            storage_gb=100,
        )
        cost = estimate_cost(spec)
        # 100GB * $0.30/GB = $30
        assert cost.monthly_usd == 30.0


class TestDatabaseCost:
    def test_rds_instance(self):
        spec = ResourceSpec(
            name="main-db",
            resource_type=ResourceType.DATABASE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_db_instance",
            instance_type="db.r5.large",
            vcpus=2,
            memory_gb=16.0,
            storage_gb=200,
        )
        cost = estimate_cost(spec)
        # r5.large * 1.4 RDS premium + storage
        assert cost.monthly_usd > 100
        assert cost.source == "static"

    def test_elasticache(self):
        spec = ResourceSpec(
            name="cache",
            resource_type=ResourceType.DATABASE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_elasticache_cluster",
            instance_type="cache.r5.large",
            vcpus=4,  # 2 nodes
            memory_gb=26.14,
        )
        cost = estimate_cost(spec)
        # 2 nodes * cache.r5.large ~$166/node
        assert cost.monthly_usd > 300


class TestServerlessCost:
    def test_lambda(self):
        spec = ResourceSpec(
            name="handler",
            resource_type=ResourceType.SERVERLESS,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_lambda_function",
            lambda_memory_mb=512,
            lambda_invocations_per_month=1_000_000,
            lambda_avg_duration_ms=200,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 0
        assert cost.source == "static"

    def test_no_invocations(self):
        spec = ResourceSpec(
            name="idle",
            resource_type=ResourceType.SERVERLESS,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_lambda_function",
            lambda_memory_mb=128,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd == 0.0


class TestNetworkingCost:
    def test_nat_gateway(self):
        spec = ResourceSpec(
            name="nat",
            resource_type=ResourceType.NETWORKING,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_nat_gateway",
            monthly_data_transfer_gb=500,
        )
        cost = estimate_cost(spec)
        # Fixed + transfer: ~$32.85 + $22.50 = ~$55
        assert cost.monthly_usd > 50

    def test_cloudfront(self):
        spec = ResourceSpec(
            name="cdn",
            resource_type=ResourceType.NETWORKING,
            provider=CloudProvider.AWS,
            region="us-east-1",
            terraform_type="aws_cloudfront_distribution",
            monthly_data_transfer_gb=5000,
        )
        cost = estimate_cost(spec)
        # 5TB * $0.085/GB = $425
        assert cost.monthly_usd == 425.0


class TestGCPProviderNowSupported:
    def test_gcp_returns_nonzero(self):
        spec = ResourceSpec(
            name="vm",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.GCP,
            region="us-central1",
            vcpus=4,
            memory_gb=16.0,
        )
        cost = estimate_cost(spec)
        assert cost.monthly_usd > 0
        assert cost.source == "static"
