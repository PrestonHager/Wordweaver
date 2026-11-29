# test/test_ui_glyph_metrics.py

import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtWidgets import QApplication

from glyph_editor import GlyphEditor
from glyph_run import GlyphRunView, lay_out
from glyphs import DEFAULT_ADVANCE_WIDTH, Contour, Outline, Point
from guide_lines import DEFAULT_GUIDE_LINES, GuideLines
from main import App
from theme import theme
from wordweaver_project import Project
from writing import WritingDirection

app = QApplication.instance() or QApplication([])

def square(left: int = 100, size: int = 300) -> Outline:
    right = left + size
    return Outline((Contour((Point(left, 0), Point(left, size), Point(right, size), Point(right, 0))),))

class TestLayOut(unittest.TestCase):
    def test_each_glyph_starts_where_the_last_advanced_to(self):
        run = lay_out([(square(), 500), (square(), 300), (Outline(), 200), (square(), 600)])
        self.assertEqual([g.x for g in run.glyphs], [0, 500, 800, 1000])
        self.assertEqual({g.y for g in run.glyphs}, {0})
        self.assertEqual((run.width, run.lines), (1600, 1))

    def test_right_to_left(self):
        run = lay_out([(square(), 500), (square(), 300)], WritingDirection.RIGHT_TO_LEFT)
        # The first Glyph is on the right.
        self.assertEqual([g.x for g in run.glyphs], [300, 0])

    def test_wraps_onto_more_lines(self):
        guides = DEFAULT_GUIDE_LINES
        run = lay_out([(square(), 500)] * 5, guide_lines=guides, line_width=1200)
        self.assertEqual([(g.x, g.y) for g in run.glyphs], [(0, 0), (500, 0), (0, -1000), (500, -1000), (0, -2000)])
        self.assertEqual((run.width, run.lines, run.height), (1000, 3, 3000))
        # A Glyph wider than the line still gets a line of its own.
        self.assertEqual(lay_out([(square(), 5000)], line_width=1000).lines, 1)
        self.assertEqual(lay_out([]).lines, 0)

    def test_top_to_bottom(self):
        guides = GuideLines(ascender=900, descender=-100)
        run = lay_out([(square(), 500), (square(), 700)], WritingDirection.TOP_TO_BOTTOM, guides)
        self.assertEqual([(g.x, g.y) for g in run.glyphs], [(0, 0), (0, -1000)])
        self.assertEqual(run.width, 700)

class TestGlyphRunView(unittest.TestCase):
    def test_draws_glyphs_side_by_side(self):
        view = GlyphRunView(50)
        # The guide lines span 1000 units, so 1000 units are 50 pixels.
        view.set_glyphs([(square(0, 1000), 1000), (Outline(), 1000), (square(0, 1000), 1000)])
        view.resize(150, 50)
        image = view.grab().toImage()
        # The baseline is 800 units (40 pixels) down. The first and third Glyphs are filled, and the blank one between isn't.
        self.assertGreater(image.pixelColor(25, 30).alpha(), 0)
        self.assertNotEqual(image.pixelColor(75, 30), image.pixelColor(25, 30))
        self.assertEqual(image.pixelColor(125, 30), image.pixelColor(25, 30))
        self.assertEqual(view.heightForWidth(150), 50)
        self.assertEqual(view.heightForWidth(100), 100)

