"""Download pinned, checksum-verified copies of yt-dlp.exe, ffmpeg.exe and ffprobe.exe into tools/.

Usage: python scripts/fetch_tools.py [--dest tools]

To move to newer tools, change YTDLP_VERSION, FFMPEG_RELEASE and FFMPEG_ASSET below. Use an
FFmpeg build from the last day of a month: those releases are kept, daily ones are deleted.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YTDLP_VERSION = "2026.11.23"
FFMPEG_RELEASE = "autobuild-2026-10-31-18-18"
FFMPEG_ASSET = "ffmpeg-N-128251-g6d1bfd7609-win64-gpl.zip"
FFMPEG_FILES = ("ffmpeg.exe", "ffprobe.exe")


def ytdlp_url(version: str, name: str = "yt-dlp.exe") -> str:
    return f"https://github.com/yt-dlp/yt-dlp/releases/download/{version}/{name}"


def ffmpeg_url(release: str, name: str) -> str:
    return f"https://github.com/yt-dlp/FFmpeg-Builds/releases/download/{release}/{name}"


def download(url: str, target: Path) -> None:
    print(f"Downloading {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "firepole-build"})
    with urllib.request.urlopen(request) as response, target.open("wb") as out:
        shutil.copyfileobj(response, out)


def download_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "firepole-build"})
    with urllib.request.urlopen(request) as response:
        return str(response.read().decode("utf-8"))


def verify_sha256(file: Path, sums: str) -> None:
    """Raise ValueError unless the file's SHA-256 matches its line in a checksum list."""
    expected = None
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == file.name:
            expected = parts[0].lower()
    if expected is None:
        raise ValueError(f"{file.name} is not in the checksum list")
    actual = hashlib.sha256(file.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f"Checksum mismatch for {file.name}: expected {expected}, got {actual}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dest", type=Path, default=ROOT / "tools")
    dest: Path = parser.parse_args().dest
    dest.mkdir(parents=True, exist_ok=True)

    ytdlp = dest / "yt-dlp.exe"
    download(ytdlp_url(YTDLP_VERSION), ytdlp)
    verify_sha256(ytdlp, download_text(ytdlp_url(YTDLP_VERSION, "SHA2-256SUMS")))

    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / FFMPEG_ASSET
        download(ffmpeg_url(FFMPEG_RELEASE, FFMPEG_ASSET), archive)
        verify_sha256(archive, download_text(ffmpeg_url(FFMPEG_RELEASE, "checksums.sha256")))
        with zipfile.ZipFile(archive) as zipped:
            for member in zipped.namelist():
                name = Path(member).name
                if name in FFMPEG_FILES and "/bin/" in member:
                    with zipped.open(member) as source, (dest / name).open("wb") as out:
                        shutil.copyfileobj(source, out)

    missing = [n for n in FFMPEG_FILES if not (dest / n).exists()]
    if missing:
        print(f"Missing from the FFmpeg archive: {', '.join(missing)}")
        return 1

    version = subprocess.run(
        [str(ytdlp), "--version"], capture_output=True, text=True, check=True
    ).stdout.strip()
    (dest / "versions.json").write_text(json.dumps({"yt-dlp": version}, indent=2), "utf-8")
    print(f"Tools ready in {dest} (yt-dlp {version}, FFmpeg {FFMPEG_RELEASE})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
