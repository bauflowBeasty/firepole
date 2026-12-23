import hashlib
import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "fetch_tools", ROOT / "scripts" / "fetch_tools.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_versions_are_pinned() -> None:
    tools = load()
    assert "latest" not in tools.ytdlp_url(tools.YTDLP_VERSION)
    assert "latest" not in tools.ffmpeg_url(tools.FFMPEG_RELEASE, tools.FFMPEG_ASSET)


def test_checksum_verification(tmp_path: Path) -> None:
    tools = load()
    file = tmp_path / "yt-dlp.exe"
    file.write_bytes(b"data")
    digest = hashlib.sha256(b"data").hexdigest()
    tools.verify_sha256(file, f"{digest}  yt-dlp.exe\nabc  other.exe\n")
    with pytest.raises(ValueError):
        tools.verify_sha256(file, f"{'0' * 64}  yt-dlp.exe\n")
    with pytest.raises(ValueError):
        tools.verify_sha256(file, f"{digest}  other.exe\n")
