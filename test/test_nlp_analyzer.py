# test/test_nlp_analyzer.py
#
# The real Analyzer (#277). The fast tests check sense ranking and lookup with a small in-memory dictionary.
# The slow ones run spaCy and Open English WordNet on short English sentences, and spaCy and Open Multilingual Wordnet on Spanish
# and French ones (#281). Each is skipped when its pipeline or wordnet isn't installed (see the README's Translator section),
# or when WORDWEAVER_SKIP_SLOW is set, for a fast run.

import os
import time
import unittest
from unittest import mock

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
SRC = path.abspath(path.join(path.dirname(__file__), '../src'))
sys.path.append(SRC)

from grammar import WordOrder
from lexicon import ConceptSource
from senses import MemorySenses, NotDownloadedError, Sense, lookup_for
from texts import PunctuationToken, WordToken
from translator import AnalyzedToken, Role, Translator
from translator.nlp_analyzer import (ENGLISH_MODEL, SPACY_PIPELINES, DictionaryOrderRanker, LeskRanker, ModelNotInstalledError, SpacyAnalyzer,
                                     SpacyNotInstalledError, UnsupportedGlossLanguageError, WordNetNotDownloadedError, candidate_senses,
                                     make_analyzer, pipeline_for, supported_gloss_languages)
from wordweaver_project import Project

def oewn(id: str, lemmas: tuple[str, ...], pos: str, gloss: str) -> Sense:
    return Sense(ConceptSource.OPEN_ENGLISH_WORDNET, id, lemmas, pos, gloss)

# Real Open English WordNet 2025 senses, in its own order.
RIVER_BANK = oewn("oewn-09236472-n", ("bank",), "n", "sloping land (especially the slope beside a body of water)")
MONEY_BANK = oewn("oewn-08437235-n", ("bank", "banking company", "banking concern", "depository financial institution"), "n",
                  "a financial institution that accepts deposits and channels the money into lending activities")
BANK_ON = oewn("oewn-02043258-v", ("bank",), "v", "do business with a bank or keep an account at a bank")
DOG = oewn("oewn-02086723-n", ("dog", "domestic dog", "Canis familiaris"), "n",
           "a member of the genus Canis (probably descended from the common wolf) that has been domesticated by man since prehistoric times")
SEE = oewn("oewn-02133754-v", ("see",), "v", "perceive by sight or have the power to perceive by sight")
RIVER = oewn("oewn-09434308-n", ("river",), "n", "a large natural stream of water (larger than a creek)")

def small_wordnet() -> MemorySenses:
    return MemorySenses(lambda: [RIVER_BANK, MONEY_BANK, BANK_ON, DOG, SEE, RIVER])

def token(text: str, pos: str, lemma: str | None = None) -> AnalyzedToken:
    return AnalyzedToken(text, lemma if lemma is not None else text.lower(), pos)

class NotDownloaded(MemorySenses):
    def is_downloaded(self) -> bool:
        return False

