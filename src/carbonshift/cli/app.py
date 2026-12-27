"""CarbonShift CLI application."""

import typer

from carbonshift import __version__
from carbonshift.cli.commands.compare import compare
from carbonshift.cli.commands.crosscloud import crosscloud
from carbonshift.cli.commands.diff import diff
from carbonshift.cli.commands.insights import insights
from carbonshift.cli.commands.mcp import mcp
from carbonshift.cli.commands.report import report
from carbonshift.cli.commands.scan import scan

app = typer.Typer(
    name="carbonshift",
    help="Analyze carbon emissions and cost of cloud infrastructure.",
    no_args_is_help=True,
)

app.command()(scan)
app.command()(compare)
app.command()(report)
app.command()(diff)
app.command()(crosscloud)
app.command()(insights)
app.command()(mcp)


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"carbonshift {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """CarbonShift: Carbon emissions and cost analysis for cloud infrastructure."""
