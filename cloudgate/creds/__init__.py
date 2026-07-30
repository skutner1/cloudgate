# cloudgate/creds/__init__.py

from .bastion_creds import load_aws_creds
from .temp_s3_creds import load_temp_s3_creds

__all__ = [
    "load_aws_creds",
    "load_temp_s3_creds",
]
