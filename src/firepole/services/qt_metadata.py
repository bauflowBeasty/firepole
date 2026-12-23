"""Link details read with ``yt-dlp -J`` in background processes."""

from collections.abc import Callable

from PySide6.QtCore import QProcess

from firepole.domain.models import ErrorKind
from firepole.services.ports import MetadataListener
from firepole.services.process_tools import kill_process_tree
from firepole.services.ytdlp_protocol import classify_error, metadata_args, parse_metadata


class QtMetadataFetcher:
    """Runs one yt-dlp process per link to read its title, site and thumbnail."""

    def __init__(self, command: Callable[[], list[str]]) -> None:
        """Create the fetcher.

        Args:
            command: Returns the program and leading arguments that run yt-dlp; asked on every
                start so an updated yt-dlp is used right away.
        """
        self._command = command
        self._processes: dict[str, QProcess] = {}
        self._listener: MetadataListener | None = None

    def set_listener(self, listener: MetadataListener) -> None:
        """Choose who receives metadata events.

        Args:
            listener: Receiver of events.
        """
        self._listener = listener

    def fetch(self, item_id: str, url: str) -> None:
        """Start reading the details of a link.

        Args:
            item_id: Item the link belongs to.
            url: Link to inspect.
        """
        if item_id in self._processes:
            return
        process = QProcess()
        self._processes[item_id] = process
        process.finished.connect(lambda code, _status: self._finished(item_id, process, code))
        process.errorOccurred.connect(lambda error: self._error(item_id, process, error))
        command = self._command()
        process.start(command[0], [*command[1:], *metadata_args(url)])

    def cancel(self, item_id: str) -> None:
        """Stop reading the details of a link without emitting events.

        Args:
            item_id: Item to cancel.
        """
        process = self._processes.pop(item_id, None)
        if process is None:
            return
        pid = process.processId()
        if pid:
            kill_process_tree(pid)
        process.waitForFinished(2000)
        process.deleteLater()

    def cancel_all(self) -> None:
        """Stop reading the details of every link and wait until their processes are gone."""
        for item_id in list(self._processes):
            self.cancel(item_id)

    def _finished(self, item_id: str, process: QProcess, exit_code: int) -> None:
        if self._processes.get(item_id) is not process:
            return
        del self._processes[item_id]
        stdout = bytes(process.readAllStandardOutput().data()).decode("utf-8", errors="replace")
        stderr = bytes(process.readAllStandardError().data()).decode("utf-8", errors="replace")
        process.deleteLater()
        if self._listener is None:
            return
        if exit_code == 0:
            try:
                self._listener.metadata_ready(item_id, parse_metadata(stdout))
                return
            except ValueError:
                stderr = stderr or "yt-dlp returned unreadable details"
        detail = stderr.strip() or f"yt-dlp exited with code {exit_code}"
        self._listener.metadata_failed(item_id, classify_error(detail), detail)

    def _error(self, item_id: str, process: QProcess, error: QProcess.ProcessError) -> None:
        if error is not QProcess.ProcessError.FailedToStart:
            return
        if self._processes.get(item_id) is not process:
            return
        del self._processes[item_id]
        process.deleteLater()
        if self._listener is not None:
            detail = f"Could not start {self._command()[0]}"
            self._listener.metadata_failed(item_id, ErrorKind.UNKNOWN, detail)
