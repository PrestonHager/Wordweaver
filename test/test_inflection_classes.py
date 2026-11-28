# test/test_inflection_classes.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, MorphemeRole
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

class TestInflectionClasses(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        # Verbs mark tense, and come in weak and strong Classes, like in English.
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.weak = self.grammar.default_inflection_class(self.verb)
        self.strong = self.grammar.add_inflection_class(self.verb, "strong")
        self.walk = self.lexicon.add("walk", ["walk"])
        self.grammar.set_part_of_speech(self.walk, self.verb)
        self.sing = self.lexicon.add("sing", ["sing"])
        self.grammar.set_part_of_speech(self.sing, self.verb)
        self.house = self.lexicon.add("haus", ["house"])
        self.grammar.set_part_of_speech(self.house, self.noun)

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def forms(self, entry) -> dict[str, str]:
        return {cell.values[0].name: str(cell.form) for cell in self.grammar.paradigm(entry)}

    def test_add_rename_and_remove_classes(self):
        self.assertEqual(self.grammar.inflection_classes_for(self.verb), [self.weak, self.strong])
        self.assertFalse(self.strong.is_default)
        self.assertEqual(self.strong.part_of_speech_id, self.verb.id)
        self.grammar.rename_inflection_class(self.strong, "  irregular ")
        self.assertEqual(self.strong.name, "irregular")
        self.assertIs(self.grammar.find_inflection_class(self.verb, "IRREGULAR"), self.strong)
        # The default can be renamed too, and stays the default.
        self.grammar.rename_inflection_class(self.weak, "weak")
        self.assertIs(self.grammar.default_inflection_class(self.verb), self.weak)
        self.grammar.remove_inflection_class(self.strong)
        self.assertEqual(self.grammar.inflection_classes_for(self.verb), [self.weak])
        self.assertIsNone(self.grammar.get_inflection_class(self.strong.id))
        with self.assertRaises(KeyError):
            self.grammar.rename_inflection_class(self.strong, "strong")

    def test_class_names_are_unique_per_part_of_speech(self):
        with self.assertRaises(ValueError):
            self.grammar.add_inflection_class(self.verb, "Strong")
        with self.assertRaises(ValueError):
            self.grammar.add_inflection_class(self.verb, "  ")
        with self.assertRaises(ValueError):
            self.grammar.rename_inflection_class(self.strong, self.weak.name)
        # Nouns have their own Classes, so they can have a strong one too.
        self.assertEqual(self.grammar.add_inflection_class(self.noun, "strong").part_of_speech_id, self.noun.id)

    def test_default_class_cant_be_removed(self):
        with self.assertRaises(ValueError):
            self.grammar.remove_inflection_class(self.weak)

    def test_two_classes_give_different_paradigms(self):
        self.grammar.add_inflection_rule(self.weak, [self.past], self.affix("ed", "PST"))
        self.grammar.add_inflection_rule(self.strong, [self.past], self.affix("a", "PST"))
        self.grammar.set_inflection_class(self.sing, self.strong)
        self.assertIs(self.grammar.inflection_class_of(self.walk), self.weak)
        self.assertIs(self.grammar.inflection_class_of(self.sing), self.strong)
        self.assertEqual(self.forms(self.walk), {"present": "walk", "past": "walked"})
        self.assertEqual(self.forms(self.sing), {"present": "sing", "past": "singa"})

    def test_putting_an_entry_in_a_class(self):
        self.assertIsNone(self.walk.inflection_class_id)
        self.grammar.set_inflection_class(self.sing, self.strong)
        self.assertEqual(self.sing.inflection_class_id, self.strong.id)
        # Picking the default is the same as leaving it on the default.
        self.grammar.set_inflection_class(self.sing, self.weak)
        self.assertIsNone(self.sing.inflection_class_id)
        self.grammar.set_inflection_class(self.sing, self.strong)
        self.grammar.set_inflection_class(self.sing, None)
        self.assertIs(self.grammar.inflection_class_of(self.sing), self.weak)

    def test_class_must_be_for_the_entrys_part_of_speech(self):
        with self.assertRaises(ValueError):
            self.grammar.set_inflection_class(self.house, self.strong)
        loose = self.lexicon.add("loose", ["loose"])
        with self.assertRaises(ValueError):
            self.grammar.set_inflection_class(loose, self.strong)
        self.assertIsNone(self.grammar.inflection_class_of(loose))

    def test_look_up_entries_by_class(self):
        self.grammar.set_inflection_class(self.sing, self.strong)
        self.assertEqual(self.lexicon.with_inflection_class(self.strong), [self.sing])
        # The default Class has every verb that didn't pick another one.
        self.assertEqual(self.lexicon.with_inflection_class(self.weak), [self.walk])
        self.assertEqual(self.lexicon.with_inflection_class(self.grammar.default_inflection_class(self.noun)), [self.house])
        self.assertEqual(self.lexicon.search(inflection_class=self.strong), [self.sing])
        self.assertEqual(self.lexicon.search("walk", inflection_class=self.strong), [])

    def test_removing_a_class_moves_its_entries_to_the_default(self):
        self.grammar.add_inflection_rule(self.strong, [self.past], self.affix("a", "PST"))
        self.grammar.set_inflection_class(self.sing, self.strong)
        self.grammar.remove_inflection_class(self.strong)
        self.assertIsNone(self.sing.inflection_class_id)
        self.assertIs(self.grammar.inflection_class_of(self.sing), self.weak)
        self.assertEqual(self.lexicon.with_inflection_class(self.weak), [self.walk, self.sing])
        self.assertEqual(self.grammar.inflection_rules, [])

    def test_changing_part_of_speech_goes_back_to_the_default(self):
        self.grammar.set_inflection_class(self.sing, self.strong)
        # Setting the same Part of Speech again keeps the Class.
        self.grammar.set_part_of_speech(self.sing, self.verb)
        self.assertEqual(self.sing.inflection_class_id, self.strong.id)
        # A new one puts it on that Part of Speech's default, since Classes belong to one Part of Speech.
        self.grammar.set_part_of_speech(self.sing, self.noun)
        self.assertIsNone(self.sing.inflection_class_id)
        self.assertIs(self.grammar.inflection_class_of(self.sing), self.grammar.default_inflection_class(self.noun))
        # Going back to verb doesn't bring the old Class back either.
        self.grammar.set_part_of_speech(self.sing, self.verb)
        self.assertIs(self.grammar.inflection_class_of(self.sing), self.weak)

    def test_removing_a_part_of_speech_clears_its_entries_classes(self):
        self.grammar.set_inflection_class(self.sing, self.strong)
        self.grammar.remove_part_of_speech(self.verb)
        self.assertIsNone(self.sing.inflection_class_id)
        self.assertIsNone(self.grammar.inflection_class_of(self.sing))
        self.assertIsNone(self.grammar.get_inflection_class(self.strong.id))

    def test_classes_and_entry_assignments_round_trip(self):
        self.grammar.add_inflection_rule(self.weak, [self.past], self.affix("ed", "PST"))
        self.grammar.add_inflection_rule(self.strong, [self.past], self.affix("a", "PST"))
        self.grammar.set_inflection_class(self.sing, self.strong)
        before = {entry.id: self.grammar.paradigm(entry).forms() for entry in self.lexicon}
        loaded = self.round_trip()
        grammar = loaded.languages[0].grammar
        lexicon = loaded.languages[0].lexicon
        verb = grammar.get_part_of_speech(self.verb.id)
        assert verb is not None
        self.assertEqual([(c.id, c.name, c.is_default) for c in grammar.inflection_classes_for(verb)],
                         [(self.weak.id, self.weak.name, True), (self.strong.id, "strong", False)])
        sing = lexicon.get(self.sing.id)
        walk = lexicon.get(self.walk.id)
        assert sing is not None and walk is not None
        self.assertEqual(sing.inflection_class_id, self.strong.id)
        self.assertIsNone(walk.inflection_class_id)
        self.assertEqual({entry.id: grammar.paradigm(entry).forms() for entry in lexicon}, before)
        self.assertFalse(loaded.is_dirty)

    def test_class_changes_round_trip_through_patches(self):
        self.project.save(self.file)
        self.grammar.set_inflection_class(self.sing, self.strong)
        self.grammar.rename_inflection_class(self.strong, "irregular")
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0]
        sing = loaded.lexicon.get(self.sing.id)
        assert sing is not None
        loaded_class = loaded.grammar.inflection_class_of(sing)
        assert loaded_class is not None
        self.assertEqual((loaded_class.id, loaded_class.name), (self.strong.id, "irregular"))

    def corrupt_entry_class(self, class_id: int):
        # Point the Entry's record at a Class by hand.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents._records[ChunkType.ENTRIES][self.house.id]
        assert isinstance(record, pb.Entry)
        record.inflection_class_id = class_id
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_entry_with_missing_class_is_corrupt(self):
        self.corrupt_entry_class(999999)

    def test_entry_with_another_part_of_speechs_class_is_corrupt(self):
        self.corrupt_entry_class(self.strong.id)

if __name__ == "__main__":
    unittest.main()
