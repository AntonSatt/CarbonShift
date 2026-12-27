"""Tests for the carbon calculator."""

import pytest

from carbonshift.core.calculators.carbon import (
    calculate_carbon,
    get_grid_intensity,
    get_pue,
)
from carbonshift.core.data.coefficients import (
    COMPUTE_COEFFICIENTS,
    HOURS_PER_MONTH,
)
from carbonshift.core.models import (
    CloudProvider,
    ResourceSpec,
    ResourceType,
    StorageType,
)
from carbonshift.exceptions import RegionNotFoundError


class TestGetGridIntensity:
    def test_known_region(self):
        intensity = get_grid_intensity(CloudProvider.AWS, "eu-north-1")
        assert intensity == 20

    def test_unknown_region_raises(self):
        with pytest.raises(RegionNotFoundError):
            get_grid_intensity(CloudProvider.AWS, "mars-west-1")


class TestGetPue:
    def test_aws(self):
        assert get_pue(CloudProvider.AWS, "eu-north-1") == 1.09

    def test_gcp(self):
        assert get_pue(CloudProvider.GCP, "europe-west4") == 1.07

    def test_region_without_own_figure_uses_global(self):
        assert get_pue(CloudProvider.AWS, "eu-central-2") == 1.14
        assert get_pue(CloudProvider.AZURE, "swedencentral") == 1.17


class TestComputeCarbon:
    def test_basic_compute(self):
        """Verify the formula: watts * vcpus * hours / 1000 * PUE * grid_intensity."""
        spec = ResourceSpec(
            name="test-instance",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            region="eu-north-1",
            vcpus=4,
            memory_gb=16.0,
            cpu_utilization=0.5,
        )
        result = calculate_carbon(spec)

        # Hand-calculate expected values
        coeffs = COMPUTE_COEFFICIENTS["aws"]
        avg_watts = coeffs.min_watts_per_vcpu + 0.5 * (
            coeffs.max_watts_per_vcpu - coeffs.min_watts_per_vcpu
        )
        cpu_kwh = avg_watts * 4 * HOURS_PER_MONTH / 1000
        mem_kwh = 16.0 * 0.000392 * HOURS_PER_MONTH
        total_kwh = (cpu_kwh + mem_kwh) * 1.09  # PUE
        expected_carbon_g = total_kwh * 20  # grid intensity

        assert result.operational_carbon_g_per_month == pytest.approx(expected_carbon_g, rel=0.01)
        assert result.total_carbon_kg_per_month > 0

    def test_low_carbon_region_produces_less(self):
        """Stockholm (20 gCO2/kWh) should be far less than Mumbai (653 gCO2/kWh)."""
        base = dict(
            name="test",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            vcpus=4,
            memory_gb=16.0,
        )
        stockholm = calculate_carbon(ResourceSpec(**base, region="eu-north-1"))
        mumbai = calculate_carbon(ResourceSpec(**base, region="ap-south-1"))

        assert stockholm.total_carbon_kg_per_month < mumbai.total_carbon_kg_per_month
        # 653 / 20 grid, times 1.40 / 1.09 PUE
        ratio = mumbai.operational_carbon_g_per_month / stockholm.operational_carbon_g_per_month
        assert ratio == pytest.approx(41.9, rel=0.01)


class TestStorageCarbon:
    def test_ssd_storage(self):
        spec = ResourceSpec(
            name="test-storage",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            storage_gb=1000,  # 1 TB
            storage_type=StorageType.SSD,
        )
        result = calculate_carbon(spec)

        # 1.2 Wh/TB * 1 TB * 730 hours / 1000 * PUE * grid
        expected_kwh = 1.2 * 1.0 * HOURS_PER_MONTH / 1000 * 1.15
        expected_g = expected_kwh * 418.0

        assert result.operational_carbon_g_per_month == pytest.approx(expected_g, rel=0.01)

    def test_hdd_less_than_ssd(self):
        base = dict(
            name="test",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            storage_gb=1000,
        )
        hdd = calculate_carbon(ResourceSpec(**base, storage_type=StorageType.HDD))
        ssd = calculate_carbon(ResourceSpec(**base, storage_type=StorageType.SSD))
        assert hdd.total_carbon_kg_per_month < ssd.total_carbon_kg_per_month


class TestDatabaseCarbon:
    def test_database_includes_compute_and_storage(self):
        spec = ResourceSpec(
            name="test-db",
            resource_type=ResourceType.DATABASE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            vcpus=2,
            memory_gb=16.0,
            storage_gb=100,
            storage_type=StorageType.SSD,
        )
        result = calculate_carbon(spec)

        # Should be more than compute-only with same specs
        compute_spec = spec.model_copy(
            update={"resource_type": ResourceType.COMPUTE, "storage_gb": 0}
        )
        compute_result = calculate_carbon(compute_spec)

        assert result.operational_kwh_per_month > compute_result.operational_kwh_per_month


class TestServerlessCarbon:
    def test_lambda(self):
        spec = ResourceSpec(
            name="test-lambda",
            resource_type=ResourceType.SERVERLESS,
            provider=CloudProvider.AWS,
            region="us-east-1",
            lambda_memory_mb=1792,  # ~1 vCPU
            lambda_invocations_per_month=1_000_000,
            lambda_avg_duration_ms=100,
        )
        result = calculate_carbon(spec)
        assert result.total_carbon_kg_per_month > 0

    def test_no_invocations_zero_carbon(self):
        spec = ResourceSpec(
            name="test-lambda",
            resource_type=ResourceType.SERVERLESS,
            provider=CloudProvider.AWS,
            region="us-east-1",
            lambda_memory_mb=128,
            lambda_invocations_per_month=0,
            lambda_avg_duration_ms=0,
        )
        result = calculate_carbon(spec)
        assert result.operational_carbon_g_per_month == 0


class TestEmbodiedCarbon:
    def test_compute_has_embodied(self):
        spec = ResourceSpec(
            name="test",
            resource_type=ResourceType.COMPUTE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            vcpus=4,
            memory_gb=16.0,
        )
        result = calculate_carbon(spec)
        assert result.embodied_carbon_g_per_month > 0

    def test_storage_no_embodied(self):
        spec = ResourceSpec(
            name="test",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AWS,
            region="us-east-1",
            storage_gb=100,
        )
        result = calculate_carbon(spec)
        assert result.embodied_carbon_g_per_month == 0


class TestRange:
    BASE = dict(
        name="web",
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AWS,
        region="eu-central-1",
        vcpus=2,
        memory_gb=4.0,
    )

    def test_estimate_lies_within_the_range(self):
        result = calculate_carbon(ResourceSpec(**self.BASE))
        assert result.low_carbon_kg_per_month < result.total_carbon_kg_per_month
        assert result.total_carbon_kg_per_month < result.high_carbon_kg_per_month

    def test_known_utilization_only_leaves_the_embodied_part(self):
        result = calculate_carbon(ResourceSpec(**self.BASE, cpu_utilization=0.3))
        width_g = (result.high_carbon_kg_per_month - result.low_carbon_kg_per_month) * 1000
        assert width_g == pytest.approx(result.embodied_carbon_g_per_month, abs=0.2)

    def test_storage_has_no_guess_and_no_range(self):
        spec = ResourceSpec(
            name="disk",
            resource_type=ResourceType.STORAGE,
            provider=CloudProvider.AWS,
            region="eu-central-1",
            storage_gb=1000,
        )
        result = calculate_carbon(spec)
        assert result.low_carbon_kg_per_month == result.high_carbon_kg_per_month