class TestSenseRanking(unittest.TestCase):
    def test_candidates_are_the_words_senses_for_its_part_of_speech_in_dictionary_order(self):
        lookup = small_wordnet()
        self.assertEqual(candidate_senses(lookup, "bank", "NOUN"), [RIVER_BANK, MONEY_BANK])
        self.assertEqual(candidate_senses(lookup, "bank", "VERB"), [BANK_ON])
        self.assertEqual(candidate_senses(lookup, "bank", "ADJ"), [])

    def test_function_words_have_no_candidates(self):
        lookup = small_wordnet()
        self.assertEqual(candidate_senses(lookup, "the", "DET"), [])
        self.assertEqual(candidate_senses(lookup, "Bank", "PROPN"), [])

    def test_a_lemma_with_no_senses_falls_back_to_the_word_as_written(self):
        self.assertEqual(candidate_senses(small_wordnet(), "Riverr", "NOUN", "River"), [RIVER])

    def test_lesk_puts_the_sense_sharing_words_with_the_sentence_first(self):
        # "They put money in the bank."
        tokens = [token("They", "PRON"), token("put", "VERB"), token("money", "NOUN"), token("in", "ADP"), token("the", "DET"), token("bank", "NOUN")]
        self.assertEqual(LeskRanker().rank(tokens, 5, [RIVER_BANK, MONEY_BANK]), [MONEY_BANK, RIVER_BANK])

    def test_lesk_folds_plurals_in_glosses(self):
        # MONEY_BANK's gloss says "deposits".
        tokens = [token("deposit", "VERB"), token("bank", "NOUN")]
        self.assertEqual(LeskRanker().rank(tokens, 1, [RIVER_BANK, MONEY_BANK]), [MONEY_BANK, RIVER_BANK])

    def test_lesk_keeps_dictionary_order_with_no_clues(self):
        tokens = [token("the", "DET"), token("bank", "NOUN"), token("of", "ADP"), token("the", "DET")]
        self.assertEqual(LeskRanker().rank(tokens, 1, [RIVER_BANK, MONEY_BANK]), [RIVER_BANK, MONEY_BANK])
        self.assertEqual(LeskRanker().rank([token("bank", "NOUN")], 0, [MONEY_BANK, RIVER_BANK]), [MONEY_BANK, RIVER_BANK])

    def test_function_words_never_decide_a_sense(self):
        # RIVER_BANK's gloss has "of", "the", and "a", but they aren't content words.
        tokens = [token("a", "DET"), token("bank", "NOUN"), token("of", "ADP"), token("the", "DET")]
        self.assertEqual(LeskRanker().rank(tokens, 1, [MONEY_BANK, RIVER_BANK]), [MONEY_BANK, RIVER_BANK])

    def test_dictionary_order_ranker_keeps_the_order(self):
        tokens = [token("money", "NOUN"), token("bank", "NOUN")]
        self.assertEqual(DictionaryOrderRanker().rank(tokens, 1, [RIVER_BANK, MONEY_BANK]), [RIVER_BANK, MONEY_BANK])

class FakeDoc:
    """Just enough of a spaCy Doc for SpacyAnalyzer: one sentence of tokens, each its own root."""

    def __init__(self, words: list[tuple[str, str]]):
        tokens = []
        for i, (text, pos) in enumerate(words):
            token = type("Token", (), {})()
            token.i, token.text, token.lemma_, token.pos_, token.dep_, token.is_space = i, text, text.lower(), pos, "dep", False
            token.morph = type("Morph", (), {"to_dict": lambda self: {}})()
            tokens.append(token)
        for token in tokens:
            token.head = token
        sentence = type("Span", (list,), {})(tokens)
        sentence.text = " ".join(text for text, _ in words)
        self.sents = [sentence]

class TestLowercaseProperNouns(unittest.TestCase):
    def analyze(self, *words: tuple[str, str]):
        analyzer = SpacyAnalyzer("xx_test_pipeline", small_wordnet(), DictionaryOrderRanker(), load=lambda model: lambda text: FakeDoc(list(words)))
        [sentence] = analyzer.analyze("text")
        return sentence.tokens

    def test_a_lowercase_proper_noun_gets_a_nouns_senses(self):
        # The small Spanish pipeline tags "perro" in "El perro bebe leche." as a proper noun.
        [dog] = self.analyze(("dog", "PROPN"))
        self.assertEqual(dog.senses, (DOG,))
        self.assertEqual(dog.pos, "PROPN")

    def test_a_capitalized_proper_noun_still_gets_none(self):
        [bank] = self.analyze(("Bank", "PROPN"))
        self.assertEqual(bank.senses, ())

