"""Describe servers directly, without a Terraform plan."""

from collections.abc import Iterable
from difflib import get_close_matches

from pydantic import BaseModel, Field

from carbonshift.core.data.instance_match import INSTANCE_TYPES
from carbonshift.core.data.region_zones import REGION_ZONES
from carbonshift.core.models import CloudProvider, ResourceSpec, ResourceType
from carbonshift.exceptions import RegionNotFoundError, UnsupportedResourceError


class Server(BaseModel):
    """One or more identical servers."""

    provider: CloudProvider
    region: str = Field(description="Region code, for example eu-north-1")
    instance_type: str = Field(description="Server type, for example m5.large")
    count: int = Field(default=1, ge=1, le=100_000)
    cpu_utilization_percent: float | None = Field(
        default=None, ge=0, le=100, description="Average CPU load. Leave out if unknown."
    )
    hours_per_month: float = Field(
        default=730, gt=0, le=744, description="Hours each server runs in a month"
    )


def to_resource(server: Server) -> ResourceSpec:
    """Turn a server into a resource, or explain which value is unknown."""
    provider = server.provider.value
    if server.region not in REGION_ZONES[provider]:
        raise RegionNotFoundError(
            _unknown(f"{provider} region", server.region, REGION_ZONES[provider])
        )
    spec = INSTANCE_TYPES[provider].get(server.instance_type)
    if spec is None:
        raise UnsupportedResourceError(
            _unknown(f"{provider} server type", server.instance_type, INSTANCE_TYPES[provider])
        )
    load = server.cpu_utilization_percent
    return ResourceSpec(
        name=f"{server.count} x {server.instance_type}",
        resource_type=ResourceType.COMPUTE,
        provider=server.provider,
        region=server.region,
        instance_type=server.instance_type,
        count=server.count,
        hours_per_month=server.hours_per_month,
        vcpus=spec.vcpus,
        memory_gb=spec.memory_gb,
        gpu_count=spec.gpu_count,
        gpu_type=spec.gpu_type,
        cpu_utilization=None if load is None else load / 100,
    )


def _unknown(what: str, value: str, known: Iterable[str]) -> str:
    close = get_close_matches(value, list(known), n=3, cutoff=0.4)
    hint = f" Did you mean {', '.join(close)}?" if close else ""
    return f"Unknown {what} '{value}'.{hint}"
