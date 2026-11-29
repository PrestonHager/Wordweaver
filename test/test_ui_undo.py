# test/test_ui_undo.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QWidget

from composed_glyph_editor import ComposedGlyphEditor
from freehand import FreehandDrawing
from freehand_editor import FreehandGlyphDrawing, FreehandGlyphEditor
from glyph_editor import GlyphDrawing, GlyphEditor, Tool
from glyphs import Contour, Outline, Point, SegmentKind
from theme import theme
from undo_history import UndoHistory
from wordweaver_project import Project
from writing import ComponentPlacement

app = QApplication.instance() or QApplication([])

def box(left: int, bottom: int, right: int, top: int) -> Outline:
    return Outline((Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom))),))

def triangle(drawing: GlyphDrawing):
    drawing.add_point(100, 0)
    drawing.add_point(500, 700)
    drawing.add_point(900, 0)
    drawing.close()

def circle(cx: int = 500, cy: int = 300, r: int = 250, count: int = 60) -> list[tuple[int, int]]:
    import math
    return [(round(cx + r * math.cos(2 * math.pi * i / count)), round(cy + r * math.sin(2 * math.pi * i / count))) for i in range(count)]

class TestUndoHistory(unittest.TestCase):
    def test_undo_and_redo_step_through_the_states(self):
        history = UndoHistory("a")
        self.assertFalse(history.can_undo)
        self.assertFalse(history.can_redo)
        self.assertTrue(history.record("b"))
        self.assertTrue(history.record("c"))
        self.assertEqual(history.undo(), "b")
        self.assertEqual(history.undo(), "a")
        self.assertFalse(history.can_undo)
        self.assertEqual(history.redo(), "b")
        self.assertTrue(history.can_redo)
        self.assertEqual(history.current, "b")

    def test_recording_the_same_state_is_not_a_step(self):
        history = UndoHistory(1)
        self.assertFalse(history.record(1))
        self.assertFalse(history.can_undo)

    def test_a_change_after_undoing_throws_away_redo(self):
        history = UndoHistory(1)
        history.record(2)
        history.undo()
        history.record(3)
        self.assertFalse(history.can_redo)
        self.assertEqual(history.undo(), 1)

    def test_nothing_to_undo_or_redo(self):
        history = UndoHistory(1)
        with self.assertRaises(IndexError):
            history.undo()
        with self.assertRaises(IndexError):
            history.redo()

class TestDrawingSnapshots(unittest.TestCase):
    def test_every_glyph_drawing_edit_can_be_undone_and_redone(self):
        drawing = GlyphDrawing()
        history = UndoHistory(drawing.snapshot())
        # Each pen point is a step, so undoing while drawing takes the last point off.
        drawing.add_point(100, 0)
        history.record(drawing.snapshot())
        drawing.add_point(500, 700)
        drawing.pull_handle(700, 700)
        history.record(drawing.snapshot())
        smooth = drawing.snapshot()
        drawing.restore(history.undo())
        self.assertEqual(drawing.open, [Point(100, 0)])
        drawing.restore(history.redo())
        self.assertEqual(drawing.snapshot(), smooth)
        drawing.add_point(900, 0)
        drawing.close()
        history.record(drawing.snapshot())
        closed = drawing.outline()
        drawing.move_point((0, 0), 150, 50)
        history.record(drawing.snapshot())
        drawing.set_segment_kind((0, 0), SegmentKind.LINE)
        history.record(drawing.snapshot())
        drawing.remove_point((0, 0))
        history.record(drawing.snapshot())
        drawing.clear()
        history.record(drawing.snapshot())
        for _ in range(4):
            drawing.restore(history.undo())
        self.assertEqual(drawing.outline(), closed)
        self.assertFalse(drawing.is_drawing)
        while history.can_redo:
            drawing.restore(history.redo())
        self.assertTrue(drawing.outline().is_empty)

    def test_restoring_keeps_the_picked_point_if_its_still_there(self):
        drawing = GlyphDrawing()
        triangle(drawing)
        before = drawing.snapshot()
        drawing.selected = (0, 2)
        drawing.move_point((0, 2), 800, 100)
        drawing.restore(before)
        self.assertEqual(drawing.selected, (0, 2))
        self.assertEqual(drawing.point((0, 2)), Point(900, 0))
        drawing.restore(GlyphDrawing().snapshot())
        self.assertIsNone(drawing.selected)

    def test_freehand_shapes_strokes_and_dials_can_be_undone(self):
        drawing = FreehandGlyphDrawing()
        history = UndoHistory(drawing.snapshot())
        drawing.add_shape(circle())
        history.record(drawing.snapshot())
        drawing.set_smoothness(80)
        history.record(drawing.snapshot())
        drawing.add_stroke([(100, 100), (900, 100)])
        history.record(drawing.snapshot())
        drawing.set_stroke_width(drawing.stroke_width + 40)
        history.record(drawing.snapshot())
        drawing.restore(history.undo())
        self.assertEqual(drawing.freehand.strokes[0].width, drawing.stroke_width)
        drawing.restore(history.undo())
        self.assertEqual(drawing.freehand.strokes, ())
        self.assertEqual(drawing.fitted_count, 1)
        drawing.restore(history.undo())
        self.assertNotEqual(drawing.smoothness, 80)
        drawing.restore(history.undo())
        self.assertTrue(drawing.outline().is_empty)
        self.assertIsNone(drawing.glyph_drawing())
        while history.can_redo:
            drawing.restore(history.redo())
        self.assertEqual(drawing.smoothness, 80)
        self.assertEqual(drawing.fitted_count, 2)

    def test_removing_a_stroke_contour_can_be_undone(self):
        drawing = FreehandGlyphDrawing()
        drawing.add_stroke([(100, 100), (300, 100)])
        drawing.add_stroke([(600, 500), (900, 500)])
        before = drawing.snapshot()
        while drawing.fitted_count == 2:
            drawing.remove_point((1, 0))
        drawing.restore(before)
        self.assertEqual(len(drawing.freehand.strokes), 2)
        self.assertEqual(drawing.snapshot(), before)

