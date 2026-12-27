"""Tests for the Terraform parser."""

import re
from pathlib import Path

import pytest

from carbonshift.core.models import CloudProvider, ResourceType
from carbonshift.exceptions import ParseError
from carbonshift.parsers.terraform import (
    PLAN_FIELDS,
    parse_terraform_data,
    parse_terraform_json,
)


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


class TestParseGcpShowJson:
    def test_parses_gcp_resources(self, sample_gcp_terraform_json: Path):
        resources = parse_terraform_json(sample_gcp_terraform_json)
        assert len(resources) == 3
        for r in resources:
            assert r.provider == CloudProvider.GCP

    def test_extracts_gcp_region(self, sample_gcp_terraform_json: Path):
        resources = parse_terraform_json(sample_gcp_terraform_json)
        for r in resources:
            assert r.region == "us-central1"


class TestParseAzureShowJson:
    def test_parses_azure_resources(self, sample_azure_terraform_json: Path):
        resources = parse_terraform_json(sample_azure_terraform_json)
        assert len(resources) == 2
        for r in resources:
            assert r.provider == CloudProvider.AZURE

    def test_extracts_azure_region(self, sample_azure_terraform_json: Path):
        resources = parse_terraform_json(sample_azure_terraform_json)
        for r in resources:
            assert r.region == "eastus"


class TestParseMixedProviders:
    def test_parses_mixed_resources(self, sample_mixed_terraform_json: Path):
        resources = parse_terraform_json(sample_mixed_terraform_json)
        assert len(resources) == 3

        providers = {r.provider for r in resources}
        assert CloudProvider.AWS in providers
        assert CloudProvider.GCP in providers
        assert CloudProvider.AZURE in providers

    def test_correct_regions_per_provider(self, sample_mixed_terraform_json: Path):
        resources = parse_terraform_json(sample_mixed_terraform_json)
        aws_res = [r for r in resources if r.provider == CloudProvider.AWS]
        gcp_res = [r for r in resources if r.provider == CloudProvider.GCP]
        azure_res = [r for r in resources if r.provider == CloudProvider.AZURE]

        assert aws_res[0].region == "us-east-1"
        assert gcp_res[0].region == "us-central1"
        assert azure_res[0].region == "eastus"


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


class TestRealPlans:
    """Plans as Terraform writes them, with nulls, variables and data sources."""

    PLAN = {
        "format_version": "1.2",
        "variables": {"region": {"value": "eu-north-1"}},
        "planned_values": {
            "root_module": {
                "resources": [
                    {
                        "address": "aws_instance.web",
                        "mode": "managed",
                        "type": "aws_instance",
                        "values": {
                            "instance_type": "m5.large",
                            "tags": None,
                            "availability_zone": None,
                            "root_block_device": [{"volume_size": None}],
                        },
                    },
                    {
                        "address": "data.aws_instance.old",
                        "mode": "data",
                        "type": "aws_instance",
                        "values": {"instance_type": "m5.large"},
                    },
                ]
            }
        },
        "configuration": {
            "provider_config": {"aws": {"expressions": {"region": {"references": ["var.region"]}}}}
        },
    }

    def test_nulls_variables_and_data_sources(self):
        [web] = parse_terraform_data(self.PLAN)
        assert web.region == "eu-north-1"
        assert web.instance_type == "m5.large"

    def test_other_json_is_refused(self):
        for data in ([], {}, "text", None):
            with pytest.raises(ParseError):
                parse_terraform_data(data)


def test_plan_fields_cover_everything_the_providers_read():
    """A field that is missing here would be stripped by the web app without notice."""
    names = {
        "bucket", "cluster", "cluster_id", "comment", "container", "display_name", "function_name",
        "id", "identifier", "name", "Name", "node_group_name", "service_name", "tags",
    }  # fmt: skip
    providers = Path(__file__).parents[2] / "src/carbonshift/core/providers"
    read = set()
    for file in providers.glob("*.py"):
        read |= set(re.findall(r'\.get\(\s*"([a-zA-Z]\w*)"', file.read_text()))
    assert read - names <= set(PLAN_FIELDS)
    assert not names & set(PLAN_FIELDS)
