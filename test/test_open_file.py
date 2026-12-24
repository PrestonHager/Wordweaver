# test/test_open_file.py
#
# Opening a Project file given on the command line, or by macOS when you double-click one (#348).

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.append(str(SRC))

from PyQt6.QtCore import QCoreApplication, QEvent
from PyQt6.QtWidgets import QApplication, QMessageBox

from main import App, WordweaverApplication, parse_arguments, startup_project
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class OpenFileTestCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        # The last-opened Project's file is kept in the cache folder, so use one of our own.
        self.cache = self.folder / "cache"
        self.cache.mkdir()
        patch = mock.patch("main.user_cache_path", return_value=self.cache)
        patch.start()
        self.addCleanup(patch.stop)

    def saved(self, name: str) -> Path:
        project = Project(name)
        project.add_language("Testish")
        file = self.folder / f"{name}.wwproj"
        project.save(file)
        return file

    def damaged(self) -> Path:
        file = self.saved("Damaged")
        file.write_bytes(file.read_bytes()[:-10])
        return file

    def remember(self, file: Path):
        (self.cache / ".editor").write_text(str(file), encoding="utf-8")

class TestArguments(unittest.TestCase):
    def test_the_project_file_is_optional(self):
        self.assertIsNone(parse_arguments([]).project)
        self.assertEqual(parse_arguments(["My Language.wwproj"]).project, "My Language.wwproj")
        self.assertEqual(parse_arguments(["-v", "DEBUG", "a.wwproj"]).project, "a.wwproj")

class TestStartupProject(OpenFileTestCase):
    def test_the_given_file_comes_before_the_last_opened_one(self):
        self.remember(self.saved("Last"))
        project, error = startup_project(str(self.saved("Given")))
        assert project is not None
        self.assertEqual(project.name, "Given")
        self.assertIsNone(error)

    def test_a_relative_path_is_made_absolute(self):
        # The last-opened file is remembered by its path, which has to work from any folder next time.
        file = self.saved("Given")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.folder)
        project, _ = startup_project("Given.wwproj")
        assert project is not None and project.file is not None
        self.assertTrue(os.path.isabs(project.file))
        self.assertTrue(os.path.samefile(project.file, file))
        os.chdir(SRC)

    def test_no_file_opens_the_last_one(self):
        self.remember(self.saved("ʃaŋ"))
        project, error = startup_project(None)
        assert project is not None
        self.assertEqual(project.name, "ʃaŋ")
        self.assertIsNone(error)

    def test_no_file_and_no_last_one_opens_nothing(self):
        self.assertEqual(startup_project(None), (None, None))

    def test_a_missing_last_file_is_quiet(self):
        self.remember(self.folder / "gone.wwproj")
        self.assertEqual(startup_project(None), (None, None))

    def test_an_unreadable_cache_file_is_quiet(self):
        # Older versions wrote it in the system's encoding instead of UTF-8.
        (self.cache / ".editor").write_bytes("C:\\Users\\José\\a.wwproj".encode("cp1252"))
        self.assertEqual(startup_project(None), (None, None))

    def test_a_missing_file_gives_an_error_and_still_starts(self):
        self.remember(self.saved("Last"))
        project, error = startup_project(str(self.folder / "gone.wwproj"))
        assert project is not None and error is not None
        self.assertEqual(project.name, "Last")
        self.assertIn("gone.wwproj", error)
        self.assertIn("doesn't exist", error)

    def test_a_damaged_file_gives_an_error(self):
        other = self.folder / "notes.wwproj"
        other.write_text("not a Project")
        for file, reason in ((self.damaged(), "The file ends in the middle of a chunk"), (other, "This isn't a Wordweaver Project file")):
            with self.subTest(file=file.name):
                project, error = startup_project(str(file))
                self.assertIsNone(project)
                assert error is not None
                self.assertIn(file.name, error)
                self.assertIn(reason, error)