class EditorTest(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Runes")
        self.grapheme = self.script.add_grapheme(name="tinco")
        self.windows: list[QWidget] = []

    def tearDown(self):
        for window in self.windows:
            window.close()
            window.deleteLater()

    def show(self, editor):
        self.windows.append(editor)
        editor.resize(800, 720)
        editor.show()
        editor.activateWindow()
        app.processEvents()
        return editor

    def mouse(self, canvas, kind: QMouseEvent.Type, x: int, y: int):
        at = QPointF(canvas.to_widget(x, y).toPoint())
        held = Qt.MouseButton.NoButton if kind is QMouseEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
        button = Qt.MouseButton.NoButton if kind is QMouseEvent.Type.MouseMove else Qt.MouseButton.LeftButton
        app.sendEvent(canvas, QMouseEvent(kind, at, canvas.mapToGlobal(at), button, held, Qt.KeyboardModifier.NoModifier))

    def drag(self, canvas, points: list[tuple[int, int]]):
        self.mouse(canvas, QMouseEvent.Type.MouseButtonPress, *points[0])
        for point in points[1:]:
            self.mouse(canvas, QMouseEvent.Type.MouseMove, *point)
        self.mouse(canvas, QMouseEvent.Type.MouseButtonRelease, *points[-1])

    def key(self, widget: QWidget, key: Qt.Key, modifiers: Qt.KeyboardModifier = Qt.KeyboardModifier.ControlModifier):
        widget.setFocus()
        # The stubs only list QTest.keyClick for a QWindow, but it takes a QWidget too.
        QTest.keyClick(widget, key, modifiers)  # pyright: ignore[reportArgumentType, reportCallIssue]  PyQt6 stub bug.
        app.processEvents()

    def save(self, editor):
        editor.buttons.button(editor.buttons.StandardButton.Save).click()

class TestGlyphEditorUndo(EditorTest):
    def editor(self) -> GlyphEditor:
        return self.show(GlyphEditor(self.project, self.grapheme))

    def test_buttons_start_disabled_and_follow_the_history(self):
        editor = self.editor()
        undo, redo = editor.undo.undo_button, editor.undo.redo_button
        self.assertFalse(undo.isEnabled())
        self.assertFalse(redo.isEnabled())
        self.mouse(editor.canvas, QMouseEvent.Type.MouseButtonPress, 100, 0)
        self.mouse(editor.canvas, QMouseEvent.Type.MouseButtonRelease, 100, 0)
        self.assertTrue(undo.isEnabled())
        undo.click()
        self.assertFalse(editor.drawing.is_drawing)
        self.assertFalse(undo.isEnabled())
        self.assertTrue(redo.isEnabled())
        redo.click()
        self.assertEqual(len(editor.drawing.open), 1)
        self.assertFalse(redo.isEnabled())

    def test_a_drag_is_one_step(self):
        self.project.glyphs.set_outline(self.grapheme, box(100, 0, 900, 700))
        editor = self.editor()
        self.assertIs(editor.canvas.tool, Tool.SELECT)
        before = editor.drawing.outline()
        self.drag(editor.canvas, [(100, 0), (150, 50), (200, 100), (250, 150)])
        self.assertNotEqual(editor.drawing.outline(), before)
        editor.undo.undo()
        self.assertEqual(editor.drawing.outline(), before)
        self.assertFalse(editor.undo.undo_button.isEnabled())
        # Just clicking a point picks it, which isn't a step.
        self.drag(editor.canvas, [(100, 0)])
        self.assertFalse(editor.undo.undo_button.isEnabled())
        self.assertTrue(editor.undo.redo_button.isEnabled())

    def test_segment_kind_delete_and_clear(self):
        self.project.glyphs.set_outline(self.grapheme, box(100, 0, 900, 700))
        editor = self.editor()
        before = editor.drawing.outline()
        self.drag(editor.canvas, [(100, 0)])
        self.assertEqual(editor.drawing.selected, (0, 0))
        editor.cubic_button.click()
        editor.remove_point_button.click()
        editor.clear_button.click()
        self.assertTrue(editor.drawing.outline().is_empty)
        editor.undo.undo()
        self.assertEqual(len(editor.drawing.contours[0].segments()), 3)
        editor.undo.undo()
        self.assertEqual(editor.drawing.contours[0].segments()[0].kind, SegmentKind.CUBIC)
        editor.undo.undo()
        self.assertEqual(editor.drawing.outline(), before)

    def test_the_keys_undo_and_redo(self):
        editor = self.editor()
        canvas = editor.canvas
        for point in ((100, 0), (500, 700)):
            self.drag(canvas, [point])
        self.key(canvas, Qt.Key.Key_Z)
        self.assertEqual(len(editor.drawing.open), 1)
        self.key(canvas, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(len(editor.drawing.open), 2)
        self.key(canvas, Qt.Key.Key_Z)
        self.key(canvas, Qt.Key.Key_Y)
        self.assertEqual(len(editor.drawing.open), 2)

    def test_undoing_into_an_open_shape_goes_back_to_the_pen(self):
        editor = self.editor()
        for point in ((100, 0), (500, 700), (900, 0)):
            self.drag(editor.canvas, [point])
        editor.set_tool(Tool.SELECT)
        self.assertFalse(editor.drawing.is_drawing)
        editor.undo.undo()
        self.assertTrue(editor.drawing.is_drawing)
        self.assertIs(editor.canvas.tool, Tool.PEN)
        self.assertTrue(editor.pen_button.isChecked())

    def test_metrics_can_be_undone_even_from_their_boxes(self):
        self.project.glyphs.set_outline(self.grapheme, box(100, 0, 900, 700))
        editor = self.editor()
        metrics = editor.metrics
        before = (editor.drawing.outline(), metrics.advance_width)
        metrics.left_input.setValue(200)
        metrics.width_input.setValue(1300)
        metrics.guide_inputs["x_height"].setValue(450)
        # Ctrl+Z in a number box undoes the editor, not just the box's typing.
        self.key(metrics.width_input, Qt.Key.Key_Z)
        self.assertEqual(metrics.guide_lines.x_height, 500)
        self.assertEqual(metrics.guide_inputs["x_height"].value(), 500)
        editor.undo.undo()
        self.assertEqual(metrics.advance_width, 1100)
        self.assertEqual(metrics.width_input.value(), 1100)
        self.assertEqual(editor.canvas.advance_width, 1100)
        editor.undo.undo()
        self.assertEqual((editor.drawing.outline(), metrics.advance_width), before)
        self.assertEqual(metrics.left_input.value(), 100)

    def test_undoing_to_the_start_saves_the_glyph_as_it_was(self):
        self.project.glyphs.set_outline(self.grapheme, box(100, 0, 900, 700))
        before = self.project.glyphs.get(self.grapheme)
        editor = self.editor()
        self.drag(editor.canvas, [(100, 0), (300, 300)])
        editor.metrics.width_input.setValue(1400)
        editor.clear_button.click()
        while editor.undo.undo_button.isEnabled():
            editor.undo.undo_button.click()
        self.save(editor)
        self.assertEqual(self.project.glyphs.get(self.grapheme), before)

class TestFreehandEditorUndo(EditorTest):
    def editor(self) -> FreehandGlyphEditor:
        return self.show(FreehandGlyphEditor(self.project, self.grapheme))

    def test_shapes_and_strokes_are_steps(self):
        editor = self.editor()
        editor.freehand_button.click()
        self.drag(editor.canvas, circle())
        editor.stroke_button.click()
        self.drag(editor.canvas, [(100, 100), (500, 100), (900, 100)])
        self.assertEqual(editor.freehand_drawing.fitted_count, 2)
        editor.undo.undo()
        self.assertEqual(editor.freehand_drawing.freehand.strokes, ())
        editor.undo.undo()
        self.assertTrue(editor.drawing.outline().is_empty)
        editor.undo.redo()
        self.assertEqual(len(editor.freehand_drawing.freehand.shapes), 1)

    def test_turning_a_dial_is_one_step(self):
        editor = self.editor()
        editor.freehand_button.click()
        self.drag(editor.canvas, circle())
        start = editor.smoothness.value()
        fitted = editor.drawing.outline()
        # Dragging the dial refits at every value, but it's one step when it's let go.
        editor.smoothness.setSliderDown(True)
        for value in range(start + 1, start + 20):
            editor.smoothness.setValue(value)
        editor.smoothness.setSliderDown(False)
        editor.undo.undo()
        self.assertEqual(editor.smoothness.value(), start)
        self.assertEqual(editor.smoothness_value.text(), str(start))
        self.assertEqual(editor.freehand_drawing.smoothness, start)
        self.assertEqual(editor.drawing.outline(), fitted)
        # A drawn shape is the step before it.
        editor.undo.undo()
        self.assertTrue(editor.drawing.outline().is_empty)

    def test_width_dial(self):
        editor = self.editor()
        width = editor.width_dial.value()
        editor.width_dial.setValue(width + 30)
        editor.undo.undo()
        self.assertEqual(editor.width_dial.value(), width)
        self.assertEqual(editor.width_value.text(), str(width))
        self.assertEqual(editor.freehand_drawing.stroke_width, width)

    def test_undoing_to_the_start_saves_the_glyph_as_it_was(self):
        self.project.glyphs.fit_drawing(self.grapheme, FreehandDrawing((tuple(circle()),), 50))
        before = self.project.glyphs.get(self.grapheme)
        editor = self.editor()
        editor.smoothness.setValue(90)
        editor.stroke_button.click()
        self.drag(editor.canvas, [(100, 100), (900, 100)])
        while editor.undo.undo_button.isEnabled():
            self.key(editor.canvas, Qt.Key.Key_Z)
        self.save(editor)
        self.assertEqual(self.project.glyphs.get(self.grapheme), before)

class TestComposedEditorUndo(EditorTest):
    def setUp(self):
        super().setUp()
        self.tree, self.grove = self.script.add_graphemes([ord(c) for c in "木林"])
        self.script.add_component(self.grove, self.tree, placement=ComponentPlacement.LEFT)
        self.script.add_component(self.grove, self.tree, placement=ComponentPlacement.RIGHT)
        self.project.glyphs.set_outline(self.tree, box(0, -200, 1000, 800))

    def editor(self) -> ComposedGlyphEditor:
        return self.show(ComposedGlyphEditor(self.project, self.grove))

    def test_a_drag_is_one_step(self):
        editor = self.editor()
        self.assertFalse(editor.undo.undo_button.isEnabled())
        # Picking the other Component isn't a step, but dragging it is, however far it goes.
        self.drag(editor.canvas, [(750, 300), (720, 330), (690, 360), (650, 400)])
        self.assertEqual(editor.picked_index(), 1)
        self.assertTrue(editor.components[1].is_adjusted)
        editor.undo.undo_button.click()
        self.assertFalse(editor.components[1].is_adjusted)
        self.assertEqual((editor.x_input.value(), editor.y_input.value()), (0, 0))
        self.assertFalse(editor.undo.undo_button.isEnabled())
        editor.undo.redo_button.click()
        self.assertTrue(editor.components[1].is_adjusted)

    def test_numbers_width_and_keys(self):
        editor = self.editor()
        editor.x_input.setValue(40)
        editor.height_scale.setValue(50)
        editor.width_input.setValue(1200)
        self.key(editor.width_input, Qt.Key.Key_Z)
        self.assertEqual(editor.advance_width, 1000)
        self.assertEqual(editor.width_input.value(), 1000)
        self.key(editor.canvas, Qt.Key.Key_Z)
        self.assertEqual(editor.components[0].offset, (40, 0))
        self.assertEqual(editor.components[0].scale[0], editor.components[0].scale[1])
        self.key(editor.canvas, Qt.Key.Key_Y)
        self.assertEqual(editor.height_scale.value(), 50)

    def test_undoing_to_the_start_saves_it_as_it_was(self):
        editor = self.editor()
        before = self.grove.components
        editor.x_input.setValue(40)
        editor.reset_button.click()
        editor.y_input.setValue(-30)
        while editor.undo.undo_button.isEnabled():
            editor.undo.undo()
        editor.accept()
        self.assertEqual(self.grove.components, before)
        self.assertIsNone(self.grove._glyph)

if __name__ == "__main__":
    unittest.main()
