# test/test_glyph_derivation.py

import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from freehand import FreehandDrawing
from glyph_derivation import DerivationStep, StepKind, derive_glyph, parse_step, parse_steps
from glyphs import Contour, Outline, Point, PointKind
from pen_stroke import PenStroke
from wordweaver_project import Project

# A T: a bar across the top, and a stem down from its middle.
BAR = PenStroke(((100, 700), (500, 700)), 60)
STEM = PenStroke(((300, 700), (300, 0)), 60)
# A square drawn with Bézier tools, from 100 to 300 both ways.
SQUARE = Contour((Point(100, 100), Point(300, 100), Point(300, 300), Point(100, 300)))

def points(outline: Outline) -> list[tuple[int, int]]:
    return [(p.x, p.y) for contour in outline.contours for p in contour.points]

class TestParsingSteps(unittest.TestCase):
    def test_each_step(self):
        self.assertEqual(parse_step("drop_strokes 2 3"), DerivationStep(StepKind.DROP_STROKES, (2, 3)))
        self.assertEqual(parse_step("Simplify"), DerivationStep(StepKind.SIMPLIFY, (20,)))
        self.assertEqual(parse_step("simplify 40"), DerivationStep(StepKind.SIMPLIFY, (40,)))
        self.assertEqual(parse_step("angular"), DerivationStep(StepKind.ANGULAR))
        self.assertEqual(parse_step("round"), DerivationStep(StepKind.ROUND, (30,)))
        self.assertEqual(parse_step("rotate -90"), DerivationStep(StepKind.ROTATE, (-90,)))
        self.assertEqual(parse_step("mirror"), DerivationStep(StepKind.MIRROR, axis="horizontal"))
        self.assertEqual(parse_step("mirror vertical"), DerivationStep(StepKind.MIRROR, axis="vertical"))
        self.assertEqual(parse_step("scale 0.5"), DerivationStep(StepKind.SCALE, (0.5, 0.5)))
        self.assertEqual(parse_step("scale 1 0.8"), DerivationStep(StepKind.SCALE, (1, 0.8)))
        # Dashes and spaces work like underscores.
        self.assertEqual(parse_step("drop-strokes 1"), parse_step("drop_strokes 1"))

    def test_steps_read_back_as_they_were_written(self):
        for text in ("drop_strokes 2 3", "simplify 20", "angular", "round 30", "rotate -90", "mirror vertical", "scale 1 0.8"):
            self.assertEqual(str(parse_step(text)), text)

    def test_several_at_once(self):
        self.assertEqual(parse_steps("rotate 90; mirror\nscale 2"), [parse_step("rotate 90"), parse_step("mirror"), parse_step("scale 2")])
        self.assertEqual(parse_steps("  "), [])

    def test_bad_steps_say_what_they_can_be(self):
        for text in ("spin 90", "rotate", "rotate x", "drop_strokes", "drop_strokes 0", "scale 0", "scale 50", "mirror sideways",
                     "simplify 0", "round 200", "angular 2"):
            with self.assertRaises(ValueError, msg=text) as caught:
                parse_step(text)
            self.assertTrue(str(caught.exception), text)
        with self.assertRaises(ValueError) as caught:
            parse_step("spin 90")
        self.assertIn("rotate", str(caught.exception))

