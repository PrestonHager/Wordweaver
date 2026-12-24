# test/test_ui_dictionary_export.py

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QApplication, QDialogButtonBox
from pypdf import PdfReader

from dictionary_export_dialog import ExportDictionaryDialog
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestExportDictionary(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "a"])
        self.language.lexicon.add("ka", ["dog"])
        self.language.lexicon.add("", ["unspoken"])
        self.window = App(self.project)
        self.folder = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.folder.cleanup()
        self.window.project = None
        self.window.deleteLater()

    def dialog(self) -> ExportDictionaryDialog:
        dialog = ExportDictionaryDialog(self.project, self.language, self.window, QSize(1600, 1000))
        self.addCleanup(dialog.deleteLater)
        return dialog

    def click_export(self, dialog: ExportDictionaryDialog, file: str | None):
        with mock.patch.object(dialog, "choose_file", return_value=file) as choose:
            button = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
            self.assertIsNotNone(button)
            button.click()
        return choose

    def test_exporting_with_a_description(self):
        dialog = self.dialog()
        self.assertEqual(dialog.description_input.toPlainText(), "")
        self.assertIn("1 Entry will go in it", dialog.summary.text())
        self.assertIn("since there's no Orthography yet", dialog.summary.text())
        self.assertIn("1 unfinished Entry without a Form won't", dialog.summary.text())
        dialog.description_input.setPlainText("  Spoken by the river people.  ")
        file = str(Path(self.folder.name) / "Testish.pdf")
        choose = self.click_export(dialog, file)
        choose.assert_called_once_with("Testish Dictionary.pdf")
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertEqual(dialog.file, Path(file))
        # The description stays on the Language for next time, and is on the title page.
        self.assertEqual(self.language.description, "Spoken by the river people.")
        title_page = PdfReader(io.BytesIO(Path(file).read_bytes())).pages[0].extract_text()
        self.assertIn("Spoken by the river people.", title_page)
        self.assertEqual(self.dialog().description_input.toPlainText(), "Spoken by the river people.")

    def test_directions_and_filters(self):
        animals = self.project.tags.add("animals")
        noun = self.language.grammar.add_part_of_speech("noun")
        verb = self.language.grammar.add_part_of_speech("verb")
        dog = next(entry for entry in self.language.lexicon if not entry.is_unfinished)
        self.language.lexicon.tag(dog, animals)
        self.language.grammar.set_part_of_speech(dog, noun)
        run = self.language.lexicon.add("ak", ["run"])
        self.language.grammar.set_part_of_speech(run, verb)
        dialog = self.dialog()
        self.assertIn("Testish to English", dialog.conlang_box.text())
        self.assertIn("English to Testish", dialog.native_box.text())
        self.assertTrue(dialog.conlang_box.isChecked() and dialog.native_box.isChecked())
        self.assertIn("2 Entries will go in it", dialog.summary.text())
        self.assertEqual(dialog.tag_list.count(), 1)
        self.assertEqual(dialog.part_of_speech_list.count(), 2)
        # Checking a Tag filters the Entries, and the summary says so.
        tag_item = dialog.tag_list.item(0)
        assert tag_item is not None
        tag_item.setCheckState(Qt.CheckState.Checked)
        self.assertIn("1 Entry will go in it", dialog.summary.text())
        self.assertIn("1 Entry the filters leave out won't", dialog.summary.text())
        self.assertEqual(dialog.checked_tags(), [animals])
        # Neither direction can't be exported.
        ok = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert ok is not None
        dialog.conlang_box.setChecked(False)
        dialog.native_box.setChecked(False)
        self.assertFalse(ok.isEnabled())
        self.assertIn("at least one direction", dialog.summary.text())
        dialog.native_box.setChecked(True)
        self.assertTrue(ok.isEnabled())
        file = str(Path(self.folder.name) / "Animals.pdf")
        self.click_export(dialog, file)
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(Path(file).read_bytes())).pages)
        self.assertIn("English–Testish", text)
        self.assertNotIn("Testish–English", text)
        self.assertIn("dog", text)
        self.assertNotIn("run", text)

    def test_no_filters_without_tags_or_parts_of_speech(self):
        dialog = self.dialog()
        self.assertTrue(dialog.tag_list.isHidden())
        self.assertTrue(dialog.part_of_speech_list.isHidden())

    def test_cancelling_the_file_changes_nothing(self):
        dialog = self.dialog()
        dialog.description_input.setPlainText("New")
        self.click_export(dialog, None)
        self.assertEqual(self.language.description, "")
        self.assertIsNone(dialog.file)

    def test_a_file_that_cant_be_written(self):
        dialog = self.dialog()
        dialog.description_input.setPlainText("New")
        self.click_export(dialog, str(Path(self.folder.name) / "missing" / "x.pdf"))
        self.assertFalse(dialog.error.isHidden())
        self.assertIn("Couldn't save the dictionary", dialog.error.text())
        self.assertEqual(self.language.description, "")
        self.assertIsNone(dialog.file)

    def test_the_menu_action(self):
        action = self.window.menu_actions["export_dictionary"]
        self.assertTrue(action.isEnabled())
        self.assertIn("Dictionary as PDF", action.text())
        file = str(Path(self.folder.name) / "Testish Dictionary.pdf")

        def run(dialog: ExportDictionaryDialog) -> int:
            dialog.description_input.setPlainText("From the menu.")
            with mock.patch.object(dialog, "choose_file", return_value=file):
                dialog.export()
            return dialog.result()
        with mock.patch.object(ExportDictionaryDialog, "exec", new=run):
            action.trigger()
        self.assertTrue(Path(file).exists())
        self.assertEqual(self.language.description, "From the menu.")
        self.assertIn("Exported the dictionary", self.window.status_bar.currentMessage())

    def test_the_menu_action_needs_a_project(self):
        with mock.patch.object(self.window, "prompt_save", return_value=True):
            self.window.close_project()
        self.assertFalse(self.window.menu_actions["export_dictionary"].isEnabled())

    def test_dark_mode(self):
        theme.mode = "dark"
        theme.apply(app)
        try:
            dialog = self.dialog()
            dialog.show()
            app.processEvents()
            self.assertGreaterEqual(dialog.width(), 420)
            self.assertNotEqual(dialog.palette().color(dialog.backgroundRole()).lightness(), 255)
        finally:
            theme.mode = "light"
            theme.apply(app)

if __name__ == "__main__":
    unittest.main()
