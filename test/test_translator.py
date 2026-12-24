# test/test_translator.py

import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
SRC = path.abspath(path.join(path.dirname(__file__), '../src'))
sys.path.append(SRC)

from grammar import WordOrder
from lexicon import AffixType, ConceptSource, MorphemeRole
from senses import Sense
from texts import PunctuationToken, UnknownWordToken, WordToken
from translator import AnalyzedSentence, AnalyzedToken, FeatureMapping, FixedAnalyzer, Role, SensePick, Translator
from wordweaver_project import Project

def oewn(id: str, lemma: str, pos: str, gloss: str) -> Sense:
    return Sense(ConceptSource.OPEN_ENGLISH_WORDNET, id, (lemma,), pos, gloss)

# Real Open English WordNet 2025 senses, as in test_senses.py's fixture.
RIVER_BANK = oewn("oewn-09236472-n", "bank", "n", "sloping land (especially the slope beside a body of water)")
MONEY_BANK = oewn("oewn-08437235-n", "bank", "n", "a financial institution that accepts deposits")
RIVER = oewn("oewn-09434308-n", "river", "n", "a large natural stream of water")
# Made-up senses for the other words. Only their IDs matter here.
DOG = oewn("test-00000001-n", "dog", "n", "a domestic canine")
SEE = oewn("test-00000002-v", "see", "v", "perceive by sight")
BIG = oewn("test-00000003-a", "big", "a", "above average in size")
SWIM = oewn("test-00000004-v", "swim", "v", "travel through water")

def word(text: str, pos: str, *senses: Sense, role: Role = Role.OTHER, head: int | None = None, lemma: str | None = None,
         features: dict[str, str] | None = None) -> AnalyzedToken:
    return AnalyzedToken(text, lemma if lemma is not None else text.lower(), pos, features or {}, role, head, senses)

def the(head: int) -> AnalyzedToken:
    return word("the", "DET", head=head)

def full_stop() -> AnalyzedToken:
    return word(".", "PUNCT", head=2)

def dog_sees_bank(*bank: Sense) -> AnalyzedSentence:
    # "The dog sees the bank.", with the bank's candidate senses in the given order.
    return AnalyzedSentence("The dog sees the bank.", (
        the(1), word("dog", "NOUN", DOG, role=Role.SUBJECT, head=2), word("sees", "VERB", SEE, role=Role.VERB, lemma="see"),
        the(4), word("bank", "NOUN", *bank, role=Role.OBJECT, head=2), full_stop()))

