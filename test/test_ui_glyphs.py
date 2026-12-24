# test/test_ui_glyphs.py

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QKeyEvent, QMouseEvent
from PyQt6.QtWidgets import QApplication, QDialog

from glyph_editor import GlyphDrawing, GlyphEditor, Tool, glyph_pixmap, outline_path
from glyphs import Contour, Outline, Point, PointKind, SegmentKind
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

ON, QUAD, CUBIC = PointKind.ON_CURVE, PointKind.QUADRATIC, PointKind.CUBIC

def kinds(contour: Contour) -> list[SegmentKind]:
    return [segment.kind for segment in contour.segments()]

def triangle(drawing: GlyphDrawing):
    drawing.add_point(100, 0)
    drawing.add_point(500, 700)
    drawing.add_point(900, 0)
    drawing.close()

class TestGlyphDrawing(unittest.TestCase):
    def test_pen_draws_corner_points_and_closes(self):
        drawing = GlyphDrawing()
        drawing.add_point(100, 0)
        self.assertTrue(drawing.is_drawing)
        self.assertFalse(drawing.can_close())
        drawing.add_point(500, 700)
        drawing.add_point(900, 0)
        # The open contour isn't in the outline until it's closed.
        self.assertTrue(drawing.outline().is_empty)
        drawing.close()
        self.assertFalse(drawing.is_drawing)
        contour = drawing.outline().contours[0]
        self.assertEqual(contour.points, (Point(100, 0), Point(500, 700), Point(900, 0)))
        self.assertEqual(kinds(contour), [SegmentKind.LINE] * 3)

    def test_dragging_the_pen_makes_a_smooth_point(self):
        drawing = GlyphDrawing()
        drawing.add_point(100, 0)
        drawing.add_point(500, 700)
        # Dragging out from the point pulls a handle out, and the one on the other side mirrors it.
        drawing.pull_handle(700, 700)
        drawing.add_point(900, 0)
        drawing.close()
        contour = drawing.outline().contours[0]
        self.assertEqual(kinds(contour), [SegmentKind.CUBIC, SegmentKind.CUBIC, SegmentKind.LINE])
        into, out_of = contour.segments()[:2]
        self.assertEqual(into.controls[1], Point(300, 700, CUBIC))
        self.assertEqual(out_of.controls[0], Point(700, 700, CUBIC))

    def test_smooth_first_point_curves_the_closing_segment(self):
        drawing = GlyphDrawing()
        drawing.add_point(500, 0)
        drawing.pull_handle(800, 0)
        drawing.add_point(500, 600)
        drawing.close()
        contour = drawing.outline().contours[0]
        self.assertEqual(kinds(contour), [SegmentKind.CUBIC, SegmentKind.CUBIC])
        self.assertEqual(contour.segments()[1].controls[1], Point(200, 0, CUBIC))

    def test_finish_closes_or_drops_the_open_contour(self):
        drawing = GlyphDrawing()
        drawing.add_point(0, 0)
        drawing.finish()
        self.assertTrue(drawing.outline().is_empty)
        self.assertFalse(drawing.is_drawing)
        with self.assertRaises(ValueError):
            drawing.close()
        drawing.add_point(0, 0)
        drawing.add_point(0, 500)
        drawing.add_point(500, 500)
        drawing.finish()
        self.assertEqual(len(drawing.outline().contours), 1)

    def test_change_segment_kinds(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        drawing.set_segment_kind((0, 0), SegmentKind.QUADRATIC)
        contour = drawing.contours[0]
        self.assertEqual(kinds(contour), [SegmentKind.QUADRATIC, SegmentKind.LINE, SegmentKind.LINE])
        # The new control starts in the middle, and the segment's start point stays picked.
        self.assertEqual(contour.segments()[0].controls, (Point(300, 350, QUAD),))
        self.assertEqual(drawing.selected, (0, 0))
        drawing.move_point((0, 1), 100, 700)
        quadratic = drawing.contours[0].segments()[0]
        # A quadratic turns into a cubic with the same curve.
        drawing.set_segment_kind((0, 1), SegmentKind.CUBIC)
        cubic = drawing.contours[0].segments()[0]
        self.assertEqual(cubic.kind, SegmentKind.CUBIC)
        self.assertEqual(cubic.controls, (Point(100, 467, CUBIC), Point(233, 700, CUBIC)))
        self.assertEqual(outline_path(Outline((Contour((quadratic.start, *quadratic.controls, quadratic.end)),))).pointAtPercent(0.25).toPoint(),
                         outline_path(Outline((Contour((cubic.start, *cubic.controls, cubic.end)),))).pointAtPercent(0.25).toPoint())
        # And back to a quadratic and a line.
        drawing.set_segment_kind((0, 2), SegmentKind.QUADRATIC)
        self.assertEqual(drawing.contours[0].segments()[0].controls, (Point(100, 700, QUAD),))
        drawing.set_segment_kind((0, 0), SegmentKind.LINE)
        self.assertEqual(drawing.contours[0], Contour((Point(100, 0), Point(500, 700), Point(900, 0))))

    def test_moving_an_on_curve_point_brings_its_handles(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        drawing.set_segment_kind((0, 0), SegmentKind.CUBIC)
        before = drawing.contours[0].points
        drawing.move_point((0, 0), 150, 50)
        after = drawing.contours[0].points
        self.assertEqual(after[0], Point(150, 50))
        self.assertEqual(after[1], Point(before[1].x + 50, before[1].y + 50, CUBIC))
        # The handle at the other end of the segment belongs to the other point, so it stays.
        self.assertEqual(after[2], before[2])
        # A handle moves on its own.
        drawing.move_point((0, 2), 0, 0)
        self.assertEqual(drawing.contours[0].points[2], Point(0, 0, CUBIC))

    def test_remove_points(self):
        drawing = GlyphDrawing()
        drawing.add_point(0, 0)
        drawing.add_point(0, 500)
        drawing.add_point(500, 500)
        drawing.add_point(500, 0)
        drawing.close()
        drawing.set_segment_kind((0, 0), SegmentKind.CUBIC)
        # Removing a handle steps the segment down to a quadratic, then removing its control makes it straight.
        drawing.remove_point((0, 1))
        self.assertEqual(kinds(drawing.contours[0])[0], SegmentKind.QUADRATIC)
        drawing.remove_point((0, 1))
        self.assertEqual(kinds(drawing.contours[0]), [SegmentKind.LINE] * 4)
        # Removing an on-curve point joins its neighbors.
        drawing.remove_point((0, 1))
        self.assertEqual(drawing.contours[0].points, (Point(0, 0), Point(500, 500), Point(500, 0)))
        drawing.remove_point((0, 0))
        # Two points left is the least a contour can have, so removing one more removes it.
        drawing.remove_point((0, 0))
        self.assertEqual(drawing.contours, [])

    def test_hit(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        self.assertEqual(drawing.hit(505, 695, 10), (0, 1))
        self.assertIsNone(drawing.hit(300, 300, 10))
        drawing.add_point(0, 0)
        drawing.add_point(0, 100)
        self.assertTrue(drawing.hits_start(3, 3, 10))
        self.assertFalse(drawing.hits_start(50, 50, 10))

    def test_loaded_outline_starts_on_an_on_curve_point(self):
        contour = Contour((Point(0, 500, CUBIC), Point(0, 0), Point(500, 0), Point(500, 500, CUBIC)))
        drawing = GlyphDrawing(Outline((contour,)))
        self.assertTrue(drawing.contours[0].points[0].is_on_curve)
        self.assertEqual(drawing.outline().contours[0].segments(), contour.segments())

class TestGlyphEditor(unittest.TestCase):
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

    def editor(self) -> GlyphEditor:
        editor = GlyphEditor(self.project, self.grapheme)
        self.editors.append(editor)
        editor.resize(600, 640)
        editor.show()
        app.processEvents()
        return editor

    def mouse(self, editor: GlyphEditor, kind: QMouseEvent.Type, x: int, y: int):
        # Send mouse events ourselves, since QTest's mouseMove doesn't hold the button down.
        canvas = editor.canvas
        at = QPointF(canvas.to_widget(x, y).toPoint())
        held = Qt.MouseButton.NoButton if kind is QMouseEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
        button = Qt.MouseButton.NoButton if kind is QMouseEvent.Type.MouseMove else Qt.MouseButton.LeftButton
        app.sendEvent(canvas, QMouseEvent(kind, at, canvas.mapToGlobal(at), button, held, Qt.KeyboardModifier.NoModifier))

    def click(self, editor: GlyphEditor, x: int, y: int):
        self.mouse(editor, QMouseEvent.Type.MouseButtonPress, x, y)
        self.mouse(editor, QMouseEvent.Type.MouseButtonRelease, x, y)

    def drag(self, editor: GlyphEditor, start: tuple[int, int], end: tuple[int, int]):
        self.mouse(editor, QMouseEvent.Type.MouseButtonPress, *start)
        self.mouse(editor, QMouseEvent.Type.MouseMove, *end)
        self.mouse(editor, QMouseEvent.Type.MouseButtonRelease, *end)

    def assert_near(self, point: Point, x: int, y: int):
        # Clicks land on whole pixels, so they're a few em units off.
        self.assertLessEqual(abs(point.x - x) + abs(point.y - y), 10, point)

    def test_draw_with_the_pen_and_save(self):
        editor = self.editor()
        self.assertTrue(editor.pen_button.isChecked())
        self.assertIn("Nothing drawn", editor.status.text())
        self.click(editor, 100, 0)
        self.drag(editor, (500, 700), (700, 700))
        self.click(editor, 900, 0)
        self.assertIn("close", editor.status.text())
        # Clicking the first point again closes the shape.
        self.click(editor, 100, 0)
        self.assertFalse(editor.drawing.is_drawing)
        contour = editor.drawing.contours[0]
        self.assertEqual(kinds(contour), [SegmentKind.CUBIC, SegmentKind.CUBIC, SegmentKind.LINE])
        self.assert_near(contour.segments()[1].controls[0], 700, 700)
        editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertEqual(editor.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(self.project.glyphs.outline(self.grapheme), Outline((contour,)))
        self.assertTrue(self.grapheme.is_displayable)

    def test_select_move_and_change_segments(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        self.project.glyphs.set_outline(self.grapheme, drawing.outline())
        editor = self.editor()
        # A drawn Glyph opens on the pointer, ready to fix up.
        self.assertTrue(editor.select_button.isChecked())
        self.assertFalse(editor.line_button.isEnabled())
        self.drag(editor, (500, 700), (500, 600))
        self.assertEqual(editor.drawing.selected, (0, 1))
        self.assert_near(editor.drawing.point((0, 1)), 500, 600)
        self.assertIn("On-curve point", editor.status.text())
        editor.cubic_button.click()
        self.assertEqual(kinds(editor.drawing.contours[0])[1], SegmentKind.CUBIC)
        editor.quadratic_button.click()
        self.assertEqual(kinds(editor.drawing.contours[0])[1], SegmentKind.QUADRATIC)
        self.assertIn("quadratic", editor.status.text())
        # The Delete key removes the picked point.
        app.sendEvent(editor.canvas, QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(len(editor.drawing.contours[0].segments()), 2)
        # Cancelling leaves the Glyph as it was.
        editor.reject()
        self.assertEqual(self.project.glyphs.outline(self.grapheme), drawing.outline())

    def test_switching_tools_finishes_the_shape(self):
        editor = self.editor()
        for x, y in ((0, 0), (0, 500), (500, 500)):
            self.click(editor, x, y)
        editor.select_button.click()
        self.assertFalse(editor.drawing.is_drawing)
        self.assertEqual(len(editor.drawing.contours), 1)

    def test_saving_nothing_removes_the_glyph(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        self.project.glyphs.set_outline(self.grapheme, drawing.outline())
        editor = self.editor()
        editor.clear_button.click()
        self.assertFalse(editor.clear_button.isEnabled())
        editor.accept()
        self.assertFalse(self.grapheme.has_glyph)
        # It still has its automatic code point, so it's shown from that again.
        self.assertTrue(self.grapheme.is_displayable)

    def test_glyph_pixmap(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        image = glyph_pixmap(drawing.outline(), 32, ratio=1).toImage()
        # The middle of the triangle is filled, and a top corner is empty.
        self.assertGreater(image.pixelColor(16, 22).alpha(), 0)
        self.assertEqual(image.pixelColor(2, 2).alpha(), 0)

class TestScriptsPageGlyphs(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Runes")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.script.add_grapheme("a")
        self.window = App(self.project)
        self.page = self.window.scripts_page
        self.card = self.page.script_card
        self.window.nav_buttons["scripts"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        self.temp_dir.cleanup()

    def test_draw_a_glyph_from_the_grapheme_list(self):
        table = self.card.table
        # Added without a code point, it got an automatic one (#134), so it's shown from that in the Script's font.
        self.assertEqual(table.item(0, 0).text(), "\ue000")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.assertTrue(table.item(0, 0).icon().isNull())  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.assertEqual(table.item(0, 2).text(), "U+E000  Private Use")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.assertFalse(self.card.glyph_button.isEnabled())
        table.selectRow(0)
        self.assertTrue(self.card.glyph_button.isEnabled())
        def draw_triangle(editor: GlyphEditor) -> int:
            triangle(editor.drawing)
            editor.accept()
            return editor.result()
        with mock.patch.object(GlyphEditor, "exec", new=draw_triangle):
            self.card.glyph_button.click()
        self.assertTrue(self.tinco.has_glyph)
        self.assertTrue(self.project.is_dirty)
        # The list now draws it from its Glyph, which wins over its code point.
        shown = table.item(0, 0)
        assert shown is not None
        self.assertEqual(shown.text(), "")
        self.assertFalse(shown.icon().isNull())
        self.assertEqual(table.item(0, 2).text(), "U+E000  Private Use")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        # A Grapheme with only a code point still shows as text.
        self.assertEqual(table.item(1, 0).text(), "a")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.assertTrue(table.item(1, 0).icon().isNull())  # pyright: ignore[reportOptionalMemberAccess]  The row is there.

    def test_double_click_opens_the_editor_and_cancel_keeps_it(self):
        self.card.table.selectRow(1)
        with mock.patch.object(GlyphEditor, "exec", return_value=QDialog.DialogCode.Rejected) as exec:
            self.card.table.cellDoubleClicked.emit(1, 0)
        exec.assert_called_once()
        self.assertEqual(len(self.project.glyphs), 0)

    def test_saved_glyphs_show_after_opening(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        self.project.glyphs.set_outline(self.tinco, drawing.outline())
        file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project.save(file)
        loaded = Project.load(file)
        self.window.project = loaded
        self.window._update_main_view()
        shown = self.page.script_card.table.item(0, 0)
        assert shown is not None
        self.assertFalse(shown.icon().isNull())
        self.assertIs(self.page.script_card.project, loaded)

if __name__ == "__main__":
    unittest.main()
