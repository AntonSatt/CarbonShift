# CarbonShift Roadmap

## Vision

Transform CarbonShift from a hackathon demo into the go-to open-source tool for cloud infrastructure carbon and cost analysis. CLI-first, Terraform-native, multi-cloud.

**Tagline:** "Move your bits, save the planet (and money)."

---

## Business Model

Open-source core with optional paid SaaS tier.

| Free (OSS) | Paid SaaS |
|---|---|
| CLI tool | Dashboard & team features |
| Single-account scanning | Multi-account, multi-cloud |
| Point-in-time reports | Historical tracking & trends |
| Manual triggers | Continuous monitoring & alerts |
| Community support | Slack/email support, SLAs |
| | Compliance reports (EU CSRD, EU Taxonomy) |
| | API access for custom integrations |

**Target pricing:** ~$50-500/month depending on cloud spend size.

**Why companies will pay:** EU regulations (CSRD) now require Scope 3 emissions reporting, which includes cloud infrastructure. ESG reporting demand from investors adds further pressure. The carbon angle gets you in the door, cost savings close the deal.

---

## Competitive Landscape

| Competitor | Strengths | Weakness / Our Opportunity |
|---|---|---|
| Cloud Carbon Footprint (Thoughtworks) | OSS, broad coverage | Complex setup, poorly maintained |
| Infracost | Great CLI + CI, cost-focused | No carbon analysis |
| Climatiq | Carbon data API | No UI, no infrastructure scanning |
| Electricity Maps | Real-time carbon data | Data provider only, not a tool |

**Our niche:** Terraform-native carbon + cost analysis. Nobody does this well today.

---

## Phase 1: Foundation (CLI + Terraform)

The highest-impact work. This is what makes CarbonShift a real tool instead of a demo.

### 1.1 Terraform State Parser

- Parse `terraform show -json` output and `.tfstate` files
- Auto-detect all compute, storage, database, and networking resources
- Map Terraform resource types to CarbonShift resource profiles
- Support both local state and remote backends (S3, GCS, Azure Blob)

### 1.2 CLI Tool

- `carbonshift scan --terraform ./infra` — scan a Terraform project
- `carbonshift compare --from eu-central-1 --to eu-north-1` — compare regions
- `carbonshift report --format json|table|markdown` — generate reports
- Output a clear table: resource, current region, current carbon, best region, potential savings
- Exit codes for CI/CD integration (fail if carbon exceeds threshold)

### 1.3 Multi-Cloud Provider Abstraction

Refactor the backend to support pluggable cloud providers:

```
CloudProvider (interface)
├── get_regions() -> list of regions with carbon intensity
├── get_pricing(instance_type, region) -> cost
├── get_carbon_intensity(region) -> gCO2/kWh
├── list_instance_types() -> available instances
└── map_terraform_resource(resource_type) -> internal model
```

Implement for AWS first, then Azure and GCP.

### 1.4 Broader Resource Coverage

Go beyond EC2. Priority order:

1. **Compute:** EC2, ECS, EKS, Lambda, Fargate
2. **Storage:** S3, EBS, EFS
3. **Databases:** RDS, DynamoDB, ElastiCache
4. **Networking:** CloudFront, NAT Gateways, Load Balancers

Each resource type needs a power/carbon model — a way to estimate how much electricity (and therefore carbon) it consumes. See [docs/METHODOLOGY.md](docs/METHODOLOGY.md) for the full methodology, coefficients, data sources, and known limitations.

---

## Phase 2: Real Data

Replace static/embedded data with live sources.

### 2.1 Real-Time Carbon Intensity

- Integrate Electricity Maps API (free tier available for OSS)
- Fall back to static averages when API is unavailable
- Cache with configurable TTL (default 1 hour)
- Show "data freshness" indicator in output

### 2.2 Live Cloud Pricing

- AWS: Price List API / Cost Explorer API
- Azure: Retail Prices API
- GCP: Cloud Billing Catalog API
- Cache pricing data locally (24-hour TTL)
- Support reserved instances and savings plans pricing

### 2.3 Cloud Account Connection

- Read-only IAM role for live infrastructure scanning (not just Terraform)
- AWS: `arn:aws:iam::role/CarbonShiftReadOnly`
- Azure: Reader role on subscription
- GCP: Viewer role on project
- Discover all running resources automatically

---

## Phase 3: CI/CD Integration

Make CarbonShift part of the development workflow.

### 3.1 GitHub Action

**Why a GitHub Action?** This is how tools like Infracost got massive adoption. When a developer opens a Pull Request that changes Terraform files, the Action automatically runs CarbonShift and posts a comment on the PR showing the carbon impact — *before* the change is merged. It makes carbon awareness part of the normal development workflow instead of a separate manual step. This is also what makes CarbonShift useful for teams, not just individuals.

