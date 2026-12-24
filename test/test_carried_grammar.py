# test/test_carried_grammar.py
#
# Carried Texts follow Grammatical Changes (#125): after a Grammaticalization, Reanalysis, or Fusion, a carried Sentence's words use the
# daughter's Morphemes and Paradigm cells, and a word the app can't map is flagged, like one with no inherited Entry.

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from carried_texts import grammaticalized_words, inherited_entries
from interlinear import interlinear_gloss
from lexicon import AffixType, MorphemeRole
from reanalysis import ReanalysedPart
from texts import PunctuationToken, UnknownWordToken, WordToken
from wordweaver_project import LanguageKind, Project

class CarriedGrammarCase(unittest.TestCase):
    """A small fixed Proto-Language: verbs mark Tense with a past -ta and Number with a plural -pi, written ed-ta-pi,
    nouns mark Number with the same -pi. There's a verb kot 'go', a verb ed 'eat', a noun fot 'foot', and a noun amfo 'apron'.
    The daughter has no Sound Changes, so each test only sees the Grammatical Change it adds."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["f", "k", "t", "d", "p", "m", "o", "a", "e", "i"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("Noun")
        self.verb = grammar.add_part_of_speech("Verb")
        self.tense = grammar.add_category("Tense", [self.verb])
        self.present = grammar.add_value(self.tense, "present", "PRS")
        self.past = grammar.add_value(self.tense, "past", "PST")
        self.number = grammar.add_category("Number", [self.noun, self.verb])
        self.singular = grammar.add_value(self.number, "singular", "SG")
        self.plural = grammar.add_value(self.number, "plural", "PL")
        self.past_suffix = self.affix("ta", "PST")
        self.plural_suffix = self.affix("pi", "PL")
        verbs, nouns = grammar.default_inflection_class(self.verb), grammar.default_inflection_class(self.noun)
        grammar.add_inflection_rule(verbs, [self.past], self.past_suffix)
        grammar.add_inflection_rule(verbs, [self.plural], self.plural_suffix)
        grammar.add_inflection_rule(nouns, [self.plural], self.plural_suffix)
        self.go = self.word("kot", "go", self.verb)
        self.eat = self.word("ed", "eat", self.verb)
        self.foot = self.word("fot", "foot", self.noun)
        self.apron = self.word("amfo", "apron", self.noun)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.story = self.proto.texts.add("Story")
        self.proto.texts.set_carried(self.story)

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return entry

    def word(self, form: str, gloss: str, part_of_speech):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def say(self, *tokens):
        """Add a Sentence to the parent's Story."""
        return self.story.add_sentence(tokens)

    def carried(self, daughter=None):
        """The daughter's copy of the Story's Sentences."""
        copy = (daughter or self.daughter).texts.copy_of(self.story.id)
        assert copy is not None
        return list(copy.sentences)

    def inherited(self, entry):
        return inherited_entries(self.descents, self.link)[entry.id]

    def value(self, name: str):
        return next(v for c in self.daughter.grammar.categories for v in c.values if v.name == name)

    def gloss(self, sentence, language=None):
        """The daughter's Morpheme and Gloss lines for a Sentence, like ("ed-kot fot", "eat-FUT foot")."""
        gloss = interlinear_gloss(language or self.daughter, sentence, None)
        return gloss.morpheme_line, gloss.gloss_line

    def grammaticalize(self, notation="Grammaticalize kot > suffix = Tense: +future (FUT)"):
        return self.descents.add_grammaticalization(self.link, notation)

