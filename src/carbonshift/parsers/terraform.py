"""Parse Terraform state and plan JSON output.

Supports two formats:
1. `terraform show -json` output (plan or applied state)
2. Raw `.tfstate` files

Both are JSON. The structure differs slightly but both contain
resource types and their configuration values.
"""

import json
from pathlib import Path
from typing import Any

from carbonshift.core.models import ResourceSpec
from carbonshift.core.providers import get_provider_for_resource, get_provider_prefix
from carbonshift.exceptions import ParseError


def parse_terraform_json(path: str | Path) -> list[ResourceSpec]:
    """Parse a Terraform JSON file and return resource specs.

    Args:
        path: Path to a `terraform show -json` output or `.tfstate` file.

    Returns:
        List of ResourceSpec for supported resources.
    """
    path = Path(path)
    if not path.exists():
        raise ParseError(f"File not found: {path}")

    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise ParseError(f"Invalid JSON in {path}: {e}") from e

    # Detect format
    if "format_version" in data:
        # terraform show -json output (plan or state)
        return _parse_show_json(data)
    elif "version" in data and "resources" in data:
        # Raw .tfstate file
        return _parse_tfstate(data)
    else:
        raise ParseError(
            f"Unrecognized Terraform JSON format in {path}. "
            "Expected output from 'terraform show -json' or a .tfstate file."
        )


def _parse_show_json(data: dict[str, Any]) -> list[ResourceSpec]:
    """Parse `terraform show -json` output."""
    resources: list[ResourceSpec] = []

    # Extract provider regions from config if available
    provider_regions = _extract_provider_regions(data)

    # Resources can be in values.root_module.resources (applied state)
    # or planned_values.root_module.resources (plan)
    for key in ("values", "planned_values"):
        root_module = data.get(key, {}).get("root_module", {})
        if root_module:
            resources.extend(_extract_resources_from_module(root_module, provider_regions))
            break  # Only process one

    return resources


def _parse_tfstate(data: dict[str, Any]) -> list[ResourceSpec]:
    """Parse a raw .tfstate file."""
    resources: list[ResourceSpec] = []

    for resource_block in data.get("resources", []):
        tf_type = resource_block.get("type", "")
        tf_mode = resource_block.get("mode", "")

        # Skip data sources, only process managed resources
        if tf_mode != "managed":
            continue

        provider = get_provider_for_resource(tf_type)
        if provider is None:
            continue

        for instance in resource_block.get("instances", []):
            attrs = instance.get("attributes", {})
            spec = provider.map_terraform_resource(tf_type, attrs)
            if spec is not None:
                resources.append(spec)

    return resources


def _extract_resources_from_module(
    module: dict[str, Any], provider_regions: dict[str, str]
) -> list[ResourceSpec]:
    """Extract resources from a Terraform module (handles nested child modules)."""
    resources: list[ResourceSpec] = []

    for resource in module.get("resources", []):
        tf_type = resource.get("type", "")
        values = resource.get("values", {})

        provider = get_provider_for_resource(tf_type)
        if provider is None:
            continue

        # Inject the correct provider region as fallback
        prefix = get_provider_prefix(tf_type)
        if prefix and prefix in provider_regions:
            values["_provider_region"] = provider_regions[prefix]

        spec = provider.map_terraform_resource(tf_type, values)
        if spec is not None:
            # Use the Terraform address as the name if no better name
            address = resource.get("address", "")
            if address and spec.name in (spec.instance_type or "", ""):
                spec = spec.model_copy(update={"name": address})
            resources.append(spec)

    # Recurse into child modules
    for child in module.get("child_modules", []):
        resources.extend(_extract_resources_from_module(child, provider_regions))

    return resources


def _extract_provider_regions(data: dict[str, Any]) -> dict[str, str]:
    """Extract regions from all provider configurations.

    Returns a dict mapping provider prefix to region, e.g.:
    {"aws": "us-east-1", "google": "us-central1", "azurerm": "eastus"}
    """
    config = data.get("configuration", {})
    provider_config = config.get("provider_config", {})

    regions: dict[str, str] = {}

    # AWS
    aws_config = provider_config.get("aws", {})
    aws_region = _extract_region_from_provider(aws_config)
    if aws_region:
        regions["aws"] = aws_region
    else:
        regions["aws"] = "us-east-1"

    # GCP
    google_config = provider_config.get("google", {})
    google_region = _extract_region_from_provider(google_config)
    if google_region:
        regions["google"] = google_region
    else:
        regions["google"] = "us-central1"

    # Azure
    azurerm_config = provider_config.get("azurerm", {})
    # Azure doesn't use region in provider block; it uses location per resource
    azure_region = _extract_region_from_provider(azurerm_config)
    if azure_region:
        regions["azurerm"] = azure_region
    else:
        regions["azurerm"] = "eastus"

    return regions


def _extract_region_from_provider(provider_cfg: dict[str, Any]) -> str | None:
    """Extract region from a single provider configuration block."""
    expressions = provider_cfg.get("expressions", {})

    # Check 'region' expression (AWS, GCP)
    region_expr = expressions.get("region", {})
    if "constant_value" in region_expr:
        return str(region_expr["constant_value"])

    # Check 'project' and 'region' for GCP
    # Check 'location' for Azure (less common at provider level)
    location_expr = expressions.get("location", {})
    if "constant_value" in location_expr:
        return str(location_expr["constant_value"])

    return None


# Keep backward-compatible name for any external callers
def _extract_provider_region(data: dict[str, Any]) -> str:
    """Legacy: extract the AWS region from provider configuration."""
    regions = _extract_provider_regions(data)
    return regions.get("aws", "us-east-1")
