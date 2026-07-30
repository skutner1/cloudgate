import os

import requests

# Config
GITHUB_REPO = "skutner1/cloudgate"
GITHUB_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}"

PACKAGE_NAME = "cloudgate"

PRIVATE_TOKEN = os.getenv("GITHUB_TOKEN")
HEADERS = {
    "Authorization": f"Bearer {PRIVATE_TOKEN}",
    "Accept": "application/vnd.github+json",
}

APP_VERSION = os.getenv("APP_VERSION")

if not APP_VERSION:
    raise RuntimeError("APP_VERSION environment variable is not set")

DIST_DIR = "dist"


def upload_asset(filename: str, file_path: str) -> str:
    """Upload release asset to GitHub release."""

    upload_url = (
        f"https://uploads.github.com/repos/{GITHUB_REPO}"
        f"/releases/tags/{APP_VERSION}/assets"
    )

    with open(file_path, "rb") as file:
        response = requests.post(
            upload_url,
            headers={
                **HEADERS,
                "Content-Type": "application/octet-stream",
            },
            params={"name": filename},
            data=file,
            timeout=120,
        )

    response.raise_for_status()

    print(f"✅ Uploaded {filename}")

    return response.json()["browser_download_url"]


def create_release(
    tag_name: str,
    name: str,
    description: str,
) -> dict:
    """Create GitHub release."""

    url = f"{GITHUB_API_URL}/releases"

    data = {
        "tag_name": tag_name,
        "name": name,
        "body": description,
        "draft": False,
        "prerelease": False,
    }

    response = requests.post(
        url,
        headers=HEADERS,
        json=data,
        timeout=30,
    )

    response.raise_for_status()

    return response.json()


def main() -> None:
    files: dict[str, str] = {}

    for file_name in os.listdir(DIST_DIR):
        if file_name.endswith((".whl", ".pyz")):
            files[file_name] = os.path.join(
                DIST_DIR,
                file_name,
            )

    files["updater.py"] = os.path.join(
        os.getcwd(),
        "cloudgate/upgrade/updater.py",
    )

    print(f"📤 Preparing release {APP_VERSION}...")

    release = create_release(
        APP_VERSION,
        f"Release {APP_VERSION}",
        f"Automated release for CloudGate version {APP_VERSION}",
    )

    print(f"🚀 Uploading assets for {release['tag_name']}...")

    assets = []

    for file_name, file_path in files.items():
        print(f"📤 Uploading {file_name}...")

        download_url = upload_asset(
            file_name,
            file_path,
        )

        assets.append(
            {
                "name": file_name,
                "url": download_url,
            }
        )

    print("🎉 Release assets uploaded successfully.")

    for asset in assets:
        print(f" - {asset['name']}: {asset['url']}")


if __name__ == "__main__":
    main()