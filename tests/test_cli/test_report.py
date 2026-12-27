"""Integration tests for the report CLI command."""

import json
from pathlib import Path

from typer.testing import CliRunner

from carbonshift.cli.app import app

runner = CliRunner()


def test_report_json_names_the_provider(sample_terraform_json: Path):
    result = runner.invoke(app, ["report", "-t", str(sample_terraform_json), "--format", "json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["provider"] == "aws"
