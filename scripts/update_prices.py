"""Fetch list prices for the server types we know, in every region.

Usage: python scripts/update_prices.py

AWS, Azure, Scaleway and OVHcloud publish their list prices openly, so no account or key
is needed. Google requires a key and is not included yet. Euro prices are converted with
the daily rate of the European Central Bank. Prices are for Linux, on demand,
on shared hardware, in US dollars per hour, without tax.
"""

import csv
import json
import re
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
SCALEWAY = "https://api.scaleway.com/product-catalog/v2alpha1/public-catalog/products"
OVHCLOUD = "https://eu.api.ovh.com/v1/order/catalog/public/cloud"
OVHCLOUD_FAMILIES = ("b3-", "c3-", "r3-", "d2-")
OVHCLOUD_THREE_ZONES = ("PAR", "MIL")
EURO = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
MAX_CHANGE = 0.5
MAX_MISSING = 0.05

Prices = dict[str, dict[str, float]]
Types = dict[str, dict[str, float | bool]]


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
        rate = dollars_per_euro(client)
        types: dict[str, Types] = {}
        for provider, fetch, name, url in (
            ("scaleway", scaleway, "Scaleway", "https://www.scaleway.com/en/pricing/"),
            ("ovhcloud", ovhcloud, "OVHcloud", "https://www.ovhcloud.com/en/public-cloud/prices/"),
        ):
            prices, types[provider] = fetch(client, rate)
            fetched[provider] = (name, url, prices)
    for provider, (_, _, prices) in fetched.items():
        check(provider, old.get(provider, {}).get("hourly", {}), prices)

    data = {
        provider: {
            "source": {"name": name, "url": url, "retrieved": date.today().isoformat()},
            "hourly": {t: dict(sorted(p.items())) for t, p in sorted(prices.items())},
        }
        for provider, (name, url, prices) in fetched.items()
    }
    for provider, found in types.items():
        data[provider]["types"] = dict(sorted(found.items()))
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


def dollars_per_euro(client: httpx.Client) -> float:
    match = re.search(r"currency='USD' rate='([\d.]+)'", client.get(EURO).text)
    if match is None or not 0.5 < float(match[1]) < 2:
        raise SystemExit("No usable exchange rate")
    return float(match[1])


def scaleway(client: httpx.Client, rate: float) -> tuple[Prices, Types]:
    """The cheapest zone of each region, for x64 servers without GPU or Windows."""
    products: list[dict] = []
    page = 1
    while True:
        params = {"product_types": "instance", "page_size": 100, "page": page}
        answer = client.get(SCALEWAY, params=params).raise_for_status().json()
        products += answer["products"]
        if not answer["products"] or len(products) >= answer["total_count"]:
            break
        page += 1

    prices: Prices = {}
    types: Types = {}
    for product in products:
        hardware = product["properties"].get("hardware") or {}
        cpu, name = hardware.get("cpu") or {}, product["product"]
        region = product["locality"].get("zone", "").rpartition("-")[0]
        price = product["price"]["retail_price"]
        euros = price["units"] + price["nanos"] / 1e9
        if (
            product["status"] != "general_availability"
            or product["unit_of_measure"] != {"unit": "hour", "size": 1}
            or price["currency_code"] != "EUR"
            or region not in REGION_ZONES["scaleway"]
            or cpu.get("arch") != "x64"
            or hardware.get("gpu")
            or name.endswith("-WIN")
            or euros <= 0
        ):
            continue
        types[name] = {
            "vcpus": cpu["virtual"]["count"],
            "memory_gb": round(hardware["ram"]["size"] / 2**30, 1),
            "shared": bool(cpu.get("shared")),
        }
        regions = prices.setdefault(name, {})
        regions[region] = min(round(euros * rate, 5), regions.get(region, float("inf")))
    return prices, types


def ovhcloud(client: httpx.Client, rate: float) -> tuple[Prices, Types]:
    """The same price in all regions, except those with three zones."""
    catalog = client.get(OVHCLOUD, params={"ovhSubsidiary": "IE"}).raise_for_status().json()
    if catalog["locale"]["currencyCode"] != "EUR":
        raise SystemExit("ovhcloud: expected prices in euro")
    plans = {plan["planCode"]: plan for plan in catalog["addons"]}

    prices: Prices = {}
    types: Types = {}
    for code, plan in plans.items():
        name, _, kind = code.partition(".")
        if not name.startswith(OVHCLOUD_FAMILIES) or kind != "consumption":
            continue
        technical = plan["blobs"]["technical"]
        if technical["os"]["family"] != "linux" or "gpu" in technical:
            continue
        types[name] = {
            "vcpus": technical["cpu"]["cores"],
            "memory_gb": technical["memory"]["size"],
            "shared": name.startswith("d2-"),
        }
        for region in REGION_ZONES["ovhcloud"]:
            regional = f"{code}.3AZ" if region in OVHCLOUD_THREE_ZONES else code
            if regional in plans:
                euros = plans[regional]["pricings"][0]["price"] / 1e8
                prices.setdefault(name, {})[region] = round(euros * rate, 5)
    return prices, types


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
