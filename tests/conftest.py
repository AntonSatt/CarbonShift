"""Shared test fixtures."""

import json
from pathlib import Path

import pytest

# Sample terraform show -json output with an EC2 instance and S3 bucket
SAMPLE_TERRAFORM_SHOW_JSON = {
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
                        "availability_zone": "eu-central-1a",
                        "tags": {"Name": "web-server"},
                        "root_block_device": [{"volume_size": 50}],
                    },
                },
                {
                    "address": "aws_instance.worker",
                    "type": "aws_instance",
                    "values": {
                        "instance_type": "c5.2xlarge",
                        "availability_zone": "eu-central-1b",
                        "tags": {"Name": "worker"},
                        "root_block_device": [{"volume_size": 100}],
                    },
                },
                {
                    "address": "aws_db_instance.main",
                    "type": "aws_db_instance",
                    "values": {
                        "instance_class": "db.r5.large",
                        "identifier": "main-db",
                        "allocated_storage": 200,
                        "storage_type": "gp2",
                        "availability_zone": "eu-central-1a",
                    },
                },
                {
                    "address": "aws_s3_bucket.assets",
                    "type": "aws_s3_bucket",
                    "values": {
                        "bucket": "my-assets-bucket",
                        "region": "eu-central-1",
                    },
                },
                {
                    "address": "aws_ebs_volume.data",
                    "type": "aws_ebs_volume",
                    "values": {
                        "type": "gp3",
                        "size": 500,
                        "availability_zone": "eu-central-1a",
                        "tags": {"Name": "data-volume"},
                    },
                },
                {
                    "address": "aws_dynamodb_table.sessions",
                    "type": "aws_dynamodb_table",
                    "values": {
                        "name": "sessions",
                        "billing_mode": "PAY_PER_REQUEST",
                    },
                },
                {
                    "address": "aws_elasticache_cluster.cache",
                    "type": "aws_elasticache_cluster",
                    "values": {
                        "cluster_id": "app-cache",
                        "node_type": "cache.r5.large",
                        "num_cache_nodes": 2,
                        "availability_zone": "eu-central-1a",
                    },
                },
                {
                    "address": "aws_ecs_service.api",
                    "type": "aws_ecs_service",
                    "values": {
                        "name": "api",
                        "launch_type": "FARGATE",
                        "desired_count": 2,
                        "_task_cpu": 512,
                        "_task_memory": 1024,
                    },
                },
                {
                    "address": "aws_cloudfront_distribution.cdn",
                    "type": "aws_cloudfront_distribution",
                    "values": {
                        "comment": "main-cdn",
                        "_estimated_monthly_gb": 8000,
                    },
                },
            ]
        }
    },
    "configuration": {
        "provider_config": {"aws": {"expressions": {"region": {"constant_value": "eu-central-1"}}}}
    },
}

# Sample .tfstate file
SAMPLE_TFSTATE = {
    "version": 4,
    "terraform_version": "1.5.0",
    "resources": [
        {
            "mode": "managed",
            "type": "aws_instance",
            "name": "web",
            "instances": [
                {
                    "attributes": {
                        "instance_type": "t3.medium",
                        "availability_zone": "us-east-1a",
                        "tags": {"Name": "web-server"},
                        "root_block_device": [{"volume_size": 20}],
                    }
                }
            ],
        }
    ],
}


# Sample GCP terraform show -json output
SAMPLE_GCP_TERRAFORM_JSON = {
    "format_version": "1.0",
    "terraform_version": "1.5.0",
    "values": {
        "root_module": {
            "resources": [
                {
                    "address": "google_compute_instance.web",
                    "type": "google_compute_instance",
                    "values": {
                        "name": "web-server",
                        "machine_type": "n2-standard-4",
                        "zone": "us-central1-a",
                        "boot_disk": [{"initialize_params": {"size": 50}}],
                    },
                },
                {
                    "address": "google_sql_database_instance.main",
                    "type": "google_sql_database_instance",
                    "values": {
                        "name": "main-db",
                        "region": "us-central1",
                        "settings": [{"tier": "db-custom-2-8192", "disk_size": 100}],
                    },
                },
                {
                    "address": "google_storage_bucket.assets",
                    "type": "google_storage_bucket",
                    "values": {
                        "name": "my-assets",
                        "location": "us-central1",
                    },
                },
            ]
        }
    },
    "configuration": {
        "provider_config": {
            "google": {"expressions": {"region": {"constant_value": "us-central1"}}}
        }
    },
}

