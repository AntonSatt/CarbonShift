"""Web app: a map and a ranked list on top of the same engine as the command line.

It stores nothing and calls no other service.
"""

import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from carbonshift import __version__
from carbonshift.core.compare import all_places, compare_places
from carbonshift.core.data.grid_intensity import GRID_SOURCE, ZONE_INTENSITY
from carbonshift.core.data.instance_match import INSTANCE_TYPES
from carbonshift.core.data.region_locations import REGION_LOCATIONS
from carbonshift.core.data.server_prices import PRICE_SOURCES, hourly_price
from carbonshift.core.models import Comparison, DataSource, PriceSource
from carbonshift.core.servers import Server, to_resource
from carbonshift.exceptions import CarbonShiftError
from carbonshift.parsers.terraform import PLAN_FIELDS, parse_terraform_data

MAX_PLAN_BYTES = 1_000_000
MAX_PLAN_RESOURCES = 200
STATIC = Path(__file__).parent / "static"
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "font-src 'self'; img-src 'self' data:; connect-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Content-Type-Options": "nosniff",
}

app = FastAPI(
    title="CarbonShift", version=__version__, docs_url=None, redoc_url=None, openapi_url=None
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


class RegionOption(BaseModel):
    region: str
    name: str
    lat: float
    lon: float


class ServerType(BaseModel):
    name: str
    vcpus: int
    memory_gb: float


class ProviderOptions(BaseModel):
    regions: list[RegionOption]
    server_types: list[ServerType]


class Options(BaseModel):
    plan_fields: list[str]
    providers: dict[str, ProviderOptions]
    country_intensity: dict[str, float]
    grid_data: DataSource
    server_prices: dict[str, PriceSource]


class PlanComparison(BaseModel):
    resource_count: int
    comparison: Comparison


@app.middleware("http")
async def add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.get("/api/options")
def options() -> Options:
    """What can be chosen, and the electricity of each country for the map."""
    return Options(
        plan_fields=PLAN_FIELDS,
        providers={
            provider: ProviderOptions(
                regions=[
                    RegionOption(region=region, **place)
                    for region, place in sorted(places.items(), key=lambda p: p[1]["name"])
                ],
                server_types=[
                    ServerType(name=name, vcpus=spec.vcpus, memory_gb=spec.memory_gb)
                    for name, spec in INSTANCE_TYPES[provider].items()
                    if any(hourly_price(provider, name, region) for region in places)
                ],
            )
            for provider, places in REGION_LOCATIONS.items()
        },
        country_intensity={z: v for z, v in ZONE_INTENSITY.items() if len(z) == 2},
        grid_data=GRID_SOURCE,
        server_prices=PRICE_SOURCES,
    )


@app.get("/api/compare")
def compare(server: Annotated[Server, Query()]) -> Comparison:
    """The same servers in every other region."""
    try:
        return compare_places([to_resource(server)], all_places())
    except CarbonShiftError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/compare-plan")
async def compare_plan(request: Request) -> PlanComparison:
    """The resources of a Terraform plan, already stripped by the page, in every region."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_PLAN_BYTES:
            raise HTTPException(status_code=413, detail="The plan is too large.")
    try:
        resources = parse_terraform_data(json.loads(body))
    except (CarbonShiftError, ValueError, TypeError, AttributeError, RecursionError) as error:
        raise HTTPException(status_code=400, detail="The plan could not be read.") from error
    if not resources:
        raise HTTPException(
            status_code=400, detail="The plan has no AWS, Azure or Google resource that we know."
        )
    if len(resources) > MAX_PLAN_RESOURCES:
        raise HTTPException(
            status_code=413, detail=f"At most {MAX_PLAN_RESOURCES} resources. Use the command line."
        )
    try:
        return PlanComparison(
            resource_count=len(resources),
            comparison=await run_in_threadpool(compare_places, resources, all_places()),
        )
    except CarbonShiftError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


app.mount("/", StaticFiles(directory=STATIC, html=True))
