# test/test_grammar_saves.py

import os
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import InflectionAction, MorphemeAction, MorphologicalType, WordOrder
from lexicon import AffixType, MorphemeRole
from sound_context import WORD_BOUNDARY, Context
from wordweaver_project import Language, Project

def action_snapshot(action: MorphemeAction) -> tuple:
    # Phonemes and Classes are new objects after a load, so compare them by what they say.
    return (
        action.kind, action.affix_id,
        None if action.change_from is None else action.change_from.symbol,
        None if action.change_to is None else action.change_to.symbol,
        str(action.condition),
    )

def grammar_snapshot(language: Language) -> list:
    # Every Grammar record a Language has, plus the Entry fields the Grammar sets.
    grammar = language.grammar
    lexicon = language.lexicon
    return [
        grammar.word_order, grammar.morphological_type,
        [(pos.id, pos.name) for pos in grammar.parts_of_speech],
        [
            (c.id, c.name, c.part_of_speech_ids, [(v.id, v.category_id, v.name, v.abbreviation) for v in c.values])
            for c in grammar.categories
        ],
        [
            (cls.id, cls.part_of_speech_id, cls.name, cls.is_default,
             [(r.id, r.inflection_class_id, r.value_ids, action_snapshot(r.morpheme_action)) for r in cls.rules])
            for cls in grammar.inflection_classes
        ],
        [
            (i.id, i.entry_id, i.value_ids, str(i.form), i.origin, i.suppletion_root_id)
            for i in grammar.irregular_forms
        ],
        [
            (r.id, r.source_part_of_speech_id, r.target_part_of_speech_id, action_snapshot(r.morpheme_action))
            for r in grammar.derivation_rules
        ],
        [
            (e.id, str(e.form), e.part_of_speech_id, e.inflection_class_id, e.morpheme_role, e.affix_type,
             e.morpheme_ids, e.derived_from_id, e.derivation_rule_id)
            for e in lexicon
        ],
        # What the rules make, so a record that loads but doesn't work still shows up.
        [
            (e.id, sorted((ids, str(form)) for ids, form in grammar.paradigm(e).forms().items()))
            for e in lexicon if grammar.part_of_speech_of(e) is not None
        ],
    ]

def snapshot(project: Project) -> list:
    return [project.name] + [(language.id, language.name, grammar_snapshot(language)) for language in project.languages]

def padded_project() -> Project:
    # Files compact once patches pass about a quarter of them, so pad it out to hold a few patches.
    project = Project("Test Project")
    for _ in range(100):
        project.tags.add(os.urandom(16).hex())
    return project

