"""carbonshift diff — compare carbon impact between two Terraform states."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from carbonshift.core.calculators.diff import calculate_diff
from carbonshift.core.models import DiffResult
from carbonshift.exceptions import CarbonShiftError
from carbonshift.formatters.diff_markdown import format_diff_markdown
from carbonshift.parsers.terraform import parse_terraform_json

console = Console(stderr=True)


def _format_diff_table(result: DiffResult) -> str:
    """Simple text table for terminal output."""
    lines = [
        f"{'Status':<10} {'Resource':<40} {'Before':>12} {'After':>12} {'Change':>12}",
        "-" * 88,
    ]
    for d in sorted(
        result.resource_diffs,
        key=lambda x: abs(x.change_carbon_kg_per_month),
        reverse=True,
    ):
        lines.append(
            f"{d.status.value:<10} {d.resource_name:<40} "
            f"{d.before_carbon_kg_per_month:>10.3f}  "
            f"{d.after_carbon_kg_per_month:>10.3f}  "
            f"{d.change_carbon_kg_per_month:>+10.3f}"
        )
    lines.append("-" * 88)
    delta_str = f"{result.delta_kg:+.3f}"
    lines.append(
        f"{'TOTAL':<10} {'':<40} "
        f"{result.before_total_kg:>10.3f}  "
        f"{result.after_total_kg:>10.3f}  "
        f"{delta_str:>10}"
    )
    return "\n".join(lines)


def diff(
    before: Annotated[
        Path,
        typer.Option(
            "--before",
            "-b",
            help="Path to Terraform JSON file representing the base state.",
            exists=True,
            readable=True,
        ),
    ],
    after: Annotated[
        Path,
        typer.Option(
            "--after",
            "-a",
            help="Path to Terraform JSON file representing the head state.",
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
            help="Fail (exit code 1) if carbon delta exceeds this value in kg CO2e/month.",
        ),
    ] = None,
) -> None:
    """Compare carbon impact between two Terraform states."""
    try:
        before_resources = parse_terraform_json(before)
        after_resources = parse_terraform_json(after)
    except CarbonShiftError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    result = calculate_diff(before_resources, after_resources)

    if format == "json":
        typer.echo(result.model_dump_json(indent=2))
    elif format == "markdown":
        typer.echo(format_diff_markdown(result))
    else:
        typer.echo(_format_diff_table(result))

    # Threshold check on delta (absolute change)
    if threshold is not None and result.delta_kg > threshold:
        console.print(
            f"\n[red]Carbon budget exceeded:[/red] "
            f"delta {result.delta_kg:+.2f} kg > {threshold:.2f} kg CO2e/month"
        )
        raise typer.Exit(code=1)
