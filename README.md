# CarbonShift

**Analyze carbon emissions and cost of cloud infrastructure — before you deploy.**

CarbonShift scans your Terraform plans and live cloud accounts to estimate carbon footprint, energy consumption, and cost across AWS, Azure, and GCP. CLI-first, CI/CD-ready, multi-cloud.

## What Makes CarbonShift Different

- **Terraform-native** — scans `terraform show -json` output directly, no agents or sidecars
- **Multi-cloud** — AWS, Azure, and GCP with 42 supported resource types
- **Carbon + cost together** — see emissions *and* spend side by side
- **CI/CD integration** — GitHub Action, Docker image, pre-commit hook
- **Live data** — real-time grid carbon intensity via Electricity Maps API
- **Live pricing** — current cloud pricing from AWS, Azure, and GCP APIs
- **AI insights** — AI-powered sustainability recommendations via Claude or OpenAI
- **Cloud account scanning** — analyze running infrastructure without Terraform
- **Cross-cloud comparison** — "your workload on AWS emits X, on GCP it would emit Y"
- **Carbon budgets** — fail CI if emissions exceed a threshold

## Install

```bash
pip install carbonshift
```

With cloud scanning support:

```bash
pip install "carbonshift[aws]"       # AWS account scanning (boto3)
pip install "carbonshift[azure]"     # Azure account scanning
pip install "carbonshift[gcp]"       # GCP account scanning
pip install "carbonshift[all-clouds]" # All cloud SDKs
```

## Quick Start

### From Terraform

```bash
# Generate a Terraform plan
terraform init && terraform plan -out=tfplan
terraform show -json tfplan > plan.json

# Scan for carbon emissions and cost
carbonshift scan --terraform plan.json

# Compare regions for lower emissions
carbonshift compare --terraform plan.json

# Generate a detailed report with equivalencies
carbonshift report --terraform plan.json --format markdown

# Compare before/after infrastructure changes
carbonshift diff --before old-plan.json --after new-plan.json

# Compare across AWS, Azure, and GCP
carbonshift crosscloud --terraform plan.json
```

### From Live Cloud Accounts

```bash
# Scan running AWS infrastructure
carbonshift scan --aws --aws-region eu-central-1

# Scan Azure subscription
carbonshift scan --azure --azure-subscription <subscription-id>

# Scan GCP project
carbonshift scan --gcp --gcp-project my-project
```

### AI-Powered Insights

```bash
# Get sustainability recommendations
carbonshift insights --terraform plan.json

# Add insights to a scan
carbonshift scan --terraform plan.json --insights
```

### With Live Data

```bash
# Real-time grid carbon intensity (Electricity Maps)
export ELECTRICITY_MAPS_API_KEY=your-key
carbonshift scan --terraform plan.json --live

# Live cloud pricing
carbonshift scan --terraform plan.json --live-pricing

# Both
carbonshift scan --terraform plan.json --live --live-pricing
```

## Supported Resources

| AWS (14 types)                | Azure (14 types)                    | GCP (14 types)                        |
|-------------------------------|-------------------------------------|---------------------------------------|
| `aws_instance`                | `azurerm_linux_virtual_machine`     | `google_compute_instance`             |
| `aws_ecs_service`             | `azurerm_windows_virtual_machine`   | `google_cloud_run_v2_service`         |
| `aws_eks_node_group`          | `azurerm_kubernetes_cluster`        | `google_container_node_pool`          |
| `aws_lambda_function`         | `azurerm_function_app`              | `google_cloudfunctions2_function`     |
| `aws_db_instance`             | `azurerm_mssql_database`            | `google_sql_database_instance`        |
| `aws_dynamodb_table`          | `azurerm_cosmosdb_account`          | `google_spanner_instance`             |
| `aws_elasticache_cluster`     | `azurerm_redis_cache`               | `google_redis_instance`               |
| `aws_s3_bucket`               | `azurerm_storage_account`           | `google_storage_bucket`               |
| `aws_ebs_volume`              | `azurerm_managed_disk`              | `google_compute_disk`                 |
| `aws_efs_file_system`         | `azurerm_container_group`           | `google_filestore_instance`           |
| `aws_lb` / `aws_alb`         | `azurerm_lb`                        | `google_compute_forwarding_rule`      |
| `aws_nat_gateway`             | `azurerm_nat_gateway`               | `google_compute_router_nat`           |
| `aws_cloudfront_distribution` | `azurerm_cdn_endpoint`              | `google_compute_global_forwarding_rule`|
| —                             | `azurerm_postgresql_flexible_server`| `google_bigtable_instance`            |

## CI/CD Integration

### GitHub Action

```yaml
# .github/workflows/carbonshift.yml
name: Carbon Impact
on:
  pull_request:
    paths: ["infra/**"]

jobs:
  carbon:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Terraform Plan
        run: |
          cd infra
          terraform init
          terraform plan -out=tfplan
          terraform show -json tfplan > plan.json

      - uses: carbonshift/action@v1
        with:
          terraform_dir: infra
          carbon_budget: 100  # kg CO2e/month — fails if exceeded
          comment_on_pr: true
```

### Docker

```bash
docker run --rm -v $(pwd):/data carbonshift/cli scan --terraform /data/plan.json
```

### Pre-commit Hook

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/carbonshift/carbonshift
    rev: v0.1.0
    hooks:
      - id: carbonshift
        args: [scan, --terraform, plan.json, --threshold, "100"]
```

## Carbon Budget Thresholds

Set a maximum carbon budget to fail scans that exceed it:

```bash
# Fail if total emissions exceed 50 kg CO2e/month
carbonshift scan --terraform plan.json --threshold 50
```

In CI, this returns exit code 1 when the budget is exceeded — use it as a quality gate alongside tests and linting.

## Output Formats

```bash
# Rich terminal table (default)
carbonshift scan --terraform plan.json

# JSON (for programmatic use)
carbonshift scan --terraform plan.json --format json

# Markdown (for reports and PR comments)
carbonshift scan --terraform plan.json --format markdown
```

## Configuration

### Environment Variables

| Variable                     | Purpose                                    |
|-----------------------------|--------------------------------------------|
| `ELECTRICITY_MAPS_API_KEY`  | Real-time grid carbon intensity data       |
| `AWS_PRICING_REGION`        | AWS pricing API region (default: us-east-1)|
| `GCP_BILLING_API_KEY`       | GCP Cloud Billing API key                  |
| `ANTHROPIC_API_KEY`         | AI insights via Claude                     |
| `OPENAI_API_KEY`            | AI insights via OpenAI (fallback)          |
| `AWS_PROFILE` / `AWS_*`    | AWS account scanning credentials           |
| `AZURE_SUBSCRIPTION_ID`    | Azure subscription for scanning            |
| `GOOGLE_PROJECT`            | GCP project for scanning                   |

## Development

```bash
git clone https://github.com/carbonshift/carbonshift.git
cd carbonshift
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run tests
pytest

# With coverage
pytest --cov=carbonshift

# Lint and format
ruff check src/ tests/
ruff format src/ tests/

# Type check
mypy src/
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed development guidelines.

## Documentation

- [Carbon Calculation Methodology](docs/METHODOLOGY.md) — formulas, coefficients, and data sources
- [Roadmap](ROADMAP.md) — project vision and planned features
- [Contributing](CONTRIBUTING.md) — development setup and guidelines

## License

The code is [MIT](LICENSE). The grid data is a separate file under the
[Open Database License](src/carbonshift/core/data/grid/README.md), from Electricity Maps.
