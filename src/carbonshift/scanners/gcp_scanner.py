"""GCP account scanner — discover running resources via Google Cloud SDK.

Requires: pip install 'carbonshift[gcp]'
Auth: Uses Application Default Credentials. Set GOOGLE_PROJECT env var.
"""

from __future__ import annotations

import os

from carbonshift.core.data.instance_types import GCP_INSTANCE_TYPES
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
    StorageType,
)
from carbonshift.scanners.base import CloudScannerBase

_IMPORT_MSG = (
    "Google Cloud SDK is required for GCP scanning. Install it with: pip install 'carbonshift[gcp]'"
)


class GCPScanner(CloudScannerBase):
    """Discover running GCP resources using the Google Cloud SDK."""

    def __init__(self, project: str = "", region: str = "") -> None:
        self.project = project or os.environ.get("GOOGLE_PROJECT", "")
        self.region = region  # optional — scans all regions if empty
        _check_gcp_imports()

    def is_configured(self) -> bool:
        """Check if GCP credentials and project are available."""
        if not self.project:
            return False
        try:
            from google.auth import default

            credentials, project = default()
            return credentials is not None
        except Exception:
            return False

    def discover_resources(self) -> list[ResourceSpec]:
        """Discover all supported GCP resources in the project."""
        resources: list[ResourceSpec] = []

        resources.extend(self._discover_compute_instances())
        resources.extend(self._discover_disks())
        resources.extend(self._discover_storage_buckets())
        resources.extend(self._discover_cloud_sql())

        return resources

    def _discover_compute_instances(self) -> list[ResourceSpec]:
        """Discover running Compute Engine instances."""
        resources = []
        try:
            from google.cloud.compute_v1 import InstancesClient
            from google.cloud.compute_v1.types import AggregatedListInstancesRequest

            client = InstancesClient()
            request = AggregatedListInstancesRequest(project=self.project)

            for zone, response in client.aggregated_list(request=request):
                if not response.instances:
                    continue
                # Extract region from zone (e.g., us-central1-a -> us-central1)
                region = "-".join(zone.split("/")[-1].split("-")[:-1])
                if self.region and region != self.region:
                    continue
                for inst in response.instances:
                    if inst.status != "RUNNING":
                        continue
                    # Extract machine type name from URL
                    machine_type = (
                        inst.machine_type.split("/")[-1] if inst.machine_type else "e2-standard-2"
                    )
                    spec = GCP_INSTANCE_TYPES.get(machine_type)
                    resources.append(
                        ResourceSpec(
                            name=inst.name or machine_type,
                            resource_type=ResourceType.COMPUTE,
                            provider=CloudProvider.GCP,
                            region=region,
                            terraform_type="google_compute_instance",
                            instance_type=machine_type,
                            vcpus=spec.vcpus if spec else 2,
                            memory_gb=spec.memory_gb if spec else 8.0,
                            gpu_count=spec.gpu_count if spec else 0,
                            gpu_type=spec.gpu_type if spec else None,
                        )
                    )
        except Exception:
            pass
        return resources

    def _discover_disks(self) -> list[ResourceSpec]:
        """Discover Persistent Disks."""
        resources = []
        try:
            from google.cloud.compute_v1 import DisksClient
            from google.cloud.compute_v1.types import AggregatedListDisksRequest

            client = DisksClient()
            request = AggregatedListDisksRequest(project=self.project)

            for zone, response in client.aggregated_list(request=request):
                if not response.disks:
                    continue
                region = "-".join(zone.split("/")[-1].split("-")[:-1])
                if self.region and region != self.region:
                    continue
                for disk in response.disks:
                    disk_type = (disk.type_ or "").split("/")[-1]
                    storage_type = (
                        StorageType.HDD if "standard" in disk_type.lower() else StorageType.SSD
                    )
                    resources.append(
                        ResourceSpec(
                            name=disk.name or "persistent-disk",
                            resource_type=ResourceType.STORAGE,
                            provider=CloudProvider.GCP,
                            region=region,
                            terraform_type="google_compute_disk",
                            storage_gb=float(disk.size_gb) if disk.size_gb else 100.0,
                            storage_type=storage_type,
                        )
                    )
        except Exception:
            pass
        return resources

    def _discover_storage_buckets(self) -> list[ResourceSpec]:
        """Discover Cloud Storage buckets."""
        resources = []
        try:
            from google.cloud.storage import Client as StorageClient

            client = StorageClient(project=self.project)
            for bucket in client.list_buckets():
                location = (bucket.location or "US").lower()
                # Map multi-region to a specific region for estimation
                region = _normalize_gcp_location(location)
                resources.append(
                    ResourceSpec(
                        name=bucket.name,
                        resource_type=ResourceType.STORAGE,
                        provider=CloudProvider.GCP,
                        region=region,
                        terraform_type="google_storage_bucket",
                        storage_gb=100.0,  # estimate
                        storage_type=StorageType.SSD,
                    )
                )
        except Exception:
            pass
        return resources

    def _discover_cloud_sql(self) -> list[ResourceSpec]:
        """Discover Cloud SQL instances."""
        resources = []
        try:
            from google.cloud.sql_v1 import SqlInstancesServiceClient

            client = SqlInstancesServiceClient()
            instances = client.list(project=self.project)
            for inst in instances.items:
                region = inst.region or "us-central1"
                if self.region and region != self.region:
                    continue
                tier = inst.settings.tier if inst.settings else "db-n1-standard-1"
                # Map Cloud SQL tier to machine type
                machine_type = tier.removeprefix("db-")
                spec = GCP_INSTANCE_TYPES.get(machine_type)
                resources.append(
                    ResourceSpec(
                        name=inst.name or tier,
                        resource_type=ResourceType.DATABASE,
                        provider=CloudProvider.GCP,
                        region=region,
                        terraform_type="google_sql_database_instance",
                        instance_type=machine_type,
                        vcpus=spec.vcpus if spec else 2,
                        memory_gb=spec.memory_gb if spec else 8.0,
                        storage_gb=float(inst.settings.data_disk_size_gb)
                        if inst.settings and inst.settings.data_disk_size_gb
                        else 20.0,
                        storage_type=StorageType.SSD,
                    )
                )
        except Exception:
            pass
        return resources


def _normalize_gcp_location(location: str) -> str:
    """Normalize GCP multi-region locations to a specific region."""
    multi_region_map = {
        "us": "us-central1",
        "eu": "europe-west1",
        "asia": "asia-east1",
    }
    return multi_region_map.get(location, location)


def _check_gcp_imports() -> None:
    """Verify Google Cloud SDK packages are installed."""
    try:
        import google.cloud.compute_v1  # noqa: F401
    except ImportError:
        raise ImportError(_IMPORT_MSG) from None