class TestSpacyAnalyzerWithoutModels(unittest.TestCase):
    def test_blank_text_is_no_sentences_and_loads_nothing(self):
        def load(model):
            raise AssertionError("It shouldn't load the pipeline")
        self.assertEqual(SpacyAnalyzer(lookup=small_wordnet(), load=load).analyze(" \n "), [])

    def test_the_pipeline_loads_once(self):
        loads = []
        def load(model):
            loads.append(model)
            return lambda text: type("Doc", (), {"sents": []})()
        analyzer = SpacyAnalyzer("xx_test_pipeline", small_wordnet(), load=load)
        analyzer.analyze("One.")
        analyzer.analyze("Two.")
        self.assertEqual(loads, ["xx_test_pipeline"])

    def test_a_missing_pipeline_says_so(self):
        # An ImportError if spaCy isn't installed here either, and otherwise an OSError for the pipeline.
        analyzer = SpacyAnalyzer("xx_no_such_pipeline", small_wordnet())
        self.assertFalse(analyzer.is_installed())
        with self.assertRaises((SpacyNotInstalledError, ModelNotInstalledError)):
            analyzer.check()
        with self.assertRaises((SpacyNotInstalledError, ModelNotInstalledError)):
            analyzer.analyze("The dog sees the bank.")

    def test_a_wordnet_that_isnt_downloaded_says_so(self):
        def load(model):
            raise AssertionError("It shouldn't load the pipeline")
        with self.assertRaises(NotDownloadedError):
            SpacyAnalyzer(lookup=NotDownloaded(lambda: []), load=load).analyze("The dog sees the bank.")

def installed_except(*missing: str):
    """Patch the module lookup so everything is installed but the `missing` modules."""
    return mock.patch("translator.nlp_analyzer.find_spec", lambda name: None if name in missing else object())

