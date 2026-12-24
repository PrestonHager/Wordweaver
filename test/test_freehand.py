# test/test_freehand.py

import math
import random
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from freehand import (DEFAULT_SMOOTHNESS, FreehandDrawing, bezier_point, check_shape, drawing_from_deltas, drawing_to_deltas, find_corners,
                      fit_cubics, fit_path, fit_shape, simplify, tolerances)
from glyphs import Contour, Outline, Point, SegmentKind
from wordweaver_project import Project
from wwformat import ChunkType, FileContents

CENTER, RADIUS = (500, 300), 300

def shaky_circle(wobble: float = 8, count: int = 360, seed: int = 1) -> list[tuple[int, int]]:
    # A circle drawn by a shaky hand: a slow wave plus some random jitter, rounded to the em grid like mouse points are.
    rng = random.Random(seed)
    points = []
    for i in range(count):
        angle = 2 * math.pi * i / count
        radius = RADIUS + wobble / 2 * math.sin(angle * 17) + rng.uniform(-wobble / 2, wobble / 2)
        points.append((round(CENTER[0] + radius * math.cos(angle)), round(CENTER[1] + radius * math.sin(angle))))
    return points

def shaky_square(left: int = 100, bottom: int = 0, size: int = 500, wobble: float = 3, seed: int = 2) -> list[tuple[int, int]]:
    # A square drawn by hand, going round counterclockwise from the bottom left.
    rng = random.Random(seed)
    corners = [(left, bottom), (left + size, bottom), (left + size, bottom + size), (left, bottom + size)]
    points = []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        for k in range(50):
            t = k / 50
            points.append((round(x0 + (x1 - x0) * t + rng.uniform(-wobble, wobble)), round(y0 + (y1 - y0) * t + rng.uniform(-wobble, wobble))))
    return points

def samples(contour: Contour, per_segment: int = 24) -> list[tuple[float, float]]:
    # Points all along a contour, to check its geometry instead of its exact control points.
    points = []
    for segment in contour.segments():
        ends = [(p.x, p.y) for p in (segment.start, *segment.controls, segment.end)]
        curve = (ends[0], ends[0], ends[1], ends[1]) if len(ends) == 2 else tuple(ends)
        points += [bezier_point(curve, k / per_segment) for k in range(per_segment)]  # pyright: ignore[reportArgumentType]  Always four points.
    return points

def off_circle(contour: Contour) -> float:
    # How far the contour ever gets from the true circle.
    return max(abs(math.hypot(x - CENTER[0], y - CENTER[1]) - RADIUS) for x, y in samples(contour))

