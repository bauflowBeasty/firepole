"""The settings page."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QFileDialog, QVBoxLayout, QWidget
from qfluentwidgets import (
    ComboBox,
    FluentIcon,
    IndeterminateProgressRing,
    InfoBar,
    InfoBarPosition,
    MessageBox,
    PushButton,
    PushSettingCard,
    SettingCard,
    SettingCardGroup,
    SmoothScrollArea,
    SwitchButton,
    TitleLabel,
)

from firepole import __version__
from firepole.domain.models import CloseAction, Quality, Settings
from firepole.services.ports import UpdateResult
from firepole.views import texts

LANGUAGE_NAMES = {"en": "English", "es": "Español"}


class SettingsActions(Protocol):
    """User actions the settings page forwards; implemented by the settings presenter."""

    def set_download_dir(self, folder: Path) -> None:
        """Change the default folder."""
        ...

    def set_default_quality(self, quality: Quality) -> None:
        """Change the default quality."""
        ...

    def set_close_completely(self, enabled: bool) -> None:
        """Choose what the close button does."""
        ...

    def set_language(self, code: str) -> None:
        """Change the language."""
        ...

    def set_start_with_windows(self, enabled: bool) -> None:
        """Turn autostart on or off."""
        ...

    def update_ytdlp(self) -> None:
        """Update the download engine."""
        ...


class SettingsPage(QWidget):
    """Shows every setting grouped by topic."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create the page.

        Args:
            parent: Parent widget.
        """
        super().__init__(parent)
        self.setObjectName("settingsPage")
        self._actions: SettingsActions | None = None
        self._folder = Path()

        content = QWidget()
        content.setObjectName("settingsContent")
        content.setStyleSheet("#settingsContent { background: transparent; }")

        downloads = SettingCardGroup(self.tr("Downloads"), content)
        self.folder_card = PushSettingCard(
            self.tr("Choose folder"), FluentIcon.FOLDER, self.tr("Download folder"), "", downloads
        )
        self.folder_card.clicked.connect(self._choose_folder)
        self.quality_card = SettingCard(
            FluentIcon.VIDEO,
            self.tr("Default quality"),
            self.tr("Used for new links unless you pick another one."),
            downloads,
        )
        self.quality_box = ComboBox(self.quality_card)
        for quality in Quality:
            self.quality_box.addItem(texts.quality_label(quality), userData=quality)
        self._add_to_card(self.quality_card, self.quality_box)
        downloads.addSettingCards([self.folder_card, self.quality_card])

        window = SettingCardGroup(self.tr("Window"), content)
        self.close_card = SettingCard(
            FluentIcon.CLOSE,
            self.tr("Quit completely when closing the window"),
            self.tr("When off, Firepole keeps running next to the clock."),
            window,
        )
        self.close_switch = SwitchButton(self.close_card)
        self._add_to_card(self.close_card, self.close_switch)
        self.autostart_card = SettingCard(
            FluentIcon.POWER_BUTTON, self.tr("Open when Windows starts"), "", window
        )
        self.autostart_switch = SwitchButton(self.autostart_card)
        self._add_to_card(self.autostart_card, self.autostart_switch)
        for switch in (self.close_switch, self.autostart_switch):
            switch.setOnText(self.tr("On"))
            switch.setOffText(self.tr("Off"))
        window.addSettingCards([self.close_card, self.autostart_card])

        language = SettingCardGroup(self.tr("Language"), content)
        self.language_card = SettingCard(
            FluentIcon.LANGUAGE,
            self.tr("Interface language"),
            self.tr("Applies after restarting Firepole."),
            language,
        )
        self.language_box = ComboBox(self.language_card)
        self._add_to_card(self.language_card, self.language_box)
        language.addSettingCard(self.language_card)

        engine = SettingCardGroup(self.tr("Download engine"), content)
        self.engine_card = SettingCard(FluentIcon.UPDATE, "yt-dlp", "", engine)
        self.update_ring = IndeterminateProgressRing(self.engine_card)
        self.update_ring.setFixedSize(20, 20)
        self.update_ring.setStrokeWidth(3)
        self.update_ring.hide()
        self.update_button = PushButton(self.tr("Update download engine"), self.engine_card)
        self.engine_card.hBoxLayout.addWidget(self.update_ring, 0, Qt.AlignmentFlag.AlignRight)
        self.engine_card.hBoxLayout.addSpacing(8)
        self._add_to_card(self.engine_card, self.update_button)
        engine.addSettingCard(self.engine_card)

        about = SettingCardGroup(self.tr("About"), content)
        self.about_card = SettingCard(
            FluentIcon.INFO,
            f"Firepole {__version__}",
            self.tr("Free software under the GPL-3.0 license. Uses yt-dlp and FFmpeg."),
            about,
        )
        about.addSettingCard(self.about_card)

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(24)
        for group in (downloads, window, language, engine, about):
            content_layout.addWidget(group)
        content_layout.addStretch(1)

        scroll = SmoothScrollArea(self)
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("SmoothScrollArea { background: transparent; border: none; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(16)
        layout.addWidget(TitleLabel(self.tr("Settings"), self))
        layout.addWidget(scroll, 1)

    @staticmethod
    def _add_to_card(card: SettingCard, widget: QWidget) -> None:
        card.hBoxLayout.addWidget(widget, 0, Qt.AlignmentFlag.AlignRight)
        card.hBoxLayout.addSpacing(16)

    def set_actions(self, actions: SettingsActions) -> None:
        """Forward this page's user actions to ``actions``.

        Args:
            actions: Receiver of user actions.
        """
        self._actions = actions
        self.quality_box.currentIndexChanged.connect(
            lambda _i: actions.set_default_quality(self.quality_box.currentData())
        )
        self.close_switch.checkedChanged.connect(actions.set_close_completely)
        self.autostart_switch.checkedChanged.connect(actions.set_start_with_windows)
        self.language_box.currentIndexChanged.connect(
            lambda _i: actions.set_language(self.language_box.currentData())
        )
        self.update_button.clicked.connect(actions.update_ytdlp)

    def show_settings(
        self,
        settings: Settings,
        languages: Sequence[str],
        autostart_supported: bool,
        ytdlp_version: str | None,
    ) -> None:
        """Show every setting without emitting change signals."""
        widgets = (self.quality_box, self.close_switch, self.autostart_switch, self.language_box)
        blockers = [QSignalBlocker(w) for w in widgets]
        self._folder = settings.download_dir
        self.folder_card.setContent(str(settings.download_dir))
        self.quality_box.setCurrentIndex(self.quality_box.findData(settings.default_quality))
        self.close_switch.setChecked(settings.close_action is CloseAction.QUIT)
        self.autostart_switch.setChecked(settings.start_with_windows and autostart_supported)
        self.autostart_switch.setEnabled(autostart_supported)
        self.autostart_card.setContent(
            self.tr("Starts minimized next to the clock.")
            if autostart_supported
            else self.tr("Available in the packaged app")
        )
        self.language_box.clear()
        for code in languages:
            self.language_box.addItem(LANGUAGE_NAMES.get(code, code), userData=code)
        self.language_box.setCurrentIndex(max(0, self.language_box.findData(settings.language)))
        self.engine_card.setContent(
            self.tr("Version {version}").format(version=ytdlp_version)
            if ytdlp_version
            else self.tr("Version unknown")
        )
        del blockers

    def show_update_running(self) -> None:
        """Show that the download engine is updating."""
        self.update_button.setEnabled(False)
        self.update_ring.show()

    def show_update_result(self, result: UpdateResult) -> None:
        """Show how the update ended.

        Args:
            result: Outcome of the update.
        """
        self.update_button.setEnabled(True)
        self.update_ring.hide()
        if result.success:
            InfoBar.success(
                title="",
                content=self.tr("Download engine updated to {version}.").format(
                    version=result.version
                ),
                position=InfoBarPosition.TOP_RIGHT,
                duration=4000,
                parent=self.window(),
            )
        else:
            InfoBar.error(
                title=self.tr("Could not update the download engine"),
                content=result.detail[-300:],
                position=InfoBarPosition.TOP_RIGHT,
                duration=8000,
                parent=self.window(),
            )

    def ask_restart_for_language(self) -> bool:
        """Ask whether to restart now to apply a new language."""
        box = MessageBox(
            self.tr("Restart to change the language?"),
            self.tr("Downloads in progress are paused and continue after the restart."),
            self.window(),
        )
        box.yesButton.setText(self.tr("Restart now"))
        box.cancelButton.setText(self.tr("Later"))
        return bool(box.exec())

    def _choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, self.tr("Choose the download folder"), str(self._folder)
        )
        if chosen and self._actions is not None:
            self._actions.set_download_dir(Path(chosen))
