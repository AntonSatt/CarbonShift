"""carbonshift crosscloud — compare carbon emissions across cloud providers."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from carbonshift.cli.output import savings_style
from carbonshift.core.compare import compare_places, equivalent_places
from carbonshift.exceptions import CarbonShiftError
from carbonshift.parsers.terraform import parse_terraform_json

console = Console(stderr=True)


def crosscloud(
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
    live_pricing: Annotated[
        bool,
        typer.Option(
            "--live-pricing",
            help="Use live cloud pricing APIs for current prices.",
        ),
    ] = False,
    format: Annotated[
        str,
        typer.Option("--format", "-f", help="Output format: table or json."),
    ] = "table",
) -> None:
    """Compare carbon emissions of infrastructure across all cloud providers."""
    try:
        resources = parse_terraform_json(terraform)
    except CarbonShiftError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    if not resources:
        console.print("[yellow]No supported resources found.[/yellow]")
        raise typer.Exit(code=0)

    # Set up live pricing client if requested
    pricing_client = None
    if live_pricing:
        from carbonshift.core.clients.pricing import PricingClient

        pricing_client = PricingClient()

    current = (resources[0].provider, resources[0].region)
    try:
        result = compare_places(
            resources, equivalent_places(*current), current, pricing_client=pricing_client
        )
    except CarbonShiftError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    if format == "json":
        typer.echo(result.model_dump_json(indent=2))
        return

    # Display
    current_label = f"{current[0].value.upper()} / {current[1]}"
    table = Table(title=f"Cross-Cloud Comparison (current: {current_label})")
    table.add_column("Provider", style="cyan")
    table.add_column("Region", style="cyan")
    table.add_column("Carbon (kg/mo)", justify="right")
    table.add_column("Cost ($/mo)", justify="right")
    table.add_column("Carbon Savings (kg)", justify="right")
    table.add_column("Savings (%)", justify="right")

    ranked = sorted([result.current, *result.places], key=lambda p: p.total_carbon_kg_per_month)
    for p in ranked:
        style = savings_style(p.saved_carbon_kg)
        name = p.provider.value.upper()
        table.add_row(
            f"{name} (current)" if p is result.current else name,
            p.region,
            f"{p.total_carbon_kg_per_month:.3f}",
            "-" if p.cost_usd_per_month is None else f"${p.cost_usd_per_month:,.2f}",
            f"[{style}]{p.saved_carbon_kg:+.3f}[/{style}]",
            f"[{style}]{p.saved_carbon_percent:+.1f}%[/{style}]",
        )
    if any(p.cost_usd_per_month is None for p in ranked):
        table.caption = "-: some resources have no comparable price there"

    out = Console()
    out.print()
    out.print(table)
    out.print()
