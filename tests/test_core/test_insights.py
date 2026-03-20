"""Tests for the insights context preparation."""

from carbonshift.core.insights import prepare_insight_context
from carbonshift.core.models import (
    CarbonEstimate,
    CloudProvider,
    ResourceType,
    ScanResult,
)


class TestPrepareInsightContext:
    def test_basic_context(self):
        result = ScanResult(
            resources=[
                CarbonEstimate(
                    resource_name="web-server",
                    resource_type=ResourceType.COMPUTE,
                    provider=CloudProvider.AWS,
                    region="us-east-1",
                    total_carbon_kg_per_month=5.0,
                    operational_kwh_per_month=20.0,
                    estimated_monthly_cost_usd=100.0,
                ),
                CarbonEstimate(
                    resource_name="database",
                    resource_type=ResourceType.DATABASE,
                    provider=CloudProvider.AWS,
                    region="us-east-1",
                    total_carbon_kg_per_month=3.0,
                    operational_kwh_per_month=15.0,
                    estimated_monthly_cost_usd=50.0,
                ),
            ],
            total_carbon_kg_per_month=8.0,
            total_operational_kwh_per_month=35.0,
            total_estimated_cost_usd=150.0,
            resource_count=2,
            provider=CloudProvider.AWS,
        )

        context = prepare_insight_context(result)

        assert context["total_carbon_kg"] == 8.0
        assert context["total_kwh"] == 35.0
        assert context["total_cost"] == 150.0
        assert context["resource_count"] == 2
        assert "aws" in str(context["providers"])
        assert "web-server" in str(context["top_emitters"])
        assert "compute" in str(context["resource_summary"])

    def test_empty_result(self):
        result = ScanResult()
        context = prepare_insight_context(result)
        assert context["resource_count"] == 0
        assert context["providers"] == "unknown"

    def test_multi_provider(self):
        result = ScanResult(
            resources=[
                CarbonEstimate(
                    resource_name="aws-server",
                    resource_type=ResourceType.COMPUTE,
                    provider=CloudProvider.AWS,
                    region="us-east-1",
                    total_carbon_kg_per_month=5.0,
                ),
                CarbonEstimate(
                    resource_name="gcp-server",
                    resource_type=ResourceType.COMPUTE,
                    provider=CloudProvider.GCP,
                    region="us-central1",
                    total_carbon_kg_per_month=3.0,
                ),
            ],
            total_carbon_kg_per_month=8.0,
            resource_count=2,
        )

        context = prepare_insight_context(result)
        providers = str(context["providers"])
        assert "aws" in providers
        assert "gcp" in providers
