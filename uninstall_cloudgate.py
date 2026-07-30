import shutil
import sys
from pathlib import Path


def remove_path(path: Path, label: str = ""):
    if path.exists():
        print(f"🧹 Removing {label or path}: {path}")
        if path.is_file():
            path.unlink()
        else:
            shutil.rmtree(path)


def remove_shiv_caches(shiv_root: Path):
    if shiv_root.exists():
        for entry in shiv_root.iterdir():
            if entry.is_dir() and "cloudgate" in entry.name:
                print(f"🗑️ Removing old Shiv cache: {entry}")
                shutil.rmtree(entry)


def clean_shell_rcs(home: Path, patterns=("cloudgate",)):
    for rc_file in [".bashrc", ".zshrc", ".profile"]:
        rc_path = home / rc_file
        if rc_path.exists():
            with rc_path.open("r") as f:
                lines = f.readlines()
            filtered = [line for line in lines if not any(p in line for p in patterns)]
            with rc_path.open("w") as f:
                f.writelines(filtered)


def remove_aws_creds(aws_path: Path):
    for file_name in ["credentials", "config"]:
        remove_path(aws_path / file_name, "AWS file")

    for cache_dir in ["cli/cache", "sso/cache"]:
        remove_path(aws_path / cache_dir, "AWS cache")


def uninstall(full=False):
    home = Path.home()

    remove_path(home / ".local/bin/cloudgate", "binary")
    remove_path(home / ".config/cloudgate", "config")
    remove_path(home / ".cache/cloudgate", "cache")
    remove_shiv_caches(home / ".cache/shiv")
    clean_shell_rcs(home)

    if full:
        remove_aws_creds(home / ".aws")

    print("✅ cloudgate uninstalled." + (" (Full purge)" if full else ""))


if __name__ == "__main__":
    try:
        print("⚠️ This will uninstall cloudgate.")
        confirm = input("Proceed? (y/N): ")
        if confirm.lower() != "y":
            print("❌ Uninstall cancelled.")
            sys.exit(0)

        full_purge = "--full" in sys.argv or "--purge" in sys.argv
        uninstall(full=full_purge)

    except KeyboardInterrupt:
        print("\n❌ Uninstall cancelled by user (Ctrl+C).")
        sys.exit(1)
