# CarbonShift Carbon Calculation Methodology

This document explains how CarbonShift estimates the carbon emissions of cloud infrastructure resources. It serves as both a reference for users and a foundation we can refine over time as better data becomes available.

---

## Core Formula

```
Carbon Emissions (gCO2e) = Energy (kWh) × PUE × Grid Emission Factor (gCO2e/kWh)
```

Where:
- **Energy** = how much electricity the resource consumes
- **PUE** = Power Usage Effectiveness — overhead from cooling, lighting, etc. in the data center
- **Grid Emission Factor** = how carbon-intensive the local electricity grid is

Total emissions also include **embodied emissions** (manufacturing the hardware), covered separately below.

---

## Step-by-Step Calculation

```
1. RESOURCE             Identify: vCPUs, GB storage, GB transferred, memory, etc.
       ↓
2. POWER (Watts)        Estimate watts drawn based on resource type and utilization
       ↓
3. ENERGY (kWh)         Power (W) × Time (hours) / 1000
       ↓
4. FACILITY ENERGY      Energy × PUE (accounts for cooling, networking, etc.)
       ↓
5. OPERATIONAL CARBON   Facility Energy × Grid Emission Factor (gCO2e/kWh)
       ↓
6. TOTAL CARBON         Operational Carbon + Embodied Carbon
```

---

## Power Models by Resource Type

### Compute (EC2, VMs)

The primary energy consumer in most cloud deployments.

**Formula:**
```
Average Watts = Min Watts + (CPU Utilization × (Max Watts - Min Watts))
Energy (kWh)  = Average Watts × vCPU Count × Hours / 1000
```

- **Min Watts** = power draw at idle (0% CPU utilization)
- **Max Watts** = power draw at full load (100% CPU utilization)
- **CPU Utilization** = defaults to 50% when actual utilization is unknown

**Per-provider average coefficients (watts per vCPU):**

| Provider | Min Watts (idle) | Max Watts (full load) | Source |
|---|---|---|---|
| AWS | 0.74 | 3.5 | CCF / SPECpower |
| GCP | 0.71 | 4.26 | CCF / SPECpower |
| Azure | 0.78 | 3.76 | CCF / SPECpower |

