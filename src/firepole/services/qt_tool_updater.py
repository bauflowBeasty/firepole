"""Updates the user's copy of yt-dlp with its built-in updater."""

import shutil
from collections.abc import Callable

from PySide6.QtCore import QProcess

from firepole.services.paths import YTDLP_EXE, AppPaths
from firepole.services.ports import UpdateResult
from firepole.services.process_tools import kill_process_tree
from firepole.services.settings_store import SettingsStore

UPDATE_TIMEOUT_MS = 120000


class QtToolUpdater:
    """Copies the bundled yt-dlp to the user's data folder once and updates that copy."""

    def __init__(self, paths: AppPaths, store: SettingsStore) -> None:
        """Create the updater.

        Args:
            paths: App folders.
            store: Settings where the updated version is recorded.
        """
        self._paths = paths
        self._store = store
        self._process: QProcess | None = None

    def update(self, on_done: Callable[[UpdateResult], None]) -> None:
        """Update yt-dlp in the background.

        Args:
            on_done: Called with the outcome.
        """
        if self._process is not None:
            return
        target = self._paths.user_tools_dir / YTDLP_EXE
        source = self._paths.ytdlp_exe(self._store.get().user_ytdlp_version)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if source != target:
                shutil.copy2(source, target)
        except OSError as error:
            on_done(UpdateResult(False, None, str(error)))
            return
        self._run(str(target), ["-U"], lambda ok, out: self._after_update(ok, out, on_done))

    def cancel(self) -> None:
        """Stop an update in progress and wait until its process is gone; nothing is reported."""
        process = self._process
        if process is None:
            return
        self._process = None
        process.finished.disconnect()
        pid = process.processId()
        if pid:
            kill_process_tree(pid)
        process.waitForFinished(5000)
        process.deleteLater()

    def _after_update(self, ok: bool, output: str, on_done: Callable[[UpdateResult], None]) -> None:
        if not ok:
            on_done(UpdateResult(False, None, output))
            return
        target = str(self._paths.user_tools_dir / YTDLP_EXE)
        self._run(target, ["--version"], lambda ok2, out: self._after_version(ok2, out, on_done))

    def _after_version(
        self, ok: bool, output: str, on_done: Callable[[UpdateResult], None]
    ) -> None:
        version = output.strip().splitlines()[-1].strip() if ok and output.strip() else None
        if version is None:
            on_done(UpdateResult(False, None, output))
            return
        self._store.update(user_ytdlp_version=version)
        on_done(UpdateResult(True, version, ""))

    def _run(self, program: str, args: list[str], done: Callable[[bool, str], None]) -> None:
        process = QProcess()
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process = process

        def finished(code: int, _status: QProcess.ExitStatus) -> None:
            output = bytes(process.readAll().data()).decode("utf-8", errors="replace")
            self._process = None
            process.deleteLater()
            done(code == 0, output)

        def failed(error: QProcess.ProcessError) -> None:
            if error is QProcess.ProcessError.FailedToStart:
                self._process = None
                process.deleteLater()
                done(False, f"Could not start {program}")

        process.finished.connect(finished)
        process.errorOccurred.connect(failed)
        process.start(program, args)
