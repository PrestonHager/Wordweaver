# test/test_ui_freehand.py

import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))
# The shaky test drawings come from the model tests.
sys.path.append(str(Path(__file__).resolve().parent))

from unittest import mock

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QKeyEvent, QMouseEvent
from PyQt6.QtWidgets import QApplication, QDialog

from freehand import FreehandDrawing, fit_shape
from freehand_editor import FreehandGlyphDrawing, FreehandGlyphEditor
from glyph_editor import GlyphEditor, Tool
from glyphs import SegmentKind
from main import App
from theme import theme
from wordweaver_project import Project

from pen_stroke import PenStroke, fit_strokes, strokes_from
from test_freehand import shaky_circle, shaky_square

def line(start: tuple[int, int] = (100, 300), end: tuple[int, int] = (700, 300), count: int = 60) -> list[tuple[int, int]]:
    return [(round(start[0] + (end[0] - start[0]) * i / (count - 1)), round(start[1] + (end[1] - start[1]) * i / (count - 1))) for i in range(count)]

app = QApplication.instance() or QApplication([])

def circle(cx: int = 500, cy: int = 300, radius: int = 250, count: int = 80) -> list[tuple[int, int]]:
    return [(round(cx + radius * math.cos(2 * math.pi * i / count)), round(cy + radius * math.sin(2 * math.pi * i / count))) for i in range(count)]

class TestFreehandGlyphDrawing(unittest.TestCase):
    def test_shapes_are_fitted_before_the_pens_contours(self):
        drawing = FreehandGlyphDrawing()
        # A contour drawn with the pen first.
        drawing.add_point(0, 0)
        drawing.add_point(50, 0)
        drawing.add_point(50, 50)
        drawing.close()
        self.assertTrue(drawing.add_shape(shaky_square()))
        self.assertTrue(drawing.add_shape(shaky_circle()))
        self.assertEqual(drawing.fitted_count, 2)
        self.assertEqual(len(drawing.contours), 3)
        self.assertEqual(drawing.contours[0], fit_shape(shaky_square(), drawing.smoothness))
        self.assertEqual(len(drawing.contours[2].points), 3)
        # A click isn't a shape.
        self.assertFalse(drawing.add_shape([(10, 10), (10, 10), (11, 10)]))
        self.assertEqual(drawing.fitted_count, 2)

    def test_smoothness_refits_only_the_freehand_shapes(self):
        drawing = FreehandGlyphDrawing()
        drawing.add_shape(shaky_circle())
        drawing.add_point(0, 0)
        drawing.add_point(50, 0)
        drawing.add_point(50, 50)
        drawing.close()
        pen = drawing.contours[1]
        drawing.set_smoothness(0)
        shaky = len(drawing.contours[0].segments())
        drawing.set_smoothness(100)
        self.assertLess(len(drawing.contours[0].segments()), shaky)
        self.assertIs(drawing.contours[1], pen)
        self.assertEqual(drawing.glyph_drawing(), FreehandDrawing((tuple(shaky_circle()),), 100))

    def test_fixes_and_removing(self):
        drawing = FreehandGlyphDrawing()
        drawing.add_shape(shaky_square())
        drawing.add_shape(circle())
        self.assertFalse(drawing.has_fixes)
        # Moving a fitted point is a fix, which refitting replaces.
        fitted = drawing.contours[0]
        drawing.move_point((0, 0), 0, 0)
        self.assertTrue(drawing.has_fixes)
        drawing.set_smoothness(drawing.smoothness)
        self.assertEqual(drawing.contours[0], fitted)
        self.assertFalse(drawing.has_fixes)
        # Removing a whole fitted contour takes its shape away too, so the others stay matched to theirs.
        drawing.remove_point((0, 0))
        drawing.remove_point((0, 0))
        drawing.remove_point((0, 0))
        self.assertEqual(drawing.fitted_count, 1)
        self.assertEqual(drawing.freehand.shapes, (tuple(circle()),))
        # Moving every contour over, like a side bearing change does, can move the drawing along so refits stay put.
        drawing.contours[:] = [type(c)(tuple(p.moved(p.x + 50, p.y) for p in c.points)) for c in drawing.contours]
        drawing.shift_freehand(50, 0)
        shifted = drawing.contours[0]
        drawing.refit()
        self.assertEqual(drawing.contours[0], shifted)
        drawing.clear()
        self.assertIsNone(drawing.glyph_drawing())

    def test_opens_a_freehand_glyph(self):
        project = Project("Test Project")
        grapheme = project.scripts.add("Runes").add_grapheme(name="tinco")
        glyph = project.glyphs.fit_drawing(grapheme, FreehandDrawing((tuple(circle()),), 70))
        drawing = FreehandGlyphDrawing(glyph.outline, glyph.drawing)
        self.assertEqual(drawing.fitted_count, 1)
        self.assertEqual(drawing.smoothness, 70)
        self.assertEqual(drawing.outline(), glyph.outline)

