import builtins
import sys
from unittest.mock import MagicMock, patch

import pytest

from cloudgate.creds.temp_s3_creds import load_temp_s3_creds


@pytest.fixture(autouse=True)
def common_mocks():
    with (
        patch.object(builtins, "input", side_effect=["s3", "1", "1"]),
        patch("subprocess.check_output", return_value="mocked-output".encode("utf-8")),
        patch("subprocess.run", return_value=MagicMock(returncode=0)),
        patch("time.sleep", return_value=None),
    ):
        yield


@pytest.fixture
def mock_boto3_clients():
    mock_iam_client = MagicMock()
    mock_sts_client = MagicMock()
    mock_s3_client = MagicMock()

    mock_sts_client.assume_role.return_value = {
        "Credentials": {
            "AccessKeyId": "MOCKED_ACCESS_KEY",
            "SecretAccessKey": "MOCKED_SECRET_KEY",
            "SessionToken": "MOCKED_SESSION_TOKEN",
            "Expiration": "2030-01-01T00:00:00Z",
        }
    }

    mock_s3_client.list_buckets.return_value = {
        "Buckets": [
            {"Name": "my-mocked-s3-bucket-1", "CreationDate": "2023-01-01T00:00:00Z"},
            {"Name": "my-mocked-s3-bucket-2", "CreationDate": "2023-01-02T00:00:00Z"},
        ]
    }

    def _boto3_client_side_effect(service_name, *args, **kwargs):
        if service_name == "iam":
            return mock_iam_client
        elif service_name == "sts":
            return mock_sts_client
        elif service_name == "s3":
            return mock_s3_client
        else:
            raise ValueError(f"UNMOCKED BOTO3 SERVICE: {service_name}")

    with patch(
        "cloudgate.creds.temp_s3_creds.boto3.client",
        side_effect=_boto3_client_side_effect,
    ) as mock_client:
        yield mock_client, mock_iam_client, mock_sts_client, mock_s3_client


def test_load_temp_s3_creds_success(mock_boto3_clients):
    mock_client, mock_iam_client, mock_sts_client, mock_s3_client = mock_boto3_clients

    mock_iam_client.list_roles.return_value = {
        "Roles": [
            {
                "RoleName": "s3-access-role",
                "Arn": "arn:aws:iam::123456789012:role/s3-access-role",
            },
            {
                "RoleName": "other-role",
                "Arn": "arn:aws:iam::123456789012:role/other-role",
            },
        ]
    }

    args = ["dummy-arg"]
    load_temp_s3_creds(args)

    mock_client.assert_any_call("iam")
    mock_client.assert_any_call("sts")
    mock_client.assert_any_call("s3")
    mock_iam_client.list_roles.assert_called_once()
    mock_sts_client.assume_role.assert_called_once()
    mock_s3_client.list_buckets.assert_called_once()


def test_load_temp_s3_creds_exits_on_no_roles(mock_boto3_clients):
    _, mock_iam_client, _, _ = mock_boto3_clients

    mock_iam_client.list_roles.return_value = {"Roles": []}

    with pytest.raises(SystemExit):
        load_temp_s3_creds(["dummy-arg"])

    mock_iam_client.list_roles.assert_called_once()


def test_load_temp_s3_creds_exits_on_no_matching_roles(mock_boto3_clients):
    _, mock_iam_client, _, _ = mock_boto3_clients

    mock_iam_client.list_roles.return_value = {
        "Roles": [
            {
                "RoleName": "not-a-match",
                "Arn": "arn:aws:iam::123456789012:role/not-a-match",
            }
        ]
    }

    with pytest.raises(SystemExit):
        load_temp_s3_creds(["dummy-arg"])

    mock_iam_client.list_roles.assert_called_once()
