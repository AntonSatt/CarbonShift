"""Markdown formatter for diff results — designed for PR comments."""

from carbonshift.core.models import DiffResult, DiffStatus

_STATUS_ICON = {
    DiffStatus.ADDED: "+",
    DiffStatus.REMOVED: "-",
    DiffStatus.CHANGED: "~",
    DiffStatus.UNCHANGED: " ",
}


def format_diff_markdown(result: DiffResult) -> str:
    """Return diff results as a Markdown table suitable for PR comments."""
    lines = [
        "## CarbonShift Diff",
        "",
        "| | Resource | Before (kg/mo) | After (kg/mo) | Change (kg/mo) |",
        "|---|---|---:|---:|---:|",
    ]

    for d in sorted(
        result.resource_diffs,
        key=lambda x: abs(x.change_carbon_kg_per_month),
        reverse=True,
    ):
        icon = _STATUS_ICON[d.status]
        before = f"{d.before_carbon_kg_per_month:.3f}" if d.before_carbon_kg_per_month else "-"
        after = f"{d.after_carbon_kg_per_month:.3f}" if d.after_carbon_kg_per_month else "-"
        change = f"{d.change_carbon_kg_per_month:+.3f}"
        lines.append(f"| {icon} | {d.resource_name} | {before} | {after} | {change} |")

    # Total row
    delta_str = f"{result.delta_kg:+.3f}"
    pct_str = f" ({result.delta_pct:+.1f}%)" if result.delta_pct is not None else ""
    lines.extend(
        [
            "",
            f"**Total: {result.before_total_kg:.2f} → {result.after_total_kg:.2f} kg CO2e/month "
            f"({delta_str} kg{pct_str})**",
            "",
            f"Resources: {result.added_count} added, {result.removed_count} removed, "
            f"{result.changed_count} changed, {result.unchanged_count} unchanged",
        ]
    )

    return "\n".join(lines)
