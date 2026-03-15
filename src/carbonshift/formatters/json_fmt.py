"""JSON output formatter."""

from carbonshift.core.models import ScanResult


def format_json(result: ScanResult) -> str:
    """Return scan results as a JSON string."""
    return result.model_dump_json(indent=2)
