# freehand_editor.py
#
# Freehand Glyphs in the Glyph editor: draw closed shapes or pen strokes by hand, see them fitted to curves, and turn the
# Smoothness and Width dials. FreehandGlyphDrawing keeps the drawing next to the outline without any Qt, FreehandCanvas turns
# the mouse into shapes and strokes, and FreehandGlyphEditor is the Glyph editor with the Freehand and Stroke tools and the dials added.

from collections.abc import Iterable

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen
from PyQt6.QtWidgets import QHBoxLayout, QSlider, QVBoxLayout, QWidget

from freehand import MAX_SMOOTHNESS, MIN_SMOOTHNESS, FreehandDrawing, check_shape, fit_shape
from glyph_editor import DrawingSnapshot, GlyphCanvas, GlyphDrawing, GlyphEditor, PointRef, Tool
from glyphs import Outline, SegmentKind
from pen_stroke import MAX_STROKE_WIDTH, MIN_STROKE_WIDTH, check_stroke, check_width
from theme import theme
from widgets import Button, label
from wordweaver_project import Project
from writing import Grapheme

class FreehandGlyphDrawing(GlyphDrawing):
    """A GlyphDrawing that also keeps the freehand shapes and pen strokes the first contours were fitted from.

    The first len(freehand.shapes) contours are the fitted shapes, in order. Then come the contours the pen strokes were
    fitted and swept to, all together, and any after them were drawn with the Bézier pen.
    Fixing a fitted contour by hand keeps its shape or strokes, but refitting (turning a dial, or drawing another stroke) replaces the fix.
    """

    def __init__(self, outline: Outline | None = None, drawing: FreehandDrawing | None = None, fitted_count: int | None = None):
        """:param fitted_count: How many contours at the start were fitted from the drawing (see Glyph.fitted_count).
            By default, as many as the drawing fits to now.
        """
        super().__init__(outline)
        if drawing is not None and fitted_count is None:
            fitted_count = drawing.fitted_count
        if drawing is not None and fitted_count is not None and (len(self.contours) < fitted_count or fitted_count < len(drawing.shapes)):
            # This can't happen through the Project's Glyphs, but a drawing that doesn't match isn't worth keeping.
            drawing = None
        self.freehand = drawing if drawing is not None else FreehandDrawing()
        # How many contours the strokes are fitted to, after the shapes' contours, and which strokes each one comes from.
        self._stroke_count = fitted_count - len(self.freehand.shapes) if drawing is not None and fitted_count is not None else 0
        self._stroke_sources = self._sources()
        # How wide the next pen stroke is.
        self.stroke_width = self.freehand.stroke_width
        # Whether a fitted contour has been fixed by hand since it was last fitted.
        self.has_fixes = False

    def _sources(self) -> list[frozenset[int]]:
        # Which strokes each stroke contour comes from. If the Glyph was fitted by another version and the count doesn't
        # match today's fit, each one is taken to come from every stroke.
        fitted = self.freehand.stroke_contours() if self.freehand.strokes else ()
        if len(fitted) == self._stroke_count:
            return [contour.strokes for contour in fitted]
        return [frozenset(range(len(self.freehand.strokes)))] * self._stroke_count

    @property
    def fitted_count(self) -> int:
        """How many of the contours, at the start, are fitted from freehand shapes and pen strokes."""
        return len(self.freehand.shapes) + self._stroke_count

    @property
    def stroke_start(self) -> int:
        """Which contour the pen strokes' contours start at, after the shapes' contours."""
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
        # It goes after the other shapes, before the strokes' contours.
        self.contours.insert(self.stroke_start, fit_shape(shape, self.smoothness))
        self.freehand = self.freehand.with_shape(shape)
        # The contours after it moved along by one, so nothing stays picked.
        self.selected = None
        return True

    def add_stroke(self, points: Iterable[tuple[int, int]]) -> bool:
        """Add a pen stroke drawn by hand, as wide as stroke_width, and fit the strokes again with it.

        Strokes that overlap are joined into one outline. Fixes made by hand to the strokes' contours are replaced.

        :returns: Whether it was added. Even a tap makes a dot, so only a stroke with no points isn't.
        """
        stroke = tuple(points)
        try:
            check_stroke(stroke)
        except ValueError:
            return False
        self.freehand = self.freehand.with_stroke(stroke, self.stroke_width)
        self._refit_strokes()
        return True

    def set_stroke_width(self, width: int):
        """Make every pen stroke, and the ones drawn next, this wide, and fit them again.

        :raises ValueError: If the width isn't valid.
        """
        self.stroke_width = check_width(width)
        if self.freehand.strokes:
            self.freehand = self.freehand.with_width(width)
            self._refit_strokes()

    def _refit_strokes(self):
        # Replace the strokes' contours with a new fit, leaving the shapes' and the pen's alone.
        fitted = self.freehand.stroke_contours() if self.freehand.strokes else ()
        start = self.stroke_start
        self.contours[start:start + self._stroke_count] = [contour.contour for contour in fitted]
        self._stroke_count = len(fitted)
        self._stroke_sources = [contour.strokes for contour in fitted]
        self.selected = None

    def set_smoothness(self, smoothness: int):
        """Fit the freehand shapes again at another Smoothness. Fixes made to them by hand are replaced.

        :raises ValueError: If the Smoothness isn't valid.
        """
        self.freehand = self.freehand.at(smoothness)
        self.refit()

    def refit(self):
        """Fit the freehand shapes and strokes again, replacing their contours and leaving the pen's alone."""
        if self.fitted_count:
            self.contours[:self.fitted_count] = self.freehand.contours()
            self._stroke_count = self.freehand.fitted_count - len(self.freehand.shapes)
            self._stroke_sources = self._sources()
            self.selected = None
        self.has_fixes = False

    def shift_freehand(self, dx: int, dy: int):
        """Move the freehand shapes and strokes as drawn, for when every contour has been moved by the same amount (like a side bearing change),
        so refitting puts them back where the contours are.

        :raises ValueError: If a point would go off the em grid.
        """
        self.freehand = self.freehand.moved(dx, dy)

    def is_fitted(self, ref: PointRef) -> bool:
        """Whether a point is on a contour fitted from a freehand shape or pen strokes."""
        return ref[0] < self.fitted_count

    def is_stroke(self, ref: PointRef) -> bool:
        """Whether a point is on a contour the pen strokes were fitted to."""
        return self.stroke_start <= ref[0] < self.fitted_count

    def snapshot(self) -> DrawingSnapshot:
        return (super().snapshot(), self.freehand, self._stroke_count, tuple(self._stroke_sources), self.stroke_width, self.has_fixes)

    def restore(self, snapshot: DrawingSnapshot):
        drawing, self.freehand, self._stroke_count, sources, self.stroke_width, self.has_fixes = snapshot
        self._stroke_sources = list(sources)
        super().restore(drawing)

    # Editing a fitted contour by hand is a fix on top of the fit.

    def move_point(self, ref: PointRef, x: int, y: int):
        self.has_fixes = self.has_fixes or self.is_fitted(ref)
        super().move_point(ref, x, y)

    def set_segment_kind(self, ref: PointRef, kind: SegmentKind):
        self.has_fixes = self.has_fixes or self.is_fitted(ref)
        super().set_segment_kind(ref, kind)

    def remove_point(self, ref: PointRef):
        count = len(self.contours)
        fitted, stroke = self.is_fitted(ref), self.is_stroke(ref)
        super().remove_point(ref)
        if stroke and len(self.contours) < count:
            # The whole contour went, so the strokes it came from go too, and the rest are fitted again without them.
            index = ref[0] - self.stroke_start
            gone = self._stroke_sources.pop(index)
            self._stroke_count -= 1
            self.freehand = self.freehand.without_strokes(gone)
            self._refit_strokes()
        elif fitted and len(self.contours) < count:
            # The whole contour went, so its shape goes too.
            self.freehand = self.freehand.without_shape(ref[0])
        elif fitted:
            self.has_fixes = True

    def clear(self):
        super().clear()
        self.freehand = FreehandDrawing((), self.smoothness)
        self._stroke_count = 0
        self._stroke_sources = []
        self.has_fixes = False

