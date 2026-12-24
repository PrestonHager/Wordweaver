# test/test_ui_new_project.py
#
# File > New Project asks about unsaved changes before it replaces the open Project, like Open and Close do.

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QMessageBox

from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestNewProject(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "Old.wwproj"
        self.project = Project("Old")
        self.project.add_language("Testish")
        self.project.save(self.file)
        theme.mode = "light"
        theme.apply(app)
        self.window = App(self.project)
        self.addCleanup(setattr, self.window, "project", None)

    def new_project(self, answer: QMessageBox.StandardButton, named: bool = True):
        """Pick New Project, and return the mocks for the unsaved changes question and the name prompt."""
        with (mock.patch("main.QMessageBox.warning", return_value=answer) as question,
              mock.patch("main.QInputDialog.getText", return_value=("New", named)) as name):
            self.window.new_project()
        return question, name

    def change(self):
        self.project.languages[0].lexicon.add("kata", ["cat"])
        self.assertTrue(self.project.is_dirty)

    def saved_words(self) -> int:
        return len(list(Project.load(self.file).languages[0].lexicon))

    def test_cancel_keeps_the_open_project(self):
        self.change()
        question, name = self.new_project(QMessageBox.StandardButton.Cancel)
        question.assert_called_once()
        name.assert_not_called()
        self.assertIs(self.window.project, self.project)
        self.assertTrue(self.project.is_dirty)

    def test_save_saves_it_first(self):
        self.change()
        self.new_project(QMessageBox.StandardButton.Save)
        self.assertEqual(self.saved_words(), 1)
        self.assertEqual(self.window.project.name, "New")

    def test_discard_leaves_the_file_as_it_was(self):
        self.change()
        self.new_project(QMessageBox.StandardButton.Discard)
        self.assertEqual(self.saved_words(), 0)
        self.assertEqual(self.window.project.name, "New")

    def test_cancelling_the_name_after_discard_keeps_the_changes(self):
        self.change()
        self.new_project(QMessageBox.StandardButton.Discard, named=False)
        self.assertIs(self.window.project, self.project)
        self.assertTrue(self.project.is_dirty)

    def test_no_changes_or_no_project_doesnt_ask(self):
        question, _ = self.new_project(QMessageBox.StandardButton.Cancel)
        question.assert_not_called()
        self.assertEqual(self.window.project.name, "New")
        self.assertIn(self.window.language, self.window.project.languages)
        self.window.project = None
        question, _ = self.new_project(QMessageBox.StandardButton.Cancel)
        question.assert_not_called()
        self.assertEqual(self.window.project.name, "New")

if __name__ == "__main__":
    unittest.main()
