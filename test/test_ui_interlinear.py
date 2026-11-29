import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication

from lexicon import AffixType, Form, MorphemeRole
from main import App
from texts_page import IPA_VIEW
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestInterlinearView(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("ʃ", "a", "t", "m", "i", "r", "d", "u", "p"):
            self.language.inventory.add(symbol)
        lexicon, grammar = self.language.lexicon, self.language.grammar
        # Nouns mark number with the suffix -i.
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        self.singular = grammar.add_value(number, "singular", "SG")
        self.plural = grammar.add_value(number, "plural", "PL")
        suffix = lexicon.add("i", ["PL"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [self.plural], suffix)
        self.cat = lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        grammar.set_part_of_speech(self.cat, noun)
        self.sees = lexicon.add("mira", ["see"])
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.roman = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("m", "m"), ("i", "i"), ("r", "r")):
            self.roman.add_rule(phonemes, self.roman.parse_graphemes(text))
        self.window = App(self.project)
        self.page = self.window.texts_page
        self.card = self.page.text_card
        self.view = self.card.interlinear
        self.window.nav_buttons["texts"].click()
        self.page.list_card.name_input.setText("Story")
        self.page.list_card.add_button.click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def add_sentence(self, words: str, translation: str = ""):
        self.card.new_button.click()
        self.card.words_input.setText(words)
        self.card.translation_input.setText(translation)
        self.card.add_button.click()
        self.card.pick(self.language.texts.find("Story").sentences[-1])  # pyright: ignore[reportOptionalMemberAccess]  It's there.

    def columns(self) -> list[tuple[str, str, str]]:
        return [(c.text_label.text(), c.morphemes_label.text(), c.gloss_label.text()) for c in self.view.column_widgets()]

    def test_picked_sentence_shows_as_an_interlinear_gloss(self):
        self.assertFalse(self.view.empty.isHidden())
        self.add_sentence("ʃati mira.", "The cats see.")
        self.assertTrue(self.view.empty.isHidden())
        self.assertEqual(self.columns(), [("shati", "ʃat-i", "cat-PL"), ("mira.", "mira", "see")])
        self.assertEqual(self.view.translation.text(), "‘The cats see.’")
        self.assertFalse(self.view.translation.isHidden())
        # Picking nothing clears it.
        self.card.pick(None)
        self.assertEqual(self.columns(), [])
        self.assertFalse(self.view.empty.isHidden())
        self.assertFalse(self.view.copy_button.isEnabled())

    def test_first_line_follows_the_view_picker(self):
        self.add_sentence("ʃat mira")
        self.assertEqual(self.columns()[0], ("shat", "ʃat", "cat.SG"))
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findText(IPA_VIEW))
        self.assertEqual(self.columns()[0], ("ʃat", "ʃat", "cat.SG"))
        self.assertTrue(self.view.translation.isHidden())

    def test_unknown_word_is_flagged(self):
        self.add_sentence("dupa mira")
        column = self.view.column_widgets()[0]
        self.assertEqual(self.columns()[0], ("dupa", "dupa", "?"))
        self.assertEqual(column.text_label.property("role"), "error")
        self.assertIn("isn't in the Lexicon", column.toolTip())
        self.assertEqual(self.view.column_widgets()[1].text_label.property("role"), "cardTitle")

    def test_copy_puts_the_lined_up_text_on_the_clipboard(self):
        self.add_sentence("ʃati mira.", "The cats see.")
        self.view.copy_button.click()
        clipboard = QApplication.clipboard()
        assert clipboard is not None
        self.assertEqual(clipboard.text(), "shati   mira.\nʃat-i   mira\ncat-PL  see\n‘The cats see.’")

    def test_grammar_edits_reach_the_gloss(self):
        self.add_sentence("ʃati")
        self.language.grammar.set_abbreviation(self.plural, "PLU")
        self.page.refresh()
        self.assertEqual(self.columns(), [("shati", "ʃat-i", "cat-PLU")])

if __name__ == '__main__':
    unittest.main()
