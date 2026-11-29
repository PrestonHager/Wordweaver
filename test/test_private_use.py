# test/test_private_use.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from wordweaver_project import Project
from writing import PrivateUseAssigner
from wwformat import ChunkType, FileContents

class TestPrivateUseAssigner(unittest.TestCase):
    def test_fills_the_basic_area_then_area_a_then_area_b(self):
        taken = {0xF8FF, 0xF0000}
        assigner = PrivateUseAssigner(lambda: taken)
        self.assertIsNone(assigner.last)
        self.assertEqual(assigner.next(), 0xE000)
        assigner.last = 0xF8FD
        # The taken ones are skipped, even across the gap between areas.
        self.assertEqual(assigner.next(), 0xF8FE)
        self.assertEqual(assigner.next(), 0xF0001)
        assigner.last = 0xFFFFD
        self.assertEqual(assigner.next(), 0x100000)
        assigner.last = 0x10FFFD
        with self.assertRaises(ValueError):
            assigner.next()
        self.assertEqual(assigner.last, 0x10FFFD)

    def test_last_must_be_private_use(self):
        assigner = PrivateUseAssigner(set)
        with self.assertRaises(ValueError):
            assigner.last = 0x61
        assigner.last = None
        self.assertEqual(assigner.next(), 0xE000)

class TestAutomaticCodePoints(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.scripts = self.project.scripts
        self.script = self.scripts.add("Runes")

    def tearDown(self):
        self.temp_dir.cleanup()

    def add(self, name: str, script=None) -> int:
        grapheme = (script or self.script).add_grapheme(name=name)
        assert grapheme.code_point is not None
        return grapheme.code_point

    def test_next_free_code_point_in_the_basic_area(self):
        self.assertEqual(self.add("one"), 0xE000)
        # A hand-set code point is skipped, and isn't changed.
        hand = self.script.add_grapheme(0xE001, "hand")
        self.assertEqual(self.add("two"), 0xE002)
        self.assertEqual(hand.code_point, 0xE001)
        self.assertEqual(self.scripts.last_private_use, 0xE002)

    def test_removed_code_points_are_not_reused(self):
        gone = self.script.add_grapheme(name="gone")
        self.script.remove_grapheme(gone)
        self.assertEqual(self.add("next"), 0xE001)
        # Removing a whole Script doesn't free its code points either.
        other = self.scripts.add("Other")
        self.add("x", other)
        self.scripts.remove(other)
        self.assertEqual(self.add("after"), 0xE003)

    def test_code_points_are_shared_by_the_project(self):
        # Two Scripts never get the same automatic code point, so their fonts can be installed side by side.
        other = self.scripts.add("Other")
        other.add_grapheme(0xE001, "hand")
        self.assertEqual(self.add("one"), 0xE000)
        self.assertEqual(self.add("two", other), 0xE002)
        self.assertEqual(self.add("three"), 0xE003)

    def test_hand_set_code_points_are_kept(self):
        a = self.script.add_grapheme("a")
        pua = self.script.add_grapheme(0xE123, "mine")
        auto = self.script.add_grapheme(name="auto")
        # Setting one by hand changes it, and leaves the others alone.
        self.script.set_code_point(auto, "b")
        self.assertEqual([g.code_point for g in self.script], [0x61, 0xE123, 0x62])
        # Asking for no code point keeps a Private Use one as it is, and swaps any other for the next automatic one.
        self.script.set_code_point(pua, None)
        self.assertEqual(pua.code_point, 0xE123)
        self.script.set_code_point(a, None)
        self.assertEqual(a.code_point, 0xE001)
        self.assertEqual(a.name, "latin small letter a")
        # A hand-set code point can't take one another Grapheme in the Script has.
        with self.assertRaises(ValueError):
            self.script.set_code_point(auto, 0xE001)

    def test_falls_back_to_area_a_when_the_basic_area_is_full(self):
        self.script.add_grapheme(0xF8FF, "hand")
        self.add("one")
        self.project.save(self.file)
        # Pretend the area has been filled up to its last but one code point.
        contents = FileContents.read(self.file)
        contents.get(ChunkType.PROJECT).last_private_use_code_point = 0xF8FD
        contents.write(self.file)
        loaded = Project.load(self.file)
        script = loaded.scripts.get(self.script.id)
        assert script is not None
        self.assertEqual(script.add_grapheme(name="last").code_point, 0xF8FE)
        self.assertEqual(script.add_grapheme(name="a1").code_point, 0xF0000)
        self.assertEqual(script.add_grapheme(name="a2").code_point, 0xF0001)

    def test_full_project_refuses_more(self):
        self.add("one")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents.get(ChunkType.PROJECT).last_private_use_code_point = 0x10FFFD
        contents.write(self.file)
        loaded = Project.load(self.file)
        script = loaded.scripts.get(self.script.id)
        assert script is not None
        with self.assertRaises(ValueError):
            script.add_grapheme(name="no room")
        self.assertEqual(len(script), 1)
        # A hand-set code point still works.
        script.add_grapheme("a")

    def test_code_points_stay_the_same_across_saves(self):
        one = self.add("one")
        gone = self.script.add_grapheme(name="gone")
        self.project.save(self.file)
        self.script.remove_grapheme(gone)
        # Saved as a patch, the last one handed out still counts.
        self.project.save(self.file)
        loaded = Project.load(self.file)
        script = loaded.scripts.get(self.script.id)
        assert script is not None
        self.assertEqual([g.code_point for g in script], [one])
        self.assertEqual(loaded.scripts.last_private_use, 0xE001)
        self.assertFalse(loaded.is_dirty)
        self.assertEqual(script.add_grapheme(name="new").code_point, 0xE002)
        loaded.save()
        again = Project.load(self.file)
        self.assertEqual([g.code_point for g in again.scripts.get(self.script.id)], [one, 0xE002])  # pyright: ignore[reportOptionalIterable]  None would fail the test anyway.

    def test_old_file_without_the_last_code_point(self):
        # Files from before automatic code points don't have the field, so it starts from the beginning, skipping what's taken.
        self.script.add_grapheme(0xE000, "hand")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        self.assertEqual(contents.get(ChunkType.PROJECT).last_private_use_code_point, 0)
        loaded = Project.load(self.file)
        self.assertIsNone(loaded.scripts.last_private_use)
        self.assertEqual(loaded.scripts.get(self.script.id).add_grapheme(name="new").code_point, 0xE001)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

if __name__ == "__main__":
    unittest.main()
