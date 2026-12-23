"""File system helpers for download folders."""

from pathlib import Path

from firepole.domain.naming import is_partial_of


def existing_names(folder: Path) -> list[str]:
    """List the file names in a folder.

    Args:
        folder: Folder to inspect.

    Returns:
        The names, or an empty list when the folder does not exist.
    """
    if not folder.is_dir():
        return []
    return [p.name for p in folder.iterdir()]


def delete_partials(folder: Path, base: str) -> int:
    """Delete the unfinished files of one download.

    Files that are locked or already gone are skipped.

    Args:
        folder: Download folder.
        base: Base name assigned to the download.

    Returns:
        How many files were deleted.
    """
    deleted = 0
    for name in existing_names(folder):
        if is_partial_of(base, name):
            try:
                (folder / name).unlink()
                deleted += 1
            except OSError:
                pass
    return deleted


def ensure_folder(folder: Path) -> None:
    """Create a folder and its parents if needed.

    Args:
        folder: Folder to create.

    Raises:
        OSError: The folder cannot be created.
    """
    folder.mkdir(parents=True, exist_ok=True)
