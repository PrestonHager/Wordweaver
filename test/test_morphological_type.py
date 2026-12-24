# test/test_morphological_type.py
#
# The app works out which Morphological Type a Language's Grammar looks like, and points out when it doesn't match the label,
# without ever changing the label itself (#126).

import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import MorphologicalType
from lexicon import AffixType, MorphemeRole
from morphological_type import mismatch_text, read_type, type_mismatch
from wordweaver_project import LanguageKind, Project

class MorphologicalTypeTestCase(unittest.TestCase):
    """A small Language with verbs that have Tense (present, past) and Number (singular, plural), and no rules yet."""

    def setUp(self):
        self.project = Project("Family")
        self.language = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.language.inventory.set_symbols(["k", "t", "p", "s", "m", "n", "a", "e", "i", "o"])
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        self.verb = self.grammar.add_part_of_speech("Verb")
        self.tense = self.grammar.add_category("Tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.number = self.grammar.add_category("Number", [self.verb])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.verbs = self.grammar.default_inflection_class(self.verb)
        for form in ("kata", "simo"):
            self.grammar.set_part_of_speech(self.lexicon.add(form, ["verb " + form]), self.verb)

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def read(self) -> MorphologicalType | None:
        reading = read_type(self.grammar, self.lexicon)
        return reading.type if reading is not None else None

    def test_not_enough_to_tell(self):
        # A Language that's just begun, with no Categories, rules or built words, gets no reading and so no hint.
        project = Project("Empty")
        language = project.add_language("New", LanguageKind.PROTO_LANGUAGE)
        language.inventory.set_symbols(["k", "a"])
        language.lexicon.add("ka", ["thing"])
        self.assertIsNone(read_type(language.grammar, language.lexicon))
        language.grammar.morphological_type = MorphologicalType.FUSIONAL
        self.assertIsNone(type_mismatch(language.grammar, language.lexicon))

    def test_isolating(self):
        # Categories with no rules: every word form is a bare Root.
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.type, MorphologicalType.ISOLATING)
        self.assertEqual(reading.morphemes_per_word, 1.0)
        self.assertIn("no Inflection rules", reading.reason)

    def test_isolating_with_one_rare_rule(self):
        # One suffix for one of five Cases leaves most forms bare: 1.2 Morphemes per word.
        noun = self.grammar.add_part_of_speech("Noun")
        case = self.grammar.add_category("Case", [noun])
        values = [self.grammar.add_value(case, name) for name in ("nominative", "accusative", "genitive", "dative", "locative")]
        self.grammar.remove_category(self.tense)
        self.grammar.remove_category(self.number)
        self.grammar.set_part_of_speech(self.lexicon.add("noma", ["name"]), noun)
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(noun), [values[-1]], self.affix("ne", "LOC"))
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.type, MorphologicalType.ISOLATING)
        self.assertAlmostEqual(reading.morphemes_per_word or 0, 1.2)
        self.assertIn("1.2 Morphemes", reading.reason)

    def test_agglutinative(self):
        # A past -ta and a plural -pi, one meaning each, stacking to kata-ta-pi.
        self.grammar.add_inflection_rule(self.verbs, [self.past], self.affix("ta", "PST"))
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("pi", "PL"))
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.type, MorphologicalType.AGGLUTINATIVE)
        self.assertEqual(reading.morphemes_per_word, 2.0)
        self.assertEqual((reading.rules, reading.fused_rules), (2, 0))
        # It matches the default label, so there's no hint.
        self.assertIs(self.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)
        self.assertIsNone(type_mismatch(self.grammar, self.lexicon))

    def test_agglutinative_without_inflecting_words(self):
        # Rules but no Entry of their Part of Speech still read as agglutinative, with no average to give.
        for entry in list(self.lexicon):
            self.lexicon.remove(entry)
        self.grammar.add_inflection_rule(self.verbs, [self.past], self.affix("ta", "PST"))
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.type, MorphologicalType.AGGLUTINATIVE)
        self.assertIsNone(reading.morphemes_per_word)

    def test_fusional(self):
        # One suffix per cell, each marking a Tense and a Number together.
        for values, form in (([self.present, self.singular], "o"), ([self.past, self.singular], "e"),
                             ([self.present, self.plural], "i"), ([self.past, self.plural], "a")):
            self.grammar.add_inflection_rule(self.verbs, values, self.affix(form, form.upper()))
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.type, MorphologicalType.FUSIONAL)
        self.assertEqual((reading.rules, reading.fused_rules), (4, 4))
        self.assertEqual(reading.reason, "All 4 of its Inflection rules mark more than one Value at once, or change the Root, "
                                         "like -o for present and singular.")
        mismatch = type_mismatch(self.grammar, self.lexicon)
        assert mismatch is not None
        self.assertEqual(mismatch_text(self.grammar, mismatch).split(". ")[0], "This Grammar looks fusional, but it's labelled agglutinative")
        # Reading it never sets the label.
        self.assertIs(self.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)
        self.grammar.morphological_type = MorphologicalType.FUSIONAL
        self.assertIsNone(type_mismatch(self.grammar, self.lexicon))

    def test_one_portmanteau_among_many_stays_agglutinative(self):
        # Under half the rules fused isn't enough.
        self.grammar.add_inflection_rule(self.verbs, [self.past], self.affix("ta", "PST"))
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("pi", "PL"))
        self.grammar.add_inflection_rule(self.verbs, [self.past, self.plural], self.affix("su", "PST.PL"), index=0)
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual((reading.type, reading.rules, reading.fused_rules), (MorphologicalType.AGGLUTINATIVE, 3, 1))
        # With one more fused rule, half of them are, which is enough.
        self.grammar.add_inflection_rule(self.verbs, [self.present, self.plural], self.affix("mo", "PRS.PL"), index=0)
        self.assertEqual(self.read(), MorphologicalType.FUSIONAL)

    def test_root_changes_count_as_fused(self):
        # a → o for the past, like sing → sang, plus a plural suffix.
        self.grammar.add_root_change_rule(self.verbs, [self.past], "a", "o")
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("pi", "PL"))
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.type, MorphologicalType.FUSIONAL)
        self.assertEqual(reading.reason, "1 of its 2 Inflection rules mark more than one Value at once, or change the Root, "
                                         "like a Root change for past.")

    def test_one_rule(self):
        self.grammar.add_inflection_rule(self.verbs, [self.past, self.plural], self.affix("ta", "PST.PL"))
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.reason, "Its one Inflection rule marks more than one Value at once, or changes the Root, "
                                         "like -ta for past and plural.")

    def test_polysynthetic(self):
        # Five Categories, each with its own suffix, stack up to 3.5 Morphemes per word on average.
        names = ["Person", "Mood", "Aspect"]
        for index, name in enumerate(names):
            category = self.grammar.add_category(name, [self.verb])
            self.grammar.add_value(category, "plain")
            marked = self.grammar.add_value(category, "marked")
            self.grammar.add_inflection_rule(self.verbs, [marked], self.affix("n" + "aei"[index], name[:3].upper()))
        self.grammar.add_inflection_rule(self.verbs, [self.past], self.affix("ta", "PST"))
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("pi", "PL"))
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual(reading.morphemes_per_word, 3.5)
        self.assertEqual(reading.type, MorphologicalType.POLYSYNTHETIC)
        self.assertIn("3.5 Morphemes each", reading.reason)

    def test_built_words_count_their_morphemes(self):
        # Words built from four Morphemes, with no Paradigm, read as polysynthetic; the Roots and Affixes alone don't count as words.
        self.grammar.remove_category(self.tense)
        self.grammar.remove_category(self.number)
        roots = [self.lexicon.add(form, [form]) for form in ("ka", "mi", "so")]
        for root in roots:
            self.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        suffix = self.affix("ne", "LOC")
        word = self.lexicon.add("kamisone", ["in the house of the hunt"])
        self.lexicon.set_morphemes(word, roots + [suffix])
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual((reading.type, reading.morphemes_per_word), (MorphologicalType.POLYSYNTHETIC, 4.0))

    def test_dead_rules_dont_count(self):
        # A rule whose Affix was made a Root never runs, so it isn't counted.
        suffix = self.affix("ta", "PST.PL")
        self.grammar.add_inflection_rule(self.verbs, [self.past, self.plural], suffix)
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("pi", "PL"))
        self.assertEqual(self.read(), MorphologicalType.FUSIONAL)
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.ROOT)
        reading = read_type(self.grammar, self.lexicon)
        assert reading is not None
        self.assertEqual((reading.type, reading.rules), (MorphologicalType.AGGLUTINATIVE, 1))

