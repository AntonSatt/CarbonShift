"""Domain models for CarbonShift."""

from enum import Enum

from pydantic import BaseModel, Field


class ResourceType(str, Enum):
    COMPUTE = "compute"
    STORAGE = "storage"
    DATABASE = "database"
    SERVERLESS = "serverless"
    NETWORKING = "networking"


class StorageType(str, Enum):
    HDD = "hdd"
    SSD = "ssd"


class CloudProvider(str, Enum):
    AWS = "aws"
    GCP = "gcp"
    AZURE = "azure"


class ResourceSpec(BaseModel):
    """A cloud resource parsed from Terraform or live infrastructure."""

    name: str
    resource_type: ResourceType
    provider: CloudProvider
    region: str
    terraform_type: str = ""

    # Compute
    instance_type: str | None = None
    vcpus: int = 0
    memory_gb: float = 0.0
    cpu_utilization: float | None = None  # None = use default
    gpu_count: int = 0
    gpu_type: str | None = None

    # Storage
    storage_gb: float = 0.0
    storage_type: StorageType = StorageType.SSD

    # Serverless
    lambda_memory_mb: float = 0.0
    lambda_invocations_per_month: int = 0
    lambda_avg_duration_ms: float = 0.0

    # Networking
    monthly_data_transfer_gb: float = 0.0


class DataSource(BaseModel):
    """Where a set of numbers comes from."""

    name: str
    year: int
    unit: str
    basis: str
    license: str
    url: str
    retrieved: str


class CarbonEstimate(BaseModel):
    """Carbon emission estimate for a single resource."""

    resource_name: str
    resource_type: ResourceType
    provider: CloudProvider
    region: str

    # Energy
    operational_kwh_per_month: float = 0.0

    # Carbon (grams CO2e)
    operational_carbon_g_per_month: float = 0.0
    embodied_carbon_g_per_month: float = 0.0
    total_carbon_g_per_month: float = 0.0

    # For display
    total_carbon_kg_per_month: float = 0.0
    low_carbon_kg_per_month: float = 0.0
    high_carbon_kg_per_month: float = 0.0

    # Data center overhead and grid info
    pue: float = 1.0
    grid_intensity_gco2_per_kwh: float = 0.0
    grid_intensity_source: str = "static"  # "static" or "live"

    # Cost
    estimated_monthly_cost_usd: float | None = None


class CostEstimate(BaseModel):
    """Cost estimate for a single resource."""

    resource_name: str
    monthly_usd: float = 0.0
    source: str = "static"  # "static", "live", or "unsupported"


class RegionComparison(BaseModel):
    """Carbon estimate for a resource in a specific region."""

    region: str
    grid_intensity: float
    total_carbon_kg_per_month: float
    savings_vs_current_kg: float = 0.0
    savings_vs_current_pct: float = 0.0


class ScanResult(BaseModel):
    """Result of scanning an infrastructure definition."""

    resources: list[CarbonEstimate] = Field(default_factory=list)
    total_carbon_kg_per_month: float = 0.0
    low_carbon_kg_per_month: float = 0.0
    high_carbon_kg_per_month: float = 0.0
    total_operational_kwh_per_month: float = 0.0
    total_estimated_cost_usd: float | None = None
    resource_count: int = 0
    provider: CloudProvider | None = None
    source_file: str = ""
    grid_intensity_source: str = "static"
    grid_data: DataSource | None = None  # the static data set, also behind --live fallbacks


class CrossCloudComparison(BaseModel):
    """Comparison of emissions/cost for a single provider+region."""

    provider: CloudProvider
    region: str
    total_carbon_kg_per_month: float
    total_cost_usd_per_month: float | None = None
    savings_carbon_kg: float = 0.0
    savings_carbon_pct: float = 0.0


class DiffStatus(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    CHANGED = "changed"
    UNCHANGED = "unchanged"


class ResourceDiff(BaseModel):
    """Per-resource before/after carbon comparison."""

    resource_name: str
    status: DiffStatus
    before_carbon_kg_per_month: float = 0.0
    after_carbon_kg_per_month: float = 0.0
    change_carbon_kg_per_month: float = 0.0


class DiffResult(BaseModel):
    """Aggregate diff of two infrastructure scans."""

    resource_diffs: list[ResourceDiff] = Field(default_factory=list)
    before_total_kg: float = 0.0
    after_total_kg: float = 0.0
    delta_kg: float = 0.0
    delta_pct: float | None = None
    added_count: int = 0
    removed_count: int = 0
    changed_count: int = 0
    unchanged_count: int = 0