# Sample Azure terraform show -json output
SAMPLE_AZURE_TERRAFORM_JSON = {
    "format_version": "1.0",
    "terraform_version": "1.5.0",
    "values": {
        "root_module": {
            "resources": [
                {
                    "address": "azurerm_linux_virtual_machine.web",
                    "type": "azurerm_linux_virtual_machine",
                    "values": {
                        "name": "web-vm",
                        "size": "Standard_D4s_v5",
                        "location": "eastus",
                        "os_disk": [{"disk_size_gb": 64}],
                    },
                },
                {
                    "address": "azurerm_storage_account.data",
                    "type": "azurerm_storage_account",
                    "values": {
                        "name": "mydata",
                        "location": "eastus",
                    },
                },
            ]
        }
    },
    "configuration": {"provider_config": {"azurerm": {"expressions": {}}}},
}

# Sample mixed-provider terraform show -json output
SAMPLE_MIXED_TERRAFORM_JSON = {
    "format_version": "1.0",
    "terraform_version": "1.5.0",
    "values": {
        "root_module": {
            "resources": [
                {
                    "address": "aws_instance.web",
                    "type": "aws_instance",
                    "values": {
                        "instance_type": "t3.medium",
                        "availability_zone": "us-east-1a",
                        "tags": {"Name": "aws-web"},
                        "root_block_device": [{"volume_size": 20}],
                    },
                },
                {
                    "address": "google_compute_instance.api",
                    "type": "google_compute_instance",
                    "values": {
                        "name": "gcp-api",
                        "machine_type": "e2-standard-2",
                        "zone": "us-central1-a",
                    },
                },
                {
                    "address": "azurerm_linux_virtual_machine.worker",
                    "type": "azurerm_linux_virtual_machine",
                    "values": {
                        "name": "azure-worker",
                        "size": "Standard_B2s",
                        "location": "eastus",
                    },
                },
            ]
        }
    },
    "configuration": {
        "provider_config": {
            "aws": {"expressions": {"region": {"constant_value": "us-east-1"}}},
            "google": {"expressions": {"region": {"constant_value": "us-central1"}}},
            "azurerm": {"expressions": {}},
        }
    },
}


@pytest.fixture
def sample_terraform_json(tmp_path: Path) -> Path:
    """Write sample terraform show JSON to a temp file."""
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(SAMPLE_TERRAFORM_SHOW_JSON))
    return path


@pytest.fixture
def sample_tfstate(tmp_path: Path) -> Path:
    """Write sample .tfstate to a temp file."""
    path = tmp_path / "terraform.tfstate"
    path.write_text(json.dumps(SAMPLE_TFSTATE))
    return path


@pytest.fixture
def sample_gcp_terraform_json(tmp_path: Path) -> Path:
    """Write sample GCP terraform show JSON to a temp file."""
    path = tmp_path / "gcp_plan.json"
    path.write_text(json.dumps(SAMPLE_GCP_TERRAFORM_JSON))
    return path


@pytest.fixture
def sample_azure_terraform_json(tmp_path: Path) -> Path:
    """Write sample Azure terraform show JSON to a temp file."""
    path = tmp_path / "azure_plan.json"
    path.write_text(json.dumps(SAMPLE_AZURE_TERRAFORM_JSON))
    return path


@pytest.fixture
def sample_mixed_terraform_json(tmp_path: Path) -> Path:
    """Write sample mixed-provider terraform show JSON to a temp file."""
    path = tmp_path / "mixed_plan.json"
    path.write_text(json.dumps(SAMPLE_MIXED_TERRAFORM_JSON))
    return path
