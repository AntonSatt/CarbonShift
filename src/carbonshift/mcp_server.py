"""MCP server: lets an AI assistant use the same engine as the command line.

It runs on the user's own computer and only talks to the assistant that started it.
"""

from pathlib import Path
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from carbonshift import __version__
from carbonshift.core.compare import all_places, compare_places, country_of
from carbonshift.core.data.instance_match import INSTANCE_TYPES
from carbonshift.core.data.region_locations import REGION_LOCATIONS
from carbonshift.core.data.region_zones import REGION_ZONES
from carbonshift.core.models import CloudProvider, Comparison, ResourceSpec, ScanResult
from carbonshift.core.scan import scan_resources
from carbonshift.core.servers import Server, to_resource
from carbonshift.exceptions import CarbonShiftError
from carbonshift.parsers.terraform import parse_terraform_json

server = MCPServer(
    "carbonshift",
    version=__version__,
    instructions=(
        "Estimates emissions and cost of cloud servers and compares places to run them. "
        "The numbers are estimates: mention the range (low and high) and the grid data source. "
        "Say so when a saving is small. A missing cost means there is no comparable price, "
        "never that it is free. AWS and Azure prices are "
        "list prices, Google prices are approximate: see server_prices. "
        "owner_country tells whose laws the provider answers to, wherever the servers are."
    ),
)

Servers = Annotated[
    list[Server] | None, Field(description="The servers. Use this or terraform_plan.")
]
Plan = Annotated[
    str | None,
    Field(
        description=(
            "Path to the output of 'terraform show -json' or a .tfstate file. "
            "Read locally; only resource types, sizes and regions are returned."
        )
    ),
]


class Region(BaseModel):
    region: str
    name: str
    country: str


class Options(BaseModel):
    regions: list[Region]
    server_types: list[str]


@server.tool()
def list_options(provider: CloudProvider) -> Options:
    """List the regions and server types that can be used for a cloud provider."""
    return Options(
        regions=[
            Region(
                region=region,
                name=REGION_LOCATIONS[provider.value][region]["name"],
                country=country_of(provider, region),
            )
            for region in REGION_ZONES[provider.value]
        ],
        server_types=list(INSTANCE_TYPES[provider.value]),
    )


@server.tool()
def estimate(servers: Servers = None, terraform_plan: Plan = None) -> ScanResult:
    """Estimate monthly emissions, energy and cost where the resources run today."""
    try:
        return scan_resources(_resources(servers, terraform_plan), terraform_plan or "")
    except CarbonShiftError as error:
        raise ToolError(str(error)) from error


@server.tool()
def compare(
    servers: Servers = None,
    terraform_plan: Plan = None,
    providers: Annotated[
        list[CloudProvider] | None, Field(description="Only these clouds. Default: all.")
    ] = None,
    countries: Annotated[
        list[str] | None,
        Field(description="Only regions in these countries, as ISO codes such as SE or DE."),
    ] = None,
    sort_by: Literal["carbon", "cost"] = "carbon",
    limit: Annotated[int, Field(ge=1, le=100)] = 10,
) -> Comparison:
    """Compare other regions and clouds with where the resources run today, best first.

    In another cloud each server is replaced by the cheapest type that is at least as large.
    """
    try:
        resources = _resources(servers, terraform_plan)
        result = compare_places(resources, all_places(providers, countries))
    except CarbonShiftError as error:
        raise ToolError(str(error)) from error
    if sort_by == "cost":
        result.places.sort(
            key=lambda p: float("inf") if p.cost_usd_per_month is None else p.cost_usd_per_month
        )
    result.places = result.places[:limit]
    return result


def _resources(servers: list[Server] | None, plan: str | None) -> list[ResourceSpec]:
    if bool(servers) == bool(plan):
        raise CarbonShiftError("Give either servers or terraform_plan.")
    if servers:
        return [to_resource(s) for s in servers]
    resources = parse_terraform_json(Path(plan or "").expanduser())
    if not resources:
        raise CarbonShiftError("The plan has no resources that CarbonShift knows.")
    return resources