class TestPenStrokeDrawing(unittest.TestCase):
    def test_strokes_go_between_the_shapes_and_the_pens_contours(self):
        drawing = FreehandGlyphDrawing()
        drawing.add_point(0, 0)
        drawing.add_point(50, 0)
        drawing.add_point(50, 50)
        drawing.close()
        pen = drawing.contours[0]
        self.assertTrue(drawing.add_stroke(line((100, 100), (700, 100))))
        self.assertTrue(drawing.add_stroke(line((100, 500), (700, 500))))
        self.assertEqual(drawing.fitted_count, 2)
        # A shape drawn after the strokes still goes before their contours.
        self.assertTrue(drawing.add_shape(shaky_circle()))
        self.assertEqual(drawing.fitted_count, 3)
        self.assertEqual(drawing.stroke_start, 1)
        self.assertEqual(drawing.contours[0], fit_shape(shaky_circle(), drawing.smoothness))
        strokes = drawing.freehand.strokes
        self.assertEqual(drawing.contours[1:3], [f.contour for f in fit_strokes(strokes, drawing.smoothness)])
        self.assertIs(drawing.contours[3], pen)
        # A tap is a dot, but nothing at all isn't a stroke.
        self.assertTrue(drawing.add_stroke([(900, 900)]))
        self.assertFalse(drawing.add_stroke([]))
        self.assertEqual(len(drawing.freehand.strokes), 3)

    def test_overlapping_strokes_join(self):
        drawing = FreehandGlyphDrawing()
        drawing.add_stroke(line((100, 100), (700, 700)))
        drawing.add_stroke(line((100, 700), (700, 100)))
        self.assertEqual(drawing.fitted_count, 1)

    def test_width_refits_every_stroke(self):
        drawing = FreehandGlyphDrawing()
        drawing.add_shape(shaky_square())
        square = drawing.contours[0]
        drawing.add_stroke(line())
        thin = drawing.contours[1]
        drawing.set_stroke_width(200)
        self.assertEqual(drawing.stroke_width, 200)
        self.assertEqual({stroke.width for stroke in drawing.freehand.strokes}, {200})
        self.assertNotEqual(drawing.contours[1], thin)
        self.assertIs(drawing.contours[0], square)
        # The next stroke is as wide too.
        drawing.add_stroke(line((100, 600), (700, 600)))
        self.assertEqual(drawing.freehand.strokes[-1].width, 200)
        with self.assertRaises(ValueError):
            drawing.set_stroke_width(0)
        # Smoothness refits strokes as well as shapes.
        before = drawing.contours[1:]
        drawing.set_smoothness(0)
        self.assertEqual(drawing.contours[1:], [f.contour for f in fit_strokes(drawing.freehand.strokes, 0)])
        self.assertEqual(len(before), drawing.fitted_count - 1)

    def test_removing_a_stroke_contour_removes_its_strokes(self):
        drawing = FreehandGlyphDrawing()
        drawing.add_stroke(line((100, 100), (700, 100)))
        drawing.add_stroke(line((100, 500), (700, 500)))
        top = drawing.contours[1]
        # Remove every point of the bottom stroke's contour.
        while drawing.fitted_count == 2:
            drawing.remove_point((0, 0))
        self.assertEqual(drawing.fitted_count, 1)
        self.assertEqual(len(drawing.freehand.strokes), 1)
        self.assertEqual(drawing.freehand.strokes[0].points, tuple(line((100, 500), (700, 500))))
        self.assertEqual(drawing.contours[0], top)
        # Removing one point is a fix.
        drawing.remove_point((0, 0))
        self.assertTrue(drawing.has_fixes)
        drawing.clear()
        self.assertIsNone(drawing.glyph_drawing())
        self.assertEqual(drawing.fitted_count, 0)

    def test_opens_a_stroke_glyph(self):
        project = Project("Test Project")
        grapheme = project.scripts.add("Runes").add_grapheme(name="tinco")
        glyph = project.glyphs.fit_drawing(grapheme, FreehandDrawing((tuple(circle()),), 40, strokes_from([line()], 50)))
        drawing = FreehandGlyphDrawing(glyph.outline, glyph.drawing, glyph.fitted_count)
        self.assertEqual(drawing.fitted_count, glyph.fitted_count)
        self.assertEqual(drawing.stroke_width, 50)
        self.assertEqual(drawing.outline(), glyph.outline)
        # A count that doesn't fit the outline drops the drawing.
        self.assertIsNone(FreehandGlyphDrawing(glyph.outline, glyph.drawing, 99).glyph_drawing())

