"""Tests for the web app."""

from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from carbonshift.core.data.region_locations import REGION_LOCATIONS
from carbonshift.core.data.region_zones import REGION_ZONES
from carbonshift.parsers.terraform import PLAN_FIELDS
from carbonshift.web.app import app
from tests.conftest import (
    SAMPLE_AZURE_TERRAFORM_JSON,
    SAMPLE_GCP_TERRAFORM_JSON,
    SAMPLE_TERRAFORM_SHOW_JSON,
)

client = TestClient(app)
FRANKFURT = {"provider": "aws", "region": "eu-central-1", "instance_type": "m5.large"}


def test_compare_answers_like_the_engine():
    answer = client.get("/api/compare", params={**FRANKFURT, "count": 12}).json()
    assert answer["current"]["name"] == "Frankfurt"
    assert answer["places"][0]["saved_carbon_kg"] > 0


def test_half_the_hours_is_half_of_everything():
    whole = client.get("/api/compare", params=FRANKFURT).json()["current"]
    half = client.get("/api/compare", params={**FRANKFURT, "hours_per_month": 365}).json()[
        "current"
    ]
    for value in ("total_carbon_kg_per_month", "cost_usd_per_month"):
        assert half[value] == pytest.approx(whole[value] / 2, rel=0.01)


@pytest.mark.parametrize(
    ("change", "status"),
    [({"region": "eu-nort-1"}, 400), ({"provider": "evil"}, 422), ({"count": 0}, 422)],
)
def test_bad_values_are_refused(change, status):
    assert client.get("/api/compare", params={**FRANKFURT, **change}).status_code == status


def test_every_offered_server_type_can_be_calculated():
    providers = client.get("/api/options").json()["providers"]
    for provider, options in providers.items():
        for server_type in options["server_types"]:
            query = {
                "provider": provider,
                "region": options["regions"][0]["region"],
                "instance_type": server_type["name"],
            }
            answer = client.get("/api/compare", params=query)
            assert answer.status_code == 200, query
            assert any(p["cost_usd_per_month"] for p in answer.json()["places"]), query


def without_names(value):
    """What plan.js does: keep only the allowed fields."""
    if isinstance(value, dict):
        return {k: without_names(v) for k, v in value.items() if k in PLAN_FIELDS}
    return [without_names(v) for v in value] if isinstance(value, list) else value


@pytest.mark.parametrize(
    "plan", [SAMPLE_TERRAFORM_SHOW_JSON, SAMPLE_GCP_TERRAFORM_JSON, SAMPLE_AZURE_TERRAFORM_JSON]
)
def test_stripped_plan_gives_the_same_answer(plan):
    plan, stripped = deepcopy(plan), deepcopy(plan)
    for resource in plan["values"]["root_module"]["resources"]:
        # The samples have hints of our own that Terraform never writes
        resource["values"] = {k: v for k, v in resource["values"].items() if k[0] != "_"}
    for resource in stripped["values"]["root_module"]["resources"]:
        resource["values"] = without_names(resource["values"])
    whole, less = (client.post("/api/compare-plan", json=p).json() for p in (plan, stripped))
    assert whole["resource_count"] == less["resource_count"] > 1
    for value in ("total_carbon_kg_per_month", "cost_usd_per_month"):
        assert whole["comparison"]["current"][value] == less["comparison"]["current"][value]


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (b"not json", 400),
        (b"[]", 400),
        (b'{"format_version": "1.0"}', 400),
        (b'{"format_version": "1.0", "values": 3}', 400),
        (b" " * 1_000_001, 413),
    ],
)
def test_bad_plans_are_refused(body, status):
    assert client.post("/api/compare-plan", content=body).status_code == status


def test_every_region_has_a_location():
    for provider, regions in REGION_ZONES.items():
        assert REGION_LOCATIONS[provider].keys() == regions.keys()


def test_the_map_is_compressed():
    answer = client.get("/map.json", headers={"Accept-Encoding": "gzip"})
    assert answer.headers["content-encoding"] == "gzip"
    assert {"SE", "US", "NZ"} <= {country["code"] for country in answer.json()}


def test_page_has_security_headers():
    page = client.get("/")
    assert "CarbonShift" in page.text
    assert "default-src 'none'" in page.headers["content-security-policy"]
