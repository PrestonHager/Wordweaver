# test/test_root_changes.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import InflectionAction, root_change_notation
from lexicon import AffixType, MorphemeRole
from sound_context import WORD_BOUNDARY, Context
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

class TestRootChanges(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["s", "ŋ", "w", "k", "d", "t", "m", "n", "i", "a", "e", "o"])
        self.vowel = self.language.get_class("Vowel")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        # Verbs mark tense and number.
        self.verb = self.grammar.add_part_of_speech("verb")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.number = self.grammar.add_category("number", [self.verb])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.verbs = self.grammar.default_inflection_class(self.verb)
        self.sing = self.verb_entry("siŋ", "sing")
        self.walk = self.verb_entry("wak", "walk")

    def tearDown(self):
        self.temp_dir.cleanup()

    def verb_entry(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(entry, self.verb)
        return entry

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def form(self, entry, *values) -> str:
        return str(self.grammar.paradigm(entry).cell(values).form)

    def add_strong_past(self):
        # Like English sing and sang, with a plain -d for everything else.
        ablaut = self.grammar.add_root_change_rule(self.verbs, [self.past], "i", "a", condition=Context(None, self.language.inventory.get("ŋ")))
        regular = self.grammar.add_inflection_rule(self.verbs, [self.past], self.affix("d", "PST"))
        return ablaut, regular

    def test_vowel_change_makes_the_past(self):
        ablaut, regular = self.add_strong_past()
        self.assertIs(ablaut.action, InflectionAction.ROOT_CHANGE)
        self.assertTrue(ablaut.is_root_change)
        self.assertEqual(ablaut.change_from, self.language.inventory.get("i"))
        self.assertEqual(ablaut.change_to, self.language.inventory.get("a"))
        self.assertIsNone(self.grammar.affix_of(ablaut))
        self.assertEqual(root_change_notation(ablaut), "i → a / _ ŋ")
        self.assertEqual(self.form(self.sing, self.present, self.singular), "siŋ")
        self.assertEqual(self.form(self.sing, self.past, self.singular), "saŋ")
        self.assertEqual(self.grammar.paradigm(self.sing).cell([self.past, self.singular]).rules, (ablaut,))

    def test_a_root_change_that_does_not_match_lets_the_next_rule_go(self):
        # First match wins: the vowel change fills the past slot for sing, so -d doesn't go on, but walk has no i before ŋ.
        _, regular = self.add_strong_past()
        self.assertEqual(self.form(self.sing, self.past, self.singular), "saŋ")
        self.assertEqual(self.form(self.walk, self.past, self.singular), "wakd")
        self.assertEqual(self.grammar.paradigm(self.walk).cell([self.past, self.singular]).rules, (regular,))

    def test_vowel_change_and_suffix_in_one_cell(self):
        ablaut, _ = self.add_strong_past()
        plural = self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("en", "PL"))
        self.assertEqual(self.form(self.sing, self.past, self.plural), "saŋen")
        self.assertEqual(self.form(self.sing, self.present, self.plural), "siŋen")
        self.assertEqual(self.grammar.paradigm(self.sing).cell([self.past, self.plural]).rules, (ablaut, plural))
        # Moving the suffix first doesn't change it, since the ŋ is still right after the i.
        self.grammar.move_inflection_rule(plural, 0)
        self.assertEqual(self.form(self.sing, self.past, self.plural), "saŋen")

    def test_only_the_roots_sounds_change(self):
        # The suffix -iŋ goes on first, but its i stays, since only the Root changes.
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("iŋ", "PL"))
        self.grammar.add_root_change_rule(self.verbs, [self.past], "i", "a", condition=Context(None, self.language.inventory.get("ŋ")))
        self.assertEqual(self.form(self.sing, self.past, self.plural), "saŋiŋ")
        # Same for a prefix, which moves the Root along.
        self.grammar.add_inflection_rule(self.verbs, [self.singular], self.affix("i", "SG", AffixType.PREFIX))
        self.assertEqual(self.form(self.sing, self.past, self.singular), "isaŋ")

    def test_context_reads_the_form_built_so_far(self):
        # Like umlaut, a suffix put on by an earlier rule can trigger a change in the Root.
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("i", "PL"))
        self.grammar.add_root_change_rule(self.verbs, [self.past], "k", "t", condition=Context(None, self.language.inventory.get("i")))
        self.assertEqual(self.form(self.walk, self.past, self.singular), "wak")
        self.assertEqual(self.form(self.walk, self.past, self.plural), "wati")

    def test_every_match_changes(self):
        mini = self.verb_entry("mini", "small")
        self.grammar.add_root_change_rule(self.verbs, [self.past], "i", "o")
        self.assertEqual(self.form(mini, self.past, self.singular), "mono")
        # The matches are found all at once, so changing the first a doesn't stop the next one matching after a.
        aaa = self.verb_entry("naaa", "sleep")
        self.grammar.add_root_change_rule(self.verbs, [self.plural], "a", "e", condition=Context(self.language.inventory.get("a"), None))
        self.assertEqual(self.form(aaa, self.present, self.plural), "naee")

    def test_deletion(self):
        same = self.verb_entry("same", "seem")
        drop = self.grammar.add_root_change_rule(self.verbs, [self.past], "e", None, condition=Context(None, WORD_BOUNDARY))
        self.grammar.add_inflection_rule(self.verbs, [self.plural], self.affix("en", "PL"))
        self.assertEqual(root_change_notation(drop), "e → ∅ / _ #")
        self.assertIsNone(drop.change_to)
        self.assertEqual(self.form(same, self.past, self.singular), "sam")
        self.assertEqual(self.form(same, self.past, self.plural), "samen")

    def test_class_context_notation(self):
        rule = self.grammar.add_root_change_rule(self.verbs, [self.past], "k", "t", condition=Context(self.vowel, self.vowel))
        self.assertEqual(root_change_notation(rule), "k → t / Vowel _ Vowel")
        self.grammar.set_inflection_condition(rule, None)
        self.assertEqual(root_change_notation(rule), "k → t")

    def test_switch_between_affix_and_root_change(self):
        ablaut, regular = self.add_strong_past()
        # Giving the vowel change an Affix turns it into an Affix rule, keeping its ID and place.
        suffix = self.affix("t", "PST")
        self.grammar.edit_inflection_rule(ablaut, affix=suffix)
        self.assertIs(ablaut.action, InflectionAction.AFFIX)
        self.assertIsNone(ablaut.change_from)
        self.assertIs(self.grammar.affix_of(ablaut), suffix)
        # It keeps its _ ŋ condition, which never fits the end of a word, so -d wins until that's taken off.
        self.assertEqual(self.form(self.sing, self.past, self.singular), "siŋd")
        self.grammar.set_inflection_condition(ablaut, None)
        self.assertEqual(self.form(self.sing, self.past, self.singular), "siŋt")
        # And back again.
        self.grammar.set_root_change(ablaut, "i", "a")
        self.assertTrue(ablaut.is_root_change)
        self.assertEqual(ablaut.affix_id, 0)
        self.assertEqual(self.grammar.rules_attaching(suffix), [])
        self.assertEqual(self.form(self.sing, self.past, self.singular), "saŋ")

    def test_bad_root_changes_are_refused(self):
        with self.assertRaises(ValueError):
            self.grammar.add_root_change_rule(self.verbs, [self.past], "x", "a")
        with self.assertRaises(ValueError):
            self.grammar.add_root_change_rule(self.verbs, [self.past], "i", "x")
        with self.assertRaises(ValueError):
            self.grammar.add_root_change_rule(self.verbs, [self.past], "i", "i")
        with self.assertRaises(ValueError):
            self.grammar.add_root_change_rule(self.verbs, [], "i", "a")
        self.assertEqual(self.verbs.rules, ())
        rule = self.grammar.add_root_change_rule(self.verbs, [self.past], "i", "a")
        with self.assertRaises(ValueError):
            self.grammar.set_root_change(rule, "i", "x")
        self.assertEqual(rule.change_to, self.language.inventory.get("a"))

    def test_root_changes_round_trip(self):
        ablaut, regular = self.add_strong_past()
        drop = self.grammar.add_root_change_rule(self.verbs, [self.plural], "k", None, condition=Context(self.vowel, WORD_BOUNDARY))
        before = {entry.id: self.grammar.paradigm(entry).forms() for entry in self.lexicon}
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0]
        grammar = loaded.grammar
        rules = {r.id: r for r in grammar.inflection_rules}
        self.assertTrue(rules[ablaut.id].is_root_change)
        self.assertEqual(rules[ablaut.id].change_from, loaded.inventory.get("i"))
        self.assertEqual(rules[ablaut.id].change_to, loaded.inventory.get("a"))
        self.assertEqual(rules[ablaut.id].condition, Context(None, loaded.inventory.get("ŋ")))
        self.assertIs(rules[regular.id].action, InflectionAction.AFFIX)
        self.assertIsNone(rules[drop.id].change_to)
        self.assertEqual([r.id for r in grammar.inflection_rules], [ablaut.id, regular.id, drop.id])
        self.assertEqual({entry.id: grammar.paradigm(entry).forms() for entry in loaded.lexicon}, before)

    def test_root_change_edits_round_trip_through_patches(self):
        ablaut, regular = self.add_strong_past()
        self.project.save(self.file)
        self.grammar.set_root_change(ablaut, "i", "o")
        self.grammar.set_root_change(regular, "a", "e")
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file).languages[0]
        rule = loaded.grammar.get_inflection_rule(ablaut.id)
        assert rule is not None
        self.assertEqual(rule.change_to, loaded.inventory.get("o"))
        rule = loaded.grammar.get_inflection_rule(regular.id)
        assert rule is not None
        self.assertTrue(rule.is_root_change)
        self.assertEqual(rule.affix_id, 0)
        self.assertEqual(str(loaded.grammar.paradigm(loaded.lexicon.get(self.walk.id)).cell([self.past.id, self.singular.id]).form), "wek")  # pyright: ignore[reportArgumentType]

    def test_old_rules_load_as_affix_rules(self):
        # A file from before Root changes has no action, which is the same as 0 in the record.
        _, regular = self.add_strong_past()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents._records[ChunkType.INFLECTION_RULES][regular.id]
        assert isinstance(record, pb.InflectionRule)
        self.assertEqual(record.action, 0)
        loaded = Project.load(self.file).languages[0].grammar.get_inflection_rule(regular.id)
        assert loaded is not None
        self.assertIs(loaded.action, InflectionAction.AFFIX)

    def test_root_change_on_a_removed_phoneme_stops_the_rule(self):
        rule = self.grammar.add_root_change_rule(self.verbs, [self.past], "k", "t")
        self.assertEqual(self.form(self.walk, self.past, self.singular), "wat")
        self.language.inventory.remove("t")
        self.assertFalse(self.grammar.rule_is_live(rule))
        self.assertEqual(self.form(self.walk, self.past, self.singular), "wak")
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0].grammar
        self.assertIsNone(loaded.get_inflection_rule(rule.id))

    def test_root_change_with_missing_phoneme_is_corrupt(self):
        self.grammar.add_root_change_rule(self.verbs, [self.past], "k", "t")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        del contents._records[ChunkType.PHONEMES][self.language.inventory.get("t").id]  # pyright: ignore[reportOptionalMemberAccess]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_unknown_action_is_corrupt(self):
        rule = self.grammar.add_root_change_rule(self.verbs, [self.past], "k", "t")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents._records[ChunkType.INFLECTION_RULES][rule.id]
        assert isinstance(record, pb.InflectionRule)
        record.action = 7  # pyright: ignore[reportAttributeAccessIssue]  Like an action from a newer version.
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

if __name__ == "__main__":
    unittest.main()
