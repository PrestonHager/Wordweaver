# test/test_derivation_actions.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import InflectionAction, MorphemeAction
from lexicon import AffixType, MorphemeRole
from sound_context import ANYWHERE, WORD_BOUNDARY, Context
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

class TestDerivationActions(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["s", "ŋ", "k", "t", "p", "n", "m", "i", "a", "o"])
        self.vowel = self.language.get_class("Vowel")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        self.verb = self.grammar.add_part_of_speech("verb")
        self.noun = self.grammar.add_part_of_speech("noun")
        # "sing" is a Root verb, and "kat" and "pa" are Root verbs ending in a consonant and a vowel.
        self.sing = self.root("siŋ", "sing")
        self.kat = self.root("kat", "cut")
        self.pa = self.root("pa", "go")

    def tearDown(self):
        self.temp_dir.cleanup()

    def root(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(entry, self.verb)
        return entry

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def after_vowel(self) -> Context:
        return Context(self.vowel, None)

    def round_trip(self):
        self.project.save(self.file)
        return Project.load(self.file).languages[0]

    def test_inflection_and_derivation_share_one_action(self):
        # The same suffix with the same condition is the same action in both kinds of rule, and makes the same Form.
        n = self.affix("n", "X")
        tense = self.grammar.add_category("tense", [self.verb])
        past = self.grammar.add_value(tense, "past")
        inflection = self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [past], n, condition=self.after_vowel())
        derivation = self.grammar.add_derivation_rule(self.verb, self.noun, n, self.after_vowel())
        self.assertIsInstance(derivation.morpheme_action, MorphemeAction)
        self.assertEqual(inflection.morpheme_action, derivation.morpheme_action)
        self.assertEqual(derivation.morpheme_action, MorphemeAction.affix(n.id, self.after_vowel()))
        self.assertEqual(self.grammar.paradigm(self.pa).cell([past]).form, self.grammar.derived_form(self.pa, derivation))

    def test_root_change_derivation(self):
        # Like English sing and song.
        rule = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "o")
        self.assertTrue(rule.is_root_change)
        self.assertIs(rule.action, InflectionAction.ROOT_CHANGE)
        self.assertEqual(rule.affix_id, 0)
        self.assertIsNone(self.grammar.affix_of(rule))
        self.assertEqual(self.grammar.derivation_rules_for(self.verb), [rule])
        song = self.grammar.derive(self.sing, rule, ["song"])
        self.assertEqual(str(song.form), "soŋ")
        self.assertIs(self.grammar.part_of_speech_of(song), self.noun)
        self.assertIs(self.grammar.derived_from(song), self.sing)
        self.assertIs(self.grammar.derivation_rule_of(song), rule)
        # A Root change adds no Morpheme, so the new word is built from the same Root.
        self.assertEqual(self.lexicon.morphemes_of(song), [self.sing])
        self.assertEqual(self.grammar.derived_morphemes(self.sing, rule), [self.sing])

    def test_root_change_derivation_keeps_a_derived_word_s_morphemes(self):
        # A word built from Morphemes keeps all of them, and the change runs over its whole Form.
        ness = self.affix("nis", "NMLZ")
        suffix_rule = self.grammar.add_derivation_rule(self.verb, self.verb, ness)
        singing = self.grammar.derive(self.sing, suffix_rule)
        rule = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "a")
        changed = self.grammar.derive(singing, rule)
        self.assertEqual(str(changed.form), "saŋnas")
        self.assertEqual(self.lexicon.morphemes_of(changed), [self.sing, ness])

    def test_root_change_derivation_from_a_plain_word_has_no_breakdown(self):
        plain = self.lexicon.add("tim", ["plain"])
        self.grammar.set_part_of_speech(plain, self.verb)
        rule = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "a")
        derived = self.grammar.derive(plain, rule)
        self.assertEqual(str(derived.form), "tam")
        self.assertEqual(derived.morpheme_ids, ())

    def test_root_change_derivation_with_a_condition(self):
        # i → a only before ŋ, and k → ∅ only at the end.
        rule = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "a", Context(None, self.language.inventory.get("ŋ")))
        self.assertEqual(str(self.grammar.derived_form(self.sing, rule)), "saŋ")
        drop = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "t", None, Context(None, WORD_BOUNDARY))
        self.assertEqual(str(self.grammar.derived_form(self.kat, drop)), "ka")

    def test_affix_derivation_with_a_condition(self):
        # -n only goes on after a vowel.
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.affix("n", "NMLZ"), self.after_vowel())
        self.assertEqual(rule.condition, self.after_vowel())
        derived = self.grammar.derive(self.pa, rule)
        self.assertEqual(str(derived.form), "pan")
        self.assertEqual(self.lexicon.morphemes_of(derived), [self.pa, self.grammar.affix_of(rule)])

    def test_condition_that_does_not_match_says_so(self):
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.affix("n", "NMLZ"), self.after_vowel())
        change = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "o", "a")
        count = len(self.lexicon)
        # The Form ends in a consonant, so the suffix's condition doesn't fit.
        with self.assertRaisesRegex(ValueError, "condition"):
            self.grammar.derive(self.kat, rule)
        with self.assertRaisesRegex(ValueError, "condition"):
            self.grammar.derived_form(self.kat, rule)
        with self.assertRaisesRegex(ValueError, "condition"):
            self.grammar.derived_morphemes(self.kat, rule)
        # There's no /o/ in kat, so there's nothing to change.
        with self.assertRaisesRegex(ValueError, "nothing to change"):
            self.grammar.derive(self.kat, change)
        # Nothing was added by any of those.
        self.assertEqual(len(self.lexicon), count)

    def test_editing_the_action(self):
        n = self.affix("n", "NMLZ")
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, n)
        # A Root change keeps the condition.
        self.grammar.set_condition(rule, self.after_vowel())
        self.grammar.set_root_change(rule, "a", "o")
        self.assertTrue(rule.is_root_change)
        self.assertEqual(rule.affix_id, 0)
        self.assertEqual(rule.condition, self.after_vowel())
        self.assertEqual(self.grammar.derivation_rules_attaching(n), [])
        # Giving it an Affix turns it back into an Affix rule.
        suffix = self.affix("m", "X")
        self.grammar.edit_derivation_rule(rule, affix=suffix)
        self.assertFalse(rule.is_root_change)
        self.assertIs(self.grammar.affix_of(rule), suffix)
        self.assertEqual(self.grammar.derivation_rules_attaching(suffix), [rule])
        self.grammar.set_condition(rule, None)
        self.assertEqual(rule.condition, ANYWHERE)

    def test_bad_actions_are_refused(self):
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.affix("n", "NMLZ"))
        with self.assertRaises(ValueError):
            self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "i")
        with self.assertRaises(ValueError):
            self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "x", "i")
        with self.assertRaises(ValueError):
            self.grammar.set_root_change(rule, "i", "x")
        with self.assertRaises(ValueError):
            self.grammar.add_derivation_rule(self.verb, self.noun, self.affix("ge", "X", AffixType.CIRCUMFIX))
        self.assertFalse(rule.is_root_change)
        # A rule from another Language isn't in this Grammar.
        other = self.project.add_language("Other")
        other.inventory.set_symbols(["a", "o"])
        other_verb = other.grammar.add_part_of_speech("verb")
        other_rule = other.grammar.add_root_change_derivation_rule(other_verb, other_verb, "a", "o")
        with self.assertRaises(KeyError):
            self.grammar.set_condition(other_rule, None)

    def test_actions_round_trip(self):
        suffix = self.affix("n", "NMLZ")
        affix_rule = self.grammar.add_derivation_rule(self.verb, self.noun, suffix, self.after_vowel())
        change_rule = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "o", Context(None, self.language.inventory.get("ŋ")))
        song = self.grammar.derive(self.sing, change_rule, ["song"])
        loaded = self.round_trip()
        grammar = loaded.grammar
        rule = grammar.get_derivation_rule(affix_rule.id)
        assert rule is not None
        self.assertIs(rule.action, InflectionAction.AFFIX)
        self.assertEqual(rule.affix_id, suffix.id)
        self.assertEqual(rule.condition, Context(loaded.get_class("Vowel"), None))
        rule = grammar.get_derivation_rule(change_rule.id)
        assert rule is not None
        self.assertTrue(rule.is_root_change)
        self.assertEqual(rule.change_from, loaded.inventory.get("i"))
        self.assertEqual(rule.change_to, loaded.inventory.get("o"))
        self.assertEqual(rule.condition, Context(None, loaded.inventory.get("ŋ")))
        loaded_song = loaded.lexicon.get(song.id)
        assert loaded_song is not None
        self.assertIs(grammar.derivation_rule_of(loaded_song), rule)
        self.assertEqual(loaded_song.morpheme_ids, (self.sing.id,))

    def test_action_edits_round_trip_through_patches(self):
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.affix("n", "NMLZ"))
        self.project.save(self.file)
        self.grammar.set_root_change(rule, "a", None)
        self.grammar.set_condition(rule, Context(None, WORD_BOUNDARY))
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file).languages[0].grammar.get_derivation_rule(rule.id)
        assert loaded is not None
        self.assertTrue(loaded.is_root_change)
        self.assertIsNone(loaded.change_to)
        self.assertEqual(loaded.condition, Context(None, WORD_BOUNDARY))

    def test_old_files_load_every_rule_as_an_affix_action(self):
        # A file from before Derivation rules had an action only has fields 1 to 4.
        suffix = self.affix("n", "NMLZ")
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, suffix)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.DERIVATION_RULES][rule.id] = pb.DerivationRule(
            id=rule.id, source_part_of_speech_id=self.verb.id, target_part_of_speech_id=self.noun.id, affix_id=suffix.id)
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0].grammar.get_derivation_rule(rule.id)
        assert loaded is not None
        self.assertIs(loaded.action, InflectionAction.AFFIX)
        self.assertEqual(loaded.affix_id, suffix.id)
        self.assertEqual(loaded.condition, ANYWHERE)

    def test_rule_naming_a_removed_phoneme_stops_working(self):
        rule = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "a", "o")
        made = self.grammar.derive(self.pa, rule)
        self.language.inventory.remove("o")
        self.assertFalse(self.grammar.rule_is_live(rule))
        with self.assertRaisesRegex(ValueError, "isn't in the Language"):
            self.grammar.derive(self.pa, rule)
        # It isn't saved, like an Inflection rule, and what it made keeps its source but loses the rule.
        loaded = self.round_trip()
        self.assertIsNone(loaded.grammar.get_derivation_rule(rule.id))
        loaded_made = loaded.lexicon.get(made.id)
        assert loaded_made is not None
        self.assertIsNone(loaded_made.derivation_rule_id)
        self.assertEqual(loaded_made.derived_from_id, self.pa.id)

    def test_root_change_with_missing_phoneme_is_corrupt(self):
        self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "a", "o")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        del contents._records[ChunkType.PHONEMES][self.language.inventory.get("o").id]  # pyright: ignore[reportOptionalMemberAccess]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_unknown_action_is_corrupt(self):
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.affix("n", "NMLZ"))
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents._records[ChunkType.DERIVATION_RULES][rule.id]
        assert isinstance(record, pb.DerivationRule)
        record.action = 7  # pyright: ignore[reportAttributeAccessIssue]  Like an action from a newer version.
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

if __name__ == "__main__":
    unittest.main()
