"""Tests for the Electricity Maps client."""

import time
from unittest.mock import MagicMock, patch

from carbonshift.core.clients.electricity_maps import (
    ElectricityMapsClient,
    _CacheEntry,
)


class TestElectricityMapsClient:
    def test_not_configured_without_key(self):
        with patch.dict("os.environ", {}, clear=True):
            client = ElectricityMapsClient(api_key="")
            # Force re-init to pick up empty env
            client.api_key = ""
            assert not client.is_configured

    def test_configured_with_key(self):
        client = ElectricityMapsClient(api_key="test-key")
        assert client.is_configured

    def test_static_fallback_when_no_key(self):
        client = ElectricityMapsClient(api_key="")
        client.api_key = ""
        result = client.get_intensity("aws", "eu-central-1")
        assert result.source == "static"
        assert result.intensity_gco2_per_kwh > 0

    def test_static_fallback_unknown_region_raises(self):
        client = ElectricityMapsClient(api_key="")
        client.api_key = ""
        import pytest

        with pytest.raises(ValueError, match="No grid intensity data"):
            client.get_intensity("aws", "nonexistent-region-99")

    def test_cache_hit(self):
        client = ElectricityMapsClient(api_key="test-key")
        # Pre-populate cache
        client._cache["DE"] = _CacheEntry(
            intensity=250.0,
            zone="DE",
            updated_at="2026-03-15T10:00:00Z",
            fetched_at=time.time(),
        )
        result = client.get_intensity("aws", "eu-central-1")
        assert result.source == "live"
        assert result.intensity_gco2_per_kwh == 250.0
        assert result.zone == "DE"

    def test_cache_expired_falls_back_to_static(self):
        client = ElectricityMapsClient(api_key="test-key", cache_ttl_seconds=1)
        # Expired cache entry
        client._cache["DE"] = _CacheEntry(
            intensity=250.0,
            zone="DE",
            updated_at="2026-03-15T10:00:00Z",
            fetched_at=time.time() - 100,  # expired
        )
        # Mock the HTTP call to fail
        with patch("carbonshift.core.clients.electricity_maps.httpx") as mock_httpx:
            mock_httpx.Client.return_value.__enter__ = MagicMock(
                side_effect=Exception("network error")
            )
            mock_httpx.HTTPError = Exception
            result = client.get_intensity("aws", "eu-central-1")
            # Should fall back to static
            assert result.source == "static"

    def test_unmapped_region_falls_back(self):
        client = ElectricityMapsClient(api_key="test-key")
        # af-south-1 may not be in the zone mapping
        result = client.get_intensity("aws", "af-south-1")
        assert result.source == "static"

    def test_clear_cache(self):
        client = ElectricityMapsClient(api_key="test-key")
        client._cache["DE"] = _CacheEntry(
            intensity=250.0, zone="DE", updated_at="", fetched_at=time.time()
        )
        assert len(client._cache) == 1
        client.clear_cache()
        assert len(client._cache) == 0
