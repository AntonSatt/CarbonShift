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

Try it with the included example:

```bash
carbonshift scan --terraform examples/aws-web-app/plan.json
carbonshift compare --terraform examples/aws-web-app/plan.json
carbonshift report --terraform examples/aws-web-app/plan.json --format markdown
```

Or use your own Terraform project:

```bash
# In a directory with .tf files
terraform init
terraform plan -out=tfplan
terraform show -json tfplan > plan.json
carbonshift scan --terraform plan.json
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
