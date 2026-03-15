"""Grid carbon intensity data (gCO2e/kWh) by cloud region.

Sources:
- US regions: EPA eGRID by NERC subregion
- Europe: European Environment Agency (EEA)
- International: carbonfootprint.com country-level factors
- GCP: GoogleCloudPlatform/region-carbon-info on GitHub

See docs/METHODOLOGY.md for details.
"""

# AWS regions -> gCO2e/kWh
AWS_GRID_INTENSITY: dict[str, float] = {
    # US
    "us-east-1": 379.0,       # N. Virginia (SERC)
    "us-east-2": 410.0,       # Ohio (RFC)
    "us-west-1": 322.0,       # N. California (WECC)
    "us-west-2": 110.0,       # Oregon (WECC, hydro-heavy)
    # Canada
    "ca-central-1": 120.0,    # Montreal (hydro)
    # Europe
    "eu-west-1": 296.0,       # Ireland
    "eu-west-2": 225.0,       # London
    "eu-west-3": 56.0,        # Paris (nuclear)
    "eu-central-1": 300.0,    # Frankfurt
    "eu-central-2": 88.0,     # Zurich
    "eu-north-1": 8.8,        # Stockholm (hydro/wind/nuclear)
    "eu-south-1": 213.0,      # Milan
    "eu-south-2": 144.0,      # Spain
    # Asia Pacific
    "ap-southeast-1": 408.0,  # Singapore
    "ap-southeast-2": 530.0,  # Sydney
    "ap-southeast-3": 647.0,  # Jakarta
    "ap-northeast-1": 465.0,  # Tokyo
    "ap-northeast-2": 415.0,  # Seoul
    "ap-northeast-3": 465.0,  # Osaka
    "ap-south-1": 679.0,      # Mumbai
    "ap-east-1": 620.0,       # Hong Kong
    # South America
    "sa-east-1": 62.0,        # São Paulo (hydro)
    # Middle East / Africa
    "me-south-1": 505.0,      # Bahrain
    "me-central-1": 505.0,    # UAE
    "af-south-1": 680.0,      # Cape Town
}

# GCP regions -> gCO2e/kWh (from Google's published data)
GCP_GRID_INTENSITY: dict[str, float] = {
    "us-central1": 413.0,       # Iowa
    "us-east1": 576.0,          # South Carolina
    "us-east4": 379.0,          # N. Virginia
    "us-west1": 79.0,           # Oregon
    "us-west4": 322.0,          # Las Vegas
    "northamerica-northeast1": 5.0,   # Montreal
    "europe-west1": 148.0,      # Belgium
    "europe-west2": 225.0,      # London
    "europe-west3": 300.0,      # Frankfurt
    "europe-west4": 386.0,      # Netherlands
    "europe-west9": 16.0,       # Paris
    "europe-north1": 39.0,      # Finland
    "europe-north2": 3.0,       # Stockholm
    "asia-south1": 679.0,       # Mumbai
    "asia-northeast1": 465.0,   # Tokyo
    "asia-southeast1": 408.0,   # Singapore
    "australia-southeast1": 530.0,  # Sydney
    "southamerica-east1": 62.0, # São Paulo
}

# Azure regions -> gCO2e/kWh
AZURE_GRID_INTENSITY: dict[str, float] = {
    "eastus": 379.0,           # Virginia
    "eastus2": 379.0,          # Virginia
    "westus": 322.0,           # California
    "westus2": 110.0,          # Washington
    "centralus": 410.0,        # Iowa
    "canadacentral": 120.0,    # Toronto
    "northeurope": 296.0,      # Ireland
    "westeurope": 386.0,       # Netherlands
    "uksouth": 225.0,          # London
    "francecentral": 56.0,     # Paris
    "germanywestcentral": 300.0,  # Frankfurt
    "swedencentral": 8.8,      # Stockholm
    "norwayeast": 19.0,        # Oslo
    "switzerlandnorth": 88.0,  # Zurich
    "southeastasia": 408.0,    # Singapore
    "eastasia": 620.0,         # Hong Kong
    "japaneast": 465.0,        # Tokyo
    "australiaeast": 530.0,    # Sydney
    "centralindia": 679.0,     # Pune
    "brazilsouth": 62.0,       # São Paulo
}

# Lookup by provider
GRID_INTENSITY: dict[str, dict[str, float]] = {
    "aws": AWS_GRID_INTENSITY,
    "gcp": GCP_GRID_INTENSITY,
    "azure": AZURE_GRID_INTENSITY,
}
