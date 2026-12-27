"""Tests for the web app."""

import json

import pytest
from fastapi.testclient import TestClient

from carbonshift.core.data.region_locations import REGION_LOCATIONS
from carbonshift.core.data.region_zones import REGION_ZONES
from carbonshift.web.app import STATIC, app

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


def test_every_region_is_on_the_map():
    world = json.loads((STATIC / "map.json").read_text())["views"]["World"]["places"]
    for provider, regions in REGION_ZONES.items():
        assert REGION_LOCATIONS[provider].keys() == regions.keys()
        assert {f"{provider}/{region}" for region in regions} <= world.keys()


def test_page_has_security_headers():
    page = client.get("/")
    assert "CarbonShift" in page.text
    assert "default-src 'none'" in page.headers["content-security-policy"]
