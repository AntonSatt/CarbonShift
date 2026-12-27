"""City or area and approximate coordinates of each cloud region.

Coordinates come from the Green Software Foundation region table, completed
and corrected by hand.
They place a region on a map, not a building.
"""

import json
from importlib.resources import files
from typing import TypedDict


class Location(TypedDict):
    name: str
    lat: float
    lon: float


REGION_LOCATIONS: dict[str, dict[str, Location]] = json.loads(
    files("carbonshift.core.data").joinpath("region_locations.json").read_text("utf-8")
)
