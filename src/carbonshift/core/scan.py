"""Turn a list of resources into one result with carbon and cost.

Every way into CarbonShift goes through here, so they all give the same answer.
"""

from collections.abc import Callable

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.calculators.cost import estimate_cost
from carbonshift.core.clients.electricity_maps import ElectricityMapsClient
from carbonshift.core.clients.pricing import PricingClient
from carbonshift.core.data.grid_intensity import GRID_SOURCE
from carbonshift.core.models import CarbonEstimate, ResourceSpec, ScanResult
from carbonshift.exceptions import CarbonShiftError


def scan_resources(
    resources: list[ResourceSpec],
    source_file: str = "",
    pricing_client: PricingClient | None = None,
    intensity_client: ElectricityMapsClient | None = None,
    on_skip: Callable[[ResourceSpec, CarbonShiftError], None] | None = None,
) -> ScanResult:
    """Estimate carbon and cost for all resources.

    Resources that cannot be estimated are left out and reported through on_skip.
    """
    estimates = []
    for spec in resources:
        try:
            estimate = _estimate(spec, intensity_client)
            cost = estimate_cost(spec, pricing_client=pricing_client)
        except CarbonShiftError as error:
            if on_skip:
                on_skip(spec, error)
            continue
        if cost.monthly_usd > 0:
            estimate.estimated_monthly_cost_usd = cost.monthly_usd
        estimates.append(estimate)

    total_cost = sum(e.estimated_monthly_cost_usd or 0.0 for e in estimates)
    providers = {e.provider for e in estimates}
    any_live = any(e.grid_intensity_source == "live" for e in estimates)

    return ScanResult(
        resources=estimates,
        total_carbon_kg_per_month=sum(e.total_carbon_kg_per_month for e in estimates),
        low_carbon_kg_per_month=sum(e.low_carbon_kg_per_month for e in estimates),
        high_carbon_kg_per_month=sum(e.high_carbon_kg_per_month for e in estimates),
        total_operational_kwh_per_month=sum(e.operational_kwh_per_month for e in estimates),
        total_estimated_cost_usd=round(total_cost, 2) if total_cost > 0 else None,
        resource_count=len(estimates),
        provider=providers.pop() if len(providers) == 1 else None,
        source_file=source_file,
        grid_intensity_source="live" if any_live else "static",
        grid_data=GRID_SOURCE,
    )


def _estimate(spec: ResourceSpec, client: ElectricityMapsClient | None) -> CarbonEstimate:
    """Use the live grid intensity when there is one, otherwise the yearly average."""
    estimate = calculate_carbon(spec)
    if client is None or not client.is_configured:
        return estimate
    try:
        live = client.get_intensity(spec.provider.value, spec.region)
    except Exception:
        return estimate  # live data is a bonus, never a reason to fail
    if live.source != "live":
        return estimate
    return calculate_carbon(spec, live_intensity=live.intensity_gco2_per_kwh)
