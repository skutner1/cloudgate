"""Version metadata for cloudgate"""

from importlib.metadata import version as _get_version

from packaging.version import Version

APP_VERSION = Version(_get_version("cloudgate"))
