"""Markdown output formatter — useful for PR comments and reports."""

from carbonshift.core.models import ScanResult


def format_markdown(result: ScanResult) -> str:
    """Return scan results as a Markdown table."""
    has_cost = any(r.estimated_monthly_cost_usd is not None for r in result.resources)

    if has_cost:
        lines = [
            "## CarbonShift Analysis",
            "",
            "| Resource | Type | Region | Grid (gCO2/kWh) | Energy (kWh/mo) "
            "| Carbon (kg/mo) | Cost ($/mo) |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    else:
        lines = [
            "## CarbonShift Analysis",
            "",
            "| Resource | Type | Region | Grid (gCO2/kWh) | Energy (kWh/mo) | Carbon (kg/mo) |",
            "|---|---|---|---:|---:|---:|",
        ]

    for r in sorted(result.resources, key=lambda x: x.total_carbon_kg_per_month, reverse=True):
        row = (
            f"| {r.resource_name} | {r.resource_type.value} | {r.region} "
            f"| {r.grid_intensity_gco2_per_kwh:.0f} "
            f"| {r.operational_kwh_per_month:.2f} "
            f"| {r.total_carbon_kg_per_month:.3f}"
        )
        if has_cost:
            cost = r.estimated_monthly_cost_usd
            row += f" | {cost:,.2f}" if cost is not None else " | -"
        row += " |"
        lines.append(row)

    footer = (
        f"**Total:** {result.total_carbon_kg_per_month:.2f} kg CO2e/month "
        f"(range {result.low_carbon_kg_per_month:.2f}-{result.high_carbon_kg_per_month:.2f}) | "
        f"{result.total_operational_kwh_per_month:.2f} kWh/month | "
        f"{result.resource_count} resources"
    )
    if has_cost and result.total_estimated_cost_usd is not None:
        footer += f" | ${result.total_estimated_cost_usd:,.2f}/month"

    lines.extend(["", footer])
    if result.grid_data:
        source = result.grid_data
        lines.extend(["", f"Grid data: [{source.name} {source.year}]({source.url})"])

    return "\n".join(lines)
