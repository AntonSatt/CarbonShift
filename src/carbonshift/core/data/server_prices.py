"""List prices for servers, per type and region.

All but Google are fetched by scripts/update_prices.py. Google needs a key, so its prices
are still approximate: a baseline from pricing.py, adjusted per region.
"""

import json
from importlib.resources import files

from carbonshift.core.data.pricing import GCP_ONDEMAND_HOURLY, GCP_REGION_MULTIPLIER
from carbonshift.core.models import PriceSource

_FETCHED = json.loads(
    files("carbonshift.core.data").joinpath("prices/servers.json").read_text("utf-8")
)
_FETCHED_HOURLY: dict[str, dict[str, dict[str, float]]] = {
    provider: data["hourly"] for provider, data in _FETCHED.items()
}

# Server types of the providers whose price list also describes them
FETCHED_TYPES: dict[str, dict[str, dict[str, float]]] = {
    provider: data["types"] for provider, data in _FETCHED.items() if "types" in data
}

PRICE_SOURCES: dict[str, PriceSource] = {
    **{provider: PriceSource(**data["source"]) for provider, data in _FETCHED.items()},
    "gcp": PriceSource(
        name="Google Cloud, approximate",
        url="https://cloud.google.com/compute/all-pricing",
        approximate=True,
    ),
}


def hourly_price(provider: str, server_type: str, region: str) -> float | None:
    """US dollars per hour for Linux on demand, or None when it is not sold there."""
    if provider in _FETCHED_HOURLY:
        return _FETCHED_HOURLY[provider].get(server_type, {}).get(region)
    base = GCP_ONDEMAND_HOURLY.get(server_type)
    return None if base is None else base * GCP_REGION_MULTIPLIER.get(region, 1.10)
