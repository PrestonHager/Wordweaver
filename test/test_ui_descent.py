# test/test_ui_descent.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from entry_editor import EntryEditor, etymon_text
from main import App
from pages import LanguageCard
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestDescentUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def cards(self) -> dict[str, LanguageCard]:
        layout = self.window.overview_page.cards
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        return {card.language.name: card for card in widgets if isinstance(card, LanguageCard)}

    def test_add_daughter_from_the_card(self):
        with mock.patch("main.QInputDialog.getText", return_value=("Test", True)):
            self.window.overview_page.daughter_requested.emit(self.proto)
        daughter = self.project.languages[1]
        self.assertEqual(daughter.name, "Test")
        self.assertIs(self.window.language, daughter)
        self.assertEqual(self.project.descents.parents(daughter), [self.proto])
        # The daughter's card says where it came from, and can Recalculate. The parent's can't.
        cards = self.cards()
        label = cards["Test"].descent_label
        assert label is not None
        self.assertEqual(label.text(), "Descends from Proto-Test")
        self.assertIsNotNone(cards["Test"].recalculate_button)
        self.assertIsNone(cards["Proto-Test"].recalculate_button)

    def test_add_parent_picks_from_the_languages_that_fit(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        other = self.project.add_language("Substrate")
        self.window._update_project_view()
        with mock.patch("main.QInputDialog.getItem", return_value=("Substrate", True)) as get_item:
            self.window.overview_page.parent_requested.emit(daughter)
        # Only Languages that wouldn't make a loop or a repeat are offered.
        self.assertEqual(get_item.call_args.args[3], ["Substrate"])
        self.assertEqual(self.project.descents.parents(daughter), [self.proto, other])
        label = self.cards()["Test"].descent_label
        assert label is not None
        self.assertEqual(label.text(), "Descends from Proto-Test, Substrate")
        # With nothing left to offer, it just says so.
        with mock.patch("main.QMessageBox.information") as information, mock.patch("main.QInputDialog.getItem") as get_item:
            self.window.add_parent(daughter)
        information.assert_called_once()
        get_item.assert_not_called()

    def test_recalculate_fills_the_lexicon_and_shows_etymons(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.window._update_project_view()
        self.window.overview_page.recalculate_requested.emit(daughter)
        self.assertIn("1 added", self.window.status_bar.currentMessage())
        [entry] = list(daughter.lexicon)
        self.assertEqual(str(entry.form), "kata")
        # Recalculating again changes nothing.
        self.window.recalculate(daughter)
        self.assertIn("already up to date", self.window.status_bar.currentMessage())
        # The Lexicon page shows the picked Entry's Etymon.
        self.window._open_page("lexicon", daughter)
        page = self.window.lexicon_page
        page.lexicon_list.setCurrentRow(0)
        self.assertIn("Inherited from Proto-Test: /kata/ 'dog'", page.derivation_label.text())
        # And so does the Entry editor.
        editor = EntryEditor(daughter, entry, descents=self.project.descents)
        self.assertEqual(editor.etymon_fields.texts(), ["Inherited from Proto-Test: /kata/ 'dog'"])
        editor.deleteLater()
        # A Coinage has no Etymons to show.
        coinage = EntryEditor(self.proto, self.dog, descents=self.project.descents)
        self.assertEqual(coinage.etymon_fields.texts(), [])
        self.assertFalse(coinage.etymon_fields.empty_label.isHidden())
        coinage.deleteLater()

    def test_etymon_text_for_a_removed_entry(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        [entry] = list(daughter.lexicon)
        self.proto.lexicon.remove(self.dog)
        self.assertEqual(etymon_text(entry.etymons[0], self.project.descents), "Inherited from an Entry that's been removed")
        self.assertEqual(etymon_text(entry.etymons[0], None), f"Inherited from Entry {self.dog.id}")

if __name__ == "__main__":
    unittest.main()