class TestMakeAnalyzer(unittest.TestCase):
    """make_analyzer, which the Translator page calls. It catches ImportError and OSError to say how to install what's missing."""

    def test_it_makes_the_english_analyzer_without_loading_it(self):
        lookup = small_wordnet()
        with installed_except(), mock.patch("translator.nlp_analyzer.lookup_for", lambda code: lookup if code == "en" else None):
            analyzer = make_analyzer()
        self.assertIsInstance(analyzer, SpacyAnalyzer)
        self.assertEqual(analyzer.model, ENGLISH_MODEL)
        self.assertIs(analyzer.lookup, lookup)
        self.assertIsInstance(analyzer.ranker, LeskRanker)
        self.assertIsNone(analyzer._nlp)
        self.assertFalse(lookup.is_loaded)

    def test_missing_spacy_is_an_import_error(self):
        with installed_except("spacy"), mock.patch("translator.nlp_analyzer.lookup_for", lambda code: small_wordnet()):
            with self.assertRaises(ImportError) as raised:
                make_analyzer()
        self.assertIsInstance(raised.exception, SpacyNotInstalledError)
        self.assertIn("spaCy", str(raised.exception))

    def test_a_missing_pipeline_is_an_os_error(self):
        with installed_except(ENGLISH_MODEL), mock.patch("translator.nlp_analyzer.lookup_for", lambda code: small_wordnet()):
            with self.assertRaises(OSError) as raised:
                make_analyzer()
        self.assertIsInstance(raised.exception, ModelNotInstalledError)
        self.assertIn(ENGLISH_MODEL, str(raised.exception))

    def test_a_missing_wordnet_is_an_os_error(self):
        with installed_except(), mock.patch("translator.nlp_analyzer.lookup_for", lambda code: NotDownloaded(lambda: [])):
            with self.assertRaises(OSError) as raised:
                make_analyzer()
        # It's still a NotDownloadedError, like the rest of the app's wordnet errors.
        self.assertIsInstance(raised.exception, WordNetNotDownloadedError)
        self.assertIsInstance(raised.exception, NotDownloadedError)

    def test_it_makes_the_analyzer_for_the_gloss_language(self):
        lookups = {"en": small_wordnet(), "es": small_wordnet()}
        with installed_except(), mock.patch("translator.nlp_analyzer.lookup_for", lambda code: lookups.get(code.strip().split("-")[0])):
            spanish = make_analyzer("es")
            mexican = make_analyzer(" es-MX")
            english = make_analyzer()
        self.assertEqual((spanish.model, mexican.model), ("es_core_news_sm", "es_core_news_sm"))
        self.assertIs(spanish.lookup, lookups["es"])
        self.assertEqual(english.model, ENGLISH_MODEL)
        self.assertIs(english.lookup, lookups["en"])
        self.assertIsNone(spanish._nlp)

    def test_every_supported_gloss_language_has_a_wordnet(self):
        for code in SPACY_PIPELINES:
            with self.subTest(code):
                self.assertIsNotNone(lookup_for(code))
        self.assertEqual(supported_gloss_languages(), [("English", "en"), ("French", "fr"), ("Spanish", "es")])
        self.assertEqual(pipeline_for("FR-ca"), "fr_core_news_sm")
        self.assertIsNone(pipeline_for("de"))

    def test_an_unsupported_gloss_language_says_so_instead_of_guessing(self):
        # German has a spaCy pipeline but no wordnet, Italian a wordnet but no pipeline we've tested, and xx neither.
        for code, named in (("de", "de"), ("it", "Italian (it)"), ("xx-YY", "xx-YY")):
            with self.subTest(code), installed_except():
                with self.assertRaises(OSError) as raised:
                    make_analyzer(code)
                self.assertIsInstance(raised.exception, UnsupportedGlossLanguageError)
                message = str(raised.exception)
                self.assertIn(f"Gloss Language {named}", message)
                self.assertIn("English, French, Spanish", message)

    def test_a_missing_spanish_pipeline_names_it(self):
        with installed_except("es_core_news_sm"), mock.patch("translator.nlp_analyzer.lookup_for", lambda code: small_wordnet()):
            with self.assertRaises(ModelNotInstalledError) as raised:
                make_analyzer("es")
        self.assertIn("es_core_news_sm", str(raised.exception))

    def test_a_missing_spanish_wordnet_is_an_os_error(self):
        with installed_except(), mock.patch("translator.nlp_analyzer.lookup_for", lambda code: NotDownloaded(lambda: [])):
            with self.assertRaises(WordNetNotDownloadedError):
                make_analyzer("es")

    def test_a_missing_spacy_is_an_import_error_when_it_loads_too(self):
        # If spaCy goes missing between make_analyzer and the first analyze, loading says so the same way.
        analyzer = SpacyAnalyzer(lookup=small_wordnet())
        with mock.patch.dict(sys.modules, {"spacy": None}):
            with self.assertRaises(ImportError):
                analyzer.analyze("The dog sees the bank.")

def _real_analyzer_missing(gloss_language: str = "en") -> str:
    """Why the slow tests for a Gloss Language can't run, or "" if they can."""
    if os.environ.get("WORDWEAVER_SKIP_SLOW"):
        return "WORDWEAVER_SKIP_SLOW is set"
    model = pipeline_for(gloss_language)
    assert model is not None
    if not SpacyAnalyzer(model).is_installed():
        return f"spaCy or {model} isn't installed (uv sync --extra translator)"
    lookup = lookup_for(gloss_language)
    try:
        downloaded = lookup is not None and lookup.is_downloaded()
    except Exception:
        downloaded = False
    return "" if downloaded else f"The wordnet for {gloss_language} isn't downloaded"

SKIP_REASON = _real_analyzer_missing()
SPANISH_SKIP_REASON = _real_analyzer_missing("es")
FRENCH_SKIP_REASON = _real_analyzer_missing("fr")

def omw(id: str) -> Sense:
    return Sense(ConceptSource.OPEN_MULTILINGUAL_WORDNET, id, (), "n", "")