class TestTranslator(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        self.grammar = self.language.grammar
        self.grammar.word_order = WordOrder.SOV
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        self.dog = self.entry("kani", "dog", DOG, self.noun)
        self.sees = self.entry("mira", "see", SEE, self.verb)
        # A different Entry for each sense of "bank".
        self.shore = self.entry("riva", "bank", RIVER_BANK, self.noun)
        self.treasury = self.entry("banko", "bank", MONEY_BANK, self.noun)
        self.big = self.entry("gran", "big", BIG)
        self.analyzer = FixedAnalyzer()
        self.translator = Translator(self.language, self.analyzer)

    def tearDown(self):
        self.temp_dir.cleanup()

    def entry(self, form, gloss, sense, part_of_speech=None):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_concept_reference(entry, entry.definitions[0], sense.reference)
        if part_of_speech is not None:
            self.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def translate(self, *sentences: AnalyzedSentence, text: str = "text"):
        self.analyzer.add(text, *sentences)
        return self.translator.translate_forward(text)

    def words(self, *entries) -> tuple:
        return tuple(WordToken(e.id) for e in entries) + (PunctuationToken("."),)

    # Senses and Concept References.

    def test_two_senses_of_bank_find_different_entries(self):
        river = self.translate(dog_sees_bank(RIVER_BANK, MONEY_BANK)).sentences[0]
        money = self.translate(dog_sees_bank(MONEY_BANK, RIVER_BANK)).sentences[0]
        self.assertEqual(river.tokens, self.words(self.dog, self.shore, self.sees))
        self.assertEqual(money.tokens, self.words(self.dog, self.treasury, self.sees))
        self.assertEqual([w.entry for w in river.words], [self.dog, self.sees, self.shore])
        self.assertEqual(river.words[2].definition, self.shore.definitions[0])
        self.assertEqual(river.words[2].sense, RIVER_BANK)

    def test_a_different_picker_picks_a_different_entry(self):
        class SecondSense:
            def pick(self, sentence):
                return [SensePick(t.senses[-1], "the last one") if t.senses else None for t in sentence.tokens]
        translator = Translator(self.language, self.analyzer, SecondSense())
        self.analyzer.add("text", dog_sees_bank(RIVER_BANK, MONEY_BANK))
        sentence = translator.translate_forward("text").sentences[0]
        self.assertEqual(sentence.tokens, self.words(self.dog, self.treasury, self.sees))
        self.assertEqual(sentence.words[2].pick.explanation, "the last one")

    def test_translating_analyzed_sentences_again_uses_the_new_ranking(self):
        # Like picking another sense on the Translator page, without analyzing the text again.
        analyzed = dog_sees_bank(RIVER_BANK, MONEY_BANK)
        tokens = list(analyzed.tokens)
        tokens[4] = replace(tokens[4], senses=(MONEY_BANK, RIVER_BANK))
        sentence = self.translator.translate_analyzed([replace(analyzed, tokens=tuple(tokens))]).sentences[0]
        self.assertEqual(sentence.tokens, self.words(self.dog, self.treasury, self.sees))

    def test_synonyms_use_the_first_entry_and_list_the_others(self):
        hound = self.entry("hunda", "dog", DOG, self.noun)
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual(sentence.words[0].entry, self.dog)
        self.assertEqual([m.entry for m in sentence.words[0].others], [hound])

    def test_function_words_with_no_sense_are_dropped(self):
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual([t.text for t in sentence.dropped], ["the", "the"])
        self.assertEqual(len(sentence.words), 3)

    def test_a_sense_with_no_definition_is_a_lexical_gap(self):
        sentence = self.translate(AnalyzedSentence("The dog sees the river.", (
            the(1), word("dog", "NOUN", DOG, role=Role.SUBJECT, head=2), word("sees", "VERB", SEE, role=Role.VERB, lemma="see"),
            the(4), word("river", "NOUN", RIVER, role=Role.OBJECT, head=2), full_stop()))).sentences[0]
        self.assertEqual([(g.text, g.lemma, g.sense) for g in sentence.gaps], [("river", "river", RIVER)])
        self.assertIsNone(sentence.words[2].entry)
        # The gap keeps its place in the Sentence as an Unknown Word, so the Sentence can still be saved.
        self.assertEqual(sentence.tokens, (WordToken(self.dog.id), UnknownWordToken("river"), WordToken(self.sees.id), PunctuationToken(".")))

    def test_an_affix_is_never_a_word(self):
        suffix = self.entry("ba", "bank", RIVER_BANK)
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual(sentence.words[2].entry, self.shore)
        self.assertEqual(sentence.words[2].others, ())

    # Word Order.

    def test_sov(self):
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual(sentence.tokens, self.words(self.dog, self.shore, self.sees))

    def test_svo(self):
        self.grammar.word_order = WordOrder.SVO
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual(sentence.tokens, self.words(self.dog, self.sees, self.shore))

    def test_every_other_word_order(self):
        letters = {"S": self.dog, "V": self.sees, "O": self.shore}
        for order in (WordOrder.VSO, WordOrder.VOS, WordOrder.OVS, WordOrder.OSV):
            with self.subTest(order=order):
                self.grammar.word_order = order
                sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
                self.assertEqual(sentence.tokens, self.words(*(letters[c] for c in order.name)))

    def test_free_word_order_keeps_the_native_order(self):
        self.grammar.word_order = WordOrder.FREE
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual(sentence.tokens, self.words(self.dog, self.sees, self.shore))

    def test_modifiers_go_with_the_word_they_depend_on(self):
        # "The big dog sees the bank." in VOS: the big dog stays together, in its native order.
        self.grammar.word_order = WordOrder.VOS
        sentence = self.translate(AnalyzedSentence("The big dog sees the bank.", (
            the(2), word("big", "ADJ", BIG, head=2), word("dog", "NOUN", DOG, role=Role.SUBJECT, head=3),
            word("sees", "VERB", SEE, role=Role.VERB, lemma="see"), the(5), word("bank", "NOUN", RIVER_BANK, role=Role.OBJECT, head=3),
            word(".", "PUNCT", head=3)))).sentences[0]
        self.assertEqual(sentence.tokens, self.words(self.sees, self.shore, self.big, self.dog))

    def test_a_sentence_without_an_object(self):
        swims = self.entry("nata", "swim", SWIM, self.verb)
        self.grammar.word_order = WordOrder.VSO
        sentence = self.translate(AnalyzedSentence("The dog swims.", (
            the(1), word("dog", "NOUN", DOG, role=Role.SUBJECT, head=2), word("swims", "VERB", SWIM, role=Role.VERB, lemma="swim"),
            full_stop()))).sentences[0]
        self.assertEqual(sentence.tokens, self.words(swims, self.dog))

    def test_punctuation_at_either_end_stays_and_inside_is_dropped(self):
        self.grammar.word_order = WordOrder.SVO
        sentence = self.translate(AnalyzedSentence("¿Dog, sees bank?", (
            word("¿", "PUNCT", head=3), word("Dog", "NOUN", DOG, role=Role.SUBJECT, head=3), word(",", "PUNCT", head=1),
            word("sees", "VERB", SEE, role=Role.VERB), word("bank", "NOUN", RIVER_BANK, role=Role.OBJECT, head=3),
            word("?", "PUNCT", head=3)))).sentences[0]
        self.assertEqual(sentence.tokens, (PunctuationToken("¿"), WordToken(self.dog.id), WordToken(self.sees.id), WordToken(self.shore.id),
                                           PunctuationToken("?")))
        self.assertEqual([t.text for t in sentence.dropped], [","])

    # Sentences in Texts.

    def test_the_result_saves_in_a_text_as_a_real_sentence(self):
        translation = self.translate(dog_sees_bank(RIVER_BANK), dog_sees_bank(MONEY_BANK), text="The dog sees the bank. The dog sees the bank.")
        story = self.language.texts.add("Story")
        added = translation.add_to(story)
        self.assertEqual(story.sentences, added)
        self.assertEqual(self.language.texts.spell(added[0]).text(), "kani riva mira.")
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0].texts.get(story.id)
        self.assertEqual([(s.tokens, s.translation) for s in loaded.sentences],
                         [(self.words(self.dog, self.shore, self.sees), "The dog sees the bank."),
                          (self.words(self.dog, self.treasury, self.sees), "The dog sees the bank.")])

    def test_a_sentence_can_go_in_at_an_index(self):
        story = self.language.texts.add("Story")
        first = story.add_sentence([], "First.")
        translation = self.translate(dog_sees_bank(RIVER_BANK), dog_sees_bank(MONEY_BANK))
        translation.add_to(story, 0)
        self.assertEqual([s.translation for s in story.sentences], ["The dog sees the bank.", "The dog sees the bank.", "First."])
        self.assertIs(story.sentences[2], first)

    def test_a_sentence_with_a_gap_still_saves(self):
        sentence = self.translate(AnalyzedSentence("Dogs see rivers.", (
            word("Dogs", "NOUN", DOG, role=Role.SUBJECT, head=1, lemma="dog"), word("see", "VERB", SEE, role=Role.VERB),
            word("rivers", "NOUN", RIVER, role=Role.OBJECT, head=1, lemma="river"), full_stop()))).sentences[0]
        story = self.language.texts.add("Story")
        sentence.add_to(story)
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0].texts.get(story.id)
        self.assertEqual(loaded.sentences[0].tokens, (WordToken(self.dog.id), UnknownWordToken("river"), WordToken(self.sees.id),
                                                      PunctuationToken(".")))

    # Inflection through Universal Dependencies features.

    def inflect(self):
        # Nouns mark number with a plural -s, and verbs mark tense with a past -ta, like the Paradigm tests in test_inflection.py.
        self.number = self.grammar.add_category("number", [self.noun])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        for values, form in (([self.plural], "s"), ([self.past], "ta")):
            affix = self.lexicon.add(form, [form])
            self.lexicon.set_morpheme_role(affix, MorphemeRole.AFFIX, AffixType.SUFFIX)
            part_of_speech = self.noun if values[0] is self.plural else self.verb
            self.grammar.add_inflection_rule(self.grammar.default_inflection_class(part_of_speech), values, affix)

    def dogs_saw_banks(self, dogs: dict[str, str], saw: dict[str, str], banks: dict[str, str]) -> AnalyzedSentence:
        return AnalyzedSentence("The dogs saw the banks.", (
            the(1), word("dogs", "NOUN", DOG, role=Role.SUBJECT, head=2, lemma="dog", features=dogs),
            word("saw", "VERB", SEE, role=Role.VERB, lemma="see", features=saw),
            the(4), word("banks", "NOUN", RIVER_BANK, role=Role.OBJECT, head=2, lemma="bank", features=banks), full_stop()))

    def test_plural_and_past_tense_come_out_inflected(self):
        self.inflect()
        sentence = self.translate(self.dogs_saw_banks({"Number": "Plur"}, {"Tense": "Past", "VerbForm": "Fin"}, {"Number": "Plur"})).sentences[0]
        self.assertEqual(sentence.tokens, (WordToken(self.dog.id, (self.plural.id,)), WordToken(self.shore.id, (self.plural.id,)),
                                           WordToken(self.sees.id, (self.past.id,)), PunctuationToken(".")))
        self.assertEqual(sentence.losses, ())
        # The core renders the inflected Forms, and the Sentence saves like any other.
        story = self.language.texts.add("Story")
        added = sentence.add_to(story)
        self.assertEqual(self.language.texts.spell(added).text(), "kanis rivas mirata.")
        self.project.save(self.file)
        self.assertEqual(Project.load(self.file).languages[0].texts.get(story.id).sentences[0].tokens, sentence.tokens)

    def test_singular_and_present_use_those_values(self):
        self.inflect()
        sentence = self.translate(self.dogs_saw_banks({"Number": "Sing"}, {"Tense": "Pres"}, {})).sentences[0]
        self.assertEqual([w.value_ids for w in sentence.words], [(self.singular.id,), (self.present.id,), (self.singular.id,)])

    def test_an_unmarked_category_uses_its_first_value(self):
        # The native word doesn't say, so the cell takes the Category's first Value, and that's no loss.
        self.inflect()
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual(sentence.tokens[0], WordToken(self.dog.id, (self.singular.id,)))
        self.assertEqual(sentence.losses, ())
        sentence.add_to(self.language.texts.add("Story"))

    def test_a_feature_the_language_has_no_category_for_is_dropped_quietly(self):
        self.inflect()
        # Gender isn't marked at all, and number is marked on nouns but not on verbs, so the verb's agreement goes too.
        sentence = self.translate(self.dogs_saw_banks({"Number": "Plur", "Gender": "Masc", "Typo": "Yes"},
                                                      {"Tense": "Past", "Number": "Plur", "Person": "3"}, {})).sentences[0]
        self.assertEqual([w.value_ids for w in sentence.words], [(self.plural.id,), (self.past.id,), (self.singular.id,)])
        self.assertEqual(sentence.losses, ())

    def test_a_word_that_does_not_inflect_ignores_its_features(self):
        sentence = self.translate(self.dogs_saw_banks({"Number": "Plur"}, {"Tense": "Past"}, {"Number": "Plur"})).sentences[0]
        self.assertEqual(sentence.tokens, self.words(self.dog, self.shore, self.sees))
        self.assertEqual(sentence.losses, ())

    def test_a_feature_the_cell_cannot_express_is_reported(self):
        self.inflect()
        sentence = self.translate(self.dogs_saw_banks({"Number": "Dual"}, {"Tense": "Fut"}, {"Number": "Plur"})).sentences[0]
        # The cells fall back to the first Values, and the rest of the sentence still inflects.
        self.assertEqual([w.value_ids for w in sentence.words], [(self.singular.id,), (self.present.id,), (self.plural.id,)])
        self.assertEqual([(l.token.text, l.feature, l.value, l.category, l.used) for l in sentence.losses],
                         [("dogs", "Number", "Dual", self.number, self.singular), ("saw", "Tense", "Fut", self.tense, self.present)])
        self.assertEqual(sentence.words[0].lost, sentence.losses[:1])
        self.assertEqual(str(sentence.losses[0]), '"dogs" is Number=Dual, but its number can only be singular here')
        # A feature value the table has no row for is lost the same way, since the Language does have a Category for it.
        sentence = self.translate(self.dogs_saw_banks({}, {"Tense": "Pqp"}, {})).sentences[0]
        self.assertEqual([(l.feature, l.value) for l in sentence.losses], [("Tense", "Pqp")])

    def test_losses_are_listed_for_the_whole_translation(self):
        self.inflect()
        translation = self.translate(self.dogs_saw_banks({"Number": "Dual"}, {}, {}), self.dogs_saw_banks({}, {}, {"Number": "Dual"}))
        self.assertEqual([l.token.text for l in translation.losses], ["dogs", "banks"])

    def test_two_features_in_one_category_lose_the_second(self):
        tense_aspect = self.grammar.add_category("tense-aspect", [self.verb])
        past = self.grammar.add_value(tense_aspect, "past")
        self.grammar.add_value(tense_aspect, "perfective")
        sentence = self.translate(self.dogs_saw_banks({}, {"Tense": "Past", "Aspect": "Perf"}, {})).sentences[0]
        self.assertEqual(sentence.words[1].value_ids, (past.id,))
        self.assertEqual([(l.feature, l.value, l.used) for l in sentence.losses], [("Aspect", "Perf", past)])

    def test_values_match_by_abbreviation_or_by_name(self):
        number = self.grammar.add_category("count", [self.noun])
        self.grammar.add_value(number, "one", "SG")
        many = self.grammar.add_value(number, "many", "pl")
        aspect = self.grammar.add_category("aspect", [self.verb])
        self.grammar.add_value(aspect, "simple", "")
        # A custom abbreviation still matches by its name's Leipzig one, and UD's Perf takes the perfect when there's no perfective.
        perfect = self.grammar.add_value(aspect, "perfect", "XX")
        sentence = self.translate(self.dogs_saw_banks({"Number": "Plur"}, {"Aspect": "Perf"}, {})).sentences[0]
        self.assertEqual([w.value_ids[0] for w in sentence.words[:2]], [many.id, perfect.id])

    def test_a_different_table(self):
        self.inflect()
        mapping = FeatureMapping({"Number": {"Plur": ("PL",)}})
        dogs = word("dogs", "NOUN", DOG, lemma="dog", features={"Number": "Plur", "Tense": "Past"})
        cell, lost = mapping.cell(self.grammar.paradigm(self.dog), dogs)
        self.assertEqual(cell.value_ids if cell else None, (self.plural.id,))
        self.assertEqual(lost, ())
        # Without a row for Number, the number Category isn't for any feature, so plural is dropped quietly.
        cell, lost = FeatureMapping({}).cell(self.grammar.paradigm(self.dog), dogs)
        self.assertEqual((cell.value_ids if cell else None, lost), ((self.singular.id,), ()))

    def test_a_paragraph_gives_a_sentence_each_and_blank_text_none(self):
        self.assertEqual(len(self.translate(dog_sees_bank(RIVER_BANK), dog_sees_bank(MONEY_BANK)).sentences), 2)
        self.assertEqual(self.translator.translate_forward("   ").sentences, ())

    def test_it_sees_lexicon_edits_made_after_it_was_made(self):
        self.lexicon.clear_concept_reference(self.shore, self.shore.definitions[0])
        sentence = self.translate(dog_sees_bank(RIVER_BANK)).sentences[0]
        self.assertEqual([g.sense for g in sentence.gaps], [RIVER_BANK])

class TestSubProjectBoundary(unittest.TestCase):
    def test_the_core_never_imports_the_translator(self):
        # Only the app shell may, to put the Translator page in the sidebar (ADR 0007).
        importing = re.compile(r"^\s*(from|import)\s+translator\b", re.MULTILINE)
        src = Path(SRC)
        offenders = [str(file.relative_to(src)) for file in src.rglob("*.py")
                     if file.parts[len(src.parts)] != "translator" and file.name != "main.py"
                     and importing.search(file.read_text(encoding="utf-8"))]
        self.assertEqual(offenders, [])

if __name__ == "__main__":
    unittest.main()
