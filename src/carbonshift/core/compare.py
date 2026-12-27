"""Compare what the same resources would emit and cost in other places."""

from carbonshift.core.data.grid_intensity import GRID_INTENSITY, GRID_SOURCE
from carbonshift.core.data.instance_match import INSTANCE_TYPES, find_equivalent
from carbonshift.core.data.region_locations import REGION_LOCATIONS
from carbonshift.core.data.region_mapping import get_equivalent_region
from carbonshift.core.data.region_zones import OWNER_COUNTRY, REGION_ZONES
from carbonshift.core.data.server_prices import PRICE_SOURCES, hourly_price
from carbonshift.core.models import (
    CloudProvider,
    Comparison,
    PlaceEstimate,
    ResourceSpec,
    ResourceType,
)
from carbonshift.core.scan import scan_resources
from carbonshift.exceptions import RegionNotFoundError

Place = tuple[CloudProvider, str]


def country_of(provider: CloudProvider, region: str) -> str:
    """ISO country code of a region, taken from its grid zone."""
    return REGION_ZONES[provider.value][region].split("-")[0]


def all_places(
    providers: list[CloudProvider] | None = None, countries: list[str] | None = None
) -> list[Place]:
    """Every known region, optionally only for some providers or ISO country codes."""
    wanted = {c.upper() for c in countries} if countries else None
    return [
        (provider, region)
        for provider in providers or list(CloudProvider)
        for region in REGION_ZONES[provider.value]
        if wanted is None or country_of(provider, region) in wanted
    ]


def equivalent_places(provider: CloudProvider, region: str) -> list[Place]:
    """The region in each other cloud that lies closest to this one."""
    places = []
    for target in CloudProvider:
        match = get_equivalent_region(provider.value, region, target.value)
        if match and target != provider:
            places.append((target, match))
    return places


def compare_places(
    resources: list[ResourceSpec],
    places: list[Place],
    current: Place | None = None,
) -> Comparison:
    """Estimate the resources in each place, lowest emissions first.

    What runs today is estimated where each resource really is. The current place names it,
    defaults to where the first resource runs, and is left out of places.
    """
    if current is None:
        current = (resources[0].provider, resources[0].region)
    if current[1] not in GRID_INTENSITY[current[0].value]:
        raise RegionNotFoundError(f"Unknown {current[0].value} region '{current[1]}'")

    here = _estimate_at(resources, resources, current)
    others = [
        _estimate_at(resources, [_move(r, *p) for r in resources], p)
        for p in places
        if p != current
    ]
    for place in others:
        place.saved_carbon_kg = round(
            here.total_carbon_kg_per_month - place.total_carbon_kg_per_month, 4
        )
        if here.total_carbon_kg_per_month > 0:
            share = place.saved_carbon_kg / here.total_carbon_kg_per_month
            place.saved_carbon_percent = round(share * 100, 1)
        if here.cost_usd_per_month is not None and place.cost_usd_per_month is not None:
            place.saved_cost_usd = round(here.cost_usd_per_month - place.cost_usd_per_month, 2)

    others.sort(key=lambda p: p.total_carbon_kg_per_month)
    return Comparison(
        current=here, places=others, grid_data=GRID_SOURCE, server_prices=PRICE_SOURCES
    )


def _estimate_at(
    resources: list[ResourceSpec],
    moved: list[ResourceSpec],
    place: Place,
) -> PlaceEstimate:
    provider, region = place
    result = scan_resources(moved)
    unpriced = [
        spec.name
        for spec, target in zip(resources, moved, strict=True)
        if not _has_real_price(spec, target)
    ]
    return PlaceEstimate(
        provider=provider,
        region=region,
        name=REGION_LOCATIONS[provider.value][region]["name"],
        country=country_of(provider, region),
        owner_country=OWNER_COUNTRY[provider.value],
        grid_intensity_gco2_per_kwh=GRID_INTENSITY[provider.value][region],
        total_carbon_kg_per_month=round(result.total_carbon_kg_per_month, 4),
        low_carbon_kg_per_month=round(result.low_carbon_kg_per_month, 4),
        high_carbon_kg_per_month=round(result.high_carbon_kg_per_month, 4),
        cost_usd_per_month=None if unpriced else result.total_estimated_cost_usd,
        no_price_for=unpriced,
        instance_types={s.name: s.instance_type for s in moved if s.instance_type},
    )


def _move(spec: ResourceSpec, provider: CloudProvider, region: str) -> ResourceSpec:
    """The same resource somewhere else, on the closest server type if the cloud changes."""
    if provider == spec.provider:
        return spec.model_copy(update={"region": region})

    changes: dict[str, object] = {"provider": provider, "region": region}
    if spec.instance_type:
        source = INSTANCE_TYPES[spec.provider.value].get(spec.instance_type)
        match = find_equivalent(spec.provider.value, spec.instance_type, provider.value, region)
        changes["instance_type"] = match
        if source and match:
            # A node group is one resource with the resources of all its nodes
            nodes = max(spec.vcpus // source.vcpus, 1)
            target = INSTANCE_TYPES[provider.value][match]
            changes |= {
                "terraform_type": "",
                "count": spec.count * nodes,
                "vcpus": target.vcpus,
                "memory_gb": target.memory_gb,
                "gpu_count": target.gpu_count,
            }
    return spec.model_copy(update=changes)


def _has_real_price(spec: ResourceSpec, moved: ResourceSpec) -> bool:
    """Whether the cost of the moved resource is a price and not a guess.

    Between clouds only servers can be matched so far. Databases, functions and
    networking are priced too differently to translate.
    """
    if moved.resource_type == ResourceType.COMPUTE and moved.instance_type:
        price = hourly_price(moved.provider.value, moved.instance_type, moved.region)
        return price is not None
    return moved.provider == spec.provider
