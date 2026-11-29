# test/test_scripts.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from wordweaver_project import Project, WritingDirection
from writing import PRESETS, parse_code_point
from wwformat import ChunkType, CorruptFileError, FileContents, pb

def snapshot(project: Project) -> list:
    # Everything about the Project's Scripts that should survive a save, in order.
    return [(s.id, s.name, s.direction, s.font, [(g.id, g.name, g.code_point) for g in s.graphemes]) for s in project.scripts]

class TestScripts(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.scripts = self.project.scripts

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_add_rename_and_remove_scripts(self):
        runes = self.scripts.add(" Runes ")
        latin = self.scripts.add("Latin", WritingDirection.LEFT_TO_RIGHT)
        self.assertEqual([s.name for s in self.scripts], ["Runes", "Latin"])
        self.assertEqual(runes.direction, WritingDirection.LEFT_TO_RIGHT)
        self.scripts.rename(runes, "Futhark")
        self.assertIs(self.scripts.find("futhark"), runes)
        self.scripts.remove(latin)
        self.assertEqual(list(self.scripts), [runes])
        self.assertIsNone(self.scripts.get(latin.id))
        self.assertNotIn(latin, self.scripts)
        with self.assertRaises(KeyError):
            self.scripts.remove(latin)

    def test_script_names_must_be_unique_and_not_blank(self):
        runes = self.scripts.add("Runes")
        other = self.scripts.add("Other")
        with self.assertRaises(ValueError):
            self.scripts.add("  ")
        with self.assertRaises(ValueError):
            self.scripts.add("RUNES")
        with self.assertRaises(ValueError):
            self.scripts.rename(other, "runes")
        # Renaming to its own name in another case is fine.
        self.scripts.rename(runes, "RUNES")
        self.assertEqual(runes.name, "RUNES")

    def test_writing_direction(self):
        script = self.scripts.add("Abjad", WritingDirection.RIGHT_TO_LEFT)
        self.assertEqual(script.direction, WritingDirection.RIGHT_TO_LEFT)
        script.direction = WritingDirection.TOP_TO_BOTTOM
        self.assertEqual(str(script.direction), "Top to bottom")
        with self.assertRaises(ValueError):
            script.direction = 7  # pyright: ignore[reportAttributeAccessIssue]  Testing a bad value.

    def test_add_graphemes_by_code_point(self):
        script = self.scripts.add("Romanization")
        a = script.add_grapheme(0x61)
        b = script.add_grapheme("U+0062", "bee")
        c = script.add_grapheme("c")
        self.assertEqual([g.code_point for g in script], [0x61, 0x62, 0x63])
        # Without a name, a Grapheme gets its Unicode name.
        self.assertEqual(a.name, "latin small letter a")
        self.assertEqual(b.name, "bee")
        self.assertEqual((c.text, c.notation), ("c", "U+0063"))
        self.assertEqual(script.text(), "abc")
        self.assertIs(script.grapheme_for(0x62), b)
        self.assertIs(self.scripts.grapheme(c.id), c)

    def test_code_points_are_checked(self):
        script = self.scripts.add("Romanization")
        script.add_grapheme("a")
        # Two Graphemes can't share a code point in one Script.
        with self.assertRaises(ValueError):
            script.add_grapheme(0x61)
        for bad in (0, -1, 0x110000, 0xD800, 0x0A, "nope", "U+", ""):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                script.add_grapheme(bad)
        self.assertEqual(len(script), 1)
        # The same code point is fine in another Script.
        self.scripts.add("Other").add_grapheme("a")

    def test_parse_code_point(self):
        self.assertEqual(parse_code_point("U+E000"), 0xE000)
        self.assertEqual(parse_code_point("u+e000"), 0xE000)
        self.assertEqual(parse_code_point("0x61"), 0x61)
        self.assertEqual(parse_code_point(" 1F600 "), 0x1F600)
        # A single character is always itself, even a hex digit.
        self.assertEqual(parse_code_point("a"), 0x61)
        self.assertEqual(parse_code_point("5"), 0x35)
        self.assertEqual(parse_code_point("ж"), ord("ж"))

    def test_rename_recode_move_and_remove_graphemes(self):
        script = self.scripts.add("Romanization")
        a, b, c = script.add_graphemes([0x61, 0x62, 0x63])
        script.rename_grapheme(a, " ay ")
        self.assertEqual((a.name, a.code_point), ("ay", 0x61))
        with self.assertRaises(ValueError):
            script.rename_grapheme(a, " ")
        script.set_code_point(b, "B")
        self.assertEqual((b.name, b.code_point), ("latin small letter b", 0x42))
        with self.assertRaises(ValueError):
            script.set_code_point(b, 0x63)
        script.move_grapheme(c, 0)
        self.assertEqual(script.graphemes, [c, a, b])
        script.remove_grapheme(a)
        self.assertEqual(script.graphemes, [c, b])
        with self.assertRaises(KeyError):
            script.remove_grapheme(a)
        # A Grapheme from another Script can't be changed through this one.
        stranger = self.scripts.add("Other").add_grapheme("x")
        with self.assertRaises(KeyError):
            script.rename_grapheme(stranger, "x")

    def test_graphemes_without_a_code_point_get_an_automatic_one(self):
        script = self.scripts.add("Glyphs")
        # It needs a name, since it has no Unicode name to fall back on.
        with self.assertRaises(ValueError):
            script.add_grapheme()
        sun = script.add_grapheme(name="sun")
        self.assertEqual(sun.code_point, 0xE000)
        self.assertTrue(sun.is_private_use)
        self.assertTrue(sun.is_displayable)
        self.assertEqual(sun.notation, "U+E000")
        self.assertEqual(script.add_grapheme(name="moon").code_point, 0xE001)
        a = script.add_grapheme("a")
        self.assertEqual(script.text(), "\ue000\ue001a")

    def test_private_use_graphemes_and_font(self):
        script = self.scripts.add("Tengwa", font=" My Tengwar Font ")
        self.assertEqual(script.font, "My Tengwar Font")
        tinco = script.add_grapheme("U+E000")
        self.assertTrue(tinco.is_private_use)
        self.assertTrue(tinco.is_displayable)
        # Private Use code points have no Unicode name, so they're named by code point until you name them.
        self.assertEqual(tinco.name, "U+E000")
        self.assertFalse(script.add_grapheme("a").is_private_use)
        self.assertTrue(script.add_grapheme(0xF0000).is_private_use)
        script.font = ""
        self.assertEqual(script.font, "")

    def test_start_from_a_preset(self):
        latin = self.scripts.add_from_preset("Latin")
        self.assertEqual(latin.name, "Latin")
        self.assertEqual(latin.text(), "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
        self.assertEqual(latin.graphemes[0].name, "latin capital letter a")
        cyrillic = self.scripts.add_from_preset(PRESETS["Cyrillic"], "Russian")
        self.assertEqual(cyrillic.name, "Russian")
        self.assertEqual(len(cyrillic), 66)
        self.assertTrue(cyrillic.text().startswith("АБВГДЕЁЖ"))
        # Right-to-left presets set the direction too.
        self.assertEqual(self.scripts.add_from_preset("Hebrew").direction, WritingDirection.RIGHT_TO_LEFT)
        self.assertEqual(len(self.scripts.add_from_preset("Arabic")), 28)
        # The name has to be free, like any Script.
        with self.assertRaises(ValueError):
            self.scripts.add_from_preset("Latin")
        with self.assertRaises(KeyError):
            self.scripts.add_from_preset("Klingon")
        # Every preset gives distinct, valid Graphemes.
        for preset in PRESETS.values():
            with self.subTest(preset=preset.name):
                self.assertEqual(len(set(preset.code_points)), len(preset.code_points))

    def test_add_graphemes_skips_ones_already_there(self):
        script = self.scripts.add("Mine")
        script.add_grapheme("b", "bee")
        added = script.add_graphemes([0x61, 0x62, 0x61, 0x63])
        self.assertEqual([g.code_point for g in added], [0x61, 0x63])
        self.assertEqual(script.text(), "bac")
        # A bad code point adds nothing.
        with self.assertRaises(ValueError):
            script.add_graphemes([0x64, 0xD800])
        self.assertEqual(len(script), 3)

    def test_ids_are_stable_and_never_reused(self):
        script = self.scripts.add("Mine")
        a = script.add_grapheme("a")
        entry = self.language.lexicon.add("ta", ["one"])
        self.assertEqual(len({self.language.id, script.id, a.id, entry.id}), 4)
        script.remove_grapheme(a)
        self.assertNotEqual(script.add_grapheme("a").id, a.id)
        self.scripts.remove(script)
        self.assertNotEqual(self.scripts.add("Mine").id, script.id)
        # Removed IDs aren't handed out again after loading, either.
        loaded = self.round_trip()
        self.assertGreater(loaded.scripts.add("New").id, max(a.id, script.id, entry.id))

    def test_round_trip(self):
        latin = self.scripts.add_from_preset("Latin")
        latin.rename_grapheme(latin.graphemes[0], "big a")
        tengwar = self.scripts.add("Tengwar", WritingDirection.LEFT_TO_RIGHT, "Tengwar Annatar")
        tengwar.add_grapheme("U+E000", "tinco")
        tengwar.add_grapheme(0xE001, "parma")
        tengwar.add_grapheme(name="unwritten")
        tengwar.remove_grapheme(tengwar.add_grapheme(name="removed"))
        tengwar.add_grapheme(0x10FFFD, "last")
        tengwar.move_grapheme(tengwar.graphemes[3], 1)
        self.scripts.add("Columns", WritingDirection.TOP_TO_BOTTOM)
        self.scripts.add_from_preset("Hebrew")
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        script = loaded.scripts.find("Tengwar")
        assert script is not None
        self.assertEqual(script.font, "Tengwar Annatar")
        self.assertEqual([g.name for g in script], ["tinco", "last", "parma", "unwritten"])
        self.assertTrue(script.graphemes[0].is_private_use)
        # The automatic code points come back, and the next one carries on after the removed one.
        self.assertEqual(script.graphemes[3].code_point, 0xE002)
        self.assertEqual(loaded.scripts.last_private_use, 0xE003)
        # And it saves the same again.
        self.assertFalse(loaded.is_dirty)

    def test_edits_save_as_patches(self):
        script = self.scripts.add("Mine")
        a, b = script.add_graphemes([0x61, 0x62])
        gone = self.scripts.add("Gone")
        gone.add_grapheme("x")
        # A bigger file, so the patch doesn't get compacted straight away.
        self.scripts.add_from_preset("Cyrillic")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        # Now change a bit of everything and save again as a patch.
        self.scripts.rename(script, "Ours")
        script.direction = WritingDirection.RIGHT_TO_LEFT
        script.font = "Some Font"
        script.rename_grapheme(a, "ay")
        script.remove_grapheme(b)
        script.add_grapheme(0xE000, "new")
        self.scripts.remove(gone)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        loaded = Project.load(self.file)
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        self.assertFalse(self.project.is_dirty)

    def test_file_without_scripts_loads(self):
        # Files from before Scripts don't have the chunks at all.
        self.language.lexicon.add("ta", ["one"])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        self.assertEqual(contents.records(ChunkType.SCRIPTS), [])
        loaded = Project.load(self.file)
        self.assertEqual(len(loaded.scripts), 0)
        loaded.scripts.add("Mine").add_grapheme("a")
        loaded.save()
        self.assertEqual(len(Project.load(self.file).scripts), 1)

    def test_unknown_direction_loads_left_to_right(self):
        script = self.scripts.add("Mine", WritingDirection.RIGHT_TO_LEFT)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.SCRIPTS][script.id].direction = 9  # pyright: ignore[reportAttributeAccessIssue]  A direction from a newer version.
        contents.write(self.file)
        self.assertEqual(Project.load(self.file).scripts.get(script.id).direction, WritingDirection.LEFT_TO_RIGHT)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_old_graphemes_without_a_code_point_get_one_on_load(self):
        # Files from before automatic code points could leave a Grapheme without one.
        script = self.scripts.add("Mine")
        a = script.add_grapheme("U+E000", "taken")
        sun, moon = script.add_grapheme("U+E001", "sun"), script.add_grapheme("b", "moon")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for grapheme in (sun, moon):
            contents._records[ChunkType.GRAPHEMES][grapheme.id].ClearField("code_point")
        contents.get(ChunkType.PROJECT).last_private_use_code_point = 0
        contents.write(self.file)
        loaded = Project.load(self.file)
        mine = loaded.scripts.get(script.id)
        assert mine is not None
        # They get the free ones in order, skipping the hand-set one.
        self.assertEqual([g.code_point for g in mine], [a.code_point, 0xE001, 0xE002])
        # The Project needs saving to keep them, and they're the same once it is.
        self.assertTrue(loaded.is_dirty)
        loaded.save()
        again = Project.load(self.file)
        self.assertEqual(snapshot(again), snapshot(loaded))
        self.assertFalse(again.is_dirty)

    def corrupt(self, change):
        # Save a Script with two Graphemes, break the file with `change`, and check it won't load.
        script = self.scripts.add("Mine")
        script.add_graphemes([0x61, 0x62])
        self.scripts.add("Other")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, script)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_grapheme_of_a_missing_script_is_corrupt(self):
        def change(contents, script):
            del contents._records[ChunkType.SCRIPTS][script.id]
        self.corrupt(change)

    def test_bad_code_point_is_corrupt(self):
        for bad in (0, 0x110000, 0xDFFF):
            with self.subTest(bad=bad):
                def change(contents, script, bad=bad):
                    contents._records[ChunkType.GRAPHEMES][script.graphemes[0].id].code_point = bad
                self.project = Project("Test Project")
                self.scripts = self.project.scripts
                self.corrupt(change)

    def test_shared_code_point_is_corrupt(self):
        def change(contents, script):
            contents._records[ChunkType.GRAPHEMES][script.graphemes[1].id].code_point = 0x61
        self.corrupt(change)

    def test_nameless_grapheme_is_corrupt(self):
        def change(contents, script):
            contents._records[ChunkType.GRAPHEMES][script.graphemes[1].id].name = 0
        self.corrupt(change)

    def test_scripts_with_the_same_name_are_corrupt(self):
        def change(contents, script):
            other = next(r for r in contents.records(ChunkType.SCRIPTS) if r.id != script.id)
            other.name = contents._records[ChunkType.SCRIPTS][script.id].name
        self.corrupt(change)

    def test_last_automatic_code_point_outside_private_use_is_corrupt(self):
        def change(contents, script):
            contents.get(ChunkType.PROJECT).last_private_use_code_point = 0x61
        self.corrupt(change)

    def test_chunks_are_critical(self):
        # An older app that doesn't know Scripts has to refuse the file instead of dropping them.
        self.assertEqual(ChunkType.SCRIPTS % 2, 1)
        self.assertEqual(ChunkType.GRAPHEMES % 2, 1)
        self.assertIsInstance(pb.Grapheme(), pb.Grapheme)

if __name__ == "__main__":
    unittest.main()