These are averages across all microarchitectures used by each provider. When we can identify the specific CPU (e.g., Intel Cascade Lake, AMD EPYC), we use per-architecture values instead for better accuracy. Per-architecture coefficients are maintained by the [CCF coefficients project](https://github.com/cloud-carbon-footprint/cloud-carbon-coefficients).

Scaleway and OVHcloud have no figures of their own, so they use the average of the three.

**Where do these numbers come from?**

[SPECpower_ssj2008](https://www.spec.org/power_ssj2008/) is the industry-standard server energy efficiency benchmark with 16+ years of data. It measures real server power consumption at 10 load levels (0% to 100%). CCF groups these results by CPU microarchitecture and extracts idle and peak power per chip, then divides by core count to get per-vCPU values.

**Known limitation:** AWS Graviton processors lack SPECpower entries. We use AMD EPYC 2nd Gen as a proxy (lowest available min/max watts). This is an educated guess, not a measurement.

**GPU coefficients** (from Teads dataset):

| GPU | Idle Watts | Max Watts |
|---|---|---|
| NVIDIA A100 | 46 | 407 |
| NVIDIA T4 | 8 | 71 |
| NVIDIA V100 | 35 | 306 |
| NVIDIA A10G | 18 | 153 |
| AMD Radeon Pro V520 | 26 | 229 |

### Storage (S3, EBS, EFS, Disks)

**Coefficients:**

| Storage Type | Power | Unit | Derivation |
|---|---|---|---|
| HDD | 0.65 | Wh/TB | Avg 2020 disk: 10 TB capacity, ~6.5W draw |
| SSD | 1.2 | Wh/TB | Avg 2020 disk: 5 TB capacity, ~6W draw |

**Formula:**
```
Energy (kWh) = Storage (TB) × Coefficient (Wh/TB) × Hours / 1000
```

We use **provisioned** (allocated) storage, not actual utilized storage, because the hardware draws power regardless of how full the disk is.

**Replication:** Some services store multiple copies (e.g., S3 Standard stores 3 copies across availability zones). We apply replication factors per service.

**Known limitation:** These coefficients are based on 2020 disk projections. Actual disk power and capacity continue evolving.

### Databases (RDS, DynamoDB, ElastiCache)

Databases are modeled as **compute + storage**:

- The compute portion uses the same model as EC2 (an RDS instance maps to equivalent EC2 hardware with the same vCPU count and microarchitecture)
- The storage portion uses the HDD/SSD coefficients above

There is no separate "database overhead" coefficient — the compute model captures the primary energy consumption.

### Serverless (Lambda, Functions)

**Formula:**
```
Estimated vCPUs = Memory Allocated (MB) / 1,792 MB
Running Time    = Execution Duration (seconds) / 3,600
Average Watts   = Min Watts + (0.50 × (Max Watts - Min Watts))
Energy (kWh)    = Average Watts × Estimated vCPUs × Running Time / 1000
```

The 1,792 MB threshold comes from AWS documentation: a Lambda function with 1,792 MB memory gets approximately 1 full vCPU. CPU utilization is assumed at 50%.

Individual invocations are tiny, but at scale (millions of invocations/month) the energy adds up.

### Networking (Load Balancers, NAT Gateways, Data Transfer)

**Coefficient: 0.001 kWh/GB** of data transferred.

This is the lower-bound estimate appropriate for hyperscale provider networks using dedicated optical fiber at ~100 Gbps.

**Known limitation:** This is the most uncertain coefficient. Published estimates of network energy intensity span four orders of magnitude (0.0064 to 136 kWh/GB) depending on methodology and network segment. We use the low end because cloud providers operate private backbone networks that are far more efficient than the general internet. Source: Coroama & Hilty, 2014.

### Memory

**Coefficient: 0.000392 kWh/GB-hour** (0.392 W/GB)

Derived from Crucial (~0.375 W/GB) and Micron (~0.408 W/GB) DDR4 DIMM specifications.

**Important:** SPECpower benchmarks already include memory in their measurements. We only apply this coefficient when an instance's memory exceeds the baseline GB/chip ratio for its microarchitecture, to avoid double-counting.

---

## PUE (Power Usage Effectiveness)

PUE represents data center overhead — cooling, lighting, security, networking equipment, power distribution losses. A PUE of 1.0 means zero overhead; the industry average is ~1.56.

| Provider | Global (2025) | Regional figures | Source |
|---|---|---|---|
| AWS | 1.14 | Most regions, 1.06 to 1.46 | [AWS](https://sustainability.aboutamazon.com/products-services/aws-cloud) |
| GCP | 1.09 | Where Google runs its own campus | [Google](https://datacenters.google/efficiency) |
| OVHcloud | 1.24 | Gravelines and Limburg | [OVHcloud, financial year 2025](https://www.ovhcloud.com/sites/default/files/external_files/kpis_fy25.pdf) |
| Scaleway | 1.37 | None used | Average for 2024 from a secondary source, not checked with Scaleway |
| Azure | 1.17 | None published per region | [Microsoft](https://datacenters.microsoft.com/sustainability/efficiency/) |

We use the regional figure when there is one and the global figure otherwise. The values are in `core/data/pue.py`.

---

## Grid Carbon Intensity

The carbon intensity of the electricity grid varies enormously by region. This is the single biggest factor in regional carbon differences — the same workload can emit 50x more in one region vs another.

**Example values (gCO2e/kWh, 2025):**

| Region | Grid | Intensity |
|---|---|---|
| eu-north-1 (AWS) / swedencentral (Azure) | Sweden, SE3 | 20 |
| eu-west-3 (AWS) | France | 31 |
| ca-central-1 (AWS) | Quebec | 41 |
| eu-central-1 (AWS) | Germany | 342 |
| us-east-1 (AWS) | PJM | 418 |
| ap-south-1 (AWS) | Western India | 653 |

**Source:** [Electricity Maps](https://www.electricitymaps.com/) yearly averages, republished by the [Green Web Foundation](https://developers.thegreenwebfoundation.org/co2js/data/electricity-maps/) under the Open Database License. The figures are consumption-based: they include imported electricity.

**One source for all regions.** Sources count differently (direct or lifecycle emissions, production or consumption, average or marginal), so mixing them would make the ranking meaningless. Other sources give other levels: for Sweden in 2025, Ember reports about 35 g and Google 19 g, against 21 g here.

**Which grid a region draws from** is listed in `core/data/region_zones.py`.

**Location-based, not market-based.** We count the electricity that is physically in the local grid. The providers' own tools often subtract renewable energy they have bought, so they can show much lower numbers.

---

## Embodied Emissions

Manufacturing servers produces carbon emissions before they even run. We amortize these over the server's expected lifespan.

**Formula** (from the SCI specification):
```
Embodied Carbon = Total Embodied Emissions × (Time Reserved / Expected Lifespan) × (Resources Reserved / Total Resources)
```

- **Total Embodied Emissions:** baseline of 1,000 kgCO2e for a minimal 1-CPU, 16GB server (from Teads/Dell PowerEdge R740 lifecycle assessment)
- **Expected Lifespan:** 4 years
- **Resources Reserved / Total Resources:** your share of the physical server (e.g., 4 vCPUs on a 96-vCPU host)

Additional components (extra CPUs, memory beyond 16GB, GPUs, storage drives) add proportionally to the baseline.

Source: [Teads Engineering — Building an AWS EC2 Carbon Emissions Dataset](https://medium.com/teads-engineering/building-an-aws-ec2-carbon-emissions-dataset-3f0fd76c98ac)

---

## The 50% Utilization Assumption

When we don't know actual CPU utilization, we default to 50%. This comes from the 2016 U.S. Data Center Energy Usage Report by Lawrence Berkeley National Laboratory (LBNL).

**This is the biggest source of uncertainty.** Real utilization varies wildly:
- An idle dev server might run at 5%
- A fully loaded production server might run at 80-90%
- This single assumption can cause 2-3x errors in either direction

When users can provide actual utilization data (from CloudWatch, Azure Monitor, etc.), estimates improve dramatically. Supporting this is a priority for accuracy improvements.

---

## Comparing Clouds

A server in another cloud is the cheapest type there with at least as many vCPUs, as much memory and the same GPU. Burstable servers are only suggested for burstable servers.

Only servers can be translated between clouds so far. If a workload also has databases, functions or networking, the cost in the other cloud is left out rather than guessed.

### Prices

Server prices for AWS, Azure, Scaleway and OVHcloud are the providers' public list prices per region, fetched every week: Linux, on demand, shared hardware, US dollars, without tax or discounts. A type that is not sold in a region gets no price. Euro prices are converted with the daily rate of the European Central Bank, and Scaleway uses the cheapest zone in each region. Google requires a key for its price list, so those prices are still approximate. Other resources, such as storage and databases, use approximate prices.

---

## Known Limitations and Accuracy

These are estimates, not exact measurements. Cloud providers don't expose per-instance power meters. Here's what to keep in mind:

1. **Utilization is guessed** — the 50% default is the largest source of error
2. **Billing-based analysis is imprecise** — a "compute hour" doesn't tell us actual CPU load
3. **Custom silicon lacks data** — AWS Graviton, Apple Silicon, etc. have no SPECpower entries
4. **Storage coefficients are from 2020** — disk technology continues evolving
5. **Networking energy is highly uncertain** — estimates span four orders of magnitude in the literature
6. **PUE is an average** for a region or a whole provider, individual data centers vary
7. **Grid intensity is typically annual average** — actual intensity can vary 10x within a single day
8. **The range is an assumption**, not a statistical confidence interval (see below)

### The range

Every total comes with a low and a high value:

- **CPU utilization:** 10% to 90% when it is unknown. If you state it, this part of the range disappears.
- **Embodied emissions:** 50% lower or higher, since manufacturing data for servers is rough.

The grid, PUE and power model are not part of the range. The same guess applies to every region, so two overlapping ranges can still have a clear winner: the workload is the same in both places.

### Checked against another model

Scaleway publishes its own estimate for each server. On 2026-12-27, two of its three servers that we compared in Paris fell within our range (`STANDARD3-X8C-32G` 1.6 to 2.2 kg a month, ours 2.7 with a range of 1.5 to 3.9). The smallest one, `DEV1-S`, was lower in one zone (0.2 kg, our range 0.3 to 0.9). In Warsaw our figures were two to three times higher than Scaleway's. We have not found out why; a different figure for the Polish grid is likely.

**Our goal:** Be directionally correct — accurate enough to compare regions, identify high-impact optimizations, and track trends over time. Not to produce audit-grade numbers.

---

## References

1. **Cloud Carbon Footprint Methodology** — [cloudcarbonfootprint.org/docs/methodology](https://www.cloudcarbonfootprint.org/docs/methodology/) — open-source methodology and coefficients
2. **CCF Coefficients Repository** — [github.com/cloud-carbon-footprint/cloud-carbon-coefficients](https://github.com/cloud-carbon-footprint/cloud-carbon-coefficients) — per-architecture power data
3. **SPECpower_ssj2008** — [spec.org/power_ssj2008](https://www.spec.org/power_ssj2008/) — server energy efficiency benchmarks
4. **Masanet et al. (2020)** — "Recalibrating global data center energy-use estimates," *Science* 367(6481), 984-986 — foundational data center energy research
5. **IEA (2025)** — "Energy and AI" report — [iea.org/reports/energy-and-ai](https://www.iea.org/reports/energy-and-ai/energy-demand-from-ai)
6. **Coroama & Hilty (2014)** — "Assessing Internet Energy Intensity," *Environmental Impact Assessment Review* 45, 63-68 — network energy analysis
7. **16 Years of SPECpower (2024)** — [arxiv.org/abs/2411.07062](https://arxiv.org/html/2411.07062v1) — power efficiency trends
8. **Teads Engineering** — [AWS EC2 Carbon Emissions Dataset](https://medium.com/teads-engineering/building-an-aws-ec2-carbon-emissions-dataset-3f0fd76c98ac) — embodied emissions methodology
9. **GHG Protocol ICT Sector Guidance** — [ghgprotocol.org](https://ghgprotocol.org/sites/default/files/2023-03/GHGP-ICTSG%20-%20ALL%20Chapters.pdf) — Scope 3 reporting standards
10. **Google Cloud Region Carbon Data** — [github.com/GoogleCloudPlatform/region-carbon-info](https://github.com/GoogleCloudPlatform/region-carbon-info)
11. **EPA eGRID** — [epa.gov/egrid](https://www.epa.gov/egrid) — US grid emission factors
12. **Electricity Maps** — [electricitymaps.com](https://www.electricitymaps.com/) — real-time carbon intensity data

---

## Changelog

| Date | Change |
|---|---|
| 2026-03-15 | Initial methodology document created |
