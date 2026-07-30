import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError


def prompt_for_role(filter_keyword: str = "s3") -> str:
    iam = boto3.client("iam")
    print(f"🔍 Searching IAM roles with keyword: '{filter_keyword}'...")

    try:
        response = iam.list_roles(MaxItems=1000)
    except (BotoCoreError, ClientError) as error:
        print(f"⚠️ Unable to list IAM roles: {error}")
        prompt_text = (
            "⬇️ Unable to list roles. Please paste the full IAM role ARN manually:\n"
            "🔐 Enter IAM Role ARN: "
        )
        role_arn = input(prompt_text).strip()

        if not role_arn:
            print("❌ No role ARN provided. Exiting.")
            sys.exit(1)

        return role_arn

    matching_roles = [
        role
        for role in response.get("Roles", [])
        if filter_keyword.lower() in role["RoleName"].lower()
    ]

    if not matching_roles:
        print(f"❌ No roles found matching keyword: {filter_keyword}")
        sys.exit(1)

    print("\nSelect a role:")

    for idx, role in enumerate(matching_roles, start=1):
        print(f"[{idx}] {role['RoleName']}")

    while True:
        choice = input(
            f"\nEnter choice [1-{len(matching_roles)}]: "
        ).strip()

        if choice.isdigit() and 1 <= int(choice) <= len(matching_roles):
            selected = matching_roles[int(choice) - 1]
            print(f"✅ Selected role: {selected['RoleName']}")
            return selected["Arn"]

        print("⚠️ Invalid choice, try again.")


def prompt_for_s3_bucket() -> str:
    s3 = boto3.client("s3")
    print("📦 Retrieving accessible S3 buckets using current credentials...")

    try:
        response = s3.list_buckets()
    except (BotoCoreError, ClientError) as error:
        print(f"⚠️ Failed to list S3 buckets: {error}")

        bucket = input(
            "⬇️ Unable to list buckets. Please manually enter the bucket name:\n"
            "📦 Enter S3 bucket name: "
        ).strip()

        if not bucket:
            print("❌ No bucket name provided. Exiting.")
            sys.exit(1)

        return bucket

    buckets = response.get("Buckets", [])

    if not buckets:
        print("❌ No accessible S3 buckets found.")
        sys.exit(1)

    print("\nAccessible S3 buckets:")

    for idx, bucket in enumerate(buckets, start=1):
        print(f"[{idx}] {bucket['Name']}")

    while True:
        choice = input(
            f"\nEnter choice [1-{len(buckets)}]: "
        ).strip()

        if choice.isdigit() and 1 <= int(choice) <= len(buckets):
            selected_bucket = buckets[int(choice) - 1]["Name"]
            print(f"✅ Selected bucket: {selected_bucket}")
            return selected_bucket

        print("⚠️ Invalid choice, try again.")


def inspect_role_policy(role_arn: str) -> None:
    iam = boto3.client("iam")
    role_name = role_arn.split("/")[-1]

    print(f"\n🔍 Inspecting attached policies for role: {role_name}")

    try:
        attached_policies = iam.list_attached_role_policies(
            RoleName=role_name
        ).get("AttachedPolicies", [])

        if not attached_policies:
            print("⚠️ No attached policies found.")
            return

        for policy in attached_policies:
            policy_name = policy["PolicyName"]
            policy_arn = policy["PolicyArn"]

            print(f"\n📄 {policy_name} (ARN: {policy_arn})")

            version = iam.get_policy(
                PolicyArn=policy_arn
            )["Policy"]["DefaultVersionId"]

            document = iam.get_policy_version(
                PolicyArn=policy_arn,
                VersionId=version,
            )["PolicyVersion"]["Document"]

            print(json.dumps(document, indent=2))

    except (BotoCoreError, ClientError) as error:
        print(f"❌ Failed to fetch policy details: {error}")


def assume_role(
    role_arn: str,
    session_name: str = "cloudgate-s3",
) -> dict:
    print(f"🎟️ Assuming IAM role: {role_arn}")

    sts = boto3.client("sts")

    try:
        assumed = sts.assume_role(
            RoleArn=role_arn,
            RoleSessionName=session_name,
            DurationSeconds=3600,
        )

        return assumed["Credentials"]

    except (BotoCoreError, ClientError) as error:
        print(f"❌ Failed to assume role: {error}")
        sys.exit(1)


def generate_temp_s3_script(
    temp_creds: dict,
    bucket_name: str,
    profile_name: str = "cloudgate-s3",
) -> None:
    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%SZ"
    )

    filename = f"{profile_name}-{timestamp}.sh"

    temp_creds_dir = Path.home() / ".cloudgate" / "temp_creds"
    temp_creds_dir.mkdir(parents=True, exist_ok=True)

    script_path = temp_creds_dir / filename

    print(f"🛠️ Creating credential script at: {script_path}")

    with open(script_path, "w", encoding="utf-8") as file:
        file.write(
            f"""#!/bin/bash
# Temporary AWS credentials for S3 access

export S3_BUCKET_NAME="{bucket_name}"
export AWS_PROFILE="{profile_name}"
export AWS_ACCESS_KEY_ID="{temp_creds['AccessKeyId']}"
export AWS_SECRET_ACCESS_KEY="{temp_creds['SecretAccessKey']}"
export AWS_SESSION_TOKEN="{temp_creds['SessionToken']}"

aws configure set region "us-gov-west-1" --profile "$AWS_PROFILE"
aws configure set aws_access_key_id "$AWS_ACCESS_KEY_ID" --profile "$AWS_PROFILE"
aws configure set aws_secret_access_key "$AWS_SECRET_ACCESS_KEY" --profile "$AWS_PROFILE"
aws configure set aws_session_token "$AWS_SESSION_TOKEN" --profile "$AWS_PROFILE"

aws s3 ls s3://"$S3_BUCKET_NAME" --profile "$AWS_PROFILE"
"""
        )

    os.chmod(script_path, 0o755)

    print(f"✅ Script saved as {script_path}.")
    print("⚠️ Share temporary credentials only through an approved secure method.")

def load_temp_s3_creds(args: list[str]) -> None:
    if len(args) == 2:
        role_arn = args[0]
        bucket_name = args[1]
    else:
        keyword = (
            input(
                "🔍 Enter keyword to filter IAM roles (default: s3): "
            ).strip()
            or "s3"
        )

        role_arn = prompt_for_role(keyword)
        bucket_name = prompt_for_s3_bucket()

    inspect_role_policy(role_arn)

    credentials = assume_role(role_arn)

    generate_temp_s3_script(
        credentials,
        bucket_name,
    )

if __name__ == "__main__":
    load_temp_s3_creds(sys.argv[1:])