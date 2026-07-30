import os
from unittest.mock import patch

from cloudgate.offboard import uploader


@patch("cloudgate.offboard.uploader.subprocess.run")
@patch("cloudgate.offboard.uploader.os.path.isfile", return_value=True)
def test_upload_backup_success(_, mock_run):
    env = "env1"
    app = "myapp"
    test_file = "/tmp/pg_dump.sql"

    uploader.upload_backup(env, app, test_file)

    bucket = f"{env}-offboarded"
    expected_path = f"s3://{bucket}/{app}/{os.path.basename(test_file)}"

    mock_run.assert_called_once()
    call_args = mock_run.call_args[0][0]
    assert call_args[0:3] == ["aws", "s3", "cp"]
    assert call_args[3] == test_file
    assert call_args[4] == expected_path
