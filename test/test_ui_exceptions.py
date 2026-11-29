# test/test_ui_exceptions.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QMessageBox

from entry_editor import EntryEditor, exception_text
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestExceptionsUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "d", "g"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.proto.lexicon.add("taka", ["fish"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.descents.add_sound_change(self.descents.links_into(self.daughter)[0], "t > d / V_V")
        self.project.recalculate(self.daughter)
        self.entry = next(e for e in self.daughter.lexicon if e.glosses == ("dog",))
        self.window = App(self.project)
        self.editors: list[EntryEditor] = []

    def tearDown(self):
        for editor in self.editors:
            editor.deleteLater()
        self.window.project = None
        self.window.deleteLater()

    def editor(self, language=None, entry=None) -> EntryEditor:
        editor = EntryEditor(language or self.daughter, entry or self.entry, descents=self.descents)
        self.editors.append(editor)
        return editor

    def lexicon_rows(self) -> list[str]:
        page = self.window.lexicon_page
        return [item.text() for item in (page.lexicon_list.item(i) for i in range(page.lexicon_list.count())) if item is not None]

    def test_editing_an_inherited_entry_in_the_editor_makes_an_exception(self):
        editor = self.editor()
        assert editor.exception_label is not None
        self.assertIn("kept as an Exception", editor.exception_label.text())
        editor.form_input.setText("gada")
        editor.glosses_input.setPlainText("wolf")
        editor.accept()
        exception = self.descents.exception_of(self.entry)
        assert exception is not None
        self.assertEqual(str(exception.form), "gada")
        self.assertIsNotNone(exception.definitions)
        # It survives Recalculation after the parent changes.
        self.proto.lexicon.edit(self.dog, glosses=["hound"])
        self.project.recalculate(self.daughter)
        self.assertEqual((str(self.entry.form), self.entry.glosses), ("gada", ("wolf",)))
        # Opening the editor again says what it keeps.
        label = self.editor().exception_label
        assert label is not None
        self.assertIn("It keeps the Form /gada/ (the Changes make /kada/) and the Definitions.", label.text())

    def test_saving_without_edits_makes_no_exception(self):
        self.editor().accept()
        self.assertIsNone(self.descents.exception_of(self.entry))

    def test_a_coinage_has_no_exception_row(self):
        self.assertIsNone(self.editor(self.proto, self.dog).exception_label)
        coinage = self.daughter.lexicon.add("gaga", ["goose"])
        editor = self.editor(self.daughter, coinage)
        self.assertIsNone(editor.exception_label)
        editor.form_input.setText("gag")
        editor.accept()
        self.assertEqual(self.descents.exceptions_into(self.daughter), [])

    def test_exception_text(self):
        exception = self.descents.add_exception(self.entry, form=self.entry.form)
        # A kept Form that's the same as the computed one doesn't say what the Changes make.
        self.assertEqual(exception_text(exception, self.descents), "keeps the Form /kada/")

    def test_the_lexicon_page_marks_lists_and_removes_exceptions(self):
        editor = self.editor()
        editor.form_input.setText("gada")
        editor.accept()
        self.window._open_page("lexicon", self.daughter)
        page = self.window.lexicon_page
        self.assertFalse(page.exceptions_filter.isHidden())
        self.assertEqual(sorted(self.lexicon_rows()), ["/gada/  dog  ✎ Exception", "/taka/  fish"])
        # The filter lists just the Entries with Exceptions.
        page.exceptions_filter.setChecked(True)
        self.assertEqual(self.lexicon_rows(), ["/gada/  dog  ✎ Exception"])
        page.lexicon_list.setCurrentRow(0)
        self.assertIn("Exception: keeps the Form /gada/ (the Changes make /kada/)", page.derivation_label.text())
        self.assertFalse(page.remove_exception_button.isHidden())
        # Saying no leaves it alone.
        with mock.patch("lexicon_page.QMessageBox.question", return_value=QMessageBox.StandardButton.No):
            page.remove_exception_button.click()
        self.assertIsNotNone(self.descents.exception_of(self.entry))
        with mock.patch("lexicon_page.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes) as question:
            page.remove_exception_button.click()
        self.assertIn("Recalculate Test", question.call_args.args[2])
        self.assertIsNone(self.descents.exception_of(self.entry))
        self.assertEqual(self.lexicon_rows(), [])
        # The Entry comes back as computed when the daughter is Recalculated.
        self.window.recalculate(self.daughter)
        self.assertEqual(str(self.entry.form), "kada")

    def test_the_filter_only_shows_for_a_daughter(self):
        self.window._open_page("lexicon", self.proto)
        page = self.window.lexicon_page
        self.assertTrue(page.exceptions_filter.isHidden())
        page.lexicon_list.setCurrentRow(0)
        self.assertTrue(page.remove_exception_button.isHidden())

if __name__ == "__main__":
    unittest.main()
