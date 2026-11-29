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
from orthography_page import SHOWN_CANDIDATES
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSpellingReaderUI(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("s", "t", "k", "h", "ʃ", "a", "i", "u"):
            self.language.inventory.add(symbol)
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.orthography = self.language.orthographies.add("Roman", self.latin)
        for phonemes, text in (("s", "s"), ("t", "t"), ("k", "k"), ("h", "h"), ("a", "a"), ("i", "i"), ("u", "u"), ("ʃ", "sh")):
            self.orthography.add_rule([phonemes], self.orthography.parse_graphemes(text))
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.read_card
        self.window.nav_buttons["orthographies"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def read(self, text: str) -> list[str]:
        self.card.text_input.setText(text)
        self.card.read_button.click()
        return [self.card.list.item(i).text().strip() for i in range(self.card.list.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_reads_text_back_and_marks_lexicon_entries(self):
        self.assertFalse(self.card.isHidden())
        self.assertTrue(self.card.list.isHidden())
        self.language.lexicon.add(Form(["s", "h", "a", "k"]), ["a bird"])
        rows = self.read("shak tika")
        self.assertEqual(rows, ["⟨shak⟩", "/shak/    ‘a bird’ in the Lexicon", "/ʃak/", "⟨sh⟩ can be read as /sh/ or /ʃ/",
                                "⟨tika⟩", "/tika/"])
        self.assertEqual(self.card.summary.text(), "Read 2 words. 1 word can be read more than one way.")
        # The Entry's row knows which Entry it is.
        self.assertIsNotNone(self.card.list.item(1).data(256))  # pyright: ignore[reportOptionalMemberAccess]  256 is Qt's UserRole.

    def test_failures_are_shown(self):
        rows = self.read("kaq")
        self.assertEqual(rows, ["⟨kaq⟩", "No Spelling Rule writes ⟨q⟩ at character 3"])
        self.assertEqual(self.card.summary.text(), "Read 1 word. 1 word couldn't be read.")
        self.read("kata")
        self.assertEqual(self.card.summary.text(), "Read 1 word. Each one spells exactly one Form.")

    def test_changing_the_rules_reads_again(self):
        self.read("kaq")
        q = self.latin.grapheme_for(ord("q"))
        assert q is not None
        self.page.orthography_card.phonemes_input.setText("k")
        self.page.orthography_card.graphemes_input.setText("q")
        self.page.orthography_card.add_button.click()
        rows = [self.card.list.item(i).text().strip() for i in range(self.card.list.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # /k/ is still spelled k by the first rule, so the q can't be read: no rule that fits writes it.
        self.assertEqual(rows[1], "No Spelling Rule fits ⟨q⟩ at character 3, so the rules that write it must apply somewhere else")

    def test_abjad_lists_the_first_candidates(self):
        abjad = self.language.orthographies.add("Native", self.latin, WritingSystemType.ABJAD)
        for phonemes in ("s", "t", "k"):
            abjad.add_rule(phonemes, abjad.parse_graphemes(phonemes))
        abjad.leave_out(["a", "i", "u"])
        self.page.refresh()
        self.page.list_card.pick(abjad)
        rows = self.read("kt")
        self.assertEqual(rows[0], "⟨kt⟩")
        self.assertEqual(rows[1:SHOWN_CANDIDATES + 1][0], "/kt/")
        self.assertEqual(rows[SHOWN_CANDIDATES + 1], f"…and {4 * 4 * 4 - SHOWN_CANDIDATES} more")
        self.assertTrue(any(row.startswith("Phonemes that aren't written can go between ⟨k⟩ and ⟨t⟩") for row in rows))

if __name__ == "__main__":
    unittest.main()
