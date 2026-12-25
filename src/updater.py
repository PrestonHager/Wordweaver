# updater.py
#
# Installing updates from inside the app (#349, ADR 0014). update_check.py finds a newer Release; an Updater installs it.
# Each OS has its own: WinSparkle (updater_windows.py), Sparkle (updater_macos.py) and AppImageUpdate (updater_linux.py).
#
# Only the released builds have one. From source, from the Nix package, or in a build without the update key or its library,
# make_updater gives back None, and the app links to the Release's page instead.

import base64
import binascii
import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal

from update_check import UpdateAvailable

DOWNLOAD_URL = "https://github.com/PrestonHager/Wordweaver/releases/download"

logger = logging.getLogger(__name__)

class Updater(QObject):
    """Installs a newer version. It asks before it does anything, and it never closes the app without `can_quit` saying yes.

    Sparkle and WinSparkle have windows of their own for some of what the signals say, so not every updater sends every signal.
    """

    # The user picked Skip This Version, for this version.
    skipped = pyqtSignal(str)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # This version is downloaded, and installs when the app quits.
    waiting = pyqtSignal(str)  # pyright: ignore[reportCallIssue]
    # The same, but the user asked for it, so ask them whether to restart now. If they say yes, call `install_now`.
    ready = pyqtSignal(str)  # pyright: ignore[reportCallIssue]
    # The user turned installing automatically on or off in the library's own window. Only Sparkle has a switch for it.
    install_changed = pyqtSignal(bool)  # pyright: ignore[reportCallIssue]
    # Something went wrong, said for the user, and whether they asked for the update (and so should be told).
    failed = pyqtSignal(str, bool)  # pyright: ignore[reportCallIssue]
    # The update is ready and `can_quit` said yes, so close the window now.
    quit_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]

    def __init__(self, can_quit: Callable[[], bool], parent: QObject | None = None):
        """`can_quit` offers to save the Project, and says whether the app may close. It's only called on the UI thread."""
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.can_quit = can_quit

    def feed_name(self, version: str) -> str:
        """The file in a Release that this updater reads."""
        raise NotImplementedError

    def can_install(self, update: UpdateAvailable) -> bool:
        """Whether that Release was signed for updates. Ones made without the update key only have the downloads."""
        return bool(update.tag) and self.feed_name(update.version) in update.files

    def feed_url(self, update: UpdateAvailable) -> str:
        return file_url(update, self.feed_name(update.version))

    def offer(self, update: UpdateAvailable, asked: bool, automatic: bool):
        """Offer to install `update`, or with `automatic`, download it now and install it when the app quits.

        `asked` is whether the user asked for updates just now, so it's also offered if they skipped it before.
        """
        raise NotImplementedError

    def install_now(self):
        """Close the app, install the update `ready` was about, and open the app again. `can_quit` can still stop it."""
        raise NotImplementedError

    def finish(self):
        """The window is closing for good: install what's waiting, and stop anything still running."""

def file_url(update: UpdateAvailable, name: str) -> str:
    # `update.tag` is a parsed version, so it has nothing in it to escape.
    return f"{DOWNLOAD_URL}/{update.tag}/{name}"

def appimage_name(version: str) -> str:
    return f"Wordweaver-{version}-linux-x86_64.AppImage"

def sparkle_version(version: str) -> str:
    """The version Sparkle and WinSparkle compare, like 0.4.0beta.2 for 0.4.0-beta.2.

    Sparkle ignores everything after a dash, so to it 0.4.0-beta and 0.4.0 would be the same.
    """
    return version.replace("-", "")

def read_public_key(folder: Path) -> str | None:
    """The public half of the key updates are signed with, in base64, or None if this build has none."""
    try:
        key = (folder / "update-public-key.txt").read_text(encoding="ascii").strip()
        return key if len(base64.b64decode(key, validate=True)) == 32 else None
    except (OSError, UnicodeDecodeError, binascii.Error):
        return None

def make_updater(can_quit: Callable[[], bool], parent: QObject | None = None) -> Updater | None:
    """The updater for this copy of the app, or None if it can't update itself. Never raises."""
    # PyInstaller sets both of these.
    folder = getattr(sys, "_MEIPASS", None)
    if not getattr(sys, "frozen", False) or folder is None:
        return None
    key = read_public_key(Path(folder))
    if key is None:
        return None
    try:
        return _updater_for_this_os(Path(folder), key, can_quit, parent)
    except Exception:
        # Updating isn't worth losing the app over.
        logger.exception("Couldn't load the updater")
        return None

def _updater_for_this_os(folder: Path, key: str, can_quit: Callable[[], bool], parent: QObject | None) -> Updater | None:
    if sys.platform == "win32":
        from updater_windows import WinSparkleUpdater
        return WinSparkleUpdater(folder / "WinSparkle.dll", key, can_quit, parent)
    if sys.platform == "darwin":
        from updater_macos import SparkleUpdater
        return SparkleUpdater(can_quit, parent)
    appimage = os.environ.get("APPIMAGE")
    if appimage is None:
        return None
    from updater_linux import AppImageUpdater
    return AppImageUpdater(Path(appimage), folder / "appimageupdatetool", key, can_quit, parent)

__all__ = ["DOWNLOAD_URL", "Updater", "appimage_name", "file_url", "make_updater", "read_public_key", "sparkle_version"]
