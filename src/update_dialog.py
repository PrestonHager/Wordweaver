# update_dialog.py
#
# Offers a newer version on Linux, with its release notes, then shows its download (#349).
# Windows and macOS use WinSparkle's and Sparkle's own windows.

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QTextBrowser, QVBoxLayout, QWidget

from update_check import UpdateAvailable
from widgets import Button, label

class UpdateDialog(QDialog):
    install_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    skip_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]
    # Cancel, once it's downloading.
    cancel_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]

    def __init__(self, update: UpdateAvailable, current: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Update Wordweaver")
        self.resize(560, 460)
        self._downloading = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)
        self.heading = label(f"Wordweaver {update.version} is available", "title", self)
        layout.addWidget(self.heading)
        self.text = label(f"You have {current}. Once it's downloaded, Wordweaver closes and opens your Project again on the new version.", "muted", self)
        self.text.setWordWrap(True)
        layout.addWidget(self.text)

        # The release notes are only text here: QTextBrowser doesn't run scripts or load pictures from the web.
        self.notes = QTextBrowser(self)
        self.notes.setOpenExternalLinks(True)
        self.notes.setMarkdown(update.notes or "This version has no release notes.")
        layout.addWidget(self.notes, 1)

        self.progress = QProgressBar(self)
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)

        buttons = QHBoxLayout()
        self.skip = Button("Skip This Version", "skip-forward", "ghost", parent=self)
        self.skip.clicked.connect(self._skip)
        buttons.addWidget(self.skip)
        buttons.addStretch()
        self.later = Button("Remind Me Later", parent=self)
        self.later.clicked.connect(self.close)
        buttons.addWidget(self.later)
        self.install = Button("Install and Restart", "download", "primary", parent=self)
        self.install.clicked.connect(self.install_requested.emit)
        self.install.setDefault(True)
        buttons.addWidget(self.install)
        layout.addLayout(buttons)

    def _skip(self):
        self.skip_requested.emit()
        self.close()

    def show_progress(self):
        """Switch from offering the update to downloading it."""
        self._downloading = True
        self.text.setText("Downloading the update. You can keep working, and Wordweaver asks before it restarts.")
        self.progress.show()
        self.skip.hide()
        self.install.hide()
        self.later.setText("Cancel")

    def set_progress(self, percent: float):
        self.progress.setRange(0, 100)
        self.progress.setValue(int(percent))

    def finish(self):
        """Close it because the download ended, so nothing is cancelled."""
        self._downloading = False
        self.close()

    def closeEvent(self, a0: QCloseEvent | None):
        if self._downloading:
            self._downloading = False
            self.cancel_requested.emit()
        super().closeEvent(a0)

    def reject(self):
        # Escape does the same as closing the window.
        self.close()

__all__ = ["UpdateDialog"]
