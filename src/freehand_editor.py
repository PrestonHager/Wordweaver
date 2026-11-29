# freehand_editor.py
#
# Freehand Glyphs in the Glyph editor: draw closed shapes by hand, see them fitted to curves, and turn the Smoothness dial.
# FreehandGlyphDrawing keeps the drawing next to the outline without any Qt, FreehandCanvas turns the mouse into shapes,
# and FreehandGlyphEditor is the Glyph editor with the Freehand tool and the Smoothness dial added.

from collections.abc import Iterable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen
from PyQt6.QtWidgets import QHBoxLayout, QSlider, QVBoxLayout, QWidget

from freehand import MAX_SMOOTHNESS, MIN_SMOOTHNESS, FreehandDrawing, check_shape, fit_shape
from glyph_editor import GlyphCanvas, GlyphDrawing, GlyphEditor, PointRef, Tool
from glyphs import Outline, SegmentKind
from theme import theme
from widgets import Button, label
from wordweaver_project import Project
from writing import Grapheme

class FreehandGlyphDrawing(GlyphDrawing):
    """A GlyphDrawing that also keeps the freehand shapes the first contours were fitted from.

    The first len(freehand.shapes) contours are the fitted shapes, in order, and any after them were drawn with the pen.
    Fixing a fitted contour by hand keeps its shape, but refitting (turning the Smoothness dial) replaces the fix.
    """

    def __init__(self, outline: Outline | None = None, drawing: FreehandDrawing | None = None):
        super().__init__(outline)
        if drawing is not None and len(self.contours) < len(drawing.shapes):
            # This can't happen through the Project's Glyphs, but a drawing that doesn't match isn't worth keeping.
            drawing = None
        self.freehand = drawing if drawing is not None else FreehandDrawing()
        # Whether a fitted contour has been fixed by hand since it was last fitted.
        self.has_fixes = False

    @property
    def fitted_count(self) -> int:
        """How many of the contours, at the start, are fitted freehand shapes."""
        return len(self.freehand.shapes)

    @property
    def smoothness(self) -> int:
        return self.freehand.smoothness

    def glyph_drawing(self) -> FreehandDrawing | None:
        """The drawing to keep with the Glyph, or None if nothing's been drawn freehand."""
        return None if self.freehand.is_empty else self.freehand

    def add_shape(self, points: Iterable[tuple[int, int]]) -> bool:
        """Fit a closed shape drawn by hand and add it, after the other fitted shapes.

        :returns: Whether it was added. A shape that's too small to fit, like a click, isn't.
        """
        shape = tuple(points)
        try:
            check_shape(shape)
        except ValueError:
            return False
        self.contours.insert(self.fitted_count, fit_shape(shape, self.smoothness))
        self.freehand = self.freehand.with_shape(shape)
        # The pen's contours moved along by one, so nothing stays picked.
        self.selected = None
        return True

    def set_smoothness(self, smoothness: int):
        """Fit the freehand shapes again at another Smoothness. Fixes made to them by hand are replaced.

        :raises ValueError: If the Smoothness isn't valid.
        """
        self.freehand = self.freehand.at(smoothness)
        self.refit()

    def refit(self):
        """Fit the freehand shapes again, replacing their contours and leaving the pen's alone."""
        if self.fitted_count:
            self.contours[:self.fitted_count] = self.freehand.contours()
            self.selected = None
        self.has_fixes = False

    def shift_freehand(self, dx: int, dy: int):
        """Move the freehand shapes as drawn, for when every contour has been moved by the same amount (like a side bearing change),
        so refitting puts them back where the contours are.

        :raises ValueError: If a point would go off the em grid.
        """
        self.freehand = self.freehand.moved(dx, dy)

    def is_fitted(self, ref: PointRef) -> bool:
        """Whether a point is on a contour fitted from a freehand shape."""
        return ref[0] < self.fitted_count

    # Editing a fitted contour by hand is a fix on top of the fit.

    def move_point(self, ref: PointRef, x: int, y: int):
        self.has_fixes = self.has_fixes or self.is_fitted(ref)
        super().move_point(ref, x, y)

    def set_segment_kind(self, ref: PointRef, kind: SegmentKind):
        self.has_fixes = self.has_fixes or self.is_fitted(ref)
        super().set_segment_kind(ref, kind)

    def remove_point(self, ref: PointRef):
        count = len(self.contours)
        fitted = self.is_fitted(ref)
        super().remove_point(ref)
        if fitted and len(self.contours) < count:
            # The whole contour went, so its shape goes too.
            self.freehand = self.freehand.without_shape(ref[0])
        elif fitted:
            self.has_fixes = True

    def clear(self):
        super().clear()
        self.freehand = FreehandDrawing((), self.smoothness)
        self.has_fixes = False

