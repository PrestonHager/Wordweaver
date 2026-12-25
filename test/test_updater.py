# test/test_updater.py
#
# Installing updates (#349): what the window does with an updater, and each OS's updater with its library faked.
# The real libraries are checked by the builds' self test (src/self_test.py), and by hand before a release (agent-docs/releasing.md).

import base64
import hashlib
import os
import stat
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from PyQt6.QtCore import QCoreApplication, QSettings
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QApplication, QMessageBox

import updater_linux
from main import App
from theme import theme
from update_check import UpdateAvailable, update_settings
from update_dialog import UpdateDialog
from updater import Updater, make_updater, read_public_key, sparkle_version
from updater_linux import AppImageUpdater, UpdateFailed, clean_environment, signed_checksum
from updater_windows import RELAUNCH_ARGUMENTS, UPDATE_ARGUMENTS, WinSparkleUpdater
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

PRIVATE_KEY = Ed25519PrivateKey.from_private_bytes(b"w" * 32)
PUBLIC_KEY = base64.b64encode(PRIVATE_KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()

LINUX = "Wordweaver-9.0.0-linux-x86_64.AppImage"
FILES = frozenset({"appcast-windows.xml", "fake-feed", f"{LINUX}.sig", f"{LINUX}.zsync"})
UPDATE = UpdateAvailable("9.0.0", "https://github.com/PrestonHager/Wordweaver/releases/tag/v9.0.0", "v9.0.0", "**New** things", FILES)

def sign(version: str, sha256: str, key: Ed25519PrivateKey = PRIVATE_KEY) -> str:
    payload = f"{version}\n{sha256}\n"
    return payload + base64.b64encode(key.sign(payload.encode())).decode() + "\n"

def process_events_until(done, seconds: float = 10):
    end = time.monotonic() + seconds
    while not done() and time.monotonic() < end:
        QCoreApplication.processEvents()
        time.sleep(0.005)
    assert done(), "It didn't happen in time"

class FakeUpdater(Updater):
    def __init__(self, can_quit, parent=None):
        super().__init__(can_quit, parent)
        self.offers: list[tuple[str, bool, bool]] = []
        self.finished = 0
        self.installed_now = 0

    def feed_name(self, version: str) -> str:
        return "fake-feed"

    def offer(self, update, asked, automatic):
        self.offers.append((update.version, asked, automatic))

    def install_now(self):
        self.installed_now += 1

    def finish(self):
        self.finished += 1

class TestSharedUpdater(unittest.TestCase):
    def test_running_from_source_has_no_updater(self):
        self.assertIsNone(make_updater(lambda: True))

    def test_a_build_without_a_key_has_no_updater(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "_MEIPASS", folder, create=True):
            self.assertIsNone(make_updater(lambda: True))

    def test_a_build_whose_library_is_missing_still_starts(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "_MEIPASS", folder, create=True), mock.patch.object(sys, "platform", "win32"), \
                self.assertLogs("updater", "ERROR"):
            (Path(folder) / "update-public-key.txt").write_text(PUBLIC_KEY)
            self.assertIsNone(make_updater(lambda: True))

    def test_only_a_whole_key_counts(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.assertIsNone(read_public_key(folder))
            for text, expected in ((PUBLIC_KEY + "\n", PUBLIC_KEY), ("", None), ("not base64!", None), (PUBLIC_KEY[:20], None), ("ʷ", None)):
                with self.subTest(text=text):
                    (folder / "update-public-key.txt").write_text(text, encoding="utf-8")
                    self.assertEqual(read_public_key(folder), expected)

    def test_a_release_without_signed_updates_cant_be_installed(self):
        updater = FakeUpdater(lambda: True)
        self.assertTrue(updater.can_install(UPDATE))
        self.assertFalse(updater.can_install(UpdateAvailable("9.0.0", "", "v9.0.0", "", frozenset({"SHA256SUMS"}))))
        self.assertEqual(updater.feed_url(UPDATE), "https://github.com/PrestonHager/Wordweaver/releases/download/v9.0.0/fake-feed")

    def test_sparkle_can_tell_a_pre_release_from_its_release(self):
        self.assertEqual(sparkle_version("0.4.0-beta.2"), "0.4.0beta.2")
        self.assertEqual(sparkle_version("0.4.0"), "0.4.0")

class TestWindow(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        update_settings.use(QSettings(os.path.join(temp_dir.name, "settings.ini"), QSettings.Format.IniFormat))
        # Closing the window writes the last Project's name to the user's cache.
        patcher = mock.patch("main.user_cache_path", return_value=Path(temp_dir.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.window = App(Project("Test Project"))
        self.addCleanup(self.window.deleteLater)
        self.updater = FakeUpdater(self.window._can_quit_for_update, self.window)

    def test_the_install_switch_is_only_there_with_an_updater(self):
        action = self.window.menu_actions["install_updates"]
        self.assertFalse(action.isVisible())
        self.window._use_updater(self.updater)
        self.assertTrue(action.isVisible())
        action.trigger()
        self.assertTrue(update_settings.install)
        self.window.menu_actions["pre_releases"].trigger()
        self.assertTrue(update_settings.pre_releases)

    def test_the_startup_check_offers_it_or_downloads_it_by_itself(self):
        self.window._use_updater(self.updater)
        self.window._update_checked(UPDATE)
        update_settings.install = True
        self.window._update_checked(UPDATE)
        self.assertEqual(self.updater.offers, [("9.0.0", False, False), ("9.0.0", False, True)])

    def test_asking_never_installs_by_itself(self):
        self.window._use_updater(self.updater)
        update_settings.install = True
        self.window._report_update_check = True
        self.window._update_checked(UPDATE)
        self.window.update_notice.click()
        self.assertEqual(self.updater.offers, [("9.0.0", True, False)] * 2)

    def test_a_skipped_version_is_only_offered_when_asked_for(self):
        self.window._use_updater(self.updater)
        self.window._update_checked(UPDATE)
        self.updater.skipped.emit("9.0.0")
        self.assertTrue(self.window.update_notice.isHidden())
        self.window._update_checked(UPDATE)
        self.assertEqual(len(self.updater.offers), 1)
        self.assertTrue(self.window.update_notice.isHidden())
        self.window._report_update_check = True
        self.window._update_checked(UPDATE)
        self.assertEqual(self.updater.offers[-1], ("9.0.0", True, False))
        # The one after it is offered again.
        self.window._update_checked(UpdateAvailable("9.1.0", "", "v9.1.0", "", FILES))
        self.assertEqual(self.updater.offers[-1], ("9.1.0", False, False))

    def test_a_release_it_cant_install_opens_its_page(self):
        self.window._use_updater(self.updater)
        self.window._update_checked(UpdateAvailable("9.0.0", UPDATE.html_url, "v9.0.0"))
        self.assertEqual(self.updater.offers, [])
        with mock.patch("main.web_open") as web_open:
            self.window.update_notice.click()
        web_open.assert_called_once_with(UPDATE.html_url)

    def test_the_notice_says_when_it_installs_on_quit(self):
        self.window._use_updater(self.updater)
        self.updater.waiting.emit("9.0.0")
        self.assertFalse(self.window.update_notice.isHidden())
        self.assertIn("installs when you quit", self.window.update_notice.text())

    def test_only_a_failure_they_asked_for_shows_a_message(self):
        self.window._use_updater(self.updater)
        with mock.patch("main.QMessageBox") as box:
            self.updater.failed.emit("No disk.", False)
            box.return_value.exec.assert_not_called()
            self.updater.failed.emit("No disk.", True)
        box.return_value.exec.assert_called_once()
        self.assertIn("No disk.", box.return_value.setText.call_args.args[0])

    def test_closing_for_an_update_asks_about_changes_once(self):
        self.window._use_updater(self.updater)
        assert self.window.project is not None
        self.window.show()
        with mock.patch.object(Project, "is_dirty", new_callable=mock.PropertyMock, return_value=True), \
                mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Discard) as warning:
            self.assertTrue(self.updater.can_quit())
            self.updater.quit_requested.emit()
        self.assertEqual(warning.call_count, 1)
        self.assertEqual(self.updater.finished, 1)
        self.assertFalse(self.window.isVisible())

    def test_changes_made_after_saving_for_an_update_are_asked_about(self):
        self.window._use_updater(self.updater)
        self.window.show()
        with mock.patch.object(Project, "is_dirty", new_callable=mock.PropertyMock, return_value=False) as dirty, \
                mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel) as warning:
            self.assertTrue(self.updater.can_quit())
            # Windows is asking whether to run the installer, and they carry on working.
            dirty.return_value = True
            self.updater.quit_requested.emit()
            self.assertEqual(warning.call_count, 1)
            self.assertTrue(self.window.isVisible())
            self.assertEqual(self.updater.finished, 0)
        self.window.hide()

    def test_discarding_for_an_update_doesnt_count_for_a_later_close(self):
        self.window._use_updater(self.updater)
        with mock.patch.object(Project, "is_dirty", new_callable=mock.PropertyMock, return_value=True), \
                mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Discard) as warning:
            self.updater.can_quit()
            # The installer didn't start, so the app stayed open.
            self.window.closeEvent(QCloseEvent())
        self.assertEqual(warning.call_count, 2)

    def test_a_ready_update_only_restarts_when_told_to(self):
        self.window._use_updater(self.updater)
        for restart in (False, True):
            with self.subTest(restart=restart), mock.patch("main.QMessageBox") as box:
                buttons = [mock.Mock(), mock.Mock()]
                box.return_value.addButton.side_effect = buttons
                box.return_value.clickedButton.return_value = buttons[0 if restart else 1]
                self.updater.ready.emit("9.0.0")
                box.return_value.setDefaultButton.assert_called_once_with(buttons[1])
                self.assertEqual(self.updater.installed_now, int(restart))
        self.assertIn("installs when you quit", self.window.update_notice.text())

    def test_the_librarys_own_switch_changes_the_setting(self):
        self.window._use_updater(self.updater)
        for on in (True, False):
            self.updater.install_changed.emit(on)
            self.assertEqual(update_settings.install, on)
            self.assertEqual(self.window.menu_actions["install_updates"].isChecked(), on)

    def test_cancelling_the_close_installs_nothing(self):
        self.window._use_updater(self.updater)
        event = QCloseEvent()
        with mock.patch.object(Project, "is_dirty", new_callable=mock.PropertyMock, return_value=True), \
                mock.patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel):
            self.window.closeEvent(event)
        self.assertFalse(event.isAccepted())
        self.assertEqual(self.updater.finished, 0)

class TestWinSparkleUpdater(unittest.TestCase):
    def setUp(self):
        self.library = mock.Mock()
        self.library.win_sparkle_set_eddsa_public_key.return_value = 1
        self.can_quit = mock.Mock(return_value=True)
        self.updater = WinSparkleUpdater(Path("unused"), PUBLIC_KEY, self.can_quit, library=self.library)
        self.launch = mock.Mock(return_value=True)
        self.updater._launch = self.launch
        self.quits = mock.Mock()
        self.updater.quit_requested.connect(self.quits)

    def callback(self, name: str):
        return getattr(self.library, f"win_sparkle_set_{name}_callback").call_args.args[0]

    def from_another_thread(self, name: str, *args):
        """Call back like WinSparkle does, while the UI thread keeps running."""
        answers = []
        thread = threading.Thread(target=lambda: answers.append(self.callback(name)(*args)))
        thread.start()
        process_events_until(lambda: not thread.is_alive())
        QCoreApplication.processEvents()
        return answers[0]

    def test_it_never_checks_by_itself(self):
        self.library.win_sparkle_set_automatic_check_for_updates.assert_called_once_with(0)
        self.library.win_sparkle_init.assert_not_called()

    def test_a_key_it_wont_take_is_an_error(self):
        self.library.win_sparkle_set_eddsa_public_key.return_value = 0
        with self.assertRaises(ValueError):
            WinSparkleUpdater(Path("unused"), PUBLIC_KEY, self.can_quit, library=self.library)

    def test_each_kind_of_offer(self):
        self.updater.offer(UPDATE, asked=False, automatic=False)
        self.library.win_sparkle_check_update_without_ui.assert_called_once()
        self.updater.offer(UPDATE, asked=True, automatic=False)
        self.library.win_sparkle_check_update_with_ui.assert_called_once()
        self.updater.offer(UPDATE, asked=False, automatic=True)
        self.library.win_sparkle_check_update_with_ui_and_install.assert_called_once()
        self.library.win_sparkle_set_appcast_url.assert_called_with(
            b"https://github.com/PrestonHager/Wordweaver/releases/download/v9.0.0/appcast-windows.xml")
        self.library.win_sparkle_init.assert_called_once()

    def test_it_asks_to_save_on_the_ui_thread_then_installs_and_quits(self):
        threads = []
        self.can_quit.side_effect = lambda: threads.append(threading.current_thread()) or True
        self.updater.offer(UPDATE, asked=True, automatic=False)
        self.assertEqual(self.from_another_thread("can_shutdown"), 1)
        self.assertEqual(threads, [threading.main_thread()])
        self.assertEqual(self.from_another_thread("user_run_installer", "C:\\Temp\\setup.exe"), 1)
        self.launch.assert_called_once_with("C:\\Temp\\setup.exe", RELAUNCH_ARGUMENTS)
        self.from_another_thread("shutdown_request")
        self.quits.assert_called_once()

    def test_keeping_the_app_open_stops_the_install(self):
        self.can_quit.return_value = False
        self.updater.offer(UPDATE, asked=True, automatic=False)
        self.assertEqual(self.from_another_thread("can_shutdown"), 0)
        self.launch.assert_not_called()

    def test_saying_no_to_windows_keeps_the_app_open(self):
        self.launch.return_value = False
        self.updater.offer(UPDATE, asked=True, automatic=False)
        self.assertEqual(self.from_another_thread("user_run_installer", "setup.exe"), -1)
        self.quits.assert_not_called()

    def test_an_automatic_one_waits_for_the_app_to_quit(self):
        waiting = mock.Mock()
        self.updater.waiting.connect(waiting)
        self.updater.offer(UPDATE, asked=False, automatic=True)
        self.assertEqual(self.from_another_thread("can_shutdown"), 1)
        self.assertEqual(self.from_another_thread("user_run_installer", "setup.exe"), 1)
        self.from_another_thread("shutdown_request")
        self.can_quit.assert_not_called()
        self.quits.assert_not_called()
        self.launch.assert_not_called()
        waiting.assert_called_once_with("9.0.0")
        self.updater.finish()
        self.launch.assert_called_once_with("setup.exe", UPDATE_ARGUMENTS)
        self.updater.finish()
        self.launch.assert_called_once()

    def test_a_waiting_one_can_be_installed_now(self):
        ready = mock.Mock()
        self.updater.ready.connect(ready)
        self.updater.offer(UPDATE, asked=False, automatic=True)
        self.from_another_thread("user_run_installer", "setup.exe")
        self.updater.offer(UPDATE, asked=True, automatic=False)
        ready.assert_called_once_with("9.0.0")
        # Windows' question is answered with no, so it's still waiting.
        self.launch.return_value = False
        self.updater.install_now()
        self.quits.assert_not_called()
        self.launch.return_value = True
        self.updater.install_now()
        self.launch.assert_called_with("setup.exe", RELAUNCH_ARGUMENTS)
        self.quits.assert_called_once()
        self.launch.reset_mock()
        self.updater.finish()
        self.launch.assert_not_called()

    def test_closing_the_window_frees_a_waiting_question(self):
        self.updater.offer(UPDATE, asked=True, automatic=False)
        answers = []
        thread = threading.Thread(target=lambda: answers.append(self.callback("can_shutdown")()))
        thread.start()
        # No events are processed, so nobody answers.
        self.updater.finish()
        thread.join(5)
        self.assertEqual(answers, [0])

    def test_skipping_says_which_version(self):
        skipped = mock.Mock()
        self.updater.skipped.connect(skipped)
        self.updater.offer(UPDATE, asked=True, automatic=False)
        self.from_another_thread("update_skipped")
        skipped.assert_called_once_with("9.0.0")

class TestSignedChecksum(unittest.TestCase):
    SHA256 = "ab" * 32

    def test_ours_gives_the_checksum(self):
        self.assertEqual(signed_checksum(sign("9.0.0", self.SHA256), "9.0.0", PUBLIC_KEY), self.SHA256)

    def test_anything_else_is_refused(self):
        good = sign("9.0.0", self.SHA256)
        cases = {
            "another key": sign("9.0.0", self.SHA256, Ed25519PrivateKey.from_private_bytes(b"x" * 32)),
            "an old version passed off as new": sign("0.1.0", self.SHA256),
            "a changed checksum": good.replace("ab", "cd", 1),
            "a changed version": sign("0.1.0", self.SHA256).replace("0.1.0", "9.0.0"),
            "no signature": f"9.0.0\n{self.SHA256}\n",
            "a bad signature": f"9.0.0\n{self.SHA256}\nAAAA\n",
            "something else": "<html>Not Found</html>",
        }
        for name, text in cases.items():
            with self.subTest(name), self.assertRaises(UpdateFailed):
                signed_checksum(text, "9.0.0", PUBLIC_KEY)

class TestAppImageUpdater(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp_dir.cleanup)
        self.folder = Path(temp_dir.name).resolve()
        self.appimage = self.folder / "My Wordweaver.AppImage"
        self.appimage.write_bytes(b"old")
        self.can_quit = mock.Mock(return_value=True)
        self.updater = AppImageUpdater(self.appimage, self.folder / "tool", PUBLIC_KEY, self.can_quit)
        self.new = b"new version"
        self.signature = sign("9.0.0", hashlib.sha256(self.new).hexdigest())
        self.signals = {}
        for name in ("waiting", "ready", "failed", "quit_requested", "skipped"):
            self.signals[name] = mock.Mock()
            getattr(self.updater, name).connect(self.signals[name])
        self.information = []

        def run_tool(download, old: Path, update_information: str):
            self.information.append(update_information)
            assert old.read_bytes() == b"old" and download.folder is not None
            (download.folder / LINUX).write_bytes(self.new)

        for target, name, new in ((updater_linux._Download, "run_tool", run_tool),
                                  (updater_linux._Download, "fetch", lambda download, url: self.signature)):
            patcher = mock.patch.object(target, name, new)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch("updater_linux.subprocess.Popen")
        self.popen = patcher.start()
        self.addCleanup(patcher.stop)

    def files(self) -> list[str]:
        return sorted(path.name for path in self.folder.iterdir())

    def test_install_and_restart(self):
        self.updater.offer(UPDATE, asked=True, automatic=False)
        assert self.updater.dialog is not None
        self.assertEqual(self.information, [])
        self.updater.dialog.install.click()
        process_events_until(lambda: self.signals["ready"].called)
        # It asks first, since they could be in the middle of something by now.
        self.signals["quit_requested"].assert_not_called()
        self.updater.install_now()
        self.signals["quit_requested"].assert_called_once()
        self.can_quit.assert_called_once()
        self.assertEqual(self.information, [f"zsync|https://github.com/PrestonHager/Wordweaver/releases/download/v9.0.0/{LINUX}.zsync"])
        # Nothing changes until the window closes.
        self.assertEqual(self.appimage.read_bytes(), b"old")
        self.updater.finish()
        self.assertEqual(self.appimage.read_bytes(), self.new)
        self.assertTrue(self.appimage.stat().st_mode & stat.S_IXUSR or os.name == "nt")
        self.assertEqual(self.files(), [self.appimage.name])
        self.assertEqual(self.popen.call_args.args[0], [str(self.appimage)])

    def test_an_automatic_one_installs_on_quit_without_opening_again(self):
        self.updater.offer(UPDATE, asked=False, automatic=True)
        self.assertIsNone(self.updater.dialog)
        process_events_until(lambda: self.signals["waiting"].called)
        self.can_quit.assert_not_called()
        self.updater.finish()
        self.assertEqual(self.appimage.read_bytes(), self.new)
        self.popen.assert_not_called()

    def test_cancelling_the_save_prompt_installs_it_on_quit(self):
        self.can_quit.return_value = False
        self.updater.offer(UPDATE, asked=True, automatic=False)
        assert self.updater.dialog is not None
        self.updater.dialog.install.click()
        process_events_until(lambda: self.signals["ready"].called)
        self.updater.install_now()
        self.signals["quit_requested"].assert_not_called()
        # Asking for it again doesn't download it again.
        self.updater.offer(UPDATE, asked=True, automatic=False)
        self.assertEqual(self.signals["ready"].call_count, 2)
        self.assertEqual(len(self.information), 1)
        self.updater.finish()
        self.assertEqual(self.appimage.read_bytes(), self.new)
        self.popen.assert_not_called()

    def test_cancelling_just_as_it_finishes_still_cancels(self):
        self.updater.offer(UPDATE, asked=True, automatic=False)
        assert self.updater.dialog is not None
        self.updater.dialog.install.click()
        download = self.updater._download
        assert download is not None
        # The thread is done, but the window hasn't heard yet.
        download.wait()
        self.updater.dialog.later.click()
        process_events_until(lambda: self.updater._download is None)
        for signal in self.signals.values():
            signal.assert_not_called()
        self.assertEqual(self.files(), [self.appimage.name])

    def test_a_file_that_isnt_the_signed_one_is_thrown_away(self):
        self.signature = sign("9.0.0", hashlib.sha256(b"something else").hexdigest())
        self.updater.offer(UPDATE, asked=False, automatic=True)
        process_events_until(lambda: self.signals["failed"].called)
        self.assertFalse(self.signals["failed"].call_args.args[1])
        self.updater.finish()
        self.assertEqual(self.appimage.read_bytes(), b"old")
        self.assertEqual(self.files(), [self.appimage.name])

    def test_a_bad_signature_stops_before_the_download(self):
        self.signature = sign("0.1.0", hashlib.sha256(self.new).hexdigest())
        self.updater.offer(UPDATE, asked=True, automatic=False)
        assert self.updater.dialog is not None
        self.updater.dialog.install.click()
        process_events_until(lambda: self.signals["failed"].called)
        self.assertTrue(self.signals["failed"].call_args.args[1])
        self.assertEqual(self.information, [])

    def test_a_folder_it_cant_write_to_says_so(self):
        with mock.patch("updater_linux.tempfile.mkdtemp", side_effect=PermissionError):
            self.updater.offer(UPDATE, asked=False, automatic=True)
            process_events_until(lambda: self.signals["failed"].called)
        self.assertIn("can't change files in", self.signals["failed"].call_args.args[0])

    def test_skipping_and_putting_it_off(self):
        self.updater.offer(UPDATE, asked=True, automatic=False)
        assert self.updater.dialog is not None
        self.updater.dialog.later.click()
        self.signals["skipped"].assert_not_called()
        self.updater.offer(UPDATE, asked=True, automatic=False)
        self.updater.dialog.skip.click()
        self.signals["skipped"].assert_called_once_with("9.0.0")
        self.assertEqual(self.information, [])

    def test_it_needs_the_zsync_file_too(self):
        self.assertTrue(self.updater.can_install(UPDATE))
        self.assertFalse(self.updater.can_install(UpdateAvailable("9.0.0", "", "v9.0.0", "", frozenset({f"{LINUX}.sig"}))))

    def test_other_programs_dont_get_our_libraries(self):
        ours = {"LD_LIBRARY_PATH": "/tmp/ours", "LD_LIBRARY_PATH_ORIG": "/theirs", "APPIMAGE": "/a", "APPDIR": "/b", "_PYI_ARCHIVE_FILE": "c", "HOME": "/home"}
        with mock.patch.dict(os.environ, ours, clear=True):
            self.assertEqual(clean_environment(), {"LD_LIBRARY_PATH": "/theirs", "HOME": "/home"})

class TestUpdateDialog(unittest.TestCase):
    def test_it_shows_the_versions_and_the_notes(self):
        dialog = UpdateDialog(UPDATE, "0.4.0")
        self.addCleanup(dialog.deleteLater)
        self.assertIn("9.0.0", dialog.heading.text())
        self.assertIn("0.4.0", dialog.text.text())
        self.assertEqual(dialog.notes.toPlainText().strip(), "New things")

    def test_closing_it_only_cancels_a_download(self):
        for downloading in (False, True):
            with self.subTest(downloading=downloading):
                dialog = UpdateDialog(UPDATE, "0.4.0")
                self.addCleanup(dialog.deleteLater)
                cancelled = mock.Mock()
                dialog.cancel_requested.connect(cancelled)
                dialog.show()
                if downloading:
                    dialog.show_progress()
                dialog.close()
                self.assertEqual(cancelled.called, downloading)

if __name__ == "__main__":
    unittest.main()
