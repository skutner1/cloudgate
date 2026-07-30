# cloudgate/upgrade/__init__.py

from .updater import *
from .upgrade import check_for_update, is_update_available, run_upgrade
from .version import APP_VERSION

__all__ = [
    "check_for_update",
    "is_update_available",
    "run_upgrade",
    "APP_VERSION",
]
