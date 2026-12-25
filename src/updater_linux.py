# updater_linux.py
#
# Updates for the Linux AppImage, with AppImageUpdate's appimageupdatetool (ADR 0014). It builds the new AppImage from the running
# one and downloads only the parts that changed. It has no window for this and can't check our signature, so both are done here.
#
# The new AppImage is made in a folder next to the old one, and only replaces it once it's checked and the app is closing.

import base64
import hashlib
import logging
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import QWidget

from app_version import VERSION
from update_check import TIMEOUT_SECONDS, UpdateAvailable, ssl_context
from update_dialog import UpdateDialog
from updater import Updater, appimage_name, file_url

_PROGRESS = re.compile(r"([\d.]+)% done")
_SIGNED = re.compile(r"(?P<payload>(?P<version>[^\n]+)\n(?P<sha256>[0-9a-f]{64})\n)(?P<signature>[A-Za-z0-9+/=]+)\n?")

# Variables the AppImage and PyInstaller set for this copy of the app. Another program, or the new version, shouldn't have them.
_OURS = ("APPDIR", "APPIMAGE", "ARGV0", "OWD", "LD_LIBRARY_PATH", "LD_PRELOAD", "QT_PLUGIN_PATH", "QT_QPA_FONTDIR")

logger = logging.getLogger(__name__)

class UpdateFailed(Exception):
    """Getting the update didn't work. The message says why, for the user."""

def signed_checksum(text: str, version: str, key: str) -> str:
    """The SHA-256 the new AppImage must have, from its signature file (packaging/make_appcast.py).

    :raises UpdateFailed: If it isn't signed with our key, or it's for another version.
    """
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    match = _SIGNED.fullmatch(text)
    if match is None:
        raise UpdateFailed("The update's signature file is damaged.")
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(base64.b64decode(match["signature"]), match["payload"].encode())
    except (InvalidSignature, ValueError) as error:
        raise UpdateFailed("The update isn't signed by Wordweaver, so it wasn't installed.") from error
    # Without this, an old version with a real signature could be passed off as a new one.
    if match["version"] != version:
        raise UpdateFailed("The update's signature is for another version, so it wasn't installed.")
    return match["sha256"]

def clean_environment() -> dict[str, str]:
    """This process's environment, as it was before the AppImage and PyInstaller changed it."""
    env = {name: value for name, value in os.environ.items() if name not in _OURS and not name.startswith("_PYI_")}
    # PyInstaller keeps what was there before it.
    original = os.environ.get("LD_LIBRARY_PATH_ORIG")
    if original:
        env["LD_LIBRARY_PATH"] = original
    env.pop("LD_LIBRARY_PATH_ORIG", None)
    return env