class FreehandCanvas(GlyphCanvas):
    """The Glyph canvas, where the Freehand tool draws closed shapes by hand. Letting go closes the shape and fits it."""

    def __init__(self, drawing: FreehandGlyphDrawing, parent: QWidget | None = None):
        super().__init__(drawing, parent)
        self.drawing: FreehandGlyphDrawing = drawing
        # The points of the shape being drawn, in em units, until the mouse lets go.
        self.stroke: list[tuple[int, int]] = []

    def set_tool(self, tool: Tool):
        super().set_tool(tool)
        self.stroke = []
        if tool is Tool.FREEHAND:
            self.setCursor(Qt.CursorShape.CrossCursor)

    def mousePressEvent(self, a0: QMouseEvent | None):
        if self.tool is not Tool.FREEHAND:
            super().mousePressEvent(a0)
            return
        if a0 is None or a0.button() != Qt.MouseButton.LeftButton:
            return
        self.drawing.selected = None
        self.stroke = [self.to_em(a0.position())]
        self.setFocus()
        self.update()

    def mouseMoveEvent(self, a0: QMouseEvent | None):
        if self.tool is not Tool.FREEHAND:
            super().mouseMoveEvent(a0)
            return
        if a0 is None or not self.stroke:
            return
        point = self.to_em(a0.position())
        if point != self.stroke[-1]:
            self.stroke.append(point)
            self.update()

    def mouseReleaseEvent(self, a0: QMouseEvent | None):
        if self.tool is not Tool.FREEHAND:
            super().mouseReleaseEvent(a0)
            return
        stroke, self.stroke = self.stroke, []
        if stroke:
            self.drawing.add_shape(stroke)
            self.update()
            self.changed.emit()

    def paintEvent(self, a0: QPaintEvent | None):
        super().paintEvent(a0)
        if len(self.stroke) < 2:
            return
        # The shape being drawn, as drawn, with a faint line back to where it started to show it'll be closed.
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath(self.to_widget(*self.stroke[0]))
        for x, y in self.stroke[1:]:
            path.lineTo(self.to_widget(x, y))
        accent = QColor(theme.color("accent"))
        painter.setPen(QPen(accent, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)
        painter.setPen(QPen(accent, 1, Qt.PenStyle.DotLine))
        painter.drawLine(self.to_widget(*self.stroke[-1]), self.to_widget(*self.stroke[0]))
        painter.end()

class FreehandGlyphEditor(GlyphEditor):
    """The Glyph editor with Freehand Glyphs: draw closed shapes by hand, and turn the Smoothness dial to refit them live."""

    def __init__(self, project: Project, grapheme: Grapheme, parent: QWidget | None = None):
        super().__init__(project, grapheme, parent)
        drawing = self.drawing
        assert isinstance(drawing, FreehandGlyphDrawing)
        self.freehand_drawing = drawing

        # The Freehand tool goes next to the Pen and Select.
        self.freehand_button = Button("Freehand", "lasso", "tool", "Draw a closed shape by hand. Let go to close it, and it's fitted to smooth curves.", self)
        self.freehand_button.setCheckable(True)
        self.freehand_button.clicked.connect(lambda _=False: self.set_tool(Tool.FREEHAND))
        self.tools.insertWidget(self.tools.indexOf(self.select_button) + 1, self.freehand_button)

        # The Smoothness dial goes under the canvas.
        row = QHBoxLayout()
        row.addWidget(label("Smoothness", None, self))
        self.smoothness = QSlider(Qt.Orientation.Horizontal, self)
        self.smoothness.setRange(MIN_SMOOTHNESS, MAX_SMOOTHNESS)
        self.smoothness.setValue(drawing.smoothness)
        self.smoothness.setToolTip("How much small wobble in freehand shapes is ignored. Higher is smoother, with fewer curves.")
        self.smoothness.valueChanged.connect(self.set_smoothness)
        row.addWidget(self.smoothness, 1)
        self.smoothness_value = label(str(drawing.smoothness), "muted", self)
        self.smoothness_value.setMinimumWidth(28)
        row.addWidget(self.smoothness_value)
        outer = self.layout()
        assert isinstance(outer, QVBoxLayout)
        # It goes just above the status line, under the canvas.
        outer.insertLayout(outer.indexOf(self.status), row)
        self.set_tool(self.canvas.tool)

    def _new_drawing(self) -> GlyphDrawing:
        glyph = self.project.glyphs.get(self.grapheme)
        return FreehandGlyphDrawing(glyph.outline if glyph is not None else None, glyph.drawing if glyph is not None else None)

    def _new_canvas(self) -> GlyphCanvas:
        assert isinstance(self.drawing, FreehandGlyphDrawing)
        return FreehandCanvas(self.drawing, self)

    def set_tool(self, tool: Tool):
        super().set_tool(tool)
        # The base editor picks its first tool before the Freehand button is made.
        if hasattr(self, "freehand_button"):
            self.freehand_button.setChecked(tool is Tool.FREEHAND)
            self._update()

    def set_smoothness(self, smoothness: int):
        """Refit the freehand shapes at this Smoothness, so the outline updates as the dial turns."""
        self.freehand_drawing.set_smoothness(smoothness)
        self.smoothness_value.setText(str(smoothness))
        self.canvas.update()
        self._update()

    def _update(self):
        super()._update()
        if not hasattr(self, "freehand_button"):
            return
        drawing = self.freehand_drawing
        if self.canvas.tool is Tool.FREEHAND and drawing.selected is None:
            count = drawing.fitted_count
            drawn = f"{count} freehand shape{'' if count == 1 else 's'}. " if count else ""
            self.status.setText(f"{drawn}Draw a closed shape by hand, and let go to close it. Turn Smoothness to smooth out wobble.")
        elif drawing.has_fixes:
            self.status.setText(self.status.text() + " Turning Smoothness again replaces your fixes to the freehand shapes.")

    def accept(self):
        # The base editor saves the outline as a plain Glyph, then the freehand drawing is put with it so it can be refitted later.
        super().accept()
        glyph = self.project.glyphs.get(self.grapheme)
        drawing = self.freehand_drawing.glyph_drawing()
        if glyph is not None and drawing is not None:
            self.project.glyphs.set_outline(self.grapheme, glyph.outline, drawing)

__all__ = ["FreehandCanvas", "FreehandGlyphDrawing", "FreehandGlyphEditor"]
