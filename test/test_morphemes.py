# test/test_morphemes.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, MorphemeInUseError, MorphemeRole
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError
from wwformat.contents import FileContents

class TestMorphemes(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Test")
        self.lexicon = self.language.lexicon
        # A Root, two Affixes, and a plain word to build things out of.
        self.sun = self.lexicon.add("sun", ["sun"])
        self.flower = self.lexicon.add("flawa", ["flower"])
        self.plural = self.lexicon.add("s", ["PL"])
        self.un = self.lexicon.add("an", ["not"])
        self.lexicon.set_morpheme_role(self.sun, MorphemeRole.ROOT)
        self.lexicon.set_morpheme_role(self.flower, MorphemeRole.ROOT)
        self.lexicon.set_morpheme_role(self.plural, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.lexicon.set_morpheme_role(self.un, MorphemeRole.AFFIX, AffixType.PREFIX)

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_new_entries_are_words(self):
        entry = self.lexicon.add("ta", ["one"])
        self.assertEqual(entry.morpheme_role, MorphemeRole.WORD)
        self.assertTrue(entry.is_word)
        self.assertIsNone(entry.affix_type)
        self.assertEqual(entry.morpheme_ids, ())

    def test_set_role(self):
        self.assertTrue(self.sun.is_root)
        self.assertTrue(self.plural.is_affix)
        self.assertEqual(self.plural.affix_type, AffixType.SUFFIX)
        # Making an Affix a Root drops its attachment type.
        self.lexicon.set_morpheme_role(self.plural, MorphemeRole.ROOT)
        self.assertIsNone(self.plural.affix_type)

    def test_affix_needs_an_attachment_type(self):
        entry = self.lexicon.add("ka", ["thing"])
        with self.assertRaises(ValueError):
            self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX)
        with self.assertRaises(ValueError):
            self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT, AffixType.PREFIX)
        self.assertTrue(entry.is_word)

    def test_word_built_from_morphemes(self):
        word = self.lexicon.add("ansuns", ["no suns"])
        self.lexicon.set_morphemes(word, [self.un, self.sun, self.plural])
        self.assertEqual(self.lexicon.morphemes_of(word), [self.un, self.sun, self.plural])
        self.assertEqual(word.morpheme_ids, (self.un.id, self.sun.id, self.plural.id))
        self.assertEqual(self.lexicon.built_from(self.sun), [word])

    def test_compound_of_two_roots(self):
        sunflower = self.lexicon.add("sunflawa", ["sunflower"])
        self.lexicon.set_morphemes(sunflower, [self.sun, self.flower])
        self.assertEqual(self.lexicon.morphemes_of(sunflower), [self.sun, self.flower])
        self.assertTrue(all(m.is_root for m in self.lexicon.morphemes_of(sunflower)))

    def test_bad_morphemes_are_refused(self):
        word = self.lexicon.add("sunsun", ["suns"])
        other_word = self.lexicon.add("ta", ["one"])
        with self.assertRaises(ValueError):
            self.lexicon.set_morphemes(word, [self.sun, other_word])
        with self.assertRaises(ValueError):
            self.lexicon.set_morphemes(word, [word])
        with self.assertRaises(ValueError):
            self.lexicon.set_morphemes(self.sun, [self.flower])
        other = self.project.add_language("Other").lexicon.add("x", ["x"])
        with self.assertRaises(KeyError):
            self.lexicon.set_morphemes(word, [other])
        # None of that changed the word.
        self.assertEqual(word.morpheme_ids, ())
        # A Morpheme can show up twice, like in reduplication.
        self.lexicon.set_morphemes(word, [self.sun, self.sun])
        self.assertEqual(self.lexicon.morphemes_of(word), [self.sun, self.sun])

    def test_role_changes_dont_break_words(self):
        word = self.lexicon.add("suns", ["suns"])
        self.lexicon.set_morphemes(word, [self.sun, self.plural])
        # A Morpheme in use can't become a word.
        with self.assertRaises(MorphemeInUseError) as caught:
            self.lexicon.set_morpheme_role(self.sun, MorphemeRole.WORD)
        self.assertEqual(caught.exception.words, [word])
        self.assertTrue(self.sun.is_root)
        # But it can switch between Root and Affix.
        self.lexicon.set_morpheme_role(self.sun, MorphemeRole.AFFIX, AffixType.INFIX)
        # A word with Morphemes has to clear them before it becomes a Root.
        with self.assertRaises(ValueError):
            self.lexicon.set_morpheme_role(word, MorphemeRole.ROOT)
        self.lexicon.set_morphemes(word, [])
        self.lexicon.set_morpheme_role(word, MorphemeRole.ROOT)
        self.assertTrue(word.is_root)

    def test_removing_a_morpheme_in_use(self):
        word = self.lexicon.add("suns", ["suns"])
        self.lexicon.set_morphemes(word, [self.sun, self.plural, self.sun])
        # First, it's blocked, and nothing changes.
        with self.assertRaises(MorphemeInUseError) as caught:
            self.lexicon.remove(self.sun)
        self.assertEqual(caught.exception.words, [word])
        self.assertIn(self.sun, self.lexicon)
        # Then removing it with unlink takes it out of the word too, so there's no broken link.
        self.lexicon.remove(self.sun, unlink=True)
        self.assertNotIn(self.sun, self.lexicon)
        self.assertEqual(self.lexicon.morphemes_of(word), [self.plural])
        loaded = self.round_trip().languages[0].lexicon
        self.assertEqual(loaded.get(word.id).morpheme_ids, (self.plural.id,))

    def test_removing_an_unused_morpheme(self):
        self.lexicon.remove(self.flower)
        self.assertNotIn(self.flower, self.lexicon)

    def test_with_role(self):
        word = self.lexicon.add("ta", ["one"])
        self.assertEqual(self.lexicon.with_role(), [self.sun, self.flower, self.plural, self.un])
        self.assertEqual(self.lexicon.with_role(MorphemeRole.AFFIX), [self.plural, self.un])
        self.assertEqual(self.lexicon.with_role(MorphemeRole.WORD), [word])

    def test_round_trip(self):
        circumfix = self.lexicon.add("ge", ["PTCP"])
        self.lexicon.set_morpheme_role(circumfix, MorphemeRole.AFFIX, AffixType.CIRCUMFIX)
        sunflower = self.lexicon.add("sunflawa", ["sunflower"])
        self.lexicon.set_morphemes(sunflower, [self.sun, self.flower])
        suns = self.lexicon.add("ansuns", ["no suns"])
        self.lexicon.set_morphemes(suns, [self.un, self.sun, self.plural])
        plain = self.lexicon.add("ta", ["one"])
        loaded = self.round_trip().languages[0].lexicon
        for entry in self.lexicon:
            other = loaded.get(entry.id)
            self.assertEqual((other.morpheme_role, other.affix_type, other.morpheme_ids),
                             (entry.morpheme_role, entry.affix_type, entry.morpheme_ids))
        loaded_sunflower = loaded.get(sunflower.id)
        assert loaded_sunflower is not None
        self.assertEqual([str(m.form) for m in loaded.morphemes_of(loaded_sunflower)], ["sun", "flawa"])
        self.assertEqual(loaded.get(circumfix.id).affix_type, AffixType.CIRCUMFIX)
        self.assertTrue(loaded.get(plain.id).is_word)

    def test_role_changes_are_saved_as_patches(self):
        self.project.save(self.file)
        word = self.lexicon.add("suns", ["suns"])
        self.lexicon.set_morphemes(word, [self.sun, self.plural])
        self.lexicon.set_morpheme_role(self.un, MorphemeRole.AFFIX, AffixType.INFIX)
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0].lexicon
        self.assertEqual(loaded.get(word.id).morpheme_ids, (self.sun.id, self.plural.id))
        self.assertEqual(loaded.get(self.un.id).affix_type, AffixType.INFIX)

    def test_broken_morpheme_link_in_a_file(self):
        word = self.lexicon.add("suns", ["suns"])
        self.lexicon.set_morphemes(word, [self.sun])
        self.project.save(self.file)
        # Point the word at an Entry that isn't in the file, the way a damaged file might.
        contents = FileContents.read(self.file)
        for record in contents.records(ChunkType.ENTRIES):
            if record.id == word.id:
                record.morpheme_ids[:] = [9999]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

if __name__ == "__main__":
    unittest.main()
