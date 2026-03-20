# Contributing to CarbonShift

## Development Setup

```bash
git clone https://github.com/carbonshift/carbonshift.git
cd carbonshift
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
```

## Project Structure

```
src/carbonshift/
├── cli/                  # Typer CLI commands
│   ├── app.py            # App entry point, command registration
│   └── commands/         # One file per command (scan, compare, report, diff, crosscloud, insights)
├── core/
│   ├── models.py         # Pydantic models (ResourceSpec, CarbonEstimate, ScanResult, etc.)
│   ├── calculators/      # Carbon, cost, diff, equivalency calculators
│   ├── clients/          # External API clients (Electricity Maps, pricing, LLM)
│   ├── data/             # Static data (coefficients, pricing, grid intensity, instance types)
│   ├── providers/        # Cloud provider implementations (AWS, Azure, GCP)
│   └── insights.py       # AI insight context preparation and prompts
├── formatters/           # Output formatters (table, JSON, markdown, insights)
├── parsers/              # Terraform parser
├── scanners/             # Live cloud account scanners (AWS, Azure, GCP)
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

1. **Create the provider** in `src/carbonshift/core/providers/<cloud>.py`:
   - Subclass `CloudProviderBase` from `providers/base.py`
   - Implement `get_regions()`, `get_carbon_intensity()`, `get_instance_spec()`, `map_terraform_resource()`
   - Create mapper functions for each Terraform resource type
   - Register mappers in `_TF_RESOURCE_MAPPERS` dict

2. **Add static data** in `src/carbonshift/core/data/`:
   - Grid intensity data in `grid_intensity.py`
   - Instance type specs in `instance_types.py`
   - Pricing data in `pricing.py`

3. **Register the provider** in `src/carbonshift/parsers/terraform.py`

4. **Add cost estimation** in `src/carbonshift/core/calculators/cost.py`

5. **Add tests** in `tests/test_providers/test_<cloud>.py`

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
