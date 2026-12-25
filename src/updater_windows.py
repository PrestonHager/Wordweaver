# updater_windows.py
#
# Updates on Windows, with WinSparkle (ADR 0014). It has its own windows for the offer, the release notes and the download,
# and it checks the installer's signature against our key before handing it over.
#
# WinSparkle calls back from threads of its own, so nothing here touches the window except through signals.

import ctypes
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication

from app_version import VERSION
from update_check import UpdateAvailable
from updater import Updater, sparkle_version

# What src/wordweaver.nsi knows: /S is NSIS's silent install, /UPDATE waits for the app to close, and /RELAUNCH opens it again.
UPDATE_ARGUMENTS = "/S /UPDATE"
RELAUNCH_ARGUMENTS = "/S /UPDATE /RELAUNCH"

# WinSparkle's own settings go next to the app's.
REGISTRY_PATH = b"Software\\Wordweaver\\Wordweaver\\WinSparkle"

# What the "run the installer" callback answers.
HANDLED = 1
RETURN_ERROR = -1

logger = logging.getLogger(__name__)

class _Question:
    """Something to ask on the UI thread, while a WinSparkle thread waits for the answer."""

    def __init__(self, ask: Callable[[], bool]):
        self.ask = ask
        self.answer = False
        self.answered = threading.Event()

class WinSparkleUpdater(Updater):
    _question_asked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, dll: Path, key: str, can_quit: Callable[[], bool], parent: QObject | None = None, library=None):
        super().__init__(can_quit, parent)
        self._library = library if library is not None else ctypes.CDLL(str(dll))
        self._started = False
        self._closing = False
        self._version = ""
        self._automatic = False
        # The checked installer to run when the app quits.
        self._installer: str | None = None
        self._question_asked.connect(self._answer, Qt.ConnectionType.QueuedConnection)

        library = self._library
        library.win_sparkle_set_registry_path(REGISTRY_PATH)
        library.win_sparkle_set_app_details(ctypes.c_wchar_p("Preston Hager"), ctypes.c_wchar_p("Wordweaver"), ctypes.c_wchar_p(VERSION))
        library.win_sparkle_set_app_build_version(ctypes.c_wchar_p(sparkle_version(VERSION)))
        if library.win_sparkle_set_eddsa_public_key(key.encode("ascii")) != 1:
            raise ValueError("WinSparkle didn't take the update key")
        # The app decides when to check (update_check.py), so WinSparkle never does by itself, and never asks whether it may.
        library.win_sparkle_set_automatic_check_for_updates(0)

        # ctypes doesn't keep these alive, and WinSparkle would call freed memory.
        nothing = ctypes.CFUNCTYPE(None)
        self._callbacks = {
            "can_shutdown": ctypes.CFUNCTYPE(ctypes.c_int)(self._can_shut_down),
            "shutdown_request": nothing(self._shut_down),
            "user_run_installer": ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_wchar_p)(self._run_installer),
            "update_skipped": nothing(self._skip),
            "error": nothing(self._fail),
        }
        for name, callback in self._callbacks.items():
            getattr(library, f"win_sparkle_set_{name}_callback")(callback)

    def feed_name(self, version: str) -> str:
        return "appcast-windows.xml"

    def offer(self, update: UpdateAvailable, asked: bool, automatic: bool):
        if self._installer is not None and self._version == update.version:
            (self.ready if asked else self.waiting).emit(update.version)
            return
        self._version = update.version
        self._automatic = automatic
        self._library.win_sparkle_set_appcast_url(self.feed_url(update).encode("ascii"))
        if not self._started:
            self._library.win_sparkle_init()
            self._started = True
        if automatic:
            self._library.win_sparkle_check_update_with_ui_and_install()
        elif asked:
            self._library.win_sparkle_check_update_with_ui()
        else:
            self._library.win_sparkle_check_update_without_ui()

    def install_now(self):
        if self._installer is None or not self.can_quit():
            return
        if self._launch(self._installer, RELAUNCH_ARGUMENTS):
            self._installer = None
            self.quit_requested.emit()

    def finish(self):
        self._closing = True
        if self._started:
            self._library.win_sparkle_cleanup()
            self._started = False
        installer, self._installer = self._installer, None
        # Windows is waiting for every app to close when it shuts down, so don't start an installer then. The next check downloads it again.
        app = QGuiApplication.instance()
        shutting_down = isinstance(app, QGuiApplication) and app.isSavingSession()
        if installer is not None and not shutting_down and not self._launch(installer, UPDATE_ARGUMENTS):
            logger.warning("The update's installer didn't start")

    # The rest runs on WinSparkle's threads.

    def _can_shut_down(self) -> int:
        # An automatic install waits for the app to quit, so there's nothing to ask now.
        return 1 if self._automatic or self._ask(self.can_quit) else 0

    def _run_installer(self, path: str) -> int:
        if self._automatic:
            self._installer = path
            self.waiting.emit(self._version)
            return HANDLED
        # The arguments are ours and not the feed's, since only the installer itself is signed.
        return HANDLED if self._launch(path, RELAUNCH_ARGUMENTS) else RETURN_ERROR

    def _shut_down(self):
        if not self._automatic:
            self.quit_requested.emit()

    def _skip(self):
        self.skipped.emit(self._version)

    def _fail(self):
        # WinSparkle shows its own message, except for a check without a window.
        logger.warning("WinSparkle couldn't get the update")

    def _launch(self, path: str, arguments: str) -> bool:
        # The installer asks to run as an administrator. Anything up to 32 is an error, like saying no to that.
        shell_execute = ctypes.windll.shell32.ShellExecuteW  # pyright: ignore[reportAttributeAccessIssue]  Only on Windows.
        shell_execute.restype = ctypes.c_ssize_t
        return shell_execute(None, "open", ctypes.c_wchar_p(path), ctypes.c_wchar_p(arguments), None, 1) > 32

    def _ask(self, ask: Callable[[], bool]) -> bool:
        question = _Question(ask)
        self._question_asked.emit(question)
        while not question.answered.wait(0.2):
            # The window closed while this waited, so nothing will answer.
            if self._closing:
                return False
        return question.answer

    # This one is back on the UI thread.
    def _answer(self, question: _Question):
        try:
            question.answer = question.ask()
        finally:
            question.answered.set()

__all__ = ["RELAUNCH_ARGUMENTS", "UPDATE_ARGUMENTS", "WinSparkleUpdater"]
