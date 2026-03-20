"""Format AI-generated sustainability insights for terminal output."""

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel


def format_insights(text: str) -> None:
    """Display AI insights in a Rich panel with markdown formatting."""
    console = Console()
    md = Markdown(text)
    panel = Panel(
        md,
        title="AI Sustainability Insights",
        border_style="green",
        padding=(1, 2),
    )
    console.print()
    console.print(panel)
    console.print()
