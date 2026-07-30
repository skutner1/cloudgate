import argparse


def parse_updater_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="cloudgate Updater/Installer")
    parser.add_argument("--new", required=True, help="Path to new .pyz for upgrade")
    parser.add_argument(
        "--dest", required=True, help="Destination path of installed .pyz"
    )
    return parser.parse_args()
