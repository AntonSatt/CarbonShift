"""Tests for the MCP server, through a real client."""

import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

from carbonshift.mcp_server import server

FRANKFURT = {"provider": "aws", "region": "eu-central-1", "instance_type": "m5.large", "count": 4}


async def call(tool: str, **arguments):
    async with Client(server) as client:
        return await client.call_tool(tool, arguments)


async def test_estimate_names_range_and_source():
    answer = (await call("estimate", servers=[FRANKFURT])).structured_content
    assert answer["low_carbon_kg_per_month"] < answer["total_carbon_kg_per_month"]
    assert answer["grid_data"]["name"] == "Electricity Maps"


async def test_compare_within_a_country():
    answer = (await call("compare", servers=[FRANKFURT], countries=["SE"])).structured_content
    assert {p["country"] for p in answer["places"]} == {"SE"}


async def test_compare_by_cost():
    answer = (await call("compare", servers=[FRANKFURT], sort_by="cost")).structured_content
    costs = [p["cost_usd_per_month"] for p in answer["places"]]
    assert costs == sorted(costs)


async def test_terraform_plan(sample_terraform_json: Path):
    answer = await call("estimate", terraform_plan=str(sample_terraform_json))
    assert answer.structured_content["resource_count"] > 0


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({}, "either servers or terraform_plan"),
        ({"servers": [{**FRANKFURT, "region": "eu-nort-1"}]}, "Did you mean eu-north-1"),
        ({"terraform_plan": "/missing.json"}, "File not found"),
    ],
)
async def test_mistakes_are_explained(arguments, message):
    answer = await call("estimate", **arguments)
    assert answer.is_error
    assert message in answer.content[0].text


async def test_the_command_speaks_mcp():
    command = StdioServerParameters(command=sys.executable, args=["-m", "carbonshift", "mcp"])
    async with Client(command) as client:
        tools = (await client.list_tools()).tools
    assert {t.name for t in tools} == {"list_options", "estimate", "compare"}
