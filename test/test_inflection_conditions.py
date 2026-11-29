# test/test_inflection_conditions.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, Form, MorphemeRole
from phonology import Phoneme
from sound_context import ANYWHERE, WORD_BOUNDARY, Context
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

class TestInflectionConditions(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["s", "m", "n", "d", "l", "g", "k", "a", "u", "i"])
        self.vowel = self.language.get_class("Vowel")
        self.consonant = self.language.get_class("Consonant")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        # Nouns mark number and case. Verbs mark number and tense.
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        self.number = self.grammar.add_category("number", [self.noun, self.verb])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.case = self.grammar.add_category("case", [self.noun])
        self.nominative = self.grammar.add_value(self.case, "nominative")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.noun_class = self.grammar.default_inflection_class(self.noun)
        self.verb_class = self.grammar.default_inflection_class(self.verb)
        # One Root ends in a vowel and one in a consonant, and one starts with a vowel.
        self.sa = self.noun_entry("sa", "cow")
        self.nam = self.noun_entry("nam", "tree")
        self.ul = self.noun_entry("ul", "fence")

    def tearDown(self):
        self.temp_dir.cleanup()

    def phoneme(self, symbol: str) -> Phoneme:
        phoneme = self.language.inventory.get(symbol)
        assert phoneme is not None
        return phoneme

    def noun_entry(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(entry, self.noun)
        return entry

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def form(self, entry, *values) -> str:
        return str(self.grammar.paradigm(entry).cell(values).form)

    def add_subject_markers(self):
        # Like Korean -ga after a vowel and -i after a consonant. The second rule has no condition, so it's the fallback.
        after_vowel = self.grammar.add_inflection_rule(self.noun_class, [self.nominative], self.affix("ga", "NOM"), condition=Context(self.vowel, None))
        elsewhere = self.grammar.add_inflection_rule(self.noun_class, [self.nominative], self.affix("i", "NOM"))
        return after_vowel, elsewhere

    def test_suffix_shape_depends_on_the_roots_last_sound(self):
        after_vowel, elsewhere = self.add_subject_markers()
        self.assertEqual(after_vowel.condition, Context(self.vowel, None))
        self.assertEqual(str(after_vowel.condition), "Vowel _")
        self.assertIs(elsewhere.condition, ANYWHERE)
        self.assertEqual(self.form(self.sa, self.singular, self.nominative), "saga")
        self.assertEqual(self.form(self.nam, self.singular, self.nominative), "nami")
        # Only the winning rule is in the cell.
        self.assertEqual(self.grammar.paradigm(self.sa).cell([self.singular, self.nominative]).rules, (after_vowel,))
        self.assertEqual(self.grammar.paradigm(self.nam).cell([self.singular, self.nominative]).rules, (elsewhere,))

    def test_prefix_shape_depends_on_the_roots_first_sound(self):
        # n- before a vowel, and na- before a consonant.
        self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("n", "PL", AffixType.PREFIX), condition=Context(None, self.vowel))
        self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("na", "PL", AffixType.PREFIX), condition=Context(None, self.consonant))
        self.assertEqual(self.form(self.ul, self.plural, self.nominative), "nul")
        self.assertEqual(self.form(self.sa, self.plural, self.nominative), "nasa")
        self.assertEqual(self.form(self.sa, self.singular, self.nominative), "sa")

    def test_phoneme_and_word_boundary_sides(self):
        # -k only after /m/, and a prefix on its own side of the word always has the edge before it.
        self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("k", "PL"), condition=Context(self.phoneme("m"), WORD_BOUNDARY))
        self.grammar.add_inflection_rule(self.noun_class, [self.nominative], self.affix("d", "NOM", AffixType.PREFIX), condition=Context(WORD_BOUNDARY, self.phoneme("s")))
        self.assertEqual(self.form(self.nam, self.plural, self.nominative), "namk")
        self.assertEqual(self.form(self.sa, self.plural, self.nominative), "dsa")
        self.assertEqual(self.form(self.ul, self.plural, self.nominative), "ul")

    def test_first_matching_rule_wins_in_order(self):
        after_vowel, elsewhere = self.add_subject_markers()
        # With the fallback first, it always wins, since it has no condition.
        self.grammar.move_inflection_rule(elsewhere, 0)
        self.assertEqual(self.form(self.sa, self.singular, self.nominative), "sai")
        self.grammar.move_inflection_rule(elsewhere, 1)
        self.assertEqual(self.form(self.sa, self.singular, self.nominative), "saga")
        # Two rules for the same Values with no condition don't stack anymore. Only the first one goes on.
        self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("dul", "PL"))
        self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("lu", "PL"))
        self.assertEqual(self.form(self.nam, self.plural, self.nominative), "namidul")

    def test_rules_for_different_values_still_stack(self):
        # A fusional past plural Affix and a plain plural one both go on, since they mark different Values.
        walk = self.lexicon.add("gal", ["walk"])
        self.grammar.set_part_of_speech(walk, self.verb)
        self.grammar.add_inflection_rule(self.verb_class, [self.past, self.plural], self.affix("kum", "PST.PL"))
        self.grammar.add_inflection_rule(self.verb_class, [self.plural], self.affix("i", "PL"))
        self.assertEqual(self.form(walk, self.plural, self.past), "galkumi")
        self.assertEqual(self.form(walk, self.plural, self.present), "gali")

    def test_condition_checks_the_form_built_so_far(self):
        # The plural -dul goes on first, so the subject marker sees its /l/, not the Root's vowel.
        self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("dul", "PL"))
        self.add_subject_markers()
        self.assertEqual(self.form(self.sa, self.singular, self.nominative), "saga")
        self.assertEqual(self.form(self.sa, self.plural, self.nominative), "saduli")

    def test_set_and_clear_a_condition(self):
        after_vowel, elsewhere = self.add_subject_markers()
        self.grammar.set_inflection_condition(after_vowel, Context(self.consonant, None))
        self.assertEqual(self.form(self.nam, self.singular, self.nominative), "namga")
        self.grammar.set_inflection_condition(after_vowel, None)
        self.assertIs(after_vowel.condition, ANYWHERE)
        self.assertEqual(self.form(self.sa, self.singular, self.nominative), "saga")
        self.assertEqual(self.form(self.nam, self.singular, self.nominative), "namga")

    def test_bad_conditions_are_refused(self):
        after_vowel, _ = self.add_subject_markers()
        other = self.project.add_language("Other")
        other.inventory.set_symbols(["a"])
        # /p/ isn't in this Language, and the other Language's Vowel Class isn't either.
        for condition in (Context(Phoneme(0, "p"), None), Context(None, other.get_class("Vowel")), Context(other.inventory.get("a"), None)):
            with self.assertRaises(ValueError):
                self.grammar.set_inflection_condition(after_vowel, condition)
            with self.assertRaises(ValueError):
                self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("dul", "PL"), condition=condition)
        self.assertEqual(after_vowel.condition, Context(self.vowel, None))
        self.assertEqual(len(self.noun_class.rules), 2)

    def test_conditions_round_trip(self):
        after_vowel, elsewhere = self.add_subject_markers()
        edge = self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("k", "PL"), condition=Context(self.phoneme("m"), WORD_BOUNDARY))
        before = {entry.id: self.grammar.paradigm(entry).forms() for entry in self.lexicon}
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0]
        grammar = loaded.grammar
        rules = {r.id: r for r in grammar.inflection_rules}
        self.assertEqual(rules[after_vowel.id].condition, Context(loaded.get_class("Vowel"), None))
        self.assertIs(rules[after_vowel.id].condition.before, loaded.get_class("Vowel"))
        self.assertTrue(rules[elsewhere.id].condition.is_empty)
        self.assertEqual(rules[edge.id].condition, Context(loaded.inventory.get("m"), WORD_BOUNDARY))
        self.assertEqual({entry.id: grammar.paradigm(entry).forms() for entry in loaded.lexicon}, before)

    def test_condition_edits_round_trip_through_patches(self):
        after_vowel, _ = self.add_subject_markers()
        self.project.save(self.file)
        self.grammar.set_inflection_condition(after_vowel, Context(None, WORD_BOUNDARY))
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file).languages[0].grammar
        rule = loaded.get_inflection_rule(after_vowel.id)
        assert rule is not None
        self.assertEqual(rule.condition, Context(None, WORD_BOUNDARY))

    def test_condition_on_a_removed_phoneme_stops_the_rule(self):
        # Like an Allophone Rule, a rule whose condition lost its Phoneme never applies, and isn't saved.
        rule = self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("k", "PL"), condition=Context(self.phoneme("m"), None))
        self.assertEqual(self.form(self.nam, self.plural, self.nominative), "namk")
        self.language.inventory.remove("m")
        self.assertFalse(self.grammar.condition_is_live(rule))
        self.assertEqual(self.form(self.nam, self.plural, self.nominative), "nam")
        # Putting the Phoneme back makes a new one, so the rule doesn't come back.
        self.language.inventory.add("m")
        self.assertEqual(self.form(self.nam, self.plural, self.nominative), "nam")
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0].grammar
        self.assertIsNone(loaded.get_inflection_rule(rule.id))

    def test_condition_with_missing_phoneme_is_corrupt(self):
        self.grammar.add_inflection_rule(self.noun_class, [self.plural], self.affix("k", "PL"), condition=Context(self.phoneme("m"), None))
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        del contents._records[ChunkType.PHONEMES][self.language.inventory.get("m").id]  # pyright: ignore[reportOptionalMemberAccess]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