# Open Multilingual Wordnet senses by their ILI IDs. The dog is the same concept as Open English WordNet's DOG.
OMW_DOG = "i46360"
OMW_DRINK = "i27466"
OMW_MILK = "i65344"
OMW_MONEY_BANK = "i81364"
OMW_RIVER = "i86078"

@unittest.skipIf(SKIP_REASON, SKIP_REASON)
class TestSpacyAnalyzer(unittest.TestCase):
    """Slow: the real spaCy pipeline and Open English WordNet, loaded once for the class."""
    analyzer: SpacyAnalyzer

    @classmethod
    def setUpClass(cls):
        cls.analyzer = SpacyAnalyzer()
        cls.analyzer.analyze("Load the models.")

    def test_tokens_have_lemmas_parts_of_speech_features_and_roles(self):
        [sentence] = self.analyzer.analyze("The dogs saw the bank.")
        self.assertEqual(sentence.text, "The dogs saw the bank.")
        tokens = sentence.tokens
        self.assertEqual([t.text for t in tokens], ["The", "dogs", "saw", "the", "bank", "."])
        self.assertEqual([t.lemma for t in tokens], ["the", "dog", "see", "the", "bank", "."])
        self.assertEqual([t.pos for t in tokens], ["DET", "NOUN", "VERB", "DET", "NOUN", "PUNCT"])
        self.assertEqual(tokens[1].features.get("Number"), "Plur")
        self.assertEqual(tokens[2].features.get("Tense"), "Past")
        self.assertEqual([t.role for t in tokens], [Role.OTHER, Role.SUBJECT, Role.VERB, Role.OTHER, Role.OBJECT, Role.OTHER])
        self.assertEqual([t.head for t in tokens], [1, 2, None, 4, 2, 2])

    def test_content_words_have_senses_and_function_words_none(self):
        [sentence] = self.analyzer.analyze("The dogs saw the bank.")
        the, dogs, saw, _, bank, stop = sentence.tokens
        self.assertEqual((the.senses, stop.senses), ((), ()))
        self.assertEqual(dogs.senses[0].reference, DOG.reference)
        self.assertEqual(saw.senses[0].reference, SEE.reference)
        self.assertTrue(all(s.source is ConceptSource.OPEN_ENGLISH_WORDNET and s.pos == "n" for s in bank.senses))

    def test_the_context_picks_the_sense_of_bank(self):
        [money] = self.analyzer.analyze("She deposited the money in the bank.")
        [river] = self.analyzer.analyze("We walked along the bank of the river.")
        self.assertEqual(money.tokens[-2].senses[0].reference, MONEY_BANK.reference)
        self.assertEqual(river.tokens[4].senses[0].reference, RIVER_BANK.reference)

    def test_a_paragraph_gives_a_sentence_each(self):
        sentences = self.analyzer.analyze("Dogs bark.  Birds fly.")
        self.assertEqual([s.text for s in sentences], ["Dogs bark.", "Birds fly."])
        self.assertEqual([t.text for t in sentences[1].tokens], ["Birds", "fly", "."])
        self.assertEqual(sentences[1].tokens[0].head, 1)

    def test_a_sentence_is_fast_once_loaded(self):
        start = time.perf_counter()
        self.analyzer.analyze("The old man saw a big dog near the river bank yesterday.")
        self.assertLess(time.perf_counter() - start, 1.0)

    def test_it_translates_into_a_language(self):
        language = Project("Test Project").add_language("Testish")
        language.grammar.word_order = WordOrder.SOV
        entries = {}
        for form, sense in (("kani", DOG), ("mira", SEE), ("banko", MONEY_BANK), ("riva", RIVER_BANK)):
            entries[form] = language.lexicon.add(form, [sense.lemmas[0]])
            language.lexicon.set_concept_reference(entries[form], entries[form].definitions[0], sense.reference)
        translation = Translator(language, self.analyzer).translate_forward("The dog saw the bank.")
        [sentence] = translation.sentences
        self.assertEqual(sentence.tokens, (WordToken(entries["kani"].id), WordToken(entries["riva"].id), WordToken(entries["mira"].id),
                                           PunctuationToken(".")))

