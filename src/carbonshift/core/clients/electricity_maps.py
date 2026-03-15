"""Electricity Maps API client for real-time grid carbon intensity.

Free tier available for open-source projects.
API docs: https://static.electricitymaps.com/api/docs/index.html

Falls back to static grid intensity data when the API is unavailable
or no API key is configured.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import httpx

from carbonshift.core.data.grid_intensity import GRID_INTENSITY

# Maps (provider, region) to Electricity Maps zone codes.
# Zones use ISO country codes or more specific sub-zone identifiers.
_REGION_TO_ZONE: dict[tuple[str, str], str] = {
    # AWS — US
    ("aws", "us-east-1"): "US-MIDA-PJM",
    ("aws", "us-east-2"): "US-MIDW-MISO",
    ("aws", "us-west-1"): "US-CAL-CISO",
    ("aws", "us-west-2"): "US-NW-PACW",
    # AWS — Europe
    ("aws", "eu-central-1"): "DE",
    ("aws", "eu-central-2"): "DE",
    ("aws", "eu-west-1"): "IE",
    ("aws", "eu-west-2"): "GB",
    ("aws", "eu-west-3"): "FR",
    ("aws", "eu-north-1"): "SE",
    ("aws", "eu-south-1"): "IT-NO",
    ("aws", "eu-south-2"): "ES",
    # AWS — Asia Pacific
    ("aws", "ap-northeast-1"): "JP-TK",
    ("aws", "ap-northeast-2"): "KR",
    ("aws", "ap-northeast-3"): "JP-KN",
    ("aws", "ap-southeast-1"): "SG",
    ("aws", "ap-southeast-2"): "AU-NSW",
    ("aws", "ap-south-1"): "IN-WE",
    # AWS — Other
    ("aws", "ca-central-1"): "CA-QC",
    ("aws", "sa-east-1"): "BR-CS",
    # GCP
    ("gcp", "us-central1"): "US-MIDW-MISO",
    ("gcp", "us-east1"): "US-SE-SOCO",
    ("gcp", "us-east4"): "US-MIDA-PJM",
    ("gcp", "us-west1"): "US-NW-PACW",
    ("gcp", "europe-west1"): "BE",
    ("gcp", "europe-west2"): "GB",
    ("gcp", "europe-west3"): "DE",
    ("gcp", "europe-west4"): "NL",
    ("gcp", "europe-north1"): "FI",
    ("gcp", "asia-east1"): "TW",
    ("gcp", "asia-northeast1"): "JP-TK",
    ("gcp", "australia-southeast1"): "AU-NSW",
    # Azure
    ("azure", "eastus"): "US-MIDA-PJM",
    ("azure", "eastus2"): "US-MIDA-PJM",
    ("azure", "westus"): "US-CAL-CISO",
    ("azure", "westus2"): "US-NW-PACW",
    ("azure", "westeurope"): "NL",
    ("azure", "northeurope"): "IE",
    ("azure", "uksouth"): "GB",
    ("azure", "germanywestcentral"): "DE",
    ("azure", "swedencentral"): "SE",
    ("azure", "francecentral"): "FR",
    ("azure", "japaneast"): "JP-TK",
    ("azure", "australiaeast"): "AU-NSW",
    ("azure", "canadacentral"): "CA-ON",
}

BASE_URL = "https://api.electricitymap.org/v3"
DEFAULT_CACHE_TTL_SECONDS = 3600  # 1 hour


@dataclass
class CarbonIntensityResult:
    """Result from a carbon intensity lookup."""

    intensity_gco2_per_kwh: float
    source: str  # "live" or "static"
    zone: str = ""
    updated_at: str = ""


@dataclass
class _CacheEntry:
    intensity: float
    zone: str
    updated_at: str
    fetched_at: float


@dataclass
class ElectricityMapsClient:
    """Client for the Electricity Maps API with caching and fallback.

    Usage:
        client = ElectricityMapsClient()  # uses ELECTRICITY_MAPS_API_KEY env var
        result = client.get_intensity("aws", "eu-central-1")
        print(result.intensity_gco2_per_kwh, result.source)
    """

    api_key: str = ""
    cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS
    _cache: dict[str, _CacheEntry] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if not self.api_key:
            self.api_key = os.environ.get("ELECTRICITY_MAPS_API_KEY", "")

    @property
    def is_configured(self) -> bool:
        """Whether an API key is available."""
        return bool(self.api_key)

    def get_intensity(
        self, provider: str, region: str
    ) -> CarbonIntensityResult:
        """Get carbon intensity for a cloud region.

        Tries the live API first (if configured), falls back to static data.
        """
        if self.is_configured:
            live = self._try_live(provider, region)
            if live is not None:
                return live

        # Fallback to static data
        return self._static_fallback(provider, region)

    def _try_live(
        self, provider: str, region: str
    ) -> CarbonIntensityResult | None:
        """Try to fetch live data, return None on any failure."""
        zone = _REGION_TO_ZONE.get((provider, region))
        if zone is None:
            return None

        # Check cache
        cached = self._cache.get(zone)
        if cached and (time.time() - cached.fetched_at) < self.cache_ttl_seconds:
            return CarbonIntensityResult(
                intensity_gco2_per_kwh=cached.intensity,
                source="live",
                zone=cached.zone,
                updated_at=cached.updated_at,
            )

        # Fetch from API
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(
                    f"{BASE_URL}/carbon-intensity/latest",
                    params={"zone": zone},
                    headers={"auth-token": self.api_key},
                )
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, KeyError, ValueError):
            return None

        intensity = data.get("carbonIntensity")
        if intensity is None:
            return None

        # Cache the result
        updated_at = data.get("updatedAt", "")
        self._cache[zone] = _CacheEntry(
            intensity=float(intensity),
            zone=zone,
            updated_at=updated_at,
            fetched_at=time.time(),
        )

        return CarbonIntensityResult(
            intensity_gco2_per_kwh=float(intensity),
            source="live",
            zone=zone,
            updated_at=updated_at,
        )

    def _static_fallback(
        self, provider: str, region: str
    ) -> CarbonIntensityResult:
        """Return static grid intensity data."""
        provider_data = GRID_INTENSITY.get(provider, {})
        intensity = provider_data.get(region)
        if intensity is None:
            raise ValueError(
                f"No grid intensity data for {provider} region '{region}'"
            )
        return CarbonIntensityResult(
            intensity_gco2_per_kwh=intensity,
            source="static",
        )

    def clear_cache(self) -> None:
        """Clear the intensity cache."""
        self._cache.clear()
