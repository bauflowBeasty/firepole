from datetime import UTC, datetime
from pathlib import Path

from firepole.domain.models import (
    CloseAction,
    DownloadItem,
    DownloadStatus,
    ErrorKind,
    Quality,
    Settings,
)
from firepole.domain.serialization import (
    item_from_dict,
    item_to_dict,
    settings_from_dict,
    settings_to_dict,
)

DEFAULT_DIR = Path("C:/Users/me/Videos/Firepole")


def full_item() -> DownloadItem:
    return DownloadItem(
        id="a" * 32,
        url="https://x.test/v",
        quality=Quality.P1080,
        output_dir=Path("D:/media"),
        order=7,
        created_at=datetime(2026, 12, 4, 20, 0, tzinfo=UTC),
        status=DownloadStatus.ERROR,
        title="Title",
        site="Youtube",
        thumbnail_url="https://x.test/t.jpg",
        scheduled_at=datetime(2026, 12, 5, 3, 0, tzinfo=UTC),
        output_base="Title (2)",
        progress=0.5,
        speed_bps=1000.0,
        eta_s=12,
        file_path=Path("D:/media/Title (2).mp4"),
        size_bytes=1234,
        error=ErrorKind.NETWORK,
        error_detail="timed out",
    )


def test_item_roundtrip() -> None:
    item = full_item()
    assert item_from_dict(item_to_dict(item)) == item


def test_settings_roundtrip() -> None:
    settings = Settings(
        download_dir=Path("D:/media"),
        default_quality=Quality.AUDIO_MP3,
        parallel_enabled=False,
        max_parallel=5,
        speed_limit_kbps=2048,
        close_action=CloseAction.TRAY,
        tray_notice_shown=True,
        language="es",
        start_with_windows=True,
        user_ytdlp_version="2026.12.01",
    )
    assert settings_from_dict(settings_to_dict(settings), DEFAULT_DIR) == settings


def test_settings_from_dict_ignores_unknown_and_fills_missing() -> None:
    assert settings_from_dict({"foo": 1}, DEFAULT_DIR) == Settings(download_dir=DEFAULT_DIR)


def test_settings_clamps_max_parallel() -> None:
    assert settings_from_dict({"max_parallel": 50}, DEFAULT_DIR).max_parallel == 10
    assert settings_from_dict({"max_parallel": 0}, DEFAULT_DIR).max_parallel == 1