@unittest.skipIf(SPANISH_SKIP_REASON, SPANISH_SKIP_REASON)
class TestSpanishAnalyzer(unittest.TestCase):
    """Slow: the real Spanish pipeline and Open Multilingual Wordnet's Spanish wordnet (#281)."""
    analyzer: SpacyAnalyzer

    @classmethod
    def setUpClass(cls):
        cls.analyzer = make_analyzer("es")
        cls.analyzer.analyze("Carga los modelos.")

    def test_tokens_have_lemmas_parts_of_speech_features_and_roles(self):
        [sentence] = self.analyzer.analyze("Los perros beben leche.")
        tokens = sentence.tokens
        self.assertEqual([t.lemma for t in tokens], ["el", "perro", "beber", "leche", "."])
        self.assertEqual([t.pos for t in tokens], ["DET", "NOUN", "VERB", "NOUN", "PUNCT"])
        self.assertEqual(tokens[1].features.get("Number"), "Plur")
        self.assertEqual([t.role for t in tokens], [Role.OTHER, Role.SUBJECT, Role.VERB, Role.OBJECT, Role.OTHER])

    def test_senses_are_open_multilingual_wordnet_ones_by_ili(self):
        [sentence] = self.analyzer.analyze("Los perros beben leche.")
        _, dogs, drink, milk, _ = sentence.tokens
        self.assertTrue(all(s.source is ConceptSource.OPEN_MULTILINGUAL_WORDNET for t in sentence.tokens for s in t.senses))
        self.assertEqual([t.senses[0].id for t in (dogs, drink, milk)], [OMW_DOG, OMW_DRINK, OMW_MILK])

    def test_a_noun_tagged_as_a_proper_noun_still_has_senses(self):
        [sentence] = self.analyzer.analyze("El perro bebe leche.")
        self.assertEqual(sentence.tokens[1].senses[0].id, OMW_DOG)

    def test_the_context_picks_the_sense_of_banco(self):
        [sentence] = self.analyzer.analyze("Ella depositó el dinero en el banco.")
        self.assertEqual(sentence.tokens[-2].senses[0].id, OMW_MONEY_BANK)

    def test_it_translates_into_a_language_through_concept_references(self):
        language = Project("Test Project").add_language("Testish")
        language.grammar.word_order = WordOrder.SOV
        entries = {}
        for form, id, gloss in (("kani", OMW_DOG, "perro"), ("bebi", OMW_DRINK, "beber"), ("lakta", OMW_MILK, "leche")):
            entries[form] = language.lexicon.add(form, [gloss])
            language.lexicon.set_concept_reference(entries[form], entries[form].definitions[0], omw(id).reference)
        translation = Translator(language, self.analyzer).translate_forward("Los perros beben leche.")
        [sentence] = translation.sentences
        self.assertEqual(sentence.tokens, (WordToken(entries["kani"].id), WordToken(entries["lakta"].id), WordToken(entries["bebi"].id),
                                           PunctuationToken(".")))

@unittest.skipIf(FRENCH_SKIP_REASON, FRENCH_SKIP_REASON)
class TestFrenchAnalyzer(unittest.TestCase):
    """Slow: a smoke test of the real French pipeline and Open Multilingual Wordnet's French wordnet."""

    def test_it_reads_a_sentence(self):
        [sentence] = make_analyzer("fr").analyze("Le chien voit la rivière.")
        tokens = sentence.tokens
        self.assertEqual([t.role for t in tokens], [Role.OTHER, Role.SUBJECT, Role.VERB, Role.OTHER, Role.OBJECT, Role.OTHER])
        self.assertEqual((tokens[1].senses[0].id, tokens[4].senses[0].id), (OMW_DOG, OMW_RIVER))

if __name__ == '__main__':
    unittest.main()
