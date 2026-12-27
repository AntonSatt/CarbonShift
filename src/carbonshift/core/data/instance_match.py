"""Find the closest server type in another cloud."""

from carbonshift.core.data.instance_types import (
    AWS_INSTANCE_TYPES,
    AZURE_INSTANCE_TYPES,
    GCP_INSTANCE_TYPES,
    InstanceSpec,
)
from carbonshift.core.data.pricing import (
    AWS_ONDEMAND_HOURLY,
    AZURE_ONDEMAND_HOURLY,
    GCP_ONDEMAND_HOURLY,
)

INSTANCE_TYPES: dict[str, dict[str, InstanceSpec]] = {
    "aws": AWS_INSTANCE_TYPES,
    "gcp": GCP_INSTANCE_TYPES,
    "azure": AZURE_INSTANCE_TYPES,
}
HOURLY_PRICES: dict[str, dict[str, float]] = {
    "aws": AWS_ONDEMAND_HOURLY,
    "gcp": GCP_ONDEMAND_HOURLY,
    "azure": AZURE_ONDEMAND_HOURLY,
}

# Burstable servers share their CPU, so they only replace each other
_BURSTABLE = ("t2.", "t3.", "t3a.", "t4g.", "Standard_B")


def find_equivalent(provider: str, instance_type: str, target: str) -> str | None:
    """Return the cheapest type in the target cloud with at least the same resources.

    None when the type is unknown or nothing with a known price is large enough.
    """
    wanted = INSTANCE_TYPES[provider].get(instance_type)
    if wanted is None:
        return None
    if provider == target:
        return instance_type

    prices = HOURLY_PRICES[target]
    may_burst = instance_type.startswith(_BURSTABLE)
    candidates = [
        name
        for name, spec in INSTANCE_TYPES[target].items()
        if name in prices
        and spec.vcpus >= wanted.vcpus
        and spec.memory_gb >= wanted.memory_gb
        and spec.gpu_type == wanted.gpu_type
        and spec.gpu_count >= wanted.gpu_count
        and (may_burst or not name.startswith(_BURSTABLE))
    ]
    return min(candidates, key=lambda name: prices[name], default=None)
