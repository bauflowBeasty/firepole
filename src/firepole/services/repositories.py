"""JSON persistence for the queue and settings."""

import json
import os
import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

from firepole.domain.models import DownloadItem
from firepole.domain.serialization import item_from_dict, item_to_dict

QUEUE_FORMAT_VERSION = 1


class JsonFile:
    """A JSON document on disk written atomically and recovered from corruption."""

    def __init__(self, path: Path) -> None:
        """Create the accessor.

        Args:
            path: Location of the document.
        """
        self.path = path

    def read(self) -> Any | None:
        """Read the document.

        A document that cannot be decoded or parsed is renamed to ``<name>.bak`` so the user's
        data is kept for inspection, and the app starts with defaults.

        Returns:
            The parsed content, or ``None`` when missing, unreadable or corrupt.
        """
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except ValueError:
            os.replace(self.path, self._backup_path())
            return None
        except OSError:
            return None

    def backup(self) -> None:
        """Copy the document to ``<name>.bak`` before content that could not be used is lost."""
        try:
            shutil.copy2(self.path, self._backup_path())
        except OSError:
            pass

    def _backup_path(self) -> Path:
        return self.path.with_name(self.path.name + ".bak")

    def write(self, data: Any) -> None:
        """Replace the document without leaving a half-written file behind.

        Args:
            data: JSON-compatible content.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(self.path.name + ".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, self.path)


class QueueRepository(Protocol):
    """Storage for the download queue."""

    def load(self) -> list[DownloadItem]:
        """Return every stored item."""
        ...

    def save(self, items: Sequence[DownloadItem]) -> None:
        """Replace the stored items."""
        ...


class JsonQueueRepository:
    """Queue storage in a versioned JSON document."""

    def __init__(self, file: JsonFile) -> None:
        """Create the repository.

        Args:
            file: Document holding the queue.
        """
        self._file = file

    def load(self) -> list[DownloadItem]:
        """Return the stored items, skipping any that cannot be read.

        Returns:
            The items in stored order.
        """
        data = self._file.read()
        if data is None:
            return []
        if (
            not isinstance(data, dict)
            or data.get("version") != QUEUE_FORMAT_VERSION
            or not isinstance(data.get("items"), list)
        ):
            self._file.backup()
            return []
        items = []
        for raw in data["items"]:
            try:
                items.append(item_from_dict(raw))
            except KeyError, TypeError, ValueError:
                continue
        if len(items) < len(data["items"]):
            self._file.backup()
        return items

    def save(self, items: Sequence[DownloadItem]) -> None:
        """Replace the stored items.

        Args:
            items: Every item in the queue.
        """
        self._file.write(
            {"version": QUEUE_FORMAT_VERSION, "items": [item_to_dict(i) for i in items]}
        )
