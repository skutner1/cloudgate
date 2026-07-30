#!/usr/bin/env python3
import argparse
import shutil
import stat
import sys
import time
from pathlib import Path


def upgrade(new_pyz: str, dest_pyz: str) -> None:
    newp = Path(new_pyz).resolve()
    destp = Path(dest_pyz).resolve()
    backup = destp.with_suffix(".bak")

    print("🕒 Waiting for process termination…")
    time.sleep(0.1)

    if destp.exists():
        print(f"📦 Backing up {destp} → {backup}")
        try:
            shutil.copy(destp, backup)
            print("    Backup successful.")
        except IOError as e:
            print(f"    ❌ Error backing up '{destp}': {e}")
            sys.exit(1)

    print(f"🚚 Installing {newp} → {destp}")
    try:
        shutil.copy(newp, destp)
        destp.chmod(destp.stat().st_mode | stat.S_IEXEC)
        print("    New version installed and executable.")
    except IOError as e:
        print(f"    ❌ Error installing '{newp}' to '{destp}': {e}")
        sys.exit(1)

    print("✅ Upgrade complete!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="cloudgate updater script.")
    parser.add_argument("--new", required=True, help="Path to the new .pyz file.")
    parser.add_argument(
        "--dest", required=True, help="Path to the destination .pyz file."
    )
    args = parser.parse_args()

    upgrade(args.new, args.dest)
