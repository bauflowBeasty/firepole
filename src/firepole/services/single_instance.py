"""Keeps one running instance per user and wakes it when the app is launched again."""

import getpass
from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QDeadlineTimer, QEventLoop
from PySide6.QtNetwork import QLocalServer, QLocalSocket

CONNECT_TIMEOUT_MS = 500
ACTIVATE_MESSAGE = b"show"


def default_instance_key() -> str:
    """Return the per-user key that identifies the running instance."""
    return f"firepole-{getpass.getuser()}"


class SingleInstance:
    """A local server that answers later launches of the app."""

    def __init__(self, key: str) -> None:
        """Create the guard.

        Args:
            key: Name shared by every instance of this user.
        """
        self._key = key
        self._server: QLocalServer | None = None
        self._on_activate: Callable[[], None] = lambda: None

    def set_on_activate(self, callback: Callable[[], None]) -> None:
        """Choose what happens when another launch asks this instance to show itself.

        Args:
            callback: Function to call.
        """
        self._on_activate = callback

    def try_acquire(self) -> bool:
        """Become the running instance, or wake the one already running.

        Returns:
            True when this process is the only instance; False when another instance was
            asked to show itself and this process should exit.
        """
        if self._wake_existing():
            return False
        # A crashed instance can leave a stale pipe name behind; remove it before listening.
        QLocalServer.removeServer(self._key)
        server = QLocalServer()
        server.newConnection.connect(self._accept)
        if not server.listen(self._key):
            # Another launch won the race to listen, as when autostart and a double-click coincide.
            return not self._wake_existing()
        self._server = server
        return True

    def _wake_existing(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._key)
        if not socket.waitForConnected(CONNECT_TIMEOUT_MS):
            return False
        socket.write(ACTIVATE_MESSAGE)
        # Pipe writes complete asynchronously; destroying the socket earlier drops the message.
        deadline = QDeadlineTimer(CONNECT_TIMEOUT_MS)
        while socket.bytesToWrite() and not deadline.hasExpired():
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 20)
        socket.disconnectFromServer()
        return True

    def release(self) -> None:
        """Stop answering other launches."""
        if self._server is not None:
            self._server.close()
            self._server = None

    def _accept(self) -> None:
        assert self._server is not None
        connection = self._server.nextPendingConnection()
        connection.readyRead.connect(lambda: self._read(connection))
        connection.disconnected.connect(connection.deleteLater)

    def _read(self, connection: QLocalSocket) -> None:
        if bytes(connection.readAll().data()) == ACTIVATE_MESSAGE:
            self._on_activate()
