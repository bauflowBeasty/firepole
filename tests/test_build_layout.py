import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from firepole import __version__

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.slow
def test_build_produces_portable_zip() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build.py")], check=True, cwd=ROOT)
    archive = ROOT / "dist" / f"Firepole-{__version__}-win64.zip"
    names = set(zipfile.ZipFile(archive).namelist())
    for required in (
        "Firepole/Firepole.exe",
        "Firepole/tools/yt-dlp.exe",
        "Firepole/tools/ffmpeg.exe",
        "Firepole/tools/versions.json",
        "Firepole/LICENSE",
    ):
        assert required in names
    assert any(name.endswith("firepole_es.qm") for name in names)
    assert any(name.endswith("resources/firepole.png") for name in names)
