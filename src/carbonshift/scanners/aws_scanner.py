"""AWS account scanner — discover running resources via boto3.

Requires: pip install 'carbonshift[aws]'
Auth: Uses ambient AWS credentials (AWS_PROFILE, default credential chain).
"""

from __future__ import annotations

from carbonshift.core.data.instance_types import AWS_INSTANCE_TYPES
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
    StorageType,
)
from carbonshift.scanners.base import CloudScannerBase

_IMPORT_MSG = (
    "boto3 is required for AWS scanning. "
    "Install it with: pip install 'carbonshift[aws]'"
)


class AWSScanner(CloudScannerBase):
    """Discover running AWS resources using boto3."""

    def __init__(self, region: str = "us-east-1") -> None:
        self.region = region
        self._boto3 = _import_boto3()

    def is_configured(self) -> bool:
        """Check if AWS credentials are available."""
        try:
            session = self._boto3.Session(region_name=self.region)
            sts = session.client("sts")
            sts.get_caller_identity()
            return True
        except Exception:
            return False

    def discover_resources(self) -> list[ResourceSpec]:
        """Discover all supported AWS resources in the configured region."""
        session = self._boto3.Session(region_name=self.region)
        resources: list[ResourceSpec] = []

        resources.extend(self._discover_ec2(session))
        resources.extend(self._discover_rds(session))
        resources.extend(self._discover_s3(session))
        resources.extend(self._discover_lambda(session))
        resources.extend(self._discover_ebs(session))
        resources.extend(self._discover_elasticache(session))
        resources.extend(self._discover_dynamodb(session))
        resources.extend(self._discover_nat_gateways(session))
        resources.extend(self._discover_load_balancers(session))

        return resources

    def _discover_ec2(self, session: object) -> list[ResourceSpec]:
        """Discover running EC2 instances."""
        ec2 = session.client("ec2")  # type: ignore[union-attr]
        resources = []
        try:
            paginator = ec2.get_paginator("describe_instances")
            for page in paginator.paginate(
                Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
            ):
                for reservation in page["Reservations"]:
                    for inst in reservation["Instances"]:
                        instance_type = inst.get("InstanceType", "t3.micro")
                        spec = AWS_INSTANCE_TYPES.get(instance_type)
                        name = _get_tag(inst, "Name") or inst["InstanceId"]
                        resources.append(
                            ResourceSpec(
                                name=name,
                                resource_type=ResourceType.COMPUTE,
                                provider=CloudProvider.AWS,
                                region=self.region,
                                terraform_type="aws_instance",
                                instance_type=instance_type,
                                vcpus=spec.vcpus if spec else 2,
                                memory_gb=spec.memory_gb if spec else 8.0,
                                gpu_count=spec.gpu_count if spec else 0,
                                gpu_type=spec.gpu_type if spec else None,
                            )
                        )
        except Exception:
            pass
        return resources

    def _discover_rds(self, session: object) -> list[ResourceSpec]:
        """Discover RDS database instances."""
        rds = session.client("rds")  # type: ignore[union-attr]
        resources = []
        try:
            paginator = rds.get_paginator("describe_db_instances")
            for page in paginator.paginate():
                for db in page["DBInstances"]:
                    instance_class = db.get("DBInstanceClass", "db.t3.micro")
                    ec2_type = instance_class.removeprefix("db.")
                    spec = AWS_INSTANCE_TYPES.get(ec2_type)
                    resources.append(
                        ResourceSpec(
                            name=db.get("DBInstanceIdentifier", instance_class),
                            resource_type=ResourceType.DATABASE,
                            provider=CloudProvider.AWS,
                            region=self.region,
                            terraform_type="aws_db_instance",
                            instance_type=instance_class,
                            vcpus=spec.vcpus if spec else 2,
                            memory_gb=spec.memory_gb if spec else 8.0,
                            storage_gb=float(db.get("AllocatedStorage", 20)),
                            storage_type=StorageType.SSD,
                        )
                    )
        except Exception:
            pass
        return resources

    def _discover_s3(self, session: object) -> list[ResourceSpec]:
        """Discover S3 buckets."""
        s3 = session.client("s3")  # type: ignore[union-attr]
        resources = []
        try:
            resp = s3.list_buckets()
            for bucket in resp.get("Buckets", []):
                resources.append(
                    ResourceSpec(
                        name=bucket["Name"],
                        resource_type=ResourceType.STORAGE,
                        provider=CloudProvider.AWS,
                        region=self.region,
                        terraform_type="aws_s3_bucket",
                        storage_gb=100.0,  # estimate
                        storage_type=StorageType.SSD,
                    )
                )
        except Exception:
            pass
        return resources

    def _discover_lambda(self, session: object) -> list[ResourceSpec]:
        """Discover Lambda functions."""
        lam = session.client("lambda")  # type: ignore[union-attr]
        resources = []
        try:
            paginator = lam.get_paginator("list_functions")
            for page in paginator.paginate():
                for fn in page["Functions"]:
                    resources.append(
                        ResourceSpec(
                            name=fn["FunctionName"],
                            resource_type=ResourceType.SERVERLESS,
                            provider=CloudProvider.AWS,
                            region=self.region,
                            terraform_type="aws_lambda_function",
                            lambda_memory_mb=float(fn.get("MemorySize", 128)),
                            lambda_invocations_per_month=100000,  # estimate
                            lambda_avg_duration_ms=200.0,  # estimate
                        )
                    )
        except Exception:
            pass
        return resources

    def _discover_ebs(self, session: object) -> list[ResourceSpec]:
        """Discover EBS volumes."""
        ec2 = session.client("ec2")  # type: ignore[union-attr]
        resources = []
        try:
            paginator = ec2.get_paginator("describe_volumes")
            for page in paginator.paginate():
                for vol in page["Volumes"]:
                    vol_type = vol.get("VolumeType", "gp3")
                    storage_type = (
                        StorageType.HDD
                        if vol_type in ("sc1", "st1", "standard")
                        else StorageType.SSD
                    )
                    name = _get_tag(vol, "Name") or vol["VolumeId"]
                    resources.append(
                        ResourceSpec(
                            name=name,
                            resource_type=ResourceType.STORAGE,
                            provider=CloudProvider.AWS,
                            region=self.region,
                            terraform_type="aws_ebs_volume",
                            storage_gb=float(vol.get("Size", 20)),
                            storage_type=storage_type,
                        )
                    )
        except Exception:
            pass
        return resources

    def _discover_elasticache(self, session: object) -> list[ResourceSpec]:
        """Discover ElastiCache clusters."""
        ec = session.client("elasticache")  # type: ignore[union-attr]
        resources = []
        try:
            paginator = ec.get_paginator("describe_cache_clusters")
            for page in paginator.paginate():
                for cluster in page["CacheClusters"]:
                    node_type = cluster.get("CacheNodeType", "cache.t3.micro")
                    num_nodes = cluster.get("NumCacheNodes", 1)
                    spec = AWS_INSTANCE_TYPES.get(node_type)
                    vcpus = (spec.vcpus if spec else 2) * num_nodes
                    memory_gb = (spec.memory_gb if spec else 6.38) * num_nodes
                    resources.append(
                        ResourceSpec(
                            name=cluster.get("CacheClusterId", node_type),
                            resource_type=ResourceType.DATABASE,
                            provider=CloudProvider.AWS,
                            region=self.region,
                            terraform_type="aws_elasticache_cluster",
                            instance_type=node_type,
                            vcpus=vcpus,
                            memory_gb=memory_gb,
                        )
                    )
        except Exception:
            pass
        return resources

    def _discover_dynamodb(self, session: object) -> list[ResourceSpec]:
        """Discover DynamoDB tables."""
        ddb = session.client("dynamodb")  # type: ignore[union-attr]
        resources = []
        try:
            paginator = ddb.get_paginator("list_tables")
            for page in paginator.paginate():
                for table_name in page.get("TableNames", []):
                    desc = ddb.describe_table(TableName=table_name)["Table"]
                    billing = desc.get("BillingModeSummary", {}).get(
                        "BillingMode", "PROVISIONED"
                    )
                    if billing == "PAY_PER_REQUEST":
                        vcpus = 2
                    else:
                        tp = desc.get("ProvisionedThroughput", {})
                        read_cap = tp.get("ReadCapacityUnits", 5)
                        write_cap = tp.get("WriteCapacityUnits", 5)
                        vcpus = max(1, (read_cap + write_cap) // 1000)
                    resources.append(
                        ResourceSpec(
                            name=table_name,
                            resource_type=ResourceType.DATABASE,
                            provider=CloudProvider.AWS,
                            region=self.region,
                            terraform_type="aws_dynamodb_table",
                            vcpus=vcpus,
                            memory_gb=vcpus * 4.0,
                            storage_gb=10.0,  # estimate
                            storage_type=StorageType.SSD,
                        )
                    )
        except Exception:
            pass
        return resources

    def _discover_nat_gateways(self, session: object) -> list[ResourceSpec]:
        """Discover NAT Gateways."""
        ec2 = session.client("ec2")  # type: ignore[union-attr]
        resources = []
        try:
            resp = ec2.describe_nat_gateways(
                Filters=[{"Name": "state", "Values": ["available"]}]
            )
            for gw in resp.get("NatGateways", []):
                name = _get_tag(gw, "Name") or gw["NatGatewayId"]
                resources.append(
                    ResourceSpec(
                        name=name,
                        resource_type=ResourceType.NETWORKING,
                        provider=CloudProvider.AWS,
                        region=self.region,
                        terraform_type="aws_nat_gateway",
                        monthly_data_transfer_gb=500.0,  # estimate
                    )
                )
        except Exception:
            pass
        return resources

    def _discover_load_balancers(self, session: object) -> list[ResourceSpec]:
        """Discover Elastic Load Balancers."""
        elbv2 = session.client("elbv2")  # type: ignore[union-attr]
        resources = []
        try:
            paginator = elbv2.get_paginator("describe_load_balancers")
            for page in paginator.paginate():
                for lb in page["LoadBalancers"]:
                    resources.append(
                        ResourceSpec(
                            name=lb.get("LoadBalancerName", "load-balancer"),
                            resource_type=ResourceType.NETWORKING,
                            provider=CloudProvider.AWS,
                            region=self.region,
                            terraform_type="aws_lb",
                            monthly_data_transfer_gb=1000.0,  # estimate
                        )
                    )
        except Exception:
            pass
        return resources


def _get_tag(resource: dict[str, object], key: str) -> str:
    """Extract a tag value from an AWS resource dict."""
    tags = resource.get("Tags", [])
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, dict) and tag.get("Key") == key:
                return str(tag.get("Value", ""))
    return ""


def _import_boto3() -> object:
    """Import boto3 with a helpful error message."""
    try:
        import boto3

        return boto3
    except ImportError:
        raise ImportError(_IMPORT_MSG) from None
