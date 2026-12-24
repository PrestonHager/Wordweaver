# test/test_ui_detach.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QDialog

from detach_dialog import DetachDialog, detach_text
from entry_editor import EntryEditor, etymon_text
from main import App
from pages import LanguageCard
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestDetachUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "d"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "t > d / V_V")
        self.project.recalculate(self.daughter)
        self.window = App(self.project)
        self.window._open_page("overview", self.daughter)
        self.dialogs: list[DetachDialog] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()
        self.window.project = None
        self.window.deleteLater()

    def cards(self) -> dict[str, LanguageCard]:
        layout = self.window.overview_page.cards
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        return {card.language.name: card for card in widgets if isinstance(card, LanguageCard)}

    def dialog(self) -> DetachDialog:
        dialog = DetachDialog(self.project, self.daughter)
        self.dialogs.append(dialog)
        return dialog

    def test_only_daughters_have_the_button(self):
        cards = self.cards()
        self.assertIsNotNone(cards["Test"].detach_button)
        self.assertIsNone(cards["Proto-Test"].detach_button)

    def test_it_asks_before_detaching(self):
        button = self.cards()["Test"].detach_button
        assert button is not None
        # Saying no leaves the link alone.
        with mock.patch("main.DetachDialog.exec", return_value=QDialog.DialogCode.Rejected) as exec_:
            button.click()
        exec_.assert_called_once()
        self.assertEqual(self.descents.parents(self.daughter), [self.proto])
        # Saying yes detaches it, keeps the Form, and the card isn't a daughter's any more.
        with mock.patch("main.DetachDialog.exec", return_value=QDialog.DialogCode.Accepted):
            button.click()
        self.assertEqual(self.descents.parents(self.daughter), [])
        [entry] = list(self.daughter.lexicon)
        self.assertEqual(str(entry.form), "kada")
        self.assertFalse(entry.is_inherited)
        self.assertIn("Detached Test from Proto-Test: 1 inherited Entry is ordinary now.", self.window.status_bar.currentMessage())
        self.assertIsNone(self.cards()["Test"].detach_button)

    def test_the_dialog_says_what_will_happen(self):
        [entry] = list(self.daughter.lexicon)
        self.descents.add_stage(self.link, "Middle Test")
        dialog = self.dialog()
        self.assertTrue(dialog.link_picker.isHidden())
        self.assertIs(dialog.descent, self.link)
        self.assertEqual(dialog.text.text(), detach_text(self.proto, self.daughter, self.descents.detach_plan(self.link)))
        text = dialog.text.text()
        self.assertIn("1 inherited Entry from Proto-Test will become ordinary Entries", text)
        self.assertIn("The link's 1 Change and 1 Stage will be removed.", text)
        self.assertNotIn("Exception", text)

    def test_with_two_parents_it_asks_which(self):
        other = self.project.add_language("Substrate")
        other.lexicon.add("ma", ["mother"])
        other.lexicon.add("ta", ["father"])
        second = self.descents.link(other, self.daughter)
        self.project.recalculate(self.daughter)
        [mother, _] = [e for e in self.daughter.lexicon if e.etymons[0].descent_id == second.id]
        self.descents.add_exception(mother, form=mother.form)
        dialog = self.dialog()
        self.assertFalse(dialog.link_picker.isHidden())
        self.assertEqual([dialog.link_picker.itemText(i) for i in range(dialog.link_picker.count())], ["From Proto-Test", "From Substrate"])
        dialog.link_picker.setCurrentIndex(1)
        self.assertIs(dialog.descent, second)
        self.assertIn("2 inherited Entries from Substrate", dialog.text.text())
        self.assertIn("1 Exception will be folded into its Entry.", dialog.text.text())
        # Picking the second parent in the app detaches only that one.
        with mock.patch("main.DetachDialog.exec", return_value=QDialog.DialogCode.Accepted), \
                mock.patch("main.DetachDialog.descent", new_callable=mock.PropertyMock, return_value=second):
            self.window.detach(self.daughter)
        self.assertEqual(self.descents.parents(self.daughter), [self.proto])

    def test_detached_etymons_show_and_can_be_removed(self):
        [entry] = list(self.daughter.lexicon)
        editor = EntryEditor(self.daughter, entry, descents=self.descents)
        # While it's inherited, the Etymon can't be taken off.
        editor.etymon_fields.etymon_list.setCurrentRow(0)
        self.assertFalse(editor.etymon_fields.remove_button.isEnabled())
        editor.deleteLater()
        self.descents.detach(self.link)
        self.assertEqual(etymon_text(entry.etymons[0], self.descents), "Inherited from Proto-Test: /kata/ 'dog' (detached)")
        editor = EntryEditor(self.daughter, entry, descents=self.descents)
        self.assertEqual(editor.etymon_fields.texts(), ["Inherited from Proto-Test: /kata/ 'dog' (detached)"])
        # It's an ordinary Entry now, so there's no Exception row, and the detached Etymon can go.
        self.assertIsNone(editor.exception_label)
        editor.etymon_fields.etymon_list.setCurrentRow(0)
        self.assertTrue(editor.etymon_fields.remove_button.isEnabled())
        editor.deleteLater()

if __name__ == "__main__":
    unittest.main()
