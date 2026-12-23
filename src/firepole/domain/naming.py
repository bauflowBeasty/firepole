"""Safe Windows file names for downloads and recognition of their partial files."""

import re
from collections.abc import Iterable
from pathlib import Path

MAX_TITLE_LENGTH = 150
MIN_TITLE_LENGTH = 20
MAX_PATH_LENGTH = 250
# Room for " (99)" plus the longest partial suffix yt-dlp adds, such as ".f999.webm.part".
SUFFIX_RESERVE = 30
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_SPACES = re.compile(r" {2,}")
_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10)}
_PARTIAL_SUFFIX = (
    r"(?:\.part"
    r"|\.temp\.\w+"
    r"|(?:\.f\d+)?\.\w+\.(?:part|ytdl)"
    r"|\.f\d+\.\w+"
    r"|\.\w+\.part-Frag\d+(?:\.part)?)"
)


def sanitize_title(
    title: str | None, fallback: str = "video", max_length: int = MAX_TITLE_LENGTH
) -> str:
    """Turn a video title into a valid Windows file name without extension.

    Args:
        title: Title reported by the site, possibly empty.
        fallback: Name used when nothing valid remains.
        max_length: Longest name allowed.

    Returns:
        A name without reserved characters, reserved device names or trailing dots, at most
        ``max_length`` characters long.
    """
    name = _SPACES.sub(" ", _INVALID.sub("_", title or ""))
    name = name[:max_length].strip().rstrip(". ")
    if not name:
        return fallback
    # Windows reads "NUL.txt" or "Aux. Movie" as the device: only the part before a dot counts.
    if name.split(".")[0].rstrip(" ").upper() in _RESERVED:
        name = f"_{name}"[:max_length].rstrip(". ")
    return name


def max_title_length(folder: Path) -> int:
    """Longest title that keeps every file of a download inside the Windows path limit.

    Args:
        folder: Folder the download is saved to.

    Returns:
        Between 20 and 150 characters.
    """
    room = MAX_PATH_LENGTH - len(str(folder)) - 1 - SUFFIX_RESERVE
    return max(MIN_TITLE_LENGTH, min(MAX_TITLE_LENGTH, room))


def unique_base(title: str, existing_names: Iterable[str]) -> str:
    """Find a base name that no existing file in the folder uses.

    Args:
        title: Sanitized title.
        existing_names: File names already present in the target folder.

    Returns:
        ``title``, or ``title (2)``, ``title (3)`` and so on, compared case-insensitively.
    """
    taken = [n.lower() for n in existing_names]
    candidate = title
    counter = 2
    while any(n.startswith(f"{candidate.lower()}.") for n in taken):
        candidate = f"{title} ({counter})"
        counter += 1
    return candidate


def is_partial_of(base: str, file_name: str) -> bool:
    """Tell whether a file is an unfinished piece of the download with the given base name.

    Args:
        base: Base name assigned to the download.
        file_name: Name of a file in the download folder.

    Returns:
        True only for yt-dlp partial, fragment, temporary and unmerged format files of exactly
        this base name; never for a finished file.
    """
    pattern = re.escape(base) + _PARTIAL_SUFFIX
    return re.fullmatch(pattern, file_name, flags=re.IGNORECASE) is not None
