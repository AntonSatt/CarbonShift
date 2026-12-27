"""Find the closest server type in another cloud."""

from functools import cache

from carbonshift.core.data.instance_types import (
    AWS_INSTANCE_TYPES,
    AZURE_INSTANCE_TYPES,
    GCP_INSTANCE_TYPES,
    InstanceSpec,
)
from carbonshift.core.data.server_prices import FETCHED_TYPES, hourly_price
from carbonshift.core.models import ResourceSpec

INSTANCE_TYPES: dict[str, dict[str, InstanceSpec]] = {
    "aws": AWS_INSTANCE_TYPES,
    "gcp": GCP_INSTANCE_TYPES,
    "azure": AZURE_INSTANCE_TYPES,
    **{
        provider: {
            name: InstanceSpec(vcpus=int(t["vcpus"]), memory_gb=float(t["memory_gb"]))
            for name, t in types.items()
        }
        for provider, types in FETCHED_TYPES.items()
    },
}


def servers_in(spec: ResourceSpec) -> int:
    """A node group is one resource with the processors of all its servers."""
    each = INSTANCE_TYPES[spec.provider.value].get(spec.instance_type or "")
    return max(spec.vcpus // each.vcpus, 1) if each else 1


# Servers that share their CPU with others only replace each other
_SHARED = ("t2.", "t3.", "t3a.", "t4g.", "Standard_B")


def _is_shared(provider: str, name: str) -> bool:
    fetched = FETCHED_TYPES.get(provider, {}).get(name)
    return bool(fetched["shared"]) if fetched else name.startswith(_SHARED)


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

    may_share = _is_shared(provider, instance_type)
    prices = {
        name: price
        for name, spec in INSTANCE_TYPES[target].items()
        if spec.vcpus >= wanted.vcpus
        and spec.memory_gb >= wanted.memory_gb
        and spec.gpu_type == wanted.gpu_type
        and spec.gpu_count >= wanted.gpu_count
        and (may_share or not _is_shared(target, name))
        and (price := hourly_price(target, name, region)) is not None
    }
    return min(prices, key=lambda name: prices[name], default=None)
