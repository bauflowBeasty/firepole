from datetime import UTC, datetime
from pathlib import Path

import pytest

from firepole.domain.models import ErrorKind, Quality, new_item
from firepole.services.ytdlp_protocol import (
    FileEvent,
    Metadata,
    ProcessingEvent,
    ProgressEvent,
    classify_error,
    download_args,
    metadata_args,
    parse_line,
    parse_metadata,
)

FFMPEG = Path("C:/app/tools")
NOW = datetime(2026, 12, 4, tzinfo=UTC)


def args_for(quality: Quality, rate: int | None = None) -> list[str]:
    item = new_item("https://x.test/v", quality, Path("D:/media"), 0, NOW)
    return download_args(item, "My Video", FFMPEG, rate)


def values(args: list[str], flag: str) -> list[str]:
    return [args[i + 1] for i, a in enumerate(args) if a == flag]


def test_common_args() -> None:
    args = args_for(Quality.BEST)
    for flag in ["--no-playlist", "--newline", "--progress", "--no-simulate", "--no-warnings"]:
        assert flag in args
    assert values(args, "--ffmpeg-location") == [str(FFMPEG)]
    assert values(args, "--print") == ["after_move:FPFILE|%(filepath)s"]
    assert values(args, "--progress-template") == [
        "download:FP|%(progress.downloaded_bytes)s|%(progress.total_bytes)s"
        "|%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s",
        "postprocess:FPPP",
    ]
    assert args[-1] == "https://x.test/v"
    assert "--limit-rate" not in args
    assert values(args, "--encoding") == ["utf-8"]


def test_output_template_uses_base() -> None:
    assert values(args_for(Quality.BEST), "-o") == [str(Path("D:/media") / "My Video.%(ext)s")]


def test_download_args_best() -> None:
    args = args_for(Quality.BEST)
    assert values(args, "-S") == ["res,ext:mp4:m4a"]
    assert values(args, "--merge-output-format") == ["mp4/mkv"]


def test_download_args_1080() -> None:
    assert values(args_for(Quality.P1080), "-S") == ["res:1080,ext:mp4:m4a"]


def test_download_args_audio() -> None:
    args = args_for(Quality.AUDIO_MP3)
    assert values(args, "-f") == ["ba/b"]
    assert "-x" in args
    assert values(args, "--audio-format") == ["mp3"]
    assert values(args, "--audio-quality") == ["0"]
    assert "-S" not in args
    assert "--merge-output-format" not in args


def test_download_args_rate_limit() -> None:
    assert values(args_for(Quality.BEST, 512000), "--limit-rate") == ["512000"]


def test_metadata_args() -> None:
    assert metadata_args("https://x.test/v") == [
        "-J",
        "--encoding",
        "utf-8",
        "--no-playlist",
        "--no-warnings",
        "https://x.test/v",
    ]


def test_parse_progress() -> None:
    assert parse_line("FP|1024|4096|NA|512.5|6") == ProgressEvent(1024, 4096, 512.5, 6)
    assert ProgressEvent(1024, 4096, None, None).fraction == 0.25


def test_parse_progress_estimate_and_na() -> None:
    assert parse_line("FP|10|NA|100.0|NA|None\n") == ProgressEvent(10, 100, None, None)
    event = parse_line("FP|10|NA|NA|NA|NA")
    assert event == ProgressEvent(10, None, None, None)
    assert isinstance(event, ProgressEvent) and event.fraction is None


def test_parse_processing() -> None:
    assert parse_line("FPPP") == ProcessingEvent()


def test_parse_file() -> None:
    assert parse_line("FPFILE|C:\\x\\a.mp4\r\n") == FileEvent(Path("C:\\x\\a.mp4"))


@pytest.mark.parametrize("line", ["", "[youtube] abc: Downloading webpage", "FPX|1"])
def test_parse_noise_returns_none(line: str) -> None:
    assert parse_line(line) is None


def test_parse_metadata() -> None:
    raw = '{"title":"T","extractor_key":"Youtube","thumbnail":"http://t"}'
    assert parse_metadata(raw) == Metadata("T", "Youtube", "http://t")
    assert parse_metadata('{"title":"T","extractor":"tiktok"}') == Metadata("T", "tiktok", None)


@pytest.mark.parametrize(
    ("stderr", "kind"),
    [
        ("ERROR: Unsupported URL: https://x", ErrorKind.UNSUPPORTED_URL),
        ("ERROR: Unable to extract video data", ErrorKind.EXTRACTION),
        ("ERROR: Sign in to confirm you're not a bot", ErrorKind.EXTRACTION),
        ("HTTP Error 403: Forbidden", ErrorKind.EXTRACTION),
        ("getaddrinfo failed", ErrorKind.NETWORK),
        ("The read operation timed out", ErrorKind.NETWORK),
        ("Connection reset by peer", ErrorKind.NETWORK),
        ("Unable to download webpage", ErrorKind.NETWORK),
        ("something odd", ErrorKind.UNKNOWN),
    ],
)
def test_classify_error(stderr: str, kind: ErrorKind) -> None:
    assert classify_error(stderr) is kind


def test_percent_in_title_is_escaped_in_output_template() -> None:
    item = new_item("https://x.test/v", Quality.BEST, Path("D:/media"), 0, NOW)
    args = download_args(item, "100% real", FFMPEG, None)
    assert values(args, "-o") == [str(Path("D:/media") / "100%% real.%(ext)s")]
