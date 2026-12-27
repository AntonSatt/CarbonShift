"""Find the closest server type in another cloud."""

from functools import cache

from carbonshift.core.data.instance_types import (
    AWS_INSTANCE_TYPES,
    AZURE_INSTANCE_TYPES,
    GCP_INSTANCE_TYPES,
    InstanceSpec,
)
from carbonshift.core.data.server_prices import hourly_price

INSTANCE_TYPES: dict[str, dict[str, InstanceSpec]] = {
    "aws": AWS_INSTANCE_TYPES,
    "gcp": GCP_INSTANCE_TYPES,
    "azure": AZURE_INSTANCE_TYPES,
}

# Burstable servers share their CPU, so they only replace each other
_BURSTABLE = ("t2.", "t3.", "t3a.", "t4g.", "Standard_B")


@cache
def find_equivalent(provider: str, instance_type: str, target: str, region: str) -> str | None:
    """Return the cheapest type in a region of another cloud with at least the same resources.

    None when the type is unknown or nothing with a price there is large enough.
    """
    wanted = INSTANCE_TYPES[provider].get(instance_type)
    if wanted is None:
        return None
    if provider == target:
        return instance_type

    may_burst = instance_type.startswith(_BURSTABLE)
    prices = {
        name: price
        for name, spec in INSTANCE_TYPES[target].items()
        if spec.vcpus >= wanted.vcpus
        and spec.memory_gb >= wanted.memory_gb
        and spec.gpu_type == wanted.gpu_type
        and spec.gpu_count >= wanted.gpu_count
        and (may_burst or not name.startswith(_BURSTABLE))
        and (price := hourly_price(target, name, region)) is not None
    }
    return min(prices, key=lambda name: prices[name], default=None)
