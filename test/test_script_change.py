# test/test_script_change.py

import io
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from fontTools.ttLib import TTFont

from glyphs import Contour, Outline, Point, PointKind
from keyboard import Layer
from lexicon import Form
from logography_seed import seed_candidates, seed_logography, undrawn_logograms
from orthography import WritingSystemType
from script_change import change_script, graphemes_written, new_script_name, plan_script_change
from wordweaver_project import Project
from writing import ComponentPlacement

def square(size: int = 500) -> Outline:
    on = PointKind.ON_CURVE
    return Outline((Contour((Point(0, 0, on), Point(0, size, on), Point(size, size, on), Point(size, 0, on))),))

class TestScriptChange(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        lexicon = self.language.lexicon
        for symbol in "solakp":
            self.language.inventory.add(symbol)
        self.sun = lexicon.add(Form(["s", "o", "l"]), ["sun"])
        self.water = lexicon.add(Form(["a", "k", "a"]), ["water"])
        self.fire = lexicon.add(Form(["p", "a"]), ["fire"])
        # The logography was started on the Latin Script, which a romanization writes with too.
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.roman = self.language.orthographies.add("Roman", self.latin)
        a = self.latin.grapheme_for(ord("a"))
        assert a is not None
        self.a = a
        self.roman.add_rule(["a"], [self.a])
        self.logography = self.language.orthographies.add("Glyphs", self.latin, WritingSystemType.LOGOGRAPHY)
        self.seeded = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        self.logograms = [s.grapheme for s in self.seeded]
        for logogram in self.logograms[:2]:
            self.project.glyphs.set_outline(logogram, square())
        self.glyph_script = self.project.scripts.add("Glyphs")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_moving_takes_the_logograms_and_their_glyphs(self):
        sun, water, fire = self.logograms
        codes = [g.code_point for g in self.logograms]
        self.latin.keyboard_layout.map("AC01", Layer.BASE, sun)
        change = change_script(self.project, self.logography, self.glyph_script)
        self.assertEqual(change.moved, (sun, water, fire))
        self.assertEqual((change.copied, change.matched), ((), ()))
        self.assertIs(self.logography.script, self.glyph_script)
        self.assertEqual(self.glyph_script.graphemes, [sun, water, fire])
        # They keep their IDs, code points and Glyphs, so the Entry rules still write them.
        self.assertEqual([g.code_point for g in self.glyph_script], codes)
        self.assertEqual(self.logography.spell(self.sun).graphemes, (sun,))
        self.assertTrue(sun.has_glyph)
        self.assertEqual(self.project.glyphs.outline(sun), square())
        self.assertEqual(sun.script_id, self.glyph_script.id)
        self.assertIs(self.project.scripts.grapheme(sun.id), sun)
        # Latin is back to its letters, and the romanization is untouched.
        self.assertEqual(len(self.latin), 52)
        self.assertEqual(self.roman.spell(self.water).text(), "a?a")
        self.assertEqual(len(self.latin.keyboard_layout), 0)
        # The undrawn one is still next to draw.
        self.assertEqual([u.grapheme for u in undrawn_logograms(self.language, self.logography)], [fire])

    def test_graphemes_another_orthography_uses_are_copied(self):
        # The logography spells /k/ with Latin's a by sound, which the romanization writes with too.
        self.logography.add_rule(["k"], [self.a])
        plan = plan_script_change(self.project, self.logography, self.glyph_script)
        self.assertEqual(plan.moved, tuple(self.logograms))
        self.assertEqual(plan.copied, (self.a,))
        self.assertEqual(plan.kept_for[self.a.id], ("Roman (Testish)",))
        change_script(self.project, self.logography, self.glyph_script)
        copy = self.glyph_script.graphemes[-1]
        self.assertIsNot(copy, self.a)
        self.assertEqual((copy.name, copy.code_point), (self.a.name, ord("a")))
        self.assertEqual(self.logography.rules[0].grapheme_ids, (copy.id,))
        self.assertIs(self.latin.grapheme_for(ord("a")), self.a)
        self.assertEqual(self.roman.spell(self.water).text(), "a?a")

    def test_copying_leaves_the_originals(self):
        sun = self.logograms[0]
        change = change_script(self.project, self.logography, self.glyph_script, copy=True)
        self.assertEqual(change.copied, tuple(self.logograms))
        self.assertEqual(len(self.latin), 55)
        copies = self.glyph_script.graphemes
        self.assertEqual([g.name for g in copies], ["sun", "water", "fire"])
        self.assertNotIn(sun, copies)
        # The copies keep the code points and Glyphs, and the Entry rules write them now.
        self.assertEqual([g.code_point for g in copies], [g.code_point for g in self.logograms])
        self.assertEqual(self.project.glyphs.outline(copies[0]), square())
        self.assertEqual(self.logography.spell(self.sun).graphemes, (copies[0],))
        self.assertTrue(sun.has_glyph)

    def test_letters_the_target_has_are_written_with_its_own(self):
        greek_a = self.glyph_script.add_grapheme("a")
        self.logography.add_rule(["k"], [self.a])
        change = change_script(self.project, self.logography, self.glyph_script)
        self.assertEqual(change.matched, ((self.a, greek_a),))
        self.assertEqual(self.logography.rules[0].grapheme_ids, (greek_a.id,))
        self.assertEqual(len(self.glyph_script), 4)

    def test_components_come_along(self):
        stroke = self.latin.add_grapheme(None, "stroke")
        dot = self.latin.add_grapheme(None, "dot")
        self.project.glyphs.set_outline(stroke, square(100))
        self.project.glyphs.set_outline(dot, square(50))
        fire = self.logograms[2]
        self.latin.add_component(fire, stroke, placement=ComponentPlacement.LEFT)
        self.latin.add_component(fire, dot, placement=ComponentPlacement.RIGHT)
        # Something staying in Latin is built from the dot too, so the dot is copied, and the stroke moves.
        spark = self.latin.add_grapheme(None, "spark")
        self.latin.add_component(spark, dot)
        self.assertEqual(graphemes_written(self.logography), self.logograms + [stroke, dot])
        plan = plan_script_change(self.project, self.logography, self.glyph_script)
        self.assertEqual(plan.copied, (dot,))
        self.assertEqual(plan.kept_for[dot.id], ("spark in Latin",))
        change_script(self.project, self.logography, self.glyph_script)
        dot_copy = self.glyph_script.graphemes[-1]
        self.assertEqual([c.grapheme_id for c in fire.components], [stroke.id, dot_copy.id])
        # Its composed Glyph is built from the Components in its new Script, and spark keeps its own.
        self.assertTrue(fire.has_glyph)
        self.assertIsNotNone(self.project.glyphs.outline(fire))
        self.assertEqual([c.grapheme_id for c in spark.components], [dot.id])
        self.assertTrue(spark.has_glyph)

    def test_round_trip_and_font(self):
        change_script(self.project, self.logography, self.glyph_script)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        language = loaded.languages[0]
        logography = language.orthographies.find("Glyphs")
        assert logography is not None
        self.assertEqual(logography.script.name, "Glyphs")
        self.assertEqual([g.name for g in logography.script], ["sun", "water", "fire"])
        sun = language.lexicon.get(self.sun.id)
        assert sun is not None
        self.assertEqual(logography.spell(sun).graphemes[0].id, self.logograms[0].id)
        self.assertEqual(len(loaded.scripts.find("Latin") or ()), 52)
        # The font of the new Script has each drawn Logogram on its Private Use code point.
        font = TTFont(io.BytesIO(loaded.export_font(logography.script).data))
        cmap = font.getBestCmap()
        assert cmap is not None
        for logogram in self.logograms[:2]:
            self.assertIn(logogram.code_point, cmap)
        self.assertNotIn(self.logograms[2].code_point, cmap)

    def test_bad_targets(self):
        with self.assertRaisesRegex(ValueError, "already writes with"):
            plan_script_change(self.project, self.logography, self.latin)
        other = Project("Other").scripts.add("Elsewhere")
        with self.assertRaisesRegex(ValueError, "isn't one of"):
            change_script(self.project, self.logography, other)
        self.assertIs(self.logography.script, self.latin)

    def test_new_script_name(self):
        # "Glyphs" is taken by a Script already.
        self.assertEqual(new_script_name(self.project, self.logography), "Glyphs 2")
        self.assertEqual(new_script_name(self.project, self.roman), "Roman")

if __name__ == "__main__":
    unittest.main()