class TestContext(unittest.TestCase):
    """The context matching Allophone Rules and Inflection conditions share."""

    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["t", "n", "a", "i"])
        self.vowel = self.language.get_class("Vowel")
        self.sounds = Form.parse("atan").phonemes

    def test_matches_around_a_spot(self):
        between_vowels = Context(self.vowel, self.vowel)
        # The /t/ at 1 is between vowels, and the /n/ at 3 isn't.
        self.assertTrue(between_vowels.matches(self.sounds, 1, 2))
        self.assertFalse(between_vowels.matches(self.sounds, 3, 4))
        # An empty spot at the end, where a suffix goes, has the word edge after it.
        self.assertTrue(Context(self.language.inventory.get("n"), WORD_BOUNDARY).matches(self.sounds, 4))
        self.assertTrue(Context(WORD_BOUNDARY, self.vowel).matches(self.sounds, 0))
        self.assertFalse(Context(self.vowel, None).matches(self.sounds, 0))
        self.assertTrue(ANYWHERE.matches(self.sounds, 2))
        self.assertEqual(str(between_vowels), "Vowel _ Vowel")
        self.assertEqual(str(ANYWHERE), "_")

    def test_allophone_rules_use_the_same_matching(self):
        rule = self.language.add_allophone_rule("t", "ɾ", before=self.vowel, after=self.vowel)
        self.assertEqual(rule.context, Context(self.vowel, self.vowel))
        self.assertTrue(rule.applies_at(self.sounds, 1))
        self.assertFalse(rule.applies_at(self.sounds, 3))
        self.assertFalse(rule.applies_at(Form.parse("tan").phonemes, 0))

if __name__ == "__main__":
    unittest.main()
