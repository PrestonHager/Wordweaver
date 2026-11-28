# test/test_parts_of_speech.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

class TestPartsOfSpeech(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.grammar = self.language.grammar

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_add_rename_and_remove(self):
        noun = self.grammar.add_part_of_speech(" noun ")
        verb = self.grammar.add_part_of_speech("verb")
        self.assertEqual([p.name for p in self.grammar.parts_of_speech], ["noun", "verb"])
        self.grammar.rename_part_of_speech(noun, "Substantive")
        self.assertEqual(noun.name, "Substantive")
        self.assertIs(self.grammar.find_part_of_speech("substantive"), noun)
        self.grammar.remove_part_of_speech(verb)
        self.assertEqual(self.grammar.parts_of_speech, [noun])
        self.assertIsNone(self.grammar.get_part_of_speech(verb.id))

    def test_names_must_be_unique_and_not_blank(self):
        noun = self.grammar.add_part_of_speech("noun")
        verb = self.grammar.add_part_of_speech("verb")
        with self.assertRaises(ValueError):
            self.grammar.add_part_of_speech("  ")
        with self.assertRaises(ValueError):
            self.grammar.add_part_of_speech("Noun")
        with self.assertRaises(ValueError):
            self.grammar.rename_part_of_speech(verb, "NOUN")
        # Renaming to its own name in a different case is fine.
        self.grammar.rename_part_of_speech(noun, "Noun")
        self.assertEqual(noun.name, "Noun")

    def test_each_language_has_its_own(self):
        other = self.project.add_language("Other")
        noun = self.grammar.add_part_of_speech("noun")
        # The same name can be used in another Language, but the records stay apart.
        other_noun = other.grammar.add_part_of_speech("noun")
        self.assertIsNot(noun, other_noun)
        entry = other.lexicon.add("ta", ["one"])
        with self.assertRaises(KeyError):
            other.grammar.set_part_of_speech(entry, noun)
        with self.assertRaises(KeyError):
            self.grammar.remove_part_of_speech(other_noun)

    def test_set_and_clear_on_an_entry(self):
        verb = self.grammar.add_part_of_speech("verb")
        entry = self.language.lexicon.add("ta", ["go"])
        self.assertIsNone(self.grammar.part_of_speech_of(entry))
        self.grammar.set_part_of_speech(entry, verb)
        self.assertEqual(entry.part_of_speech_id, verb.id)
        self.assertIs(self.grammar.part_of_speech_of(entry), verb)
        self.grammar.set_part_of_speech(entry, None)
        self.assertIsNone(entry.part_of_speech_id)

    def test_look_up_entries_by_part_of_speech(self):
        noun = self.grammar.add_part_of_speech("noun")
        verb = self.grammar.add_part_of_speech("verb")
        lexicon = self.language.lexicon
        dog = lexicon.add("ka", ["dog"])
        run = lexicon.add("ti", ["run"])
        cat = lexicon.add("kati", ["cat"])
        lexicon.add("pa", ["and"])
        for entry, part_of_speech in ((dog, noun), (run, verb), (cat, noun)):
            self.grammar.set_part_of_speech(entry, part_of_speech)
        self.assertEqual(lexicon.with_part_of_speech(noun), [dog, cat])
        self.assertEqual(lexicon.with_part_of_speech(verb), [run])
        # Search can filter by it too.
        self.assertEqual(lexicon.search("ca", part_of_speech=noun), [cat])
        self.assertEqual(lexicon.search(part_of_speech=verb), [run])

    def test_removing_clears_it_from_entries(self):
        noun = self.grammar.add_part_of_speech("noun")
        verb = self.grammar.add_part_of_speech("verb")
        dog = self.language.lexicon.add("ka", ["dog"])
        run = self.language.lexicon.add("ti", ["run"])
        self.grammar.set_part_of_speech(dog, noun)
        self.grammar.set_part_of_speech(run, verb)
        self.grammar.remove_part_of_speech(noun)
        self.assertIsNone(dog.part_of_speech_id)
        self.assertEqual(run.part_of_speech_id, verb.id)

    def test_ids_are_stable_and_never_reused(self):
        noun = self.grammar.add_part_of_speech("noun")
        entry = self.language.lexicon.add("ta", ["one"])
        self.assertEqual(len({self.language.id, noun.id, entry.id}), 3)
        self.grammar.remove_part_of_speech(noun)
        again = self.grammar.add_part_of_speech("noun")
        self.assertNotEqual(again.id, noun.id)

    def test_round_trip(self):
        noun = self.grammar.add_part_of_speech("noun")
        verb = self.grammar.add_part_of_speech("verb")
        dog = self.language.lexicon.add("ka", ["dog"])
        run = self.language.lexicon.add("ti", ["run"])
        bare = self.language.lexicon.add("pa", ["and"])
        self.grammar.set_part_of_speech(dog, noun)
        self.grammar.set_part_of_speech(run, verb)
        loaded = self.round_trip()
        language = loaded.languages[0]
        self.assertEqual([(p.id, p.name) for p in language.grammar.parts_of_speech], [(noun.id, "noun"), (verb.id, "verb")])
        self.assertEqual(language.lexicon.get(dog.id).part_of_speech_id, noun.id)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(language.lexicon.get(run.id).part_of_speech_id, verb.id)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIsNone(language.lexicon.get(bare.id).part_of_speech_id)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # New records after loading don't collide with the loaded ones.
        adjective = language.grammar.add_part_of_speech("adjective")
        self.assertGreater(adjective.id, max(noun.id, verb.id, bare.id))

    def test_edits_save_as_patches(self):
        noun = self.grammar.add_part_of_speech("noun")
        verb = self.grammar.add_part_of_speech("verb")
        dog = self.language.lexicon.add("ka", ["dog"])
        self.grammar.set_part_of_speech(dog, noun)
        self.project.save(self.file)
        # Now rename one, remove the other, and move the Entry over, then save again as a patch.
        self.grammar.rename_part_of_speech(verb, "action")
        self.grammar.set_part_of_speech(dog, verb)
        self.grammar.remove_part_of_speech(noun)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        loaded = Project.load(self.file).languages[0]
        self.assertEqual([(p.id, p.name) for p in loaded.grammar.parts_of_speech], [(verb.id, "action")])
        self.assertEqual(loaded.lexicon.get(dog.id).part_of_speech_id, verb.id)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertFalse(self.project.is_dirty)

    def test_entry_with_missing_part_of_speech_is_corrupt(self):
        noun = self.grammar.add_part_of_speech("noun")
        dog = self.language.lexicon.add("ka", ["dog"])
        self.grammar.set_part_of_speech(dog, noun)
        self.project.save(self.file)
        # Take the Part of Speech out of the file by hand, leaving the Entry pointing at it.
        contents = FileContents.read(self.file)
        del contents._records[ChunkType.PARTS_OF_SPEECH][noun.id]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

if __name__ == "__main__":
    unittest.main()
