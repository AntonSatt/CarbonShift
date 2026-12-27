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

    try:
        return parse_terraform_data(data)
    except ParseError as e:
        raise ParseError(f"{e} ({path})") from e


def parse_terraform_data(data: Any) -> list[ResourceSpec]:
    """Return resource specs from the content of a plan or state file."""
    data = _without_nulls(data)
    if isinstance(data, dict) and "format_version" in data:
        # terraform show -json output (plan or state)
        return _parse_show_json(data)
    if isinstance(data, dict) and "version" in data and "resources" in data:
        # Raw .tfstate file
        return _parse_tfstate(data)
    raise ParseError(
        "Unrecognized Terraform JSON format. "
        "Expected output from 'terraform show -json' or a .tfstate file."
    )


def _without_nulls(value: Any) -> Any:
    """Terraform writes null for everything that is not set or not known yet."""
    if isinstance(value, dict):
        return {k: _without_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_without_nulls(v) for v in value if v is not None]
    return value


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
        if resource.get("mode") == "data":
            continue  # only read by the plan, not run by it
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


# The attributes that the providers read, except names. The web app sends only these.
PLAN_FIELDS = [
    "allocated_storage", "availability_zone", "available_memory", "billing_mode", "boot_disk",
    "capacity", "capacity_gb", "containers", "cpu", "default_node_pool", "desired_count",
    "desired_size", "disk_size", "disk_size_gb", "family", "file_shares", "initialize_params",
    "instance_class", "instance_type", "instance_types", "launch_type", "limits", "location",
    "machine_type", "max_size_gb", "memory", "memory_size", "memory_size_gb",
    "min_instance_count", "node_config", "node_count", "node_type", "num_cache_nodes",
    "num_nodes", "os_disk", "processing_units", "read_capacity", "region", "resources",
    "root_block_device", "scaling", "scaling_config", "service_config", "settings", "size",
    "sku_name", "storage_account_type", "storage_mb", "storage_type", "template", "tier",
    "type", "vm_size", "volume_size", "write_capacity", "zone",
]  # fmt: skip

DEFAULT_REGIONS = {"aws": "us-east-1", "google": "us-central1", "azurerm": "eastus"}


def _extract_provider_regions(data: dict[str, Any]) -> dict[str, str]:
    """The region of each provider block, by provider prefix, or a default."""
    providers = data.get("configuration", {}).get("provider_config", {})
    variables = data.get("variables", {})
    return {
        prefix: _extract_region_from_provider(providers.get(prefix, {}), variables) or default
        for prefix, default in DEFAULT_REGIONS.items()
    }


def _extract_region_from_provider(
    provider_cfg: dict[str, Any], variables: dict[str, Any]
) -> str | None:
    """Region from a provider block, written out or taken from a variable."""
    expressions = provider_cfg.get("expressions", {})
    for name in ("region", "location"):
        expression = expressions.get(name, {})
        if "constant_value" in expression:
            return str(expression["constant_value"])
        for reference in expression.get("references", []):
            value = variables.get(reference.removeprefix("var."), {}).get("value")
            if reference.startswith("var.") and isinstance(value, str):
                return value
    return None
