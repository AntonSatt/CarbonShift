"""Guards for the sourced region data."""

import json

import pytest

from carbonshift.core.data.grid_intensity import GRID_INTENSITY, GRID_SOURCE
from carbonshift.core.data.pue import REGION_PUE
from carbonshift.core.data.region_mapping import EQUIVALENT_REGIONS
from carbonshift.core.data.region_zones import REGION_ZONES
from carbonshift.core.models import ScanResult
from carbonshift.formatters.json_fmt import format_json
from carbonshift.formatters.markdown import format_markdown


def test_source_can_be_cited():
    assert GRID_SOURCE.year >= 2025
    assert GRID_SOURCE.license == "ODbL-1.0"
    assert GRID_SOURCE.url.startswith("https://")


@pytest.mark.parametrize("provider", ["aws", "gcp", "azure"])
def test_intensities_are_plausible(provider):
    assert all(5 < value < 1000 for value in GRID_INTENSITY[provider].values())


def test_zurich_is_not_germany():
    assert REGION_ZONES["aws"]["eu-central-2"] == "CH"


def test_same_grid_gives_same_number_across_clouds():
    ireland = {GRID_INTENSITY["aws"]["eu-west-1"], GRID_INTENSITY["azure"]["northeurope"]}
    assert len(ireland) == 1


def test_pue_only_for_known_regions():
    for provider, regions in REGION_PUE.items():
        assert regions.keys() <= REGION_ZONES[provider].keys()
        assert all(1.0 < value < 1.6 for value in regions.values())


def test_equivalent_regions_have_data():
    for aws, gcp, azure in EQUIVALENT_REGIONS:
        assert aws in GRID_INTENSITY["aws"]
        assert gcp in GRID_INTENSITY["gcp"]
        assert azure in GRID_INTENSITY["azure"]


def test_reports_name_their_source():
    result = ScanResult(grid_data=GRID_SOURCE)
    assert json.loads(format_json(result))["grid_data"]["name"] == "Electricity Maps"
    assert GRID_SOURCE.url in format_markdown(result)