class _Download(QThread):
    """Makes the new AppImage in `folder`, and checks it."""

    progress = pyqtSignal(float)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    done = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  The checked AppImage's Path, or an UpdateFailed.

    def __init__(self, update: UpdateAvailable, appimage: Path, tool: Path, key: str, parent: QObject | None = None):
        super().__init__(parent)
        self.update = update
        self.appimage = appimage
        self.tool = tool
        self.key = key
        self.folder: Path | None = None
        self.process: subprocess.Popen | None = None
        self.cancelled = False

    def run(self):
        try:
            result = self.build()
        except UpdateFailed as error:
            result = error
        except Exception:
            logger.exception("Couldn't get the update")
            result = UpdateFailed("Something went wrong getting the update.")
        if isinstance(result, UpdateFailed):
            self.clean_up()
        self.done.emit(result)

    def build(self) -> Path:
        name = appimage_name(self.update.version)
        sha256 = signed_checksum(self.fetch(file_url(self.update, f"{name}.sig")), self.update.version, self.key)
        try:
            # On the same disk as the old one, so it can take its place in one step.
            self.folder = Path(tempfile.mkdtemp(prefix=".wordweaver-update-", dir=self.appimage.parent))
        except OSError as error:
            raise UpdateFailed(f"Wordweaver can't change files in {self.appimage.parent}.") from error
        old = self.folder / "current.AppImage"
        try:
            os.link(self.appimage, old)
        except OSError:
            shutil.copyfile(self.appimage, old)
        self.run_tool(old, f"zsync|{file_url(self.update, name)}.zsync")
        new = self.folder / name
        if not new.is_file():
            raise UpdateFailed("The update didn't download.")
        with open(new, "rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != sha256:
                raise UpdateFailed("The update was damaged on the way, so it wasn't installed.")
        shutil.copymode(self.appimage, new)
        new.chmod(new.stat().st_mode | 0o100)
        return new

    def fetch(self, url: str) -> str:
        try:
            with urlopen(Request(url, headers={"User-Agent": f"Wordweaver/{VERSION}"}), timeout=TIMEOUT_SECONDS, context=ssl_context()) as response:
                return response.read(10_000).decode("ascii")
        except (URLError, OSError, ValueError) as error:
            raise UpdateFailed("GitHub couldn't be reached. Check your internet connection.") from error

    def run_tool(self, old: Path, update_information: str):
        command = [str(self.tool / "usr" / "bin" / "appimageupdatetool"), "-u", update_information, str(old)]
        output = ""
        with subprocess.Popen(command, env=clean_environment(), cwd=self.folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as self.process:
            if self.cancelled:
                self.process.kill()
            assert self.process.stdout is not None
            # It redraws one line as it goes, so read what's there and not line by line.
            while part := self.process.stdout.read1(4096):  # pyright: ignore[reportAttributeAccessIssue]  A buffered pipe has read1.
                output = (output + part.decode("utf-8", "replace"))[-4000:]
                found = _PROGRESS.findall(output)
                if found:
                    self.progress.emit(float(found[-1]))
        if self.cancelled:
            raise UpdateFailed("The update was cancelled.")
        if self.process.returncode != 0:
            logger.warning(f"appimageupdatetool exited with {self.process.returncode}: {output}")
            raise UpdateFailed("The update didn't download.")

    def cancel(self):
        self.cancelled = True
        if self.process is not None and self.process.poll() is None:
            self.process.kill()

    def clean_up(self):
        if self.folder is not None:
            shutil.rmtree(self.folder, ignore_errors=True)

class AppImageUpdater(Updater):
    def __init__(self, appimage: Path, tool: Path, key: str, can_quit: Callable[[], bool], parent: QObject | None = None):
        super().__init__(can_quit, parent)
        # The file itself, in case it's opened through a link.
        self.appimage = appimage.resolve()
        self.tool = tool
        self.key = key
        self.dialog: UpdateDialog | None = None
        self._download: _Download | None = None
        # The new AppImage, once it's checked, and its version.
        self._ready: tuple[Path, str] | None = None
        self._relaunch = False

    def feed_name(self, version: str) -> str:
        return f"{appimage_name(version)}.sig"

    def can_install(self, update: UpdateAvailable) -> bool:
        return super().can_install(update) and f"{appimage_name(update.version)}.zsync" in update.files

    def offer(self, update: UpdateAvailable, asked: bool, automatic: bool):
        if self._ready is not None and self._ready[1] == update.version:
            (self.ready if asked else self.waiting).emit(update.version)
            return
        if self._download is not None:
            if self.dialog is not None:
                self.dialog.raise_()
            return
        if automatic:
            self._start(update, automatic=True)
            return
        if self.dialog is not None:
            self.dialog.close()
        parent = self.parent()
        self.dialog = UpdateDialog(update, VERSION, parent if isinstance(parent, QWidget) else None)
        self.dialog.install_requested.connect(lambda: self._start(update, automatic=False))
        self.dialog.skip_requested.connect(lambda: self.skipped.emit(update.version))
        self.dialog.cancel_requested.connect(self._cancel)
        self.dialog.show()

    def _start(self, update: UpdateAvailable, automatic: bool):
        # Only one version is ever waiting.
        self._discard_ready()
        self._download = _Download(update, self.appimage, self.tool, self.key, self)
        if self.dialog is not None:
            self.dialog.show_progress()
            self._download.progress.connect(self.dialog.set_progress)
        self._download.done.connect(lambda result: self._downloaded(result, update.version, automatic))
        self._download.start()

    def _cancel(self):
        if self._download is not None:
            self._download.cancel()

    def _downloaded(self, result: Path | UpdateFailed, version: str, automatic: bool):
        download, self._download = self._download, None
        if download is not None:
            # It has nothing left to do, but Qt aborts the app if a thread is deleted before it has stopped.
            download.wait()
        if self.dialog is not None:
            self.dialog.finish()
            self.dialog = None
        if download is not None and download.cancelled:
            # They may have pressed Cancel just as it finished.
            download.clean_up()
            return
        if isinstance(result, UpdateFailed):
            self.failed.emit(str(result), not automatic)
            return
        self._ready = (result, version)
        # They could be in the middle of something by now, so it doesn't restart without asking.
        (self.waiting if automatic else self.ready).emit(version)

    def install_now(self):
        if self._ready is not None and self.can_quit():
            self._relaunch = True
            self.quit_requested.emit()

    def _discard_ready(self):
        if self._ready is not None:
            shutil.rmtree(self._ready[0].parent, ignore_errors=True)
            self._ready = None

    def finish(self):
        if self._download is not None:
            self._download.cancel()
            self._download.wait()
            self._download.clean_up()
        if self._ready is None:
            return
        new = self._ready[0]
        try:
            # The running app keeps the old file open, so this doesn't disturb it. It keeps its name, for the shortcuts that point to it.
            os.replace(new, self.appimage)
        except OSError:
            logger.exception("Couldn't replace the AppImage")
        self._discard_ready()
        if self._relaunch:
            subprocess.Popen([str(self.appimage)], env=clean_environment(), cwd=Path.home(), start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

__all__ = ["AppImageUpdater", "UpdateFailed", "clean_environment", "signed_checksum"]
