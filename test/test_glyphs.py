# test/test_glyphs.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from glyphs import Contour, Outline, Point, PointKind, SegmentKind, outline_from_deltas, outline_to_deltas
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

ON, QUAD, CUBIC = PointKind.ON_CURVE, PointKind.QUADRATIC, PointKind.CUBIC

def square(left: int = 100, bottom: int = 0, size: int = 500) -> Contour:
    # Four straight lines.
    right, top = left + size, bottom + size
    return Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom)))

def drop() -> Contour:
    # A straight line, a quadratic curve, and a cubic curve.
    return Contour.from_segments([
        ((500, 0), SegmentKind.LINE, []),
        ((900, 0), SegmentKind.QUADRATIC, [(900, 400)]),
        ((500, 700), SegmentKind.CUBIC, [(300, 700), (100, 300)]),
    ])

def snapshot(project: Project) -> list:
    # Every Glyph with its Grapheme and outline, in order.
    return [(g.id, g.grapheme_id, g.outline) for g in project.glyphs]

class TestOutlines(unittest.TestCase):
    def test_segments(self):
        segments = drop().segments()
        self.assertEqual([s.kind for s in segments], [SegmentKind.LINE, SegmentKind.QUADRATIC, SegmentKind.CUBIC])
        # Each segment starts where the last one ended, and the last one closes the contour.
        self.assertEqual(segments[0].start, Point(500, 0))
        self.assertEqual(segments[1].controls, (Point(900, 400, QUAD),))
        self.assertEqual(segments[2].end, segments[0].start)
        self.assertEqual(len(square().segments()), 4)

    def test_segments_start_at_the_first_on_curve_point(self):
        # A contour can start on a control point, as long as the controls between on-curve points make sense.
        contour = Contour((Point(0, 500, CUBIC), Point(0, 0), Point(500, 0), Point(500, 500, CUBIC)))
        segments = contour.segments()
        self.assertEqual([s.kind for s in segments], [SegmentKind.LINE, SegmentKind.CUBIC])
        self.assertEqual(segments[1].controls, (Point(500, 500, CUBIC), Point(0, 500, CUBIC)))

    def test_bad_contours(self):
        bad = [
            (Point(0, 0),),
            (Point(0, 0, CUBIC), Point(10, 10, CUBIC)),
            # A lone cubic control, two quadratic controls, three cubic controls, and a mix.
            (Point(0, 0), Point(5, 5, CUBIC), Point(10, 0)),
            (Point(0, 0), Point(5, 5, QUAD), Point(6, 6, QUAD), Point(10, 0)),
            (Point(0, 0), Point(5, 5, CUBIC), Point(6, 6, CUBIC), Point(7, 7, CUBIC), Point(10, 0)),
            (Point(0, 0), Point(5, 5, QUAD), Point(6, 6, CUBIC), Point(10, 0)),
        ]
        for points in bad:
            with self.subTest(points=points):
                with self.assertRaises(ValueError):
                    Contour(points)
        with self.assertRaises(ValueError):
            Contour.from_segments([((0, 0), SegmentKind.CUBIC, [(1, 1)]), ((5, 5), SegmentKind.LINE, [])])

    def test_coordinates_are_whole_em_units(self):
        Point(-32768, 32767)
        for bad in (0.5, 40000, -40000, True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    Point(bad, 0)  # pyright: ignore[reportArgumentType]  Testing bad values.

    def test_bounds(self):
        self.assertIsNone(Outline().bounds())
        self.assertTrue(Outline().is_empty)
        self.assertEqual(Outline((square(), drop())).bounds(), (100, 0, 900, 700))

    def test_deltas(self):
        outline = Outline((square(), drop()))
        saved = outline_to_deltas(outline)
        self.assertEqual(saved[0], ([0, 0, 0, 0], [100, 0, 0, 500, 500, 0, 0, -500]))
        # The second contour carries on from the last point of the first.
        self.assertEqual(saved[1][1][:2], [500 - 600, 0 - 0])
        self.assertEqual(saved[1][0], [ON, ON, QUAD, ON, CUBIC, CUBIC])
        self.assertEqual(outline_from_deltas(saved), outline)

    def test_bad_deltas(self):
        for saved in ([([0, 0], [1, 2, 3])], [([0, 7], [1, 2, 3, 4])], [([1, 1], [1, 2, 3, 4])], [([0, 0], [40000, 0, 0, 0])]):
            with self.subTest(saved=saved):
                with self.assertRaises(ValueError):
                    outline_from_deltas(saved)

class TestGlyphs(unittest.TestCase):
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

    def test_set_and_get_an_outline(self):
        self.assertIsNone(self.glyphs.outline(self.tinco))
        self.assertFalse(self.tinco.has_glyph)
        # It was added without a code point, so it got an automatic one (#134) and can already be shown.
        self.assertEqual(self.tinco.code_point, 0xE000)
        self.assertTrue(self.tinco.is_displayable)
        outline = Outline((square(),))
        glyph = self.glyphs.set_outline(self.tinco, outline)
        self.assertEqual(self.glyphs.outline(self.tinco), outline)
        self.assertIs(self.glyphs.get(self.tinco), glyph)
        self.assertEqual(glyph.grapheme_id, self.tinco.id)
        # Drawing it keeps its code point, and it's still displayable.
        self.assertTrue(self.tinco.has_glyph)
        self.assertTrue(self.tinco.is_displayable)
        self.assertEqual(self.tinco.code_point, 0xE000)
        # Setting a new outline keeps the Glyph and its ID.
        again = self.glyphs.set_outline(self.tinco, Outline((drop(),)))
        self.assertIs(again, glyph)
        self.assertEqual(self.glyphs.outline(self.tinco), Outline((drop(),)))
        self.assertEqual(list(self.glyphs), [glyph])

    def test_empty_outline_and_remove(self):
        glyph = self.glyphs.set_outline(self.parma, Outline())
        self.assertTrue(self.parma.has_glyph)
        self.assertTrue(self.glyphs.outline(self.parma).is_empty)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.glyphs.remove(self.parma)
        self.assertIsNone(self.glyphs.get(self.parma))
        # A new Glyph gets a new ID.
        self.assertNotEqual(self.glyphs.set_outline(self.parma, Outline()).id, glyph.id)

    def test_only_graphemes_in_the_project(self):
        other = Project("Other").scripts.add("Other").add_grapheme("a")
        with self.assertRaises(KeyError):
            self.glyphs.set_outline(other, Outline())
        with self.assertRaises(TypeError):
            self.glyphs.set_outline(self.tinco, [square()])  # pyright: ignore[reportArgumentType]  Testing a bad value.

    def test_glyph_goes_with_its_grapheme(self):
        self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.glyphs.set_outline(self.parma, Outline((square(),)))
        self.script.remove_grapheme(self.tinco)
        self.assertEqual([g.grapheme_id for g in self.glyphs], [self.parma.id])
        with self.assertRaises(KeyError):
            self.glyphs.set_outline(self.tinco, Outline())
        self.project.scripts.remove(self.script)
        self.assertEqual(len(self.glyphs), 0)
        loaded = self.round_trip()
        self.assertEqual(len(loaded.glyphs), 0)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.GLYPHS), [])

    def test_round_trip(self):
        self.glyphs.set_outline(self.tinco, Outline((square(), square(200, 100, 300))))
        self.glyphs.set_outline(self.parma, Outline((drop(),)))
        latin = self.project.scripts.add_from_preset("Latin")
        self.glyphs.set_outline(latin.graphemes[0], Outline((square(-300, -200, 1500),)))
        self.glyphs.set_outline(latin.graphemes[1], Outline())
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        tinco = loaded.scripts.grapheme(self.tinco.id)
        assert tinco is not None
        self.assertTrue(tinco.is_displayable)
        self.assertEqual(loaded.glyphs.outline(tinco), Outline((square(), square(200, 100, 300))))
        self.assertFalse(loaded.is_dirty)
        # IDs aren't handed out again after loading.
        self.assertGreater(loaded.glyphs.set_outline(loaded.scripts.grapheme(latin.graphemes[2].id), Outline()).id,  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
                           max(g.id for g in self.glyphs))

    def test_points_are_saved_as_deltas(self):
        self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.project.save(self.file)
        record = FileContents.read(self.file).records(ChunkType.GLYPHS)[0]
        self.assertEqual(list(record.contours[0].deltas), [100, 0, 0, 500, 500, 0, 0, -500])
        # sint32 deltas are zigzag varints, so -500 takes two bytes, not ten.
        self.assertLess(len(record.SerializeToString()), 30)

    def test_edits_save_as_patches(self):
        self.glyphs.set_outline(self.tinco, Outline((square(),)))
        self.glyphs.set_outline(self.parma, Outline((square(),)))
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.glyphs.set_outline(self.tinco, Outline((drop(),)))
        self.assertTrue(self.project.is_dirty)
        self.glyphs.remove(self.parma)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        self.assertGreater(contents.patch_bytes, 0)
        loaded = Project.load(self.file)
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        self.assertFalse(self.project.is_dirty)

    def test_file_without_glyphs_loads(self):
        # Files from before Glyphs don't have the chunk.
        self.project.save(self.file)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.GLYPHS), [])
        loaded = Project.load(self.file)
        self.assertEqual(len(loaded.glyphs), 0)
        self.assertFalse(loaded.scripts.grapheme(self.tinco.id).has_glyph)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def corrupt(self, change):
        # Save a Glyph, break the file with `change`, and check it won't load.
        glyph = self.glyphs.set_outline(self.tinco, Outline((square(), drop())))
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, contents._records[ChunkType.GLYPHS][glyph.id])
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_glyph_of_a_missing_grapheme_is_corrupt(self):
        def change(contents, record):
            record.grapheme_id = 9999
        self.corrupt(change)

    def test_two_glyphs_for_one_grapheme_are_corrupt(self):
        def change(contents, record):
            copy = pb.Glyph()
            copy.CopyFrom(record)
            copy.id = 9999
            contents.add_record(ChunkType.GLYPHS, copy)
        self.corrupt(change)

    def test_bad_outlines_are_corrupt(self):
        def missing_y(contents, record):
            record.contours[0].deltas.pop()
        def unknown_kind(contents, record):
            record.contours[0].kinds[0] = 7
        def lone_control(contents, record):
            record.contours[1].kinds[2] = CUBIC
        def too_far(contents, record):
            record.contours[0].deltas[0] = 100000
        for change in (missing_y, unknown_kind, lone_control, too_far):
            with self.subTest(change=change.__name__):
                self.tearDown()
                self.setUp()
                self.corrupt(change)

    def test_chunk_is_critical(self):
        # An older app that doesn't know Glyphs has to refuse the file instead of dropping them.
        self.assertEqual(ChunkType.GLYPHS, 83)
        self.assertEqual(ChunkType.GLYPHS % 2, 1)

if __name__ == "__main__":
    unittest.main()
