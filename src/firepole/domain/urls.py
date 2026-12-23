"""Recognition of links that point to the same video."""

import re
from urllib.parse import parse_qsl, urlencode, urlsplit

_YOUTUBE_HOSTS = {"youtube.com", "music.youtube.com", "youtu.be"}
_YOUTUBE_PATH_ID = re.compile(r"^/(?:shorts|live|embed)/([\w-]+)")
_TRACKING = re.compile(
    r"^(?:utm_\w+|si|t|start|feature|pp|igsh|igshid|is_from_webapp|sender_device|share_\w+"
    r"|fbclid|gclid|ref|ref_src|s|_r|_t)$"
)


def split_links(text: str) -> list[str]:
    """Split pasted text into separate links.

    Args:
        text: One or more links separated by spaces or line breaks.

    Returns:
        The links in the order they were pasted.
    """
    return text.split()


def canonical_url(url: str) -> str:
    """Reduce a link to a form that is equal for every link to the same video.

    Args:
        url: Link pasted by the user.

    Returns:
        A comparison key; not meant to be opened.
    """
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    query = parse_qsl(parts.query, keep_blank_values=True)
    if host in _YOUTUBE_HOSTS:
        video_id = _youtube_id(host, parts.path, dict(query))
        if video_id:
            return f"youtube:{video_id}"
    kept = sorted((k, v) for k, v in query if not _TRACKING.match(k.lower()))
    path = parts.path.rstrip("/")
    return f"{host}{path}?{urlencode(kept)}" if kept else f"{host}{path}"


def _youtube_id(host: str, path: str, query: dict[str, str]) -> str | None:
    if host == "youtu.be":
        return path.strip("/").split("/")[0] or None
    if path == "/watch":
        return query.get("v")
    match = _YOUTUBE_PATH_ID.match(path)
    return match.group(1) if match else None
