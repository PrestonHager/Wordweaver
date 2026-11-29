import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication

from conventions import Capitalization, WordBreak
from main import App
from texts import PunctuationToken, WordToken
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestConventionsCard(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("ʃ", "a", "t", "m", "i", "r"):
            self.language.inventory.add(symbol)
        self.cat = self.language.lexicon.add("ʃat", ["cat"])
        self.sees = self.language.lexicon.add("mira", ["see"])
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.interpunct = self.latin.add_grapheme("·")
        self.semicolon = self.latin.add_grapheme(";")
        self.roman = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("m", "m"), ("i", "i"), ("r", "r")):
            self.roman.add_rule(phonemes, self.roman.parse_graphemes(text))
        self.hebrew = self.project.scripts.add_from_preset("Hebrew")
        self.native = self.language.orthographies.add("Native", self.hebrew)
        self.story = self.language.texts.add("Story")
        self.sentence = self.story.add_sentence([WordToken(self.cat.id), WordToken(self.sees.id), PunctuationToken("?")])
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.conventions_card

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def open_page(self):
        self.window.nav_buttons["orthographies"].click()
        self.assertIs(self.window.pages.currentWidget(), self.page)

    def pick(self, combo, value):
        combo.setCurrentIndex(combo.findData(int(value)))

    def text_rows(self) -> list[str]:
        self.window.nav_buttons["texts"].click()
        card = self.window.texts_page.text_card
        return [card.list.item(row).text() for row in range(card.list.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_card_shows_the_picked_orthographys_conventions(self):
        self.open_page()
        self.assertFalse(self.card.isHidden())
        self.assertIs(self.card.orthography, self.roman)
        self.assertEqual(self.card.capitalization_picker.currentData(), int(Capitalization.NONE))
        self.assertEqual(self.card.word_break_picker.currentData(), int(WordBreak.SPACE))
        self.assertFalse(self.card.separator_input.isEnabled())
        self.assertTrue(self.card.no_case.isHidden())
        self.assertEqual(self.card.preview.text(), "shat mira?")
        # Picking no Orthography hides it.
        self.page.list_card.pick(None)
        self.page._show_orthography(None)
        self.assertTrue(self.card.isHidden())

    def test_set_capitalization(self):
        self.open_page()
        self.pick(self.card.capitalization_picker, Capitalization.SENTENCE_START)
        self.assertEqual(self.roman.conventions.capitalization, Capitalization.SENTENCE_START)
        self.assertEqual(self.card.preview.text(), "Shat mira?")
        self.assertTrue(self.project.is_dirty or self.project.file is None)

    def test_scripts_without_case_say_so(self):
        self.open_page()
        self.page.list_card.pick(self.native)
        self.assertIs(self.card.orthography, self.native)
        self.assertFalse(self.card.no_case.isHidden())
        self.assertIn("Hebrew has no capital letters", self.card.no_case.text())

    def test_set_a_separator(self):
        self.open_page()
        # Picking Separator with nothing in the box opens it and waits.
        self.pick(self.card.word_break_picker, WordBreak.SEPARATOR)
        self.assertEqual(self.roman.conventions.word_break, WordBreak.SPACE)
        self.assertTrue(self.card.separator_input.isEnabled())
        self.card.separator_input.setText("x y")
        self.card.separator_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.card.separator_input.setText("·")
        self.card.separator_button.click()
        self.assertTrue(self.card.error.isHidden())
        self.assertIs(self.roman.conventions.separator, self.interpunct)
        self.assertEqual(self.card.preview.text(), "shat·mira?")
        self.pick(self.card.word_break_picker, WordBreak.NONE)
        self.assertEqual(self.roman.conventions.word_break, WordBreak.NONE)
        self.assertEqual(self.card.preview.text(), "shatmira?")
        # Picking Separator again uses what's still in the box.
        self.pick(self.card.word_break_picker, WordBreak.SEPARATOR)
        self.assertIs(self.roman.conventions.separator, self.interpunct)

    def test_set_and_remove_punctuation(self):
        self.open_page()
        self.assertTrue(self.card.table.isHidden())
        self.card.mark_input.setText("?")
        self.card.mark_graphemes_input.setText(";")
        self.card.set_mark_button.click()
        self.assertEqual(self.roman.conventions.punctuation, {"?": (self.semicolon.id,)})
        self.assertFalse(self.card.table.isHidden())
        self.assertEqual(self.card.table.item(0, 1).text(), ";")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(self.card.preview.text(), "shat mira;")
        # A Grapheme that isn't in the Script is refused.
        self.card.mark_input.setText("!")
        self.card.mark_graphemes_input.setText("א")
        self.card.set_mark_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.assertNotIn("!", self.roman.conventions.punctuation)
        # Picking a mark fills the boxes, and Remove writes it as typed again.
        self.card.table.selectRow(0)
        self.assertEqual(self.card.mark_input.text(), "?")
        self.assertEqual(self.card.mark_graphemes_input.text(), ";")
        self.card.remove_mark_button.click()
        self.assertEqual(self.roman.conventions.punctuation, {})
        self.assertEqual(self.card.preview.text(), "shat mira?")

    def test_removed_grapheme_shows_as_broken(self):
        self.roman.conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        self.roman.conventions.set_punctuation("?", [self.semicolon])
        self.latin.remove_grapheme(self.interpunct)
        self.latin.remove_grapheme(self.semicolon)
        # The Scripts page tells the Orthographies page when a Grapheme goes.
        self.window.scripts_page.changed.emit()
        self.open_page()
        self.assertFalse(self.card.separator_warning.isHidden())
        self.assertIn("(removed)", self.card.table.item(0, 2).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_conventions_reach_the_texts_page(self):
        self.assertEqual(self.text_rows()[0], "1. shat mira?")
        self.open_page()
        self.pick(self.card.capitalization_picker, Capitalization.SENTENCE_START)
        self.card.mark_input.setText("?")
        self.card.mark_graphemes_input.setText(";")
        self.card.set_mark_button.click()
        self.assertEqual(self.text_rows()[0], "1. Shat mira;")
        # The words box is still typed with spaces and marks as typed, so it reads back the same.
        card = self.window.texts_page.text_card
        card.list.setCurrentRow(0)
        self.assertEqual(card.words_input.text(), "shat mira?")

    def test_saved_conventions_show_after_opening(self):
        self.roman.conventions.capitalization = Capitalization.SENTENCE_START
        self.roman.conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            self.window.project = Project.load(file)
            self.window.language = self.window.project.languages[0]
            self.window._update_project_view()
            self.open_page()
            self.assertEqual(self.card.capitalization_picker.currentData(), int(Capitalization.SENTENCE_START))
            self.assertEqual(self.card.word_break_picker.currentData(), int(WordBreak.SEPARATOR))
            self.assertEqual(self.card.separator_input.text(), "·")
            self.assertEqual(self.card.preview.text(), "Shat·mira?")

if __name__ == "__main__":
    unittest.main()
