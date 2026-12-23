"""Composition root: creates and wires every service, view and presenter."""

import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from firepole.presenters.queue_presenter import FileOps, Notifier, QueuePresenter
from firepole.presenters.settings_presenter import SettingsPresenter
from firepole.presenters.shell_presenter import ShellPresenter
from firepole.services import files
from firepole.services.autostart import WindowsAutostart
from firepole.services.paths import (
    YTDLP_EXE,
    AppPaths,
    default_app_paths,
    default_download_dir,
)
from firepole.services.qt_downloader import QtDownloader
from firepole.services.qt_metadata import QtMetadataFetcher
from firepole.services.qt_platform import ExplorerRevealer, QtClock, QtTicker
from firepole.services.qt_tool_updater import QtToolUpdater
from firepole.services.repositories import JsonFile, JsonQueueRepository
from firepole.services.settings_store import SettingsStore
from firepole.services.single_instance import SingleInstance, default_instance_key
from firepole.views.i18n import available_languages, install_translators
from firepole.views.main_window import MainWindow
from firepole.views.queue_page import create_queue_pages
from firepole.views.settings_page import SettingsPage
from firepole.views.shell_view import QtShellView
from firepole.views.theme import apply_theme
from firepole.views.tray import Tray

ICON_FILE = Path(__file__).resolve().parent / "resources" / "firepole.png"


class _NotifierRelay:
    """Lets the queue presenter notify the shell presenter, which is created after it."""

    def __init__(self) -> None:
        self.target: Notifier | None = None

    def download_finished(self, title: str) -> None:
        if self.target is not None:
            self.target.download_finished(title)


@dataclass
class Application:
    """The running app's main objects, kept alive for the lifetime of the process."""

    window: MainWindow
    queue_presenter: QueuePresenter
    shell_presenter: ShellPresenter
    settings_presenter: SettingsPresenter
    single_instance: SingleInstance
    services: tuple[object, ...]


def build(
    app: QApplication, minimized: bool, paths: AppPaths, instance_key: str
) -> Application | None:
    """Create and start every part of Firepole.

    Args:
        app: The application object.
        minimized: Whether to start hidden in the tray.
        paths: App folders.
        instance_key: Name of the single-instance guard.

    Returns:
        The running app, or ``None`` when another instance is already running and was asked to
        show itself.
    """
    single_instance = SingleInstance(instance_key)
    if not single_instance.try_acquire():
        return None

    store = SettingsStore(JsonFile(paths.settings_file), default_download_dir())
    install_translators(app, store.get().language, paths.translations_dir())
    apply_theme()

    def ytdlp_command() -> list[str]:
        return [str(paths.ytdlp_exe(store.get().user_ytdlp_version))]

    downloader = QtDownloader(ytdlp_command, paths.bundled_tools_dir)
    metadata = QtMetadataFetcher(ytdlp_command)
    ticker = QtTicker()
    frozen_exe = Path(sys.executable) if getattr(sys, "frozen", False) else None
    autostart = WindowsAutostart(frozen_exe)
    updater = QtToolUpdater(paths, store)

    icon = QIcon(str(ICON_FILE))
    app.setWindowIcon(icon)
    window = MainWindow(icon)
    queue_view, queue_pages = create_queue_pages(window)
    settings_page = SettingsPage()
    window.add_pages(queue_pages, settings_page)
    tray = Tray(icon, window)
    shell_view = QtShellView(window, tray, single_instance.release)

    relay = _NotifierRelay()
    queue_presenter = QueuePresenter(
        queue_view,
        JsonQueueRepository(JsonFile(paths.queue_file)),
        store,
        downloader,
        metadata,
        QtClock(),
        ticker,
        ExplorerRevealer(),
        relay,
        FileOps(files.existing_names, files.delete_partials, files.ensure_folder),
    )
    shell_presenter = ShellPresenter(shell_view, store, queue_presenter)
    relay.target = shell_presenter

    def ytdlp_version() -> str | None:
        in_use = paths.ytdlp_exe(store.get().user_ytdlp_version)
        if in_use == paths.user_tools_dir / YTDLP_EXE:
            return store.get().user_ytdlp_version
        return paths.bundled_ytdlp_version()

    settings_presenter = SettingsPresenter(
        settings_page,
        store,
        updater,
        autostart,
        available_languages(paths.translations_dir()),
        ytdlp_version,
        shell_presenter.restart_requested,
    )

    queue_view.set_actions(queue_presenter)
    settings_page.set_actions(settings_presenter)
    tray.set_actions(shell_presenter)
    window.close_requested.connect(shell_presenter.close_requested)
    single_instance.set_on_activate(shell_presenter.second_instance_started)
    store.subscribe(queue_presenter)
    store.subscribe(_SettingsPageRefresher(settings_presenter))
    app.aboutToQuit.connect(queue_presenter.shutdown)
    app.aboutToQuit.connect(updater.cancel)

    if store.get().start_with_windows and autostart.is_supported():
        # Re-register so the entry follows the executable if the folder was moved.
        try:
            autostart.set_enabled(True)
        except OSError:
            pass

    settings_presenter.start()
    shell_presenter.start(minimized)
    queue_presenter.start()
    return Application(
        window,
        queue_presenter,
        shell_presenter,
        settings_presenter,
        single_instance,
        (downloader, metadata, ticker, updater, tray, shell_view),
    )


class _SettingsPageRefresher:
    """Keeps the settings page in step when settings change elsewhere, such as the footer."""

    def __init__(self, presenter: SettingsPresenter) -> None:
        self._presenter = presenter

    def settings_changed(self, _settings: object) -> None:
        self._presenter.start()


def run(minimized: bool) -> int:
    """Start Firepole and run until it quits.

    Args:
        minimized: Whether to start hidden in the tray.

    Returns:
        The process exit code.
    """
    app = QApplication(sys.argv)
    app.setApplicationName("Firepole")
    app.setQuitOnLastWindowClosed(False)
    application = build(app, minimized, default_app_paths(), default_instance_key())
    if application is None:
        return 0
    return app.exec()
