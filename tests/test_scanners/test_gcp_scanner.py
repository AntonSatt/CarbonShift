"""Tests for the GCP cloud scanner."""

from unittest.mock import MagicMock, patch

import pytest

from carbonshift.core.models import CloudProvider, ResourceType


class TestGCPScanner:
    def test_not_configured_without_project(self):
        with patch.dict(
            "sys.modules",
            {
                "google": MagicMock(),
                "google.cloud": MagicMock(),
                "google.cloud.compute_v1": MagicMock(),
            },
        ):
            from carbonshift.scanners.gcp_scanner import GCPScanner

            scanner = GCPScanner(project="")
            assert not scanner.is_configured()

    def test_normalize_location(self):
        with patch.dict(
            "sys.modules",
            {
                "google": MagicMock(),
                "google.cloud": MagicMock(),
                "google.cloud.compute_v1": MagicMock(),
            },
        ):
            from carbonshift.scanners.gcp_scanner import _normalize_gcp_location

            assert _normalize_gcp_location("us") == "us-central1"
            assert _normalize_gcp_location("eu") == "europe-west1"
            assert _normalize_gcp_location("asia") == "asia-east1"
            assert _normalize_gcp_location("us-central1") == "us-central1"
