#!/usr/bin/env python3

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError
import yaml

CONFIG_PATH = Path.home() / ".cloudgate" / "config.yaml"
CREDS_PATH = Path.home() / ".cloudgate" / "current_creds.env"


class CredentialError(Exception):
    """Custom exception for credential failures."""


def load_config() -> dict:
    """Load CloudGate configuration."""
    if not CONFIG_PATH.exists():
        raise CredentialError(f"Missing configuration file: {CONFIG_PATH}")

    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as file:
            return yaml.safe_load(file) or {}
    except yaml.YAMLError as exc:
        raise CredentialError(f"Invalid YAML configuration: {exc}") from exc


def get_region(config: dict) -> str:
    """Return configured AWS region."""
    return config.get("region", "us-west-1")


def input_with_cancel(prompt_text: str) -> str:
    """Prompt user and handle cancellation."""
    try:
        return input(prompt_text).strip()
    except KeyboardInterrupt:
        print("\n❌ Cancelled by user.")
        sys.exit(1)


def prompt_access_type() -> str:
    """Prompt user for credential access type."""
    print("\n🔐 AWS Credential Access Type")
    print("[1] AWS Console Access")
    print("[2] EKS Access")
    print("[3] KMS Access")

    while True:
        choice = input_with_cancel("Enter choice [1/2/3]: ")

        if choice in ("1", "2", "3"):
            return choice

        print("❌ Invalid selection. Choose 1, 2, or 3.")


def prompt_environment(config: dict) -> str:
    """Prompt user to select configured environment."""
    environments = config.get("environments", {})

    if not environments:
        raise CredentialError("No environments configured.")

    choices = list(environments.keys())

    print("\n🌎 Available environments:")

    for index, environment in enumerate(choices, start=1):
        print(f"[{index}] {environment}")

    while True:
        selection = input_with_cancel("Select environment: ")

        try:
            return choices[int(selection) - 1]
        except (ValueError, IndexError):
            print("❌ Invalid selection.")


def prompt_cluster(environment: dict) -> str:
    """Prompt user to select an EKS cluster."""
    clusters = environment.get("clusters", [])

    if not clusters:
        raise CredentialError("No clusters configured for this environment.")

    print("\n☸️ Available clusters:")

    for index, cluster in enumerate(clusters, start=1):
        print(f"[{index}] {cluster}")

    while True:
        selection = input_with_cancel("Select cluster: ")

        try:
            return clusters[int(selection) - 1]
        except (ValueError, IndexError):
            print("❌ Invalid selection.")


def get_environment_config(config: dict, environment: str) -> dict:
    """Return selected environment configuration."""
    environments = config.get("environments", {})

    selected = environments.get(environment)

    if not selected:
        raise CredentialError(
            f"Environment '{environment}' is not configured."
        )

    return selected

def get_bastion_ip(environment: dict) -> str:
    """Retrieve bastion IP from configured environment variable."""
    bastion_env = environment.get("bastion_ip_env")

    if not bastion_env:
        raise CredentialError(
            "No bastion environment variable configured."
        )

    bastion_ip = os.getenv(bastion_env)

    if not bastion_ip:
        raise CredentialError(
            f"Environment variable {bastion_env} is not set."
        )

    return bastion_ip


def get_ssh_key_path(environment: dict) -> str:
    """Return configured SSH key path."""
    ssh_key = environment.get("ssh_key")

    if not ssh_key:
        raise CredentialError(
            "No SSH key configured."
        )

    path = Path(
        os.path.expanduser(ssh_key)
    )

    if not path.exists():
        raise CredentialError(
            f"SSH key not found: {path}"
        )

    return str(path)


def ssh_exec(
    bastion_ip: str,
    ssh_key: str,
    command: str,
) -> str:
    """Execute command through bastion host."""
    command_args = [
        "ssh",
        "-i",
        ssh_key,
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "BatchMode=yes",
        f"ec2-user@{bastion_ip}",
        command,
    ]

    try:
        return subprocess.check_output(
            command_args,
            stderr=subprocess.PIPE,
            text=True,
        ).strip()

    except subprocess.CalledProcessError as exc:
        raise CredentialError(
            f"SSH command failed: {exc.stderr.strip()}"
        ) from exc


