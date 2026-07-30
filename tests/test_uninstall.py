import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def mock_home(tmp_path, monkeypatch):
    """Setup a fake HOME directory with test content."""
    monkeypatch.setenv("HOME", str(tmp_path))

    # Simulate installed files
    (tmp_path / ".local/bin").mkdir(parents=True)
    (tmp_path / ".local/bin/cloudgate").write_text("binary")

    (tmp_path / ".config/cloudgate").mkdir(parents=True)
    (tmp_path / ".config/cloudgate/config.json").write_text("{}")

    (tmp_path / ".cache/cloudgate").mkdir(parents=True)
    (tmp_path / ".cache/cloudgate/cache.txt").write_text("cache")

    (tmp_path / ".cache/shiv/fake-cloudgate-cache").mkdir(parents=True)
    (tmp_path / ".cache/shiv/fake-cloudgate-cache/stuff").write_text("shiv")

    (tmp_path / ".aws/cli/cache").mkdir(parents=True)
    (tmp_path / ".aws/sso/cache").mkdir(parents=True)
    (tmp_path / ".aws/credentials").write_text("creds")
    (tmp_path / ".aws/config").write_text("config")

    (tmp_path / ".bashrc").write_text("# cloudgate\nexport PATH=$HOME/.local/bin:$PATH\n")

    return tmp_path


def test_uninstall_full(mock_home):
    """Runs the uninstall_cloudgate.py script and verifies cleanup."""
    script_path = Path(__file__).parent.parent / "uninstall_cloudgate.py"
    result = subprocess.run(
        ["python3", str(script_path), "--full"],
        input="y\n",
        text=True,
        capture_output=True,
    )

    assert result.returncode == 0
    assert "✅ cloudgate uninstalled" in result.stdout

    # Verify that expected files are gone
    assert not (mock_home / ".local/bin/cloudgate").exists()
    assert not (mock_home / ".config/cloudgate").exists()
    assert not (mock_home / ".cache/cloudgate").exists()
    assert not any(p for p in (mock_home / ".cache/shiv").glob("*cloudgate*"))
    assert not (mock_home / ".aws/credentials").exists()
    assert not (mock_home / ".aws/config").exists()
    assert not (mock_home / ".aws/cli/cache").exists()
    assert not (mock_home / ".aws/sso/cache").exists()

    # Shell config cleaned
    bashrc = (mock_home / ".bashrc").read_text()
    assert "cloudgate" not in bashrc
