"""Grid carbon intensity (gCO2e/kWh) by cloud region.

One source for every region, so that regions can be compared with each other.
The numbers live in grid/electricity_maps.json, which has its own licence.
"""

import json
from importlib.resources import files

from carbonshift.core.data.region_zones import REGION_ZONES
from carbonshift.core.models import DataSource

_DATA = json.loads(
    files("carbonshift.core.data").joinpath("grid/electricity_maps.json").read_text("utf-8")
)

GRID_SOURCE = DataSource(**_DATA["source"])

GRID_INTENSITY: dict[str, dict[str, float]] = {
    provider: {region: float(_DATA["zones"][zone]) for region, zone in regions.items()}
    for provider, regions in REGION_ZONES.items()
}

AWS_GRID_INTENSITY = GRID_INTENSITY["aws"]
GCP_GRID_INTENSITY = GRID_INTENSITY["gcp"]
AZURE_GRID_INTENSITY = GRID_INTENSITY["azure"]
