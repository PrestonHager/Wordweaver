# test/test_ui_collation.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication

from dictionary_export import dictionary_entries
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestCollationCard(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "t", "a"])
        self.language.lexicon.add("ka", ["dog"])
        self.language.lexicon.add("ta", ["water"])
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.roman = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("k", "k"), ("t", "t"), ("a", "a")):
            self.roman.add_rule(phonemes, self.roman.parse_graphemes(text))
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.collation_card
        self.window.nav_buttons["orthographies"].click()
        self.changes = []
        self.page.changed.connect(lambda: self.changes.append(True))

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def headwords(self) -> list[str]:
        return [item.headword for item in dictionary_entries(self.language)]

    def test_starts_in_script_order(self):
        self.assertIs(self.card.orthography, self.roman)
        self.assertFalse(self.card.isHidden())
        self.assertEqual(self.card.order_input.text(), "")
        self.assertIn("Latin's Grapheme order", self.card.summary.text())
        self.assertFalse(self.card.reset_button.isEnabled())
        self.assertEqual(self.headwords(), ["ka", "ta"])

    def test_setting_and_resetting_the_order(self):
        self.card.order_input.setText("t k")
        self.card.set_button.click()
        self.assertEqual("".join(g.text or "" for g in self.roman.collation), "tk")
        self.assertEqual(self.headwords(), ["ta", "ka"])
        self.assertIn("Sorted t k, then the rest", self.card.summary.text())
        self.assertTrue(self.card.reset_button.isEnabled())
        self.assertTrue(self.changes)
        self.assertTrue(self.project.is_dirty)
        self.card.reset_button.click()
        self.assertEqual(self.roman.collation, [])
        self.assertEqual(self.card.order_input.text(), "")
        self.assertEqual(self.headwords(), ["ka", "ta"])

    def test_bad_order(self):
        self.card.order_input.setText("k k")
        self.card.set_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.assertIn("once", self.card.error.text())
        self.card.order_input.setText("k ж")
        self.card.set_button.click()
        self.assertIn("doesn't have a Grapheme", self.card.error.text())
        self.assertEqual(self.roman.collation, [])
        self.card.order_input.setText("k")
        self.card.set_button.click()
        self.assertTrue(self.card.error.isHidden())

    def test_the_box_shows_the_saved_order(self):
        self.roman.set_collation(self.roman.parse_graphemes("tak"))
        self.page.set_language(self.project, self.language)
        self.assertEqual(self.card.order_input.text(), "t a k")

    def test_hidden_without_an_orthography(self):
        self.language.orthographies.remove(self.roman)
        self.page.refresh()
        self.assertTrue(self.card.isHidden())

if __name__ == "__main__":
    unittest.main()
