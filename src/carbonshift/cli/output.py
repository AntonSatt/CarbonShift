"""Small things the commands share when they talk to the user."""

from rich.console import Console

from carbonshift.core.models import ResourceSpec


def warn_skipped(spec: ResourceSpec, error: Exception) -> None:
    """Tell the user that a resource is missing from the result, and why."""
    Console(stderr=True).print(f"[yellow]Warning:[/yellow] Skipping {spec.name}: {error}")


def savings_style(saved: float) -> str:
    """Green for a saving, red for the opposite, dim for no change."""
    return "green" if saved > 0 else "red" if saved < 0 else "dim"
