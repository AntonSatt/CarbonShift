"""Tests for the AWS provider resource mappers."""

import pytest

from carbonshift.core.models import ResourceType, StorageType
from carbonshift.core.providers.aws import AWSProvider


@pytest.fixture
def provider() -> AWSProvider:
    return AWSProvider()


class TestMapEbsVolume:
    def test_gp3_volume(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_ebs_volume",
            {
                "type": "gp3",
                "size": 500,
                "availability_zone": "eu-west-1a",
                "tags": {"Name": "data-vol"},
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.STORAGE
        assert spec.storage_gb == 500.0
        assert spec.storage_type == StorageType.SSD
        assert spec.name == "data-vol"
        assert spec.region == "eu-west-1"

    def test_magnetic_volume_is_hdd(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_ebs_volume",
            {
                "type": "standard",
                "size": 100,
                "availability_zone": "us-east-1a",
            },
        )
        assert spec is not None
        assert spec.storage_type == StorageType.HDD

    def test_st1_is_hdd(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_ebs_volume",
            {
                "type": "st1",
                "size": 500,
                "availability_zone": "us-east-1a",
            },
        )
        assert spec is not None
        assert spec.storage_type == StorageType.HDD

    def test_default_size(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_ebs_volume",
            {
                "availability_zone": "us-east-1a",
            },
        )
        assert spec is not None
        assert spec.storage_gb == 20.0


class TestMapEfsFileSystem:
    def test_basic_efs(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_efs_file_system",
            {
                "tags": {"Name": "shared-fs"},
                "_provider_region": "us-west-2",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.STORAGE
        assert spec.name == "shared-fs"
        assert spec.storage_gb == 50.0  # default estimate
        assert spec.storage_type == StorageType.SSD

    def test_custom_size_estimate(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_efs_file_system",
            {
                "_estimated_size_gb": 200,
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.storage_gb == 200.0


class TestMapDynamodbTable:
    def test_provisioned_table(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_dynamodb_table",
            {
                "name": "users",
                "billing_mode": "PROVISIONED",
                "read_capacity": 5000,
                "write_capacity": 3000,
                "_provider_region": "eu-central-1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.name == "users"
        assert spec.vcpus == 8  # (5000+3000)//1000
        assert spec.storage_type == StorageType.SSD

    def test_on_demand_table(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_dynamodb_table",
            {
                "name": "events",
                "billing_mode": "PAY_PER_REQUEST",
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.vcpus == 2  # conservative default

    def test_small_provisioned_table_min_vcpu(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_dynamodb_table",
            {
                "name": "config",
                "read_capacity": 5,
                "write_capacity": 5,
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.vcpus == 1  # min 1


class TestMapElasticacheCluster:
    def test_redis_cluster(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_elasticache_cluster",
            {
                "cluster_id": "session-cache",
                "node_type": "cache.r5.large",
                "num_cache_nodes": 3,
                "availability_zone": "eu-west-1a",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.DATABASE
        assert spec.name == "session-cache"
        assert spec.vcpus == 6  # 2 vCPU * 3 nodes
        assert spec.instance_type == "cache.r5.large"
        assert spec.storage_gb == 0.0  # in-memory

    def test_single_node(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_elasticache_cluster",
            {
                "cluster_id": "small-cache",
                "node_type": "cache.t3.micro",
                "num_cache_nodes": 1,
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.vcpus == 2
        assert spec.memory_gb == 0.5


class TestMapEcsService:
    def test_fargate_service(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_ecs_service",
            {
                "name": "api-service",
                "launch_type": "FARGATE",
                "desired_count": 3,
                "_task_cpu": 1024,  # 1 vCPU
                "_task_memory": 2048,  # 2 GB
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.name == "api-service"
        assert spec.vcpus == 3  # 1 vCPU * 3 tasks
        assert spec.memory_gb == 6.0  # 2 GB * 3

    def test_fargate_default_small(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_ecs_service",
            {
                "name": "worker",
                "launch_type": "FARGATE",
                "desired_count": 1,
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.vcpus == 1  # max(1, 256/1024) = 1 (min 1)
        assert spec.memory_gb == 0.5  # 512 MB default

    def test_ec2_launch_type(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_ecs_service",
            {
                "name": "legacy",
                "launch_type": "EC2",
                "desired_count": 2,
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.vcpus == 2  # lightweight: desired_count


class TestMapEksNodeGroup:
    def test_node_group(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_eks_node_group",
            {
                "node_group_name": "workers",
                "instance_types": ["m5.large"],
                "scaling_config": {"desired_size": 4, "min_size": 2, "max_size": 8},
                "_provider_region": "eu-north-1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.COMPUTE
        assert spec.name == "workers"
        assert spec.instance_type == "m5.large"
        assert spec.vcpus == 8  # 2 vCPU * 4 nodes
        assert spec.memory_gb == 32.0  # 8 GB * 4 nodes

    def test_scaling_config_as_list(self, provider: AWSProvider):
        """Terraform sometimes returns scaling_config as a list."""
        spec = provider.map_terraform_resource(
            "aws_eks_node_group",
            {
                "node_group_name": "spot-workers",
                "instance_types": ["c5.xlarge"],
                "scaling_config": [{"desired_size": 3, "min_size": 1, "max_size": 6}],
                "_provider_region": "us-west-2",
            },
        )
        assert spec is not None
        assert spec.vcpus == 12  # 4 vCPU * 3 nodes

    def test_defaults(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_eks_node_group",
            {
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.instance_type == "t3.medium"
        assert spec.vcpus == 4  # 2 vCPU * 2 default nodes


class TestMapCloudfrontDistribution:
    def test_distribution(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_cloudfront_distribution",
            {
                "comment": "cdn-assets",
                "_estimated_monthly_gb": 10000,
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.resource_type == ResourceType.NETWORKING
        assert spec.name == "cdn-assets"
        assert spec.monthly_data_transfer_gb == 10000.0

    def test_default_estimate(self, provider: AWSProvider):
        spec = provider.map_terraform_resource(
            "aws_cloudfront_distribution",
            {
                "_provider_region": "us-east-1",
            },
        )
        assert spec is not None
        assert spec.monthly_data_transfer_gb == 5000.0


class TestUnsupportedResource:
    def test_returns_none_for_unknown(self, provider: AWSProvider):
        result = provider.map_terraform_resource("aws_sqs_queue", {})
        assert result is None
