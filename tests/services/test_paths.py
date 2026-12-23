import json
from pathlib import Path

from firepole.services.paths import AppPaths


def make_paths(tmp_path: Path, bundled_version: str | None) -> AppPaths:
    paths = AppPaths(app_root=tmp_path / "app", data_dir=tmp_path / "data")
    paths.bundled_tools_dir.mkdir(parents=True)
    (paths.bundled_tools_dir / "yt-dlp.exe").write_text("x")
    if bundled_version:
        (paths.bundled_tools_dir / "versions.json").write_text(
            json.dumps({"yt-dlp": bundled_version})
        )
    return paths


def test_file_locations(tmp_path: Path) -> None:
    paths = AppPaths(app_root=tmp_path / "app", data_dir=tmp_path / "data")
    assert paths.settings_file == tmp_path / "data" / "settings.json"
    assert paths.queue_file == tmp_path / "data" / "queue.json"
    assert paths.user_tools_dir == tmp_path / "data" / "tools"


def test_ytdlp_exe_prefers_newer_user_copy(tmp_path: Path) -> None:
    paths = make_paths(tmp_path, "2026.11.01")
    paths.user_tools_dir.mkdir(parents=True)
    (paths.user_tools_dir / "yt-dlp.exe").write_text("x")
    user = paths.user_tools_dir / "yt-dlp.exe"
    bundled = paths.bundled_tools_dir / "yt-dlp.exe"
    assert paths.ytdlp_exe("2026.12.01") == user
    assert paths.ytdlp_exe("2026.11.01") == user
    assert paths.ytdlp_exe("2026.10.01") == bundled
    assert paths.ytdlp_exe(None) == bundled


def test_ytdlp_exe_without_user_copy(tmp_path: Path) -> None:
    paths = make_paths(tmp_path, "2026.11.01")
    assert paths.ytdlp_exe("2026.12.01") == paths.bundled_tools_dir / "yt-dlp.exe"


def test_ytdlp_version_compare_numeric(tmp_path: Path) -> None:
    paths = make_paths(tmp_path, "2026.11.01.2")
    paths.user_tools_dir.mkdir(parents=True)
    (paths.user_tools_dir / "yt-dlp.exe").write_text("x")
    assert paths.ytdlp_exe("2026.11.10") == paths.user_tools_dir / "yt-dlp.exe"
    assert paths.bundled_ytdlp_version() == "2026.11.01.2"


def test_missing_versions_file(tmp_path: Path) -> None:
    paths = make_paths(tmp_path, None)
    assert paths.bundled_ytdlp_version() is None
