# test/test_glyph_composition.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from freehand import FreehandDrawing
from glyph_composition import AROUND_INSET, Box, Transform, frame, layout_cells
from glyphs import Contour, Outline, Point
from guide_lines import DEFAULT_GUIDE_LINES
from wordweaver_project import Project
from writing import FULL_SCALE, Component, ComponentPlacement, ComponentRole
from wwformat import ChunkType, CorruptFileError, FileContents, pb

LEFT, RIGHT, ABOVE, BELOW = ComponentPlacement.LEFT, ComponentPlacement.RIGHT, ComponentPlacement.ABOVE, ComponentPlacement.BELOW
INSIDE, AROUND, OVER = ComponentPlacement.INSIDE, ComponentPlacement.AROUND, ComponentPlacement.OVER

def box(left: int, bottom: int, right: int, top: int) -> Outline:
    return Outline((Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom))),))

# A part that fills its whole em box, from 0 to 1000 across and from the descender to the ascender, so it shows its cell exactly.
FULL = box(0, -200, 1000, 800)

def cell_of(box: Box | None) -> tuple[float, float, float, float] | None:
    return None if box is None else (round(box.left, 3), round(box.bottom, 3), round(box.right, 3), round(box.top, 3))

class TestLayout(unittest.TestCase):
    """Where each placement puts a Component, in the frame from 0 to 1000 across and from -200 to 800 up."""

    def setUp(self):
        self.frame = frame(DEFAULT_GUIDE_LINES)

    def cells(self, *placements: ComponentPlacement) -> list:
        return [cell_of(cell) for cell in layout_cells(list(placements), self.frame)]

    def test_frame(self):
        self.assertEqual(cell_of(self.frame), (0, -200, 1000, 800))

    def test_side_by_side(self):
        self.assertEqual(self.cells(LEFT, RIGHT), [(0, -200, 500, 800), (500, -200, 1000, 800)])
        # Left ones come first and Right ones last, whatever order they're in.
        self.assertEqual(self.cells(RIGHT, LEFT), [(500, -200, 1000, 800), (0, -200, 500, 800)])
        self.assertEqual(self.cells(LEFT, LEFT, RIGHT)[1], (333.333, -200, 666.667, 800))

    def test_one_above_another(self):
        self.assertEqual(self.cells(ABOVE, BELOW), [(0, 300, 1000, 800), (0, -200, 1000, 300)])
        # Each Below goes under the last, in order.
        self.assertEqual(self.cells(ABOVE, BELOW, BELOW), [(0, 466.667, 1000, 800), (0, 133.333, 1000, 466.667), (0, -200, 1000, 133.333)])

    def test_a_hangul_block(self):
        # An initial on the left and a vowel on the right share the top row, and the final goes under them.
        self.assertEqual(self.cells(LEFT, RIGHT, BELOW), [(0, 300, 500, 800), (500, 300, 1000, 800), (0, -200, 1000, 300)])

    def test_inside_and_around(self):
        inset = 1000 * AROUND_INSET
        self.assertEqual(self.cells(AROUND, INSIDE), [(0, -200, 1000, 800), (inset, -200 + inset, 1000 - inset, 800 - inset)])
        # Without anything Around, Inside is just in the middle row.
        self.assertEqual(self.cells(INSIDE), [(0, -200, 1000, 800)])

    def test_over_stays_where_it_was_drawn(self):
        self.assertEqual(self.cells(LEFT, OVER), [(0, -200, 1000, 800), None])

    def test_transforms_chain(self):
        first, second = Transform(2, 3, 10, 20), Transform(0.5, 1, -5, 7)
        x, y = first.apply(4, 5)
        self.assertEqual(first.then(second).apply(4, 5), second.apply(x, y))