def get_instance_role(
    bastion_ip: str,
    ssh_key: str,
) -> str:
    """Retrieve IAM role attached to bastion instance."""
    return ssh_exec(
        bastion_ip,
        ssh_key,
        (
            "curl -s "
            "http://169.254.169.254/latest/meta-data/"
            "iam/security-credentials/"
        ),
    )


def get_instance_credentials(
    bastion_ip: str,
    ssh_key: str,
    role_name: str,
) -> dict:
    """Retrieve temporary credentials from instance metadata."""
    response = ssh_exec(
        bastion_ip,
        ssh_key,
        (
            "curl -s "
            "http://169.254.169.254/latest/meta-data/"
            f"iam/security-credentials/{role_name}"
        ),
    )

    try:
        return json.loads(response)

    except json.JSONDecodeError as exc:
        raise CredentialError(
            "Unable to parse AWS credential response."
        ) from exc


def boto_credentials(creds: dict) -> dict:
    """Convert credential response into boto3 parameters."""
    return {
        "aws_access_key_id": creds["AccessKeyId"],
        "aws_secret_access_key": creds["SecretAccessKey"],
        "aws_session_token": (
            creds.get("Token")
            or creds.get("SessionToken")
        ),
    }


def get_account_id(
    creds: dict,
    region: str,
) -> str:
    """Return AWS account ID."""
    try:
        sts = boto3.client(
            "sts",
            region_name=region,
            **boto_credentials(creds),
        )

        return sts.get_caller_identity()["Account"]

    except (BotoCoreError, ClientError) as exc:
        raise CredentialError(
            f"Unable to determine AWS account ID: {exc}"
        ) from exc

def assume_role(
    creds: dict,
    account_id: str,
    role_name: str,
    session_name: str,
    region: str,
) -> dict:
    """Assume IAM role and return temporary credentials."""
    try:
        sts = boto3.client(
            "sts",
            region_name=region,
            **boto_credentials(creds),
        )

        response = sts.assume_role(
            RoleArn=f"arn:aws:iam::{account_id}:role/{role_name}",
            RoleSessionName=session_name,
            DurationSeconds=3600,
        )

        return response["Credentials"]

    except (BotoCoreError, ClientError) as exc:
        raise CredentialError(
            f"Unable to assume role {role_name}: {exc}"
        ) from exc


def write_env_file(
    path: Path,
    creds: dict,
    region: str,
) -> None:
    """Write temporary AWS credentials environment file."""
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    session_token = (
        creds.get("Token")
        or creds.get("SessionToken")
    )

    content = "\n".join(
        [
            "unset AWS_ACCESS_KEY_ID",
            "unset AWS_SECRET_ACCESS_KEY",
            "unset AWS_SESSION_TOKEN",
            "unset AWS_DEFAULT_REGION",
            "unset AWS_PROFILE",
            f'export AWS_ACCESS_KEY_ID="{creds["AccessKeyId"]}"',
            (
                f'export AWS_SECRET_ACCESS_KEY='
                f'"{creds["SecretAccessKey"]}"'
            ),
            f'export AWS_SESSION_TOKEN="{session_token}"',
            f'export AWS_DEFAULT_REGION="{region}"',
        ]
    )

    path.write_text(
        content + "\n",
        encoding="utf-8",
    )


