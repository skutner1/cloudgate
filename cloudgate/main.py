#!/usr/bin/env python3
import sys

import boto3
import botocore.exceptions
import botocore.session
from requests.exceptions import RequestException
from rich.console import Console
from rich.prompt import Prompt

from cloudgate.creds.bastion_creds import load_aws_creds
from cloudgate.creds.temp_s3_creds import load_temp_s3_creds
from cloudgate.offboard.lifecycle import run_interactive_lifecycle
from cloudgate.offboard.uploader import upload_backup
from cloudgate.upgrade import check_for_update, is_update_available, run_upgrade
from cloudgate.upgrade.version import APP_VERSION
from cloudgate.utils.help import print_command_help, print_global_help

console = Console()

COMMANDS_INFO = {
    "creds": {
        "description": "Load AWS credentials through a secure bastion connection",
        "usage": "cloudgate creds",
        "details": [
            "Loads temporary AWS credentials by connecting through a configured bastion host.",
            "Select the access type (console, eks, kms) and target environment when prompted.",
        ],
    },
    "upload": {
        "description": "Upload PostgreSQL or MySQL backup to S3",
        "usage": "cloudgate upload <environment> <application> <path-to-backup>",
        "details": [
            "Uploads a PostgreSQL or MySQL backup file (.sql or .tar.gz) to the configured S3 destination.",
            "The target bucket is selected based on the environment and application configuration.",
        ],
    },
    "lifecycle": {
        "description": "Apply S3 lifecycle policies and manage bucket retention",
        "usage": "cloudgate lifecycle",
        "details": [
            "Applies S3 lifecycle policies to selected buckets.",
            "Supports cloud governance workflows by managing retention and storage lifecycle configurations.",
            "You will be prompted to select the target environment and bucket.",
        ],
    },
    "upgrade": {
        "description": "Upgrade cloudgate to the latest version",
        "usage": "cloudgate upgrade",
        "details": [
            "Downloads and installs the latest cloudgate release.",
            "Updates the existing installation while preserving configuration.",
        ],
    },
    "temp_s3": {
        "description": "Generate temporary S3 credentials",
        "usage": "cloudgate temp_s3 <args>",
        "details": [
            "Generates temporary credentials for scoped S3 access.",
            "Credentials are time-limited and intended for controlled access.",
        ],
    },
}


def check_creds_loaded() -> bool:
    """Return True if AWS credentials are configured and not expired."""
    session = botocore.session.get_session()
    creds = session.get_credentials()

    if creds is None or not creds.access_key or not creds.secret_key:
        return False

    try:
        sts = boto3.client("sts")
        sts.get_caller_identity()
        return True
    except botocore.exceptions.ClientError as e:
        if e.response["Error"]["Code"] in ("ExpiredToken", "InvalidClientTokenId"):
            return False
        raise


def run_creds() -> None:
    """Run AWS credentials loader."""
    load_aws_creds()


def run_upload(args: list[str]) -> None:
    """Upload backup to S3."""
    try:
        if len(args) == 3:
            env, app, filepath = args
        else:
            env = Prompt.ask(
                "[cyan]Select environment[/cyan] (Ctrl+C to cancel)"
            ).strip()
            app = Prompt.ask("[cyan]Application name[/cyan]").strip()
            filepath = Prompt.ask("[cyan]Path to backup file[/cyan]").strip()

        upload_backup(env, app, filepath)

    except KeyboardInterrupt:
        console.print("\n[red]Upload cancelled by user.[/red]")
        sys.exit(1)


def run_lifecycle() -> None:
    """Run lifecycle policy application."""
    run_interactive_lifecycle()


def run_upgrade_command() -> None:
    """Run upgrade process."""
    run_upgrade()


def run_temp_s3(args: list[str]) -> None:
    """Load temporary S3 credentials."""
    load_temp_s3_creds(args)


def maybe_warn_upgrade() -> None:
    """Warn if a new version of cloudgate is available."""
    try:
        avail, latest_ver = is_update_available()
        if avail:
            console.print(
                f"[orange1]⚠️ A new version of cloudgate is available ({latest_ver}). "
                "Run 'cloudgate upgrade'.[/orange1]\n"
            )
    except RequestException:
        pass


def main() -> None:
    """Main CLI entry point for CloudGate."""
    args = sys.argv[1:]

    if not args or "--help" in args or "-h" in args:
        if len(args) > 1 and args[0] in COMMANDS_INFO:
            print_command_help(args[0], COMMANDS_INFO[args[0]])
        else:
            print_global_help(COMMANDS_INFO, APP_VERSION)
        sys.exit(0)

    if "--version" in args or "-v" in args:
        console.print(f"CloudGate v{APP_VERSION}")
        sys.exit(0)

    command = args[0]
    cmd_args = args[1:]

    # Check for non-disruptive update warnings on regular runs
    if command != "upgrade":
        maybe_warn_upgrade()

    if command == "creds":
        run_creds()
    elif command == "upload":
        if not check_creds_loaded():
            console.print(
                "❌ AWS credentials missing or expired. Please run 'cloudgate creds' first."
            )
            sys.exit(1)
        run_upload(cmd_args)
    elif command == "lifecycle":
        if not check_creds_loaded():
            console.print(
                "❌ AWS credentials missing or expired. Please run 'cloudgate creds' first."
            )
            sys.exit(1)
        run_lifecycle()
    elif command == "upgrade":
        run_upgrade_command()
    elif command == "temp_s3":
        run_temp_s3(cmd_args)
    else:
        console.print(f"[red]Unknown command: '{command}'[/red]")
        print_global_help(COMMANDS_INFO, APP_VERSION)
        sys.exit(1)


if __name__ == "__main__":
    main()