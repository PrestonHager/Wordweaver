# test/test_components.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from wordweaver_project import Project
from writing import Component, ComponentPlacement, ComponentRole
from wwformat import ChunkType, CorruptFileError, FileContents

def snapshot(project: Project) -> list:
    # Every Grapheme's Components, by Script, which should survive a save.
    return [(s.id, [(g.id, g.components) for g in s.graphemes]) for s in project.scripts]

class TestComponents(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Hanzi")
        # 木 tree, 林 grove, 森 forest, 口 mouth, 囗 enclosure, 大 big, 因 cause.
        self.tree, self.grove, self.forest, self.mouth, self.box, self.big, self.cause = \
            self.script.add_graphemes([ord(c) for c in "木林森口囗大因"])

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_build_a_grapheme_from_components(self):
        self.assertFalse(self.grove.is_composed)
        left = self.script.add_component(self.grove, self.tree, ComponentRole.SEMANTIC)
        right = self.script.add_component(self.grove, self.tree, ComponentRole.SEMANTIC)
        self.assertTrue(self.grove.is_composed)
        # Without a placement, the first one goes on the left and the rest on the right.
        self.assertEqual(self.script.add_component(self.cause, self.big).placement, ComponentPlacement.LEFT)
        self.assertEqual(self.script.add_component(self.cause, self.box, index=0).placement, ComponentPlacement.LEFT)
        self.assertEqual(self.cause.components[1].placement, ComponentPlacement.LEFT)
        self.assertEqual(left, Component(self.tree.id, ComponentRole.SEMANTIC, ComponentPlacement.LEFT))
        self.assertEqual(right.placement, ComponentPlacement.RIGHT)
        # The same Component can be used twice.
        self.assertEqual(self.script.component_graphemes(self.grove), [self.tree, self.tree])
        # The list it hands out is a copy.
        self.grove.components.clear()
        self.assertEqual(len(self.grove.components), 2)

    def test_roles_and_placements(self):
        self.script.add_component(self.cause, self.box, placement=ComponentPlacement.AROUND)
        self.script.add_component(self.cause, self.big, ComponentRole.PHONETIC, ComponentPlacement.INSIDE)
        self.assertEqual([(c.role, c.placement) for c in self.cause.components],
                         [(ComponentRole.SHAPE, ComponentPlacement.AROUND), (ComponentRole.PHONETIC, ComponentPlacement.INSIDE)])
        self.assertEqual(str(ComponentRole.SEMANTIC), "Semantic Component")
        self.assertEqual(str(ComponentPlacement.ABOVE), "Above")
        # Plain numbers become the enums, and bad ones are refused.
        self.assertIs(Component(1, 2, 3).role, ComponentRole.PHONETIC)  # pyright: ignore[reportArgumentType]  Testing plain numbers.
        with self.assertRaises(ValueError):
            Component(1, 9)  # pyright: ignore[reportArgumentType]  Testing a bad role.

    def test_change_reorder_and_remove_components(self):
        self.script.add_component(self.cause, self.big)
        self.script.add_component(self.cause, self.box, index=0)
        self.assertEqual(self.script.component_graphemes(self.cause), [self.box, self.big])
        changed = self.script.change_component(self.cause, 1, placement=ComponentPlacement.INSIDE)
        self.assertEqual(changed, Component(self.big.id, ComponentRole.SHAPE, ComponentPlacement.INSIDE))
        self.script.change_component(self.cause, 0, role=ComponentRole.SEMANTIC)
        self.assertEqual(self.cause.components[0].role, ComponentRole.SEMANTIC)
        self.assertEqual(self.cause.components[0].placement, ComponentPlacement.LEFT)
        self.script.move_component(self.cause, 0, 5)
        self.assertEqual(self.script.component_graphemes(self.cause), [self.big, self.box])
        removed = self.script.remove_component(self.cause, 1)
        self.assertEqual(removed.grapheme_id, self.box.id)
        self.assertEqual(self.script.component_graphemes(self.cause), [self.big])
        # The Grapheme it pointed at is still in the Script.
        self.assertIn(self.box, self.script.graphemes)
        for bad in (1, -1):
            with self.assertRaises(IndexError):
                self.script.remove_component(self.cause, bad)
            with self.assertRaises(IndexError):
                self.script.change_component(self.cause, bad, ComponentRole.PHONETIC)
            with self.assertRaises(IndexError):
                self.script.move_component(self.cause, bad, 0)

    def test_set_components(self):
        self.script.set_components(self.forest, [Component(self.tree.id, placement=ComponentPlacement.ABOVE),
                                                 Component(self.grove.id, placement=ComponentPlacement.BELOW)])
        self.assertEqual(self.script.component_graphemes(self.forest), [self.tree, self.grove])
        # A bad one leaves the Components as they were.
        with self.assertRaises(ValueError):
            self.script.set_components(self.forest, [Component(self.big.id), Component(self.forest.id)])
        self.assertEqual(self.script.component_graphemes(self.forest), [self.tree, self.grove])
        self.script.set_components(self.forest, [])
        self.assertFalse(self.forest.is_composed)

    def test_a_grapheme_cant_contain_itself(self):
        with self.assertRaises(ValueError):
            self.script.add_component(self.tree, self.tree)
        # Nor through other Components: 森 is built from 林, which is built from 木.
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.forest, self.grove)
        self.assertTrue(self.script.contains(self.forest, self.tree))
        self.assertFalse(self.script.contains(self.tree, self.forest))
        for grapheme, part in ((self.tree, self.forest), (self.tree, self.grove), (self.grove, self.forest)):
            with self.subTest(grapheme=grapheme.name, part=part.name):
                with self.assertRaises(ValueError):
                    self.script.add_component(grapheme, part)
        self.assertFalse(self.tree.is_composed)
        # A Grapheme used twice in one place isn't a loop.
        self.script.add_component(self.forest, self.tree)
        self.script.add_component(self.forest, self.tree)

    def test_components_come_from_the_same_script(self):
        other = self.project.scripts.add("Latin").add_grapheme("a")
        with self.assertRaises(KeyError):
            self.script.add_component(self.grove, other)
        with self.assertRaises(KeyError):
            self.script.set_components(self.grove, [Component(other.id)])
        with self.assertRaises(KeyError):
            self.project.scripts.get(other.script_id).add_component(self.grove, other)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_graphemes_using_a_component(self):
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.forest, self.tree)
        self.script.add_component(self.forest, self.grove)
        self.script.add_component(self.cause, self.big)
        # Each Grapheme that uses it is listed once, in the Script's order.
        self.assertEqual(self.script.graphemes_using(self.tree), [self.grove, self.forest])
        self.assertEqual(self.script.graphemes_using(self.grove), [self.forest])
        self.assertEqual(self.script.graphemes_using(self.mouth), [])

    def test_removing_a_component_grapheme_takes_it_off_its_users(self):
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.forest, self.grove)
        self.script.add_component(self.forest, self.tree)
        users = self.script.remove_grapheme(self.tree)
        self.assertEqual(users, [self.grove, self.forest])
        self.assertFalse(self.grove.is_composed)
        self.assertEqual(self.script.component_graphemes(self.forest), [self.grove])
        self.assertEqual(self.script.remove_grapheme(self.mouth), [])

    def test_round_trip(self):
        self.script.add_component(self.grove, self.tree, ComponentRole.SEMANTIC)
        self.script.add_component(self.grove, self.tree, ComponentRole.SEMANTIC)
        self.script.add_component(self.forest, self.tree, placement=ComponentPlacement.ABOVE)
        self.script.add_component(self.forest, self.grove, placement=ComponentPlacement.BELOW)
        self.script.add_component(self.cause, self.box, ComponentRole.SEMANTIC, ComponentPlacement.AROUND)
        self.script.add_component(self.cause, self.big, ComponentRole.PHONETIC, ComponentPlacement.INSIDE)
        # A Grapheme built from one that comes after it, and from one without a code point.
        self.script.move_grapheme(self.cause, 0)
        stroke = self.script.add_grapheme(name="stroke")
        self.script.add_component(self.tree, stroke, placement=ComponentPlacement.OVER)
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        script = loaded.scripts.get(self.script.id)
        assert script is not None
        cause = script.get_grapheme(self.cause.id)
        assert cause is not None
        self.assertEqual([(g.text, c.role, c.placement) for g, c in zip(script.component_graphemes(cause), cause.components)],
                         [("囗", ComponentRole.SEMANTIC, ComponentPlacement.AROUND), ("大", ComponentRole.PHONETIC, ComponentPlacement.INSIDE)])
        self.assertEqual([g.text for g in script.graphemes_using(script.get_grapheme(self.tree.id))], ["林", "森"])  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        # Loops are still refused after loading: 森 is built from 木, which is built from the stroke.
        with self.assertRaises(ValueError):
            script.add_component(script.get_grapheme(stroke.id), script.get_grapheme(self.forest.id))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        self.assertFalse(loaded.is_dirty)

    def test_component_edits_save_as_patches(self):
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.cause, self.box)
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.script.add_component(self.grove, self.tree, ComponentRole.SEMANTIC)
        self.script.change_component(self.cause, 0, ComponentRole.SEMANTIC, ComponentPlacement.AROUND)
        self.script.add_component(self.cause, self.big, ComponentRole.PHONETIC, ComponentPlacement.INSIDE)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(snapshot(Project.load(self.file)), snapshot(self.project))
        # Taking them off is saved too.
        self.script.remove_component(self.cause, 1)
        self.script.remove_grapheme(self.tree)
        self.project.save(self.file)
        self.assertEqual(snapshot(Project.load(self.file)), snapshot(self.project))

    def test_file_without_components_loads(self):
        # Files from before Components have Graphemes without any.
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertTrue(all(not g.is_composed for s in loaded.scripts for g in s))

    def test_unknown_role_and_placement_load_as_defaults(self):
        self.script.add_component(self.cause, self.big, ComponentRole.PHONETIC, ComponentPlacement.INSIDE)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        component = contents._records[ChunkType.GRAPHEMES][self.cause.id].components[0]  # pyright: ignore[reportAttributeAccessIssue]  It is a pb.Grapheme.
        component.role = 9  # pyright: ignore[reportAttributeAccessIssue]  A role from a newer version.
        component.placement = 9  # pyright: ignore[reportAttributeAccessIssue]  A placement from a newer version.
        contents.write(self.file)
        cause = Project.load(self.file).scripts.grapheme(self.cause.id)
        assert cause is not None
        self.assertEqual(cause.components, [Component(self.big.id, ComponentRole.SHAPE, ComponentPlacement.LEFT)])

    def corrupt(self, change):
        # Save 林 built from 木, break the file with `change`, and check it won't load.
        self.script.add_component(self.grove, self.tree)
        self.project.scripts.add("Latin").add_grapheme("a")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_missing_component_is_corrupt(self):
        def change(contents):
            del contents._records[ChunkType.GRAPHEMES][self.tree.id]
        self.corrupt(change)

    def test_component_from_another_script_is_corrupt(self):
        def change(contents):
            other = next(r for r in contents.records(ChunkType.GRAPHEMES) if r.script_id != self.script.id)
            contents._records[ChunkType.GRAPHEMES][self.grove.id].components[0].grapheme_id = other.id
        self.corrupt(change)

    def test_grapheme_built_from_itself_is_corrupt(self):
        def directly(contents):
            contents._records[ChunkType.GRAPHEMES][self.grove.id].components.add(grapheme_id=self.grove.id)
        self.corrupt(directly)

        def through_another(contents):
            contents._records[ChunkType.GRAPHEMES][self.tree.id].components.add(grapheme_id=self.grove.id)
        self.setUp()
        self.corrupt(through_another)

if __name__ == "__main__":
    unittest.main()
