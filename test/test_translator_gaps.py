# test/test_translator_gaps.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import WordOrder
from lexicon import AffixType, Form, MorphemeRole
from texts import PunctuationToken, UnknownWordToken, WordToken
from translator import AnalyzedSentence, FixedAnalyzer, Role, Translator
from wordweaver_project import Project
from test.test_translator import DOG, RIVER, RIVER_BANK, SEE, full_stop, oewn, the, word  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.

LAKE = oewn("test-00000005-n", "lake", "n", "a body of water surrounded by land")

def dog_sees(noun: str, *senses) -> AnalyzedSentence:
    # "The dog sees the <noun>.", with the noun's candidate senses.
    return AnalyzedSentence(f"The dog sees the {noun}.", (
        the(1), word("dog", "NOUN", DOG, role=Role.SUBJECT, head=2), word("sees", "VERB", SEE, role=Role.VERB, lemma="see"),
        the(4), word(noun, "NOUN", *senses, role=Role.OBJECT, head=2), full_stop()))

class TestLexicalGaps(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["p", "t", "k", "m", "n", "l", "a", "i", "u"])
        self.language.phonotactics.add_syllable_structure("CV")
        self.lexicon = self.language.lexicon
        self.grammar = self.language.grammar
        self.grammar.word_order = WordOrder.SOV
        self.noun = self.grammar.add_part_of_speech("noun")
        self.dog = self.entry("kani", "dog", DOG)
        self.sees = self.entry("mila", "see", SEE)
        self.shore = self.entry("lipa", "bank", RIVER_BANK)
        self.analyzer = FixedAnalyzer()
        self.analyzer.add("river", dog_sees("river", RIVER))
        self.translator = Translator(self.language, self.analyzer)

    def tearDown(self):
        self.temp_dir.cleanup()

    def entry(self, form, gloss, sense):
        entry = self.lexicon.add(Form.parse(form, self.language.inventory.symbols), [gloss])
        self.lexicon.set_concept_reference(entry, entry.definitions[0], sense.reference)
        return entry

    def river_gap(self):
        gaps = self.translator.translate_forward("river").gaps
        self.assertEqual(len(gaps), 1)
        return gaps[0]

    def assert_translates_with(self, entry):
        sentence = self.translator.translate_forward("river").sentences[0]
        self.assertEqual(sentence.gaps, ())
        self.assertEqual(sentence.tokens, (WordToken(self.dog.id), WordToken(entry.id), WordToken(self.sees.id), PunctuationToken(".")))

    # Reporting.

    def test_gaps_are_reported_with_their_word_and_sense(self):
        self.analyzer.add("text", dog_sees("rivers", RIVER), dog_sees("lake", LAKE), dog_sees("bank", RIVER_BANK))
        translation = self.translator.translate_forward("text")
        self.assertEqual([(g.text, g.lemma, g.sense) for g in translation.gaps], [("rivers", "rivers", RIVER), ("lake", "lake", LAKE)])
        self.assertEqual([len(s.gaps) for s in translation.sentences], [1, 1, 0])

    # Coining a word.

    def test_coining_a_word_uses_the_word_generator(self):
        before = len(self.lexicon)
        match = self.translator.fill_gap(self.river_gap(), seed=7)
        self.assertEqual(len(self.lexicon), before + 1)
        self.assertIs(self.lexicon.get(match.entry.id), match.entry)
        self.assertEqual(match.entry.definitions, [match.definition])
        self.assertEqual(match.definition.glosses, ("river",))
        self.assertEqual(match.definition.concept_reference, RIVER.reference)
        # A real Form that passes the Phonotactics and isn't one the Lexicon has.
        self.assertTrue(match.entry.form)
        self.assertEqual(self.language.phonotactics.check(match.entry.form), [])
        self.assertEqual(self.lexicon.homophones_of(match.entry.form, exclude=match.entry), [])
        self.assert_translates_with(match.entry)

    def test_the_seed_makes_the_coined_form_repeatable(self):
        expected = self.language.generate_forms(1, (2, 2), seed=3)[0]
        match = self.translator.fill_gap(self.river_gap(), syllables=(2, 2), seed=3)
        self.assertEqual(match.entry.form, expected)

    def test_coining_with_a_typed_form_and_part_of_speech(self):
        match = self.translator.fill_gap(self.river_gap(), form="lumi", part_of_speech=self.noun)
        self.assertEqual(match.entry.form, Form(["l", "u", "m", "i"]))
        self.assertEqual(match.entry.part_of_speech_id, self.noun.id)
        self.assert_translates_with(match.entry)

    def test_coining_with_an_empty_form_makes_an_unfinished_entry(self):
        match = self.translator.fill_gap(self.river_gap(), form=Form())
        self.assertTrue(match.entry.is_unfinished)
        self.assertEqual(self.lexicon.unfinished(), [match.entry])
        # The sense isn't missing any more, only the Form, so it isn't a gap.
        self.assert_translates_with(match.entry)

    def test_a_filled_gap_cant_be_coined_again(self):
        gap = self.river_gap()
        self.translator.fill_gap(gap, seed=1)
        before = len(self.lexicon)
        with self.assertRaises(ValueError):
            self.translator.fill_gap(gap, seed=2)
        self.assertEqual(len(self.lexicon), before)

    def test_coining_adds_nothing_when_the_word_generator_cant_make_a_form(self):
        self.language.phonotactics.remove_syllable_structure(self.language.phonotactics.syllable_structures[0])
        before = len(self.lexicon)
        with self.assertRaises(ValueError):
            self.translator.fill_gap(self.river_gap())
        self.assertEqual(len(self.lexicon), before)
        self.assertEqual(len(self.translator.translate_forward("river").gaps), 1)

    # Reusing an Entry.

    def test_reusing_an_entry_adds_a_definition(self):
        match = self.translator.fill_gap(self.river_gap(), self.shore)
        self.assertIs(match.entry, self.shore)
        self.assertEqual(self.shore.definitions[1], match.definition)
        self.assertEqual(match.definition.glosses, ("river",))
        self.assertEqual(match.definition.concept_reference, RIVER.reference)
        # Its first Definition, "bank", is left as it was.
        self.assertEqual(self.shore.definitions[0].concept_reference, RIVER_BANK.reference)
        self.assert_translates_with(self.shore)

    def test_reusing_an_entry_twice_changes_nothing(self):
        gap = self.river_gap()
        first = self.translator.fill_gap(gap, self.shore)
        second = self.translator.fill_gap(gap, self.shore)
        self.assertIs(second.definition, first.definition)
        self.assertEqual(len(self.shore.definitions), 2)

    def test_a_second_entry_can_reuse_a_filled_gap_as_a_synonym(self):
        gap = self.river_gap()
        coined = self.translator.fill_gap(gap, seed=1)
        self.translator.fill_gap(gap, self.shore)
        sentence = self.translator.translate_forward("river").sentences[0]
        # Synonyms go in Lexicon order, and the bank Entry was there first.
        self.assertEqual(sentence.words[2].entry, self.shore)
        self.assertEqual([m.entry for m in sentence.words[2].others], [coined.entry])

    def test_an_affix_cant_fill_a_gap(self):
        suffix = self.entry("ta", "small", LAKE)
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        with self.assertRaises(ValueError):
            self.translator.fill_gap(self.river_gap(), suffix)
        self.assertEqual(len(suffix.definitions), 1)

    def test_an_entry_from_another_language_cant_fill_a_gap(self):
        other = self.project.add_language("Other").lexicon.add("pa", ["water"])
        with self.assertRaises(KeyError):
            self.translator.fill_gap(self.river_gap(), other)

    def test_a_form_is_only_for_coining(self):
        with self.assertRaises(ValueError):
            self.translator.fill_gap(self.river_gap(), self.shore, form="lumi")
        with self.assertRaises(ValueError):
            self.translator.fill_gap(self.river_gap(), self.shore, part_of_speech=self.noun)
        self.assertEqual(len(self.shore.definitions), 1)

    # Saving.

    def test_a_filled_gap_saves(self):
        story = self.language.texts.add("Story")
        self.translator.translate_forward("river").sentences[0].add_to(story)
        coined = self.translator.fill_gap(self.river_gap(), seed=5)
        self.translator.translate_forward("river").sentences[0].add_to(story)
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0]
        entry = loaded.lexicon.get(coined.entry.id)
        assert entry is not None
        self.assertEqual(entry.form, coined.entry.form)
        self.assertEqual((entry.definitions[0].glosses, entry.definitions[0].concept_reference), (("river",), RIVER.reference))
        # The Sentence from before the gap was filled keeps its Unknown Word, and the one after has the word.
        sentences = loaded.texts.get(story.id).sentences
        self.assertEqual(sentences[0].tokens[1], UnknownWordToken("river"))
        self.assertEqual(sentences[1].tokens[1], WordToken(coined.entry.id))

if __name__ == "__main__":
    unittest.main()
