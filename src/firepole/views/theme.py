"""Colors and global look of the interface."""

import os

from qfluentwidgets import Theme, setTheme, setThemeColor

ACCENT_COLOR = "#4CC2FF"
ON_ACCENT_COLOR = "#002A3D"
PAUSED_COLOR = "#FCE100"
DONE_COLOR = "#6CCB5F"
ERROR_COLOR = "#FF99A4"
MUTED_TEXT_COLOR = "#A8A8A8"
SURFACE_COLOR = "#2B2B2B"
DIVIDER_COLOR = "#353535"
PLACEHOLDER_COLOR = "#3A3A3A"


def apply_theme() -> None:
    """Switch the whole interface to the dark theme with Firepole's accent color."""
    setTheme(Theme.DARK)
    setThemeColor(ACCENT_COLOR)


def animation_ms(duration: int) -> int:
    """Return an animation duration, or 0 when animations are disabled for tests.

    Args:
        duration: Normal duration in milliseconds.

    Returns:
        The duration to use.
    """
    return 0 if os.environ.get("FIREPOLE_NO_ANIMATIONS") else duration
