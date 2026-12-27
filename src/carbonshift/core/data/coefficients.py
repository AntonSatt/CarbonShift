"""Power and carbon coefficients from CarbonShift methodology.

All values sourced from docs/METHODOLOGY.md. See that document for
derivations, data sources, and known limitations.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ComputeCoefficients:
    """Watts per vCPU at idle and full load."""

    min_watts_per_vcpu: float
    max_watts_per_vcpu: float


COMPUTE_COEFFICIENTS: dict[str, ComputeCoefficients] = {
    "aws": ComputeCoefficients(min_watts_per_vcpu=0.74, max_watts_per_vcpu=3.5),
    "gcp": ComputeCoefficients(min_watts_per_vcpu=0.71, max_watts_per_vcpu=4.26),
    "azure": ComputeCoefficients(min_watts_per_vcpu=0.78, max_watts_per_vcpu=3.76),
    # No figures of their own: the average of the three above
    "scaleway": ComputeCoefficients(min_watts_per_vcpu=0.74, max_watts_per_vcpu=3.84),
    "ovhcloud": ComputeCoefficients(min_watts_per_vcpu=0.74, max_watts_per_vcpu=3.84),
}

# Storage power draw (Wh per TB-hour)
STORAGE_WH_PER_TB: dict[str, float] = {
    "hdd": 0.65,
    "ssd": 1.2,
}

# Networking energy (kWh per GB transferred)
NETWORK_KWH_PER_GB = 0.001

# Memory power (kWh per GB-hour)
MEMORY_KWH_PER_GB_HOUR = 0.000392

# Default CPU utilization when actual utilization is unknown
DEFAULT_CPU_UTILIZATION = 0.50

# Range around an estimate. These are our assumptions, not measurements:
# an unknown server is somewhere between nearly idle and nearly full,
# and manufacturing data for servers is rough.
UNKNOWN_CPU_UTILIZATION_RANGE = (0.10, 0.90)
EMBODIED_UNCERTAINTY = 0.50

# Embodied emissions
EMBODIED_BASELINE_KG_CO2E = 1000.0  # kgCO2e for a minimal 1-CPU, 16GB server
EMBODIED_LIFESPAN_YEARS = 4.0

# Lambda: memory threshold for 1 vCPU equivalent
LAMBDA_MB_PER_VCPU = 1792.0

# Hours in a month (used as default time window)
HOURS_PER_MONTH = 730.0


@dataclass(frozen=True)
class GpuCoefficients:
    """Watts at idle and full load for a GPU."""

    idle_watts: float
    max_watts: float


GPU_COEFFICIENTS: dict[str, GpuCoefficients] = {
    "nvidia-a100": GpuCoefficients(idle_watts=46, max_watts=407),
    "nvidia-t4": GpuCoefficients(idle_watts=8, max_watts=71),
    "nvidia-v100": GpuCoefficients(idle_watts=35, max_watts=306),
    "nvidia-a10g": GpuCoefficients(idle_watts=18, max_watts=153),
    "amd-radeon-pro-v520": GpuCoefficients(idle_watts=26, max_watts=229),
}