class TestGrammarSaves(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = padded_project()
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["s", "ŋ", "k", "t", "p", "n", "m", "d", "z", "w", "i", "a", "o", "e"])
        self.vowel = self.language.get_class("Vowel")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        self.verb = self.grammar.add_part_of_speech("verb")
        self.noun = self.grammar.add_part_of_speech("noun")

    def tearDown(self):
        self.temp_dir.cleanup()

    def read_file(self) -> bytes:
        with open(self.file, "rb") as f_in:
            return f_in.read()

    def root(self, form: str, gloss: str, part_of_speech):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def build_every_record(self):
        # First, Categories and Values, one shared by both Parts of Speech.
        grammar = self.grammar
        tense = grammar.add_category("tense", [self.verb])
        grammar.add_value(tense, "present")
        past = grammar.add_value(tense, "past")
        number = grammar.add_category("number", [self.verb, self.noun])
        grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural", "PL")
        # Now, a second Inflection Class with rules that have conditions and Root changes.
        verbs = grammar.default_inflection_class(self.verb)
        strong = grammar.add_inflection_class(self.verb, "strong")
        grammar.add_inflection_rule(verbs, [past], self.affix("d", "PST"), condition=Context(self.vowel, None))
        grammar.add_inflection_rule(verbs, [past], self.affix("ed", "PST"))
        grammar.add_inflection_rule(verbs, [plural], self.affix("n", "PL"), condition=Context(None, WORD_BOUNDARY))
        grammar.add_root_change_rule(strong, [past], "i", "a", condition=Context(None, self.language.inventory.get("ŋ")))
        grammar.add_root_change_rule(strong, [plural], "k", None)
        grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [plural], self.affix("z", "PL"))
        # Then the Entries, with a strong verb and a Root for Suppletion.
        sing = self.root("siŋ", "sing", self.verb)
        grammar.set_inflection_class(sing, strong)
        go = self.root("go", "go", self.verb)
        wend = self.root("wen", "wend", self.verb)
        child = self.root("kaid", "child", self.noun)
        # Irregular Forms, one hand-made and one Suppletion.
        grammar.set_irregular_form(child, [plural], "kaidren")
        grammar.set_irregular_form(go, [past, plural], "went", suppletion_root=wend)
        # Derivation rules of both actions, and the Entries they made.
        nominal = grammar.add_derivation_rule(self.verb, self.noun, self.affix("in", "NMLZ"), Context(None, None))
        change = grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "o", Context(None, self.language.inventory.get("ŋ")))
        grammar.derive(go, nominal, ["going"])
        grammar.derive(sing, change, ["song"])
        # Finally, the Language-wide settings, away from their defaults.
        grammar.word_order = WordOrder.VSO
        grammar.morphological_type = MorphologicalType.FUSIONAL

    def test_every_grammar_record_survives_compaction(self):
        # Save a small base, then patch every kind of Grammar record on top of it.
        self.project.save(self.file)
        base = self.read_file()
        self.build_every_record()
        self.project.save()
        self.assertTrue(self.read_file().startswith(base))
        # Now edit a few records so the patches replace and delete as well as insert.
        old = self.grammar.add_part_of_speech("old")
        self.project.save()
        self.grammar.remove_part_of_speech(old)
        self.grammar.rename_part_of_speech(self.noun, "substantive")
        self.project.save()
        self.assertTrue(self.read_file().startswith(base))
        before = snapshot(self.project)
        self.assertEqual(snapshot(Project.load(self.file)), before)
        # Then compact, and nothing should change.
        # NOTE: These patches are small, so the compacted file isn't always smaller, but it has to match a fresh save.
        self.project.compact()
        self.assertEqual(snapshot(self.project), before)
        self.assertEqual(snapshot(Project.load(self.file)), before)
        # A fresh save of the same Project is exactly what compaction should leave behind.
        fresh = path.join(self.temp_dir.name, "fresh.wwproj")
        self.project.save(fresh)
        with open(fresh, "rb") as f_in:
            self.assertEqual(self.read_file(), f_in.read())

    def test_compacted_file_keeps_patching(self):
        self.build_every_record()
        self.project.save(self.file)
        self.project.compact()
        compacted = self.read_file()
        # A save after compacting is a patch on the compacted file.
        self.grammar.word_order = WordOrder.FREE
        self.project.save()
        self.assertTrue(self.read_file().startswith(compacted))
        self.assertEqual(snapshot(Project.load(self.file)), snapshot(self.project))

    def test_new_derivation_rule_round_trips_through_a_patch(self):
        go = self.root("pa", "go", self.verb)
        sing = self.root("siŋ", "sing", self.verb)
        self.project.save(self.file)
        base = self.read_file()
        # Add one rule of each action after the first save, both with conditions on both sides.
        suffix = self.affix("n", "NMLZ")
        affix_rule = self.grammar.add_derivation_rule(self.verb, self.noun, suffix, Context(self.vowel, WORD_BOUNDARY))
        s, ng = self.language.inventory.get("s"), self.language.inventory.get("ŋ")
        change_rule = self.grammar.add_root_change_derivation_rule(self.verb, self.noun, "i", "o", Context(s, ng))
        going = self.grammar.derive(go, affix_rule, ["going"])
        song = self.grammar.derive(sing, change_rule, ["song"])
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        self.assertFalse(self.project.is_dirty)
        self.assertTrue(self.read_file().startswith(base))
        loaded = Project.load(self.file)
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        language = loaded.languages[0]
        grammar = language.grammar
        # The Affix rule has its condition, before and after.
        rule = grammar.get_derivation_rule(affix_rule.id)
        assert rule is not None
        self.assertIs(rule.action, InflectionAction.AFFIX)
        self.assertEqual(rule.affix_id, suffix.id)
        self.assertEqual(rule.condition, Context(language.get_class("Vowel"), WORD_BOUNDARY))
        # The Root change has its change_from, change_to, and condition.
        rule = grammar.get_derivation_rule(change_rule.id)
        assert rule is not None
        self.assertIs(rule.action, InflectionAction.ROOT_CHANGE)
        self.assertEqual(rule.affix_id, 0)
        self.assertEqual(rule.change_from, language.inventory.get("i"))
        self.assertEqual(rule.change_to, language.inventory.get("o"))
        self.assertEqual(rule.condition, Context(language.inventory.get("s"), language.inventory.get("ŋ")))
        # The derived Entries link back to their sources and rules.
        loaded_going = language.lexicon.get(going.id)
        loaded_song = language.lexicon.get(song.id)
        assert loaded_going is not None and loaded_song is not None
        self.assertEqual(str(loaded_going.form), "pan")
        self.assertEqual(loaded_going.derived_from_id, go.id)
        self.assertIs(grammar.derivation_rule_of(loaded_going), grammar.get_derivation_rule(affix_rule.id))
        self.assertEqual(str(loaded_song.form), "soŋ")
        self.assertIs(grammar.derivation_rule_of(loaded_song), rule)
        # And they still work after loading.
        self.assertEqual(str(grammar.derived_form(language.lexicon.get(sing.id), rule)), "soŋ")  # pyright: ignore[reportArgumentType]

    def test_derivation_rule_deletion_round_trips_through_a_patch(self):
        go = self.root("pa", "go", self.verb)
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.affix("n", "NMLZ"))
        going = self.grammar.derive(go, rule)
        self.project.save(self.file)
        self.grammar.remove_derivation_rule(rule)
        self.project.save()
        loaded = Project.load(self.file)
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        language = loaded.languages[0]
        self.assertEqual(language.grammar.derivation_rules, [])
        loaded_going = language.lexicon.get(going.id)
        assert loaded_going is not None
        self.assertIsNone(loaded_going.derivation_rule_id)
        self.assertEqual(loaded_going.derived_from_id, go.id)

    def test_word_order_and_morphological_type_round_trip_through_a_patch(self):
        self.project.save(self.file)
        base = self.read_file()
        # Change both, one save at a time, so each one is its own patch.
        self.grammar.word_order = WordOrder.OVS
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        self.grammar.morphological_type = MorphologicalType.POLYSYNTHETIC
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        self.assertTrue(self.read_file().startswith(base))
        loaded = Project.load(self.file).languages[0].grammar
        self.assertEqual(loaded.word_order, WordOrder.OVS)
        self.assertEqual(loaded.morphological_type, MorphologicalType.POLYSYNTHETIC)
        # Then put them back to the defaults, which a patch has to save too.
        self.grammar.word_order = WordOrder.SOV
        self.grammar.morphological_type = MorphologicalType.AGGLUTINATIVE
        self.project.save()
        self.assertTrue(self.read_file().startswith(base))
        loaded = Project.load(self.file).languages[0].grammar
        self.assertEqual(loaded.word_order, WordOrder.SOV)
        self.assertEqual(loaded.morphological_type, MorphologicalType.AGGLUTINATIVE)

    def test_each_languages_word_order_patches_on_its_own(self):
        other = self.project.add_language("Other")
        self.project.save(self.file)
        other.grammar.word_order = WordOrder.SVO
        other.grammar.morphological_type = MorphologicalType.ISOLATING
        self.project.save()
        loaded = Project.load(self.file)
        self.assertEqual(loaded.languages[0].grammar.word_order, WordOrder.SOV)
        self.assertEqual(loaded.languages[0].grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)
        self.assertEqual(loaded.languages[1].grammar.word_order, WordOrder.SVO)
        self.assertEqual(loaded.languages[1].grammar.morphological_type, MorphologicalType.ISOLATING)

if __name__ == "__main__":
    unittest.main()
