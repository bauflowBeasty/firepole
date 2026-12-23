"""Command line arguments for yt-dlp and parsing of its machine-readable output."""

import json
from dataclasses import dataclass
from pathlib import Path

from firepole.domain.models import DownloadItem, ErrorKind, Quality

_PROGRESS_PREFIX = "FP|"
_PROCESSING_PREFIX = "FPPP"
_FILE_PREFIX = "FPFILE|"
_PROGRESS_TEMPLATE = (
    "download:FP|%(progress.downloaded_bytes)s|%(progress.total_bytes)s"
    "|%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s"
)
_ERROR_MARKERS: list[tuple[ErrorKind, tuple[str, ...]]] = [
    (ErrorKind.UNSUPPORTED_URL, ("Unsupported URL",)),
    (ErrorKind.EXTRACTION, ("Unable to extract", "Sign in to confirm", "HTTP Error 403")),
    (
        ErrorKind.NETWORK,
        ("getaddrinfo failed", "timed out", "Connection reset", "Unable to download webpage"),
    ),
]


@dataclass(frozen=True, slots=True)
class Metadata:
    """Details shown for a link before it downloads."""

    title: str
    site: str
    thumbnail_url: str | None


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    """Download progress reported by yt-dlp."""

    downloaded: int
    total: int | None
    speed_bps: float | None
    eta_s: int | None

    @property
    def fraction(self) -> float | None:
        """Completed fraction between 0.0 and 1.0, or ``None`` when the size is unknown."""
        if not self.total:
            return None
        return min(1.0, self.downloaded / self.total)


@dataclass(frozen=True, slots=True)
class ProcessingEvent:
    """yt-dlp started post-processing (merging or converting with ffmpeg)."""


@dataclass(frozen=True, slots=True)
class FileEvent:
    """Final location of the downloaded file."""

    path: Path


OutputEvent = ProgressEvent | ProcessingEvent | FileEvent


def metadata_args(url: str) -> list[str]:
    """Build the arguments that print a link's metadata as JSON.

    Args:
        url: Link to inspect.

    Returns:
        Arguments for yt-dlp, without the executable.
    """
    return ["-J", "--encoding", "utf-8", "--no-playlist", "--no-warnings", url]


def parse_metadata(raw_json: str) -> Metadata:
    """Extract the displayed details from yt-dlp's JSON output.

    Args:
        raw_json: Output of ``yt-dlp -J``.

    Returns:
        Title, site name and thumbnail address.

    Raises:
        ValueError: The output is not valid JSON.
    """
    data = json.loads(raw_json)
    return Metadata(
        title=str(data.get("title") or ""),
        site=str(data.get("extractor_key") or data.get("extractor") or ""),
        thumbnail_url=data.get("thumbnail"),
    )


def _format_args(quality: Quality) -> list[str]:
    if quality is Quality.AUDIO_MP3:
        return ["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "0"]
    resolution = "res" if quality is Quality.BEST else f"res:{quality.value}"
    return ["-S", f"{resolution},ext:mp4:m4a", "--merge-output-format", "mp4/mkv"]


def download_args(
    item: DownloadItem, output_base: str, ffmpeg_dir: Path, rate_bps: int | None
) -> list[str]:
    """Build the arguments that download one item with parseable progress.

    Args:
        item: Item to download.
        output_base: File name without extension.
        ffmpeg_dir: Folder containing ffmpeg.exe and ffprobe.exe.
        rate_bps: Speed limit in bytes per second, or ``None`` for no limit.

    Returns:
        Arguments for yt-dlp, without the executable.
    """
    args = [
        "--encoding",
        "utf-8",
        "--no-playlist",
        "--newline",
        "--progress",
        "--no-simulate",
        "--no-warnings",
        "--ffmpeg-location",
        str(ffmpeg_dir),
        "-o",
        str(item.output_dir / f"{output_base.replace('%', '%%')}.%(ext)s"),
        "--progress-template",
        _PROGRESS_TEMPLATE,
        "--progress-template",
        "postprocess:FPPP",
        "--print",
        "after_move:FPFILE|%(filepath)s",
        *_format_args(item.quality),
    ]
    if rate_bps is not None:
        args += ["--limit-rate", str(rate_bps)]
    return [*args, item.url]


def _number(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


def parse_line(line: str) -> OutputEvent | None:
    """Recognize one line of yt-dlp output produced by :func:`download_args`.

    Args:
        line: A line of standard output.

    Returns:
        The event it describes, or ``None`` for any other line.
    """
    line = line.strip()
    if line.startswith(_FILE_PREFIX):
        return FileEvent(Path(line[len(_FILE_PREFIX) :]))
    if line.startswith(_PROCESSING_PREFIX):
        return ProcessingEvent()
    if not line.startswith(_PROGRESS_PREFIX):
        return None
    parts = line[len(_PROGRESS_PREFIX) :].split("|")
    if len(parts) != 5:
        return None
    downloaded, total, estimate, speed, eta = (_number(p) for p in parts)
    size = total if total is not None else estimate
    return ProgressEvent(
        downloaded=int(downloaded or 0),
        total=int(size) if size else None,
        speed_bps=speed,
        eta_s=int(eta) if eta is not None else None,
    )


def classify_error(stderr: str) -> ErrorKind:
    """Map yt-dlp's error output to a user-facing reason.

    Args:
        stderr: Standard error of a failed run.

    Returns:
        The best matching reason, or ``UNKNOWN``.
    """
    for kind, markers in _ERROR_MARKERS:
        if any(marker in stderr for marker in markers):
            return kind
    return ErrorKind.UNKNOWN
