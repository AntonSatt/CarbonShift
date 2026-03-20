"""Integration tests for the diff CLI command."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from carbonshift.cli.app import app

runner = CliRunner()


@pytest.fixture
def before_json(tmp_path: Path) -> Path:
    """Terraform JSON with 2 instances."""
    data = {
        "format_version": "1.0",
        "terraform_version": "1.5.0",
        "values": {
            "root_module": {
                "resources": [
                    {
                        "address": "aws_instance.web",
                        "type": "aws_instance",
                        "values": {
                            "instance_type": "m5.xlarge",
                            "availability_zone": "us-east-1a",
                            "root_block_device": [{"volume_size": 50}],
                        },
                    },
                    {
                        "address": "aws_instance.worker",
                        "type": "aws_instance",
                        "values": {
                            "instance_type": "t3.medium",
                            "availability_zone": "us-east-1a",
                            "root_block_device": [{"volume_size": 20}],
                        },
                    },
                ]
            }
        },
        "configuration": {
            "provider_config": {"aws": {"expressions": {"region": {"constant_value": "us-east-1"}}}}
        },
    }
    path = tmp_path / "before.json"
    path.write_text(json.dumps(data))
    return path


@pytest.fixture
def after_json(tmp_path: Path) -> Path:
    """Terraform JSON with web upgraded and worker removed, new db added."""
    data = {
        "format_version": "1.0",
        "terraform_version": "1.5.0",
        "values": {
            "root_module": {
                "resources": [
                    {
                        "address": "aws_instance.web",
                        "type": "aws_instance",
                        "values": {
                            "instance_type": "c5.2xlarge",
                            "availability_zone": "us-east-1a",
                            "root_block_device": [{"volume_size": 100}],
                        },
                    },
                    {
                        "address": "aws_s3_bucket.logs",
                        "type": "aws_s3_bucket",
                        "values": {
                            "bucket": "log-bucket",
                            "region": "us-east-1",
                        },
                    },
                ]
            }
        },
        "configuration": {
            "provider_config": {"aws": {"expressions": {"region": {"constant_value": "us-east-1"}}}}
        },
    }
    path = tmp_path / "after.json"
    path.write_text(json.dumps(data))
    return path


class TestDiffCommand:
    def test_diff_table_output(self, before_json: Path, after_json: Path):
        result = runner.invoke(
            app, ["diff", "--before", str(before_json), "--after", str(after_json)]
        )
        assert result.exit_code == 0
        assert "TOTAL" in result.output

    def test_diff_json_output(self, before_json: Path, after_json: Path):
        result = runner.invoke(
            app,
            ["diff", "--before", str(before_json), "--after", str(after_json), "--format", "json"],
        )
        assert result.exit_code == 0
        assert '"delta_kg"' in result.output

    def test_diff_markdown_output(self, before_json: Path, after_json: Path):
        result = runner.invoke(
            app,
            [
                "diff",
                "--before",
                str(before_json),
                "--after",
                str(after_json),
                "--format",
                "markdown",
            ],
        )
        assert result.exit_code == 0
        assert "## CarbonShift Diff" in result.output

    def test_diff_threshold_pass(self, before_json: Path, after_json: Path):
        result = runner.invoke(
            app,
            [
                "diff",
                "--before",
                str(before_json),
                "--after",
                str(after_json),
                "--threshold",
                "9999",
            ],
        )
        assert result.exit_code == 0

    def test_diff_threshold_fail(self, before_json: Path, after_json: Path):
        result = runner.invoke(
            app,
            [
                "diff",
                "--before",
                str(before_json),
                "--after",
                str(after_json),
                "--threshold",
                "0.0001",
            ],
        )
        assert result.exit_code == 1
        assert "exceeded" in result.output

    def test_diff_identical_files(self, before_json: Path):
        result = runner.invoke(
            app,
            ["diff", "--before", str(before_json), "--after", str(before_json)],
        )
        assert result.exit_code == 0
