#!/usr/bin/env python3
"""
Lifecycle policy management script:
- Applies S3 lifecycle policy
- Removes Terraform resources
- Commits with CAC signing
- Creates a Merge Request using weekly GitLab tokens
- Auto-stashes and restores uncommitted changes
"""

import datetime
import os
import re
import shutil
import sys
import urllib.parse
from dataclasses import dataclass

import boto3
import gitlab
import yaml
from git import GitCommandError, Repo
from gitlab.exceptions import GitlabCreateError, GitlabGetError
from rich.console import Console
from rich.prompt import Prompt

CONFIG_PATH = os.path.expanduser("~/.busstop/config.yaml")
CREDENTIALS_PATH = os.path.expanduser("~/.busstop/credentials")

console = Console()


@dataclass
class OffboardContext:
    """Context for offboarding resources."""

    app: str
    il: str
    env: str
    jira_ticket: str
    bucket_name: str
    config: dict


# ---------------- Utility Functions ---------------- #


def get_bucket_patterns():
    """Return a dictionary of bucket type to regex patterns."""
    return {
        "minio": (
            r"^minio-(?P<app>[a-z0-9\-]+)-(?P<il>il[245])(?:-mission)?-"
            r"(?P<env>staging|prod)-[a-z0-9\-]+$"
        ),
        "pb-mdo": (
            r"^pb-mdo-(?P<app>[a-z0-9\-]+)-(?P<il>il[245])(?:-mission)?-"
            r"(?P<env>staging|prod)(?:-[a-z0-9\-]+)?$"
        ),
    }


def validate_bucket_name(bucket_name, bucket_type):
    """Validate and extract parts from bucket name using type-specific patterns."""
    pattern = get_bucket_patterns().get(bucket_type)
    if not pattern:
        raise ValueError(f"Unknown bucket type: '{bucket_type}'")

    match = re.match(pattern, bucket_name)
    if not match:
        raise ValueError(
            f"Bucket name '{bucket_name}' doesn't match expected pattern for '{bucket_type}'."
        )

    match_dict = match.groupdict()
    return match_dict["app"], match_dict["il"], match_dict["env"]


def build_lifecycle_policy():
    """Build Glacier lifecycle policy."""
    today = datetime.date.today()
    rule_name = (
        f"mdo_offboarding_{today.strftime('%b').lower()}_{today.day}_{today.year}"
    )
    return {
        "Rules": [
            {
                "ID": rule_name,
                "Filter": {"Prefix": ""},
                "Status": "Enabled",
                "Transitions": [{"Days": 1, "StorageClass": "GLACIER"}],
                "Expiration": {"Days": 1095},
                "NoncurrentVersionTransitions": [
                    {"NoncurrentDays": 1, "StorageClass": "GLACIER"}
                ],
                "NoncurrentVersionExpiration": {"NoncurrentDays": 1095},
                "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 1095},
            }
        ]
    }


def list_matching_buckets_by_type(bucket_type):
    """List buckets by type with correct regex for minio or pb-mdo."""
    s3 = boto3.client("s3")
    response = s3.list_buckets()
    pattern = get_bucket_patterns().get(bucket_type)

    if not pattern:
        return []

    return [
        b["Name"] for b in response.get("Buckets", []) if re.match(pattern, b["Name"])
    ]


def prompt_user_to_select_bucket(buckets):
    """Interactive bucket selection."""
    console.print("Select a bucket by number. Use Ctrl+C to cancel:")
    for i, name in enumerate(buckets, 1):
        console.print(f"  {i}. {name}")
    while True:
        try:
            choice = Prompt.ask(
                f"Enter a number (1-{len(buckets)}) or 0 to go back"
            ).strip()
        except KeyboardInterrupt:
            console.print("\n❌ Cancelled by user.")
            sys.exit(1)

        if choice == "0":
            return None

        if choice.isdigit() and 1 <= int(choice) <= len(buckets):
            return buckets[int(choice) - 1]

        console.print("❌ Invalid choice, try again.")


def load_yaml(path):
    """Load a YAML file with UTF-8 encoding."""
    if not os.path.exists(path):
        console.print(f"❌ Missing required file: {path}")
        sys.exit(1)
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_pipeline_infra_path(il, config):
    """Return the path to the pipeline-infrastructure repo."""
    apps_dir = os.path.expandvars(config.get("apps", "$HOME"))
    repo_rel_path = config["repos"]["pipeline-infrastructure"][il]
    return os.path.join(apps_dir, repo_rel_path)


def get_gitlab_client(il):
    """Return authenticated GitLab client using weekly token."""
    creds = load_yaml(CREDENTIALS_PATH)
    token = creds.get("gitlab", {}).get(il)
    if not token:
        raise RuntimeError(f"No GitLab token found for {il} in {CREDENTIALS_PATH}")

    url_map = {
        "il2": "https://code.il2.dso.mil",
        "il4": "https://code.il4.dso.mil",
        "il5": "https://code.il5.dso.mil",
    }
    return gitlab.Gitlab(url_map[il], private_token=token)


