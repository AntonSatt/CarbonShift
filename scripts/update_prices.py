"""Fetch list prices for the server types we know, in every region.

Usage: python scripts/update_prices.py

AWS and Azure publish their list prices openly, so no account or key is needed.
Google requires a key and is not included yet. Prices are for Linux, on demand,
on shared hardware, in US dollars per hour, without tax.
"""

import csv
import json
import sys
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx

from carbonshift.core.data.instance_types import AWS_INSTANCE_TYPES, AZURE_INSTANCE_TYPES
from carbonshift.core.data.region_zones import REGION_ZONES

TARGET = Path(__file__).parent.parent / "src/carbonshift/core/data/prices/servers.json"
AWS = "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current"
AZURE = "https://prices.azure.com/api/retail/prices"
AWS_WORDS = ('"OnDemand"', '"Shared"', '"Linux"', '"Used"')
MAX_CHANGE = 0.5
MAX_MISSING = 0.05

Prices = dict[str, dict[str, float]]


def main() -> None:
    old = json.loads(TARGET.read_text()) if TARGET.exists() else {}
    with httpx.Client(timeout=120, transport=httpx.HTTPTransport(retries=3)) as client:
        fetched = {
            "aws": ("AWS Price List", "https://aws.amazon.com/ec2/pricing/on-demand/", aws(client)),
            "azure": (
                "Azure Retail Prices",
                "https://azure.microsoft.com/pricing/details/virtual-machines/linux/",
                azure(client),
            ),
        }
    for provider, (_, _, prices) in fetched.items():
        check(provider, old.get(provider, {}).get("hourly", {}), prices)

    data = {
        provider: {
            "source": {"name": name, "url": url, "retrieved": date.today().isoformat()},
            "hourly": {t: dict(sorted(p.items())) for t, p in sorted(prices.items())},
        }
        for provider, (name, url, prices) in fetched.items()
    }
    TARGET.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def aws(client: httpx.Client) -> Prices:
    """Read the price file of each region as a stream: they are up to 500 MB."""
    prices: Prices = {}
    for region in REGION_ZONES["aws"]:
        with client.stream("GET", f"{AWS}/{region}/index.csv") as response:
            response.raise_for_status()
            for row in aws_rows(response.iter_lines()):
                if is_plain_aws_server(row):
                    prices.setdefault(row["Instance Type"], {})[region] = float(row["PricePerUnit"])
        print(f"aws {region}", file=sys.stderr)
    return prices


def aws_rows(lines: Iterator[str]) -> Iterator[dict[str, str]]:
    """The rows that may be plain servers. Parsing all of the millions of rows is slow."""
    header = next(csv.reader(line for line in lines if line.startswith('"SKU"')))
    likely = (line for line in lines if all(word in line for word in AWS_WORDS))
    yield from csv.DictReader(likely, fieldnames=header)


def is_plain_aws_server(row: dict[str, str]) -> bool:
    return (
        row["Instance Type"] in AWS_INSTANCE_TYPES
        and row["TermType"] == "OnDemand"
        and row["Tenancy"] == "Shared"
        and row["Operating System"] == "Linux"
        and row["Pre Installed S/W"] == "NA"
        and row["CapacityStatus"] == "Used"
        and row["MarketOption"] == "OnDemand"
        and row["Unit"] == "Hrs"
        and row["Currency"] == "USD"
        and row["Location Type"] == "AWS Region"
        and float(row["PricePerUnit"]) > 0
    )


def azure(client: httpx.Client) -> Prices:
    prices: Prices = {}
    for server_type in AZURE_INSTANCE_TYPES:
        query = (
            "serviceName eq 'Virtual Machines' and priceType eq 'Consumption' "
            f"and armSkuName eq '{server_type}'"
        )
        url: str | None = AZURE
        params: dict[str, str] | None = {"$filter": query, "currencyCode": "USD"}
        while url:
            response = client.get(url, params=params)
            response.raise_for_status()
            page = response.json()
            for item in page["Items"]:
                if is_plain_azure_server(item):
                    regions = prices.setdefault(server_type, {})
                    regions[item["armRegionName"]] = item["unitPrice"]
            url, params = page.get("NextPageLink"), None
    print("azure", file=sys.stderr)
    return prices


def is_plain_azure_server(item: dict[str, str | float]) -> bool:
    name = f"{item['productName']} {item['skuName']} {item['meterName']}"
    special = ("Windows", "Spot", "Low Priority", "CloudServices", "Cloud Services", "Dedicated")
    return (
        item["armRegionName"] in REGION_ZONES["azure"]
        and item["unitOfMeasure"] == "1 Hour"
        and float(item["unitPrice"]) > 0
        and not any(word in name for word in special)
    )


def check(provider: str, old: Prices, new: Prices) -> None:
    """Stop when the result looks like a changed format rather than changed prices."""
    before = {(t, r): price for t, regions in old.items() for r, price in regions.items()}
    after = {(t, r): price for t, regions in new.items() for r, price in regions.items()}
    if not after:
        raise SystemExit(f"{provider}: no prices found")
    missing = before.keys() - after.keys()
    if before and len(missing) / len(before) > MAX_MISSING:
        raise SystemExit(f"{provider}: {len(missing)} of {len(before)} prices are gone")
    for place in before.keys() & after.keys():
        if abs(after[place] / before[place] - 1) > MAX_CHANGE:
            raise SystemExit(f"{provider} {place}: {before[place]} became {after[place]}")
    changed = sum(before.get(place) != price for place, price in after.items())
    print(f"{provider}: {len(after)} prices, {changed} new or changed, {len(missing)} gone")


if __name__ == "__main__":
    main()
