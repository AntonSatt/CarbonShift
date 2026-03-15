"""Rich table output formatter."""

from rich.console import Console
from rich.table import Table

from carbonshift.core.models import ScanResult


def format_table(result: ScanResult) -> None:
    """Print scan results as a Rich table to the terminal."""
    console = Console()

    table = Table(
        title="CarbonShift Analysis",
        caption=f"Total: {result.total_carbon_kg_per_month:.2f} kg CO2e/month | "
        f"{result.total_operational_kwh_per_month:.2f} kWh/month | "
        f"{result.resource_count} resources",
    )

    table.add_column("Resource", style="cyan")
    table.add_column("Type", style="dim")
    table.add_column("Region", style="yellow")
    table.add_column("Grid (gCO2/kWh)", justify="right")
    table.add_column("Energy (kWh/mo)", justify="right")
    table.add_column("Carbon (kg/mo)", justify="right", style="bold")

    for r in sorted(result.resources, key=lambda x: x.total_carbon_kg_per_month, reverse=True):
        # Color code carbon: green for low, yellow for medium, red for high
        carbon_kg = r.total_carbon_kg_per_month
        if carbon_kg < 1:
            carbon_style = "green"
        elif carbon_kg < 10:
            carbon_style = "yellow"
        else:
            carbon_style = "red"

        table.add_row(
            r.resource_name,
            r.resource_type.value,
            r.region,
            f"{r.grid_intensity_gco2_per_kwh:.0f}",
            f"{r.operational_kwh_per_month:.2f}",
            f"[{carbon_style}]{carbon_kg:.3f}[/{carbon_style}]",
        )

    console.print()
    console.print(table)
    console.print()
