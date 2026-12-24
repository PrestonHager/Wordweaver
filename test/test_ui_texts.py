import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QHBoxLayout, QMessageBox

from lexicon import AffixType, Form, MorphemeRole
from main import App
from seed_text_dialog import SeedTextDialog, WordsYouNeedDialog
from seed_texts import seed_texts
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

class TestNewTextFromSeed(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["w", "i", "n", "d", "a"])
        # The Lexicon already has "wind", and "sun" from a Concept List, still unfinished.
        self.wind = self.language.lexicon.add("wind", ["wind"])
        self.sun = self.language.lexicon.add(Form(), ["sun"])
        self.window = App(self.project)
        self.page = self.window.texts_page
        self.list_card = self.page.list_card
        self.card = self.page.text_card
        self.window.nav_buttons["texts"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def seed(self, name: str, words=None):
        """Click New Text from Seed…, pick `name`, and then tick only `words` in Words You Need, or skip it when None."""
        dialogs = {}

        def pick(dialog: SeedTextDialog):
            dialogs["seed"] = dialog
            dialog.pick(next(seed for seed in dialog.seeds if seed.name == name))
            return QDialog.DialogCode.Accepted

        def tick(dialog: WordsYouNeedDialog):
            dialogs["words"] = dialog
            if words is None:
                return QDialog.DialogCode.Rejected
            for row in range(dialog.list.count()):
                item = dialog.list.item(row)
                item.setCheckState(Qt.CheckState.Checked if item.text() in words else Qt.CheckState.Unchecked)  # pyright: ignore[reportOptionalMemberAccess]  Every row has an item.
            return QDialog.DialogCode.Accepted

        with mock.patch.object(SeedTextDialog, "exec", pick), \
             mock.patch.object(WordsYouNeedDialog, "exec", tick):
            self.list_card.seed_button.click()
        return dialogs

    def test_button_sits_next_to_add(self):
        self.assertEqual(self.list_card.seed_button.text(), "New Text from Seed…")
        self.assertTrue(self.list_card.seed_button.isEnabled())
        row = next(layout for layout in self.list_card.findChildren(QHBoxLayout) if layout.indexOf(self.list_card.add_button) >= 0)
        self.assertEqual(row.indexOf(self.list_card.seed_button), row.indexOf(self.list_card.add_button) + 1)

    def test_picker_lists_each_text_with_its_sentences(self):
        dialog = SeedTextDialog(seed_texts())
        rows = [dialog.list.item(row).text() for row in range(dialog.list.count())]  # pyright: ignore[reportOptionalMemberAccess]  Every row has an item.
        self.assertEqual(len(rows), 4)
        self.assertTrue(rows[1].startswith("The North Wind and the Sun, 5 Sentences\n"))
        self.assertTrue(rows[3].startswith("The Tower of Babel, 9 Sentences\n"))
        # The picked one says where it's from and why it's free to use.
        dialog.list.setCurrentRow(3)
        self.assertIn("King James", dialog.source.text())
        self.assertIn("Public domain", dialog.source.text())
        dialog.deleteLater()

    def test_seed_a_text_and_add_the_words_it_needs(self):
        dialogs = self.seed("The North Wind and the Sun", words={"north", "cloak"})
        text = self.language.texts.find("The North Wind and the Sun")
        assert text is not None
        self.assertIs(self.list_card.picked(), text)
        self.assertEqual(self.card.title.text(), "The North Wind and the Sun")
        self.assertEqual(len(text), 5)
        self.assertTrue(all(not s.tokens for s in text))
        # Each Sentence shows with its translation and no words yet.
        first = self.card.list.item(0).text()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertTrue(first.startswith("1. (no words yet)\n    ‘The North Wind and the Sun were disputing"))
        self.assertNotIn("⚠", first)
        # The words it needs leave out the ones the Lexicon already has a Gloss for, even unfinished ones.
        needed = [dialogs["words"].list.item(row).text() for row in range(dialogs["words"].list.count())]
        self.assertEqual(needed[:3], ["north", "dispute", "strong"])
        self.assertNotIn("wind", needed)
        self.assertNotIn("sun", needed)
        self.assertEqual(dialogs["words"].buttons.button(QDialogButtonBox.StandardButton.Ok).text(), "Add 2 Entries")  # pyright: ignore[reportOptionalMemberAccess]  It has one.
        self.assertEqual([entry.glosses for entry in self.language.lexicon.unfinished()], [("sun",), ("north",), ("cloak",)])
        # The Lexicon page gets the new Entries too.
        lexicon_list = self.window.lexicon_page.lexicon_list
        self.assertTrue(any("north" in lexicon_list.item(row).text() for row in range(lexicon_list.count())))  # pyright: ignore[reportOptionalMemberAccess]  Every row has an item.

    def test_skip_the_words(self):
        self.seed("First Sentences")
        self.assertEqual(len(self.language.texts), 1)
        self.assertEqual(list(self.language.lexicon), [self.wind, self.sun])

    def test_pick_a_translation_only_sentence_and_translate_it(self):
        self.seed("First Sentences")
        self.card.list.setCurrentRow(0)
        # The boxes hold no words, and the translation, and the Interlinear Gloss shows just the translation.
        self.assertEqual(self.card.words_input.text(), "")
        self.assertEqual(self.card.translation_input.text(), "Good morning.")
        self.assertEqual(self.card.interlinear.column_widgets(), [])
        self.assertIn("Good morning.", self.card.interlinear.translation.text())
        self.assertEqual(self.card.words.rowCount(), 0)
        self.card.words_input.setText("wind")
        self.card.update_button.click()
        text = self.language.texts.find("First Sentences")
        assert text is not None
        self.assertEqual(text.sentences[0].tokens, (WordToken(self.wind.id),))
        self.assertEqual(text.sentences[0].translation, "Good morning.")

    def test_seeding_twice_numbers_the_name(self):
        self.seed("First Sentences")
        self.seed("First Sentences")
        self.assertEqual([text.name for text in self.language.texts], ["First Sentences", "First Sentences 2"])

    def test_cancel_adds_nothing(self):
        with mock.patch.object(SeedTextDialog, "exec", return_value=QDialog.DialogCode.Rejected):
            self.list_card.seed_button.click()
        self.assertEqual(len(self.language.texts), 0)

    def test_seeded_text_round_trips(self):
        self.seed("The Tower of Babel", words={"tower"})
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "seeded.wwproj")
            self.project.save(file)
            loaded = Project.load(file)
        text = loaded.languages[0].texts.find("The Tower of Babel")
        assert text is not None
        self.assertEqual(text.sentences[0].translation, "And the whole earth was of one language, and of one speech.")
        self.assertEqual([entry.glosses for entry in loaded.languages[0].lexicon.unfinished()], [("sun",), ("tower",)])

if __name__ == "__main__":
    unittest.main()
