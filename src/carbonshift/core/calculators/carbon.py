"""Core carbon calculation engine.

Implements the methodology from docs/METHODOLOGY.md:
    Carbon (gCO2e) = Energy (kWh) × PUE × Grid Intensity (gCO2e/kWh)
"""

from carbonshift.core.data.coefficients import (
    COMPUTE_COEFFICIENTS,
    DEFAULT_CPU_UTILIZATION,
    EMBODIED_BASELINE_KG_CO2E,
    EMBODIED_LIFESPAN_YEARS,
    EMBODIED_UNCERTAINTY,
    GPU_COEFFICIENTS,
    HOURS_PER_MONTH,
    LAMBDA_MB_PER_VCPU,
    MEMORY_KWH_PER_GB_HOUR,
    NETWORK_KWH_PER_GB,
    STORAGE_WH_PER_TB,
    UNKNOWN_CPU_UTILIZATION_RANGE,
)
from carbonshift.core.data.grid_intensity import GRID_INTENSITY
from carbonshift.core.data.pue import GLOBAL_PUE, REGION_PUE
from carbonshift.core.models import (
    CarbonEstimate,
    CloudProvider,
    ResourceSpec,
    ResourceType,
)
from carbonshift.exceptions import RegionNotFoundError, UnsupportedResourceError


def get_grid_intensity(provider: CloudProvider, region: str) -> float:
    """Get grid carbon intensity (gCO2e/kWh) for a provider and region."""
    provider_data = GRID_INTENSITY.get(provider.value, {})
    intensity = provider_data.get(region)
    if intensity is None:
        raise RegionNotFoundError(
            f"No grid intensity data for {provider.value} region '{region}'. "
            f"Available regions: {', '.join(sorted(provider_data.keys()))}"
        )
    return intensity


def get_pue(provider: CloudProvider, region: str) -> float:
    """Get PUE for a region, or the provider's global figure if it reports none."""
    return REGION_PUE.get(provider.value, {}).get(region, GLOBAL_PUE[provider.value])


def _utilization(spec: ResourceSpec) -> float:
    return DEFAULT_CPU_UTILIZATION if spec.cpu_utilization is None else spec.cpu_utilization


def _compute_energy_kwh(spec: ResourceSpec) -> float:
    """Calculate monthly energy (kWh) for a compute resource."""
    coefficients = COMPUTE_COEFFICIENTS.get(spec.provider.value)
    if coefficients is None:
        raise UnsupportedResourceError(f"No compute coefficients for provider: {spec.provider}")

    utilization = _utilization(spec)
    avg_watts = coefficients.min_watts_per_vcpu + utilization * (
        coefficients.max_watts_per_vcpu - coefficients.min_watts_per_vcpu
    )
    cpu_kwh = avg_watts * spec.vcpus * HOURS_PER_MONTH / 1000.0

    # Memory energy (only for memory beyond baseline)
    memory_kwh = spec.memory_gb * MEMORY_KWH_PER_GB_HOUR * HOURS_PER_MONTH

    # GPU energy
    gpu_kwh = 0.0
    if spec.gpu_count > 0 and spec.gpu_type:
        gpu_coeffs = GPU_COEFFICIENTS.get(spec.gpu_type)
        if gpu_coeffs:
            avg_gpu_watts = gpu_coeffs.idle_watts + utilization * (
                gpu_coeffs.max_watts - gpu_coeffs.idle_watts
            )
            gpu_kwh = avg_gpu_watts * spec.gpu_count * HOURS_PER_MONTH / 1000.0

    return cpu_kwh + memory_kwh + gpu_kwh


def _storage_energy_kwh(spec: ResourceSpec) -> float:
    """Calculate monthly energy (kWh) for a storage resource."""
    wh_per_tb = STORAGE_WH_PER_TB.get(spec.storage_type.value, STORAGE_WH_PER_TB["ssd"])
    storage_tb = spec.storage_gb / 1000.0
    return wh_per_tb * storage_tb * HOURS_PER_MONTH / 1000.0


def _serverless_energy_kwh(spec: ResourceSpec) -> float:
    """Calculate monthly energy (kWh) for a serverless resource (Lambda)."""
    if spec.lambda_memory_mb <= 0 or spec.lambda_invocations_per_month <= 0:
        return 0.0

    coefficients = COMPUTE_COEFFICIENTS.get(spec.provider.value)
    if coefficients is None:
        return 0.0

    estimated_vcpus = spec.lambda_memory_mb / LAMBDA_MB_PER_VCPU
    avg_duration_hours = (spec.lambda_avg_duration_ms / 1000.0) / 3600.0
    total_hours = avg_duration_hours * spec.lambda_invocations_per_month

    avg_watts = coefficients.min_watts_per_vcpu + _utilization(spec) * (
        coefficients.max_watts_per_vcpu - coefficients.min_watts_per_vcpu
    )
    return avg_watts * estimated_vcpus * total_hours / 1000.0