def resolve_gitlab_project(repo, il):
    """Get GitLab project object from remote URL and IL environment."""
    remote_url = next(repo.remote().urls)
    project_path = (
        remote_url.split(":", 1)[1].replace(".git", "")
        if remote_url.startswith("git@")
        else urllib.parse.urlparse(remote_url).path.strip("/").replace(".git", "")
    )
    try:
        return get_gitlab_client(il).projects.get(project_path)
    except GitlabGetError as e:
        raise RuntimeError(f"Failed to fetch project {project_path}") from e


def create_or_update_merge_request(repo, branch, msg, context: OffboardContext):
    """
    Create or update a GitLab Merge Request.
    """
    mr_description = f"""
This Merge Request was automatically generated by Busstop.

**Jira Ticket:** {context.jira_ticket}
**Application:** {context.app}
**Environment:** {context.env}
**Bucket:** {context.bucket_name}

### Checklist for MR Reviewer
- [ ] Ensure the Terraform uses the folder pattern terraform/products/[app team]/[stack name]/
- [ ] If the MR contains an undeploy, ping @sswensen to ensure manual steps have been completed
- [ ] Confirm apply job runs on master after merge
"""

    try:
        project = resolve_gitlab_project(repo, context.il)
        existing = project.mergerequests.list(state="opened", source_branch=branch)
        if existing:
            mr = existing[0]
            mr.title = msg
            mr.description = mr_description
            mr.save()
            console.print(f"✅ Updated existing Merge Request: {mr.web_url}")
        else:
            mr = project.mergerequests.create(
                {
                    "source_branch": branch,
                    "target_branch": "master",
                    "title": msg,
                    "description": mr_description,
                    "remove_source_branch": True,
                }
            )
            console.print(f"✅ Created new Merge Request: {mr.web_url}")
    except (GitlabCreateError, RuntimeError) as e:
        console.print(f"❌ Failed to create/update Merge Request: {e}")


# ---------------- Git Helpers ---------------- #


def _checkout_branch(repo, branch):
    """Stash changes and checkout or create branch."""
    stashed = False
    if repo.is_dirty(untracked_files=True):
        console.print("⚠️ Stashing uncommitted changes...")
        repo.git.stash("save")
        stashed = True

    try:
        if branch in repo.heads:
            repo.git.checkout(branch)
            console.print(f"🔀 Using existing branch {branch}")
        else:
            repo.git.checkout("HEAD", b=branch)
            console.print(f"🔀 Created and switched to branch {branch}")
    except GitCommandError as e:
        console.print(f"❌ Git checkout failed: {e}")
        return False, stashed
    return True, stashed


def _remove_terraform_dirs(base_path, app, repo):
    """Remove Terraform product or IRSA directories."""
    product_dir = os.path.join(base_path, "terraform", "products", app)
    irsa_dir = os.path.join(base_path, "terraform", "products", "irsa", "s3", app)
    dir_to_remove = product_dir if os.path.exists(product_dir) else irsa_dir

    if os.path.exists(dir_to_remove):
        console.print(f"🔍 Removing Terraform directory: {dir_to_remove}")
        shutil.rmtree(dir_to_remove)
        repo.git.add(A=True)
        return True
    console.print(f"⚠️ No Terraform products dir: {dir_to_remove}")
    return False


def _finalize_and_restore(repo, stashed):
    """Switch back to master and restore stashed changes."""
    try:
        repo.git.checkout("master")
        console.print("🔀 Switched back to master branch.")
        if stashed:
            console.print("♻️ Restoring stashed changes...")
            repo.git.stash("pop")
            console.print("✅ Stashed changes reapplied.")
    except GitCommandError:
        pass


