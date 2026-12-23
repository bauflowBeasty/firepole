import subprocess
import sys

import firepole


def test_version_is_defined() -> None:
    assert firepole.__version__ == "0.1.0"


def test_module_runs() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "firepole", "--version"], capture_output=True, text=True
    )
    assert result.returncode == 0
    assert "0.1.0" in result.stdout
