"""Warnings shared by the commands."""

from rich.console import Console

from carbonshift.core.models import ResourceSpec


def warn_skipped(spec: ResourceSpec, error: Exception) -> None:
    """Tell the user that a resource is missing from the result, and why."""
    Console(stderr=True).print(f"[yellow]Warning:[/yellow] Skipping {spec.name}: {error}")
