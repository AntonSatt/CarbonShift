"""Tests for the AWS cloud scanner."""

from unittest.mock import MagicMock, patch

import pytest

from carbonshift.core.models import CloudProvider, ResourceType
from carbonshift.scanners.aws_scanner import AWSScanner, _get_tag


class TestAWSScanner:
    def test_get_tag_found(self):
        resource = {"Tags": [{"Key": "Name", "Value": "web-server"}]}
        assert _get_tag(resource, "Name") == "web-server"

    def test_get_tag_not_found(self):
        resource = {"Tags": [{"Key": "Env", "Value": "prod"}]}
        assert _get_tag(resource, "Name") == ""

    def test_get_tag_no_tags(self):
        assert _get_tag({}, "Name") == ""

    def test_discover_ec2_instances(self):
        scanner = AWSScanner.__new__(AWSScanner)
        scanner.region = "us-east-1"
        scanner._boto3 = MagicMock()

        mock_session = MagicMock()
        scanner._boto3.Session.return_value = mock_session

        mock_ec2 = MagicMock()
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "Reservations": [
                    {
                        "Instances": [
                            {
                                "InstanceId": "i-123",
                                "InstanceType": "t3.micro",
                                "Tags": [{"Key": "Name", "Value": "web-server"}],
                            }
                        ]
                    }
                ]
            }
        ]
        mock_ec2.get_paginator.return_value = mock_paginator
        mock_session.client.return_value = mock_ec2

        resources = scanner._discover_ec2(mock_session)
        assert len(resources) == 1
        assert resources[0].name == "web-server"
        assert resources[0].provider == CloudProvider.AWS
        assert resources[0].resource_type == ResourceType.COMPUTE
        assert resources[0].instance_type == "t3.micro"

    def test_discover_ec2_handles_errors(self):
        scanner = AWSScanner.__new__(AWSScanner)
        scanner.region = "us-east-1"
        scanner._boto3 = MagicMock()

        mock_session = MagicMock()
        mock_ec2 = MagicMock()
        mock_ec2.get_paginator.side_effect = Exception("API error")
        mock_session.client.return_value = mock_ec2

        resources = scanner._discover_ec2(mock_session)
        assert resources == []

    def test_discover_s3_buckets(self):
        scanner = AWSScanner.__new__(AWSScanner)
        scanner.region = "us-east-1"
        scanner._boto3 = MagicMock()

        mock_session = MagicMock()
        mock_s3 = MagicMock()
        mock_s3.list_buckets.return_value = {
            "Buckets": [{"Name": "my-bucket"}, {"Name": "other-bucket"}]
        }
        mock_session.client.return_value = mock_s3

        resources = scanner._discover_s3(mock_session)
        assert len(resources) == 2
        assert resources[0].name == "my-bucket"
        assert resources[0].resource_type == ResourceType.STORAGE

    def test_discover_lambda(self):
        scanner = AWSScanner.__new__(AWSScanner)
        scanner.region = "us-east-1"
        scanner._boto3 = MagicMock()

        mock_session = MagicMock()
        mock_lambda = MagicMock()
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "Functions": [
                    {"FunctionName": "my-func", "MemorySize": 256}
                ]
            }
        ]
        mock_lambda.get_paginator.return_value = mock_paginator
        mock_session.client.return_value = mock_lambda

        resources = scanner._discover_lambda(mock_session)
        assert len(resources) == 1
        assert resources[0].name == "my-func"
        assert resources[0].resource_type == ResourceType.SERVERLESS
        assert resources[0].lambda_memory_mb == 256.0

    def test_is_configured_success(self):
        scanner = AWSScanner.__new__(AWSScanner)
        scanner.region = "us-east-1"
        scanner._boto3 = MagicMock()

        mock_session = MagicMock()
        mock_sts = MagicMock()
        mock_sts.get_caller_identity.return_value = {"Account": "123456789"}
        mock_session.client.return_value = mock_sts
        scanner._boto3.Session.return_value = mock_session

        assert scanner.is_configured()

    def test_is_configured_failure(self):
        scanner = AWSScanner.__new__(AWSScanner)
        scanner.region = "us-east-1"
        scanner._boto3 = MagicMock()

        mock_session = MagicMock()
        mock_sts = MagicMock()
        mock_sts.get_caller_identity.side_effect = Exception("no creds")
        mock_session.client.return_value = mock_sts
        scanner._boto3.Session.return_value = mock_session

        assert not scanner.is_configured()
