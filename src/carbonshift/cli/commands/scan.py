"""carbonshift scan — analyze carbon emissions of Terraform infrastructure."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.calculators.cost import estimate_cost
from carbonshift.core.data.grid_intensity import GRID_SOURCE
from carbonshift.core.models import ResourceSpec, ScanResult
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
            cost = estimate_cost(spec, pricing_client=pricing_client)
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
        source_file=source_label,
        grid_intensity_source=grid_source,
        grid_data=GRID_SOURCE,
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
