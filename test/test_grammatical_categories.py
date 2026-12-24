# test/test_grammatical_categories.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from leipzig import leipzig_abbreviation
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

class TestGrammaticalCategories(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.grammar = self.language.grammar
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_add_rename_and_remove_categories(self):
        tense = self.grammar.add_category(" tense ")
        number = self.grammar.add_category("number")
        self.assertEqual([c.name for c in self.grammar.categories], ["tense", "number"])
        self.grammar.rename_category(tense, "Tense")
        self.assertIs(self.grammar.find_category("TENSE"), tense)
        self.grammar.remove_category(number)
        self.assertEqual(self.grammar.categories, [tense])
        self.assertIsNone(self.grammar.get_category(number.id))
        with self.assertRaises(KeyError):
            self.grammar.rename_category(number, "count")

    def test_category_names_must_be_unique_and_not_blank(self):
        self.grammar.add_category("tense")
        case = self.grammar.add_category("case")
        with self.assertRaises(ValueError):
            self.grammar.add_category(" ")
        with self.assertRaises(ValueError):
            self.grammar.add_category("Tense")
        with self.assertRaises(ValueError):
            self.grammar.rename_category(case, "TENSE")

    def test_add_rename_and_remove_values(self):
        tense = self.grammar.add_category("tense")
        past = self.grammar.add_value(tense, "past")
        present = self.grammar.add_value(tense, "present")
        future = self.grammar.add_value(tense, "future")
        self.assertEqual([v.name for v in tense.values], ["past", "present", "future"])
        self.assertIs(self.grammar.get_value(past.id), past)
        self.assertIs(self.grammar.category_of(past), tense)
        self.assertEqual(past.category_id, tense.id)
        self.grammar.remove_value(present)
        self.assertEqual(tense.values, (past, future))
        self.assertIsNone(self.grammar.get_value(present.id))
        # Removing the Category takes its Values with it.
        self.grammar.remove_category(tense)
        self.assertIsNone(self.grammar.get_value(past.id))
        with self.assertRaises(KeyError):
            self.grammar.rename_value(past, "earlier")

    def test_value_names_are_unique_in_their_category(self):
        number = self.grammar.add_category("number")
        person = self.grammar.add_category("person")
        self.grammar.add_value(number, "singular")
        plural = self.grammar.add_value(number, "plural")
        with self.assertRaises(ValueError):
            self.grammar.add_value(number, "Singular")
        with self.assertRaises(ValueError):
            self.grammar.add_value(number, "  ")
        with self.assertRaises(ValueError):
            self.grammar.rename_value(plural, "SINGULAR")
        # Another Category can use the same name.
        self.grammar.add_value(person, "singular")

    def test_abbreviation_defaults_to_leipzig(self):
        tense = self.grammar.add_category("tense")
        self.assertEqual(self.grammar.add_value(tense, "Past").abbreviation, "PST")
        self.assertEqual(self.grammar.add_value(tense, "present").abbreviation, "PRS")
        self.assertEqual(self.grammar.add_value(tense, "future").abbreviation, "FUT")
        # A name with no standard abbreviation gets a blank one, and you can give your own.
        self.assertEqual(self.grammar.add_value(tense, "remote past").abbreviation, "")
        self.assertEqual(self.grammar.add_value(tense, "hodiernal", "HOD").abbreviation, "HOD")
        self.assertEqual(leipzig_abbreviation("  1st   person "), "1")
        self.assertEqual(leipzig_abbreviation("accusative"), "ACC")

    def test_abbreviation_is_editable(self):
        number = self.grammar.add_category("number")
        plural = self.grammar.add_value(number, "plural")
        self.grammar.set_abbreviation(plural, " pl ")
        self.assertEqual(plural.abbreviation, "pl")
        # Renaming keeps an abbreviation the user picked.
        self.grammar.rename_value(plural, "dual")
        self.assertEqual(plural.abbreviation, "pl")

    def test_renaming_updates_a_default_abbreviation(self):
        number = self.grammar.add_category("number")
        value = self.grammar.add_value(number, "plural")
        self.grammar.rename_value(value, "dual")
        self.assertEqual(value.abbreviation, "DU")
        self.grammar.rename_value(value, "paucal")
        self.assertEqual(value.abbreviation, "")
        self.grammar.rename_value(value, "singular")
        self.assertEqual(value.abbreviation, "SG")

    def test_link_categories_to_parts_of_speech(self):
        case = self.grammar.add_category("case", [self.noun])
        tense = self.grammar.add_category("tense")
        number = self.grammar.add_category("number")
        self.grammar.link_category(tense, self.verb)
        self.grammar.link_category(number, self.verb)
        self.grammar.link_category(number, self.noun)
        self.grammar.link_category(number, self.noun)
        self.assertEqual(self.grammar.categories_for(self.noun), [case, number])
        self.assertEqual(self.grammar.categories_for(self.verb), [tense, number])
        self.assertEqual(self.grammar.categories_for(None), [])
        self.assertEqual(self.grammar.parts_of_speech_of_category(number), [self.noun, self.verb])
        self.grammar.unlink_category(number, self.verb)
        self.assertEqual(self.grammar.categories_for(self.verb), [tense])

    def test_links_stay_in_their_language(self):
        other = self.project.add_language("Other")
        other_noun = other.grammar.add_part_of_speech("noun")
        case = self.grammar.add_category("case")
        with self.assertRaises(KeyError):
            self.grammar.link_category(case, other_noun)
        with self.assertRaises(KeyError):
            self.grammar.add_category("number", [other_noun])
        with self.assertRaises(KeyError):
            other.grammar.add_value(case, "nominative")

    def test_removing_a_part_of_speech_unlinks_it(self):
        number = self.grammar.add_category("number", [self.noun, self.verb])
        self.grammar.remove_part_of_speech(self.noun)
        self.assertEqual(number.part_of_speech_ids, (self.verb.id,))

    def test_order_is_editable(self):
        tense = self.grammar.add_category("tense", [self.verb])
        person = self.grammar.add_category("person", [self.verb])
        number = self.grammar.add_category("number", [self.verb])
        self.grammar.move_category(number, 0)
        self.assertEqual(self.grammar.categories_for(self.verb), [number, tense, person])
        self.grammar.move_category(number, 99)
        self.assertEqual(self.grammar.categories, [tense, person, number])
        past = self.grammar.add_value(tense, "past")
        present = self.grammar.add_value(tense, "present")
        future = self.grammar.add_value(tense, "future")
        self.grammar.move_value(future, 1)
        self.assertEqual(tense.values, (past, future, present))
        self.grammar.move_value(past, -5)
        self.assertEqual(tense.values, (past, future, present))

    def test_ids_are_stable_and_never_reused(self):
        tense = self.grammar.add_category("tense")
        past = self.grammar.add_value(tense, "past")
        self.assertEqual(len({self.noun.id, self.verb.id, tense.id, past.id}), 4)
        self.grammar.remove_value(past)
        self.assertNotEqual(self.grammar.add_value(tense, "past").id, past.id)

    def test_round_trip(self):
        case = self.grammar.add_category("case", [self.noun])
        tense = self.grammar.add_category("tense", [self.verb])
        number = self.grammar.add_category("number", [self.verb, self.noun])
        nominative = self.grammar.add_value(case, "nominative")
        accusative = self.grammar.add_value(case, "accusative", "OBJ")
        past = self.grammar.add_value(tense, "past")
        present = self.grammar.add_value(tense, "present")
        singular = self.grammar.add_value(number, "singular")
        plural = self.grammar.add_value(number, "plural")
        # Move things around, so the saved order isn't ID order.
        self.grammar.move_category(number, 0)
        self.grammar.move_value(present, 0)
        self.grammar.set_abbreviation(singular, "")
        loaded = self.round_trip().languages[0].grammar
        noun = loaded.get_part_of_speech(self.noun.id)
        verb = loaded.get_part_of_speech(self.verb.id)
        summary = [(c.id, c.name, c.part_of_speech_ids, [(v.id, v.name, v.abbreviation) for v in c.values]) for c in loaded.categories]
        self.assertEqual(summary, [
            (number.id, "number", (self.verb.id, self.noun.id), [(singular.id, "singular", ""), (plural.id, "plural", "PL")]),
            (case.id, "case", (self.noun.id,), [(nominative.id, "nominative", "NOM"), (accusative.id, "accusative", "OBJ")]),
            (tense.id, "tense", (self.verb.id,), [(present.id, "present", "PRS"), (past.id, "past", "PST")]),
        ])
        self.assertEqual([c.id for c in loaded.categories_for(noun)], [number.id, case.id])
        self.assertEqual([c.id for c in loaded.categories_for(verb)], [number.id, tense.id])
        loaded_past = loaded.get_value(past.id)
        assert loaded_past is not None
        self.assertEqual(loaded.category_of(loaded_past).id, tense.id)

    def test_edits_save_as_patches(self):
        tense = self.grammar.add_category("tense", [self.verb])
        number = self.grammar.add_category("number", [self.noun])
        past = self.grammar.add_value(tense, "past")
        future = self.grammar.add_value(tense, "future")
        # Fill the Lexicon a bit, or the patch would be big enough next to the file to write it out clean instead.
        for i in range(40):
            self.language.lexicon.add("ta", [f"word {i}"])
        self.project.save(self.file)
        # Now reorder, rename, relink, and remove some, then save again as a patch.
        self.grammar.move_category(number, 0)
        self.grammar.move_value(future, 0)
        self.grammar.rename_category(tense, "time")
        self.grammar.link_category(number, self.verb)
        self.grammar.remove_value(past)
        self.grammar.add_value(number, "plural")
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file).languages[0].grammar
        summary = [(c.name, c.part_of_speech_ids, [v.name for v in c.values]) for c in loaded.categories]
        self.assertEqual(summary, [("number", (self.noun.id, self.verb.id), ["plural"]), ("time", (self.verb.id,), ["future"])])

    def assert_corrupt_without(self, table: ChunkType, id: int):
        # Take one record out of the file by hand, leaving whatever points at it dangling.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        del contents._records[table][id]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_category_with_missing_part_of_speech_is_corrupt(self):
        self.grammar.add_category("case", [self.noun])
        self.assert_corrupt_without(ChunkType.PARTS_OF_SPEECH, self.noun.id)

    def test_value_with_missing_category_is_corrupt(self):
        case = self.grammar.add_category("case", [self.noun])
        self.grammar.add_value(case, "nominative")
        self.assert_corrupt_without(ChunkType.GRAMMATICAL_CATEGORIES, case.id)

if __name__ == "__main__":
    unittest.main()
