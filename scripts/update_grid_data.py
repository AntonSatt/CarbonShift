"""Fetch yearly grid carbon intensity and write the data file the engine reads.

Usage: python scripts/update_grid_data.py 2025

The numbers come from Electricity Maps, republished by the Green Web Foundation
in CO2.js under the Open Database License. Review the diff before committing.
"""

import json
import sys
from datetime import date
from pathlib import Path

import httpx

TARGET = Path(__file__).parent.parent / "src/carbonshift/core/data/grid/electricity_maps.json"
REPO = "https://github.com/thegreenwebfoundation/co2.js"
RAW = "https://raw.githubusercontent.com/thegreenwebfoundation/co2.js/main"


def main(year: int) -> None:
    path = f"data/output/electricity-maps/yearly_{year}.json"
    response = httpx.get(f"{RAW}/{path}", timeout=30)
    response.raise_for_status()

    zones = {}
    for zone, entry in sorted(response.json().items()):
        intensity = entry["carbonIntensity"]
        if intensity["unit"] != "gCO2eq/kWh":
            raise SystemExit(f"Unexpected unit for {zone}: {intensity['unit']}")
        zones[zone] = intensity["value"]

    data = {
        "source": {
            "name": "Electricity Maps",
            "year": year,
            "unit": "gCO2e/kWh",
            "basis": "yearly average, consumption-based",
            "license": "ODbL-1.0",
            "url": f"{REPO}/blob/main/{path}",
            "retrieved": date.today().isoformat(),
        },
        "zones": zones,
    }
    TARGET.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(zones)} zones for {year}")


if __name__ == "__main__":
    main(int(sys.argv[1]))