class FreehandCanvas(GlyphCanvas):
    """The Glyph canvas, where the Freehand tool draws closed shapes by hand and the Stroke tool draws pen strokes.
    Letting go closes the shape, or ends the stroke, and fits it."""

    def __init__(self, drawing: FreehandGlyphDrawing, parent: QWidget | None = None):
        super().__init__(drawing, parent)
        self.drawing: FreehandGlyphDrawing = drawing
        # The points of the shape or stroke being drawn, in em units, until the mouse lets go.
        self.stroke: list[tuple[int, int]] = []

    @property
    def is_freehand(self) -> bool:
        """Whether the tool draws by hand."""
        return self.tool in (Tool.FREEHAND, Tool.STROKE)

    def set_tool(self, tool: Tool):
        super().set_tool(tool)
        self.stroke = []
        if tool in (Tool.FREEHAND, Tool.STROKE):
            self.setCursor(Qt.CursorShape.CrossCursor)

    def mousePressEvent(self, a0: QMouseEvent | None):
        if not self.is_freehand:
            super().mousePressEvent(a0)
            return
        if a0 is None or a0.button() != Qt.MouseButton.LeftButton:
            return
        self.drawing.selected = None
        self.stroke = [self.to_em(a0.position())]
        self.setFocus()
        self.update()

    def mouseMoveEvent(self, a0: QMouseEvent | None):
        if not self.is_freehand:
            super().mouseMoveEvent(a0)
            return
        if a0 is None or not self.stroke:
            return
        point = self.to_em(a0.position())
        if point != self.stroke[-1]:
            self.stroke.append(point)
            self.update()

    def mouseReleaseEvent(self, a0: QMouseEvent | None):
        if not self.is_freehand:
            super().mouseReleaseEvent(a0)
            return
        stroke, self.stroke = self.stroke, []
        if stroke and self.tool is Tool.STROKE:
            self.drawing.add_stroke(stroke)
            self.update()
            self.changed.emit()
        elif stroke:
            self.drawing.add_shape(stroke)
            self.update()
            self.changed.emit()

    def paintEvent(self, a0: QPaintEvent | None):
        super().paintEvent(a0)
        if self.stroke and self.tool is Tool.STROKE:
            self._paint_stroke()
            return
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

    def _paint_stroke(self):
        # The stroke being drawn, as drawn, as wide as it'll be, with its centre line on top.
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath(self.to_widget(*self.stroke[0]))
        for x, y in self.stroke[1:]:
            path.lineTo(self.to_widget(x, y))
        if len(self.stroke) == 1:
            # A tap is a dot, and a path that goes nowhere isn't drawn, so nudge it.
            path.lineTo(self.to_widget(*self.stroke[0]) + QPointF(0.01, 0))
        accent = QColor(theme.color("accent"))
        wide = QColor(accent)
        wide.setAlphaF(0.35)
        width = self.drawing.stroke_width * self._view()[0]
        painter.setPen(QPen(wide, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)
        painter.setPen(QPen(accent, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)
        painter.end()

class FreehandGlyphEditor(GlyphEditor):
    """The Glyph editor with Freehand Glyphs: draw closed shapes or pen strokes by hand, and turn the Smoothness and Width
    dials to refit them live."""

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
        # And the Stroke tool after it.
        self.stroke_button = Button("Stroke", "brush", "tool", "Draw a pen stroke by hand. It's fitted to smooth curves and drawn as wide as the Width dial says.", self)
        self.stroke_button.setCheckable(True)
        self.stroke_button.clicked.connect(lambda _=False: self.set_tool(Tool.STROKE))
        self.tools.insertWidget(self.tools.indexOf(self.freehand_button) + 1, self.stroke_button)

        # The Smoothness and Width dials go under the canvas.
        row = QHBoxLayout()
        row.addWidget(label("Smoothness", None, self))
        self.smoothness = QSlider(Qt.Orientation.Horizontal, self)
        self.smoothness.setRange(MIN_SMOOTHNESS, MAX_SMOOTHNESS)
        self.smoothness.setValue(drawing.smoothness)
        self.smoothness.setToolTip("How much small wobble in freehand shapes is ignored. Higher is smoother, with fewer curves.")
        self.smoothness.valueChanged.connect(self.set_smoothness)
        # Turning a dial is one step to undo, recorded when it's let go.
        self.smoothness.sliderReleased.connect(self._update)
        row.addWidget(self.smoothness, 1)
        self.smoothness_value = label(str(drawing.smoothness), "muted", self)
        self.smoothness_value.setMinimumWidth(28)
        row.addWidget(self.smoothness_value)
        row.addSpacing(12)
        row.addWidget(label("Width", None, self))
        self.width_dial = QSlider(Qt.Orientation.Horizontal, self)
        self.width_dial.setRange(MIN_STROKE_WIDTH, MAX_STROKE_WIDTH)
        self.width_dial.setValue(drawing.stroke_width)
        self.width_dial.setToolTip("How wide pen strokes are, in em units. Turning it changes every stroke, and the ones you draw next.")
        self.width_dial.valueChanged.connect(self.set_stroke_width)
        self.width_dial.sliderReleased.connect(self._update)
        row.addWidget(self.width_dial, 1)
        self.width_value = label(str(drawing.stroke_width), "muted", self)
        self.width_value.setMinimumWidth(28)
        row.addWidget(self.width_value)
        outer = self.layout()
        assert isinstance(outer, QVBoxLayout)
        # It goes just above the status line, under the canvas.
        outer.insertLayout(outer.indexOf(self.status), row)
        self.set_tool(self.canvas.tool)

    def _new_drawing(self) -> GlyphDrawing:
        glyph = self.project.glyphs.get(self.grapheme)
        if glyph is None:
            return FreehandGlyphDrawing()
        return FreehandGlyphDrawing(glyph.outline, glyph.drawing, glyph.fitted_count if glyph.drawing is not None else None)

    def _new_canvas(self) -> GlyphCanvas:
        assert isinstance(self.drawing, FreehandGlyphDrawing)
        return FreehandCanvas(self.drawing, self)

    def set_tool(self, tool: Tool):
        super().set_tool(tool)
        # The base editor picks its first tool before the Freehand button is made.
        if hasattr(self, "stroke_button"):
            self.freehand_button.setChecked(tool is Tool.FREEHAND)
            self.stroke_button.setChecked(tool is Tool.STROKE)
            self._update()

    def set_smoothness(self, smoothness: int):
        """Refit the freehand shapes at this Smoothness, so the outline updates as the dial turns."""
        self.freehand_drawing.set_smoothness(smoothness)
        self.smoothness_value.setText(str(smoothness))
        self.canvas.update()
        self._update()

    def set_stroke_width(self, width: int):
        """Make every pen stroke this wide, and the ones drawn next, so the outline updates as the dial turns."""
        self.freehand_drawing.set_stroke_width(width)
        self.width_value.setText(str(width))
        self.canvas.update()
        self._update()

    def _is_dragging(self) -> bool:
        dials = (self.smoothness, self.width_dial) if hasattr(self, "width_dial") else ()
        return super()._is_dragging() or any(dial.isSliderDown() for dial in dials)

    def _restore(self, snapshot: object):
        super()._restore(snapshot)
        # The dials show the Smoothness and Width that were put back.
        drawing = self.freehand_drawing
        for dial, value, shown in ((self.smoothness, drawing.smoothness, self.smoothness_value),
                                   (self.width_dial, drawing.stroke_width, self.width_value)):
            dial.blockSignals(True)
            dial.setValue(value)
            dial.blockSignals(False)
            shown.setText(str(value))

    def _update(self):
        super()._update()
        if not hasattr(self, "stroke_button"):
            return
        drawing = self.freehand_drawing
        if self.canvas.tool is Tool.FREEHAND and drawing.selected is None:
            count = len(drawing.freehand.shapes)
            drawn = f"{count} freehand shape{'' if count == 1 else 's'}. " if count else ""
            self.status.setText(f"{drawn}Draw a closed shape by hand, and let go to close it. Turn Smoothness to smooth out wobble.")
        elif self.canvas.tool is Tool.STROKE and drawing.selected is None:
            count = len(drawing.freehand.strokes)
            drawn = f"{count} pen stroke{'' if count == 1 else 's'}. " if count else ""
            self.status.setText(f"{drawn}Draw a stroke by hand, or tap for a dot. Turn Width to make the strokes thicker or thinner.")
        elif drawing.has_fixes:
            self.status.setText(self.status.text() + " Turning Smoothness again replaces your fixes to the freehand shapes.")

    def accept(self):
        # The base editor saves the outline as a plain Glyph, then the freehand drawing is put with it so it can be refitted later.
        super().accept()
        glyph = self.project.glyphs.get(self.grapheme)
        drawing = self.freehand_drawing.glyph_drawing()
        if glyph is not None and drawing is not None:
            self.project.glyphs.set_outline(self.grapheme, glyph.outline, drawing, self.freehand_drawing.fitted_count)

__all__ = ["FreehandCanvas", "FreehandGlyphDrawing", "FreehandGlyphEditor"]
