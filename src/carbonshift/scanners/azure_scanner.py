"""Azure account scanner — discover running resources via Azure SDK.

Requires: pip install 'carbonshift[azure]'
Auth: Uses DefaultAzureCredential. Set AZURE_SUBSCRIPTION_ID env var.
"""

from __future__ import annotations

import os

from carbonshift.core.data.instance_types import AZURE_INSTANCE_TYPES
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
    StorageType,
)
from carbonshift.scanners.base import CloudScannerBase

_IMPORT_MSG = (
    "Azure SDK is required for Azure scanning. "
    "Install it with: pip install 'carbonshift[azure]'"
)


class AzureScanner(CloudScannerBase):
    """Discover running Azure resources using the Azure SDK."""

    def __init__(self, subscription_id: str = "") -> None:
        self.subscription_id = subscription_id or os.environ.get(
            "AZURE_SUBSCRIPTION_ID", ""
        )
        _check_azure_imports()

    def is_configured(self) -> bool:
        """Check if Azure credentials and subscription are available."""
        if not self.subscription_id:
            return False
        try:
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential()
            # Attempt to get a token to verify credentials
            credential.get_token("https://management.azure.com/.default")
            return True
        except Exception:
            return False

    def discover_resources(self) -> list[ResourceSpec]:
        """Discover all supported Azure resources in the subscription."""
        from azure.identity import DefaultAzureCredential
        from azure.mgmt.compute import ComputeManagementClient
        from azure.mgmt.resource import ResourceManagementClient

        credential = DefaultAzureCredential()
        resources: list[ResourceSpec] = []

        resources.extend(self._discover_vms(credential))
        resources.extend(self._discover_disks(credential))
        resources.extend(self._discover_storage_accounts(credential))

        return resources

    def _discover_vms(self, credential: object) -> list[ResourceSpec]:
        """Discover running Virtual Machines."""
        from azure.mgmt.compute import ComputeManagementClient

        compute = ComputeManagementClient(credential, self.subscription_id)  # type: ignore[arg-type]
        resources = []
        try:
            for vm in compute.virtual_machines.list_all():
                vm_size = vm.hardware_profile.vm_size if vm.hardware_profile else "Standard_D2s_v5"
                spec = AZURE_INSTANCE_TYPES.get(vm_size)
                # Extract region from location
                region = (vm.location or "eastus").replace(" ", "").lower()
                resources.append(
                    ResourceSpec(
                        name=vm.name or vm_size,
                        resource_type=ResourceType.COMPUTE,
                        provider=CloudProvider.AZURE,
                        region=region,
                        terraform_type="azurerm_linux_virtual_machine",
                        instance_type=vm_size,
                        vcpus=spec.vcpus if spec else 2,
                        memory_gb=spec.memory_gb if spec else 8.0,
                    )
                )
        except Exception:
            pass
        return resources

    def _discover_disks(self, credential: object) -> list[ResourceSpec]:
        """Discover Managed Disks."""
        from azure.mgmt.compute import ComputeManagementClient

        compute = ComputeManagementClient(credential, self.subscription_id)  # type: ignore[arg-type]
        resources = []
        try:
            for disk in compute.disks.list():
                region = (disk.location or "eastus").replace(" ", "").lower()
                size_gb = disk.disk_size_gb or 128
                sku = disk.sku.name if disk.sku else "StandardSSD_LRS"
                storage_type = StorageType.HDD if "Standard_LRS" == sku else StorageType.SSD
                resources.append(
                    ResourceSpec(
                        name=disk.name or "managed-disk",
                        resource_type=ResourceType.STORAGE,
                        provider=CloudProvider.AZURE,
                        region=region,
                        terraform_type="azurerm_managed_disk",
                        storage_gb=float(size_gb),
                        storage_type=storage_type,
                    )
                )
        except Exception:
            pass
        return resources

    def _discover_storage_accounts(self, credential: object) -> list[ResourceSpec]:
        """Discover Storage Accounts."""
        try:
            from azure.mgmt.storage import StorageManagementClient

            storage = StorageManagementClient(credential, self.subscription_id)  # type: ignore[arg-type]
            resources = []
            for account in storage.storage_accounts.list():
                region = (account.location or "eastus").replace(" ", "").lower()
                resources.append(
                    ResourceSpec(
                        name=account.name or "storage-account",
                        resource_type=ResourceType.STORAGE,
                        provider=CloudProvider.AZURE,
                        region=region,
                        terraform_type="azurerm_storage_account",
                        storage_gb=100.0,  # estimate — Azure doesn't expose this directly
                        storage_type=StorageType.SSD,
                    )
                )
            return resources
        except Exception:
            return []


def _check_azure_imports() -> None:
    """Verify Azure SDK packages are installed."""
    try:
        import azure.identity  # noqa: F401
        import azure.mgmt.compute  # noqa: F401
        import azure.mgmt.resource  # noqa: F401
    except ImportError:
        raise ImportError(_IMPORT_MSG) from None