class TestDerivingGlyphs(unittest.TestCase):
    def setUp(self):
        self.project = Project("World")
        self.project.add_language("Sea")
        self.old = self.project.scripts.add("Old")
        self.new = self.project.scripts.add("New")
        self.tee = self.old.add_grapheme(name="tee")
        self.box = self.old.add_grapheme(name="box")
        self.target = self.new.add_grapheme(name="ta")
        glyphs = self.project.glyphs
        glyphs.fit_drawing(self.tee, FreehandDrawing(strokes=(BAR, STEM)))
        glyphs.set_outline(self.box, Outline((SQUARE,)))

    def derive(self, source, steps: str):
        return derive_glyph(self.project.glyphs, source, self.target, parse_steps(steps))

    def test_no_steps_copies_the_drawing(self):
        glyph = self.derive(self.tee, "")
        assert glyph.drawing is not None
        self.assertEqual(glyph.drawing.strokes, (BAR, STEM))
        self.assertEqual(glyph.outline, self.project.glyphs.outline(self.tee))
        # The source is left as it was.
        source = self.project.glyphs.get(self.tee)
        assert source is not None and source.drawing is not None
        self.assertEqual(source.drawing.strokes, (BAR, STEM))

    def test_drop_strokes(self):
        glyph = self.derive(self.tee, "drop_strokes 1")
        assert glyph.drawing is not None
        self.assertEqual(glyph.drawing.strokes, (STEM,))
        with self.assertRaises(ValueError):
            self.derive(self.tee, "drop_strokes 3")
        # Dropping every piece would leave nothing to draw.
        with self.assertRaises(ValueError):
            self.derive(self.tee, "drop_strokes 1 2")

    def test_mirror_and_rotate_about_the_middle(self):
        # The square's middle is (200, 200).
        mirrored = self.derive(self.box, "mirror")
        self.assertEqual(sorted(points(mirrored.outline)), sorted(points(Outline((SQUARE,)))))
        turned = self.derive(self.box, "rotate 45")
        xs = [x for x, _ in points(turned.outline)]
        self.assertEqual((min(xs), max(xs)), (59, 341))
        flipped = self.derive(self.tee, "mirror vertical")
        assert flipped.drawing is not None
        # The bar goes to the bottom and the stem still runs from 700 to 0.
        self.assertEqual(flipped.drawing.strokes[0].points, ((100, 0), (500, 0)))

    def test_turns_add_up_without_drifting(self):
        there_and_back = self.derive(self.tee, "rotate 45; rotate -45")
        assert there_and_back.drawing is not None
        self.assertEqual(there_and_back.drawing.strokes, (BAR, STEM))
        twice = self.derive(self.tee, "rotate 30; rotate 30").drawing
        once = self.derive(self.tee, "rotate 60").drawing
        assert twice is not None and once is not None
        self.assertEqual(twice.strokes, once.strokes)
        # A mirror and a scale in between turn about the same middle.
        mixed = self.derive(self.tee, "rotate 20; mirror; scale 0.5; scale 2; mirror; rotate -20").drawing
        assert mixed is not None
        self.assertEqual(mixed.strokes, (BAR, STEM))

    def test_scale(self):
        glyph = self.derive(self.box, "scale 2 0.5")
        self.assertEqual(sorted(set(points(glyph.outline))), [(0, 150), (0, 250), (400, 150), (400, 250)])

    def test_simplify_drops_wobble(self):
        wobbly = PenStroke(((0, 0), (100, 3), (200, -2), (300, 4), (400, 0)), 40)
        self.project.glyphs.fit_drawing(self.tee, FreehandDrawing(strokes=(wobbly,)))
        glyph = self.derive(self.tee, "simplify 10")
        assert glyph.drawing is not None
        self.assertEqual(glyph.drawing.strokes[0].points, ((0, 0), (400, 0)))

    def test_round_raises_the_smoothness(self):
        glyph = self.derive(self.tee, "round 30")
        assert glyph.drawing is not None
        self.assertEqual(glyph.drawing.smoothness, 80)
        with self.assertRaises(ValueError) as caught:
            self.derive(self.box, "round")
        self.assertIn("Freehand", str(caught.exception))

    def test_angular_makes_straight_lines(self):
        curved = Contour((Point(0, 0), Point(100, 200, PointKind.CUBIC), Point(200, 200, PointKind.CUBIC), Point(300, 0)))
        self.project.glyphs.set_outline(self.box, Outline((curved,)))
        glyph = self.derive(self.box, "angular")
        self.assertTrue(all(p.is_on_curve for p in glyph.outline.points()))
        self.assertIsNone(glyph.drawing)
        # A Freehand Glyph becomes a Bézier one, so steps that need the drawing can't come after.
        self.assertIsNone(self.derive(self.tee, "angular").drawing)
        with self.assertRaises(ValueError):
            self.derive(self.tee, "angular; simplify")

    def test_the_source_needs_a_glyph(self):
        bare = self.old.add_grapheme(name="bare")
        with self.assertRaises(ValueError):
            self.derive(bare, "mirror")

    def test_going_off_the_em_grid_is_an_error(self):
        with self.assertRaises(ValueError):
            self.derive(self.box, "scale 10; scale 10; scale 10")

if __name__ == '__main__':
    unittest.main()
