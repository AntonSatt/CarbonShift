"""Tests for the live pricing client."""

import time
from unittest.mock import MagicMock, patch

from carbonshift.core.clients.pricing import (
    PricingClient,
    _CacheEntry,
)


class TestPricingClient:
    def test_is_configured_always_true(self):
        """Azure needs no auth, so client is always configured."""
        client = PricingClient()
        assert client.is_configured

    def test_returns_price_aws(self):
        """Returns a valid price for known AWS instances (live or static)."""
        client = PricingClient()
        result = client.get_compute_hourly("aws", "us-east-1", "t3.micro")
        assert result.source in ("static", "live")
        assert result.hourly_usd > 0

    def test_returns_price_azure(self):
        client = PricingClient()
        result = client.get_compute_hourly("azure", "eastus", "Standard_D2s_v5")
        assert result.source in ("static", "live")
        assert result.hourly_usd > 0

    def test_returns_price_gcp(self):
        client = PricingClient()
        result = client.get_compute_hourly("gcp", "us-central1", "e2-standard-2")
        assert result.source in ("static", "live")
        assert result.hourly_usd > 0

    def test_static_fallback_unknown_instance(self):
        """Unknown instance types fall back to static with zero price."""
        client = PricingClient()
        # Mock HTTP to fail so we don't accidentally get a live result
        with patch("carbonshift.core.clients.pricing.httpx") as mock_httpx:
            mock_httpx.Client.return_value.__enter__ = MagicMock(
                side_effect=Exception("no network")
            )
            mock_httpx.HTTPError = Exception
            result = client.get_compute_hourly("aws", "us-east-1", "nonexistent.99xlarge")
            assert result.source == "static"
            assert result.hourly_usd == 0.0

    def test_cache_hit(self):
        client = PricingClient()
        cache_key = "compute:aws:us-east-1:t3.micro"
        client._cache[cache_key] = _CacheEntry(
            hourly_usd=0.05,
            fetched_at=time.time(),
        )
        result = client.get_compute_hourly("aws", "us-east-1", "t3.micro")
        assert result.source == "live"
        assert result.hourly_usd == 0.05

    def test_cache_expired_falls_back(self):
        client = PricingClient(cache_ttl_seconds=1)
        cache_key = "compute:aws:us-east-1:t3.micro"
        client._cache[cache_key] = _CacheEntry(
            hourly_usd=0.05,
            fetched_at=time.time() - 100,  # expired
        )
        # Mock HTTP to fail so live API doesn't succeed
        with patch("carbonshift.core.clients.pricing.httpx") as mock_httpx:
            mock_httpx.Client.return_value.__enter__ = MagicMock(
                side_effect=Exception("no network")
            )
            mock_httpx.HTTPError = Exception
            result = client.get_compute_hourly("aws", "us-east-1", "t3.micro")
            assert result.source == "static"

    def test_clear_cache(self):
        client = PricingClient()
        client._cache["test"] = _CacheEntry(hourly_usd=1.0, fetched_at=time.time())
        assert len(client._cache) == 1
        client.clear_cache()
        assert len(client._cache) == 0

    def test_storage_static_fallback(self):
        client = PricingClient()
        result = client.get_storage_monthly("aws", "us-east-1", "gp3")
        assert result.source == "static"
        assert result.hourly_usd > 0

    def test_azure_live_pricing_success(self):
        """Test Azure live pricing with mocked HTTP response."""
        client = PricingClient()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "Items": [
                {
                    "productName": "Virtual Machines D Series v5",
                    "unitPrice": 0.096,
                    "retailPrice": 0.096,
                }
            ]
        }
        mock_response.raise_for_status = MagicMock()

        with patch("carbonshift.core.clients.pricing.httpx") as mock_httpx:
            mock_client = MagicMock()
            mock_client.get.return_value = mock_response
            mock_httpx.Client.return_value.__enter__ = MagicMock(return_value=mock_client)
            mock_httpx.Client.return_value.__exit__ = MagicMock(return_value=False)
            mock_httpx.HTTPError = Exception

            result = client.get_compute_hourly("azure", "eastus", "Standard_D2s_v5")
            assert result.source == "live"
            assert result.hourly_usd == 0.096

    def test_azure_live_pricing_failure_falls_back(self):
        """Test that Azure API failure falls back to static."""
        client = PricingClient()

        with patch("carbonshift.core.clients.pricing.httpx") as mock_httpx:
            mock_httpx.Client.return_value.__enter__ = MagicMock(
                side_effect=Exception("network error")
            )
            mock_httpx.HTTPError = Exception

            result = client.get_compute_hourly("azure", "eastus", "Standard_D2s_v5")
            assert result.source == "static"

    def test_env_var_config(self):
        with patch.dict(
            "os.environ", {"AWS_PRICING_REGION": "eu-west-1", "GCP_BILLING_API_KEY": "test-key"}
        ):
            client = PricingClient()
            assert client.aws_pricing_region == "eu-west-1"
            assert client.gcp_billing_api_key == "test-key"