def _networking_energy_kwh(spec: ResourceSpec) -> float:
    """Calculate monthly energy (kWh) for networking/data transfer."""
    return spec.monthly_data_transfer_gb * NETWORK_KWH_PER_GB


def _embodied_carbon_g_per_month(spec: ResourceSpec) -> float:
    """Calculate monthly embodied carbon (grams CO2e).

    Amortizes manufacturing emissions over the server lifespan,
    proportional to the resources reserved.
    """
    if spec.resource_type not in (ResourceType.COMPUTE, ResourceType.DATABASE):
        return 0.0
    if spec.vcpus <= 0:
        return 0.0

    # Assume a typical server has 96 vCPUs (common for modern cloud hosts)
    total_vcpus_per_server = 96
    resource_share = min(spec.vcpus / total_vcpus_per_server, 1.0)

    monthly_embodied_kg = (
        EMBODIED_BASELINE_KG_CO2E * resource_share / (EMBODIED_LIFESPAN_YEARS * 12)
    )
    return monthly_embodied_kg * 1000.0  # convert kg to grams


def _amount(spec: ResourceSpec) -> float:
    """How many copies run, counted as copies that run the whole month."""
    return spec.count * spec.hours_per_month / HOURS_PER_MONTH


def _energy_kwh(spec: ResourceSpec) -> float:
    """Calculate monthly energy (kWh) for all copies of a resource, without PUE."""
    return _energy_kwh_each(spec) * _amount(spec)


def _energy_kwh_each(spec: ResourceSpec) -> float:
    if spec.resource_type == ResourceType.COMPUTE:
        return _compute_energy_kwh(spec)
    if spec.resource_type == ResourceType.STORAGE:
        return _storage_energy_kwh(spec)
    if spec.resource_type == ResourceType.DATABASE:
        return _compute_energy_kwh(spec) + _storage_energy_kwh(spec)
    if spec.resource_type == ResourceType.SERVERLESS:
        return _serverless_energy_kwh(spec)
    if spec.resource_type == ResourceType.NETWORKING:
        return _networking_energy_kwh(spec)
    raise UnsupportedResourceError(f"Unsupported resource type: {spec.resource_type}")


def calculate_carbon(spec: ResourceSpec, live_intensity: float | None = None) -> CarbonEstimate:
    """Calculate carbon emissions for a resource.

    Uses the yearly average of the grid unless a live intensity is given.
    """
    pue = get_pue(spec.provider, spec.region)
    if live_intensity is None:
        grid_intensity = get_grid_intensity(spec.provider, spec.region)
    else:
        grid_intensity = live_intensity

    facility_energy_kwh = _energy_kwh(spec) * pue
    operational_carbon_g = facility_energy_kwh * grid_intensity
    embodied_g = _embodied_carbon_g_per_month(spec) * _amount(spec)
    total_g = operational_carbon_g + embodied_g

    def total_at(utilization: float, embodied_factor: float) -> float:
        if spec.cpu_utilization is not None:
            utilization = spec.cpu_utilization
        energy = _energy_kwh(spec.model_copy(update={"cpu_utilization": utilization}))
        return energy * pue * grid_intensity + embodied_g * embodied_factor

    low, high = UNKNOWN_CPU_UTILIZATION_RANGE

    return CarbonEstimate(
        resource_name=spec.name,
        resource_type=spec.resource_type,
        provider=spec.provider,
        region=spec.region,
        operational_kwh_per_month=round(facility_energy_kwh, 4),
        operational_carbon_g_per_month=round(operational_carbon_g, 2),
        embodied_carbon_g_per_month=round(embodied_g, 2),
        total_carbon_g_per_month=round(total_g, 2),
        total_carbon_kg_per_month=round(total_g / 1000.0, 4),
        low_carbon_kg_per_month=round(total_at(low, 1 - EMBODIED_UNCERTAINTY) / 1000.0, 4),
        high_carbon_kg_per_month=round(total_at(high, 1 + EMBODIED_UNCERTAINTY) / 1000.0, 4),
        pue=pue,
        grid_intensity_gco2_per_kwh=grid_intensity,
        grid_intensity_source="static" if live_intensity is None else "live",
    )
