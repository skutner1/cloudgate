import json
import os
import platform
import shutil
import ssl
import stat
import sys
import urllib.error
import urllib.request
from pathlib import Path


GITHUB_API_URL = "https://api.github.com/repos/skutner1/cloudgate"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

HEADERS = (
    {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
    }
    if GITHUB_TOKEN
    else {"Accept": "application/vnd.github+json"}
)

TARGET_FILENAME = "cloudgate.pyz"

APP_INSTALL_ROOT = Path.home() / ".cloudgate"
APP_FILE_PATH = APP_INSTALL_ROOT / TARGET_FILENAME
LOCAL_BIN_DIR = Path.home() / ".local" / "bin"
APP_EXECUTABLE_NAME = "cloudgate"
LAUNCHER_PATH = LOCAL_BIN_DIR / APP_EXECUTABLE_NAME


def urlopen_with_headers(url):
    """Open URL request with optional GitHub authentication."""
    req = urllib.request.Request(url, headers=HEADERS)
    context = ssl.create_default_context()
    return urllib.request.urlopen(req, context=context)


def get_latest_release():
    """Retrieve latest GitHub release."""
    url = f"{GITHUB_API_URL}/releases/latest"

    try:
        with urlopen_with_headers(url) as response:
            return json.loads(response.read())

    except urllib.error.HTTPError as err:
        print(f"HTTP Error fetching release: {err.code} - {err.reason}")

    except urllib.error.URLError as err:
        print(f"Network Error fetching release: {err.reason}")

    sys.exit(1)


def find_asset_link(release, asset_name):
    """Find asset download URL from GitHub release."""
    for asset in release.get("assets", []):
        if asset.get("name") == asset_name:
            return asset.get("browser_download_url")

    print(f"❌ Asset '{asset_name}' not found in release.")
    sys.exit(1)


def download_file(url, dest_path):
    """Download release asset."""
    try:
        with urlopen_with_headers(url) as response, open(
            dest_path,
            "wb",
            ) as out_file:
            shutil.copyfileobj(response, out_file)

    except urllib.error.HTTPError as err:
        print(f"Download failed: {err.code} - {err.reason}")
        sys.exit(1)

    except urllib.error.URLError as err:
        print(f"Network error: {err.reason}")
        sys.exit(1)


def make_executable(path):
    """Make file executable on Linux/macOS."""
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IEXEC)


def run_installation():
    """Install CloudGate."""
    print(f"🚀 Installing {APP_EXECUTABLE_NAME}...")

    release = get_latest_release()

    if not release:
        print("❌ No releases found.")
        sys.exit(1)

    print(f"Latest release: {release.get('name', release.get('tag_name'))}")

    url = find_asset_link(release, TARGET_FILENAME)

    print(f"Downloading to {APP_FILE_PATH}...")

    APP_INSTALL_ROOT.mkdir(parents=True, exist_ok=True)

    download_file(url, APP_FILE_PATH)
    make_executable(APP_FILE_PATH)

    print("✅ Downloaded and made executable.")

    if platform.system() == "Windows":
        launcher = APP_INSTALL_ROOT / f"{APP_EXECUTABLE_NAME}.bat"
        content = f'@echo off\npython "{APP_FILE_PATH}" %*\n'

        try:
            with open(launcher, "w", encoding="utf-8") as ln:
                ln.write(content)

        except OSError as err:
            print(f"❌ Launcher creation failed: {err}")
            sys.exit(1)

        print(f"✅ Windows launcher created: {launcher}")

    else:
        LOCAL_BIN_DIR.mkdir(parents=True, exist_ok=True)

        if LAUNCHER_PATH.exists() or LAUNCHER_PATH.is_symlink():
            LAUNCHER_PATH.unlink()

        sh = f'#!/bin/sh\nexec python3 "{APP_FILE_PATH}" "$@"\n'

        try:
            with open(LAUNCHER_PATH, "w", encoding="utf-8") as ln:
                ln.write(sh)

            make_executable(LAUNCHER_PATH)

        except OSError as err:
            print(f"❌ Launcher creation failed: {err}")
            sys.exit(1)

        print(f"✅ Launcher created: {LAUNCHER_PATH}")

        if str(LOCAL_BIN_DIR) not in os.environ.get("PATH", "").split(os.pathsep):
            print(f"⚠️ {LOCAL_BIN_DIR} not in PATH.")
            print(f'Add it using: export PATH="{LOCAL_BIN_DIR}:$PATH"')
        else:
            print(f"✅ {APP_EXECUTABLE_NAME} ready to use.")

    print()
    print("ℹ️ Run 'cloudgate --help' to see available commands.")
    print("ℹ️ Press Ctrl+C at any prompt to cancel.")
    print("\nInstallation complete!")


if __name__ == "__main__":
    run_installation()