class TestFreehandGlyphEditor(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Runes")
        self.grapheme = self.script.add_grapheme(name="tinco")
        self.editors: list[GlyphEditor] = []

    def tearDown(self):
        for editor in self.editors:
            editor.close()
            editor.deleteLater()

    def editor(self) -> FreehandGlyphEditor:
        editor = FreehandGlyphEditor(self.project, self.grapheme)
        self.editors.append(editor)
        editor.resize(640, 720)
        editor.show()
        app.processEvents()
        return editor

    def mouse(self, editor: GlyphEditor, kind: QMouseEvent.Type, x: int, y: int):
        canvas = editor.canvas
        at = QPointF(canvas.to_widget(x, y).toPoint())
        held = Qt.MouseButton.NoButton if kind is QMouseEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
        button = Qt.MouseButton.NoButton if kind is QMouseEvent.Type.MouseMove else Qt.MouseButton.LeftButton
        app.sendEvent(canvas, QMouseEvent(kind, at, canvas.mapToGlobal(at), button, held, Qt.KeyboardModifier.NoModifier))

    def draw(self, editor: GlyphEditor, points: list[tuple[int, int]]):
        # Draw a shape by hand: press, move through the points, and let go.
        self.mouse(editor, QMouseEvent.Type.MouseButtonPress, *points[0])
        for point in points[1:]:
            self.mouse(editor, QMouseEvent.Type.MouseMove, *point)
        self.mouse(editor, QMouseEvent.Type.MouseButtonRelease, *points[-1])

    def test_draw_freehand_and_save(self):
        editor = self.editor()
        editor.freehand_button.click()
        self.assertIs(editor.canvas.tool, Tool.FREEHAND)
        self.assertTrue(editor.freehand_button.isChecked())
        self.assertFalse(editor.pen_button.isChecked())
        self.assertIn("Draw a closed shape by hand", editor.status.text())
        self.draw(editor, circle())
        self.assertEqual(editor.freehand_drawing.fitted_count, 1)
        self.assertIn("1 freehand shape.", editor.status.text())
        # It's fitted to a few smooth curves that follow the drawing.
        contour = editor.drawing.contours[0]
        self.assertLessEqual(len(contour.segments()), 6)
        self.assertTrue(all(segment.kind is SegmentKind.CUBIC for segment in contour.segments()))
        left, bottom, right, top = editor.drawing.outline().bounds()  # pyright: ignore[reportGeneralTypeIssues]  None would fail the test anyway.
        self.assertLess(abs((right + left) / 2 - 500) + abs((top + bottom) / 2 - 300), 30)
        # A click is too small to be a shape.
        self.draw(editor, [(100, 100)])
        self.assertEqual(editor.freehand_drawing.fitted_count, 1)
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        glyph = self.project.glyphs.get(self.grapheme)
        assert glyph is not None
        self.assertEqual(glyph.outline, editor.drawing.outline())
        self.assertEqual(len(glyph.drawing.shapes), 1)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_left_side_bearing_moves_the_drawing_too(self):
        # #129's side bearings move every contour, and the freehand shapes as drawn have to move with them (#130),
        # so a refit after a save and a load lands where the contours are.
        self.project.glyphs.fit_drawing(self.grapheme, FreehandDrawing((tuple(circle()),), 50))
        editor = self.editor()
        left = editor.metrics.left_input.value()
        before = editor.drawing.outline()
        editor.metrics.left_input.setValue(left + 120)
        self.assertEqual(editor.drawing.outline(), before.moved(120, 0))
        self.assertEqual(editor.freehand_drawing.freehand, FreehandDrawing((tuple(circle(620)),), 50))
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        glyph = self.project.glyphs.get(self.grapheme)
        assert glyph is not None
        # metrics.save() still runs under the freehand editor's accept, so the width moved along with the shape.
        self.assertEqual(glyph.left_side_bearing, left + 120)
        self.assertEqual(glyph.advance_width, 1000 + 120)
        self.assertEqual(glyph.drawing, FreehandDrawing((tuple(circle(620)),), 50))
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            loaded = Project.load(file)
        grapheme = loaded.scripts.grapheme(self.grapheme.id)
        assert grapheme is not None
        self.assertEqual(loaded.glyphs.get(grapheme).advance_width, 1120)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(loaded.glyphs.refit(grapheme, 50).outline, before.moved(120, 0))

    def test_left_side_bearing_moves_strokes_too(self):
        drawing = FreehandDrawing((tuple(circle()),), 50).with_stroke([(100, 100), (300, 500), (600, 100)], 60)
        self.project.glyphs.fit_drawing(self.grapheme, drawing)
        editor = self.editor()
        count = editor.freehand_drawing.fitted_count
        before = editor.drawing.outline()
        editor.metrics.left_input.setValue(editor.metrics.left_input.value() - 30)
        self.assertEqual(editor.freehand_drawing.freehand, drawing.moved(-30, 0))
        self.assertEqual(editor.freehand_drawing.fitted_count, count)
        # Turning the Width dial refits the strokes where the contours are now.
        editor.freehand_drawing.set_stroke_width(60)
        self.assertEqual(editor.drawing.outline(), before.moved(-30, 0))
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        glyph = self.project.glyphs.get(self.grapheme)
        assert glyph is not None
        self.assertEqual(glyph.drawing, drawing.moved(-30, 0))
        self.assertEqual(glyph.fitted_count, count)

    def test_smoothness_dial_updates_live(self):
        editor = self.editor()
        editor.set_tool(Tool.FREEHAND)
        self.draw(editor, shaky_circle(wobble=14, count=200))
        editor.smoothness.setValue(0)
        shaky = len(editor.drawing.contours[0].segments())
        editor.smoothness.setValue(100)
        self.assertEqual(editor.smoothness_value.text(), "100")
        self.assertLess(len(editor.drawing.contours[0].segments()), shaky)
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertEqual(self.project.glyphs.get(self.grapheme).drawing.smoothness, 100)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_draw_pen_strokes_and_save(self):
        editor = self.editor()
        editor.stroke_button.click()
        self.assertIs(editor.canvas.tool, Tool.STROKE)
        self.assertTrue(editor.stroke_button.isChecked())
        self.assertFalse(editor.freehand_button.isChecked())
        self.assertIn("Draw a stroke by hand", editor.status.text())
        # While drawing, the stroke is shown as wide as it'll be.
        points = line((100, 100), (700, 700))
        self.mouse(editor, QMouseEvent.Type.MouseButtonPress, *points[0])
        for point in points[1:]:
            self.mouse(editor, QMouseEvent.Type.MouseMove, *point)
        editor.canvas.grab()
        self.mouse(editor, QMouseEvent.Type.MouseButtonRelease, *points[-1])
        self.draw(editor, line((100, 700), (700, 100)))
        self.assertEqual(len(editor.freehand_drawing.freehand.strokes), 2)
        # The two cross, so they make one outline.
        self.assertEqual(editor.freehand_drawing.fitted_count, 1)
        self.assertIn("2 pen strokes.", editor.status.text())
        # A tap is a dot.
        self.draw(editor, [(900, 100)])
        self.assertEqual(editor.freehand_drawing.fitted_count, 2)
        editor.canvas.grab()
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        glyph = self.project.glyphs.get(self.grapheme)
        assert glyph is not None
        self.assertEqual(glyph.outline, editor.drawing.outline())
        self.assertEqual(len(glyph.drawing.strokes), 3)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(glyph.fitted_count, 2)

    def test_width_dial_updates_live(self):
        editor = self.editor()
        self.assertEqual(editor.width_dial.value(), 80)
        # Picking the width before drawing.
        editor.width_dial.setValue(30)
        editor.set_tool(Tool.STROKE)
        self.draw(editor, line())
        self.assertEqual(editor.freehand_drawing.freehand.strokes[0].width, 30)
        _, bottom, _, top = editor.drawing.outline().bounds()  # pyright: ignore[reportGeneralTypeIssues]  None would fail the test anyway.
        thin = top - bottom
        # And after.
        editor.width_dial.setValue(120)
        self.assertEqual(editor.width_value.text(), "120")
        _, bottom, _, top = editor.drawing.outline().bounds()  # pyright: ignore[reportGeneralTypeIssues]  None would fail the test anyway.
        self.assertGreater(top - bottom, thin + 60)
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertEqual(self.project.glyphs.get(self.grapheme).drawing.strokes[0].width, 120)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_reopens_with_the_strokes_width(self):
        self.project.glyphs.fit_drawing(self.grapheme, FreehandDrawing((), 50, (PenStroke(tuple(line()), 140),)))
        editor = self.editor()
        self.assertEqual(editor.width_dial.value(), 140)
        self.assertEqual(editor.freehand_drawing.fitted_count, 1)
        # The Bézier tools can fix a stroke's outline, and saving keeps the strokes with it.
        editor.drawing.move_point((0, 0), 300, 200)
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        glyph = self.project.glyphs.get(self.grapheme)
        self.assertEqual(glyph.fitted_count, 1)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(glyph.drawing.strokes[0].width, 140)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_fix_a_fitted_glyph_with_the_bezier_tools(self):
        self.project.glyphs.fit_drawing(self.grapheme, FreehandDrawing((tuple(circle()),), 50))
        editor = self.editor()
        # It opens on Select with the Smoothness it was fitted at, ready to fix.
        self.assertTrue(editor.select_button.isChecked())
        self.assertEqual(editor.smoothness.value(), 50)
        point = editor.drawing.contours[0].points[0]
        self.mouse(editor, QMouseEvent.Type.MouseButtonPress, point.x, point.y)
        self.mouse(editor, QMouseEvent.Type.MouseMove, point.x + 100, point.y)
        self.mouse(editor, QMouseEvent.Type.MouseButtonRelease, point.x + 100, point.y)
        self.assertTrue(editor.freehand_drawing.has_fixes)
        self.assertIn("replaces your fixes", editor.status.text())
        editor.set_segment_kind(SegmentKind.LINE)
        fixed = editor.drawing.outline()
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        glyph = self.project.glyphs.get(self.grapheme)
        assert glyph is not None
        self.assertEqual(glyph.outline, fixed)
        # The drawing's kept, so it can still be refitted.
        self.assertEqual(glyph.drawing, FreehandDrawing((tuple(circle()),), 50))
        self.assertNotEqual(self.project.glyphs.refit(self.grapheme, 50).outline, fixed)

    def test_mix_freehand_and_pen(self):
        editor = self.editor()
        editor.set_tool(Tool.PEN)
        for x, y in ((100, 0), (300, 0), (200, 200)):
            self.mouse(editor, QMouseEvent.Type.MouseButtonPress, x, y)
            self.mouse(editor, QMouseEvent.Type.MouseButtonRelease, x, y)
        # Picking Freehand finishes the pen's shape.
        editor.freehand_button.click()
        self.assertFalse(editor.drawing.is_drawing)
        self.draw(editor, circle(600, 400, 150))
        self.assertEqual(len(editor.drawing.contours), 2)
        editor.smoothness.setValue(90)
        self.assertEqual(len(editor.drawing.contours[1].points), 3)
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        glyph = self.project.glyphs.get(self.grapheme)
        assert glyph is not None
        self.assertEqual(len(glyph.outline.contours), 2)
        self.assertEqual(len(glyph.drawing.shapes), 1)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_delete_and_clear(self):
        self.project.glyphs.fit_drawing(self.grapheme, FreehandDrawing((tuple(circle()),)))
        editor = self.editor()
        editor.clear_button.click()
        self.assertIsNone(editor.freehand_drawing.glyph_drawing())
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertIsNone(self.project.glyphs.get(self.grapheme))
        # A plain Glyph saved from the editor has no drawing.
        editor = self.editor()
        editor.set_tool(Tool.PEN)
        for x, y in ((100, 0), (300, 0), (200, 200)):
            self.mouse(editor, QMouseEvent.Type.MouseButtonPress, x, y)
            self.mouse(editor, QMouseEvent.Type.MouseButtonRelease, x, y)
        app.sendEvent(editor.canvas, QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertFalse(self.project.glyphs.get(self.grapheme).is_freehand)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

class TestScriptsPage(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Runes")
        self.grapheme = self.script.add_grapheme(name="tinco")
        self.window = App(self.project)
        self.page = self.window.scripts_page
        self.window.nav_buttons["scripts"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        self.temp_dir.cleanup()

    def test_draw_glyph_opens_the_freehand_editor_and_saves_the_drawing(self):
        card = self.page.script_card
        card.table.selectRow(0)
        opened = []

        def draw_freehand(editor):
            opened.append(editor)
            editor.set_tool(Tool.FREEHAND)
            editor.freehand_drawing.add_shape(circle())
            editor.accept()
            return QDialog.DialogCode.Accepted

        with mock.patch.object(GlyphEditor, "exec", new=draw_freehand):
            card.glyph_button.click()
        self.assertIsInstance(opened[0], FreehandGlyphEditor)
        file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project.save(file)
        loaded = Project.load(file)
        glyph = loaded.glyphs.get(loaded.scripts.grapheme(self.grapheme.id))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        assert glyph is not None
        self.assertEqual(glyph.drawing.shapes, (tuple(circle()),))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

if __name__ == "__main__":
    unittest.main()
