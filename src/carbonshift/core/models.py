"""Domain models for CarbonShift."""

from enum import StrEnum

from pydantic import BaseModel, Field


class ResourceType(StrEnum):
    COMPUTE = "compute"
    STORAGE = "storage"
    DATABASE = "database"
    SERVERLESS = "serverless"
    NETWORKING = "networking"


class StorageType(StrEnum):
    HDD = "hdd"
    SSD = "ssd"


class CloudProvider(StrEnum):
    AWS = "aws"
    GCP = "gcp"
    AZURE = "azure"
    SCALEWAY = "scaleway"
    OVHCLOUD = "ovhcloud"


class ResourceSpec(BaseModel):
    """A cloud resource parsed from Terraform or live infrastructure."""

    name: str
    resource_type: ResourceType
    provider: CloudProvider
    region: str
    terraform_type: str = ""
    count: int = 1
    hours_per_month: float = 730.0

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


class PriceSource(BaseModel):
    """Where the server prices of a provider come from."""

    name: str
    url: str
    retrieved: str | None = None
    approximate: bool = False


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
    source: str = "static"  # "list" for a real list price, "static" or "unsupported"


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


class PlaceEstimate(BaseModel):
    """What the same resources emit and cost in one region of one cloud."""

    provider: CloudProvider
    region: str
    name: str
    country: str
    owner_country: str  # whose laws the provider answers to
    grid_intensity_gco2_per_kwh: float
    total_carbon_kg_per_month: float
    low_carbon_kg_per_month: float
    high_carbon_kg_per_month: float
    cost_usd_per_month: float | None = None  # None when any resource lacks a comparable price
    no_price_for: list[str] = Field(default_factory=list)
    instance_types: dict[str, str] = Field(default_factory=dict)
    saved_carbon_kg: float = 0.0
    saved_carbon_percent: float = 0.0
    saved_cost_usd: float | None = None


class Comparison(BaseModel):
    """The current place and the alternatives, best first."""

    current: PlaceEstimate
    places: list[PlaceEstimate]
    grid_data: DataSource
    server_prices: dict[str, PriceSource]


class DiffStatus(StrEnum):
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
