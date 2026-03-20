"""Live cloud pricing client with caching and static fallback.

Fetches current pricing from:
- Azure Retail Prices API (no auth required)
- AWS public pricing filter endpoint (no auth required)
- GCP Cloud Billing Catalog API (requires API key)

Falls back to static pricing data when APIs are unavailable.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import httpx

from carbonshift.core.data.pricing import (
    AWS_ONDEMAND_HOURLY,
    AWS_REGION_MULTIPLIER,
    AWS_STORAGE_PRICING,
    AZURE_ONDEMAND_HOURLY,
    AZURE_REGION_MULTIPLIER,
    AZURE_STORAGE_PRICING,
    GCP_ONDEMAND_HOURLY,
    GCP_REGION_MULTIPLIER,
    GCP_STORAGE_PRICING,
)

DEFAULT_CACHE_TTL_SECONDS = 86400  # 24 hours


@dataclass
class PricingResult:
    """Result from a pricing lookup."""

    hourly_usd: float
    source: str  # "live" or "static"
    currency: str = "USD"


@dataclass
class _CacheEntry:
    hourly_usd: float
    fetched_at: float


@dataclass
class PricingClient:
    """Client for live cloud pricing APIs with caching and fallback.

    Usage:
        client = PricingClient()
        result = client.get_compute_hourly("aws", "us-east-1", "t3.micro")
        print(result.hourly_usd, result.source)
    """

    aws_pricing_region: str = ""
    gcp_billing_api_key: str = ""
    cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS
    _cache: dict[str, _CacheEntry] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if not self.aws_pricing_region:
            self.aws_pricing_region = os.environ.get("AWS_PRICING_REGION", "us-east-1")
        if not self.gcp_billing_api_key:
            self.gcp_billing_api_key = os.environ.get("GCP_BILLING_API_KEY", "")

    @property
    def is_configured(self) -> bool:
        """Whether at least one pricing API is available."""
        return True  # Azure requires no auth, always available

    def get_compute_hourly(
        self, provider: str, region: str, instance_type: str
    ) -> PricingResult:
        """Get hourly compute pricing for an instance type."""
        cache_key = f"compute:{provider}:{region}:{instance_type}"
        cached = self._check_cache(cache_key)
        if cached is not None:
            return PricingResult(hourly_usd=cached, source="live")

        live_price = None
        if provider == "azure":
            live_price = self._try_azure_compute(region, instance_type)
        elif provider == "aws":
            live_price = self._try_aws_compute(region, instance_type)
        elif provider == "gcp":
            live_price = self._try_gcp_compute(region, instance_type)

        if live_price is not None:
            self._cache[cache_key] = _CacheEntry(
                hourly_usd=live_price, fetched_at=time.time()
            )
            return PricingResult(hourly_usd=live_price, source="live")

        # Static fallback
        return self._static_compute_fallback(provider, region, instance_type)

    def get_storage_monthly(
        self, provider: str, region: str, storage_sku: str
    ) -> PricingResult:
        """Get monthly per-GB storage pricing."""
        cache_key = f"storage:{provider}:{region}:{storage_sku}"
        cached = self._check_cache(cache_key)
        if cached is not None:
            return PricingResult(hourly_usd=cached, source="live")

        live_price = None
        if provider == "azure":
            live_price = self._try_azure_storage(region, storage_sku)

        if live_price is not None:
            self._cache[cache_key] = _CacheEntry(
                hourly_usd=live_price, fetched_at=time.time()
            )
            return PricingResult(hourly_usd=live_price, source="live")

        return self._static_storage_fallback(provider, region, storage_sku)

    def _check_cache(self, key: str) -> float | None:
        """Return cached price if valid, else None."""
        entry = self._cache.get(key)
        if entry and (time.time() - entry.fetched_at) < self.cache_ttl_seconds:
            return entry.hourly_usd
        return None

    # -----------------------------------------------------------------------
    # Azure Retail Prices API (no auth needed)
    # -----------------------------------------------------------------------

    def _try_azure_compute(self, region: str, instance_type: str) -> float | None:
        """Fetch Azure VM pricing from the Retail Prices API."""
        # Map short region name to API armRegionName
        arm_region = _AZURE_REGION_TO_ARM.get(region, region)
        filter_str = (
            f"armRegionName eq '{arm_region}' "
            f"and armSkuName eq '{instance_type}' "
            f"and priceType eq 'Consumption' "
            f"and serviceName eq 'Virtual Machines'"
        )
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    "https://prices.azure.com/api/retail/prices",
                    params={"$filter": filter_str, "currencyCode": "USD"},
                )
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError):
            return None

        items = data.get("Items", [])
        # Prefer Linux pay-as-you-go
        for item in items:
            if "Windows" not in item.get("productName", ""):
                price = item.get("unitPrice") or item.get("retailPrice")
                if price and price > 0:
                    return float(price)
        return None

    def _try_azure_storage(self, region: str, storage_sku: str) -> float | None:
        """Fetch Azure storage pricing from the Retail Prices API."""
        arm_region = _AZURE_REGION_TO_ARM.get(region, region)
        filter_str = (
            f"armRegionName eq '{arm_region}' "
            f"and meterName eq 'LRS Provisioned' "
            f"and priceType eq 'Consumption' "
            f"and serviceName eq 'Storage'"
        )
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    "https://prices.azure.com/api/retail/prices",
                    params={"$filter": filter_str, "currencyCode": "USD"},
                )
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError):
            return None

        items = data.get("Items", [])
        for item in items:
            price = item.get("unitPrice") or item.get("retailPrice")
            if price and price > 0:
                return float(price)
        return None

    # -----------------------------------------------------------------------
    # AWS Pricing (public bulk JSON endpoint, no auth)
    # -----------------------------------------------------------------------

    def _try_aws_compute(self, region: str, instance_type: str) -> float | None:
        """Fetch AWS EC2 pricing from the public pricing endpoint."""
        aws_region_name = _AWS_REGION_TO_API.get(region)
        if aws_region_name is None:
            return None

        filters = (
            f"&filters=instanceType:{instance_type},"
            f"operatingSystem:Linux,"
            f"preInstalledSw:NA,"
            f"tenancy:Shared,"
            f"location:{aws_region_name}"
        )
        url = f"https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/region_index.json"
        # Use the simpler filter-based approach
        try:
            with httpx.Client(timeout=10.0) as client:
                # Try the bulk pricing API for the region
                region_url = (
                    f"https://pricing.us-east-1.amazonaws.com"
                    f"/offers/v1.0/aws/AmazonEC2/current/{region}/index.json"
                )
                resp = client.get(region_url, follow_redirects=True)
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError):
            return None

        # Search through products for matching instance type
        products = data.get("products", {})
        for sku, product in products.items():
            attrs = product.get("attributes", {})
            if (
                attrs.get("instanceType") == instance_type
                and attrs.get("operatingSystem") == "Linux"
                and attrs.get("preInstalledSw") == "NA"
                and attrs.get("tenancy") == "Shared"
            ):
                # Find the on-demand price
                terms = data.get("terms", {}).get("OnDemand", {}).get(sku, {})
                for term in terms.values():
                    for dimension in term.get("priceDimensions", {}).values():
                        price_str = dimension.get("pricePerUnit", {}).get("USD", "0")
                        price = float(price_str)
                        if price > 0:
                            return price
        return None

    # -----------------------------------------------------------------------
    # GCP Cloud Billing Catalog API
    # -----------------------------------------------------------------------

    def _try_gcp_compute(self, region: str, instance_type: str) -> float | None:
        """Fetch GCP Compute Engine pricing from the Cloud Billing API."""
        if not self.gcp_billing_api_key:
            return None

        # GCP pricing API requires the machine type family
        # This is a simplified approach using the SKU listing
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    "https://cloudbilling.googleapis.com/v1/services/6F81-5844-456A/skus",
                    params={
                        "key": self.gcp_billing_api_key,
                        "currencyCode": "USD",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError):
            return None

        # Search for matching SKU
        skus = data.get("skus", [])
        for sku in skus:
            desc = sku.get("description", "").lower()
            category = sku.get("category", {})
            if (
                instance_type.split("-")[0] in desc
                and category.get("resourceFamily") == "Compute"
                and category.get("usageType") == "OnDemand"
            ):
                regions = []
                for sr in sku.get("serviceRegions", []):
                    regions.append(sr)
                if region in regions:
                    pricing_info = sku.get("pricingInfo", [])
                    if pricing_info:
                        expr = pricing_info[0].get("pricingExpression", {})
                        rates = expr.get("tieredRates", [])
                        if rates:
                            nanos = rates[0].get("unitPrice", {}).get("nanos", 0)
                            units = int(rates[0].get("unitPrice", {}).get("units", "0"))
                            return units + nanos / 1e9
        return None

    # -----------------------------------------------------------------------
    # Static fallbacks
    # -----------------------------------------------------------------------

    def _static_compute_fallback(
        self, provider: str, region: str, instance_type: str
    ) -> PricingResult:
        """Fall back to static pricing data."""
        if provider == "aws":
            hourly = AWS_ONDEMAND_HOURLY.get(instance_type, 0.0)
            multiplier = AWS_REGION_MULTIPLIER.get(region, 1.10)
            return PricingResult(hourly_usd=hourly * multiplier, source="static")
        elif provider == "azure":
            hourly = AZURE_ONDEMAND_HOURLY.get(instance_type, 0.0)
            multiplier = AZURE_REGION_MULTIPLIER.get(region, 1.10)
            return PricingResult(hourly_usd=hourly * multiplier, source="static")
        elif provider == "gcp":
            hourly = GCP_ONDEMAND_HOURLY.get(instance_type, 0.0)
            multiplier = GCP_REGION_MULTIPLIER.get(region, 1.10)
            return PricingResult(hourly_usd=hourly * multiplier, source="static")
        return PricingResult(hourly_usd=0.0, source="static")

    def _static_storage_fallback(
        self, provider: str, region: str, storage_sku: str
    ) -> PricingResult:
        """Fall back to static storage pricing."""
        if provider == "aws":
            rate = AWS_STORAGE_PRICING.get(storage_sku, 0.08)
            return PricingResult(hourly_usd=rate, source="static")
        elif provider == "azure":
            rate = AZURE_STORAGE_PRICING.get(storage_sku, 0.075)
            return PricingResult(hourly_usd=rate, source="static")
        elif provider == "gcp":
            rate = GCP_STORAGE_PRICING.get(storage_sku, 0.10)
            return PricingResult(hourly_usd=rate, source="static")
        return PricingResult(hourly_usd=0.0, source="static")

    def clear_cache(self) -> None:
        """Clear the pricing cache."""
        self._cache.clear()


# Azure region short names to ARM API region names
_AZURE_REGION_TO_ARM: dict[str, str] = {
    "eastus": "eastus",
    "eastus2": "eastus2",
    "westus": "westus",
    "westus2": "westus2",
    "centralus": "centralus",
    "canadacentral": "canadacentral",
    "northeurope": "northeurope",
    "westeurope": "westeurope",
    "uksouth": "uksouth",
    "francecentral": "francecentral",
    "germanywestcentral": "germanywestcentral",
    "swedencentral": "swedencentral",
    "norwayeast": "norwayeast",
    "japaneast": "japaneast",
    "australiaeast": "australiaeast",
    "centralindia": "centralindia",
    "brazilsouth": "brazilsouth",
}

# AWS region codes to pricing API location names
_AWS_REGION_TO_API: dict[str, str] = {
    "us-east-1": "US East (N. Virginia)",
    "us-east-2": "US East (Ohio)",
    "us-west-1": "US West (N. California)",
    "us-west-2": "US West (Oregon)",
    "ca-central-1": "Canada (Central)",
    "eu-central-1": "EU (Frankfurt)",
    "eu-west-1": "EU (Ireland)",
    "eu-west-2": "EU (London)",
    "eu-west-3": "EU (Paris)",
    "eu-north-1": "EU (Stockholm)",
    "ap-northeast-1": "Asia Pacific (Tokyo)",
    "ap-northeast-2": "Asia Pacific (Seoul)",
    "ap-southeast-1": "Asia Pacific (Singapore)",
    "ap-southeast-2": "Asia Pacific (Sydney)",
    "ap-south-1": "Asia Pacific (Mumbai)",
    "sa-east-1": "South America (Sao Paulo)",
}
