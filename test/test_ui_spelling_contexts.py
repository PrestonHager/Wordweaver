import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication

from lexicon import Form
from main import App
from orthography import WritingSystemType
from orthography_page import BROKEN_CONTEXT_TIP, EVERYWHERE
from sound_context import WORD_BOUNDARY
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSpellingContextUI(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("s", "t", "a", "i"):
            self.language.inventory.add(symbol)
        self.vowels = self.language.get_class("Vowel")
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.orthography_card
        self.window.nav_buttons["orthographies"].click()
        self.page.list_card.name_input.setText("Roman")
        self.page.list_card.add_button.click()
        self.orthography = self.language.orthographies.primary
        assert self.orthography is not None

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def add_rule(self, phonemes: str, graphemes: str, before=None, after=None):
        self.card.phonemes_input.setText(phonemes)
        self.card.graphemes_input.setText(graphemes)
        self.card.before_picker.set_side(before)
        self.card.after_picker.set_side(after)
        self.card.add_button.click()

    def where(self, row: int) -> str:
        return self.card.table.item(row, 3).text()  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_pickers_offer_the_languages_phonemes_and_classes(self):
        choices = [self.card.before_picker.itemText(i) for i in range(self.card.before_picker.count())]
        self.assertEqual(choices[:2], ["anything", "# word edge"])
        self.assertIn("Vowel", choices)
        self.assertIn("/s/", choices)
        # A Phoneme added elsewhere shows up when the page is shown again.
        self.language.inventory.add("k")
        self.page.refresh()
        self.assertIn("/k/", [self.card.after_picker.itemText(i) for i in range(self.card.after_picker.count())])

    def test_add_a_rule_with_a_context(self):
        self.language.lexicon.add(Form(["a", "s", "a"]), ["word"])
        self.add_rule("s", "s")
        self.add_rule("a", "a")
        self.add_rule("s", "ss", self.vowels, self.vowels)
        self.assertTrue(self.card.error.isHidden())
        self.assertEqual(str(self.orthography.rules[-1].context), "Vowel _ Vowel")  # pyright: ignore[reportOptionalMemberAccess]  Checked in setUp.
        self.assertEqual(self.where(0), EVERYWHERE)
        self.assertEqual(self.where(2), "Vowel _ Vowel")
        # The pickers go back to anything for the next rule.
        self.assertIsNone(self.card.before_picker.side())
        self.assertIn("⟨assa⟩", self.window.lexicon_page.lexicon_list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_picking_and_updating_a_rules_context(self):
        self.add_rule("s", "z", None, WORD_BOUNDARY)
        self.add_rule("a", "a")
        self.card.table.selectRow(0)
        self.assertIs(self.card.after_picker.side(), WORD_BOUNDARY)
        self.card.table.selectRow(1)
        self.assertIsNone(self.card.after_picker.side())
        self.card.table.selectRow(0)
        self.card.before_picker.set_side(self.language.inventory.get("t"))
        self.card.after_picker.set_side(None)
        self.card.update_button.click()
        rule = self.orthography.rules[0]  # pyright: ignore[reportOptionalMemberAccess]  Checked in setUp.
        self.assertEqual(str(rule.context), "t _")
        self.assertEqual(self.where(0), "t _")

    def test_removed_class_breaks_the_rule(self):
        fronts = self.language.add_class("High front")
        fronts.add("i")
        # The new Class is a choice once the page is redrawn.
        self.page.refresh()
        self.add_rule("s", "sh", None, fronts)
        self.assertEqual(self.where(0), "_ High front")
        self.language.remove_class(fronts)
        self.page.refresh()
        self.assertEqual(self.card.table.item(0, 0).toolTip(), BROKEN_CONTEXT_TIP)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_leave_out_vowels_for_an_abjad(self):
        self.add_rule("s", "s")
        self.assertTrue(self.card.leave_out_button.isHidden())
        self.card.type_picker.setCurrentIndex(list(WritingSystemType).index(WritingSystemType.ABJAD))
        self.assertFalse(self.card.leave_out_button.isHidden())
        self.card.leave_out_button.click()
        self.assertEqual([r.phonemes for r in self.orthography.rules], [("s",), ("a",), ("i",)])  # pyright: ignore[reportOptionalMemberAccess]  Checked in setUp.
        self.assertEqual(self.card.table.item(1, 1).text(), "(not written)")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(self.orthography.spell(Form(["s", "a", "s", "i"])).text(), "ss")  # pyright: ignore[reportOptionalMemberAccess]  Checked in setUp.
        self.assertEqual(self.page.gap_card.count.text(), "0")
        # Again, there's nothing left to leave out.
        self.card.leave_out_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.assertEqual(len(self.orthography), 3)  # pyright: ignore[reportArgumentType]  Checked in setUp.

if __name__ == "__main__":
    unittest.main()
