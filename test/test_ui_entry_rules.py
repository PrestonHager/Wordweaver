import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtWidgets import QApplication, QMessageBox

from entry_rules_card import REMOVED_GRAPHEME
from lexicon import Form
from main import App
from orthography import WritingSystemType
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestEntryRulesCard(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("s", "o", "l", "p", "a"):
            self.language.inventory.add(symbol)
        self.sun = self.language.lexicon.add(Form(["s", "o", "l"]), ["sun"])
        self.fire = self.language.lexicon.add(Form(["p", "a"]), ["fire"])
        self.glyphs = self.project.scripts.add("Glyphs")
        self.sun_glyph = self.glyphs.add_grapheme("U+E000", "sun")
        self.fire_glyph = self.glyphs.add_grapheme("U+E001", "fire")
        self.orthography = self.language.orthographies.add("Glyphs", self.glyphs, WritingSystemType.LOGOGRAPHY)
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.entry_rules_card
        self.window.nav_buttons["orthographies"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def add_rule(self, entry, graphemes: str):
        self.card.entry_picker.setCurrentIndex(self.card.entry_picker.findData(entry.id))
        self.card.graphemes_input.setText(graphemes)
        self.card.add_button.click()

    def lexicon_texts(self) -> list[str]:
        lexicon = self.window.lexicon_page.lexicon_list
        return [lexicon.item(row).text() for row in range(lexicon.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_card_shows_with_the_orthography(self):
        self.assertFalse(self.card.isHidden())
        self.assertIs(self.card.orthography, self.orthography)
        self.assertEqual(self.card.count.text(), "0")
        self.assertEqual([self.card.entry_picker.itemText(i) for i in range(self.card.entry_picker.count())], ["/sol/  sun", "/pa/  fire"])
        self.orthography.add_rule(["s"], [])
        self.language.orthographies.remove(self.orthography)
        self.page.refresh()
        self.assertTrue(self.card.isHidden())

    def test_add_update_and_remove_entry_rules(self):
        self.add_rule(self.sun, "U+E000")
        rule = self.orthography.entry_rule_for(self.sun)
        assert rule is not None
        self.assertEqual(rule.grapheme_ids, (self.sun_glyph.id,))
        table = self.card.table
        self.assertEqual([table.item(0, column).text() for column in range(3)],  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
                         ["/sol/  sun", "", "sun"])
        self.assertEqual(self.card.count.text(), "1")
        # The gap report and the Lexicon follow it: the sun has a logogram, and the fire is a gap.
        self.assertEqual(self.page.gap_card.count.text(), "1")
        self.assertIn("/pa/", self.page.gap_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIn("⟨⟩", self.lexicon_texts()[0])
        # A second one for the same Entry, or none at all, shows an error.
        self.add_rule(self.sun, "U+E001")
        self.assertFalse(self.card.error.isHidden())
        self.add_rule(self.fire, "")
        self.assertFalse(self.card.error.isHidden())
        self.card.entry_picker.setEditText("not an entry")
        self.card.graphemes_input.setText("U+E001")
        self.card.add_button.click()
        self.assertIn("Pick an Entry", self.card.error.text())
        self.assertEqual(len(self.orthography.entry_rules), 1)
        # Picking a row fills the boxes, ready to update it.
        table.selectRow(0)
        self.assertEqual(self.card.picked_entry(), self.sun)
        self.assertEqual(self.card.graphemes_input.text(), "U+E000")
        self.card.graphemes_input.setText("U+E000 U+E001")
        self.card.update_button.click()
        self.assertTrue(self.card.error.isHidden())
        self.assertEqual(self.orthography.spell(self.sun).text(), "")
        self.assertEqual(table.item(0, 2).text(), "sun + fire")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.card.remove_button.click()
        self.assertEqual(self.orthography.entry_rules, [])
        self.assertEqual(self.page.gap_card.count.text(), "2")

    def test_removing_an_orthography_with_only_entry_rules_asks_first(self):
        self.add_rule(self.sun, "U+E000")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
            self.page.list_card.remove_button.click()
        question.assert_called_once()
        self.assertEqual(len(self.language.orthographies), 1)

    def test_lexicon_edits_reach_the_card(self):
        self.add_rule(self.fire, "U+E001")
        water = self.language.lexicon.add(Form(["a"]), ["water"])
        self.language.lexicon.remove(self.fire)
        self.page.refresh()
        self.assertEqual(self.card.table.rowCount(), 0)
        self.assertNotEqual(self.card.entry_picker.findData(water.id), -1)
        self.assertEqual(self.card.entry_picker.findData(self.fire.id), -1)

    def test_broken_rule_is_shown(self):
        self.add_rule(self.sun, "U+E000")
        self.glyphs.remove_grapheme(self.sun_glyph)
        self.page.refresh()
        self.assertIn(REMOVED_GRAPHEME, self.card.table.item(0, 2).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertTrue(self.card.table.item(0, 0).toolTip())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_saved_entry_rules_show_after_opening(self):
        self.orthography.add_entry_rule(self.sun, [self.sun_glyph])
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            window = App(Project.load(file))
            try:
                self.assertEqual(window.orthography_page.entry_rules_card.table.rowCount(), 1)
            finally:
                window.project = None
                window.deleteLater()

if __name__ == "__main__":
    unittest.main()