class FusionMismatchTestCase(unittest.TestCase):
    """A daughter labelled agglutinative that fuses its past -ta and plural -pi into -tapi gets the hint, and keeps its label."""

    def setUp(self):
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["k", "t", "p", "a", "i"])
        grammar = self.proto.grammar
        grammar.morphological_type = MorphologicalType.AGGLUTINATIVE
        verb = grammar.add_part_of_speech("Verb")
        tense = grammar.add_category("Tense", [verb])
        grammar.add_value(tense, "present")
        past = grammar.add_value(tense, "past")
        number = grammar.add_category("Number", [verb])
        grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        self.ta = self.proto.lexicon.add("ta", ["PST"])
        self.proto.lexicon.set_morpheme_role(self.ta, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.pi = self.proto.lexicon.add("pi", ["PL"])
        self.proto.lexicon.set_morpheme_role(self.pi, MorphemeRole.AFFIX, AffixType.SUFFIX)
        verbs = grammar.default_inflection_class(verb)
        grammar.add_inflection_rule(verbs, [past], self.ta)
        grammar.add_inflection_rule(verbs, [plural], self.pi)
        grammar.set_part_of_speech(self.proto.lexicon.add("kata", ["cut"]), verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def test_fusion_brings_the_hint(self):
        self.descents.recalculate(self.daughter)
        self.assertIs(self.daughter.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)
        self.assertIsNone(type_mismatch(self.daughter.grammar, self.daughter.lexicon))

        self.descents.add_fusion(self.link, self.ta, self.pi, "Fusion", "two Affixes merge into one")
        self.descents.recalculate(self.daughter)
        # The label is never changed for you.
        self.assertIs(self.daughter.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)
        mismatch = type_mismatch(self.daughter.grammar, self.daughter.lexicon)
        assert mismatch is not None
        self.assertEqual(mismatch.type, MorphologicalType.FUSIONAL)
        self.assertEqual((mismatch.rules, mismatch.fused_rules), (3, 3))
        self.assertIn("-tapi for past and plural", mismatch.reason)
        # The parent is still agglutinative.
        self.assertIsNone(type_mismatch(self.proto.grammar, self.proto.lexicon))

    def test_using_the_type_is_kept_through_recalculation(self):
        # Picking "fusional" is a hand edit, so it's kept as a Grammar Exception and the hint goes away for good.
        from grammar_exception import GrammarContent
        self.descents.add_fusion(self.link, self.ta, self.pi, "Fusion", "two Affixes merge into one")
        self.descents.recalculate(self.daughter)
        before = GrammarContent.of(self.daughter.grammar)
        self.daughter.grammar.morphological_type = MorphologicalType.FUSIONAL
        self.descents.keep_grammar_edits(self.daughter, before)
        self.descents.recalculate(self.daughter)
        self.assertIs(self.daughter.grammar.morphological_type, MorphologicalType.FUSIONAL)
        self.assertIsNone(type_mismatch(self.daughter.grammar, self.daughter.lexicon))

if __name__ == "__main__":
    unittest.main()
