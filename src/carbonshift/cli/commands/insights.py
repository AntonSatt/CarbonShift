"""carbonshift insights — AI-powered sustainability recommendations."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.calculators.cost import estimate_cost
from carbonshift.core.clients.llm import LLMClient
from carbonshift.core.insights import prepare_insight_context
from carbonshift.core.models import ScanResult
from carbonshift.exceptions import CarbonShiftError
from carbonshift.formatters.insights import format_insights
from carbonshift.parsers.terraform import parse_terraform_json

console = Console(stderr=True)


def insights(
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
) -> None:
    """Generate AI-powered sustainability recommendations for your infrastructure."""
    # Check LLM configuration first
    llm_client = LLMClient()
    if not llm_client.is_configured:
        console.print(
            "[red]Error:[/red] No LLM API key configured. "
            "Set ANTHROPIC_API_KEY or OPENAI_API_KEY."
        )
        raise typer.Exit(code=1)

    # Parse and scan
    try:
        resources = parse_terraform_json(terraform)
    except CarbonShiftError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    if not resources:
        console.print("[yellow]No supported resources found.[/yellow]")
        raise typer.Exit(code=0)

    # Calculate carbon and cost
    estimates = []
    total_cost = 0.0
    for spec in resources:
        try:
            est = calculate_carbon(spec)
            cost = estimate_cost(spec)
            if cost.monthly_usd > 0:
                est = est.model_copy(update={"estimated_monthly_cost_usd": cost.monthly_usd})
                total_cost += cost.monthly_usd
            estimates.append(est)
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
    )

    # Generate and display insights
    console.print("[dim]Generating AI insights...[/dim]")
    context = prepare_insight_context(result)
    ai_output = llm_client.generate_insights(result, context)
    format_insights(ai_output)
