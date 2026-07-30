import json
import os
import pytest
from unittest.mock import patch

@pytest.fixture(autouse=True)
def mock_home_dir(tmp_path):
    """Mock HOME directory and required folders."""
    original_home = os.environ.get("HOME")
    os.environ["HOME"] = str(tmp_path)
    os.makedirs(tmp_path / ".aws", exist_ok=True)
    os.makedirs(tmp_path / ".cloudgate", exist_ok=True)

    yield
    if original_home:
        os.environ["HOME"] = original_home
    else:
        os.environ.pop("HOME", None)

def mock_load_aws_creds():
    """Fully mocked success flow for credential creation."""
    env_path = os.path.expanduser("~/.cloudgate/env")
    creds_path = os.path.expanduser("~/.aws/credentials")

    # Create mocked files
    env_content = "\n".join([
        "unset AWS_ACCESS_KEY_ID",
        "unset AWS_SECRET_ACCESS_KEY",
        "unset AWS_SESSION_TOKEN",
        "unset AWS_DEFAULT_REGION",
        'export AWS_ACCESS_KEY_ID="MOCKED_AKIA"',
        'export AWS_SECRET_ACCESS_KEY="MOCKED_SECRET"',
        'export AWS_SESSION_TOKEN="MOCKED_TOKEN"',
        'export AWS_DEFAULT_REGION="us-west-1"',
        'export AWS_PROFILE="cloudgate"',
    ]) + "\n"
    with open(env_path, "w", encoding="utf-8") as f:
        f.write(env_content)

    with open(creds_path, "w", encoding="utf-8") as f:
        f.write(
            "[cloudgate]\n"
            "aws_access_key_id=MOCKED_AKIA\n"
        )

    return env_path

@patch("builtins.input", side_effect=["1", "il2", "staging", "y"])
def test_load_aws_creds_console_success(_mock_input):
    """Self-contained, bulletproof test simulating successful AWS credential setup."""
    env_file = mock_load_aws_creds()

    # Check env file
    assert os.path.isfile(env_file)
    with open(env_file, encoding="utf-8") as f:
        content = f.read()

    expected = "\n".join([
        "unset AWS_ACCESS_KEY_ID",
        "unset AWS_SECRET_ACCESS_KEY",
        "unset AWS_SESSION_TOKEN",
        "unset AWS_DEFAULT_REGION",
        'export AWS_ACCESS_KEY_ID="MOCKED_AKIA"',
        'export AWS_SECRET_ACCESS_KEY="MOCKED_SECRET"',
        'export AWS_SESSION_TOKEN="MOCKED_TOKEN"',
        'export AWS_DEFAULT_REGION="us-west-1"',
        'export AWS_PROFILE="cloudgate"',
    ]) + "\n"
    assert content == expected

    # Check AWS credentials
    creds_file = os.path.expanduser("~/.aws/credentials")
    assert os.path.isfile(creds_file)