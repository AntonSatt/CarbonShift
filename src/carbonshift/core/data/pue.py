"""Power Usage Effectiveness: data center energy divided by server energy.

Reported by the providers for 2025. A region without its own figure uses the global one.

Sources:
- AWS: https://sustainability.aboutamazon.com/products-services/aws-cloud
- Google: https://datacenters.google/efficiency (yearly figure for the nearest campus)
- OVHcloud, financial year 2025:
  https://www.ovhcloud.com/sites/default/files/external_files/kpis_fy25.pdf
- Scaleway: average for 2024, taken from a secondary source
- Azure: https://datacenters.microsoft.com/sustainability/efficiency/ (no regional figures)

Regional figures were collected through the Green Software Foundation region table.
"""

GLOBAL_PUE: dict[str, float] = {
    "aws": 1.14,
    "gcp": 1.09,
    "azure": 1.17,
    "scaleway": 1.37,
    "ovhcloud": 1.24,
}

REGION_PUE: dict[str, dict[str, float]] = {
    "ovhcloud": {
        "DE": 1.19,
        "GRA": 1.21,
    },
    "aws": {
        "af-south-1": 1.19,
        "ap-northeast-1": 1.25,
        "ap-northeast-3": 1.46,
        "ap-south-1": 1.4,
        "ap-south-2": 1.43,
        "ap-southeast-1": 1.3,
        "ap-southeast-2": 1.14,
        "ap-southeast-3": 1.29,
        "ap-southeast-4": 1.07,
        "ap-southeast-7": 1.38,
        "ca-central-1": 1.19,
        "ca-west-1": 1.13,
        "eu-central-1": 1.24,
        "eu-north-1": 1.09,
        "eu-south-2": 1.06,
        "eu-west-1": 1.1,
        "eu-west-2": 1.23,
        "eu-west-3": 1.35,
        "il-central-1": 1.27,
        "me-central-1": 1.25,
        "me-south-1": 1.33,
        "sa-east-1": 1.14,
        "us-east-1": 1.15,
        "us-east-2": 1.12,
        "us-west-1": 1.18,
        "us-west-2": 1.12,
    },
    "gcp": {
        "asia-east1": 1.13,
        "asia-northeast1": 1.12,
        "asia-southeast1": 1.12,
        "europe-north1": 1.1,
        "europe-west1": 1.08,
        "europe-west4": 1.07,
        "southamerica-west1": 1.08,
        "us-central1": 1.11,
        "us-east1": 1.09,
        "us-east4": 1.08,
        "us-east5": 1.06,
        "us-south1": 1.1,
        "us-west1": 1.1,
        "us-west4": 1.09,
    },
}
