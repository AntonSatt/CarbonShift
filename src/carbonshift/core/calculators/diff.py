"""Diff calculator — compares two sets of resources for carbon impact."""

from carbonshift.core.calculators.carbon import calculate_carbon
from carbonshift.core.models import (
    DiffResult,
    DiffStatus,
    ResourceDiff,
    ResourceSpec,
)


def calculate_diff(
    before: list[ResourceSpec],
    after: list[ResourceSpec],
) -> DiffResult:
    """Calculate carbon diff between two resource lists.

    Resources are matched by name (Terraform address).
    """
    before_map = {r.name: r for r in before}
    after_map = {r.name: r for r in after}

    all_names = sorted(set(before_map) | set(after_map))

    diffs: list[ResourceDiff] = []
    before_total = 0.0
    after_total = 0.0
    added = removed = changed = unchanged = 0

    for name in all_names:
        before_spec = before_map.get(name)
        after_spec = after_map.get(name)

        before_kg = 0.0
        after_kg = 0.0

        if before_spec is not None:
            before_kg = calculate_carbon(before_spec).total_carbon_kg_per_month
        if after_spec is not None:
            after_kg = calculate_carbon(after_spec).total_carbon_kg_per_month

        before_total += before_kg
        after_total += after_kg
        delta = after_kg - before_kg

        if before_spec is None:
            status = DiffStatus.ADDED
            added += 1
        elif after_spec is None:
            status = DiffStatus.REMOVED
            removed += 1
        elif abs(delta) < 1e-6:
            status = DiffStatus.UNCHANGED
            unchanged += 1
        else:
            status = DiffStatus.CHANGED
            changed += 1

        diffs.append(
            ResourceDiff(
                resource_name=name,
                status=status,
                before_carbon_kg_per_month=round(before_kg, 4),
                after_carbon_kg_per_month=round(after_kg, 4),
                change_carbon_kg_per_month=round(delta, 4),
            )
        )

    total_delta = after_total - before_total
    delta_pct = (total_delta / before_total * 100.0) if before_total > 0 else None

    return DiffResult(
        resource_diffs=diffs,
        before_total_kg=round(before_total, 4),
        after_total_kg=round(after_total, 4),
        delta_kg=round(total_delta, 4),
        delta_pct=round(delta_pct, 2) if delta_pct is not None else None,
        added_count=added,
        removed_count=removed,
        changed_count=changed,
        unchanged_count=unchanged,
    )
