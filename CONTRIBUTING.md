# Contributing to CarbonShift

## Development Setup

```bash
git clone https://github.com/AntonSatt/CarbonShift.git
cd CarbonShift
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Run the full check suite:

```bash
pytest --cov=carbonshift
ruff check src/ tests/
ruff format --check src/ tests/
mypy src/
node --test tests/test_web/logic.test.js
```

## Project Structure

```
src/carbonshift/
├── cli/                  # Typer CLI commands
│   ├── app.py            # App entry point, command registration
│   └── commands/         # One file per command (scan, compare, report, mcp and more)
├── core/
│   ├── models.py         # Pydantic models (ResourceSpec, CarbonEstimate, ScanResult, etc.)
│   ├── scan.py           # The one way from resources to a result
│   ├── compare.py        # The one way to compare places
│   ├── servers.py        # Servers described without Terraform
│   ├── calculators/      # Carbon, cost, diff, equivalency calculators
│   ├── clients/          # External API clients (Electricity Maps, LLM)
│   ├── data/             # Data with sources: grid, prices, regions, server types
│   ├── providers/        # Cloud provider implementations (AWS, Azure, GCP)
│   └── insights.py       # AI insight context preparation and prompts
├── formatters/           # Output formatters (table, JSON, markdown, insights)
├── parsers/              # Terraform parser
├── scanners/             # Live cloud account scanners (AWS, Azure, GCP)
├── web/                  # The web app
├── mcp_server.py         # MCP server for AI assistants
└── exceptions.py         # Custom exceptions
```

## Conventions

### Code Style

- **Type hints everywhere** — mypy strict mode is enforced
- **Pydantic models** for all structured data crossing module boundaries
- **Line length** — 100 characters (configured in ruff)
- **Imports** — sorted by ruff (`isort` compatible)

### Testing

- Tests are required for all calculator and business logic
- Test files mirror the source structure under `tests/`
- Use `pytest` fixtures for common test data (see `tests/conftest.py`)
- Mock external API calls — never make real HTTP requests in tests

### Commits

- Keep commits focused on a single change
- Use conventional commit style: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`

## How to Add a New Cloud Provider

1. Add it to `CloudProvider` in `core/models.py`.
2. In `core/data/`: regions with grid zone and owner in `region_zones.py`, name and position in `region_locations.json`, PUE in `pue.py` and power use in `coefficients.py`. Name the source of every number.
3. Fetch prices, and server types if the price list has them, in `scripts/update_prices.py`, and run it.
4. Add its name and defaults at the top of `web/static/app.js`.
5. To read its Terraform resources, add a class in `core/providers/` and register it in `core/providers/__init__.py`. Attributes it reads go in `PLAN_FIELDS`.

## How to Add a New Resource Type

1. **Add the mapper function** in the appropriate provider file (e.g., `providers/aws.py`):
   ```python
   def _map_aws_new_resource(config: dict[str, Any]) -> ResourceSpec:
       return ResourceSpec(
           name=config.get("name", "default"),
           resource_type=ResourceType.COMPUTE,  # or STORAGE, DATABASE, etc.
           provider=CloudProvider.AWS,
           region=_extract_region(config),
           terraform_type="aws_new_resource",
           # ... resource-specific fields
       )
   ```

2. **Register the mapper** in `_TF_RESOURCE_MAPPERS`:
   ```python
   _TF_RESOURCE_MAPPERS = {
       # ... existing mappers
       "aws_new_resource": _map_aws_new_resource,
   }
   ```

3. **Add cost estimation** in `calculators/cost.py` if the resource has a distinct pricing model

4. **Add carbon coefficients** if needed in `data/coefficients.py`

5. **Update docs/METHODOLOGY.md** with the power model for the new resource type

6. **Add tests** — at minimum, test the mapper function and cost estimation

## Data Sources

All coefficients and methodology are documented in [docs/METHODOLOGY.md](docs/METHODOLOGY.md). When adding or updating data:

- Cite the source (URL, paper, date accessed)
- Keep `docs/METHODOLOGY.md` in sync with code
- Prefer conservative estimates when data is uncertain
- Static pricing data uses baseline region prices with regional multipliers

## API Client Pattern

When adding a new external API client, follow the pattern in `src/carbonshift/core/clients/electricity_maps.py`:

- Use `@dataclass` (not Pydantic — these are internal, not serialized)
- Configure via environment variables in `__post_init__`
- Expose `is_configured` property
- Implement in-memory cache with configurable TTL
- Always fall back to static data on failure
- Use `httpx` for HTTP requests with explicit timeouts
- Handle all exceptions gracefully — never let an API failure crash a scan

## Releases

Versions follow [semantic versioning](https://semver.org) and are published as GitHub releases. Change the number in `pyproject.toml`, `src/carbonshift/__init__.py` and the README, merge, and create the release with a tag such as `v2.1.0`. The weekly price updates need no release.
