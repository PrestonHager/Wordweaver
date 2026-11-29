# test/test_pen_stroke.py

import math
import random
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from freehand import FreehandDrawing, bezier_point, drawing_from_deltas, strokes_to_deltas
from glyphs import Contour, Outline, Point
from pen_stroke import (DEFAULT_STROKE_WIDTH, MAX_STROKE_WIDTH, MIN_STROKE_WIDTH, PenStroke, centre_line, check_width, fit_strokes,
                        strokes_from)
from wordweaver_project import Project
from wwformat import ChunkType, FileContents

def samples(contour: Contour, per_segment: int = 24) -> list[tuple[float, float]]:
    # Points all along a contour, to check its geometry instead of its exact control points.
    points = []
    for segment in contour.segments():
        ends = [(p.x, p.y) for p in (segment.start, *segment.controls, segment.end)]
        curve = (ends[0], ends[0], ends[1], ends[1]) if len(ends) == 2 else tuple(ends)
        points += [bezier_point(curve, k / per_segment) for k in range(per_segment)]  # pyright: ignore[reportArgumentType]  Always four points.
    return points

def area(contour: Contour) -> float:
    # Positive when it goes counterclockwise.
    points = samples(contour)
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2

def distance_to_polyline(point: tuple[float, float], line: list[tuple[float, float]]) -> float:
    if len(line) == 1:
        return math.dist(point, line[0])
    best = math.inf
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length2 = dx * dx + dy * dy
        t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length2))
        best = min(best, math.dist(point, (a[0] + dx * t, a[1] + dy * t)))
    return best

