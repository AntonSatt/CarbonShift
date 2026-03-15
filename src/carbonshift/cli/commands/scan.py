"""carbonshift scan — analyze carbon emissions of Terraform infrastructure."""

from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.models import ScanResult
from carbonshift.exceptions import CarbonShiftError
from carbonshift.formatters.json_fmt import format_json
from carbonshift.formatters.markdown import format_markdown
from carbonshift.formatters.table import format_table
from carbonshift.parsers.terraform import parse_terraform_json

console = Console(stderr=True)


def scan(
    terraform: Annotated[
        Path,
        typer.Option(
            "--terraform",
            "-t",
            help="Path to Terraform JSON file (output of 'terraform show -json') or .tfstate file.",
            exists=True,
            readable=True,
        ),
    ],
    format: Annotated[
        str,
        typer.Option(
            "--format",
            "-f",
            help="Output format: table, json, or markdown.",
        ),
    ] = "table",
    threshold: Annotated[
        Optional[float],
        typer.Option(
            "--threshold",
            help="Fail (exit code 1) if total carbon exceeds this value in kg CO2e/month.",
        ),
    ] = None,
) -> None:
    """Scan a Terraform project and estimate carbon emissions."""
    try:
        resources = parse_terraform_json(terraform)
    except CarbonShiftError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    if not resources:
        console.print("[yellow]No supported resources found.[/yellow]")
        raise typer.Exit(code=0)

    # Calculate carbon for each resource
    estimates = []
    for spec in resources:
        try:
            estimate = calculate_carbon(spec)
            estimates.append(estimate)
        except CarbonShiftError as e:
            console.print(f"[yellow]Warning:[/yellow] Skipping {spec.name}: {e}")

    result = ScanResult(
        resources=estimates,
        total_carbon_kg_per_month=sum(e.total_carbon_kg_per_month for e in estimates),
        total_operational_kwh_per_month=sum(e.operational_kwh_per_month for e in estimates),
        resource_count=len(estimates),
        source_file=str(terraform),
    )

    # Output
    if format == "json":
        typer.echo(format_json(result))
    elif format == "markdown":
        typer.echo(format_markdown(result))
    else:
        format_table(result)

    # Threshold check
    if threshold is not None and result.total_carbon_kg_per_month > threshold:
        console.print(
            f"\n[red]Carbon budget exceeded:[/red] "
            f"{result.total_carbon_kg_per_month:.2f} kg > {threshold:.2f} kg CO2e/month"
        )
        raise typer.Exit(code=1)
