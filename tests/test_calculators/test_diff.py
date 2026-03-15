"""Tests for the diff calculator."""

from carbonshift.core.calculators.diff import calculate_diff
from carbonshift.core.models import (
    CloudProvider,
    DiffStatus,
    ResourceSpec,
    ResourceType,
)


def _make_compute(name: str, vcpus: int = 4, region: str = "us-east-1") -> ResourceSpec:
    return ResourceSpec(
        name=name,
        resource_type=ResourceType.COMPUTE,
        provider=CloudProvider.AWS,
        region=region,
        vcpus=vcpus,
        memory_gb=16.0,
    )


class TestCalculateDiff:
    def test_identical_resources(self):
        resources = [_make_compute("aws_instance.web")]
        result = calculate_diff(resources, list(resources))
        assert result.delta_kg == 0.0
        assert result.unchanged_count == 1
        assert result.added_count == 0
        assert result.removed_count == 0
        assert result.changed_count == 0

    def test_added_resource(self):
        before: list[ResourceSpec] = []
        after = [_make_compute("aws_instance.web")]
        result = calculate_diff(before, after)
        assert result.added_count == 1
        assert result.delta_kg > 0
        assert result.resource_diffs[0].status == DiffStatus.ADDED
        assert result.resource_diffs[0].before_carbon_kg_per_month == 0.0
        assert result.resource_diffs[0].after_carbon_kg_per_month > 0

    def test_removed_resource(self):
        before = [_make_compute("aws_instance.web")]
        after: list[ResourceSpec] = []
        result = calculate_diff(before, after)
        assert result.removed_count == 1
        assert result.delta_kg < 0
        assert result.resource_diffs[0].status == DiffStatus.REMOVED

    def test_changed_resource(self):
        before = [_make_compute("aws_instance.web", vcpus=2)]
        after = [_make_compute("aws_instance.web", vcpus=8)]
        result = calculate_diff(before, after)
        assert result.changed_count == 1
        assert result.resource_diffs[0].status == DiffStatus.CHANGED
        assert result.delta_kg > 0

    def test_mixed_changes(self):
        before = [
            _make_compute("aws_instance.kept"),
            _make_compute("aws_instance.removed"),
        ]
        after = [
            _make_compute("aws_instance.kept"),
            _make_compute("aws_instance.added"),
        ]
        result = calculate_diff(before, after)
        assert result.unchanged_count == 1
        assert result.removed_count == 1
        assert result.added_count == 1

    def test_delta_pct_calculated(self):
        before = [_make_compute("aws_instance.web", vcpus=4)]
        after = [_make_compute("aws_instance.web", vcpus=8)]
        result = calculate_diff(before, after)
        assert result.delta_pct is not None
        assert result.delta_pct > 0

    def test_delta_pct_none_when_no_before(self):
        result = calculate_diff([], [_make_compute("aws_instance.web")])
        assert result.delta_pct is None

    def test_empty_inputs(self):
        result = calculate_diff([], [])
        assert result.delta_kg == 0.0
        assert len(result.resource_diffs) == 0
