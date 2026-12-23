"""Conversion of domain objects to and from JSON-compatible dictionaries."""

from dataclasses import fields
from datetime import datetime
from pathlib import Path
from typing import Any

from firepole.domain.models import (
    CloseAction,
    DownloadItem,
    DownloadStatus,
    ErrorKind,
    Quality,
    Settings,
)

MIN_PARALLEL = 1
MAX_PARALLEL = 10


def _date_out(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _date_in(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _path_in(value: Any) -> Path | None:
    return Path(value) if value else None


def item_to_dict(item: DownloadItem) -> dict[str, Any]:
    """Convert a queue entry to a JSON-compatible dictionary.

    Args:
        item: The entry to convert.

    Returns:
        A dictionary with dates as ISO 8601 strings and paths as strings.
    """
    return {
        "id": item.id,
        "url": item.url,
        "quality": item.quality.value,
        "output_dir": str(item.output_dir),
        "order": item.order,
        "created_at": _date_out(item.created_at),
        "status": item.status.value,
        "title": item.title,
        "site": item.site,
        "thumbnail_url": item.thumbnail_url,
        "scheduled_at": _date_out(item.scheduled_at),
        "output_base": item.output_base,
        "progress": item.progress,
        "speed_bps": item.speed_bps,
        "eta_s": item.eta_s,
        "file_path": str(item.file_path) if item.file_path else None,
        "size_bytes": item.size_bytes,
        "error": item.error.value if item.error else None,
        "error_detail": item.error_detail,
    }


def item_from_dict(data: dict[str, Any]) -> DownloadItem:
    """Rebuild a queue entry from :func:`item_to_dict` output.

    Args:
        data: The stored dictionary.

    Returns:
        The rebuilt entry.

    Raises:
        KeyError: A required field is missing.
        ValueError: A field has an invalid value.
    """
    created_at = _date_in(data["created_at"])
    if created_at is None:
        raise ValueError("created_at is required")
    return DownloadItem(
        id=str(data["id"]),
        url=str(data["url"]),
        quality=Quality(data["quality"]),
        output_dir=Path(data["output_dir"]),
        order=int(data["order"]),
        created_at=created_at,
        status=DownloadStatus(data.get("status", DownloadStatus.FETCHING)),
        title=data.get("title"),
        site=data.get("site"),
        thumbnail_url=data.get("thumbnail_url"),
        scheduled_at=_date_in(data.get("scheduled_at")),
        output_base=data.get("output_base"),
        progress=float(data.get("progress", 0.0)),
        speed_bps=data.get("speed_bps"),
        eta_s=data.get("eta_s"),
        file_path=_path_in(data.get("file_path")),
        size_bytes=data.get("size_bytes"),
        error=ErrorKind(data["error"]) if data.get("error") else None,
        error_detail=str(data.get("error_detail", "")),
    )


def settings_to_dict(settings: Settings) -> dict[str, Any]:
    """Convert settings to a JSON-compatible dictionary.

    Args:
        settings: The settings to convert.

    Returns:
        A dictionary with enums as their values and paths as strings.
    """
    return {
        "download_dir": str(settings.download_dir),
        "default_quality": settings.default_quality.value,
        "parallel_enabled": settings.parallel_enabled,
        "max_parallel": settings.max_parallel,
        "speed_limit_kbps": settings.speed_limit_kbps,
        "close_action": settings.close_action.value,
        "tray_notice_shown": settings.tray_notice_shown,
        "language": settings.language,
        "start_with_windows": settings.start_with_windows,
        "user_ytdlp_version": settings.user_ytdlp_version,
    }


def settings_from_dict(data: dict[str, Any], default_download_dir: Path) -> Settings:
    """Rebuild settings, tolerating missing, unknown or invalid fields.

    Args:
        data: The stored dictionary.
        default_download_dir: Folder used when none is stored.

    Returns:
        Settings where every missing or invalid field has its default value.
    """
    defaults = Settings(download_dir=default_download_dir)
    known = {f.name for f in fields(Settings)}
    values = {k: v for k, v in data.items() if k in known}
    converters: dict[str, Any] = {
        "download_dir": Path,
        "default_quality": Quality,
        "parallel_enabled": bool,
        "max_parallel": lambda v: min(MAX_PARALLEL, max(MIN_PARALLEL, int(v))),
        "speed_limit_kbps": lambda v: int(v) if v else None,
        "close_action": CloseAction,
        "tray_notice_shown": bool,
        "language": str,
        "start_with_windows": bool,
        "user_ytdlp_version": lambda v: str(v) if v else None,
    }
    result = {}
    for name, raw in values.items():
        try:
            result[name] = converters[name](raw)
        except TypeError, ValueError:
            result[name] = getattr(defaults, name)
    return Settings(
        **{f.name: result.get(f.name, getattr(defaults, f.name)) for f in fields(Settings)}
    )
