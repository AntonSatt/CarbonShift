"""Guards for the fetched prices and the script that fetches them."""

import importlib.util
from pathlib import Path

import pytest

from carbonshift.core.data.instance_types import AZURE_INSTANCE_TYPES
from carbonshift.core.data.region_zones import REGION_ZONES
from carbonshift.core.data.server_prices import PRICE_SOURCES, hourly_price

SCRIPT = Path(__file__).parents[2] / "scripts/update_prices.py"
spec = importlib.util.spec_from_file_location("update_prices", SCRIPT)
update_prices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(update_prices)


@pytest.mark.parametrize(
    ("provider", "server_type"),
    [("aws", "m5.large"), ("azure", "Standard_D2s_v5"), ("gcp", "e2-standard-2")],
)
def test_a_common_server_has_a_price_almost_everywhere(provider, server_type):
    prices = [hourly_price(provider, server_type, region) for region in REGION_ZONES[provider]]
    known = [p for p in prices if p is not None]
    assert len(known) > 0.9 * len(prices)
    assert all(0.05 < p < 0.25 for p in known)


def test_every_region_sells_something():
    for region in REGION_ZONES["azure"]:
        assert any(hourly_price("azure", t, region) for t in AZURE_INSTANCE_TYPES), region


def test_unknown_is_none_not_zero():
    assert hourly_price("aws", "m5.large", "nowhere") is None
    assert hourly_price("gcp", "nothing", "europe-north2") is None


def test_only_google_is_approximate():
    assert [p for p, source in PRICE_SOURCES.items() if source.approximate] == ["gcp"]


AZURE_ITEM = {
    "armRegionName": "swedencentral",
    "productName": "Virtual Machines Dsv5 Series",
    "skuName": "Standard_D2s_v5",
    "meterName": "D2s v5",
    "unitOfMeasure": "1 Hour",
    "unitPrice": 0.102,
}


def test_azure_rebates_and_windows_are_skipped():
    assert update_prices.is_plain_azure_server(AZURE_ITEM)
    assert not update_prices.is_plain_azure_server(
        {**AZURE_ITEM, "skuName": "Standard_D2s_v5 Spot"}
    )
    windows = {**AZURE_ITEM, "productName": "Virtual Machines Dsv5 Series Windows"}
    assert not update_prices.is_plain_azure_server(windows)


def test_aws_notes_above_the_table_are_skipped():
    lines = [
        '"FormatVersion","v1.0"',
        '"SKU","TermType","Tenancy"',
        '"A","OnDemand","Shared","Linux","Used"',
        '"B","Reserved"',
    ]
    assert [row["SKU"] for row in update_prices.aws_rows(iter(lines))] == ["A"]


def test_suspicious_changes_stop_the_update():
    old = {"m5.large": {"a": 0.1, "b": 0.1}}
    update_prices.check("aws", old, {"m5.large": {"a": 0.12, "b": 0.1}})
    with pytest.raises(SystemExit, match="became"):
        update_prices.check("aws", old, {"m5.large": {"a": 1.0, "b": 0.1}})
    with pytest.raises(SystemExit, match="gone"):
        update_prices.check("aws", old, {"m5.large": {"a": 0.1}})
    with pytest.raises(SystemExit, match="no prices"):
        update_prices.check("aws", old, {})
