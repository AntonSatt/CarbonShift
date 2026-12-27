"""carbonshift report — generate a detailed carbon report."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.calculators.cost import estimate_cost
from carbonshift.core.calculators.equivalencies import kg_co2_to_equivalencies
from carbonshift.core.data.grid_intensity import GRID_SOURCE
from carbonshift.core.models import ScanResult
from carbonshift.exceptions import CarbonShiftError
from carbonshift.formatters.json_fmt import format_json
from carbonshift.formatters.markdown import format_markdown
from carbonshift.formatters.table import format_table
from carbonshift.parsers.terraform import parse_terraform_json

console = Console(stderr=True)


def report(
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
    format: Annotated[
        str,
        typer.Option(
            "--format",
            "-f",
            help="Output format: table, json, or markdown.",
        ),
    ] = "table",
    live_pricing: Annotated[
        bool,
        typer.Option(
            "--live-pricing",
            help="Use live cloud pricing APIs for current prices.",
        ),
    ] = False,
    insights: Annotated[
        bool,
        typer.Option(
            "--insights",
            help="Append AI-powered sustainability recommendations.",
        ),
    ] = False,
) -> None:
    """Generate a detailed carbon emissions report."""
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

    estimates = []
    total_cost = 0.0
    for spec in resources:
        try:
            estimate = calculate_carbon(spec)
            cost = estimate_cost(spec, pricing_client=pricing_client)
            if cost.monthly_usd > 0:
                estimate = estimate.model_copy(
                    update={"estimated_monthly_cost_usd": cost.monthly_usd}
                )
                total_cost += cost.monthly_usd
            estimates.append(estimate)
        except CarbonShiftError as e:
            console.print(f"[yellow]Warning:[/yellow] Skipping {spec.name}: {e}")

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
        grid_data=GRID_SOURCE,
    )

    # Output the main table/report
    if format == "json":
        typer.echo(format_json(result))
    elif format == "markdown":
        typer.echo(format_markdown(result))
    else:
        format_table(result)

        # Add equivalencies for table output
        if result.total_carbon_kg_per_month > 0:
            out = Console()
            out.print("[bold]What does this mean?[/bold]\n")
            equivalencies = kg_co2_to_equivalencies(result.total_carbon_kg_per_month)
            for equiv in equivalencies.values():
                out.print(f"  {equiv}")
            out.print()

    # AI insights
    if insights:
        from carbonshift.core.clients.llm import LLMClient
        from carbonshift.core.insights import prepare_insight_context
        from carbonshift.formatters.insights import format_insights

        llm_client = LLMClient()
        if llm_client.is_configured:
            context = prepare_insight_context(result)
            ai_output = llm_client.generate_insights(result, context)
            format_insights(ai_output)
        else:
            console.print(
                "[yellow]Warning:[/yellow] --insights requested but no API key set. "
                "Set ANTHROPIC_API_KEY or OPENAI_API_KEY."
            )
