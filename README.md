# CarbonShift

**Where should your servers run?** Say what you run today, and see where the same servers would emit less and cost less, across AWS, Azure, Google Cloud, Scaleway and OVHcloud.

**[Try it: carbonshift.antonsatt.com](https://carbonshift.antonsatt.com)**

[![A map of Europe coloured by how clean the electricity is, next to the best place to move twelve servers from Frankfurt](docs/images/carbonshift.jpg)](https://carbonshift.antonsatt.com)

The same engine answers on the web, on the command line and in your AI assistant. It reads Terraform plans, so you can check before you deploy.

## What Makes CarbonShift Different

- **Terraform-native** — scans `terraform show -json` output directly, no agents or sidecars
- **Multi-cloud** — AWS, Azure, and GCP with 42 supported resource types
- **Carbon + cost together** — see emissions *and* spend side by side
- **For AI assistants**: an MCP server with the same engine
- **CI/CD**: JSON and Markdown output, exit codes for budgets, Docker
- **Live data** — real-time grid carbon intensity via Electricity Maps API
- **European clouds**: Scaleway and OVHcloud, with the country whose laws each provider answers to
- **Real list prices** for servers in every region, updated weekly (Google is still approximate)
- **AI insights** — AI-powered sustainability recommendations via Claude or OpenAI
- **Cloud account scanning** — analyze running infrastructure without Terraform
- **Cross-cloud comparison** — "your workload on AWS emits X, on GCP it would emit Y"
- **Carbon budgets** — fail CI if emissions exceed a threshold

## Web App

A map of every AWS, Azure and Google Cloud region, and of Scaleway and OVHcloud, next to a ranked list. Say what you run and where, and see where it would emit and cost less. Drag, scroll or pinch to move around the map, and click a place to compare it. The address holds the whole comparison, so it can be shared. "Copy for your AI" gives the same figures as text.

It also takes a Terraform plan or state file. The browser keeps only types, sizes and regions before anything is sent, so names, tags and secrets stay on your computer.

```bash
docker build --target web -t carbonshift-web .
docker run --rm -p 8000:8000 carbonshift-web
```

Then open <http://localhost:8000>. It stores nothing and calls no other service.

## Install

CarbonShift is not on PyPI yet. Install it from GitHub, for example with [pipx](https://pipx.pypa.io):

```bash
pipx install "carbonshift[mcp] @ git+https://github.com/AntonSatt/CarbonShift@v2.0.0"
```

`mcp` adds the server for AI assistants. Other extras are `aws`, `azure`, `gcp` and `all-clouds`, for scanning live accounts.

## Use It From Your AI Assistant

CarbonShift has an [MCP](https://modelcontextprotocol.io) server, so an assistant can calculate with the same engine as the command line instead of guessing.

```bash
# Claude Code
claude mcp add carbonshift -- carbonshift mcp
```

Other assistants use the same command:

```json
{ "mcpServers": { "carbonshift": { "command": "carbonshift", "args": ["mcp"] } } }
```

Then ask, for example: *"We run four m5.large in Frankfurt. Where in Europe would they emit less, and what would it cost?"* or *"Check plan.json before I apply it."*

| Tool | What it does |
|---|---|
| `list_options` | Regions and server types for a cloud |
| `estimate` | Emissions, energy and cost for servers or a Terraform plan |
| `compare` | The same workload in other regions and clouds, best first |

The server runs on your computer and reads the plan locally. The assistant gets resource names, types, sizes and regions, not the rest of the plan. Every answer has a range and names the source of the grid data.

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

### GitHub Actions

Comments on the pull request with what the plan emits and costs, and fails above a budget:

```yaml
permissions:
  contents: read
  pull-requests: write

steps:
  # ... terraform plan -out tfplan && terraform show -json tfplan > plan.json
  - uses: AntonSatt/CarbonShift/action@v2.0.0
    with:
      plan: plan.json
      carbon_budget: 100 # kg CO2e a month, optional
```

With `terraform_json_before` and `terraform_json_after` instead of `plan`, it shows the difference between two plans.

### Docker

```bash
docker build -t carbonshift .
docker run --rm -v "$PWD:/data:ro" carbonshift scan --terraform /data/plan.json
```

### Pre-commit Hook

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/AntonSatt/CarbonShift
    rev: v2.0.0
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

# JSON (every analysis command except insights)
carbonshift scan --terraform plan.json --format json

# Markdown (for reports and PR comments)
carbonshift scan --terraform plan.json --format markdown
```

## Configuration

### Environment Variables

| Variable                     | Purpose                                    |
|-----------------------------|--------------------------------------------|
| `ELECTRICITY_MAPS_API_KEY`  | Real-time grid carbon intensity data       |
| `ANTHROPIC_API_KEY`         | AI insights via Claude                     |
| `OPENAI_API_KEY`            | AI insights via OpenAI (fallback)          |
| `AWS_PROFILE` / `AWS_*`    | AWS account scanning credentials           |
| `AZURE_SUBSCRIPTION_ID`    | Azure subscription for scanning            |
| `GOOGLE_PROJECT`            | GCP project for scanning                   |

## Development

```bash
git clone https://github.com/AntonSatt/CarbonShift.git
cd CarbonShift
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
