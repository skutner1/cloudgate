# cloudgate/__init__.py

# Expose subpackages
from .creds import load_aws_creds, load_temp_s3_creds
from .offboard import run_interactive_lifecycle, upload_backup
from .upgrade import check_for_update, is_update_available, run_upgrade

__all__ = [
    "load_aws_creds",
    "load_temp_s3_creds",
    "run_interactive_lifecycle",
    "upload_backup",
    "check_for_update",
    "run_upgrade",
    "is_update_available",
]
