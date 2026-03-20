"""carbonshift scan — analyze carbon emissions of Terraform infrastructure."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.calculators.cost import estimate_cost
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
        float | None,
        typer.Option(
            "--threshold",
            help="Fail (exit code 1) if total carbon exceeds this value in kg CO2e/month.",
        ),
    ] = None,
    live: Annotated[
        bool,
        typer.Option(
            "--live",
            help="Use Electricity Maps API for real-time carbon intensity (requires API key).",
        ),
    ] = False,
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

    # Set up live intensity client if requested
    em_client = None
    if live:
        from carbonshift.core.clients.electricity_maps import ElectricityMapsClient

        em_client = ElectricityMapsClient()
        if not em_client.is_configured:
            console.print(
                "[yellow]Warning:[/yellow] --live requested but ELECTRICITY_MAPS_API_KEY "
                "not set. Falling back to static data."
            )

    # Calculate carbon and cost for each resource
    estimates = []
    total_cost = 0.0
    grid_source = "static"
    for spec in resources:
        try:
            estimate = calculate_carbon(spec)

            # Override grid intensity with live data if available
            if em_client and em_client.is_configured:
                try:
                    live_result = em_client.get_intensity(spec.provider.value, spec.region)
                    if live_result.source == "live":
                        # Recalculate with live intensity
                        spec_with_live = spec.model_copy()
                        estimate_live = calculate_carbon(spec_with_live)
                        # Scale operational carbon by live/static ratio
                        if estimate.grid_intensity_gco2_per_kwh > 0:
                            ratio = (
                                live_result.intensity_gco2_per_kwh
                                / estimate.grid_intensity_gco2_per_kwh
                            )
                            estimate = estimate.model_copy(
                                update={
                                    "operational_carbon_g_per_month": round(
                                        estimate_live.operational_carbon_g_per_month * ratio, 2
                                    ),
                                    "total_carbon_g_per_month": round(
                                        estimate_live.operational_carbon_g_per_month * ratio
                                        + estimate.embodied_carbon_g_per_month,
                                        2,
                                    ),
                                    "total_carbon_kg_per_month": round(
                                        (
                                            estimate_live.operational_carbon_g_per_month * ratio
                                            + estimate.embodied_carbon_g_per_month
                                        )
                                        / 1000.0,
                                        4,
                                    ),
                                    "grid_intensity_gco2_per_kwh": (
                                        live_result.intensity_gco2_per_kwh
                                    ),
                                    "grid_intensity_source": "live",
                                }
                            )
                            grid_source = "live"
                except Exception:
                    pass  # Fall back to static on any error

            # Calculate cost
            cost = estimate_cost(spec)
            if cost.monthly_usd > 0:
                estimate = estimate.model_copy(
                    update={"estimated_monthly_cost_usd": cost.monthly_usd}
                )
                total_cost += cost.monthly_usd

            estimates.append(estimate)
        except CarbonShiftError as e:
            console.print(f"[yellow]Warning:[/yellow] Skipping {spec.name}: {e}")

    # Detect provider — None for mixed-provider projects
    providers = {e.provider for e in estimates}
    scan_provider = providers.pop() if len(providers) == 1 else None

    result = ScanResult(
        resources=estimates,
        total_carbon_kg_per_month=sum(e.total_carbon_kg_per_month for e in estimates),
        total_operational_kwh_per_month=sum(e.operational_kwh_per_month for e in estimates),
        total_estimated_cost_usd=round(total_cost, 2) if total_cost > 0 else None,
        resource_count=len(estimates),
        provider=scan_provider,
        source_file=str(terraform),
        grid_intensity_source=grid_source,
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
