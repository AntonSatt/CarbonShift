"""Cloud provider registry and auto-detection."""

from carbonshift.core.providers.aws import AWSProvider
from carbonshift.core.providers.azure import AzureProvider
from carbonshift.core.providers.base import CloudProviderBase
from carbonshift.core.providers.gcp import GCPProvider

_PROVIDER_BY_PREFIX: dict[str, CloudProviderBase] = {
    "aws": AWSProvider(),
    "google": GCPProvider(),
    "azurerm": AzureProvider(),
}


def get_provider_for_resource(tf_resource_type: str) -> CloudProviderBase | None:
    """Detect provider from Terraform resource type prefix."""
    for prefix, provider in _PROVIDER_BY_PREFIX.items():
        if tf_resource_type.startswith(prefix + "_"):
            return provider
    return None


def get_provider_prefix(tf_resource_type: str) -> str | None:
    """Return the provider prefix for a Terraform resource type."""
    for prefix in _PROVIDER_BY_PREFIX:
        if tf_resource_type.startswith(prefix + "_"):
            return prefix
    return None
