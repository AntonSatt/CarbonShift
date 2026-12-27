"""carbonshift compare — compare carbon emissions across regions."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from carbonshift.cli.output import savings_style
from carbonshift.core.compare import all_places, compare_places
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
    format: Annotated[
        str,
        typer.Option("--format", "-f", help="Output format: table or json."),
    ] = "table",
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

    provider = resources[0].provider
    from_region = from_region or resources[0].region
    places = [(provider, to_region)] if to_region else all_places([provider])

    try:
        result = compare_places(resources, places, current=(provider, from_region))
    except CarbonShiftError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    if format == "json":
        typer.echo(result.model_dump_json(indent=2))
        return

    # Display
    table = Table(title=f"Region Comparison (current: {from_region})")
    table.add_column("Region", style="cyan")
    table.add_column("Grid (gCO2/kWh)", justify="right")
    table.add_column("Carbon (kg/mo)", justify="right")
    table.add_column("Savings (kg/mo)", justify="right")
    table.add_column("Savings (%)", justify="right")

    ranked = sorted([result.current, *result.places], key=lambda p: p.total_carbon_kg_per_month)
    for p in ranked:
        style = savings_style(p.saved_carbon_kg)
        table.add_row(
            f"{p.region} (current)" if p is result.current else p.region,
            f"{p.grid_intensity_gco2_per_kwh:.0f}",
            f"{p.total_carbon_kg_per_month:.3f}",
            f"[{style}]{p.saved_carbon_kg:+.3f}[/{style}]",
            f"[{style}]{p.saved_carbon_percent:+.1f}%[/{style}]",
        )

    out = Console()
    out.print()
    out.print(table)
    out.print()
