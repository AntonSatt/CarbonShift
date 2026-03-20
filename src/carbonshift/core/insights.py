"""Prepare context for AI-powered sustainability insights."""

from __future__ import annotations

from carbonshift.core.models import ScanResult


def prepare_insight_context(result: ScanResult) -> dict[str, object]:
    """Extract key data from a scan result for the LLM prompt.

    Returns a dict suitable for passing to ``LLMClient.generate_insights()``.
    """
    # Providers involved
    providers = {r.provider.value for r in result.resources}
    providers_str = ", ".join(sorted(providers)) if providers else "unknown"

    # Resource breakdown by type
    type_summary: dict[str, dict[str, float]] = {}
    for r in result.resources:
        rtype = r.resource_type.value
        if rtype not in type_summary:
            type_summary[rtype] = {"count": 0, "carbon_kg": 0.0, "cost_usd": 0.0}
        type_summary[rtype]["count"] += 1
        type_summary[rtype]["carbon_kg"] += r.total_carbon_kg_per_month
        type_summary[rtype]["cost_usd"] += r.estimated_monthly_cost_usd or 0.0

    resource_lines = []
    for rtype, data in sorted(type_summary.items(), key=lambda x: -x[1]["carbon_kg"]):
        resource_lines.append(
            f"- {rtype}: {int(data['count'])} resources, "
            f"{data['carbon_kg']:.2f} kg CO2e/month, "
            f"${data['cost_usd']:.2f}/month"
        )
    resource_summary = "\n".join(resource_lines) if resource_lines else "No resources found."

    # Top emitters (up to 5)
    sorted_resources = sorted(
        result.resources, key=lambda r: r.total_carbon_kg_per_month, reverse=True
    )
    top_lines = []
    for r in sorted_resources[:5]:
        cost_str = f"${r.estimated_monthly_cost_usd:.2f}" if r.estimated_monthly_cost_usd else "N/A"
        top_lines.append(
            f"- {r.resource_name} ({r.provider.value}/{r.region}): "
            f"{r.total_carbon_kg_per_month:.3f} kg CO2e/month, {cost_str}/month"
        )
    top_emitters = "\n".join(top_lines) if top_lines else "No emitter data."

    return {
        "total_carbon_kg": result.total_carbon_kg_per_month,
        "total_kwh": result.total_operational_kwh_per_month,
        "total_cost": result.total_estimated_cost_usd or 0.0,
        "resource_count": result.resource_count,
        "providers": providers_str,
        "resource_summary": resource_summary,
        "top_emitters": top_emitters,
    }
