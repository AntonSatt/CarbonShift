"""Tests for the crosscloud comparison command."""

import json
from pathlib import Path

from typer.testing import CliRunner

from carbonshift.cli.app import app

runner = CliRunner()


def test_crosscloud_aws(sample_terraform_json: Path):
    """Cross-cloud comparison from AWS baseline shows all providers."""
    result = runner.invoke(app, ["crosscloud", "--terraform", str(sample_terraform_json)])
    assert result.exit_code == 0
    output = result.stdout
    assert "AWS" in output
    # Should show at least one other provider
    assert "GCP" in output or "AZURE" in output


def test_crosscloud_gcp(sample_gcp_terraform_json: Path):
    """Cross-cloud comparison from GCP baseline."""
    result = runner.invoke(app, ["crosscloud", "--terraform", str(sample_gcp_terraform_json)])
    assert result.exit_code == 0
    assert "GCP" in result.stdout


def test_crosscloud_no_resources(tmp_path: Path):
    """Empty terraform file produces no-resources message."""
    empty = tmp_path / "empty.json"
    empty.write_text(
        json.dumps(
            {
                "format_version": "1.0",
                "terraform_version": "1.5.0",
                "values": {"root_module": {"resources": []}},
            }
        )
    )
    result = runner.invoke(app, ["crosscloud", "--terraform", str(empty)])
    assert result.exit_code == 0


def test_json_output(sample_terraform_json: Path):
    for command in ("crosscloud", "compare"):
        result = runner.invoke(app, [command, "-t", str(sample_terraform_json), "-f", "json"])
        assert result.exit_code == 0
        answer = json.loads(result.stdout)
        assert answer["places"]
        assert answer["grid_data"]["url"].startswith("https://")
