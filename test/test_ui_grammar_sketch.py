# test/test_ui_grammar_sketch.py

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

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialogButtonBox
from pypdf import PdfReader

from grammar_sketch import SECTIONS
from grammar_sketch_dialog import ExportGrammarSketchDialog
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

def text_of(file: str) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(Path(file).read_bytes())).pages)

class TestExportGrammarSketch(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "a"])
        self.window = App(self.project)
        self.folder = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.folder.cleanup()
        self.window.project = None
        self.window.deleteLater()

    def dialog(self) -> ExportGrammarSketchDialog:
        dialog = ExportGrammarSketchDialog(self.project, self.language, self.window, QSize(1600, 1000))
        self.addCleanup(dialog.deleteLater)
        return dialog

    def click_export(self, dialog: ExportGrammarSketchDialog, file: str | None):
        with mock.patch.object(dialog, "choose_file", return_value=file) as choose:
            button = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
            self.assertIsNotNone(button)
            button.click()
        return choose

    def test_lists_every_section(self):
        dialog = self.dialog()
        titles = [dialog.section_list.item(row).text() for row in range(dialog.section_list.count())]  # pyright: ignore[reportOptionalMemberAccess]  Every row has an item.
        # The part's heading, then its sections, all turned on.
        self.assertEqual(titles[:6], ["Sound System", "Phoneme Inventory", "Phoneme Classes", "Allophone Rules", "Suprasegmentals", "Phonotactics"])
        self.assertTrue(all(dialog.is_included(s.key) for s in SECTIONS))
        # The first section is picked, ready for notes.
        self.assertEqual(dialog.notes_label.text(), "Notes for Phoneme Inventory")
        self.assertTrue(dialog.notes_input.isEnabled())

    def test_exporting_with_choices_and_notes(self):
        dialog = self.dialog()
        dialog.description_input.setPlainText("  Spoken by the river people.  ")
        dialog.notes_input.setPlainText("Only two sounds.")
        dialog.select("phonotactics")
        self.assertEqual(dialog.notes_input.toPlainText(), "")
        dialog.notes_input.setPlainText("Words are short.")
        dialog.select("phoneme_inventory")
        # Switching back shows the notes written before.
        self.assertEqual(dialog.notes_input.toPlainText(), "Only two sounds.")
        dialog.set_included("allophone_rules", False)
        file = str(Path(self.folder.name) / "Testish.pdf")
        choose = self.click_export(dialog, file)
        choose.assert_called_once_with("Testish Grammar Sketch.pdf")
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertEqual(dialog.file, Path(file))
        # Everything stays on the Language for next time, and is in the PDF.
        settings = self.language.grammar_sketch
        self.assertEqual(self.language.description, "Spoken by the river people.")
        self.assertEqual(settings.notes("phoneme_inventory"), "Only two sounds.")
        self.assertEqual(settings.notes("phonotactics"), "Words are short.")
        self.assertFalse(settings.is_included("allophone_rules"))
        text = text_of(file)
        for part in ("Spoken by the river people.", "Only two sounds.", "Words are short."):
            self.assertIn(part, text)
        self.assertNotIn("Allophone Rules", text)
        again = self.dialog()
        self.assertFalse(again.is_included("allophone_rules"))
        self.assertEqual(again.notes_input.toPlainText(), "Only two sounds.")

    def test_cancelling_the_file_changes_nothing(self):
        dialog = self.dialog()
        dialog.notes_input.setPlainText("New")
        dialog.set_included("phonotactics", False)
        self.click_export(dialog, None)
        self.assertEqual(self.language.grammar_sketch.changed(), [])
        self.assertIsNone(dialog.file)

    def test_a_file_that_cant_be_written(self):
        dialog = self.dialog()
        dialog.notes_input.setPlainText("New")
        dialog.description_input.setPlainText("New")
        self.click_export(dialog, str(Path(self.folder.name) / "missing" / "x.pdf"))
        self.assertFalse(dialog.error.isHidden())
        self.assertIn("Couldn't save the Grammar Sketch", dialog.error.text())
        self.assertEqual(self.language.grammar_sketch.changed(), [])
        self.assertEqual(self.language.description, "")
        self.assertIsNone(dialog.file)

    def test_unknown_sections_are_kept(self):
        self.language.grammar_sketch.set_notes("from_the_future", "Later")
        dialog = self.dialog()
        self.click_export(dialog, str(Path(self.folder.name) / "x.pdf"))
        self.assertEqual(self.language.grammar_sketch.notes("from_the_future"), "Later")

    def test_the_menu_action(self):
        action = self.window.menu_actions["export_grammar_sketch"]
        self.assertTrue(action.isEnabled())
        self.assertIn("Grammar Sketch as PDF", action.text())
        file = str(Path(self.folder.name) / "Testish Grammar Sketch.pdf")

        def run(dialog: ExportGrammarSketchDialog) -> int:
            dialog.notes_input.setPlainText("From the menu.")
            with mock.patch.object(dialog, "choose_file", return_value=file):
                dialog.export()
            return dialog.result()
        with mock.patch.object(ExportGrammarSketchDialog, "exec", new=run):
            action.trigger()
        self.assertTrue(Path(file).exists())
        self.assertEqual(self.language.grammar_sketch.notes("phoneme_inventory"), "From the menu.")
        self.assertIn("Exported the Grammar Sketch", self.window.status_bar.currentMessage())

    def test_the_menu_action_needs_a_project(self):
        with mock.patch.object(self.window, "prompt_save", return_value=True):
            self.window.close_project()
        self.assertFalse(self.window.menu_actions["export_grammar_sketch"].isEnabled())

    def test_dark_mode(self):
        theme.mode = "dark"
        theme.apply(app)
        try:
            dialog = self.dialog()
            dialog.show()
            app.processEvents()
            self.assertGreaterEqual(dialog.width(), 640)
            self.assertNotEqual(dialog.palette().color(dialog.backgroundRole()).lightness(), 255)
        finally:
            theme.mode = "light"
            theme.apply(app)

if __name__ == "__main__":
    unittest.main()
