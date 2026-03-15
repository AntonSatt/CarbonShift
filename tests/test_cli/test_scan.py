"""Integration tests for the scan CLI command."""

from pathlib import Path

from typer.testing import CliRunner

from carbonshift.cli.app import app

runner = CliRunner()


class TestScanCommand:
    def test_scan_table_output(self, sample_terraform_json: Path):
        result = runner.invoke(app, ["scan", "--terraform", str(sample_terraform_json)])
        assert result.exit_code == 0
        assert "CarbonShift Analysis" in result.output

    def test_scan_json_output(self, sample_terraform_json: Path):
        result = runner.invoke(
            app, ["scan", "--terraform", str(sample_terraform_json), "--format", "json"]
        )
        assert result.exit_code == 0
        assert '"total_carbon_kg_per_month"' in result.output

    def test_scan_markdown_output(self, sample_terraform_json: Path):
        result = runner.invoke(
            app, ["scan", "--terraform", str(sample_terraform_json), "--format", "markdown"]
        )
        assert result.exit_code == 0
        assert "## CarbonShift Analysis" in result.output

    def test_scan_threshold_pass(self, sample_terraform_json: Path):
        result = runner.invoke(
            app, ["scan", "--terraform", str(sample_terraform_json), "--threshold", "9999"]
        )
        assert result.exit_code == 0

    def test_scan_threshold_fail(self, sample_terraform_json: Path):
        result = runner.invoke(
            app, ["scan", "--terraform", str(sample_terraform_json), "--threshold", "0.0001"]
        )
        assert result.exit_code == 1
        assert "exceeded" in result.output

    def test_scan_nonexistent_file(self):
        result = runner.invoke(app, ["scan", "--terraform", "/nonexistent/file.json"])
        assert result.exit_code != 0

    def test_version_flag(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "carbonshift" in result.output
