# CarbonShift

Analyze carbon emissions and cost of cloud infrastructure from Terraform.

CLI-first, Terraform-native, multi-cloud.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install carbonshift
```

## Quick Start

```bash
# Generate Terraform JSON
terraform show -json > plan.json

# Scan for carbon emissions
carbonshift scan --terraform plan.json

# Compare regions
carbonshift compare --terraform plan.json

# Generate a report
carbonshift report --terraform plan.json --format markdown
```

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Documentation

- [Roadmap](ROADMAP.md)
- [Carbon Calculation Methodology](docs/METHODOLOGY.md)
