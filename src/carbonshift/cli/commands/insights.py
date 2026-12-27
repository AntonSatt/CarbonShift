"""carbonshift insights — AI-powered sustainability recommendations."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from carbonshift.cli.warnings import warn_skipped
from carbonshift.core.clients.llm import LLMClient
from carbonshift.core.insights import prepare_insight_context
from carbonshift.core.scan import scan_resources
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

    result = scan_resources(resources, str(terraform), on_skip=warn_skipped)

    # Generate and display insights
    console.print("[dim]Generating AI insights...[/dim]")
    context = prepare_insight_context(result)
    ai_output = llm_client.generate_insights(result, context)
    format_insights(ai_output)
