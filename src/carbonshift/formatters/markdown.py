"""Markdown output formatter — useful for PR comments and reports."""

from carbonshift.core.models import ScanResult


def format_markdown(result: ScanResult) -> str:
    """Return scan results as a Markdown table."""
    lines = [
        "## CarbonShift Analysis",
        "",
        "| Resource | Type | Region | Grid (gCO2/kWh) | Energy (kWh/mo) | Carbon (kg/mo) |",
        "|---|---|---|---:|---:|---:|",
    ]

    for r in sorted(result.resources, key=lambda x: x.total_carbon_kg_per_month, reverse=True):
        lines.append(
            f"| {r.resource_name} | {r.resource_type.value} | {r.region} "
            f"| {r.grid_intensity_gco2_per_kwh:.0f} "
            f"| {r.operational_kwh_per_month:.2f} "
            f"| {r.total_carbon_kg_per_month:.3f} |"
        )

    lines.extend([
        "",
        f"**Total:** {result.total_carbon_kg_per_month:.2f} kg CO2e/month | "
        f"{result.total_operational_kwh_per_month:.2f} kWh/month | "
        f"{result.resource_count} resources",
    ])

    return "\n".join(lines)
