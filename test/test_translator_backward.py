# test/test_translator_backward.py
#
# Back-translation (#279): a Sentence in a Language back into native-language text, as a gloss line and a free translation.
# The forward Translator's tests are in test_translator.py, and the Interlinear Gloss's own in test_interlinear.py.

import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import WordOrder
from lexicon import AffixType, ConceptSource, MorphemeRole
from senses import Sense
from texts import PunctuationToken, UnknownWordToken, WordToken
from translator import AnalyzedSentence, AnalyzedToken, FixedAnalyzer, GlossLineRealizer, Role, Translator
from wordweaver_project import Project

class TestBackTranslation(unittest.TestCase):
    def setUp(self):
        # A small fixed Language, like test_interlinear.py's. Nouns mark number with the suffix -i, and verbs mark tense with -ta for
        # the past, and agree in number with -nu for the plural.
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        self.grammar = self.language.grammar
        self.text = self.language.texts.add("Story")
        self.grammar.word_order = WordOrder.SOV

        self.noun = self.grammar.add_part_of_speech("noun")
        self.number = self.grammar.add_category("number", [self.noun])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.noun), [self.plural], self.affix("i", "PL"))

        self.verb = self.grammar.add_part_of_speech("verb")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.future = self.grammar.add_value(self.tense, "future")
        self.verb_number = self.grammar.add_category("verb number", [self.verb])
        self.verb_singular = self.grammar.add_value(self.verb_number, "singular")
        self.verb_plural = self.grammar.add_value(self.verb_number, "plural")
        verbs = self.grammar.default_inflection_class(self.verb)
        self.grammar.add_inflection_rule(verbs, [self.past], self.affix("ta", "PST"))
        self.grammar.add_inflection_rule(verbs, [self.verb_plural], self.affix("nu", "PL"))

        self.adjective = self.grammar.add_part_of_speech("adjective")
        self.pronoun = self.grammar.add_part_of_speech("pronoun")
        self.cat = self.entry("ʃat", "cat", self.noun)
        self.dog = self.entry("kani", "dog", self.noun)
        self.child = self.entry("pupo", "child", self.noun)
        self.owl = self.entry("uhu", "owl", self.noun)
        self.see = self.entry("mira", "see", self.verb)
        self.chase = self.entry("kasa", "chase", self.verb)
        self.big = self.entry("gran", "big", self.adjective)
        self.she = self.entry("ela", "she", self.pronoun)
        self.translator = Translator(self.language, FixedAnalyzer())

    def affix(self, form, gloss):
        affix = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(affix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return affix

    def entry(self, form, gloss, part_of_speech):
        entry = self.lexicon.add(form, [gloss])
        self.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def noun_token(self, entry, *values):
        return WordToken(entry.id, tuple(v.id for v in values) or (self.singular.id,))

    def verb_token(self, entry, tense=None, number=None):
        return WordToken(entry.id, ((tense or self.present).id, (number or self.verb_singular).id))

    def sentence(self, *tokens, translation=""):
        return self.text.add_sentence(tokens, translation)

    def back(self, *tokens, **kwargs):
        return self.translator.translate_back(self.sentence(*tokens), **kwargs)

    def lines(self, *tokens, **kwargs) -> tuple[str, str]:
        result = self.back(*tokens, **kwargs)
        return result.gloss_line, result.free_translation

    # Word Order.

    def test_an_inflected_sov_sentence(self):
        self.assertEqual(self.lines(self.noun_token(self.cat, self.plural), self.noun_token(self.dog), self.verb_token(self.see, self.past, self.verb_plural),
                                    PunctuationToken(".")),
                         ("cat-PL dog.SG see-PST-PL", "The cats saw the dog."))

    def test_an_inflected_svo_sentence(self):
        self.grammar.word_order = WordOrder.SVO
        self.assertEqual(self.lines(self.noun_token(self.cat), self.verb_token(self.chase), self.noun_token(self.dog, self.plural),
                                    PunctuationToken(".")),
                         ("cat.SG chase.PRS.SG dog-PL", "The cat chases the dogs."))

    def test_the_same_sentence_in_every_word_order_reads_the_same(self):
        phrases = {"S": self.noun_token(self.dog, self.plural), "V": self.verb_token(self.see, self.past, self.verb_plural), "O": self.noun_token(self.cat)}
        for order in (WordOrder.SOV, WordOrder.SVO, WordOrder.VSO, WordOrder.VOS, WordOrder.OVS, WordOrder.OSV):
            with self.subTest(order=order):
                self.grammar.word_order = order
                result = self.back(*(phrases[c] for c in order.name), PunctuationToken("."))
                self.assertEqual(result.free_translation, "The dogs saw the cat.")
                self.assertEqual([w.role for w in result.words], [Role(c) for c in order.name])

    def test_the_gloss_line_keeps_the_sentences_own_order(self):
        # Only the free translation is in the native order.
        gloss, free = self.lines(self.noun_token(self.dog), self.noun_token(self.cat), self.verb_token(self.chase), PunctuationToken("."))
        self.assertEqual(gloss, "dog.SG cat.SG chase.PRS.SG")
        self.assertEqual(free, "The dog chases the cat.")

    def test_a_sentence_with_no_object(self):
        self.assertEqual(self.lines(self.noun_token(self.child, self.plural), self.verb_token(self.see, self.future, self.verb_plural))[1],
                         "The children will see.")

    def test_modifiers_go_before_their_noun(self):
        # gran comes after its noun in the Sentence, but English puts adjectives first.
        self.grammar.word_order = WordOrder.SVO
        self.assertEqual(self.lines(self.noun_token(self.dog), WordToken(self.big.id), self.verb_token(self.see), self.noun_token(self.owl, self.plural),
                                    PunctuationToken("?"))[1],
                         "The big dog sees the owls?")

    # Agreement, articles, and pronouns.

    def test_the_verb_agrees_with_its_subject_without_values_of_its_own(self):
        bare = self.entry("vola", "fly", self.adjective)
        self.grammar.set_part_of_speech(bare, self.grammar.add_part_of_speech("v"))
        self.assertEqual(self.lines(self.noun_token(self.owl, self.plural), WordToken(bare.id))[1], "The owls fly.")
        self.assertEqual(self.lines(self.noun_token(self.owl), WordToken(bare.id))[1], "The owl flies.")

    def test_an_indefinite_value_gets_a_or_an(self):
        definiteness = self.grammar.add_category("definiteness", [self.noun])
        definite = self.grammar.add_value(definiteness, "definite")
        indefinite = self.grammar.add_value(definiteness, "indefinite")
        self.assertEqual(indefinite.abbreviation, "INDF")
        self.assertEqual(self.lines(self.noun_token(self.dog, self.singular, indefinite), self.noun_token(self.owl, self.singular, indefinite),
                                    self.verb_token(self.see), PunctuationToken("."))[1],
                         "A dog sees an owl.")
        self.assertEqual(self.lines(self.noun_token(self.dog, self.plural, indefinite), self.noun_token(self.owl, self.singular, definite),
                                    self.verb_token(self.see, number=self.verb_plural), PunctuationToken("."))[1],
                         "Dogs see the owl.")

    def test_pronouns_get_no_article_and_take_their_object_form(self):
        self.assertEqual(self.lines(WordToken(self.she.id), self.noun_token(self.cat), self.verb_token(self.see, self.past))[1],
                         "She saw the cat.")
        self.assertEqual(self.lines(self.noun_token(self.cat), WordToken(self.she.id), self.verb_token(self.see))[1],
                         "The cat sees her.")

    def test_a_dropped_subject_comes_back_from_the_verbs_person(self):
        # In SOV, the one noun before the verb would be its subject, but a first person verb can't have the dog as one.
        person = self.grammar.add_category("person", [self.verb])
        first = self.grammar.add_value(person, "first person singular", "1SG")
        self.assertEqual(self.lines(self.noun_token(self.dog), WordToken(self.see.id, (self.present.id, self.verb_singular.id, first.id)),
                                    PunctuationToken("."))[1],
                         "I see the dog.")

    def test_a_gloss_with_more_than_one_word(self):
        out = self.entry("ekso", "come out", self.verb)
        result = self.back(self.noun_token(self.cat, self.plural), self.verb_token(out, self.past, self.verb_plural))
        self.assertEqual((result.gloss_line, result.free_translation), ("cat-PL come.out-PST-PL", "The cats came out."))

    # Sentences whose order can't be worked out.

    def test_a_sentence_with_no_verb_keeps_its_order(self):
        result = self.back(WordToken(self.big.id), self.noun_token(self.cat, self.plural), PunctuationToken("!"))
        self.assertEqual((result.gloss_line, result.free_translation), ("big cat-PL", "Big cats!"))
        self.assertEqual([w.role for w in result.words], [Role.OTHER, Role.OTHER])

    def test_a_free_word_order_keeps_the_sentences_order(self):
        self.grammar.word_order = WordOrder.FREE
        self.assertEqual(self.lines(self.noun_token(self.dog), self.verb_token(self.see, self.past), PunctuationToken("."))[1], "Dog saw.")

    def test_an_unknown_word_is_glossed_as_typed_and_read_as_a_noun(self):
        # Like a Lexical Gap the forward Translator left in the Sentence.
        result = self.back(self.noun_token(self.dog), UnknownWordToken("river"), self.verb_token(self.see), PunctuationToken("."))
        self.assertEqual((result.gloss_line, result.free_translation), ("dog.SG ? see.PRS.SG", "The dog sees the river."))
        self.assertFalse(result.is_complete)

    def test_an_empty_sentence(self):
        result = self.back()
        self.assertEqual((result.gloss_line, result.free_translation, result.words), ("", "", ()))
        self.assertFalse(result.fills_translation)

    # Other Gloss Languages and Realizers.

    def test_other_gloss_languages_fall_back_to_the_gloss_line(self):
        tokens = (self.noun_token(self.cat, self.plural), self.noun_token(self.dog), self.verb_token(self.see, self.past, self.verb_plural), PunctuationToken("."))
        self.assertEqual(self.lines(*tokens, gloss_language="fr"), ("cat-PL dog.SG see-PST-PL", "cat-PL dog.SG see-PST-PL"))
        self.assertEqual(self.lines(*tokens, gloss_language="en-GB")[1], "The cats saw the dog.")

    def test_a_realizer_can_be_swapped_in(self):
        class Shouting:
            def realize(self, words, ending):
                return " ".join(w.lemma.upper() for w in words) + ending
        result = self.back(self.noun_token(self.cat), self.verb_token(self.see), PunctuationToken("."), realizer=Shouting())
        self.assertEqual(result.free_translation, "CAT SEE.")
        result = self.back(self.noun_token(self.cat), self.verb_token(self.see), realizer=GlossLineRealizer())
        self.assertEqual(result.free_translation, "cat.SG see.PRS.SG")

    # Filling the Sentence's free translation.

    def test_filling_writes_the_free_translation_into_the_sentence(self):
        sentence = self.sentence(self.noun_token(self.cat, self.plural), self.verb_token(self.see, self.past, self.verb_plural), PunctuationToken("."))
        result = self.translator.translate_back(sentence)
        self.assertEqual(sentence.translation, "")
        self.assertTrue(result.fills_translation)
        result.fill(self.text)
        self.assertEqual(sentence.translation, "The cats saw.")
        self.assertFalse(self.translator.translate_back(sentence).fills_translation)
        self.assertRaises(KeyError, result.fill, self.language.texts.add("Other"))

    def test_a_forward_translation_reads_back_the_same(self):
        dog, see, bank = (Sense(ConceptSource.OPEN_ENGLISH_WORDNET, f"test-0000000{i}-{p}", (lemma,), p, lemma)
                          for i, (lemma, p) in enumerate((("dog", "n"), ("see", "v"), ("bank", "n")), 1))
        shore = self.entry("riva", "bank", self.noun)
        for entry, sense in ((self.dog, dog), (self.see, see), (shore, bank)):
            self.lexicon.set_concept_reference(entry, entry.definitions[0], sense.reference)
        analyzer = FixedAnalyzer({"The dog sees the bank.": [AnalyzedSentence("The dog sees the bank.", (
            AnalyzedToken("The", "the", "DET", head=1), AnalyzedToken("dog", "dog", "NOUN", role=Role.SUBJECT, head=2, senses=(dog,)),
            AnalyzedToken("sees", "see", "VERB", role=Role.VERB, senses=(see,)), AnalyzedToken("the", "the", "DET", head=4),
            AnalyzedToken("bank", "bank", "NOUN", role=Role.OBJECT, head=2, senses=(bank,)), AnalyzedToken(".", ".", "PUNCT", head=2)))]})
        translator = Translator(self.language, analyzer)
        sentence = translator.translate_forward("The dog sees the bank.").sentences[0].add_to(self.text)
        self.text.set_translation(sentence, "")
        result = translator.translate_back(sentence)
        self.assertEqual((result.gloss_line, result.free_translation), ("dog.SG bank.SG see.PRS.SG", "The dog sees the bank."))

if __name__ == "__main__":
    unittest.main()
