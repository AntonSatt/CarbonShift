"""Integration tests for the scan CLI command."""

import json
import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from carbonshift import __version__
from carbonshift.cli.app import app
from carbonshift.core.clients.electricity_maps import (
    CarbonIntensityResult,
    ElectricityMapsClient,
)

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

    def test_scan_live_uses_live_grid(self, sample_terraform_json: Path, monkeypatch):
        """Live intensity replaces the static one; embodied carbon stays the same."""

        def fake_intensity(self, provider, region):
            return CarbonIntensityResult(intensity_gco2_per_kwh=100.0, source="live")

        args = ["scan", "--terraform", str(sample_terraform_json), "--format", "json"]
        static = json.loads(runner.invoke(app, args).stdout)
        monkeypatch.setenv("ELECTRICITY_MAPS_API_KEY", "test")
        monkeypatch.setattr(ElectricityMapsClient, "get_intensity", fake_intensity)
        live = json.loads(runner.invoke(app, [*args, "--live"]).stdout)

        assert live["grid_intensity_source"] == "live"
        for before, after in zip(static["resources"], live["resources"], strict=True):
            assert after["grid_intensity_gco2_per_kwh"] == 100.0
            assert after["embodied_carbon_g_per_month"] == before["embodied_carbon_g_per_month"]
            assert after["operational_carbon_g_per_month"] == pytest.approx(
                after["operational_kwh_per_month"] * 100.0, abs=0.02
            )


def test_the_version_is_the_same_everywhere():
    root = Path(__file__).parents[2]
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    assert __version__ == version
    assert f"@v{version}" in (root / "README.md").read_text()
