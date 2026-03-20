"""carbonshift compare — compare carbon emissions across regions."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from carbonshift.core.calculators.carbon import calculate_carbon, get_grid_intensity
from carbonshift.core.models import RegionComparison
from carbonshift.exceptions import CarbonShiftError
from carbonshift.parsers.terraform import parse_terraform_json

console = Console(stderr=True)


def compare(
    terraform: Annotated[
        Path,
        typer.Option(
            "--terraform",
            "-t",
            help="Path to Terraform JSON file or .tfstate file.",
            exists=True,
            readable=True,
        ),
    ],
    from_region: Annotated[
        str,
        typer.Option("--from", help="Current region."),
    ] = "",
    to_region: Annotated[
        str,
        typer.Option("--to", help="Target region to compare against."),
    ] = "",
) -> None:
    """Compare carbon emissions of infrastructure across regions."""
    try:
        resources = parse_terraform_json(terraform)
    except CarbonShiftError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    if not resources:
        console.print("[yellow]No supported resources found.[/yellow]")
        raise typer.Exit(code=0)

    # Determine the current region from resources if not specified
    if not from_region:
        from_region = resources[0].region

    # Determine provider from resources
    provider = resources[0].provider

    # If no target region, show all available regions ranked by carbon
    if to_region:
        target_regions = [to_region]
    else:
        from carbonshift.core.data.grid_intensity import GRID_INTENSITY

        region_data = GRID_INTENSITY.get(provider.value, {})
        target_regions = sorted(region_data.keys(), key=lambda r: region_data[r])

    # Calculate current emissions
    current_total_kg = 0.0
    for spec in resources:
        try:
            estimate = calculate_carbon(spec)
            current_total_kg += estimate.total_carbon_kg_per_month
        except CarbonShiftError:
            pass

    # Compare against target regions
    comparisons: list[RegionComparison] = []
    for region in target_regions:
        try:
            intensity = get_grid_intensity(provider, region)
        except CarbonShiftError:
            continue

        region_total_kg = 0.0
        for spec in resources:
            moved_spec = spec.model_copy(update={"region": region})
            try:
                estimate = calculate_carbon(moved_spec)
                region_total_kg += estimate.total_carbon_kg_per_month
            except CarbonShiftError:
                pass

        savings_kg = current_total_kg - region_total_kg
        savings_pct = (savings_kg / current_total_kg * 100) if current_total_kg > 0 else 0

        comparisons.append(
            RegionComparison(
                region=region,
                grid_intensity=intensity,
                total_carbon_kg_per_month=region_total_kg,
                savings_vs_current_kg=savings_kg,
                savings_vs_current_pct=savings_pct,
            )
        )

    # Display
    table = Table(title=f"Region Comparison (current: {from_region})")
    table.add_column("Region", style="cyan")
    table.add_column("Grid (gCO2/kWh)", justify="right")
    table.add_column("Carbon (kg/mo)", justify="right")
    table.add_column("Savings (kg/mo)", justify="right")
    table.add_column("Savings (%)", justify="right")

    for c in comparisons:
        is_current = c.region == from_region
        savings_style = (
            "green"
            if c.savings_vs_current_kg > 0
            else ("red" if c.savings_vs_current_kg < 0 else "dim")
        )
        region_label = f"{c.region} (current)" if is_current else c.region

        table.add_row(
            region_label,
            f"{c.grid_intensity:.0f}",
            f"{c.total_carbon_kg_per_month:.3f}",
            f"[{savings_style}]{c.savings_vs_current_kg:+.3f}[/{savings_style}]",
            f"[{savings_style}]{c.savings_vs_current_pct:+.1f}%[/{savings_style}]",
        )

    out = Console()
    out.print()
    out.print(table)
    out.print()
