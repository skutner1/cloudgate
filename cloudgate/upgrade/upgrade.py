import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from packaging.version import Version
from rich.console import Console

from cloudgate.upgrade.version import APP_VERSION

console = Console()

GITHUB_URL = "https://api.github.com/repos/skutner1/cloudgate"
TARGET_FILENAME = "cloudgate.pyz"
CHECK_FILE = Path.home() / ".cloudgate" / "version_check.json"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

HEADERS = (
    {"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN
    else {"Accept": "application/vnd.github+json"}
)

INSTALL_DIR = Path.home() / ".cloudgate"
INSTALL_PATH = INSTALL_DIR / TARGET_FILENAME
UPDATER_SCRIPT = Path(__file__).parent / "updater.py"


def _read_cache() -> dict:
    if CHECK_FILE.exists():
        try:
            with CHECK_FILE.open("r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}


def _write_cache(data: dict) -> None:
    CHECK_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CHECK_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f)


def _get_latest_version():
    try:
        resp = requests.get(
            f"{GITHUB_URL}/releases/latest",
            headers=HEADERS,
            timeout=(5, 10),
        )
        resp.raise_for_status()
        data = resp.json()
        tag = data.get("tag_name", "").lstrip("v")
        return Version(tag)
    except Exception as e:
        console.log(f"[dim]Failed to fetch latest version: {e}[/dim]")
        return None


def is_update_available() -> tuple[bool, str]:
    """Check if a newer version of cloudgate is available on GitHub."""
    latest = _get_latest_version()
    current = Version(APP_VERSION.lstrip("v"))
    if latest and latest > current:
        return True, str(latest)
    return False, str(current)


def check_for_update(force: bool = False) -> None:
    """Check for updates using cached results unless force=True."""
    now = datetime.now(timezone.utc)
    cache = _read_cache()

    if not force and cache.get("last_check"):
        try:
            last_check = datetime.fromisoformat(cache["last_check"])
            if now - last_check < timedelta(hours=24):
                if cache.get("update_available"):
                    console.print(
                        f"[yellow]⚠️  A new version of CloudGate ({cache.get('latest_version')}) is available![/yellow]"
                    )
                    console.print("[dim]Run 'cloudgate upgrade' to update.[/dim]\n")
                return
        except ValueError:
            pass

    update_avail, latest_ver = is_update_available()
    _write_cache(
        {
            "last_check": now.isoformat(),
            "update_available": update_avail,
            "latest_version": latest_ver,
        }
    )

    if update_avail:
        console.print(
            f"[yellow]⚠️  A new version of CloudGate ({latest_ver}) is available![/yellow]"
        )
        console.print("[dim]Run 'cloudgate upgrade' to update.[/dim]\n")


def run_upgrade() -> None:
    """Download the latest .pyz binary and invoke the updater script."""
    console.print("[bold blue]Checking for CloudGate updates...[/bold blue]")
    try:
        resp = requests.get(
            f"{GITHUB_URL}/releases/latest",
            headers=HEADERS,
            timeout=(5, 10),
        )
        resp.raise_for_status()
        release_data = resp.json()
        latest_tag = release_data.get("tag_name", "").lstrip("v")
        latest_version = Version(latest_tag)
        current_version = Version(APP_VERSION.lstrip("v"))

        if latest_version <= current_version:
            console.print(
                f"[bold green]CloudGate is already up to date! (v{APP_VERSION})[/bold green]"
            )
            return

        # Locate asset
        download_url = None
        for asset in release_data.get("assets", []):
            if asset.get("name") == TARGET_FILENAME:
                download_url = asset.get("browser_download_url")
                break

        if not download_url:
            console.print(
                f"[bold red]Error: Asset '{TARGET_FILENAME}' not found in release {latest_tag}.[/bold red]"
            )
            return

        console.print(
            f"[bold green]Downloading version {latest_tag}...[/bold green]"
        )
        download_resp = requests.get(download_url, headers=HEADERS, timeout=30)
        download_resp.raise_for_status()

        temp_target = INSTALL_DIR / f"{TARGET_FILENAME}.tmp"
        INSTALL_DIR.mkdir(parents=True, exist_ok=True)
        temp_target.write_bytes(download_resp.content)

        if UPDATER_SCRIPT.exists():
            subprocess.run(
                [sys.executable, str(UPDATER_SCRIPT), str(temp_target), str(INSTALL_PATH)],
                check=True,
            )
        else:
            temp_target.replace(INSTALL_PATH)
            INSTALL_PATH.chmod(0o755)

        console.print(
            f"[bold green]✅ Successfully upgraded CloudGate to v{latest_tag}![/bold green]"
        )

    except Exception as exc:
        console.print(f"[bold red]❌ Upgrade failed: {exc}[/bold red]")