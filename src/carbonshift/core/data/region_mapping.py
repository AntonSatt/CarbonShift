"""Equivalent region mapping across cloud providers.

Maps regions that serve the same geographic area across AWS, GCP, and Azure.
Used by the crosscloud comparison to estimate emissions on alternative providers.
"""

# Each tuple is (aws_region, gcp_region, azure_region)
EQUIVALENT_REGIONS: list[tuple[str, str, str]] = [
    # US East
    ("us-east-1", "us-east4", "eastus"),
    ("us-east-2", "us-central1", "centralus"),
    # US West
    ("us-west-1", "us-west4", "westus"),
    ("us-west-2", "us-west1", "westus2"),
    # Canada
    ("ca-central-1", "northamerica-northeast1", "canadacentral"),
    # Europe
    ("eu-west-1", "europe-west1", "northeurope"),
    ("eu-west-2", "europe-west2", "uksouth"),
    ("eu-west-3", "europe-west9", "francecentral"),
    ("eu-central-1", "europe-west3", "germanywestcentral"),
    ("eu-north-1", "europe-north1", "swedencentral"),
    # Asia Pacific
    ("ap-northeast-1", "asia-northeast1", "japaneast"),
    ("ap-south-1", "asia-south1", "centralindia"),
    ("ap-southeast-1", "asia-southeast1", "southeastasia"),
    ("ap-southeast-2", "australia-southeast1", "australiaeast"),
    # South America
    ("sa-east-1", "southamerica-east1", "brazilsouth"),
]


def get_equivalent_region(from_provider: str, from_region: str, to_provider: str) -> str | None:
    """Find the equivalent region for a target provider.

    Args:
        from_provider: Source provider ("aws", "gcp", "azure").
        from_region: Source region name.
        to_provider: Target provider ("aws", "gcp", "azure").

    Returns:
        Equivalent region name, or None if no mapping exists.
    """
    provider_index = {"aws": 0, "gcp": 1, "azure": 2}
    from_idx = provider_index.get(from_provider)
    to_idx = provider_index.get(to_provider)
    if from_idx is None or to_idx is None:
        return None

    for mapping in EQUIVALENT_REGIONS:
        if mapping[from_idx] == from_region:
            return mapping[to_idx]

    return None
