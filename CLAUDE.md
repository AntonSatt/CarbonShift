# CarbonShift v2

## Project Overview
CLI tool for analyzing carbon emissions and cost of cloud infrastructure, focused on Terraform.
Rework of https://github.com/AntonSatt/carbon_shift_website — that was the MVP, this is the real open-source tool.

## Tech Stack
- Python 3.10+, Typer (CLI), Pydantic (models), Rich (formatting)
- Build: Hatchling, published to PyPI as `carbonshift`
- Tests: pytest

## Repository Structure
- `src/carbonshift/` - Main package (src layout)
- `src/carbonshift/cli/` - CLI commands (scan, compare, report)
- `src/carbonshift/core/` - Business logic, calculators, providers, data
- `src/carbonshift/core/scan.py` - The one way from resources to a result. New entry points (web, MCP) call this.
- `src/carbonshift/parsers/` - Terraform/infrastructure parsers
- `src/carbonshift/formatters/` - Output formatters (table, JSON, markdown)
- `tests/` - pytest tests mirroring src structure
- `docs/METHODOLOGY.md` - Carbon calculation methodology and coefficients

## Commands
- `pip install -e ".[dev]"` - Install for development
- `pytest` - Run tests
- `pytest --cov=carbonshift` - Run tests with coverage
- `ruff check src/ tests/` - Lint
- `ruff format src/ tests/` - Format
- `mypy src/` - Type check
- `carbonshift scan --terraform <path>` - Scan Terraform project

## Conventions
- All coefficients and data come from docs/METHODOLOGY.md. Keep data files in sync.
- Grid data is generated: run `python scripts/update_grid_data.py YEAR`, never edit the JSON by hand. It has its own licence (ODbL).
- Use Pydantic models for all structured data crossing module boundaries.
- Providers are pluggable: implement CloudProviderBase for new clouds.
- Type hints everywhere. mypy strict mode.
- Tests required for all calculator logic.