class TestEditorMetrics(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Runes")
        self.grapheme = self.script.add_grapheme(name="tinco")
        self.other = self.script.add_grapheme(name="parma")
        self.project.glyphs.set_outline(self.grapheme, square())

    def editor(self) -> GlyphEditor:
        editor = GlyphEditor(self.project, self.grapheme)
        editor.resize(900, 640)
        editor.show()
        app.processEvents()
        self.addCleanup(editor.deleteLater)
        return editor

    def test_shows_the_width_and_side_bearings(self):
        editor = self.editor()
        metrics = editor.metrics
        self.assertEqual(metrics.width_input.value(), DEFAULT_ADVANCE_WIDTH)
        self.assertEqual((metrics.left_input.value(), metrics.right_input.value()), (100, 600))
        self.assertEqual(editor.canvas.advance_width, DEFAULT_ADVANCE_WIDTH)
        # Moving a point updates the side bearings.
        editor.drawing.move_point((0, 0), 50, 0)
        editor.canvas.changed.emit()
        self.assertEqual(metrics.left_input.value(), 50)

    def test_setting_metrics_saves_them(self):
        editor = self.editor()
        metrics = editor.metrics
        metrics.width_input.setValue(500)
        self.assertEqual(metrics.right_input.value(), 100)
        self.assertEqual(editor.canvas.advance_width, 500)
        # The left side bearing moves the shape and keeps the right one.
        metrics.left_input.setValue(40)
        self.assertEqual(editor.drawing.outline(), square(40))
        self.assertEqual((metrics.width_input.value(), metrics.right_input.value()), (440, 100))
        metrics.right_input.setValue(60)
        self.assertEqual(metrics.width_input.value(), 400)
        # Nothing is saved until Save.
        glyph = self.project.glyphs.get(self.grapheme)
        assert glyph is not None
        self.assertEqual(glyph.advance_width, DEFAULT_ADVANCE_WIDTH)
        editor.accept()
        self.assertEqual(glyph.advance_width, 400)
        self.assertEqual((glyph.left_side_bearing, glyph.right_side_bearing), (40, 60))

    def test_a_side_bearing_that_doesnt_fit_is_put_back(self):
        editor = self.editor()
        metrics = editor.metrics
        # The shape is 300 wide, so a right side bearing of -400 would make the width less than 0.
        metrics.right_input.setValue(-450)
        self.assertEqual(metrics.right_input.value(), 600)
        self.assertEqual(metrics.width_input.value(), DEFAULT_ADVANCE_WIDTH)

    def test_guide_lines(self):
        editor = self.editor()
        metrics = editor.metrics
        self.assertEqual(metrics.guide_inputs["x_height"].value(), 500)
        metrics.guide_inputs["x_height"].setValue(450)
        metrics.guide_inputs["ascender"].setValue(950)
        self.assertEqual(editor.canvas.guide_lines, GuideLines(x_height=450, ascender=950))
        # The ascender can't go below the baseline.
        self.assertEqual(metrics.guide_inputs["ascender"].minimum(), 0)
        self.assertEqual(metrics.guide_inputs["descender"].maximum(), 0)
        # The canvas makes room for the taller guide lines.
        self.assertLess(editor.canvas.to_widget(0, 950).y(), editor.canvas.height())
        self.assertGreater(editor.canvas.to_widget(0, 950).y(), 0)
        self.assertEqual(self.script.guide_lines, DEFAULT_GUIDE_LINES)
        editor.accept()
        self.assertEqual(self.script.guide_lines, GuideLines(x_height=450, ascender=950))

    def test_cancel_keeps_everything(self):
        editor = self.editor()
        editor.metrics.width_input.setValue(300)
        editor.metrics.guide_inputs["cap_height"].setValue(600)
        editor.reject()
        self.assertEqual(self.project.glyphs.get(self.grapheme).advance_width, DEFAULT_ADVANCE_WIDTH)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(self.script.guide_lines, DEFAULT_GUIDE_LINES)

    def test_new_glyph(self):
        editor = GlyphEditor(self.project, self.other)
        self.addCleanup(editor.deleteLater)
        metrics = editor.metrics
        self.assertFalse(metrics.left_input.isEnabled())
        self.assertEqual(metrics.right_input.value(), DEFAULT_ADVANCE_WIDTH)
        metrics.width_input.setValue(600)
        editor.drawing.add_point(0, 0)
        editor.drawing.add_point(0, 500)
        editor.drawing.add_point(500, 0)
        editor.accept()
        self.assertEqual(self.project.glyphs.get(self.other).advance_width, 600)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_freehand_drawing_moves_with_the_left_side_bearing(self):
        from freehand import FreehandDrawing
        from freehand_editor import FreehandGlyphEditor
        circle = [(300 + round(200 * math.cos(i * math.pi / 16)), 300 + round(200 * math.sin(i * math.pi / 16))) for i in range(32)]
        self.project.glyphs.fit_drawing(self.grapheme, FreehandDrawing().with_shape(circle))
        editor = FreehandGlyphEditor(self.project, self.grapheme)
        self.addCleanup(editor.deleteLater)
        metrics = editor.metrics
        before = metrics.left_input.value()
        metrics.left_input.setValue(before - 60)
        # Turning Smoothness refits the drawing, and the shape stays where the side bearing put it.
        editor.set_smoothness(70)
        self.assertLessEqual(abs(editor.drawing.outline().ink_bounds()[0] - (before - 60)), 3)  # pyright: ignore[reportOptionalSubscript]  It isn't empty.
        self.assertEqual(metrics.left_input.value(), editor.drawing.outline().ink_bounds()[0])  # pyright: ignore[reportOptionalSubscript]  It isn't empty.

    def test_preview_has_the_live_drawing(self):
        self.project.glyphs.set_outline(self.other, square(0))
        editor = self.editor()
        preview = editor.metrics.preview
        self.assertEqual(len(preview._glyphs), 2)
        editor.metrics.width_input.setValue(420)
        self.assertEqual(preview._glyphs[0][1], 420)

class TestScriptsPagePreview(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Runes")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.parma = self.script.add_grapheme(name="parma")
        self.script.add_grapheme("a")
        self.window = App(self.project)
        self.card = self.window.scripts_page.script_card
        self.window.nav_buttons["scripts"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        self.temp_dir.cleanup()

    def test_drawn_graphemes_are_spaced_by_their_metrics(self):
        self.assertTrue(self.card.glyph_preview.isHidden())
        self.project.glyphs.set_outline(self.tinco, square())
        self.project.glyphs.set_outline(self.parma, square())
        self.project.glyphs.set_advance_width(self.tinco, 450)
        self.card.refresh()
        preview = self.card.glyph_preview
        self.assertFalse(preview.isHidden())
        # "a" has a code point, so the text preview still shows it.
        self.assertFalse(self.card.preview.isHidden())
        self.assertEqual([g.x for g in preview.run(10000).glyphs], [0, 450])
        # Saving a new width in the editor updates the preview.
        def narrow(editor: GlyphEditor) -> int:
            editor.metrics.width_input.setValue(400)
            editor.accept()
            return editor.result()
        self.card.table.selectRow(1)
        with mock.patch.object(GlyphEditor, "exec", new=narrow):
            self.card.glyph_button.click()
        self.assertEqual(self.project.glyphs.get(self.parma).advance_width, 400)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(preview._glyphs[1][1], 400)
        self.assertTrue(self.project.is_dirty)

    def test_drawn_graphemes_are_left_out_of_the_text_preview(self):
        # Every Grapheme has a code point now (#134), but a drawn one is shown from its Glyph, like in the table.
        self.script.remove_grapheme(self.script.graphemes[2])
        self.project.glyphs.set_outline(self.tinco, square())
        self.card.refresh()
        # parma isn't drawn, so its automatic Private Use code point (#134) still shows as text.
        self.assertFalse(self.card.preview.isHidden())
        self.assertEqual(self.card.preview.text(), "\ue001")
        # Drawn Graphemes are only in the Glyph preview, so with every Grapheme drawn the text preview goes.
        self.project.glyphs.set_outline(self.parma, square())
        self.card.refresh()
        self.assertTrue(self.card.preview.isHidden())
        self.assertFalse(self.card.glyph_preview.isHidden())

    def test_right_to_left_preview(self):
        self.project.glyphs.set_outline(self.tinco, square())
        self.project.glyphs.set_outline(self.parma, square())
        self.script.direction = WritingDirection.RIGHT_TO_LEFT
        self.card.refresh()
        self.assertEqual([g.x for g in self.card.glyph_preview.run(10000).glyphs], [1000, 0])

if __name__ == "__main__":
    unittest.main()
