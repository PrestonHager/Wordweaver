# test/test_ui_exports.py

import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestLiftExportUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Exports")
        self.language = self.project.add_language("Testish")
        self.language.lexicon.add("sa", ["sun"])
        self.window = App(self.project)
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        self.temp_dir.cleanup()

    def test_action_sits_next_to_the_csv_export(self):
        actions = [action.text() for action in self.window.file_menu.actions()]
        self.assertEqual(actions.index("Export Lexicon to &LIFT…"), actions.index("&Export Lexicon to CSV…") + 1)
        self.assertTrue(self.window.menu_actions["export_lift"].isEnabled())

    def test_action_is_off_without_a_project(self):
        self.window.project = None
        self.window._update_main_view()
        self.assertFalse(self.window.menu_actions["export_lift"].isEnabled())

    def test_exports_the_current_language(self):
        file = str(Path(self.temp_dir.name) / "Testish.lift")
        with mock.patch.object(self.window, "_ask_export_file", return_value=file) as ask:
            self.window.menu_actions["export_lift"].trigger()
        ask.assert_called_once_with("Testish.lift", "lift", "LIFT Lexicon (*.lift)")
        root = ET.parse(file).getroot()
        self.assertEqual(root.get("version"), "0.13")
        self.assertEqual([gloss.findtext("text") for gloss in root.iter("gloss")], ["sun"])
        self.assertIn(file, self.window.status_bar.currentMessage())

    def test_cancelling_writes_nothing(self):
        with mock.patch.object(self.window, "_ask_export_file", return_value=None), mock.patch("main.export_lift") as export:
            self.window.menu_actions["export_lift"].trigger()
        export.assert_not_called()

    def test_unwritable_file_warns(self):
        file = str(Path(self.temp_dir.name) / "missing" / "Testish.lift")
        with mock.patch.object(self.window, "_ask_export_file", return_value=file), mock.patch("main.QMessageBox.warning") as warning:
            self.window.menu_actions["export_lift"].trigger()
        warning.assert_called_once()
        self.assertFalse(Path(file).exists())

if __name__ == "__main__":
    unittest.main()