class TestOpenInWindow(OpenFileTestCase):
    def setUp(self):
        super().setUp()
        theme.mode = "light"
        theme.apply(app)
        self.first = Project.load(self.saved("First"))
        self.window = App(self.first)
        self.addCleanup(setattr, self.window, "project", None)

    def error_box(self) -> QMessageBox | None:
        return self.window.open_error_box

    def test_it_switches_to_the_project(self):
        self.window._open_page("lexicon")
        self.window.open_project_file(str(self.saved("Second")))
        assert self.window.project is not None
        self.assertEqual(self.window.project.name, "Second")
        self.assertIn("Second", self.window.windowTitle())
        self.assertIs(self.window.pages.currentWidget(), self.window.overview_page)
        self.assertEqual(self.window.language_picker.currentText(), "Testish")

    def test_a_bad_file_says_so_and_keeps_the_project(self):
        for file in (self.damaged(), self.folder / "gone.wwproj"):
            with self.subTest(file=file.name):
                self.window.open_project_file(str(file))
                self.assertIs(self.window.project, self.first)
                box = self.error_box()
                assert box is not None
                self.assertIn(file.name, box.text())
                box.close()

    def test_unsaved_changes_are_asked_about_first(self):
        self.first.name = "Changed"
        second = str(self.saved("Second"))
        with mock.patch.object(self.window, "prompt_save", return_value=False) as prompt:
            self.window.open_project_file(second)
        prompt.assert_called_once()
        self.assertIs(self.window.project, self.first)

    def test_the_open_file_isnt_loaded_again(self):
        # Loading it again would ask about unsaved changes, and could throw them away.
        self.first.name = "Changed"
        with mock.patch.object(self.window, "prompt_save") as prompt:
            self.window.open_project_file(str(self.folder / "First.wwproj"))
        prompt.assert_not_called()
        self.assertIs(self.window.project, self.first)

    def test_it_waits_for_an_open_dialog(self):
        # A dialog may still be editing the open Project.
        dialog = QMessageBox(self.window)
        dialog.open()
        QCoreApplication.processEvents()
        self.window.open_project_file(str(self.saved("Second")))
        self.assertIs(self.window.project, self.first)
        dialog.close()
        QCoreApplication.processEvents()
        self.window._open_waiting_file()
        assert self.window.project is not None
        self.assertEqual(self.window.project.name, "Second")

class TestFileOpenEvent(unittest.TestCase):
    # PyQt can't make a QFileOpenEvent, and there can only be one QApplication, so these use stand-ins for both.
    def setUp(self):
        self.application = SimpleNamespace(waiting_file=None, open_file=None)

    def send(self, file: str):
        event = SimpleNamespace(type=lambda: QEvent.Type.FileOpen, file=lambda: file)
        return WordweaverApplication.event(self.application, event)  # pyright: ignore[reportArgumentType]

    def test_a_file_from_before_the_window_waits_for_it(self):
        self.assertTrue(self.send("/tmp/a.wwproj"))
        self.assertEqual(self.application.waiting_file, "/tmp/a.wwproj")

    def test_later_files_go_to_the_window(self):
        self.application.open_file = mock.Mock()
        self.assertTrue(self.send("/tmp/b.wwproj"))
        self.application.open_file.assert_called_once_with("/tmp/b.wwproj")
        self.assertIsNone(self.application.waiting_file)

    def test_an_event_without_a_file_is_ignored(self):
        self.assertFalse(self.send(""))

class TestMain(OpenFileTestCase):
    def start(self, *args: str) -> str:
        """Start the whole app in its own process, away from the user's files, and say what it opened."""
        code = f"""
import sys
from pathlib import Path
sys.path.insert(0, {str(SRC)!r})
from self_test import isolate
isolate(Path({str(self.folder)!r}))
import main
from PyQt6.QtWidgets import QApplication
def look(app=None):
    window = next(w for w in QApplication.topLevelWidgets() if isinstance(w, main.App))
    print("OPENED", ascii(window.project and window.project.name), window.isVisible(), "ERROR", ascii(window.open_error_box and window.open_error_box.text()))
main.WordweaverApplication.exec = look
main.App.check_for_updates_on_startup = lambda self: None
main.main()
"""
        done = subprocess.run([sys.executable, "-c", code, *args], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_it_opens_the_file(self):
        self.remember(self.saved("Last"))
        self.assertIn("OPENED 'Given' True ERROR None", self.start(str(self.saved("Given"))))
        self.assertIn("OPENED 'Last' True ERROR None", self.start())

    def test_a_missing_file_still_starts(self):
        output = self.start(str(self.folder / "gone.wwproj"))
        self.assertIn("OPENED None True ERROR", output)
        self.assertIn("gone.wwproj", output)

if __name__ == "__main__":
    unittest.main()