```yaml
# Example: add this to .github/workflows/carbonshift.yml
- uses: carbonshift/action@v1
  with:
    terraform_dir: ./infra
    carbon_budget: 100  # kg CO2/month
    comment_on_pr: true
```

What the PR comment would look like:
```
📊 CarbonShift Report
────────────────────────
Resource          | Before    | After     | Change
aws_instance.web  | 8.2 kg/mo | 12.1 kg/mo | +3.9 kg CO2
aws_db.main       | 5.1 kg/mo | 5.1 kg/mo  | no change
────────────────────────
Total             | 13.3 kg/mo | 17.2 kg/mo | +3.9 kg CO2 (+29%)

💡 Moving aws_instance.web to eu-north-1 would save 9.8 kg CO2/month
```

- Developers see carbon impact before merging, just like they see test results
- Optional: block merge if a carbon budget is exceeded (like a failing test)
- Works with any Terraform project, no config needed beyond the action

### 3.2 GitLab CI / Other CI

- Docker image for easy CI integration
- `docker run carbonshift/cli scan --terraform .`
- Support GitLab CI, Jenkins, CircleCI, Azure DevOps

### 3.3 Pre-commit Hook

- `carbonshift check` as a pre-commit hook
- Fast local scan before pushing changes

---

## Phase 4: Multi-Cloud Support

### 4.1 Azure

- Azure VM instance types and power profiles
- Azure region carbon intensity data
- Azure Retail Prices API integration
- Terraform azurerm provider resource mapping

### 4.2 Google Cloud

- GCE instance types and power profiles
- GCP region carbon data (Google publishes this directly)
- GCP Billing Catalog API integration
- Terraform google provider resource mapping

### 4.3 Cross-Cloud Comparison

- Compare equivalent workloads across AWS, Azure, and GCP
- "Your workload on AWS eu-central-1 emits X. On GCP europe-north1 it would emit Y."
- Factor in egress costs and migration effort

---

## Phase 5: SaaS Dashboard (Future — Much Later)

This is **not a priority**. CarbonShift is an open-source project first. The SaaS tier is a long-term possibility for sustainability, not the goal. Only worth thinking about once the OSS tool has real adoption and community.

Ideas for what a paid tier could offer on top of the open-source core:

### 5.1 Team Dashboard

- Organization accounts with role-based access
- Aggregate carbon footprint across all cloud accounts
- Department/team/project breakdown
- Budget setting and tracking

### 5.2 Historical Tracking

- Store scan results over time
- Trend charts: "Your emissions decreased 15% this quarter"
- Anomaly detection: "Emissions spiked 40% last week"

### 5.3 Compliance Reporting

- EU CSRD report generation
- EU Taxonomy alignment scoring
- GHG Protocol Scope 3 Category 1 reporting
- Export to PDF/CSV for auditors

### 5.4 Alerts

- Slack/email alerts when carbon budget exceeded
- Weekly digest emails

---

## Technical Decisions

### Keep
- **Next.js + FastAPI** — solid stack, no reason to change
- **Python backend** — good ecosystem for cloud SDKs (boto3, azure-sdk, google-cloud)
- **Recharts** — works well for the visualizations needed

### Change
- **Add a CLI package** — Python CLI using Click or Typer, published to PyPI
- **Database** — add PostgreSQL for storing scan history (SaaS tier)
- **Auth** — add authentication for SaaS (Clerk, Auth0, or similar)
- **Queue** — add background job processing for large scans (Celery or similar)

### Architecture Target

```
carbonshift/
├── cli/                    # Python CLI (PyPI package)
│   ├── commands/           # scan, compare, report
│   ├── parsers/            # terraform, cloudformation, kubernetes
│   └── formatters/         # table, json, markdown
├── core/                   # Shared logic (used by CLI + API)
│   ├── providers/          # aws, azure, gcp (pluggable)
│   ├── models/             # resource types, power profiles
│   ├── calculators/        # carbon, cost, equivalencies
│   └── data/               # carbon intensity, pricing
├── api/                    # FastAPI backend (current backend, refactored)
├── web/                    # Next.js frontend (current frontend)
├── integrations/
│   ├── github-action/      # GitHub Action
│   └── docker/             # Docker image for CI
└── docs/                   # Documentation site
```

---

## Milestones

### M1: CLI MVP
- Terraform state parser (AWS resources)
- CLI with `scan` and `compare` commands
- Table output with carbon and cost per resource
- Published to PyPI

### M2: Real Data + Azure
- Electricity Maps integration
- Live AWS pricing
- Azure provider (basic compute)
- `report` command with markdown output

### M3: CI/CD
- GitHub Action
- Docker image
- PR commenting with carbon diff
- Carbon budget thresholds

### M4: Full Multi-Cloud
- GCP provider
- Cross-cloud comparison
- Kubernetes manifest parsing
- Broader resource types (storage, databases, serverless)

### M5: SaaS Launch
- User authentication
- Scan history and trends
- Team dashboard
- Compliance report templates
- Paid tier billing integration