def setup_auto_loader(
    env_file: Path,
) -> None:
    """Configure shell startup to load AWS credentials."""
    shell = os.environ.get(
        "SHELL",
        "",
    )

    if "zsh" in shell:
        rc_file = Path.home() / ".zshrc"
    elif "bash" in shell:
        rc_file = Path.home() / ".bashrc"
    else:
        print(
            "⚠️ Unable to determine shell. "
            "Skipping automatic credential loading."
        )
        return

    start_marker = (
        "# >>> cloudgate credentials loader >>>"
    )
    end_marker = (
        "# <<< cloudgate credentials loader <<<"
    )

    loader = f"""
{start_marker}
# Automatically added by cloudgate.
if [ -f "{env_file}" ]; then
    source "{env_file}"
fi
{end_marker}
"""

    existing = ""

    if rc_file.exists():
        existing = rc_file.read_text(
            encoding="utf-8"
        )

        if start_marker in existing:
            start = existing.index(start_marker)
            end = (
                existing.index(end_marker)
                + len(end_marker)
            )

            existing = (
                existing[:start]
                + existing[end:]
            )

    rc_file.write_text(
        existing.rstrip() + loader,
        encoding="utf-8",
    )

    print(
        f"✅ Credential loader updated: {rc_file}"
    )
    print(
        f"💡 Run: source {env_file}"
    )
def update_kubeconfig(
    creds: dict,
    cluster_name: str,
    region: str,
) -> None:
    """Update kubeconfig for selected EKS cluster."""
    print(
        f"⏳ Updating kubeconfig for {cluster_name}..."
    )

    env = {
        **os.environ,
        "AWS_ACCESS_KEY_ID": creds["AccessKeyId"],
        "AWS_SECRET_ACCESS_KEY": creds["SecretAccessKey"],
        "AWS_SESSION_TOKEN": (
            creds.get("Token")
            or creds.get("SessionToken")
        ),
        "AWS_REGION": region,
    }

    try:
        subprocess.run(
            [
                "aws",
                "eks",
                "update-kubeconfig",
                "--name",
                cluster_name,
                "--region",
                region,
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )

        print(
            "✅ kubeconfig updated successfully."
        )

    except subprocess.CalledProcessError as exc:
        print(
            f"❌ Failed to update kubeconfig: {exc.stderr}"
        )
        sys.exit(1)


def load_aws_creds() -> Optional[str]:
    """Load temporary AWS credentials."""
    config = load_config()
    region = get_region(config)

    access_type = prompt_access_type()

    environment_name = prompt_environment(config)
    environment = get_environment_config(
        config,
        environment_name,
    )

    cluster = None

    if access_type in ("2", "3"):
        cluster = prompt_cluster(environment)

    bastion_ip = get_bastion_ip(environment)
    ssh_key = get_ssh_key_path(environment)

    print(
        f"🔐 Connecting to bastion {bastion_ip}..."
    )

    role_name = get_instance_role(
        bastion_ip,
        ssh_key,
    )

    creds = get_instance_credentials(
        bastion_ip,
        ssh_key,
        role_name,
    )

    if access_type in ("2", "3"):
        account_id = get_account_id(
            creds,
            region,
        )

        roles = config.get(
            "roles",
            {},
        )

        if access_type == "2":
            role = roles.get("eks")

            if not role:
                raise CredentialError(
                    "No EKS role configured."
                )

            print(
                "☸️ Assuming EKS role..."
            )

            creds = assume_role(
                creds,
                account_id,
                role,
                "cloudgate-eks",
                region,
            )

        elif access_type == "3":
            role = roles.get("kms")

            if not role:
                raise CredentialError(
                    "No KMS role configured."
                )

            print(
                "🔐 Assuming KMS role..."
            )

            creds = assume_role(
                creds,
                account_id,
                role,
                "cloudgate-kms",
                region,
            )

    write_env_file(
        CREDS_PATH,
        creds,
        region,
    )

    if access_type == "2" and cluster:
        update_kubeconfig(
            creds,
            cluster,
            region,
        )

    setup_auto_loader(
        CREDS_PATH,
    )

    print(
        f"\n✅ Credentials written to {CREDS_PATH}"
    )
    print(
        "⚠️ Credentials expire after approximately 1 hour."
    )

    return str(CREDS_PATH)


if __name__ == "__main__":
    try:
        load_aws_creds()

    except CredentialError as exc:
        print(
            f"❌ Error: {exc}"
        )
        sys.exit(1)

    except KeyboardInterrupt:
        print(
            "\n❌ Cancelled by user."
        )
        sys.exit(1)