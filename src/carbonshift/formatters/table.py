"""Rich table output formatter."""

from rich.console import Console
from rich.table import Table

from carbonshift.core.models import ScanResult


def format_table(result: ScanResult) -> None:
    """Print scan results as a Rich table to the terminal."""
    console = Console()

    has_cost = any(r.estimated_monthly_cost_usd is not None for r in result.resources)

    caption_parts = [
        f"Total: {result.total_carbon_kg_per_month:.2f} kg CO2e/month "
        f"(range {result.low_carbon_kg_per_month:.2f}-{result.high_carbon_kg_per_month:.2f})",
        f"{result.total_operational_kwh_per_month:.2f} kWh/month",
        f"{result.resource_count} resources",
    ]
    if has_cost and result.total_estimated_cost_usd is not None:
        caption_parts.append(f"${result.total_estimated_cost_usd:,.2f}/month")
    if result.grid_intensity_source == "live":
        caption_parts.append("grid: live")
    elif result.grid_data:
        caption_parts.append(f"grid: {result.grid_data.name} {result.grid_data.year}")

    table = Table(
        title="CarbonShift Analysis",
        caption=" | ".join(caption_parts),
    )

    table.add_column("Resource", style="cyan")
    table.add_column("Type", style="dim")
    table.add_column("Region", style="yellow")
    table.add_column("Grid (gCO2/kWh)", justify="right")
    table.add_column("Energy (kWh/mo)", justify="right")
    table.add_column("Carbon (kg/mo)", justify="right", style="bold")
    if has_cost:
        table.add_column("Cost ($/mo)", justify="right")

    for r in sorted(result.resources, key=lambda x: x.total_carbon_kg_per_month, reverse=True):
        carbon_kg = r.total_carbon_kg_per_month
        if carbon_kg < 1:
            carbon_style = "green"
        elif carbon_kg < 10:
            carbon_style = "yellow"
        else:
            carbon_style = "red"

        grid_label = f"{r.grid_intensity_gco2_per_kwh:.0f}"
        if r.grid_intensity_source == "live":
            grid_label += "*"

        row = [
            r.resource_name,
            r.resource_type.value,
            r.region,
            grid_label,
            f"{r.operational_kwh_per_month:.2f}",
            f"[{carbon_style}]{carbon_kg:.3f}[/{carbon_style}]",
        ]
        if has_cost:
            cost = r.estimated_monthly_cost_usd
            row.append(f"${cost:,.2f}" if cost is not None else "-")

        table.add_row(*row)

    console.print()
    console.print(table)
    console.print()
