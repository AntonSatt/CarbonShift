# CarbonShift v2

## Project Overview
CLI tool for analyzing carbon emissions and cost of cloud infrastructure, focused on Terraform.
Rework of https://github.com/AntonSatt/carbon_shift_website — that was the MVP, this is the real open-source tool.

## Tech Stack
- Python 3.11+, Typer (CLI), Pydantic (models), Rich (formatting)
- Build: Hatchling, not on PyPI yet
- Tests: pytest

## Repository Structure
- `src/carbonshift/` - Main package (src layout)
- `src/carbonshift/cli/` - CLI commands (scan, compare, report)
- `src/carbonshift/core/` - Business logic, calculators, providers, data
- `src/carbonshift/core/scan.py` - The one way from resources to a result. New entry points call this.
- `src/carbonshift/core/compare.py` - The one way to compare places. Never return a guessed price: leave it out and name the resource in `no_price_for`.
- `src/carbonshift/mcp_server.py` - MCP server for AI assistants, three tools on the same engine
- `src/carbonshift/web/` - The web app: FastAPI and plain JavaScript modules, no build step. Decisions live in `static/logic.js`, which has its own tests. Values become text or attributes, never HTML. `static/plan.js` strips Terraform files in the browser: a field the engine should read must be in `PLAN_FIELDS`, and never a name or a secret.
- `src/carbonshift/web/static/map.js` - Our own map, without a library. The land is a canvas picture that follows the camera and is redrawn at most every 160 ms, since drawing all borders for every frame freezes slow machines.
- `scripts/map/` - Draws the borders in `web/static/map.json`, in three levels of detail. A new region needs no redraw, only a line in `region_locations.json`
- `src/carbonshift/parsers/` - Terraform/infrastructure parsers
- `src/carbonshift/formatters/` - Output formatters (table, JSON, markdown)
- `tests/` - pytest tests mirroring src structure
- `docs/METHODOLOGY.md` - Carbon calculation methodology and coefficients

## Commands
- `pip install -e ".[dev]"` - Install for development
- `pytest` - Run tests
- `node --test tests/test_web/logic.test.js` - Test the decisions of the web app
- `uvicorn carbonshift.web.app:app --reload` - Run the web app
- `pytest --cov=carbonshift` - Run tests with coverage
- `ruff check src/ tests/` - Lint
- `ruff format src/ tests/` - Format
- `mypy src/` - Type check
- `carbonshift scan --terraform <path>` - Scan Terraform project

## Conventions
- All coefficients and data come from docs/METHODOLOGY.md. Keep data files in sync.
- Server prices are fetched every week by `.github/workflows/prices.yml`, which runs `python scripts/update_prices.py`. Never edit them by hand.
- Grid data is generated: run `python scripts/update_grid_data.py YEAR`, never edit the JSON by hand. It has its own licence (ODbL).
- Use Pydantic models for all structured data crossing module boundaries.
- Providers are pluggable: implement CloudProviderBase for new clouds.
- Type hints everywhere. mypy strict mode.
- Tests required for all calculator logic.
