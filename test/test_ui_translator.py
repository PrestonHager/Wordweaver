# test/test_ui_translator.py

import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QEvent, QSettings
from PyQt6.QtWidgets import QApplication, QDialog, QInputDialog

from grammar import WordOrder
from lexicon import AffixType, Form, MorphemeRole
from main import App
from texts import PunctuationToken, UnknownWordToken, WordToken
from theme import theme
from translator import AnalyzedSentence, FixedAnalyzer, Role
from translator import nlp_analyzer
from translator.llm import LlmError
from translator.page import LLM_WARNING
from translator.settings import translator_settings
from translator.page import (BACK, INSTALL_HELP, INSTALL_TITLE, UNSUPPORTED_TITLE, AnalyzerUnavailable, CoinWordDialog, GlossLanguageUnsupported,
                             UseEntryDialog, check_analyzer, install_help, load_analyzer, needs_wordnet, reranked)
from wordweaver_project import Project
from test.test_translator import DOG, MONEY_BANK, RIVER, RIVER_BANK, SEE, full_stop, the, word, dog_sees_bank  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.

app = QApplication.instance() or QApplication([])

BANK = "The dog sees the bank."
RIVER_TEXT = "The dog sees the river."

def dog_sees_river() -> AnalyzedSentence:
    return AnalyzedSentence(RIVER_TEXT, (
        the(1), word("dog", "NOUN", DOG, role=Role.SUBJECT, head=2), word("sees", "VERB", SEE, role=Role.VERB, lemma="see"),
        the(4), word("river", "NOUN", RIVER, role=Role.OBJECT, head=2), full_stop()))

class CountingAnalyzer(FixedAnalyzer):
    """A FixedAnalyzer that counts its calls and remembers which thread made them."""

    def __init__(self):
        super().__init__()
        self.calls = 0
        self.threads: list[threading.Thread] = []

    def analyze(self, text):
        self.calls += 1
        self.threads.append(threading.current_thread())
        return super().analyze(text)

class FakeLlm:
    """A fake LLM client: it answers with `answer`, or raises `error`, and counts the calls and their threads. Nothing is sent."""

    def __init__(self):
        self.answer: dict = {"picks": [{"word": 5, "sense": 2, "explanation": "Dogs see river banks."}]}
        self.error: Exception | None = None
        self.prompts: list[str] = []
        self.threads: list[threading.Thread] = []

    def complete(self, system, prompt, schema):
        self.prompts.append(prompt)
        self.threads.append(threading.current_thread())
        if self.error is not None:
            raise self.error
        return json.dumps(self.answer)