class TestGrammaticalization(CarriedGrammarCase):
    def test_the_word_and_its_host_become_one_word_with_the_new_affix(self):
        # fot ed kot: "the foot eats go", the parent's way of saying "the foot will eat".
        self.say(WordToken(self.foot.id, (self.singular.id,)), WordToken(self.eat.id, (self.present.id, self.singular.id)),
                 WordToken(self.go.id, (self.present.id, self.singular.id)), PunctuationToken("."))
        self.grammaticalize()
        report = self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        eat = self.inherited(self.eat)
        future, singular = self.value("future"), self.value("singular")
        self.assertEqual(sentence.tokens[1:], (WordToken(eat.id, (future.id, singular.id)), PunctuationToken(".")))
        self.assertEqual(self.gloss(sentence), ("fot ed-kot", "foot.SG eat.SG-FUT"))
        self.assertEqual(report.sentences_unmapped, ())

    def test_a_prefix_takes_the_word_after_it_and_a_suffix_the_word_before(self):
        self.say(WordToken(self.go.id, (self.present.id, self.singular.id)), WordToken(self.eat.id, (self.present.id, self.singular.id)))
        self.grammaticalize("Grammaticalize kot > prefix = Tense: +future (FUT)")
        self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        self.assertEqual(self.gloss(sentence), ("kot-ed", "FUT-eat.SG"))

    def test_a_suffix_takes_the_word_after_it_when_the_one_before_cant(self):
        # fot can't take a Tense, so kot goes onto ed after it.
        self.say(WordToken(self.foot.id, (self.singular.id,)), WordToken(self.go.id, (self.present.id, self.singular.id)),
                 WordToken(self.eat.id, (self.present.id, self.singular.id)))
        self.grammaticalize()
        self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        self.assertEqual(self.gloss(sentence), ("fot ed-kot", "foot.SG eat.SG-FUT"))

    def test_it_keeps_the_other_values_of_the_word(self):
        self.say(WordToken(self.eat.id, (self.present.id, self.plural.id)), WordToken(self.go.id, (self.present.id, self.plural.id)))
        self.grammaticalize()
        self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        self.assertEqual(self.gloss(sentence), ("ed-pi-kot", "eat-PL-FUT"))

    def test_an_existing_value_the_word_marked(self):
        # kot becomes a second past marker, which takes -ta's place in the Paradigm.
        self.say(WordToken(self.eat.id, (self.present.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.grammaticalize("Grammaticalize kot > suffix = Tense: past")
        self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        self.assertEqual(sentence.tokens, (WordToken(self.inherited(self.eat).id, (self.value("past").id, self.value("singular").id)),))
        self.assertEqual(self.gloss(sentence), ("ed-kot", "eat.SG-PST"))

    def test_the_word_on_its_own_stays_a_word(self):
        # With nothing next to it that takes a Tense, kot is the verb "go", which lives on next to the Affix.
        self.say(WordToken(self.foot.id, (self.singular.id,)), WordToken(self.go.id, (self.present.id, self.singular.id)), PunctuationToken("."))
        self.say(WordToken(self.go.id, (self.present.id, self.singular.id)), PunctuationToken("."), WordToken(self.eat.id, (self.present.id, self.singular.id)))
        self.grammaticalize()
        report = self.project.recalculate(self.daughter)
        first, second = self.carried()
        go = self.inherited(self.go)
        self.assertEqual(first.tokens[1], WordToken(go.id, (self.value("present").id, self.value("singular").id)))
        self.assertEqual(second.tokens[0], WordToken(go.id, (self.value("present").id, self.value("singular").id)))
        self.assertEqual(report.sentences_unmapped, ())

    def test_a_word_already_marked_for_the_category_is_flagged(self):
        # ed-ta kot: eat already has its past -ta, so kot can't be its future, and the app can't tell what it is.
        self.say(WordToken(self.eat.id, (self.past.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.grammaticalize()
        report = self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        self.assertEqual(sentence.tokens, (WordToken(self.inherited(self.eat).id, (self.value("past").id, self.value("singular").id)),
                                           UnknownWordToken("kot")))
        self.assertEqual(report.sentences_unmapped, (sentence,))
        # Flagged the same way as a word with no inherited Entry.
        gloss = interlinear_gloss(self.daughter, sentence, None)
        self.assertTrue(gloss.words[1].is_unknown)
        self.assertFalse(gloss.is_complete)
        # It's listed every time, like the Sentences a Word Order Shift couldn't reorder.
        again = self.project.recalculate(self.daughter)
        self.assertEqual(again.texts, ())
        self.assertEqual(again.sentences_unmapped, (sentence,))

    def test_a_host_with_no_cell_for_it_is_flagged(self):
        # The daughter loses the present after the Grammaticalization, so ed's word doesn't fit its Paradigm any more,
        # and there's no cell to put the future in.
        self.say(WordToken(self.eat.id, (self.present.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.grammaticalize()
        self.descents.add_category_change(self.link, "-Value Tense: present")
        report = self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        self.assertEqual(sentence.tokens[1], UnknownWordToken("kot"))
        self.assertEqual(report.sentences_unmapped, (sentence,))

    def test_turned_off_it_leaves_the_words_alone(self):
        self.say(WordToken(self.eat.id, (self.present.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        change = self.grammaticalize()
        change.enabled = False
        self.project.recalculate(self.daughter)
        [sentence] = self.carried()
        self.assertEqual(self.gloss(sentence), ("ed kot", "eat.PRS.SG go.PRS.SG"))
        self.assertEqual(grammaticalized_words(self.descents, self.link), [])
        # Turning it back on and Recalculating joins them.
        change.enabled = True
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.texts, (self.daughter.texts.copy_of(self.story.id),))
        self.assertEqual(self.gloss(self.carried()[0]), ("ed-kot", "eat.SG-FUT"))

    def test_a_hand_edited_sentence_is_kept(self):
        self.say(WordToken(self.eat.id, (self.present.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.project.recalculate(self.daughter)
        copy = self.daughter.texts.copy_of(self.story.id)
        assert copy is not None
        [sentence] = copy.sentences
        copy.set_translation(sentence, "It eats and goes.")
        self.grammaticalize()
        self.project.recalculate(self.daughter)
        self.assertEqual(self.gloss(self.carried()[0]), ("ed kot", "eat.PRS.SG go.PRS.SG"))

    def test_it_goes_on_down_the_family_and_round_trips(self):
        self.say(WordToken(self.eat.id, (self.past.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.say(WordToken(self.eat.id, (self.present.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.grammaticalize()
        self.project.recalculate(self.daughter)
        granddaughter = self.project.add_daughter(self.daughter, "Late Test")
        self.project.recalculate(granddaughter)
        copy = granddaughter.texts.copy_of(self.daughter.texts.copy_of(self.story.id).id)  # pyright: ignore[reportOptionalMemberAccess]
        assert copy is not None
        flagged, joined = copy.sentences
        self.assertEqual(self.gloss(joined, granddaughter), ("ed-kot", "eat.SG-FUT"))
        self.assertEqual(flagged.tokens[1], UnknownWordToken("kot"))
        self.project.save(self.file)
        project = Project.load(self.file)
        daughter = project.languages[1]
        copy = daughter.texts.copy_of(self.story.id)
        assert copy is not None
        self.assertEqual([s.tokens for s in copy.sentences], [s.tokens for s in self.carried()])
        self.assertTrue(project.recalculate(daughter).is_empty)

class TestReanalysis(CarriedGrammarCase):
    def test_carried_words_use_the_new_breakdown(self):
        # amfo 'apron' comes apart as am 'bread' + fo 'guard'.
        sentence = self.say(WordToken(self.apron.id, (self.plural.id,)), WordToken(self.eat.id, (self.present.id, self.plural.id)))
        self.assertEqual(self.gloss(sentence, self.proto), ("amfo-pi ed-pi", "apron-PL eat.PRS-PL"))
        self.project.recalculate(self.daughter)
        self.descents.add_reanalysis(self.link, self.apron, [2], [ReanalysedPart.root("bread"), ReanalysedPart.root("guard")])
        report = self.project.recalculate(self.daughter)
        apron = self.inherited(self.apron)
        self.assertIn(apron, report.breakdowns)
        [carried] = self.carried()
        self.assertEqual(carried.tokens[0], WordToken(apron.id, (self.value("plural").id,)))
        self.assertEqual(self.gloss(carried), ("am-fo-pi ed-pi", "bread-guard-PL eat.PRS-PL"))
        self.assertEqual(report.sentences_unmapped, ())

    def test_a_breakdown_that_keeps_one_of_the_parents_morphemes(self):
        # fotpi 'feet', with no breakdown, is taken apart as a new Root fot and the parent's own plural -pi.
        word = self.proto.lexicon.add("fotpi", ["feet"])
        self.proto.grammar.set_part_of_speech(word, self.noun)
        sentence = self.say(WordToken(word.id, (self.singular.id,)))
        self.descents.add_reanalysis(self.link, word, [3], [ReanalysedPart.root("foot"), ReanalysedPart.keep(self.plural_suffix)])
        self.project.recalculate(self.daughter)
        [carried] = self.carried()
        self.assertEqual(carried.tokens, (WordToken(self.inherited(word).id, (self.value("singular").id,)),))
        self.assertEqual(self.gloss(carried), ("fot-pi", "foot-PL.SG"))
        self.assertEqual(self.gloss(sentence, self.proto)[0], "fotpi")

class TestFusion(CarriedGrammarCase):
    def test_carried_words_use_the_fused_affix(self):
        sentence = self.say(WordToken(self.foot.id, (self.plural.id,)), WordToken(self.eat.id, (self.past.id, self.plural.id)),
                            WordToken(self.eat.id, (self.past.id, self.singular.id)))
        self.assertEqual(self.gloss(sentence, self.proto), ("fot-pi ed-ta-pi ed-ta", "foot-PL eat-PST-PL eat.SG-PST"))
        self.descents.add_fusion(self.link, self.past_suffix, self.plural_suffix)
        report = self.project.recalculate(self.daughter)
        [fused] = self.descents.fused_affixes(self.daughter)
        [carried] = self.carried()
        eat = self.inherited(self.eat)
        self.assertEqual(carried.tokens[1], WordToken(eat.id, (self.value("past").id, self.value("plural").id)))
        cell = self.daughter.grammar.paradigm(eat).cell(carried.tokens[1].value_ids)  # pyright: ignore[reportAttributeAccessIssue]
        self.assertEqual([rule.affix_id for rule in cell.rules], [fused.affix.id])
        # The noun's -pi is left as it was, and -ta marks the past singular now.
        self.assertEqual(self.gloss(carried), ("fot-pi ed-tapi ed-ta", "foot-PL eat-PST.PL eat-PST.SG"))
        self.assertEqual(report.sentences_unmapped, ())

class TestAllThree(CarriedGrammarCase):
    def test_one_text_through_all_three_changes(self):
        # fot-pi ed-ta-pi, amfo, ed kot: "the feet ate, the apron will eat".
        self.say(WordToken(self.foot.id, (self.plural.id,)), WordToken(self.eat.id, (self.past.id, self.plural.id)), PunctuationToken(","),
                 WordToken(self.apron.id, (self.singular.id,)), WordToken(self.eat.id, (self.present.id, self.singular.id)),
                 WordToken(self.go.id, (self.present.id, self.singular.id)), PunctuationToken("."))
        self.descents.add_fusion(self.link, self.past_suffix, self.plural_suffix)
        self.descents.add_reanalysis(self.link, self.apron, [2], [ReanalysedPart.root("bread"), ReanalysedPart.root("guard")])
        self.grammaticalize()
        self.project.recalculate(self.daughter)
        [carried] = self.carried()
        self.assertEqual(self.gloss(carried), ("fot-pi ed-tapi am-fo ed-kot", "foot-PL eat-PST.PL bread-guard.SG eat.SG-FUT"))

if __name__ == '__main__':
    unittest.main()
