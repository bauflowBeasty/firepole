"""Downloads run as yt-dlp processes managed by ``QProcess``."""

import codecs
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QProcess

from firepole.domain.models import DownloadItem, ErrorKind
from firepole.services.ports import DownloadListener
from firepole.services.process_tools import kill_process_tree
from firepole.services.ytdlp_protocol import (
    FileEvent,
    ProcessingEvent,
    ProgressEvent,
    classify_error,
    download_args,
    parse_line,
)

STOP_TIMEOUT_MS = 5000
MAX_OUTPUT_CHARS = 20000


@dataclass(eq=False)
class _Job:
    process: QProcess
    buffer: str = ""
    decoder: codecs.IncrementalDecoder = field(
        default_factory=lambda: codecs.getincrementaldecoder("utf-8")(errors="replace")
    )
    output: str = ""
    file_path: Path | None = None
    stopping: bool = False
    seen_processing: bool = field(default=False)


class QtDownloader:
    """Runs one yt-dlp process per download and reports parsed events."""

    def __init__(self, command: Callable[[], list[str]], ffmpeg_dir: Path) -> None:
        """Create the downloader.

        Args:
            command: Program and leading arguments that run yt-dlp, for example
                ``["C:/app/tools/yt-dlp.exe"]``.
            ffmpeg_dir: Folder containing ffmpeg.exe and ffprobe.exe.
        """
        self._command = command
        self._ffmpeg_dir = ffmpeg_dir
        self._jobs: dict[str, _Job] = {}
        self._listener: DownloadListener | None = None

    def set_listener(self, listener: DownloadListener) -> None:
        """Choose who receives download events.

        Args:
            listener: Receiver of events.
        """
        self._listener = listener

    def start(self, item: DownloadItem, output_base: str, rate_bps: int | None) -> None:
        """Start or resume downloading an item.

        Args:
            item: Item to download.
            output_base: File name without extension.
            rate_bps: Speed limit in bytes per second, or ``None``.
        """
        if item.id in self._jobs:
            return
        process = QProcess()
        job = _Job(process)
        self._jobs[item.id] = job
        # yt-dlp writes progress to stdout but post-processing notices and errors to stderr.
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.readyReadStandardOutput.connect(lambda: self._read_output(item.id, job))
        process.finished.connect(lambda code, _status: self._finished(item.id, job, code))
        process.errorOccurred.connect(lambda error: self._error(item.id, job, error))
        args = download_args(item, output_base, self._ffmpeg_dir, rate_bps)
        command = self._command()
        process.start(command[0], [*command[1:], *args])

    def stop(self, item_id: str) -> None:
        """Stop a download on purpose without emitting events.

        Waits until the process tree is gone, so the partial file is released and the item can
        be started again right away.

        Args:
            item_id: Item to stop.
        """
        job = self._jobs.get(item_id)
        if job is None:
            return
        job.stopping = True
        pid = job.process.processId()
        if pid:
            kill_process_tree(pid)
        job.process.waitForFinished(STOP_TIMEOUT_MS)
        self._forget(item_id, job)

    def stop_all(self) -> None:
        """Stop every download and wait until their processes are gone."""
        for item_id in list(self._jobs):
            self.stop(item_id)

    def running_ids(self) -> set[str]:
        """Return the ids of items being downloaded."""
        return set(self._jobs)

    def process_id(self, item_id: str) -> int | None:
        """Return the operating system id of an item's process.

        Args:
            item_id: Item to look up.

        Returns:
            The process id, or ``None`` when not running.
        """
        job = self._jobs.get(item_id)
        return int(job.process.processId()) if job else None

    def _read_output(self, item_id: str, job: _Job) -> None:
        data = job.process.readAllStandardOutput().data()
        job.buffer += job.decoder.decode(bytes(data))
        *lines, job.buffer = job.buffer.split("\n")
        for line in lines:
            self._handle_line(item_id, job, line)

    def _handle_line(self, item_id: str, job: _Job, line: str) -> None:
        if job.stopping or self._listener is None:
            return
        event = parse_line(line)
        if event is None:
            job.output = (job.output + line + "\n")[-MAX_OUTPUT_CHARS:]
        elif isinstance(event, ProgressEvent):
            self._listener.download_progress(item_id, event)
        elif isinstance(event, ProcessingEvent) and not job.seen_processing:
            job.seen_processing = True
            self._listener.download_processing(item_id)
        elif isinstance(event, FileEvent):
            job.file_path = event.path

    def _finished(self, item_id: str, job: _Job, exit_code: int) -> None:
        if self._jobs.get(item_id) is not job:
            return
        if job.buffer:
            self._handle_line(item_id, job, job.buffer)
            job.buffer = ""
        self._forget(item_id, job)
        if job.stopping or self._listener is None:
            return
        if exit_code == 0 and job.file_path is not None:
            self._listener.download_finished(item_id, job.file_path)
        else:
            detail = job.output.strip() or f"yt-dlp exited with code {exit_code}"
            self._listener.download_failed(item_id, classify_error(detail), detail)

    def _error(self, item_id: str, job: _Job, error: QProcess.ProcessError) -> None:
        if error is not QProcess.ProcessError.FailedToStart or self._jobs.get(item_id) is not job:
            return
        self._forget(item_id, job)
        if self._listener is not None and not job.stopping:
            detail = f"Could not start {self._command()[0]}"
            self._listener.download_failed(item_id, ErrorKind.UNKNOWN, detail)

    def _forget(self, item_id: str, job: _Job) -> None:
        if self._jobs.get(item_id) is job:
            del self._jobs[item_id]
            job.process.deleteLater()
