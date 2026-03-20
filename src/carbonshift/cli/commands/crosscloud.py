"""carbonshift crosscloud — compare carbon emissions across cloud providers."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.calculators.cost import estimate_cost
from carbonshift.core.data.grid_intensity import GRID_INTENSITY
from carbonshift.core.data.region_mapping import get_equivalent_region
from carbonshift.core.models import CloudProvider, CrossCloudComparison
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

    # Determine the current provider and region from resources
    current_provider = resources[0].provider
    current_region = resources[0].region

    # Calculate current emissions and cost
    current_carbon_kg = 0.0
    current_cost = 0.0
    for spec in resources:
        try:
            est = calculate_carbon(spec)
            current_carbon_kg += est.total_carbon_kg_per_month
            cost_est = estimate_cost(spec, pricing_client=pricing_client)
            if cost_est.monthly_usd > 0:
                current_cost += cost_est.monthly_usd
        except CarbonShiftError:
            pass

    comparisons: list[CrossCloudComparison] = []

    # Add current provider
    comparisons.append(
        CrossCloudComparison(
            provider=current_provider,
            region=current_region,
            total_carbon_kg_per_month=round(current_carbon_kg, 4),
            total_cost_usd_per_month=round(current_cost, 2) if current_cost > 0 else None,
        )
    )

    # Calculate for other providers using equivalent regions
    for target_provider in CloudProvider:
        if target_provider == current_provider:
            continue

        equiv_region = get_equivalent_region(
            current_provider.value, current_region, target_provider.value
        )
        if not equiv_region:
            continue

        # Check region exists in grid intensity data
        grid_data = GRID_INTENSITY.get(target_provider.value, {})
        if equiv_region not in grid_data:
            continue

        # Re-calculate carbon for each resource with target provider's PUE and grid intensity
        target_carbon_kg = 0.0
        target_cost = 0.0
        for spec in resources:
            moved_spec = spec.model_copy(
                update={
                    "provider": target_provider,
                    "region": equiv_region,
                }
            )
            try:
                est = calculate_carbon(moved_spec)
                target_carbon_kg += est.total_carbon_kg_per_month
                cost_est = estimate_cost(moved_spec, pricing_client=pricing_client)
                if cost_est.monthly_usd > 0:
                    target_cost += cost_est.monthly_usd
            except CarbonShiftError:
                pass

        savings_kg = current_carbon_kg - target_carbon_kg
        savings_pct = (savings_kg / current_carbon_kg * 100) if current_carbon_kg > 0 else 0

        comparisons.append(
            CrossCloudComparison(
                provider=target_provider,
                region=equiv_region,
                total_carbon_kg_per_month=round(target_carbon_kg, 4),
                total_cost_usd_per_month=round(target_cost, 2) if target_cost > 0 else None,
                savings_carbon_kg=round(savings_kg, 4),
                savings_carbon_pct=round(savings_pct, 1),
            )
        )

    # Sort by carbon (greenest first)
    comparisons.sort(key=lambda c: c.total_carbon_kg_per_month)

    # Display
    current_label = f"{current_provider.value.upper()} / {current_region}"
    table = Table(title=f"Cross-Cloud Comparison (current: {current_label})")
    table.add_column("Provider", style="cyan")
    table.add_column("Region", style="cyan")
    table.add_column("Carbon (kg/mo)", justify="right")
    table.add_column("Cost ($/mo)", justify="right")
    table.add_column("Carbon Savings (kg)", justify="right")
    table.add_column("Savings (%)", justify="right")

    for c in comparisons:
        is_current = c.provider == current_provider and c.region == current_region
        provider_label = (
            f"{c.provider.value.upper()} (current)" if is_current else c.provider.value.upper()
        )

        savings_style = (
            "green" if c.savings_carbon_kg > 0 else ("red" if c.savings_carbon_kg < 0 else "dim")
        )

        cost_str = f"${c.total_cost_usd_per_month:,.2f}" if c.total_cost_usd_per_month else "—"

        table.add_row(
            provider_label,
            c.region,
            f"{c.total_carbon_kg_per_month:.3f}",
            cost_str,
            f"[{savings_style}]{c.savings_carbon_kg:+.3f}[/{savings_style}]",
            f"[{savings_style}]{c.savings_carbon_pct:+.1f}%[/{savings_style}]",
        )

    out = Console()
    out.print()
    out.print(table)
    out.print()
