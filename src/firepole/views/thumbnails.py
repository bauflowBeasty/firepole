"""Downloads and caches video thumbnails."""

from collections.abc import Callable

from PySide6.QtCore import QUrl
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest


class ThumbnailLoader:
    """Fetches thumbnail images once and shares them between rows."""

    def __init__(self) -> None:
        """Create the loader."""
        self._manager: QNetworkAccessManager | None = None
        self._cache: dict[str, QPixmap] = {}
        self._waiting: dict[str, list[Callable[[QPixmap], None]]] = {}

    def load(self, url: str, callback: Callable[[QPixmap], None]) -> None:
        """Deliver the image at ``url`` to ``callback`` when available.

        Failed downloads are ignored; the row keeps its placeholder.

        Args:
            url: Thumbnail address.
            callback: Receives the image.
        """
        cached = self._cache.get(url)
        if cached is not None:
            callback(cached)
            return
        if url in self._waiting:
            self._waiting[url].append(callback)
            return
        self._waiting[url] = [callback]
        if self._manager is None:
            self._manager = QNetworkAccessManager()
        reply = self._manager.get(QNetworkRequest(QUrl(url)))
        reply.finished.connect(lambda: self._finished(url, reply))

    def _finished(self, url: str, reply: QNetworkReply) -> None:
        callbacks = self._waiting.pop(url, [])
        pixmap = QPixmap()
        if reply.error() == QNetworkReply.NetworkError.NoError:
            pixmap.loadFromData(reply.readAll())
        reply.deleteLater()
        if pixmap.isNull():
            return
        self._cache[url] = pixmap
        for callback in callbacks:
            callback(pixmap)
