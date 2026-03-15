"""Tests for the Terraform parser."""

from pathlib import Path

import pytest

from carbonshift.core.models import CloudProvider, ResourceType
from carbonshift.exceptions import ParseError
from carbonshift.parsers.terraform import parse_terraform_json


class TestParseShowJson:
    def test_parses_resources(self, sample_terraform_json: Path):
        resources = parse_terraform_json(sample_terraform_json)

        assert len(resources) == 9  # 2 instances + 2 db + 2 storage + 1 ecs + 1 s3 + 1 cdn

        # Check instance types are mapped
        types = {r.resource_type for r in resources}
        assert ResourceType.COMPUTE in types
        assert ResourceType.DATABASE in types
        assert ResourceType.STORAGE in types
        assert ResourceType.NETWORKING in types

    def test_extracts_instance_type(self, sample_terraform_json: Path):
        resources = parse_terraform_json(sample_terraform_json)
        compute = [r for r in resources if r.resource_type == ResourceType.COMPUTE]

        instance_types = {r.instance_type for r in compute}
        assert "m5.xlarge" in instance_types
        assert "c5.2xlarge" in instance_types

    def test_extracts_region(self, sample_terraform_json: Path):
        resources = parse_terraform_json(sample_terraform_json)
        # All resources should be in eu-central-1
        for r in resources:
            assert r.region == "eu-central-1"

    def test_extracts_vcpus(self, sample_terraform_json: Path):
        resources = parse_terraform_json(sample_terraform_json)
        web = next(r for r in resources if r.name == "web-server")
        assert web.vcpus == 4  # m5.xlarge has 4 vCPUs

    def test_all_resources_are_aws(self, sample_terraform_json: Path):
        resources = parse_terraform_json(sample_terraform_json)
        for r in resources:
            assert r.provider == CloudProvider.AWS


class TestParseTfstate:
    def test_parses_tfstate(self, sample_tfstate: Path):
        resources = parse_terraform_json(sample_tfstate)

        assert len(resources) == 1
        assert resources[0].instance_type == "t3.medium"
        assert resources[0].region == "us-east-1"

    def test_extracts_vcpus_from_tfstate(self, sample_tfstate: Path):
        resources = parse_terraform_json(sample_tfstate)
        assert resources[0].vcpus == 2  # t3.medium


class TestParseErrors:
    def test_file_not_found(self, tmp_path: Path):
        with pytest.raises(ParseError, match="File not found"):
            parse_terraform_json(tmp_path / "nonexistent.json")

    def test_invalid_json(self, tmp_path: Path):
        bad_file = tmp_path / "bad.json"
        bad_file.write_text("not json")
        with pytest.raises(ParseError, match="Invalid JSON"):
            parse_terraform_json(bad_file)

    def test_unrecognized_format(self, tmp_path: Path):
        unknown = tmp_path / "unknown.json"
        unknown.write_text('{"something": "else"}')
        with pytest.raises(ParseError, match="Unrecognized"):
            parse_terraform_json(unknown)
