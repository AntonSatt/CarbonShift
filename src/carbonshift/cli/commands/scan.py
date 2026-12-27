"""carbonshift scan — analyze carbon emissions of Terraform infrastructure."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from carbonshift.cli.warnings import warn_skipped
from carbonshift.core.models import ResourceSpec
from carbonshift.core.scan import scan_resources
from carbonshift.exceptions import CarbonShiftError
from carbonshift.formatters.json_fmt import format_json
from carbonshift.formatters.markdown import format_markdown
from carbonshift.formatters.table import format_table
from carbonshift.parsers.terraform import parse_terraform_json

console = Console(stderr=True)


def scan(
    terraform: Annotated[
        Path | None,
        typer.Option(
            "--terraform",
            "-t",
            help="Path to Terraform JSON file (output of 'terraform show -json') or .tfstate file.",
            exists=True,
            readable=True,
        ),
    ] = None,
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
    # Cloud account scanning flags
    aws: Annotated[
        bool,
        typer.Option(
            "--aws",
            help="Scan running AWS infrastructure (requires boto3).",
        ),
    ] = False,
    azure: Annotated[
        bool,
        typer.Option(
            "--azure",
            help="Scan running Azure infrastructure (requires azure-sdk).",
        ),
    ] = False,
    gcp: Annotated[
        bool,
        typer.Option(
            "--gcp",
            help="Scan running GCP infrastructure (requires google-cloud SDK).",
        ),
    ] = False,
    aws_region: Annotated[
        str,
        typer.Option(
            "--aws-region",
            help="AWS region to scan.",
        ),
    ] = "us-east-1",
    azure_subscription: Annotated[
        str,
        typer.Option(
            "--azure-subscription",
            help="Azure subscription ID to scan.",
        ),
    ] = "",
    gcp_project: Annotated[
        str,
        typer.Option(
            "--gcp-project",
            help="GCP project ID to scan.",
        ),
    ] = "",
) -> None:
    """Scan a Terraform project or live cloud account and estimate carbon emissions."""
    # Determine resource source
    cloud_flags = sum([aws, azure, gcp])
    if cloud_flags > 1:
        console.print("[red]Error:[/red] Use only one of --aws, --azure, --gcp at a time.")
        raise typer.Exit(code=1)

    if terraform is None and cloud_flags == 0:
        console.print(
            "[red]Error:[/red] Provide --terraform <path> or a cloud flag (--aws, --azure, --gcp)."
        )
        raise typer.Exit(code=1)

    resources: list[ResourceSpec] = []
    source_label = ""

    if terraform is not None:
        try:
            resources = parse_terraform_json(terraform)
            source_label = str(terraform)
        except CarbonShiftError as e:
            console.print(f"[red]Error:[/red] {e}")
            raise typer.Exit(code=1) from e
    elif aws:
        resources, source_label = _scan_aws(aws_region)
    elif azure:
        resources, source_label = _scan_azure(azure_subscription)
    elif gcp:
        resources, source_label = _scan_gcp(gcp_project)

    if not resources:
        console.print("[yellow]No supported resources found.[/yellow]")
        raise typer.Exit(code=0)

    # Set up live pricing client if requested
    pricing_client = None
    if live_pricing:
        from carbonshift.core.clients.pricing import PricingClient

        pricing_client = PricingClient()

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

    result = scan_resources(
        resources,
        source_label,
        pricing_client=pricing_client,
        intensity_client=em_client,
        on_skip=warn_skipped,
    )

    # Output
    if format == "json":
        typer.echo(format_json(result))
    elif format == "markdown":
        typer.echo(format_markdown(result))
    else:
        format_table(result)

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

    # Threshold check
    if threshold is not None and result.total_carbon_kg_per_month > threshold:
        console.print(
            f"\n[red]Carbon budget exceeded:[/red] "
            f"{result.total_carbon_kg_per_month:.2f} kg > {threshold:.2f} kg CO2e/month"
        )
        raise typer.Exit(code=1)


def _scan_aws(region: str) -> tuple[list[ResourceSpec], str]:
    """Scan AWS infrastructure."""
    try:
        from carbonshift.scanners.aws_scanner import AWSScanner
    except ImportError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    scanner = AWSScanner(region=region)
    if not scanner.is_configured():
        console.print(
            "[red]Error:[/red] AWS credentials not configured. "
            "Set AWS_PROFILE or configure AWS credentials."
        )
        raise typer.Exit(code=1)

    console.print(f"[dim]Scanning AWS resources in {region}...[/dim]")
    resources = scanner.discover_resources()
    return resources, f"aws:{region}"


def _scan_azure(subscription_id: str) -> tuple[list[ResourceSpec], str]:
    """Scan Azure infrastructure."""
    try:
        from carbonshift.scanners.azure_scanner import AzureScanner
    except ImportError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    scanner = AzureScanner(subscription_id=subscription_id)
    if not scanner.is_configured():
        console.print(
            "[red]Error:[/red] Azure credentials not configured. "
            "Set AZURE_SUBSCRIPTION_ID and configure Azure credentials."
        )
        raise typer.Exit(code=1)

    console.print(f"[dim]Scanning Azure subscription {scanner.subscription_id}...[/dim]")
    resources = scanner.discover_resources()
    return resources, f"azure:{scanner.subscription_id}"


def _scan_gcp(project: str) -> tuple[list[ResourceSpec], str]:
    """Scan GCP infrastructure."""
    try:
        from carbonshift.scanners.gcp_scanner import GCPScanner
    except ImportError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    scanner = GCPScanner(project=project)
    if not scanner.is_configured():
        console.print(
            "[red]Error:[/red] GCP credentials not configured. "
            "Set GOOGLE_PROJECT and configure Application Default Credentials."
        )
        raise typer.Exit(code=1)

    console.print(f"[dim]Scanning GCP project {scanner.project}...[/dim]")
    resources = scanner.discover_resources()
    return resources, f"gcp:{scanner.project}"
