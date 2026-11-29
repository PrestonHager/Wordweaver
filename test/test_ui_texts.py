import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication, QMessageBox

from lexicon import AffixType, Form, MorphemeRole
from main import App
from texts import UnknownWordToken, WordToken
from texts_page import IPA_VIEW
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestTextsPage(unittest.TestCase):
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
        for phonemes, text in (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("m", "m"), ("i", "i")):
            self.roman.add_rule(phonemes, self.roman.parse_graphemes(text))
        self.window = App(self.project)
        self.page = self.window.texts_page
        self.list_card = self.page.list_card
        self.card = self.page.text_card

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def open_page(self):
        self.window.nav_buttons["texts"].click()
        self.assertIs(self.window.pages.currentWidget(), self.page)

    def add_text(self, name: str = "Story"):
        self.list_card.name_input.setText(name)
        self.list_card.add_button.click()

    def add_sentence(self, words: str, translation: str = ""):
        self.card.new_button.click()
        self.card.words_input.setText(words)
        self.card.translation_input.setText(translation)
        self.card.add_button.click()

    def rows(self) -> list[str]:
        return [self.card.list.item(row).text() for row in range(self.card.list.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def words(self) -> list[list[str]]:
        table = self.card.words
        return [[table.item(row, column).text() for column in range(table.columnCount())] for row in range(table.rowCount())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_page_is_in_the_sidebar_and_starts_empty(self):
        self.open_page()
        self.assertTrue(self.window.menu_actions["texts"].isEnabled())
        self.assertEqual(self.window.menu_actions["texts"].shortcut().toString(), "Ctrl+8")
        self.assertEqual(self.list_card.count.text(), "0")
        self.assertTrue(self.card.isHidden())
        self.assertFalse(self.page.empty.isHidden())
        self.assertIn("Testish", self.page.header.subtitle.text())

    def test_add_rename_and_remove_texts(self):
        self.open_page()
        self.add_text("Story")
        story = self.language.texts.find("Story")
        self.assertIs(self.list_card.picked(), story)
        self.assertEqual(self.card.title.text(), "Story")
        self.add_text("story")
        self.assertFalse(self.list_card.error.isHidden())
        self.list_card.name_input.setText("Tale")
        self.list_card.rename_button.click()
        self.assertEqual(self.card.title.text(), "Tale")
        # One with Sentences asks first.
        self.add_sentence("mira")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
            self.list_card.remove_button.click()
        question.assert_called_once()
        self.assertEqual(len(self.language.texts), 1)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.list_card.remove_button.click()
        self.assertEqual(len(self.language.texts), 0)
        self.assertTrue(self.card.isHidden())

    def test_type_a_sentence_and_its_translation(self):
        self.open_page()
        self.add_text()
        self.add_sentence("ʃati mira.", "The cats see.")
        text = self.language.texts.find("Story")
        assert text is not None
        sentence = text.sentences[0]
        self.assertEqual(sentence.tokens[:2], (WordToken(self.cat.id, (self.plural.id,)), WordToken(self.sees.id)))
        self.assertEqual(sentence.translation, "The cats see.")
        # It starts on the primary Orthography, where /r/ has no rule, so it's a gap.
        self.assertEqual(self.card.view_picker.currentText(), "Romanization")
        self.assertTrue(self.rows()[0].startswith("1. shati mi?a.\n    ‘The cats see.’"))
        self.assertIn("Romanization has no rule for /r/", self.rows()[0])
        self.assertEqual(self.words(), [["shati", "/ʃati/", "cat", "PL"], ["mi?a", "/mira/", "see", ""]])

    def test_switch_between_ipa_and_orthographies(self):
        self.add_text()
        self.add_sentence("ʃati mira.")
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findText(IPA_VIEW))
        self.assertTrue(self.rows()[0].startswith("1. ʃati mira."))
        self.assertNotIn("⚠", self.rows()[0])
        # The boxes follow the view, and a gap word is written in IPA so it still matches.
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findText("Romanization"))
        self.card.pick(self.language.texts.find("Story").sentences[0])  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertEqual(self.card.words_input.text(), "shati mira.")
        self.card.update_button.click()
        self.assertEqual(self.language.texts.find("Story").sentences[0].tokens[1], WordToken(self.sees.id))  # pyright: ignore[reportOptionalMemberAccess]  It's there.

    def test_edit_move_and_remove_sentences(self):
        self.add_text()
        self.add_sentence("mira")
        self.add_sentence("ʃat")
        text = self.language.texts.find("Story")
        assert text is not None
        first, second = text.sentences
        self.card.pick(second)
        self.card.words_input.setText("ʃati")
        self.card.translation_input.setText("Cats.")
        self.card.update_button.click()
        self.assertEqual(second.tokens, (WordToken(self.cat.id, (self.plural.id,)),))
        self.assertEqual(second.translation, "Cats.")
        self.card.up_button.click()
        self.assertEqual(text.sentences, [second, first])
        self.assertFalse(self.card.up_button.isEnabled())
        self.card.remove_button.click()
        self.assertEqual(text.sentences, [first])
        self.assertEqual(self.list_card.list.item(0).text(), "Story    1 Sentence")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_unknown_word_is_flagged_and_can_be_coined(self):
        self.add_text()
        self.add_sentence("dupa mira")
        self.assertIn("⚠ Not in the Lexicon: dupa", self.rows()[0])
        self.assertEqual(self.words()[0][2], "(not in the Lexicon)")
        self.card.words.selectRow(0)
        self.assertFalse(self.card.coin_row.isHidden())
        self.assertEqual(self.card.coin_form_input.text(), "dupa")
        # It needs a Gloss.
        self.card.coin_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.card.coin_gloss_input.setText("dog")
        self.card.coin_button.click()
        dog = next(e for e in self.language.lexicon if e.glosses == ("dog",))
        self.assertEqual(dog.form, Form(["d", "u", "p", "a"]))
        self.assertEqual(self.language.texts.find("Story").sentences[0].tokens[0], WordToken(dog.id))  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertNotIn("Not in the Lexicon", self.rows()[0])
        # The Lexicon page shows the new Entry.
        lexicon = self.window.lexicon_page.lexicon_list
        self.assertTrue(any("dog" in lexicon.item(row).text() for row in range(lexicon.count())))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_pick_which_homophone_a_word_is(self):
        look = self.language.lexicon.add("mira", ["look"])
        self.add_text()
        self.add_sentence("mira")
        sentence = self.language.texts.find("Story").sentences[0]  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.card.words.selectRow(0)
        self.assertFalse(self.card.choice_row.isHidden())
        self.assertEqual([self.card.choice_picker.itemText(i) for i in range(self.card.choice_picker.count())], ["see", "look"])
        self.card.choice_picker.setCurrentIndex(1)
        self.card.choice_picker.activated.emit(1)
        self.assertEqual(sentence.tokens, (WordToken(look.id),))
        self.assertEqual(self.words()[0][2], "look")
        # Updating the Sentence again keeps the pick.
        self.card.update_button.click()
        self.assertEqual(sentence.tokens, (WordToken(look.id),))

    def test_removing_an_entry_used_in_a_text_warns_first(self):
        self.add_text()
        self.add_sentence("ʃati mira")
        lexicon_page = self.window.lexicon_page
        lexicon_page._pick(self.cat)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
            lexicon_page.remove_entry()
        self.assertIn("1 Sentence uses it, in Story", question.call_args.args[2])
        self.assertIn(self.cat, self.language.lexicon)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            lexicon_page.remove_entry()
        self.assertEqual(self.language.texts.find("Story").sentences[0].tokens[0], UnknownWordToken("ʃat"))  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.page.refresh()
        self.assertIn("Not in the Lexicon: ʃat", self.rows()[0])

    def test_orthography_edits_reach_the_text(self):
        self.add_text()
        self.add_sentence("mira")
        self.roman.add_rule(["r"], self.roman.parse_graphemes("r"))
        self.window.orthography_page.changed.emit()
        self.open_page()
        self.assertEqual(self.rows()[0], "1. mira")

    def test_switching_language_shows_its_texts(self):
        self.add_text("Mine")
        other = self.project.add_language("Other")
        other.texts.add("Theirs")
        self.window.language = other
        self.window._update_project_view()
        self.assertEqual(self.card.title.text(), "Theirs")
        self.assertEqual(self.card.view_picker.currentText(), IPA_VIEW)
        self.assertIn("Other", self.page.header.subtitle.text())

    def test_saved_texts_show_after_opening(self):
        text = self.language.texts.add("Story")
        text.add_sentence(self.language.texts.parse("ʃati mira."), "The cats see.")
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            window = App(Project.load(file))
            try:
                page = window.texts_page
                self.assertEqual(page.list_card.count.text(), "1")
                self.assertEqual(page.text_card.list.count(), 1)
                self.assertIn("shati mi?a.", page.text_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
            finally:
                window.project = None
                window.deleteLater()
                app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

if __name__ == "__main__":
    unittest.main()