def clean_txt_file(txt_file, bucket_name, repo):
    """Remove bucket reference from text file."""
    if not os.path.exists(txt_file):
        console.print(f"⚠️ Bucket reference file not found: {txt_file}")
        return False

    print(f"🧹 Cleaning bucket references in {txt_file}")
    with open(txt_file, encoding="utf-8") as f:
        lines = f.readlines()

    new_lines = [l for l in lines if bucket_name not in l.strip()]
    if new_lines == lines:
        return False

    with open(txt_file, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
    repo.git.add(txt_file)
    return True


# ---------------- Main Terraform Removal ---------------- #


def remove_tf_resources(context: OffboardContext):
    """Remove Terraform resources and create MR."""
    base_path = get_pipeline_infra_path(context.il, context.config)
    repo = Repo(base_path)
    branch = f"{context.jira_ticket}-offboard-{context.app}"
    msg = f"{context.jira_ticket}: Busstop offboarding {context.app}"

    ok, stashed = _checkout_branch(repo, branch)
    if not ok:
        return

    changes_in_tf_dir = _remove_terraform_dirs(base_path, context.app, repo)

    txt_file = os.path.join(
        base_path, f"scripts/minio-irsa-migration/{context.il}-{context.env}.txt"
    )
    changes_in_txt_file = clean_txt_file(txt_file, context.bucket_name, repo)

    if changes_in_tf_dir or changes_in_txt_file:
        try:
            repo.git.commit("-S", "-m", msg)
            console.print("✅ Signed commit created.")
            repo.git.push("origin", branch)
            console.print(f"✅ Pushed branch {branch} to origin.")
            create_or_update_merge_request(repo, branch, msg, context)
        except GitCommandError as e:
            console.print(f"❌ Signed commit/push failed: {e}")
    else:
        console.print("ℹ️ No changes detected; skipping commit and push.")

    _finalize_and_restore(repo, stashed)


# ---------------- Lifecycle Logic ---------------- #


def prompt_yes_no(prompt_text: str) -> bool:
    """Prompt user with a yes/no question."""
    while True:
        try:
            choice = Prompt.ask(prompt_text).strip().lower()
        except KeyboardInterrupt:
            console.print("\n❌ Cancelled by user.")
            sys.exit(1)
        if choice in ("y", "yes"):
            return True
        if choice in ("n", "no"):
            return False
        console.print("❌ Invalid input, please answer 'y' or 'n'.")


def prompt_jira_ticket() -> str:
    """Prompt user to enter a valid Jira ticket."""
    while True:
        try:
            ticket = (
                Prompt.ask("Enter Jira ticket number (e.g., P1MDOHD-1234)")
                .strip()
                .upper()
            )
        except KeyboardInterrupt:
            console.print("\n❌ Cancelled by user.")
            sys.exit(1)
        if ticket.startswith("P1MDOHD-"):
            return ticket
        console.print("❌ Invalid Jira ticket format.")


def apply_lifecycle_policy(bucket_name, bucket_type):
    """Apply lifecycle policy and optionally remove Terraform resources."""
    try:
        app, il, env = validate_bucket_name(bucket_name, bucket_type)
    except ValueError as e:
        console.print(f"❌ {e}")
        sys.exit(1)

    s3 = boto3.client("s3")
    console.print(f"Applying lifecycle policy to bucket: {bucket_name}")
    s3.put_bucket_lifecycle_configuration(
        Bucket=bucket_name, LifecycleConfiguration=build_lifecycle_policy()
    )
    console.print("✅ Lifecycle policy applied successfully.")

    if not prompt_yes_no("🗑️  Remove the S3 bucket from Terraform? (y/n): "):
        console.print("🚫 Skipping Terraform changes.")
        return

    jira_ticket = prompt_jira_ticket()
    context = OffboardContext(
        app, il, env, jira_ticket, bucket_name, load_yaml(CONFIG_PATH)
    )
    remove_tf_resources(context)


def run_interactive_lifecycle():
    """
    Main entry point for interactive lifecycle management.

    - [ ] Ensure the Terraform uses the folder pattern terraform/products/[app team]/[stack name]/
    - [ ] If the MR contains an undeploy, ping @sswensen to ensure manual steps have been completed
    - [ ] Confirm apply job runs on master after merge
    """
    choices = ["minio", "pb-mdo"]
    while True:
        console.print("Select bucket type:")
        for i, name in enumerate(choices, 1):
            console.print(f"[{i}] {name}")
        try:
            choice = Prompt.ask(
                f"Enter choice [1-{len(choices)}] or 0 if no buckets are found"
            ).strip()
            if choice == "0":
                console.print("❌ Cancelled by user. Couldn't find a matching bucket.")
                sys.exit(1)

            bucket_type_choice = choices[int(choice) - 1]
        except ValueError:
            console.print("❌ Invalid choice, try again.")
            continue
        except IndexError:
            console.print("❌ Invalid choice, try again.")
            continue
        except KeyboardInterrupt:
            console.print("\n❌ Cancelled by user.")
            sys.exit(1)

        buckets = list_matching_buckets_by_type(bucket_type_choice)
        if not buckets:
            console.print(f"⚠️ No buckets found for type {bucket_type_choice}.")
            action = Prompt.ask(
                "Do you want to choose another type (1) or cancel (0)?",
                choices=["0", "1"],
                default="1",
            )
            if action == "0":
                console.print("❌ Cancelled by user. Couldn't find a matching bucket.")
                sys.exit(1)
            if action == "1":
                continue

        bucket = prompt_user_to_select_bucket(buckets)
        if bucket is None:
            continue

        apply_lifecycle_policy(bucket, bucket_type_choice)
        break


if __name__ == "__main__":
    try:
        run_interactive_lifecycle()
    except KeyboardInterrupt:
        console.print("\n❌ Cancelled by user.")
        sys.exit(1)
