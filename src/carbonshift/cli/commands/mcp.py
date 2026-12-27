"""carbonshift mcp - let an AI assistant use CarbonShift."""

import typer
from rich.console import Console


def mcp() -> None:
    """Start the MCP server, for AI assistants such as Claude."""
    try:
        from carbonshift.mcp_server import server
    except ModuleNotFoundError as error:
        if error.name is None or error.name.split(".")[0] != "mcp":
            raise
        Console(stderr=True).print(
            "[red]Error:[/red] The MCP server needs an extra package. "
            "Install CarbonShift with [bold]\\[mcp][/bold], see the README."
        )
        raise typer.Exit(code=1) from error
    server.run()
