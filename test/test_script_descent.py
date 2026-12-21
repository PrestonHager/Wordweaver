# test/test_script_descent.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

class TestSourceGraphemes(unittest.TestCase):
    """Pictures, an old Script, and Runes, which evolved from it: "road" became ka, and ka became the Runes' ki."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("World")
        self.project.add_language("Sea")
        scripts = self.project.scripts
        self.pictures = scripts.add("Pictures")
        self.runes = scripts.add("Runes")
        self.road = self.pictures.add_grapheme(name="road")
        self.ka = self.runes.add_grapheme(name="ka")
        self.ki = self.runes.add_grapheme(name="ki")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_a_grapheme_can_evolve_from_one_in_another_script(self):
        scripts = self.project.scripts
        self.assertIsNone(scripts.source_of(self.ka))
        scripts.set_source(self.ka, self.road)
        scripts.set_source(self.ki, self.ka)
        self.assertIs(scripts.source_of(self.ka), self.road)
        self.assertEqual(self.ka.source_id, self.road.id)
        self.assertEqual(scripts.source_chain(self.ki), [self.ka, self.road])
        self.assertEqual(scripts.evolved_into(self.road), [self.ka])
        scripts.set_source(self.ki, None)
        self.assertEqual(scripts.source_chain(self.ki), [])

    def test_no_loops(self):
        scripts = self.project.scripts
        scripts.set_source(self.ka, self.road)
        with self.assertRaises(ValueError):
            scripts.set_source(self.road, self.ka)
        with self.assertRaises(ValueError):
            scripts.set_source(self.ka, self.ka)

    def test_both_have_to_be_in_the_project(self):
        other = Project("Other").scripts.add("Elsewhere").add_grapheme(name="x")
        with self.assertRaises(KeyError):
            self.project.scripts.set_source(self.ka, other)
        with self.assertRaises(KeyError):
            self.project.scripts.set_source(other, self.ka)

    def test_a_removed_source_counts_as_none(self):
        scripts = self.project.scripts
        scripts.set_source(self.ka, self.road)
        self.pictures.remove_grapheme(self.road)
        self.assertIsNone(scripts.source_of(self.ka))
        scripts.set_source(self.ki, self.ka)
        scripts.remove(self.runes)
        self.assertEqual(len(scripts), 1)

    def test_a_script_change_keeps_sources(self):
        from orthography import WritingSystemType
        from script_change import change_script
        scripts = self.project.scripts
        scripts.set_source(self.ka, self.road)
        language = self.project.languages[0]
        orthography = language.orthographies.add("Runic", self.runes, WritingSystemType.SYLLABARY)
        orthography.add_rule(("k", "a"), [self.ka])
        new = scripts.add("New Runes")
        # A copy evolved from the same source, and a move keeps its own.
        copied = change_script(self.project, orthography, new, copy=True).copied
        self.assertEqual([g.name for g in copied], ["ka"])
        self.assertIs(scripts.source_of(new.graphemes[0]), self.road)
        self.assertIs(scripts.source_of(self.ka), self.road)

    def test_sources_are_saved(self):
        scripts = self.project.scripts
        scripts.set_source(self.ka, self.road)
        scripts.set_source(self.ki, self.ka)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        runes = loaded.scripts.find("Runes")
        assert runes is not None
        ki = runes.graphemes[1]
        self.assertEqual([g.name for g in loaded.scripts.source_chain(ki)], ["ka", "road"])

    def test_a_removed_source_isnt_saved(self):
        self.project.scripts.set_source(self.ka, self.road)
        self.pictures.remove_grapheme(self.road)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        runes = loaded.scripts.find("Runes")
        assert runes is not None
        self.assertIsNone(runes.graphemes[0].source_id)

    def test_a_file_with_a_loop_is_corrupt(self):
        self.project.scripts.set_source(self.ka, self.road)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for record in contents.records(ChunkType.GRAPHEMES):
            if record.id == self.road.id:
                record.source_id = self.ka.id
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

if __name__ == '__main__':
    unittest.main()
