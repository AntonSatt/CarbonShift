"""Static AWS on-demand pricing data (USD/hour, Linux).

These are approximate list prices for us-east-1 as a baseline.
Regional price multipliers adjust for other regions.

Phase 2 will add live pricing APIs; this provides a working default.
"""

# On-demand hourly prices (USD) — us-east-1, Linux
AWS_ONDEMAND_HOURLY: dict[str, float] = {
    # T3 — burstable
    "t3.nano": 0.0052,
    "t3.micro": 0.0104,
    "t3.small": 0.0208,
    "t3.medium": 0.0416,
    "t3.large": 0.0832,
    "t3.xlarge": 0.1664,
    "t3.2xlarge": 0.3328,
    # T2 — older burstable
    "t2.micro": 0.0116,
    "t2.small": 0.023,
    "t2.medium": 0.0464,
    "t2.large": 0.0928,
    # M5 — general purpose
    "m5.large": 0.096,
    "m5.xlarge": 0.192,
    "m5.2xlarge": 0.384,
    "m5.4xlarge": 0.768,
    "m5.8xlarge": 1.536,
    "m5.12xlarge": 2.304,
    "m5.16xlarge": 3.072,
    "m5.24xlarge": 4.608,
    # M6i — general purpose (newer)
    "m6i.large": 0.096,
    "m6i.xlarge": 0.192,
    "m6i.2xlarge": 0.384,
    "m6i.4xlarge": 0.768,
    # C5 — compute optimized
    "c5.large": 0.085,
    "c5.xlarge": 0.17,
    "c5.2xlarge": 0.34,
    "c5.4xlarge": 0.68,
    "c5.9xlarge": 1.53,
    "c5.18xlarge": 3.06,
    # R5 — memory optimized
    "r5.large": 0.126,
    "r5.xlarge": 0.252,
    "r5.2xlarge": 0.504,
    "r5.4xlarge": 1.008,
    # GPU
    "p3.2xlarge": 3.06,
    "p3.8xlarge": 12.24,
    "p3.16xlarge": 24.48,
    "g4dn.xlarge": 0.526,
    "g4dn.2xlarge": 0.752,
    "g5.xlarge": 1.006,
    "g5.2xlarge": 1.212,
    "p4d.24xlarge": 32.7726,
    # ElastiCache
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
