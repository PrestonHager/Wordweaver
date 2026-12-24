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
from orthography import SpellingUnit, WritingSystemType
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSyllableRulesOnThePage(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "t", "n", "a", "i", "u"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        self.kana = self.project.scripts.add("Kana")
        for sign in "かなたきい":
            self.kana.add_grapheme(sign)
        self.devanagari = self.project.scripts.add("Devanagari")
        for letter in ("क", "त", "न", "अ", "इ", "ि"):
            self.devanagari.add_grapheme(letter)
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.orthography_card

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def show(self, orthography):
        self.page.refresh()
        self.page.list_card.pick(orthography)

    def add_rule(self, unit: SpellingUnit, phonemes: str, graphemes: str):
        self.card.unit_picker.setCurrentIndex(list(SpellingUnit).index(unit))
        self.card.phonemes_input.setText(phonemes)
        self.card.graphemes_input.setText(graphemes)
        self.card.add_button.click()

    def cell(self, row: int, column: int) -> str:
        return self.card.table.item(row, column).text()  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_syllabary_rules(self):
        self.language.lexicon.add(Form(["k", "a", "n", "a"]), ["fine"])
        self.language.lexicon.add(Form(["t", "u", "k", "i"]), ["gap"])
        orthography = self.language.orthographies.add("Kana", self.kana, WritingSystemType.SYLLABARY)
        self.show(orthography)
        # A syllabary starts with the Syllable unit picked.
        self.assertEqual(self.card.unit_picker.currentText(), "Syllable")
        for syllable, sign in (("ka", "か"), ("na", "な"), ("ki", "き")):
            self.add_rule(SpellingUnit.SYLLABLE, syllable, sign)
        self.assertEqual([rule.unit for rule in orthography.rules], [SpellingUnit.SYLLABLE] * 3)
        self.assertEqual([self.cell(0, column) for column in (0, 1, 3)], ["/ka/", "か", "Syllable"])
        # The gap report asks for a rule for the whole syllable.
        gaps = self.page.gap_card
        self.assertEqual(gaps.count.text(), "1")
        self.assertEqual(gaps.list.item(0).text(), "/tuki/  ?き    no rule for /tu/")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIn("⟨かな⟩", self.window.lexicon_page.lexicon_list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_abugida_rules(self):
        self.language.lexicon.add(Form(["k", "i", "t", "a"]), ["word"])
        orthography = self.language.orthographies.add("Native", self.devanagari, WritingSystemType.ABUGIDA)
        self.show(orthography)
        self.assertEqual(self.card.unit_picker.currentText(), "Phonemes")
        for phoneme, letter in (("k", "क"), ("t", "त"), ("i", "इ")):
            self.add_rule(SpellingUnit.PHONEMES, phoneme, letter)
        self.add_rule(SpellingUnit.VOWEL_MARK, "i", "ि")
        self.add_rule(SpellingUnit.VOWEL_MARK, "a", "")
        self.assertEqual([self.cell(4, column) for column in (0, 1, 3)], ["/a/", "(inherent vowel)", "Vowel mark"])
        self.assertEqual(orthography.spell(Form(["k", "i", "t", "a"])).text(), "कित")
        self.assertIn("⟨कित⟩", self.window.lexicon_page.lexicon_list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Picking a rule shows its unit, and Update can change it.
        self.card.table.selectRow(3)
        self.assertEqual(self.card.unit_picker.currentText(), "Vowel mark")
        self.card.unit_picker.setCurrentIndex(list(SpellingUnit).index(SpellingUnit.PHONEMES))
        self.card.update_button.click()
        self.assertIs(orthography.rules[3].unit, SpellingUnit.PHONEMES)
        self.assertEqual(self.cell(3, 3), "Phonemes")

if __name__ == "__main__":
    unittest.main()