class TestFitting(unittest.TestCase):
    def test_shaky_circle_gets_fewer_segments_with_more_smoothness(self):
        circle = shaky_circle()
        counts = [len(fit_shape(circle, smoothness).segments()) for smoothness in (0, 25, 50, 75, 100)]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertGreater(counts[0], 3 * counts[-1])
        # A smooth circle needs only a few curves, and none of them are straight lines.
        smooth = fit_shape(circle, 100)
        self.assertLessEqual(len(smooth.segments()), 4)
        self.assertTrue(all(segment.kind is SegmentKind.CUBIC for segment in smooth.segments()))

    def test_shaky_circle_stays_within_tolerance(self):
        wobble = 8
        circle = shaky_circle(wobble)
        for smoothness in (0, 10, 50, 90, 100):
            with self.subTest(smoothness=smoothness):
                simplify_tolerance, fit_tolerance = tolerances(smoothness)
                # The drawing is up to wobble off the circle, and simplifying and fitting can each move it by their tolerance.
                self.assertLess(off_circle(fit_shape(circle, smoothness)), wobble + simplify_tolerance + fit_tolerance + 1)

    def test_corners_stay_sharp(self):
        square = fit_shape(shaky_square(), DEFAULT_SMOOTHNESS)
        segments = square.segments()
        self.assertEqual([segment.kind for segment in segments], [SegmentKind.LINE] * 4)
        for segment, corner in zip(segments, [(100, 0), (600, 0), (600, 500), (100, 500)]):
            self.assertLessEqual(math.dist((segment.start.x, segment.start.y), corner), 10)

    def test_refitting_gives_the_same_result(self):
        circle = shaky_circle()
        self.assertEqual(fit_shape(circle, 40), fit_shape(list(circle), 40))
        # Whichever point the drawing started at, it's the same shape.
        self.assertLess(off_circle(fit_shape(circle[90:] + circle[:90], 40)), 30)

    def test_too_small_to_fit(self):
        for points in ([(0, 0)], [(0, 0), (0, 0), (5, 5)], [(0, 0), (1, 1), (2, 0), (1, 0)]):
            with self.subTest(points=points):
                with self.assertRaises(ValueError):
                    check_shape(points)
                with self.assertRaises(ValueError):
                    fit_shape(points)

    def test_smoothness_range(self):
        for bad in (-1, 101, 2.5, True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    fit_shape(shaky_square(), bad)  # pyright: ignore[reportArgumentType]  Testing bad values.
        low, high = tolerances(0), tolerances(100)
        self.assertLess(low[0], high[0])
        self.assertLess(low[1], high[1])

    def test_simplify(self):
        # Points within the threshold of a straight line go, and the ends stay.
        line = [(float(x), (x % 3) * 1.0) for x in range(0, 100)]
        self.assertEqual(simplify(line, 3), [line[0], line[-1]])
        self.assertGreater(len(simplify(line, 0.5)), 10)
        # A sharp bend stays.
        bend = [(0.0, 0.0), (50.0, 1.0), (100.0, 0.0), (100.0, 100.0)]
        self.assertEqual(simplify(bend, 5), [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0)])

    def test_open_paths(self):
        # The open fit is what pen strokes will use: it starts and ends where the drawing does.
        arc = [(500 + 300 * math.cos(math.pi * i / 60), 300 * math.sin(math.pi * i / 60)) for i in range(61)]
        cubics = fit_path(arc, 50, closed=False)
        self.assertLessEqual(len(cubics), 3)
        self.assertEqual(cubics[0][0], arc[0])
        self.assertEqual(cubics[-1][3], arc[-1])
        for a, b in zip(cubics, cubics[1:]):
            self.assertEqual(a[3], b[0])
        # Every drawn point is close to the fit.
        fitted = [bezier_point(cubic, k / 50) for cubic in cubics for k in range(51)]
        self.assertLess(max(min(math.dist(p, q) for q in fitted) for p in arc), tolerances(50)[1] + 1)
        self.assertEqual(len(fit_cubics([(0.0, 0.0), (10.0, 0.0)], 1)), 1)

    def test_corners(self):
        points = [(float(x), 0.0) for x in range(0, 200, 5)] + [(200.0, float(y)) for y in range(0, 200, 5)]
        self.assertEqual(find_corners(points, 20, closed=False), [40])
        self.assertEqual(find_corners([(300 * math.cos(a / 50), 300 * math.sin(a / 50)) for a in range(314)], 20, closed=True), [])

