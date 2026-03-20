"""Tests for the Azure cloud scanner."""

from unittest.mock import MagicMock, patch

import pytest

from carbonshift.core.models import CloudProvider, ResourceType


class TestAzureScanner:
    def test_not_configured_without_subscription(self):
        with patch.dict(
            "sys.modules",
            {
                "azure": MagicMock(),
                "azure.identity": MagicMock(),
                "azure.mgmt": MagicMock(),
                "azure.mgmt.compute": MagicMock(),
                "azure.mgmt.resource": MagicMock(),
            },
        ):
            from carbonshift.scanners.azure_scanner import AzureScanner

            scanner = AzureScanner(subscription_id="")
            assert not scanner.is_configured()

    def test_configured_with_subscription_and_creds(self):
        mock_azure_identity = MagicMock()
        mock_credential = MagicMock()
        mock_azure_identity.DefaultAzureCredential.return_value = mock_credential

        with patch.dict(
            "sys.modules",
            {
                "azure": MagicMock(),
                "azure.identity": mock_azure_identity,
                "azure.mgmt": MagicMock(),
                "azure.mgmt.compute": MagicMock(),
                "azure.mgmt.resource": MagicMock(),
            },
        ):
            from carbonshift.scanners.azure_scanner import AzureScanner

            scanner = AzureScanner(subscription_id="sub-123")
            assert scanner.is_configured()