class TestTranslatorPage(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        # The app's settings go to a file of the test's own, so the LLM starts off whatever this computer has.
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        translator_settings.use(QSettings(os.path.join(self.temp_dir.name, "settings.ini"), QSettings.Format.IniFormat))
        self.llm = FakeLlm()
        self.made_clients = 0
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["p", "t", "k", "m", "n", "l", "r", "b", "o", "a", "i", "u"])
        self.language.phonotactics.add_syllable_structure("CV")
        self.lexicon, self.grammar = self.language.lexicon, self.language.grammar
        self.grammar.word_order = WordOrder.SOV
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        self.dog = self.entry("kani", "dog", DOG, self.noun)
        self.sees = self.entry("mira", "see", SEE, self.verb)
        self.shore = self.entry("riba", "bank", RIVER_BANK, self.noun)
        self.treasury = self.entry("banko", "bank", MONEY_BANK, self.noun)
        self.analyzer = CountingAnalyzer()
        # The Analyzer ranks the money sense of "bank" first.
        self.analyzer.add(BANK, dog_sees_bank(MONEY_BANK, RIVER_BANK))
        self.analyzer.add(RIVER_TEXT, dog_sees_river())
        self.analyzer.add(f"{BANK} {RIVER_TEXT}", dog_sees_bank(MONEY_BANK, RIVER_BANK), dog_sees_river())
        self.window = App(self.project)
        self.page = self.window.translator_page
        self.page.set_analyzer(self.analyzer)
        self.page.use_client(self.make_client)

    def make_client(self):
        self.made_clients += 1
        return self.llm

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def entry(self, form, gloss, sense, part_of_speech):
        entry = self.lexicon.add(Form.parse(form, self.language.inventory.symbols), [gloss])
        self.lexicon.set_concept_reference(entry, entry.definitions[0], sense.reference)
        self.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def translate(self, text: str):
        self.page.input.setPlainText(text)
        self.page.translate_button.click()
        self.page.wait()

    def column_texts(self, card) -> list[str]:
        return [column.word.text for column in card.columns]

    # Opening the page.

    def test_the_page_is_in_the_language_section(self):
        self.window.nav_buttons["translator"].click()
        self.assertIs(self.window.pages.currentWidget(), self.page)
        self.assertIs(self.page.language, self.language)
        self.assertIn("Testish", self.page.header.subtitle.text())
        # Nothing's translated yet, so it says how it works, and there's nothing to save.
        self.assertFalse(self.page.empty.isHidden())
        self.assertTrue(self.page.save_card.isHidden())
        self.assertTrue(self.page.gaps_card.isHidden())
        self.assertFalse(self.page.translate_button.isEnabled())
        self.page.input.setPlainText(BANK)
        self.assertTrue(self.page.translate_button.isEnabled())

    def no_analyzer(self, problem: Exception | None):
        # No Analyzer loaded yet, and `problem` is why the offline one can't be.
        self.page.check = lambda gloss_language: problem
        self.page.set_analyzer(None)

    def test_without_an_analyzer_it_says_how_to_install_one(self):
        self.no_analyzer(AnalyzerUnavailable("spaCy isn't installed."))
        self.page.input.setPlainText(BANK)
        self.assertFalse(self.page.install_card.isHidden())
        self.assertEqual(self.page.install_text.text(), INSTALL_HELP)
        self.assertIn("uv sync --extra translator", INSTALL_HELP)
        self.assertIn("python -m spacy download en_core_web_sm", INSTALL_HELP)
        self.assertEqual(self.page.install_error.text(), "Not ready yet: spaCy isn't installed.")
        self.assertTrue(self.page.download_button.isHidden())
        self.assertFalse(self.page.translate_button.isEnabled())
        self.page.translate()
        self.assertFalse(self.page.is_busy())
        # Once it's installed, Check Again finds it.
        self.page.check = lambda gloss_language: None
        self.page.recheck_button.click()
        self.assertTrue(self.page.install_card.isHidden())
        self.assertTrue(self.page.translate_button.isEnabled())

    def test_the_real_analyzer_says_when_spacy_is_missing(self):
        # The real make_analyzer, with spaCy missing whether or not it's installed here.
        real_find_spec = nlp_analyzer.find_spec
        with mock.patch.object(nlp_analyzer, "find_spec", side_effect=lambda name, *a: None if name == "spacy" else real_find_spec(name, *a)):
            with self.assertRaises(AnalyzerUnavailable) as raised:
                load_analyzer()
            self.assertIsInstance(raised.exception.__cause__, ImportError)
            self.assertIsInstance(raised.exception.__cause__, nlp_analyzer.SpacyNotInstalledError)
            self.assertIs(type(check_analyzer()), AnalyzerUnavailable)
            # The page checks with the real one by default.
            self.page.check = check_analyzer
            self.page.set_analyzer(None)
        self.assertFalse(self.page.install_card.isHidden())
        self.assertIn("spaCy isn't installed", self.page.install_error.text())
        self.assertFalse(needs_wordnet(self.page.problem))
        self.assertTrue(self.page.download_button.isHidden())
        self.page.input.setPlainText(BANK)
        self.assertFalse(self.page.translate_button.isEnabled())

    def test_a_missing_wordnet_can_be_downloaded_from_the_page(self):
        problem = AnalyzerUnavailable("Open English WordNet hasn't been downloaded yet")
        problem.__cause__ = nlp_analyzer.WordNetNotDownloadedError("Open English WordNet hasn't been downloaded yet")
        self.no_analyzer(problem)
        self.assertTrue(needs_wordnet(self.page.problem))
        self.assertFalse(self.page.download_button.isHidden())
        self.page.check = lambda gloss_language: None
        with mock.patch("translator.page.ensure_downloaded", return_value=True) as download:
            self.page.download_button.click()
        download.assert_called_once()
        self.assertTrue(self.page.install_card.isHidden())
        self.assertEqual(self.page.status.text(), "The Analyzer is ready.")

    def test_an_analyzer_that_fails_to_load_says_why(self):
        self.no_analyzer(None)

        def load(gloss_language):
            raise AnalyzerUnavailable("No module named 'spacy'")
        self.page.load = load
        self.assertTrue(self.page.install_card.isHidden())
        self.translate(BANK)
        self.assertFalse(self.page.install_card.isHidden())
        self.assertIn("spacy", self.page.install_error.text())
        self.assertIsNone(self.page.result)

    def test_the_analyzer_is_loaded_once_on_the_first_translation(self):
        self.no_analyzer(None)
        loads = []
        self.page.load = lambda gloss_language: loads.append(gloss_language) or self.analyzer
        self.translate(BANK)
        self.translate(RIVER_TEXT)
        self.assertEqual(loads, ["en"])
        self.assertIs(self.page.analyzer, self.analyzer)

    def test_it_loads_the_analyzer_for_the_projects_gloss_language(self):
        self.no_analyzer(None)
        loads = []
        self.page.load = lambda gloss_language: loads.append(gloss_language) or self.analyzer
        self.project.gloss_language = "es"
        self.translate(BANK)
        self.assertEqual(loads, ["es"])
        # Changing the Gloss Language loads the new one's Analyzer the next time.
        self.project.gloss_language = "fr"
        self.page.set_language(self.project, self.language)
        self.assertIsNone(self.page.analyzer)
        self.translate(BANK)
        self.assertEqual(loads, ["es", "fr"])

    def test_an_analyzer_it_was_given_is_kept_whatever_the_gloss_language(self):
        self.project.gloss_language = "fr"
        self.page.set_language(self.project, self.language)
        self.assertIs(self.page.analyzer, self.analyzer)

    def test_an_unsupported_gloss_language_says_so_instead_of_how_to_install(self):
        self.project.gloss_language = "de"
        self.page.check = check_analyzer
        self.page.set_analyzer(None)
        self.assertIsInstance(self.page.problem, GlossLanguageUnsupported)
        self.assertFalse(self.page.install_card.isHidden())
        self.assertEqual(self.page.install_title.text(), UNSUPPORTED_TITLE)
        self.assertTrue(self.page.install_text.isHidden())
        self.assertIn("can't read the Gloss Language de", self.page.install_error.text())
        self.assertIn("English, French, Spanish", self.page.install_error.text())
        self.assertTrue(self.page.download_button.isHidden())
        self.page.input.setPlainText(BANK)
        self.assertFalse(self.page.translate_button.isEnabled())

    def test_the_install_help_names_the_gloss_languages_pipeline_and_wordnet(self):
        self.assertIn("python -m spacy download es_core_news_sm", install_help("es"))
        self.assertIn("Open Multilingual Wordnet (Spanish)", install_help("es"))
        self.project.gloss_language = "es"
        self.no_analyzer(AnalyzerUnavailable("Open Multilingual Wordnet (Spanish) hasn't been downloaded yet"))
        self.assertEqual(self.page.install_text.text(), install_help("es"))
        self.assertEqual(self.page.install_title.text(), INSTALL_TITLE)
        self.assertEqual(self.page.download_button.text(), "Download Open Multilingual Wordnet (Spanish)")

    # Translating.

    def test_translating_a_sentence(self):
        self.translate(BANK)
        self.assertEqual(self.analyzer.calls, 1)
        # Analyzing runs off the main thread, so the window doesn't freeze while a real Analyzer loads its models.
        self.assertIsNot(self.analyzer.threads[0], threading.main_thread())
        self.assertFalse(self.page.is_busy())
        assert self.page.result is not None
        [sentence] = self.page.result.sentences
        # SOV, with the money sense of bank, which the Analyzer ranked first.
        self.assertEqual(sentence.tokens, (WordToken(self.dog.id), WordToken(self.treasury.id), WordToken(self.sees.id), PunctuationToken(".")))
        [card] = self.page.sentence_cards
        self.assertEqual(self.column_texts(card), ["kani", "banko", "mira."])
        self.assertEqual(card.native.text(), BANK)
        self.assertEqual(sorted(card.sense_pickers), [1, 2, 4])
        self.assertTrue(self.page.empty.isHidden())
        self.assertFalse(self.page.save_card.isHidden())
        self.assertTrue(self.page.gaps_card.isHidden())
        self.assertIn("Translated 1 sentence", self.page.status.text())

    def test_translating_a_paragraph(self):
        self.translate(f"{BANK} {RIVER_TEXT}")
        assert self.page.result is not None
        self.assertEqual(len(self.page.result.sentences), 2)
        self.assertEqual([self.column_texts(card) for card in self.page.sentence_cards], [["kani", "banko", "mira."], ["kani", "river", "mira."]])
        self.assertIn("2 Sentences", self.page.save_note.text())

    def test_text_the_analyzer_finds_nothing_in(self):
        self.translate("Hmm")
        self.assertIsNone(self.page.result)
        self.assertEqual(self.page.sentence_cards, [])
        self.assertIn("no sentences", self.page.status.text())

    # Changing a sense.

    def test_changing_a_sense_translates_again_without_analyzing_again(self):
        self.translate(BANK)
        [card] = self.page.sentence_cards
        picker = card.sense_pickers[4]
        self.assertEqual([picker.itemData(i) for i in range(picker.count())], [MONEY_BANK, RIVER_BANK])
        self.assertEqual(picker.currentData(), MONEY_BANK)
        picker.setCurrentIndex(1)
        self.assertEqual(self.analyzer.calls, 1)
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.shore.id))
        # The new card still lists the senses in the Analyzer's order, with the picked one current.
        [card] = self.page.sentence_cards
        self.assertEqual(self.column_texts(card), ["kani", "riba", "mira."])
        picker = card.sense_pickers[4]
        self.assertEqual([picker.itemData(i) for i in range(picker.count())], [MONEY_BANK, RIVER_BANK])
        self.assertEqual(picker.currentData(), RIVER_BANK)
        # Picking the top one again goes back to what the Analyzer had.
        picker.setCurrentIndex(0)
        self.assertEqual(self.page.picks, {0: {}})
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.treasury.id))

    def test_features_the_language_cant_express_are_shown_on_their_word(self):
        # Nouns mark number, singular or plural, so a dual can't be expressed and the word uses its singular.
        number = self.grammar.add_category("number", [self.noun])
        singular = self.grammar.add_value(number, "singular")
        plural = self.grammar.add_value(number, "plural")
        suffix = self.lexicon.add("ri", ["PL"])
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.noun), [plural], suffix)
        self.analyzer.add("dual", AnalyzedSentence("The two dogs see.", (
            the(2), word("two", "NUM", head=2), word("dogs", "NOUN", DOG, role=Role.SUBJECT, head=3, lemma="dog", features={"Number": "Dual"}),
            word("see", "VERB", SEE, role=Role.VERB), full_stop())))
        self.translate("dual")
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[0], WordToken(self.dog.id, (singular.id,)))
        [card] = self.page.sentence_cards
        self.assertEqual([lost.text() for lost in card.loss_labels], ["⚠ Number=Dual can't be expressed: its number uses singular"])
        self.assertEqual(card.loss_labels[0].toolTip(), str(self.page.result.losses[0]))
        # A word that inflects shows its Values in the Interlinear Gloss.
        self.assertEqual(card.columns[0].word.gloss, "dog.SG")

    def test_a_word_with_one_sense_has_nothing_to_pick(self):
        self.translate(BANK)
        self.assertFalse(self.page.sentence_cards[0].sense_pickers[1].isEnabled())

    def test_reranking_moves_the_picked_sense_to_the_top(self):
        sentence = dog_sees_bank(MONEY_BANK, RIVER_BANK)
        self.assertIs(reranked(sentence, {}), sentence)
        self.assertEqual(reranked(sentence, {4: RIVER_BANK}).tokens[4].senses, (RIVER_BANK, MONEY_BANK))
        # A sense that isn't a candidate leaves the token as it was.
        self.assertEqual(reranked(sentence, {4: RIVER}).tokens[4].senses, (MONEY_BANK, RIVER_BANK))

    def test_edits_elsewhere_show_on_the_way_back_in(self):
        # The page translates again when it's shown, so the window has to be.
        self.window.show()
        self.window.nav_buttons["translator"].click()
        self.translate(RIVER_TEXT)
        self.window.nav_buttons["lexicon"].click()
        river = self.entry("lumi", "river", RIVER, self.noun)
        self.window.nav_buttons["translator"].click()
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(river.id))
        self.assertEqual(self.analyzer.calls, 1)

    def test_picking_another_language_drops_the_translation_but_keeps_the_text(self):
        self.translate(BANK)
        other = self.project.add_language("Other")
        self.window._update_project_view()
        self.window.language_picker.setCurrentIndex(self.window.language_picker.findText("Other"))
        self.assertIs(self.page.language, other)
        self.assertIsNone(self.page.result)
        self.assertEqual(self.page.sentence_cards, [])
        self.assertEqual(self.page.input.toPlainText(), BANK)

    # Lexical Gaps.

    def test_lexical_gaps_are_listed_with_fill_actions(self):
        self.translate(RIVER_TEXT)
        self.assertFalse(self.page.gaps_card.isHidden())
        self.assertEqual([gap.sense for gap in self.page.gaps_card.gaps], [RIVER])
        self.assertEqual(len(self.page.gaps_card.coin_buttons), 1)
        self.assertEqual(len(self.page.gaps_card.reuse_buttons), 1)
        self.assertEqual(self.page.result.sentences[0].tokens[1], UnknownWordToken("river"))  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIn("still needs a word", self.page.status.text())

    def test_the_same_gap_twice_is_listed_once(self):
        self.analyzer.add("twice", dog_sees_river(), dog_sees_river())
        self.translate("twice")
        self.assertEqual(len(self.page.gaps_card.gaps), 1)
        self.assertEqual(self.page.gaps_card.count.text(), "1")

    def test_coining_a_word_fills_the_gap(self):
        self.translate(RIVER_TEXT)
        changed = mock.Mock()
        self.page.changed.connect(changed)
        dialogs = []

        def accept(dialog):
            dialogs.append(dialog)
            # It starts with a Form from the Word Generator, and the Part of Speech named like the sense's.
            self.assertTrue(dialog.form())
            self.assertIs(dialog.part_of_speech(), self.noun)
            dialog.form_input.setText("lumi")
            return QDialog.DialogCode.Accepted
        with mock.patch.object(CoinWordDialog, "exec", new=accept):
            self.page.gaps_card.coin_buttons[0].click()
        self.assertEqual(len(dialogs), 1)
        river = next(e for e in self.lexicon if e.glosses == ("river",))
        self.assertEqual(river.form, Form(["l", "u", "m", "i"]))
        self.assertEqual(river.part_of_speech_id, self.noun.id)
        self.assertEqual(river.definitions[0].concept_reference, RIVER.reference)
        changed.assert_called()
        assert self.page.result is not None
        self.assertEqual(self.page.result.gaps, ())
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(river.id))
        self.assertTrue(self.page.gaps_card.isHidden())
        self.assertEqual(self.column_texts(self.page.sentence_cards[0]), ["kani", "lumi", "mira."])
        self.assertIn("/lumi/", self.page.status.text())
        self.assertEqual(self.analyzer.calls, 1)

    def test_cancelling_the_coin_dialog_changes_nothing(self):
        self.translate(RIVER_TEXT)
        before = len(self.lexicon)
        with mock.patch.object(CoinWordDialog, "exec", return_value=QDialog.DialogCode.Rejected):
            self.page.gaps_card.coin_buttons[0].click()
        self.assertEqual(len(self.lexicon), before)
        self.assertEqual(len(self.page.gaps_card.gaps), 1)

    def test_the_coin_dialog_generates_forms(self):
        self.translate(RIVER_TEXT)
        dialog = CoinWordDialog(self.language, self.page.gaps_card.gaps[0], self.page)
        self.assertEqual(self.language.phonotactics.check(dialog.form()), [])
        # A Form that breaks the Phonotactics is flagged, but can still be coined.
        dialog.form_input.setText("kkk")
        self.assertTrue(dialog.problems.text())
        dialog.generate_button.click()
        self.assertEqual(dialog.problems.text(), "")

    def test_using_an_entry_fills_the_gap(self):
        self.translate(RIVER_TEXT)

        def accept(dialog):
            # Affixes can't be words, so they aren't listed, and the search narrows the list.
            dialog.search_box.setText("bank")
            self.assertEqual(dialog.entry_list.count(), 2)
            dialog.pick(self.shore)
            return QDialog.DialogCode.Accepted
        with mock.patch.object(UseEntryDialog, "exec", new=accept):
            self.page.gaps_card.reuse_buttons[0].click()
        self.assertEqual([d.concept_reference for d in self.shore.definitions], [RIVER_BANK.reference, RIVER.reference])
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.shore.id))
        self.assertTrue(self.page.gaps_card.isHidden())

    # Adding to a Text.

    def test_adding_to_a_text(self):
        story = self.language.texts.add("Story")
        self.window._refresh_lexicon()
        self.page.refresh()
        self.translate(f"{BANK} {RIVER_TEXT}")
        self.assertEqual(self.page.picked_text(), story)
        added = self.page.add_to_text()
        self.assertIs(added, story)
        sentences = story.sentences
        self.assertEqual([s.translation for s in sentences], [BANK, RIVER_TEXT])
        self.assertEqual(sentences[0].tokens, (WordToken(self.dog.id), WordToken(self.treasury.id), WordToken(self.sees.id), PunctuationToken(".")))
        # The gap goes in as an unknown word, to coin on the Texts page.
        self.assertEqual(sentences[1].tokens[1], UnknownWordToken("river"))
        self.assertIn("Added 2 Sentences to Story", self.page.added.text())
        # Open in Texts shows it there.
        self.assertFalse(self.page.open_text_button.isHidden())
        self.page.open_text_button.click()
        self.assertIs(self.window.pages.currentWidget(), self.window.texts_page)
        self.assertIs(self.window.texts_page.list_card.picked(), story)
        self.assertEqual(self.window.texts_page.text_card.list.count(), 2)

    def test_adding_to_a_new_text(self):
        self.translate(BANK)
        self.assertEqual(self.page.text_picker.currentText(), "New Text…")
        with mock.patch.object(QInputDialog, "getText", return_value=("Translations", True)) as ask:
            self.page.add_button.click()
        self.assertEqual(ask.call_args.kwargs["text"], "Translation 1")
        text = self.language.texts.find("Translations")
        assert text is not None
        self.assertEqual(len(text), 1)
        self.assertEqual(self.page.text_picker.currentText(), "Translations")

    def test_a_new_text_needs_a_name_no_other_text_has(self):
        self.language.texts.add("Story")
        self.translate(BANK)
        self.page.text_picker.setCurrentIndex(self.page.text_picker.findText("New Text…"))
        with mock.patch.object(QInputDialog, "getText", return_value=("Story", True)):
            self.assertIsNone(self.page.add_to_text())
        self.assertTrue(self.page.save_error.text())
        self.assertFalse(self.page.save_error.isHidden())
        with mock.patch.object(QInputDialog, "getText", return_value=("", False)):
            self.assertIsNone(self.page.add_to_text())
        self.assertEqual(len(self.language.texts), 1)

    # Translating back.

    def back_sentence(self, translation: str = ""):
        # A Text with the Sentence kani banko mira., "the dog sees the bank" in SOV.
        story = self.language.texts.add("Story")
        sentence = story.add_sentence((WordToken(self.dog.id), WordToken(self.treasury.id), WordToken(self.sees.id), PunctuationToken(".")),
                                      translation)
        self.page.refresh()
        self.page.back_button.click()
        return story, sentence

    def test_the_back_view_needs_no_analyzer(self):
        self.no_analyzer(AnalyzerUnavailable("spaCy isn't installed."))
        self.back_sentence()
        self.assertEqual(self.page.mode, BACK)
        self.assertTrue(self.page.forward_panel.isHidden())
        self.assertFalse(self.page.back_panel.isHidden())
        self.assertEqual(self.page.back_button.text(), "Back from Testish")
        self.assertFalse(self.page.back_panel.result.isHidden())
        self.page.forward_button.click()
        self.assertFalse(self.page.forward_panel.isHidden())
        self.assertTrue(self.page.back_panel.isHidden())

    def test_a_sentence_is_translated_back_and_can_fill_its_translation(self):
        story, sentence = self.back_sentence()
        back = self.page.back_panel
        self.assertEqual(back.picked_sentence(), sentence)
        self.assertEqual(back.sentence_picker.currentText(), "1. kani banko mira.")
        self.assertEqual(back.gloss_line.text(), "dog bank see")
        self.assertEqual(back.free_translation.text(), "The dog sees the bank.")
        self.assertTrue(back.incomplete.isHidden())
        self.assertEqual(back.current.text(), "It has no free translation yet.")
        changed = mock.Mock()
        self.page.changed.connect(changed)
        self.assertTrue(back.fill_button.isEnabled())
        back.fill_button.click()
        self.assertEqual(sentence.translation, "The dog sees the bank.")
        changed.assert_called_once()
        # It's filled now, so there's nothing left to fill.
        self.assertFalse(back.fill_button.isEnabled())
        self.assertIn("The dog sees the bank.", back.current.text())

    def test_translating_back_uses_the_projects_gloss_language(self):
        self.project.gloss_language = "fr"
        self.back_sentence("Le chien voit la banque.")
        back = self.page.back_panel
        assert back.back is not None
        # Only English has a Realizer of its own, so French gets the gloss line.
        self.assertEqual(back.free_translation.text(), back.back.free_translation)
        self.assertNotEqual(back.free_translation.text(), "The dog sees the bank.")

    def test_a_word_that_cant_be_glossed_is_flagged(self):
        story, sentence = self.back_sentence()
        story.add_sentence((WordToken(self.dog.id), UnknownWordToken("lumi")))
        back = self.page.back_panel
        back.refresh()
        back.sentence_picker.setCurrentIndex(1)
        self.assertEqual(back.sentence_picker.currentText(), "2. kani lumi")
        self.assertFalse(back.incomplete.isHidden())

    def test_the_back_view_says_when_there_is_nothing_to_translate(self):
        self.page.back_button.click()
        back = self.page.back_panel
        self.assertIn("no Texts yet", back.nothing.text())
        self.assertTrue(back.result.isHidden())
        self.language.texts.add("Empty")
        self.page.refresh()
        self.assertEqual(back.nothing.text(), "This Text has no Sentences yet.")

    # The LLM sense picker.

    def test_the_llm_is_off_by_default_and_nothing_is_sent(self):
        self.assertFalse(translator_settings.llm_enabled)
        self.assertFalse(self.page.llm_checkbox.isChecked())
        self.assertTrue(self.page.llm_options.isHidden())
        self.translate(BANK)
        self.assertEqual(self.made_clients, 0)
        self.assertEqual(self.llm.prompts, [])
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.treasury.id))
        self.assertEqual(self.page.sentence_cards[0].explanation_labels, {})

    def test_the_setting_says_it_sends_text_to_an_outside_service(self):
        self.assertEqual(self.page.llm_warning.text(), LLM_WARNING)
        self.assertIn("sends text to an outside service", LLM_WARNING)
        self.assertIn("Nothing else from your Project is sent", LLM_WARNING)
        self.assertIn("app setting", LLM_WARNING)

    def test_turning_it_on_is_an_app_setting(self):
        self.page.llm_checkbox.setChecked(True)
        self.assertTrue(translator_settings.llm_enabled)
        self.assertFalse(self.page.llm_options.isHidden())
        self.page.llm_model.setText("claude-other")
        self.page.llm_model.editingFinished.emit()
        self.assertEqual(translator_settings.llm_model, "claude-other")
        # Nothing of it is in the Project.
        self.assertFalse(any("llm" in name.lower() for name in vars(self.project)))

    def test_with_it_on_the_llm_picks_the_sense_and_explains_it(self):
        self.page.llm_checkbox.setChecked(True)
        self.translate(BANK)
        # It's asked once, on the thread, not the main one, so the window doesn't freeze while it waits.
        self.assertEqual(len(self.llm.prompts), 1)
        self.assertIsNot(self.llm.threads[0], threading.main_thread())
        self.assertIn("Sentence: The dog sees the bank.", self.llm.prompts[0])
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.shore.id))
        [card] = self.page.sentence_cards
        self.assertEqual(card.sense_pickers[4].currentData(), RIVER_BANK)
        self.assertEqual(card.explanation_labels[4].text(), "✦ Picked by the LLM: Dogs see river banks.")
        self.assertEqual(sorted(card.explanation_labels), [4])
        self.assertTrue(self.page.llm_status.isHidden())

    def test_a_sense_picked_by_hand_wins_without_asking_again(self):
        self.page.llm_checkbox.setChecked(True)
        self.translate(BANK)
        self.page.sentence_cards[0].sense_pickers[4].setCurrentIndex(0)
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.treasury.id))
        self.assertEqual(self.page.sentence_cards[0].explanation_labels, {})
        # Picking the LLM's sense again puts its pick back, explanation and all.
        self.page.sentence_cards[0].sense_pickers[4].setCurrentIndex(1)
        self.assertEqual(self.page.picks, {0: {}})
        self.assertIn(4, self.page.sentence_cards[0].explanation_labels)
        self.page.refresh()
        self.assertEqual(len(self.llm.prompts), 1)

    def test_when_the_llm_fails_it_falls_back_and_says_so(self):
        self.page.llm_checkbox.setChecked(True)
        self.llm.error = LlmError("Couldn't reach Anthropic. Check your internet connection.")
        self.translate(f"{BANK} {RIVER_TEXT}")
        assert self.page.result is not None
        # The built-in picker's sense, and the second sentence isn't asked about once the first failed.
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.treasury.id))
        self.assertEqual(len(self.llm.prompts), 1)
        self.assertIn("The LLM couldn't be used, so the built-in picker chose the senses: Couldn't reach Anthropic.", self.page.status.text())
        self.assertFalse(self.page.llm_status.isHidden())
        self.assertIn("Couldn't reach Anthropic.", self.page.llm_status.text())
        # Turning it off clears it.
        self.page.llm_checkbox.setChecked(False)
        self.assertTrue(self.page.llm_status.isHidden())

    def test_a_client_that_raises_anything_falls_back_too(self):
        self.page.llm_checkbox.setChecked(True)
        self.llm.error = RuntimeError("boom")
        self.translate(BANK)
        assert self.page.result is not None
        self.assertEqual(self.page.result.sentences[0].tokens[1], WordToken(self.treasury.id))
        self.assertIn("boom", self.page.status.text())

    def test_smoothing_a_back_translation(self):
        self.back_sentence()
        back = self.page.back_panel
        # It's only offered with the LLM on.
        self.assertTrue(back.smooth_button.isHidden())
        self.page.llm_checkbox.setChecked(True)
        self.assertFalse(back.smooth_button.isHidden())
        self.llm.answer = {"translation": "The dog spots the bank."}
        back.smooth_button.click()
        back.wait_smoothing()
        self.assertEqual(self.llm.prompts, ["Gloss: dog bank see\nRough translation: The dog sees the bank."])
        self.assertIsNot(self.llm.threads[0], threading.main_thread())
        self.assertEqual(back.free_translation.text(), "The dog spots the bank.")
        self.assertIn("Smoothed by the LLM", back.smooth_note.text())
        story = self.language.texts.get(back.text_picker.currentData())
        back.fill_button.click()
        self.assertEqual(story.sentences[0].translation, "The dog spots the bank.")

    def test_smoothing_that_fails_keeps_the_built_in_translation(self):
        self.back_sentence()
        self.page.llm_checkbox.setChecked(True)
        back = self.page.back_panel
        self.llm.error = LlmError("No network")
        back.smooth()
        back.wait_smoothing()
        self.assertEqual(back.free_translation.text(), "The dog sees the bank.")
        self.assertIn("The LLM couldn't be used", back.smooth_note.text())
        self.assertIn("No network", back.smooth_note.text())

if __name__ == "__main__":
    unittest.main()
