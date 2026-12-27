"""Approximate prices, written by hand, for what has no fetched price.

US dollars. A multiplier per region adjusts the baseline. Servers are in server_prices.py,
except Google's, which are here until its price list can be fetched.
"""

# ElastiCache nodes, hourly (USD), us-east-1
AWS_CACHE_HOURLY: dict[str, float] = {
    "cache.t3.micro": 0.017,
    "cache.t3.small": 0.034,
    "cache.t3.medium": 0.068,
    "cache.m5.large": 0.155,
    "cache.m5.xlarge": 0.31,
    "cache.m5.2xlarge": 0.62,
    "cache.m5.4xlarge": 1.24,
    "cache.m5.12xlarge": 3.72,
    "cache.r5.large": 0.228,
    "cache.r5.xlarge": 0.455,
    "cache.r5.2xlarge": 0.91,
    "cache.r5.4xlarge": 1.82,
    "cache.r6g.large": 0.206,
    "cache.r6g.xlarge": 0.413,
    "cache.r6g.2xlarge": 0.825,
}

# Regional price multipliers relative to us-east-1
# Derived from publicly available AWS pricing pages
AWS_REGION_MULTIPLIER: dict[str, float] = {
    "us-east-1": 1.0,
    "us-east-2": 1.0,
    "us-west-1": 1.08,
    "us-west-2": 1.0,
    "ca-central-1": 1.04,
    "eu-central-1": 1.13,
    "eu-central-2": 1.20,
    "eu-west-1": 1.10,
    "eu-west-2": 1.12,
    "eu-west-3": 1.12,
    "eu-north-1": 1.07,
    "eu-south-1": 1.12,
    "eu-south-2": 1.15,
    "ap-northeast-1": 1.25,
    "ap-northeast-2": 1.18,
    "ap-northeast-3": 1.25,
    "ap-southeast-1": 1.12,
    "ap-southeast-2": 1.18,
    "ap-southeast-3": 1.12,
    "ap-southeast-4": 1.20,
    "ap-south-1": 1.08,
    "ap-south-2": 1.10,
    "ap-east-1": 1.18,
    "af-south-1": 1.22,
    "me-south-1": 1.18,
    "me-central-1": 1.15,
    "sa-east-1": 1.40,
    "il-central-1": 1.18,
}

# Storage pricing (USD/GB-month)
AWS_STORAGE_PRICING: dict[str, float] = {
    "gp3": 0.08,
    "gp2": 0.10,
    "io1": 0.125,
    "io2": 0.125,
    "st1": 0.045,
    "sc1": 0.015,
    "standard": 0.05,
    "s3-standard": 0.023,
    "s3-ia": 0.0125,
    "efs-standard": 0.30,
}

# Fargate pricing (USD per vCPU-hour and per GB-hour)
AWS_FARGATE_VCPU_HOUR = 0.04048
AWS_FARGATE_GB_HOUR = 0.004445

# Lambda pricing
AWS_LAMBDA_PER_REQUEST = 0.0000002  # $0.20 per 1M requests
AWS_LAMBDA_PER_GB_SECOND = 0.0000166667

# NAT Gateway and data transfer
AWS_NAT_GATEWAY_HOURLY = 0.045
AWS_NAT_GATEWAY_PER_GB = 0.045
AWS_DATA_TRANSFER_PER_GB = 0.09  # standard inter-region/internet
AWS_CLOUDFRONT_PER_GB = 0.085  # first 10 TB tier

# DynamoDB (on-demand pricing)
AWS_DYNAMODB_WCU_HOUR = 0.00065  # per WCU provisioned
AWS_DYNAMODB_RCU_HOUR = 0.00013  # per RCU provisioned
AWS_DYNAMODB_STORAGE_GB_MONTH = 0.25

# ===========================================================================
# GCP pricing (baseline: us-central1)
# ===========================================================================

GCP_ONDEMAND_HOURLY: dict[str, float] = {
    # E2 — cost-optimized
    "e2-standard-2": 0.06701,
    "e2-standard-4": 0.13402,
    "e2-standard-8": 0.26805,
    "e2-standard-16": 0.53609,
    "e2-standard-32": 1.07218,
    # N2 — general purpose
    "n2-standard-2": 0.09710,
    "n2-standard-4": 0.19420,
    "n2-standard-8": 0.38840,
    "n2-standard-16": 0.77680,
    "n2-standard-32": 1.55360,
    "n2-standard-48": 2.33040,
    "n2-standard-64": 3.10720,
    "n2-standard-96": 4.66080,
    # C2 — compute optimized
    "c2-standard-4": 0.20980,
    "c2-standard-8": 0.41960,
    "c2-standard-16": 0.83920,
    "c2-standard-30": 1.57350,
    "c2-standard-60": 3.14700,
    # N2 — high memory
    "n2-highmem-2": 0.13108,
    "n2-highmem-4": 0.26216,
    "n2-highmem-8": 0.52432,
    "n2-highmem-16": 1.04864,
    "n2-highmem-32": 2.09728,
    "n2-highmem-48": 3.14592,
    # A2 — GPU
    "a2-highgpu-1g": 3.67340,
    "a2-highgpu-2g": 7.34680,
    "a2-highgpu-4g": 14.69360,
    "a2-highgpu-8g": 29.38720,
    # G2
    "g2-standard-4": 0.76040,
    "g2-standard-8": 1.01390,
    "g2-standard-12": 1.26740,
    "g2-standard-16": 1.52090,
}