class TestComposedGlyphs(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Hanzi")
        # 木 tree, 林 grove, 森 forest, 囗 enclosure, 大 big, 因 cause.
        self.tree, self.grove, self.forest, self.box, self.big, self.cause = self.script.add_graphemes([ord(c) for c in "木林森囗大因"])
        self.glyphs = self.project.glyphs
        self.script.add_component(self.grove, self.tree, placement=LEFT)
        self.script.add_component(self.grove, self.tree, placement=RIGHT)

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def part_bounds(self, grapheme) -> list:
        return [part.outline.ink_bounds() if part.outline is not None else None for part in self.glyphs.composition(grapheme).parts]

    def test_built_from_its_components_glyphs(self):
        self.glyphs.set_outline(self.tree, FULL)
        glyph = self.glyphs.get(self.grove)
        assert glyph is not None
        self.assertTrue(glyph.is_composed)
        self.assertTrue(self.grove.has_glyph)
        self.assertTrue(self.grove.is_displayable)
        # Each 木 is squeezed into its half.
        self.assertEqual(self.part_bounds(self.grove), [(0, -200, 500, 800), (500, -200, 1000, 800)])
        self.assertEqual(len(glyph.outline.contours), 2)
        self.assertEqual(self.glyphs.outline(self.grove), glyph.outline)
        # It's spaced like any other Glyph.
        self.assertEqual((glyph.advance_width, glyph.left_side_bearing, glyph.right_side_bearing), (1000, 0, 0))
        # A composed Glyph that hasn't been changed takes its Grapheme's ID and isn't kept.
        self.assertEqual(glyph.id, self.grove.id)
        self.assertIsNone(self.grove._glyph)

    def test_curves_keep_their_kinds(self):
        drop = Contour.from_segments([((0, 0), 0, []), ((1000, 0), 2, [(1000, 400), (600, 800)])])  # pyright: ignore[reportArgumentType]  Plain numbers for SegmentKind.
        self.glyphs.set_outline(self.tree, Outline((drop,)))
        composed = self.glyphs.outline(self.grove)
        assert composed is not None
        self.assertEqual([p.kind for p in composed.contours[1].points], [p.kind for p in drop.points])
        self.assertEqual([(p.x, p.y) for p in composed.contours[1].points], [(500, 0), (1000, 0), (1000, 400), (800, 800)])

    def test_missing_components(self):
        # Until every Component has a Glyph, the Grapheme shows from its code point.
        self.assertIsNone(self.glyphs.get(self.grove))
        self.assertFalse(self.grove.has_glyph)
        composition = self.glyphs.composition(self.grove)
        self.assertFalse(composition.is_complete)
        self.assertEqual(composition.missing, [self.tree])
        self.assertTrue(composition.outline.is_empty)
        # With one part drawn and one not, it's still missing that one, and only shows the drawn one in the composition.
        self.script.add_component(self.grove, self.big, placement=BELOW)
        self.glyphs.set_outline(self.tree, FULL)
        composition = self.glyphs.composition(self.grove)
        self.assertEqual(composition.missing, [self.big])
        self.assertEqual(len(composition.outline.contours), 2)
        self.assertIsNone(self.glyphs.outline(self.grove))
        self.glyphs.set_outline(self.big, FULL)
        self.assertIsNotNone(self.glyphs.outline(self.grove))
        # A Grapheme without Components isn't composed at all.
        self.assertEqual(self.glyphs.composition(self.big).parts, ())
        self.assertFalse(self.glyphs.composition(self.big).is_complete)

    def test_follows_its_components(self):
        self.glyphs.set_outline(self.tree, FULL)
        before = self.glyphs.outline(self.grove)
        # Editing 木 changes every Grapheme built from it.
        self.glyphs.set_outline(self.tree, box(0, 0, 500, 500))
        self.assertNotEqual(self.glyphs.outline(self.grove), before)
        self.assertEqual(self.part_bounds(self.grove), [(0, 0, 250, 500), (500, 0, 750, 500)])
        # So does changing a Component's placement, or taking it away.
        self.script.change_component(self.grove, 1, placement=BELOW)
        self.assertEqual(self.part_bounds(self.grove)[1], (0, -100, 500, 150))
        self.script.remove_component(self.grove, 1)
        self.assertEqual(len(self.glyphs.outline(self.grove).contours), 1)  # pyright: ignore[reportOptionalMemberAccess]
        # And taking the Glyph away from the part takes the composed Glyph away too.
        self.glyphs.remove(self.tree)
        self.assertIsNone(self.glyphs.get(self.grove))
        # Removing the part's Grapheme leaves no Components, so it's a plain Grapheme again.
        self.glyphs.set_outline(self.tree, FULL)
        self.script.remove_grapheme(self.tree)
        self.assertFalse(self.grove.is_composed)
        self.assertIsNone(self.glyphs.get(self.grove))

    def test_move_and_scale_a_component(self):
        self.glyphs.set_outline(self.tree, FULL)
        moved = self.script.change_component(self.grove, 0, offset=(30, -40))
        self.assertTrue(moved.is_adjusted)
        self.assertEqual(self.part_bounds(self.grove)[0], (30, -240, 530, 760))
        # Scaling is around the middle of its spot, which is at 250, 300.
        self.script.change_component(self.grove, 0, offset=(0, 0), scale=(500, 2 * FULL_SCALE))
        self.assertEqual(self.part_bounds(self.grove)[0], (125, -700, 375, 1300))
        # The other one is where its placement put it.
        self.assertEqual(self.part_bounds(self.grove)[1], (500, -200, 1000, 800))
        # Changing the placement keeps the move and scale.
        changed = self.script.change_component(self.grove, 0, placement=ABOVE)
        self.assertEqual(changed.scale, (500, 2 * FULL_SCALE))

    def test_bad_moves_and_scales(self):
        for offset, scale in (((40000, 0), (1000, 1000)), ((0, 0), (0, 1000)), ((0, 0), (1000, 20000)), ((0.5, 0), (1000, 1000))):
            with self.assertRaises(ValueError):
                self.script.change_component(self.grove, 0, offset=offset, scale=scale)  # pyright: ignore[reportArgumentType]  Testing a float.
        self.assertEqual(self.grove.components[0], Component(self.tree.id, ComponentRole.SHAPE, LEFT))
        with self.assertRaises(ValueError):
            Component(self.tree.id, scale=(1000,))  # pyright: ignore[reportArgumentType]  Testing one number.

    def test_scaled_past_the_grid_stops_at_its_edge(self):
        self.glyphs.set_outline(self.tree, FULL)
        self.script.change_component(self.grove, 0, scale=(10 * FULL_SCALE, 10 * FULL_SCALE), offset=(32000, 0))
        bounds = self.glyphs.outline(self.grove).ink_bounds()  # pyright: ignore[reportOptionalMemberAccess]
        assert bounds is not None
        self.assertEqual(bounds[2], 32767)

    def test_nested_composition(self):
        # 森 is 木 above 林, and 林 is itself two 木.
        self.script.add_component(self.forest, self.tree, placement=ABOVE)
        self.script.add_component(self.forest, self.grove, placement=BELOW)
        self.assertIsNone(self.glyphs.get(self.forest))
        self.assertEqual(self.glyphs.composition(self.forest).missing, [self.tree, self.grove])
        self.glyphs.set_outline(self.tree, FULL)
        self.assertTrue(self.forest.has_glyph)
        outline = self.glyphs.outline(self.forest)
        assert outline is not None
        self.assertEqual([c.points[0].x for c in outline.contours], [0, 0, 500])
        self.assertEqual([contour_bounds(c) for c in outline.contours],
                         [(0, 300, 1000, 800), (0, -200, 500, 300), (500, -200, 1000, 300)])
        # Editing 木 reaches 森 through 林.
        self.glyphs.set_outline(self.tree, box(0, -200, 500, 800))
        self.assertEqual(contour_bounds(self.glyphs.outline(self.forest).contours[2]), (500, -200, 750, 300))  # pyright: ignore[reportOptionalMemberAccess]
        # And 林's own Glyph is used as it is, so an override drawn for it shows in 森 too.
        self.glyphs.set_outline(self.grove, box(0, 0, 1000, 100))
        self.assertEqual(contour_bounds(self.glyphs.outline(self.forest).contours[1]), (0, -100, 1000, -50))  # pyright: ignore[reportOptionalMemberAccess]

    def test_around_and_inside(self):
        self.script.add_component(self.cause, self.box, placement=AROUND)
        self.script.add_component(self.cause, self.big, placement=INSIDE)
        self.glyphs.set_outline(self.box, FULL)
        self.glyphs.set_outline(self.big, FULL)
        self.assertEqual(self.part_bounds(self.cause), [(0, -200, 1000, 800), (200, 0, 800, 600)])

    def test_loops_cant_happen(self):
        # Scripts refuse loops, so composing never goes round forever, and a loop forced in anyway just has no Glyph.
        self.glyphs.set_outline(self.tree, FULL)
        self.grove._components.append(Component(self.grove.id))
        self.assertFalse(self.grove.has_glyph)
        self.assertIsNone(self.glyphs.get(self.grove))
        self.assertTrue(self.glyphs.composition(self.grove).parts[2].is_missing)

    def test_a_part_with_no_width(self):
        # A mark with no width is stretched by its shape instead.
        self.glyphs.set_outline(self.big, box(100, 0, 300, 100))
        self.glyphs.set_advance_width(self.big, 0)
        self.script.add_component(self.cause, self.big, placement=LEFT)
        self.assertEqual(self.part_bounds(self.cause), [(0, 0, 1000, 100)])

    def test_override(self):
        self.glyphs.set_outline(self.tree, FULL)
        self.assertFalse(self.glyphs.has_override(self.grove))
        drawn = box(100, 100, 200, 200)
        glyph = self.glyphs.set_outline(self.grove, drawn)
        self.assertTrue(self.glyphs.has_override(self.grove))
        self.assertFalse(glyph.is_composed)
        # The override doesn't follow the Components any more.
        self.glyphs.set_outline(self.tree, box(0, 0, 10, 10))
        self.assertEqual(self.glyphs.outline(self.grove), drawn)
        # It shows even while a Component is missing.
        self.glyphs.remove(self.tree)
        self.assertEqual(self.glyphs.outline(self.grove), drawn)
        self.glyphs.set_outline(self.tree, FULL)
        # Clearing it brings composition back, keeping the Glyph and its width.
        self.glyphs.set_advance_width(self.grove, 1200)
        cleared = self.glyphs.clear_override(self.grove)
        assert cleared is not None
        self.assertIs(cleared, glyph)
        self.assertTrue(cleared.is_composed)
        self.assertFalse(self.glyphs.has_override(self.grove))
        self.assertEqual(cleared.advance_width, 1200)
        self.assertEqual(self.part_bounds(self.grove)[0], (0, -200, 500, 800))
        self.assertEqual(cleared.outline, self.glyphs.composition(self.grove).outline)
        # A Grapheme that isn't composed has nothing to follow.
        with self.assertRaises(ValueError):
            self.glyphs.clear_override(self.tree)

    def test_a_freehand_override(self):
        self.glyphs.set_outline(self.tree, FULL)
        drawing = FreehandDrawing((((100, 100), (400, 100), (400, 400), (100, 400)),))
        self.glyphs.fit_drawing(self.grove, drawing)
        self.assertTrue(self.glyphs.has_override(self.grove))
        glyph = self.glyphs.clear_override(self.grove)
        assert glyph is not None
        self.assertIsNone(glyph.drawing)
        with self.assertRaises(ValueError):
            self.glyphs.refit(self.grove, 50)

    def test_a_freehand_part(self):
        # A part's fitted outline is used like any other. The composed Glyph has no drawing of its own, and refitting the part recomposes it.
        drawing = FreehandDrawing((((100, 100), (900, 100), (900, 700), (100, 700)),))
        self.glyphs.fit_drawing(self.tree, drawing)
        glyph = self.glyphs.get(self.grove)
        assert glyph is not None
        self.assertIsNone(glyph.drawing)
        self.assertEqual(len(glyph.outline.contours), 2)
        before = glyph.outline
        self.glyphs.set_side_bearings(self.tree, left=300)
        self.assertNotEqual(self.glyphs.outline(self.grove), before)

    def test_removing_the_override(self):
        self.glyphs.set_outline(self.tree, FULL)
        self.glyphs.set_outline(self.grove, box(0, 0, 10, 10))
        self.glyphs.remove(self.grove)
        glyph = self.glyphs.get(self.grove)
        assert glyph is not None
        self.assertTrue(glyph.is_composed)

    def test_a_drawn_glyph_becomes_an_override(self):
        # A Grapheme drawn before it was built from Components keeps its drawing.
        drawn = box(0, 0, 10, 10)
        self.glyphs.set_outline(self.big, drawn)
        self.glyphs.set_outline(self.tree, FULL)
        self.script.add_component(self.big, self.tree)
        self.assertTrue(self.glyphs.has_override(self.big))
        self.assertEqual(self.glyphs.outline(self.big), drawn)

    def test_width_and_side_bearings(self):
        self.glyphs.set_outline(self.tree, box(0, -200, 800, 800))
        glyph = self.glyphs.set_advance_width(self.grove, 1100)
        self.assertTrue(glyph.is_composed)
        # Now it's kept, to hold its width.
        self.assertIs(self.grove._glyph, glyph)
        self.assertEqual(glyph.id, self.grove.id)
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing), (0, 200))
        # Moving the left side moves every Component.
        self.glyphs.set_side_bearings(self.grove, left=50)
        self.assertEqual([c.offset for c in self.grove.components], [(50, 0), (50, 0)])
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing, glyph.advance_width), (50, 200, 1150))
        self.glyphs.set_side_bearings(self.grove, right=0)
        self.assertEqual(glyph.advance_width, 950)
        with self.assertRaises(ValueError):
            self.glyphs.set_side_bearings(self.grove, left=40000)
        self.assertEqual([c.offset for c in self.grove.components], [(50, 0), (50, 0)])
        # Without every Component drawn, there's no Glyph to space.
        with self.assertRaises(KeyError):
            self.glyphs.set_advance_width(self.forest, 900)

    def test_every_glyph(self):
        self.glyphs.set_outline(self.tree, FULL)
        self.assertEqual([g.grapheme_id for g in self.glyphs], [self.tree.id, self.grove.id])
        self.assertEqual(len(self.glyphs), 2)

    def test_round_trip(self):
        self.glyphs.set_outline(self.tree, FULL)
        self.script.add_component(self.forest, self.tree, placement=ABOVE)
        self.script.add_component(self.forest, self.grove, placement=BELOW)
        self.script.change_component(self.grove, 1, offset=(-20, 35), scale=(900, 1100))
        self.glyphs.set_advance_width(self.grove, 1200)
        override = box(1, 2, 3, 4)
        self.script.add_component(self.cause, self.box, placement=AROUND)
        self.glyphs.set_outline(self.cause, override)
        grove_outline, forest_outline = self.glyphs.outline(self.grove), self.glyphs.outline(self.forest)

        loaded = self.round_trip()
        self.assertFalse(loaded.is_dirty)
        script = loaded.scripts.get(self.script.id)
        assert script is not None
        grove, forest, cause = (script.get_grapheme(g.id) for g in (self.grove, self.forest, self.cause))
        assert grove is not None and forest is not None and cause is not None
        self.assertEqual(grove.components, self.grove.components)
        self.assertEqual(grove.components[1].offset, (-20, 35))
        self.assertEqual(grove.components[1].scale, (900, 1100))
        glyph = loaded.glyphs.get(grove)
        assert glyph is not None
        self.assertTrue(glyph.is_composed)
        self.assertEqual((glyph.id, glyph.advance_width), (self.grove.id, 1200))
        self.assertEqual(loaded.glyphs.outline(grove), grove_outline)
        self.assertEqual(loaded.glyphs.outline(forest), forest_outline)
        self.assertTrue(loaded.glyphs.has_override(cause))
        self.assertEqual(loaded.glyphs.outline(cause), override)
        # It still follows its Components after loading.
        tree = script.get_grapheme(self.tree.id)
        assert tree is not None
        loaded.glyphs.set_outline(tree, box(0, 0, 100, 100))
        self.assertNotEqual(loaded.glyphs.outline(grove), grove_outline)
        self.assertTrue(loaded.is_dirty)
        # And a cleared override is saved too.
        loaded.glyphs.clear_override(cause)
        loaded.save()
        again = Project.load(self.file)
        cause = again.scripts.grapheme(self.cause.id)
        assert cause is not None
        self.assertFalse(again.glyphs.has_override(cause))

    def test_saved_records(self):
        self.glyphs.set_outline(self.tree, FULL)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        # The composed Glyph isn't saved until it has a width, and Components that weren't moved save no more than before.
        self.assertEqual([g.grapheme_id for g in contents.records(ChunkType.GLYPHS)], [self.tree.id])
        grove = next(g for g in contents.records(ChunkType.GRAPHEMES) if g.id == self.grove.id)
        self.assertEqual(grove.components[0].SerializeToString(), pb.Component(grapheme_id=self.tree.id).SerializeToString())
        self.glyphs.set_advance_width(self.grove, 900)
        self.project.save(self.file)
        glyph = next(g for g in FileContents.read(self.file).records(ChunkType.GLYPHS) if g.grapheme_id == self.grove.id)
        self.assertTrue(glyph.composed)
        self.assertEqual(len(glyph.contours), 0)

    def test_patch_saves(self):
        self.glyphs.set_outline(self.tree, FULL)
        self.project.save(self.file)
        self.script.change_component(self.grove, 0, offset=(5, 5))
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        loaded = Project.load(self.file)
        grove = loaded.scripts.grapheme(self.grove.id)
        assert grove is not None
        self.assertEqual(grove.components[0].offset, (5, 5))

    def corrupt(self, change) -> None:
        self.glyphs.set_outline(self.tree, FULL)
        self.glyphs.set_advance_width(self.grove, 900)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_corrupt_composed_glyph_with_contours(self):
        def change(contents):
            glyph = contents._records[ChunkType.GLYPHS][self.grove.id]
            glyph.contours.append(pb.GlyphContour(kinds=[0, 0], deltas=[0, 0, 10, 10]))  # pyright: ignore[reportArgumentType]  Plain numbers for GlyphPointKind.
        self.corrupt(change)

    def test_corrupt_scale(self):
        def change(contents):
            grove = contents._records[ChunkType.GRAPHEMES][self.grove.id]
            grove.components[0].x_scale = 0
        self.corrupt(change)

    def test_corrupt_offset(self):
        def change(contents):
            grove = contents._records[ChunkType.GRAPHEMES][self.grove.id]
            grove.components[0].x_offset = 40000
        self.corrupt(change)

def contour_bounds(contour: Contour) -> tuple[int, int, int, int] | None:
    return Outline((contour,)).ink_bounds()

if __name__ == '__main__':
    unittest.main()