def winding(point: tuple[float, float], contours) -> tuple[int, int]:
    # How many times the contours go round a point counterclockwise, and how many contours it's inside (for even-odd).
    total = crossings = 0
    for contour in contours:
        polygon = samples(contour)
        inside = False
        turn = 0.0
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            if (a[1] > point[1]) != (b[1] > point[1]) and point[0] < a[0] + (point[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                inside = not inside
            turn += math.atan2((a[0] - point[0]) * (b[1] - point[1]) - (a[1] - point[1]) * (b[0] - point[0]),
                               (a[0] - point[0]) * (b[0] - point[0]) + (a[1] - point[1]) * (b[1] - point[1]))
        total += round(turn / (2 * math.pi))
        crossings += inside
    return total, crossings

def shaky_line(start=(100, 300), end=(700, 300), count=150, wobble=2, seed=1) -> list[tuple[int, int]]:
    rng = random.Random(seed)
    return [(round(start[0] + (end[0] - start[0]) * i / (count - 1) + rng.uniform(-wobble, wobble)),
             round(start[1] + (end[1] - start[1]) * i / (count - 1) + rng.uniform(-wobble, wobble))) for i in range(count)]

def ring(cx=500, cy=300, radius=250, count=100, turns=1.08) -> list[tuple[int, int]]:
    # A stroke going round a little more than once, so its ends overlap.
    return [(round(cx + radius * math.cos(2 * math.pi * turns * i / count)), round(cy + radius * math.sin(2 * math.pi * turns * i / count)))
            for i in range(count)]

class TestStrokeOutlines(unittest.TestCase):
    def assert_follows(self, contours, lines, radius, slack=2.5):
        # Every point of the outline is a pen's radius from the nearest centre line, give or take the fit.
        for contour in contours:
            for point in samples(contour):
                nearest = min(distance_to_polyline(point, line) for line in lines)
                self.assertLess(abs(nearest - radius), slack, point)

    def test_a_straight_stroke(self):
        stroke = PenStroke(tuple(shaky_line()), 80)
        (fitted,) = fit_strokes((stroke,))
        self.assertEqual(fitted.strokes, frozenset({0}))
        # It goes counterclockwise, and covers a band 80 wide with round ends.
        self.assertGreater(area(fitted.contour), 0)
        self.assertAlmostEqual(area(fitted.contour), 600 * 80 + math.pi * 40 ** 2, delta=600 * 80 * 0.03)
        self.assert_follows([fitted.contour], [centre_line(stroke.points)], 40)
        xs, ys = [x for x, _ in samples(fitted.contour)], [y for _, y in samples(fitted.contour)]
        left, right, bottom, top = min(xs), max(xs), min(ys), max(ys)
        self.assertAlmostEqual(left, 60, delta=4)
        self.assertAlmostEqual(right, 740, delta=4)
        self.assertAlmostEqual(top - bottom, 80, delta=6)

    def test_width_changes_the_outline(self):
        for width in (MIN_STROKE_WIDTH, 20, DEFAULT_STROKE_WIDTH, 200, MAX_STROKE_WIDTH):
            with self.subTest(width=width):
                stroke = PenStroke(tuple(shaky_line()), width)
                contours = [fitted.contour for fitted in fit_strokes((stroke,))]
                self.assertEqual(len(contours), 1)
                self.assert_follows(contours, [centre_line(stroke.points)], width / 2, slack=max(1.5, width * 0.02))

    def test_a_tap_is_a_dot(self):
        (fitted,) = fit_strokes((PenStroke(((500, 500),), 100),))
        for x, y in samples(fitted.contour):
            self.assertAlmostEqual(math.dist((x, y), (500, 500)), 50, delta=1.5)

    def test_crossing_strokes_are_joined(self):
        # An X: two strokes that cross. Joined into one outline, the middle is filled once, not cut out by even-odd.
        first = [(100 + i * 5, 100 + i * 5) for i in range(121)]
        second = [(100 + i * 5, 700 - i * 5) for i in range(121)]
        fitted = fit_strokes(strokes_from([first, second], 60))
        self.assertEqual(len(fitted), 1)
        self.assertEqual(fitted[0].strokes, frozenset({0, 1}))
        self.assertGreater(area(fitted[0].contour), 0)
        self.assert_follows([fitted[0].contour], [centre_line(first), centre_line(second)], 30)
        self.assertEqual(winding((400, 400), [fitted[0].contour]), (1, 1))
        # Between the arms, just past where their edges meet (30 * sqrt(2) above the crossing), is outside.
        self.assertEqual(winding((400, 450), [fitted[0].contour]), (0, 0))

    def test_a_loop_makes_a_hole(self):
        stroke = PenStroke(tuple(ring()), 60)
        fitted = fit_strokes((stroke,))
        self.assertEqual(len(fitted), 2)
        outer, hole = sorted((f.contour for f in fitted), key=area, reverse=True)
        # The outside goes counterclockwise and the hole clockwise, so nonzero and even-odd fill the same way.
        self.assertGreater(area(outer), 0)
        self.assertLess(area(hole), 0)
        contours = [outer, hole]
        for point, inside in (((500, 300), False), ((750, 300), True), ((500, 50), True), ((900, 300), False)):
            total, crossings = winding(point, contours)
            self.assertEqual(total != 0, inside, point)
            self.assertEqual(crossings % 2 == 1, inside, point)
        self.assert_follows(contours, [centre_line(stroke.points)], 30)

    def test_a_hairpin_has_no_hole(self):
        # A stroke that turns straight back on itself closer than its width.
        there = [(100 + i * 5, 300) for i in range(100)]
        back = [(595 - i * 5, 330) for i in range(100)]
        fitted = fit_strokes((PenStroke(tuple(there + back), 80),))
        self.assertEqual(len(fitted), 1)
        self.assertGreater(area(fitted[0].contour), 0)

    def test_separate_strokes_stay_separate(self):
        fitted = fit_strokes(strokes_from([shaky_line((100, 100), (700, 100)), shaky_line((100, 500), (700, 500))], 40))
        self.assertEqual(len(fitted), 2)
        self.assertEqual(sorted(sorted(f.strokes) for f in fitted), [[0], [1]])
        # They're in order from the bottom.
        self.assertEqual([f.strokes for f in fitted], [frozenset({0}), frozenset({1})])

    def test_always_closed_and_never_overlapping(self):
        # Random scribbles at random widths and Smoothness always give valid closed contours that each follow the pen's edge.
        rng = random.Random(7)
        for case in range(12):
            with self.subTest(case=case):
                lines = []
                for _ in range(rng.randint(1, 3)):
                    x, y = rng.uniform(100, 600), rng.uniform(0, 600)
                    angle = rng.uniform(0, 2 * math.pi)
                    points = []
                    for _ in range(rng.randint(1, 80)):
                        angle += rng.uniform(-0.6, 0.6)
                        x, y = x + 6 * math.cos(angle), y + 6 * math.sin(angle)
                        points.append((round(x), round(y)))
                    lines.append(points)
                width, smoothness = rng.randint(MIN_STROKE_WIDTH, 150), rng.randint(0, 100)
                fitted = fit_strokes(strokes_from(lines, width), smoothness)
                self.assertGreater(len(fitted), 0)
                for f in fitted:
                    # A Contour is closed by construction, and its last segment ends at its first point.
                    segments = f.contour.segments()
                    self.assertEqual(segments[-1].end, segments[0].start)
                    for a, b in zip(segments, segments[1:]):
                        self.assertEqual(a.end, b.start)
                self.assert_follows([f.contour for f in fitted], [centre_line(line, smoothness) for line in lines], width / 2,
                                    slack=max(2.5, width * 0.03))

    def test_smoothness_smooths_the_centre_line(self):
        rng = random.Random(3)
        wavy = [(100 + i * 4, round(300 + 10 * math.sin(i / 3) + rng.uniform(-4, 4))) for i in range(150)]
        counts = [len(fit_strokes((PenStroke(tuple(wavy), 40),), smoothness)[0].contour.segments()) for smoothness in (0, 50, 100)]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertGreater(counts[0], counts[-1])

    def test_same_every_time_and_moves_with_the_strokes(self):
        strokes = strokes_from([ring(), shaky_line()], 50)
        fitted = fit_strokes(strokes, 40)
        self.assertEqual(fit_strokes(strokes, 40), fitted)
        moved = fit_strokes(tuple(stroke.moved(37, -21) for stroke in strokes), 40)
        self.assertEqual([[(p.x - 37, p.y + 21, p.kind) for p in f.contour.points] for f in moved],
                         [[(p.x, p.y, p.kind) for p in f.contour.points] for f in fitted])

    def test_strokes_and_widths_are_checked(self):
        self.assertEqual(check_width(MIN_STROKE_WIDTH), MIN_STROKE_WIDTH)
        for width in (MIN_STROKE_WIDTH - 1, MAX_STROKE_WIDTH + 1, 2.5, True):
            with self.subTest(width=width):
                with self.assertRaises(ValueError):
                    PenStroke(((0, 0),), width)  # pyright: ignore[reportArgumentType]  Checking a bad width.
        with self.assertRaises(ValueError):
            PenStroke(())
        with self.assertRaises(ValueError):
            PenStroke(((0, 40000),))
        self.assertEqual(fit_strokes(()), ())

class TestStrokeDrawings(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        script = self.project.scripts.add("Tengwar")
        self.tinco = script.add_grapheme(name="tinco")
        self.parma = script.add_grapheme(name="parma")
        self.glyphs = self.project.glyphs
        self.triangle = ((100, 0), (600, 0), (350, 400))
        self.drawing = FreehandDrawing((self.triangle,), 30, strokes_from([ring(), shaky_line()], 60))
        self.directory = tempfile.TemporaryDirectory()
        self.file = path.join(self.directory.name, "test.wwproj")

    def tearDown(self):
        self.directory.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_drawings_with_strokes(self):
        drawing = FreehandDrawing().with_stroke(shaky_line())
        self.assertEqual(drawing.stroke_width, DEFAULT_STROKE_WIDTH)
        drawing = drawing.with_stroke([(10, 10)], 30).with_stroke([(20, 20), (40, 20)])
        self.assertEqual([stroke.width for stroke in drawing.strokes], [DEFAULT_STROKE_WIDTH, 30, 30])
        self.assertEqual([stroke.width for stroke in drawing.with_width(120).strokes], [120] * 3)
        self.assertEqual(len(drawing.without_strokes([0, 2]).strokes), 1)
        self.assertFalse(drawing.is_empty)
        self.assertEqual(drawing.moved(5, 5).strokes[1].points, ((15, 15),))
        self.assertEqual(drawing.at(80).strokes, drawing.strokes)
        with self.assertRaises(TypeError):
            FreehandDrawing((), 50, (((0, 0),),))  # pyright: ignore[reportArgumentType]  Checking a bad stroke.

    def test_shapes_come_before_strokes(self):
        outline = self.drawing.fit()
        # The triangle, then the ring's outside and hole, then the line (which crosses the ring, so it joins it).
        self.assertEqual(self.drawing.fitted_count, len(outline.contours))
        self.assertEqual(outline.contours[0], self.drawing.shape_contours()[0])
        self.assertEqual(outline.contours[1:], tuple(f.contour for f in self.drawing.stroke_contours()))

    def test_fit_and_refit_with_width_and_smoothness(self):
        glyph = self.glyphs.fit_drawing(self.tinco, self.drawing)
        self.assertTrue(glyph.is_freehand)
        self.assertEqual(glyph.fitted_count, self.drawing.fitted_count)
        thick = self.glyphs.refit(self.tinco, width=150)
        self.assertEqual({stroke.width for stroke in thick.drawing.strokes}, {150})  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(thick.drawing.smoothness, 30)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(thick.outline, self.drawing.with_width(150).fit())
        smooth = self.glyphs.refit(self.tinco, 90)
        self.assertEqual(smooth.outline, self.drawing.with_width(150).at(90).fit())
        # Back to how it was drawn gives the same outline as before.
        self.assertEqual(self.glyphs.refit(self.tinco, 30, 60).outline, self.drawing.fit())
        with self.assertRaises(ValueError):
            self.glyphs.refit(self.tinco, width=1)

    def test_set_outline_checks_the_fitted_count(self):
        outline = self.drawing.fit()
        extra = Outline(outline.contours + (Contour((Point(0, 0), Point(50, 0), Point(50, 50))),))
        glyph = self.glyphs.set_outline(self.tinco, extra, self.drawing)
        self.assertEqual(glyph.fitted_count, self.drawing.fitted_count)
        # Fixed up by hand, the strokes' contours can be fewer than a fit would make now. Their count is kept.
        glyph = self.glyphs.set_outline(self.tinco, Outline(outline.contours[:2]), self.drawing, 2)
        self.assertEqual(glyph.fitted_count, 2)
        for count in (0, len(outline.contours) + 1):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    self.glyphs.set_outline(self.tinco, outline, self.drawing, count)
        with self.assertRaises(ValueError):
            # Shapes only, so no contours for strokes.
            self.glyphs.set_outline(self.tinco, outline, FreehandDrawing((self.triangle,)), 2)
        self.assertEqual(self.glyphs.set_outline(self.tinco, outline).fitted_count, 0)

    def test_round_trip_and_refit(self):
        self.glyphs.fit_drawing(self.tinco, self.drawing)
        loaded = self.round_trip()
        tinco = loaded.scripts.grapheme(self.tinco.id)
        assert tinco is not None
        glyph = loaded.glyphs.get(tinco)
        assert glyph is not None
        self.assertEqual(glyph.drawing, self.drawing)
        self.assertEqual(glyph.fitted_count, self.drawing.fitted_count)
        self.assertEqual(glyph.outline, self.glyphs.outline(self.tinco))
        self.assertFalse(loaded.is_dirty)
        # Refitting the loaded strokes gives the same outline they were saved with, and as refitting the ones in memory.
        self.assertEqual(glyph.drawing.fit(), glyph.outline)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(loaded.glyphs.refit(tinco, 70, 100).outline, self.glyphs.refit(self.tinco, 70, 100).outline)

    def test_strokes_are_saved_as_deltas(self):
        drawing = FreehandDrawing((self.triangle,), 20, (PenStroke(((400, 0), (410, 5)), 30), PenStroke(((0, 0),), 40)))
        glyph = self.glyphs.fit_drawing(self.tinco, drawing)
        self.project.save(self.file)
        record = FileContents.read(self.file).records(ChunkType.FREEHAND_DRAWINGS)[0]
        self.assertEqual(record.id, glyph.id)
        # The strokes carry on from the triangle's last point.
        self.assertEqual([(list(s.deltas), s.width) for s in record.strokes], [([50, -400, 10, 5], 30), ([-410, -5], 40)])
        self.assertEqual(record.stroke_contours, glyph.fitted_count - 1)
        self.assertEqual(drawing_from_deltas([list(record.shapes[0].deltas)], 20, strokes_to_deltas(drawing)), drawing)

    def test_patches(self):
        self.glyphs.fit_drawing(self.tinco, self.drawing)
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.save(self.file)
        self.glyphs.refit(self.tinco, width=20)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual([(g.id, g.outline, g.drawing, g.fitted_count) for g in loaded.glyphs],
                         [(g.id, g.outline, g.drawing, g.fitted_count) for g in self.glyphs])

    def test_drawings_that_dont_fit_are_dropped(self):
        def too_many_stroke_contours(record):
            record.stroke_contours = 50
        def stroke_contours_without_strokes(record):
            del record.strokes[:]
        def missing_y(record):
            record.strokes[0].deltas.pop()
        def bad_width(record):
            record.strokes[0].width = 1
        def no_points(record):
            del record.strokes[0].deltas[:]
        for change in (too_many_stroke_contours, stroke_contours_without_strokes, missing_y, bad_width, no_points):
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
                self.assertEqual(loaded_glyph.fitted_count, 0)

if __name__ == "__main__":
    unittest.main()