GCP_REGION_MULTIPLIER: dict[str, float] = {
    "us-central1": 1.0,
    "us-east1": 1.0,
    "us-east4": 1.06,
    "us-west1": 1.0,
    "us-west4": 1.06,
    "northamerica-northeast1": 1.04,
    "europe-west1": 1.09,
    "europe-west2": 1.12,
    "europe-west3": 1.12,
    "europe-west4": 1.09,
    "europe-west9": 1.12,
    "europe-north1": 1.07,
    "europe-north2": 1.10,
    "asia-south1": 1.08,
    "asia-northeast1": 1.25,
    "asia-southeast1": 1.10,
    "australia-southeast1": 1.18,
    "southamerica-east1": 1.40,
}

GCP_STORAGE_PRICING: dict[str, float] = {
    "pd-standard": 0.04,
    "pd-balanced": 0.10,
    "pd-ssd": 0.17,
    "gcs-standard": 0.020,
    "gcs-nearline": 0.010,
    "filestore-basic": 0.20,
}

# Cloud Functions
GCP_FUNCTIONS_PER_INVOCATION = 0.0000004  # $0.40 per 1M
GCP_FUNCTIONS_PER_GB_SECOND = 0.0000025

# Cloud NAT
GCP_NAT_GATEWAY_HOURLY = 0.044
GCP_NAT_PER_GB = 0.045

# Load balancer (forwarding rule)
GCP_FORWARDING_RULE_HOURLY = 0.025
GCP_LB_PER_GB = 0.008

# Cloud CDN (global forwarding rule)
GCP_CDN_PER_GB = 0.08

# Cloud Spanner
GCP_SPANNER_NODE_HOUR = 0.90

# Memorystore (Redis)
GCP_REDIS_PER_GB_HOUR = 0.049

# Cloud Run
GCP_CLOUD_RUN_VCPU_SECOND = 0.00002400
GCP_CLOUD_RUN_GB_SECOND = 0.00000250

# Bigtable
GCP_BIGTABLE_NODE_HOUR = 0.65
GCP_BIGTABLE_STORAGE_GB_MONTH = 0.17

# ===========================================================================
# Azure pricing (baseline: eastus)
# ===========================================================================

AZURE_REGION_MULTIPLIER: dict[str, float] = {
    "eastus": 1.0,
    "eastus2": 1.0,
    "westus": 1.05,
    "westus2": 1.0,
    "centralus": 1.0,
    "canadacentral": 1.04,
    "northeurope": 1.10,
    "westeurope": 1.12,
    "uksouth": 1.10,
    "francecentral": 1.12,
    "germanywestcentral": 1.13,
    "swedencentral": 1.07,
    "norwayeast": 1.10,
    "switzerlandnorth": 1.18,
    "southeastasia": 1.12,
    "eastasia": 1.18,
    "japaneast": 1.25,
    "australiaeast": 1.18,
    "centralindia": 1.08,
    "brazilsouth": 1.40,
}

AZURE_STORAGE_PRICING: dict[str, float] = {
    "Premium_LRS": 0.15,
    "StandardSSD_LRS": 0.075,
    "Standard_LRS": 0.04,
    "blob-hot": 0.0184,
    "blob-cool": 0.010,
    "files-standard": 0.06,
}

# Azure Functions
AZURE_FUNCTIONS_PER_EXECUTION = 0.0000002  # $0.20 per 1M
AZURE_FUNCTIONS_PER_GB_SECOND = 0.000016

# Azure Load Balancer
AZURE_LB_HOURLY = 0.025
AZURE_LB_PER_GB = 0.005

# NAT Gateway
AZURE_NAT_GATEWAY_HOURLY = 0.045
AZURE_NAT_PER_GB = 0.045

# CDN
AZURE_CDN_PER_GB = 0.081

# Cosmos DB (provisioned throughput)
AZURE_COSMOS_RU_HOUR = 0.00008  # per 100 RU/s per hour
AZURE_COSMOS_STORAGE_GB_MONTH = 0.25

# Azure Cache for Redis
AZURE_REDIS_PER_GB_HOUR = 0.049

# AKS — only charges for underlying VMs, no cluster fee
# Container Instances
AZURE_CONTAINER_VCPU_SECOND = 0.0000130
AZURE_CONTAINER_GB_SECOND = 0.0000014