class TestFreehandDrawings(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Runes")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.parma = self.script.add_grapheme(0xE001, "parma")
        self.glyphs = self.project.glyphs
        self.drawing = FreehandDrawing((tuple(shaky_circle()), tuple(shaky_square(400, 200, 200))), 30)

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_drawings(self):
        self.assertTrue(FreehandDrawing().is_empty)
        self.assertEqual(FreehandDrawing().smoothness, DEFAULT_SMOOTHNESS)
        drawing = FreehandDrawing().with_shape(shaky_square())
        self.assertEqual(len(drawing.shapes), 1)
        self.assertEqual(drawing.at(80).smoothness, 80)
        self.assertEqual(drawing.at(80).shapes, drawing.shapes)
        self.assertTrue(drawing.without_shape(0).is_empty)
        # Moving the drawing moves its fit by the same amount.
        moved = drawing.moved(30, -20).fit().contours[0]
        self.assertEqual(moved.points, tuple(p.moved(p.x + 30, p.y - 20) for p in drawing.fit().contours[0].points))
        with self.assertRaises(ValueError):
            drawing.moved(40000, 0)
        self.assertEqual(drawing.fit(), Outline((fit_shape(shaky_square()),)))
        with self.assertRaises(ValueError):
            FreehandDrawing((((0, 0), (1, 1)),))
        with self.assertRaises(ValueError):
            FreehandDrawing((), 200)

    def test_fit_a_drawing(self):
        glyph = self.glyphs.fit_drawing(self.tinco, self.drawing, 60)
        self.assertTrue(glyph.is_freehand)
        self.assertEqual(glyph.drawing, self.drawing.at(60))
        self.assertEqual(glyph.outline, self.drawing.at(60).fit())
        self.assertEqual(len(glyph.outline.contours), 2)
        self.assertTrue(self.tinco.is_displayable)
        # Without a Smoothness, the drawing's own is used.
        self.assertEqual(self.glyphs.fit_drawing(self.parma, self.drawing).drawing.smoothness, 30)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_refit_keeps_the_glyph_and_drawing(self):
        glyph = self.glyphs.fit_drawing(self.tinco, self.drawing, 0)
        shaky = glyph.outline
        refitted = self.glyphs.refit(self.tinco, 100)
        self.assertIs(refitted, glyph)
        self.assertEqual(refitted.drawing.shapes, self.drawing.shapes)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertLess(len(refitted.outline.points()), len(shaky.points()))
        # Turning it back gives back exactly what it was.
        self.assertEqual(self.glyphs.refit(self.tinco, 0).outline, shaky)
        with self.assertRaises(ValueError):
            self.glyphs.refit(self.parma, 50)
        with self.assertRaises(ValueError):
            self.glyphs.refit(self.tinco, 101)

    def test_side_bearings_move_the_drawing(self):
        # Setting the left side bearing moves the shapes (#129), and the drawing goes with them, so refitting stays put.
        glyph = self.glyphs.fit_drawing(self.tinco, self.drawing)
        fitted, left = glyph.outline, glyph.left_side_bearing
        self.glyphs.set_side_bearings(self.tinco, left=left - 40)
        self.assertEqual(glyph.outline, fitted.moved(-40, 0))
        self.assertEqual(glyph.drawing, self.drawing.moved(-40, 0))
        self.assertEqual(self.glyphs.refit(self.tinco, 30).outline, fitted.moved(-40, 0))
        # Changing only the right side bearing doesn't move anything.
        self.glyphs.set_side_bearings(self.tinco, right=10)
        self.assertEqual(glyph.drawing, self.drawing.moved(-40, 0))

    def test_side_bearings_move_strokes_and_keep_the_fitted_count(self):
        # #131's pen strokes move with the contours too, and the count of fitted contours stays the same.
        drawing = self.drawing.with_stroke([(100, 100), (300, 400), (500, 100)], 40).with_stroke([(100, 300), (500, 300)], 40)
        glyph = self.glyphs.fit_drawing(self.tinco, drawing)
        fitted, count, left = glyph.outline, glyph.fitted_count, glyph.left_side_bearing
        self.assertGreater(count, len(drawing.shapes))
        self.glyphs.set_side_bearings(self.tinco, left=left + 25)
        self.assertEqual(glyph.fitted_count, count)
        self.assertEqual(glyph.drawing, drawing.moved(25, 0))
        loaded = self.round_trip()
        tinco = loaded.scripts.grapheme(self.tinco.id)
        assert tinco is not None
        self.assertEqual(loaded.glyphs.get(tinco).fitted_count, count)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(loaded.glyphs.refit(tinco).outline, fitted.moved(25, 0))

    def test_fixed_up_outline_keeps_its_drawing(self):
        glyph = self.glyphs.fit_drawing(self.tinco, self.drawing)
        # Fix one point by hand, and draw one more contour with the Bézier tools.
        first = glyph.outline.contours[0]
        fixed = Contour((first.points[0].moved(500, 0),) + first.points[1:])
        extra = Contour((Point(0, 0), Point(50, 0), Point(50, 50)))
        self.glyphs.set_outline(self.tinco, Outline((fixed, glyph.outline.contours[1], extra)), glyph.drawing)
        self.assertEqual(glyph.drawing, self.drawing)
        # The drawing's shapes come first in the outline, so it needs at least as many contours as shapes.
        with self.assertRaises(ValueError):
            self.glyphs.set_outline(self.tinco, Outline((fixed,)), glyph.drawing)
        with self.assertRaises(TypeError):
            self.glyphs.set_outline(self.tinco, Outline((fixed,)), "drawing")  # pyright: ignore[reportArgumentType]  Testing bad values.
        # Setting an outline without a drawing makes it a plain Glyph again.
        self.glyphs.set_outline(self.tinco, Outline((extra,)))
        self.assertFalse(glyph.is_freehand)

    def test_round_trip_and_refit(self):
        self.glyphs.fit_drawing(self.tinco, self.drawing, 35)
        self.glyphs.set_outline(self.parma, Outline((Contour((Point(0, 0), Point(50, 0), Point(50, 50))),)))
        loaded = self.round_trip()
        tinco = loaded.scripts.grapheme(self.tinco.id)
        parma = loaded.scripts.grapheme(self.parma.id)
        assert tinco is not None and parma is not None
        glyph = loaded.glyphs.get(tinco)
        assert glyph is not None
        self.assertEqual(glyph.id, self.glyphs.get(self.tinco).id)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(glyph.drawing, self.drawing.at(35))
        self.assertEqual(glyph.outline, self.glyphs.outline(self.tinco))
        self.assertFalse(loaded.glyphs.get(parma).is_freehand)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertFalse(loaded.is_dirty)
        # Refitting the loaded drawing gives the same outline as refitting the one in memory.
        self.assertEqual(loaded.glyphs.refit(tinco, 80).outline, self.glyphs.refit(self.tinco, 80).outline)

    def test_drawing_is_saved_as_deltas_in_an_ancillary_chunk(self):
        self.assertEqual(ChunkType.FREEHAND_DRAWINGS % 2, 0)
        drawing = FreehandDrawing((((100, 0), (600, 0), (600, 500)),), 20)
        glyph = self.glyphs.fit_drawing(self.tinco, drawing)
        self.project.save(self.file)
        record = FileContents.read(self.file).records(ChunkType.FREEHAND_DRAWINGS)[0]
        self.assertEqual(record.id, glyph.id)
        self.assertEqual(record.smoothness, 20)
        self.assertEqual(list(record.shapes[0].deltas), [100, 0, 500, 0, 0, 500])
        self.assertEqual(drawing_from_deltas(drawing_to_deltas(self.drawing), 30), self.drawing)

    def test_refit_and_remove_save_as_patches(self):
        # Small drawings, so the patch doesn't get compacted straight away.
        drawing = FreehandDrawing((tuple(shaky_circle(count=40)),), 35)
        self.glyphs.fit_drawing(self.tinco, drawing)
        self.glyphs.fit_drawing(self.parma, drawing)
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.save(self.file)
        self.glyphs.refit(self.tinco, 90)
        self.glyphs.remove(self.parma)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        loaded = Project.load(self.file)
        self.assertEqual([(g.id, g.outline, g.drawing) for g in loaded.glyphs], [(g.id, g.outline, g.drawing) for g in self.glyphs])

    def test_file_without_drawings_still_has_the_glyph(self):
        # An app that doesn't know the chunk skips it, so the Glyph loads as a plain outline.
        glyph = self.glyphs.fit_drawing(self.tinco, self.drawing)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.FREEHAND_DRAWINGS].clear()
        contents.write(self.file)
        loaded = Project.load(self.file)
        loaded_glyph = loaded.glyphs.get(loaded.scripts.grapheme(self.tinco.id))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        assert loaded_glyph is not None
        self.assertEqual(loaded_glyph.outline, glyph.outline)
        self.assertFalse(loaded_glyph.is_freehand)

    def test_drawings_that_dont_fit_are_dropped(self):
        def missing_glyph(record):
            record.id = 9999
        def missing_y(record):
            record.shapes[0].deltas.pop()
        def bad_smoothness(record):
            record.smoothness = 500
        def too_many_shapes(record):
            record.shapes.add().CopyFrom(record.shapes[0])
            record.shapes.add().CopyFrom(record.shapes[0])
        for change in (missing_glyph, missing_y, bad_smoothness, too_many_shapes):
            with self.subTest(change=change.__name__):
                self.tearDown()
                self.setUp()
                glyph = self.glyphs.fit_drawing(self.tinco, self.drawing)
                self.project.save(self.file)
                contents = FileContents.read(self.file)
                change(contents._records[ChunkType.FREEHAND_DRAWINGS][glyph.id])
                contents.write(self.file)
                loaded = Project.load(self.file)
                loaded_glyph = loaded.glyphs.get(loaded.scripts.grapheme(self.tinco.id))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
                assert loaded_glyph is not None
                self.assertEqual(loaded_glyph.outline, glyph.outline)
                self.assertFalse(loaded_glyph.is_freehand)

    def test_drawing_goes_with_its_glyph(self):
        self.glyphs.fit_drawing(self.tinco, self.drawing)
        self.glyphs.remove(self.tinco)
        self.project.save(self.file)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.FREEHAND_DRAWINGS), [])

if __name__ == "__main__":
    unittest.main()
