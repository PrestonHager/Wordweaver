# test/test_glyph_metrics.py

import math
import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from glyphs import DEFAULT_ADVANCE_WIDTH, Contour, Outline, Point, SegmentKind
from guide_lines import DEFAULT_GUIDE_LINES, GuideLines
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

def square(left: int = 100, bottom: int = 0, size: int = 500) -> Contour:
    right, top = left + size, bottom + size
    return Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom)))

def bump() -> Contour:
    # A flat bottom from 200 to 600, and a cubic curve over the top whose handles stick out past both ends.
    return Contour.from_segments([
        ((200, 0), SegmentKind.LINE, []),
        ((600, 0), SegmentKind.CUBIC, [(800, 400), (0, 400)]),
    ])

def metrics(project: Project) -> list:
    return [(g.id, g.outline, g.advance_width) for g in project.glyphs]

class TestGuideLines(unittest.TestCase):
    def test_defaults(self):
        guides = GuideLines()
        self.assertEqual(guides, DEFAULT_GUIDE_LINES)
        self.assertEqual((guides.baseline, guides.x_height, guides.cap_height, guides.ascender, guides.descender), (0, 500, 700, 800, -200))
        self.assertEqual(guides.ascender - guides.descender, 1000)
        self.assertEqual([name for name, _ in guides.lines()], ["Ascender", "Cap height", "x-height", "Baseline", "Descender"])
        self.assertEqual((guides.top, guides.bottom), (800, -200))

    def test_changing_heights(self):
        guides = DEFAULT_GUIDE_LINES.changed(x_height=450, descender=-250)
        self.assertEqual((guides.x_height, guides.descender, guides.ascender), (450, -250, 800))
        # The x-height and cap height can go anywhere, even above the ascender, for Scripts that hang from a headline.
        self.assertEqual(DEFAULT_GUIDE_LINES.changed(x_height=900).top, 900)
        for bad in ({"ascender": -1}, {"descender": 1}, {"x_height": 40000}, {"cap_height": 0.5}, {"ascender": True}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    DEFAULT_GUIDE_LINES.changed(**bad)  # pyright: ignore[reportArgumentType]  Testing bad values.

    def test_every_script_has_its_own(self):
        project = Project("Test")
        runes, latin = project.scripts.add("Runes"), project.scripts.add("Latin")
        self.assertEqual(runes.guide_lines, DEFAULT_GUIDE_LINES)
        runes.guide_lines = runes.guide_lines.changed(cap_height=650)
        self.assertEqual(runes.guide_lines.cap_height, 650)
        self.assertEqual(latin.guide_lines, DEFAULT_GUIDE_LINES)
        with self.assertRaises(TypeError):
            runes.guide_lines = (500, 700, 800, -200)  # pyright: ignore[reportAttributeAccessIssue]  Testing a bad value.

class TestInkBounds(unittest.TestCase):
    def test_straight_lines(self):
        self.assertEqual(Outline((square(),)).ink_bounds(), (100, 0, 600, 500))
        self.assertIsNone(Outline().ink_bounds())

    def test_curves_dont_count_their_handles(self):
        outline = Outline((bump(),))
        self.assertEqual(outline.bounds(), (0, 0, 800, 400))
        left, bottom, right, top = outline.ink_bounds()  # pyright: ignore[reportGeneralTypeIssues]  It isn't empty.
        # The curve reaches past its ends, but not as far as its handles, and only three quarters of the way up.
        self.assertEqual((bottom, top), (0, 300))
        self.assertTrue(100 < left < 200, left)
        self.assertTrue(600 < right < 700, right)
        quadratic = Outline((Contour.from_segments([((0, 0), SegmentKind.LINE, []), ((400, 0), SegmentKind.QUADRATIC, [(200, 400)])]),))
        self.assertEqual(quadratic.ink_bounds(), (0, 0, 400, 200))

    def test_moved(self):
        self.assertEqual(Outline((square(),)).moved(50, -10), Outline((square(150, -10),)))
        with self.assertRaises(ValueError):
            Outline((square(),)).moved(32700, 0)

class TestGlyphMetrics(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Runes")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.parma = self.script.add_grapheme(0xE001, "parma")
        self.glyphs = self.project.glyphs

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_a_new_glyph_is_the_em_square_wide(self):
        glyph = self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.assertEqual(glyph.advance_width, DEFAULT_ADVANCE_WIDTH)
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing), (100, 400))

    def test_advance_width(self):
        glyph = self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.glyphs.set_advance_width(self.tinco, 700)
        self.assertEqual(glyph.advance_width, 700)
        # The shape stays put, so only the right side bearing changes. It can go below 0, for a shape that overhangs.
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing), (100, 100))
        self.glyphs.set_advance_width(self.tinco, 500)
        self.assertEqual(glyph.right_side_bearing, -100)
        # A new outline keeps the width.
        self.glyphs.set_outline(self.tinco, Outline((square(0),)))
        self.assertEqual(glyph.advance_width, 500)
        self.glyphs.set_advance_width(self.tinco, 0)
        for bad in (-1, 40000, 10.5):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.glyphs.set_advance_width(self.tinco, bad)  # pyright: ignore[reportArgumentType]  Testing bad values.
        self.assertEqual(glyph.advance_width, 0)

    def test_side_bearings(self):
        glyph = self.glyphs.set_outline(self.tinco, Outline((square(),)))
        # The left side bearing moves the shape, keeping the right side bearing, so the width grows.
        self.glyphs.set_side_bearings(self.tinco, left=60)
        self.assertEqual(glyph.outline, Outline((square(60),)))
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing, glyph.advance_width), (60, 400, 960))
        # The right side bearing sets the width.
        self.glyphs.set_side_bearings(self.tinco, right=40)
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing, glyph.advance_width), (60, 40, 600))
        self.glyphs.set_side_bearings(self.tinco, left=50, right=50)
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing, glyph.advance_width), (50, 50, 600))
        self.assertEqual(glyph.outline, Outline((square(50),)))
        # A negative left side bearing hangs into the Glyph before.
        self.glyphs.set_side_bearings(self.tinco, left=-20)
        self.assertEqual((glyph.left_side_bearing, glyph.advance_width), (-20, 530))
        # Nothing changes if it can't be done.
        with self.assertRaises(ValueError):
            self.glyphs.set_side_bearings(self.tinco, left=0, right=-600)
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing), (-20, 50))

    def test_side_bearings_of_curves_go_from_the_ink(self):
        glyph = self.glyphs.set_outline(self.tinco, Outline((bump(),)))
        self.glyphs.set_side_bearings(self.tinco, left=0, right=0)
        bounds = glyph.outline.ink_bounds()
        assert bounds is not None
        self.assertEqual(bounds[0], 0)
        self.assertEqual(glyph.advance_width, bounds[2])

    def test_blank_glyph(self):
        glyph = self.glyphs.set_outline(self.parma, Outline())
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing), (0, DEFAULT_ADVANCE_WIDTH))
        # There's no shape to move, so the right side bearing is the whole width, like a space.
        self.glyphs.set_side_bearings(self.parma, left=100, right=250)
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing, glyph.advance_width), (0, 250, 250))

    def test_freehand_drawing_moves_with_the_left_side_bearing(self):
        from freehand import FreehandDrawing
        circle = [(300 + round(200 * math.cos(i * math.pi / 16)), 300 + round(200 * math.sin(i * math.pi / 16))) for i in range(32)]
        glyph = self.glyphs.fit_drawing(self.tinco, FreehandDrawing().with_shape(circle))
        before = glyph.left_side_bearing
        self.glyphs.set_side_bearings(self.tinco, left=before - 50)
        self.assertEqual(glyph.left_side_bearing, before - 50)
        # Refitting the kept drawing puts the shape where it was moved to, not back where it was drawn.
        self.glyphs.refit(self.tinco, smoothness=80)
        self.assertLessEqual(abs(glyph.left_side_bearing - (before - 50)), 3)

    def test_needs_a_glyph(self):
        with self.assertRaises(KeyError):
            self.glyphs.set_advance_width(self.tinco, 500)
        with self.assertRaises(KeyError):
            self.glyphs.set_side_bearings(self.tinco, left=10)
        other = Project("Other").scripts.add("Other").add_grapheme("a")
        with self.assertRaises(KeyError):
            self.glyphs.set_advance_width(other, 500)

    def test_round_trip(self):
        self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.glyphs.set_side_bearings(self.tinco, left=40, right=30)
        self.glyphs.set_outline(self.parma, Outline())
        self.glyphs.set_advance_width(self.parma, 0)
        latin = self.project.scripts.add_from_preset("Latin")
        self.glyphs.set_outline(latin.graphemes[0], Outline((bump(),)))
        self.script.guide_lines = GuideLines(x_height=420, cap_height=0, ascender=900, descender=0)
        loaded = self.round_trip()
        self.assertEqual(metrics(loaded), metrics(self.project))
        self.assertEqual(loaded.glyphs.get(loaded.scripts.grapheme(self.parma.id)).advance_width, 0)  # pyright: ignore[reportOptionalMemberAccess, reportArgumentType]  None would fail the test anyway.
        self.assertEqual(loaded.scripts.find("Runes").guide_lines, GuideLines(420, 0, 900, 0))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(loaded.scripts.find("Latin").guide_lines, DEFAULT_GUIDE_LINES)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertFalse(loaded.is_dirty)

    def test_defaults_are_left_out_of_the_file(self):
        self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        self.assertFalse(contents.records(ChunkType.GLYPHS)[0].HasField("advance_width"))
        self.assertFalse(contents.records(ChunkType.SCRIPTS)[0].HasField("x_height"))

    def test_changes_save_as_patches(self):
        self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.save(self.file)
        self.glyphs.set_advance_width(self.tinco, 640)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.script.guide_lines = self.script.guide_lines.changed(ascender=750)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        loaded = Project.load(self.file)
        self.assertEqual(metrics(loaded), metrics(self.project))
        self.assertEqual(loaded.scripts.find("Runes").guide_lines.ascender, 750)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def corrupt(self, table: ChunkType, record_id: int, change):
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents._records[table][record_id])
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_bad_width_is_corrupt(self):
        glyph = self.glyphs.set_outline(self.tinco, Outline((square(),)))
        def change(record):
            record.advance_width = 40000
        self.corrupt(ChunkType.GLYPHS, glyph.id, change)

    def test_bad_guide_lines_are_corrupt(self):
        def ascender(record):
            record.ascender = -10
        def descender(record):
            record.descender = 10
        def too_far(record):
            record.x_height = 100000
        for change in (ascender, descender, too_far):
            with self.subTest(change=change.__name__):
                self.corrupt(ChunkType.SCRIPTS, self.script.id, change)

if __name__ == "__main__":
    unittest.main()
