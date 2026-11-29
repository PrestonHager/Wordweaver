# glyph_editor.py
#
# The Glyph editor: draw a Grapheme's Glyph with Bézier tools.
# GlyphDrawing holds the outline being edited and knows the editing moves, without any Qt, so it's easy to test.
# GlyphCanvas draws it and turns the mouse into those moves, and GlyphEditor is the dialog around them.

from enum import Enum

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QKeyEvent, QKeySequence, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen, QPixmap, QShortcut
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from glyphs import ASCENDER, DEFAULT_ADVANCE_WIDTH, EM, MAX_COORDINATE, MIN_COORDINATE, Contour, Outline, Point, PointKind, Segment, SegmentKind
from guide_lines import DEFAULT_GUIDE_LINES
from theme import theme
from undo_history import UndoControls
from widgets import Button, label
from wordweaver_project import Project
from writing import Grapheme

# A point in the drawing: which closed contour, and which point in it.
PointRef = tuple[int, int]
# Everything a GlyphDrawing has drawn, as frozen values, so it can be compared and put back for undo (see GlyphDrawing.snapshot).
DrawingSnapshot = tuple

class Tool(Enum):
    """What the mouse does on the canvas."""
    # Click to add a corner point, or click and drag to add a smooth point with handles. Click the first point to close the contour.
    PEN = "pen"
    # Drag points and handles to move them.
    SELECT = "select"
    # Draw a closed shape by hand, which is fitted to curves (see freehand_editor.py).
    FREEHAND = "freehand"
    # Draw a pen stroke with a width, which is fitted and swept into an outline (see freehand_editor.py).
    STROKE = "stroke"

def _clamp(value: float) -> int:
    return max(MIN_COORDINATE, min(MAX_COORDINATE, round(value)))

def _toward(start: Point, end: Point, fraction: float, kind: PointKind) -> Point:
    # A point part way from start to end.
    return Point(_clamp(start.x + (end.x - start.x) * fraction), _clamp(start.y + (end.y - start.y) * fraction), kind)

def _segment_points(start: Point, controls: list[Point] | tuple[Point, ...]) -> list[Point]:
    return [start, *controls]

def _rebuild(segments: list[tuple[Point, list[Point]]]) -> Contour:
    # Each segment is its start point and its controls. It ends where the next one starts.
    return Contour(tuple(point for start, controls in segments for point in _segment_points(start, controls)))

def _split(contour: Contour) -> list[tuple[Point, list[Point]]]:
    return [(segment.start, list(segment.controls)) for segment in contour.segments()]

def _controls_for(kind: SegmentKind, segment: Segment) -> list[Point]:
    # Change a segment's kind while keeping its shape as close as it can.
    start, end, controls = segment.start, segment.end, segment.controls
    if kind is SegmentKind.LINE:
        return []
    if kind is SegmentKind.QUADRATIC:
        if segment.kind is SegmentKind.CUBIC:
            # The usual best single control for a cubic: (3 (c1 + c2) - (start + end)) / 4.
            c1, c2 = controls
            return [Point(_clamp((3 * (c1.x + c2.x) - start.x - end.x) / 4), _clamp((3 * (c1.y + c2.y) - start.y - end.y) / 4), PointKind.QUADRATIC)]
        middle = controls[0] if controls else _toward(start, end, 0.5, PointKind.QUADRATIC)
        return [Point(middle.x, middle.y, PointKind.QUADRATIC)]
    if segment.kind is SegmentKind.QUADRATIC:
        # A quadratic is a cubic with its handles two thirds of the way to the control, so it keeps the same curve.
        return [_toward(start, controls[0], 2 / 3, PointKind.CUBIC), _toward(end, controls[0], 2 / 3, PointKind.CUBIC)]
    if segment.kind is SegmentKind.CUBIC:
        return list(controls)
    return [_toward(start, end, 1 / 3, PointKind.CUBIC), _toward(start, end, 2 / 3, PointKind.CUBIC)]

class GlyphDrawing:
    """The outline being drawn in the Glyph editor, and the moves you can make on it.

    It has the closed contours, plus one open contour while the pen is still drawing it.
    Each closed contour starts at an on-curve point. Points are picked by (contour, index), see PointRef.
    """

    def __init__(self, outline: Outline | None = None):
        # Start each contour at an on-curve point, so a segment's start comes before its controls.
        self.contours: list[Contour] = [_rebuild(_split(contour)) for contour in (outline.contours if outline is not None else ())]
        # The contour the pen is drawing, which isn't closed yet.
        self.open: list[Point] = []
        # The handles a smooth point gets from dragging the pen: the one out of the last open point,
        # and the one into the open contour's first point, which the closing segment uses.
        self._out_handle: Point | None = None
        self._first_in_handle: Point | None = None
        self.selected: PointRef | None = None

    def outline(self) -> Outline:
        """The closed contours as an Outline. A contour that's still open isn't in it, see finish."""
        return Outline(tuple(self.contours))

    @property
    def is_drawing(self) -> bool:
        """Whether the pen is partway through a contour."""
        return bool(self.open)

    def point(self, ref: PointRef) -> Point:
        contour, index = ref
        return self.contours[contour].points[index]

    # Drawing with the pen.

    def add_point(self, x: int, y: int):
        """Add a corner point to the open contour, starting one if there isn't one.

        If the last point is smooth, the new segment curves out along its handle.
        """
        new = Point(_clamp(x), _clamp(y))
        if self.open and self._out_handle is not None:
            last = self.open[-1]
            # The new point doesn't have a handle yet, so its side of the curve starts a third of the way along.
            self.open += [self._out_handle, _toward(new, last, 1 / 3, PointKind.CUBIC)]
        elif not self.open:
            self._first_in_handle = None
        self.open.append(new)
        self._out_handle = None
        self.selected = None

    def pull_handle(self, x: int, y: int):
        """Make the open contour's last point smooth, with its out handle at (x, y) and its in handle mirrored opposite.

        This is what dragging the pen does after adding a point.
        """
        if not self.open:
            return
        anchor = self.open[-1]
        out_handle = Point(_clamp(x), _clamp(y), PointKind.CUBIC)
        in_handle = Point(_clamp(2 * anchor.x - x), _clamp(2 * anchor.y - y), PointKind.CUBIC)
        self._out_handle = out_handle
        if len(self.open) == 1:
            self._first_in_handle = in_handle
            return
        # The segment into the point becomes a cubic that comes in along the in handle.
        start = max(i for i, point in enumerate(self.open[:-1]) if point.is_on_curve)
        controls = self.open[start + 1:-1]
        first = controls[0] if len(controls) == 2 else _toward(self.open[start], anchor, 1 / 3, PointKind.CUBIC)
        self.open[start + 1:-1] = [first, in_handle]

    def can_close(self) -> bool:
        return len(self.open) >= 2

    def close(self):
        """Close the open contour, joining its last point back to its first.

        :raises ValueError: If the open contour has fewer than two points.
        """
        if not self.can_close():
            raise ValueError("A contour needs at least two points")
        first, last = self.open[0], self.open[-1]
        closing = []
        if self._out_handle is not None or self._first_in_handle is not None:
            closing = [self._out_handle or _toward(last, first, 1 / 3, PointKind.CUBIC),
                       self._first_in_handle or _toward(first, last, 1 / 3, PointKind.CUBIC)]
        self.contours.append(Contour(tuple(self.open + closing)))
        self._drop_open()

    def finish(self):
        """Close the open contour if it can be closed, or else drop it. Do this before taking the outline."""
        if self.can_close():
            self.close()
        else:
            self._drop_open()

    def _drop_open(self):
        self.open = []
        self._out_handle = None
        self._first_in_handle = None

    # Editing closed contours.

    def move_point(self, ref: PointRef, x: int, y: int):
        """Move a point. Moving an on-curve point brings its cubic handles along, so the curve keeps its shape."""
        contour_index, index = ref
        points = list(self.contours[contour_index].points)
        point = points[index]
        x, y = _clamp(x), _clamp(y)
        dx, dy = x - point.x, y - point.y
        points[index] = point.moved(x, y)
        if point.is_on_curve:
            for neighbor in {(index - 1) % len(points), (index + 1) % len(points)} - {index}:
                if points[neighbor].kind is PointKind.CUBIC:
                    points[neighbor] = points[neighbor].moved(_clamp(points[neighbor].x + dx), _clamp(points[neighbor].y + dy))
        self.contours[contour_index] = Contour(tuple(points))

    def segment_of(self, ref: PointRef) -> int:
        """Which segment of its contour a point starts or is a control of."""
        contour_index, index = ref
        starts = [i for i, point in enumerate(self.contours[contour_index].points) if point.is_on_curve]
        return max(n for n, start in enumerate(starts) if start <= index)

    def set_segment_kind(self, ref: PointRef, kind: SegmentKind):
        """Make the segment a point starts (or is a control of) a straight line, a quadratic curve, or a cubic curve.

        The segment's start point is picked afterwards.
        """
        contour_index = ref[0]
        number = self.segment_of(ref)
        contour = self.contours[contour_index]
        segments = _split(contour)
        segments[number] = (segments[number][0], _controls_for(kind, contour.segments()[number]))
        self.contours[contour_index] = _rebuild(segments)
        self.selected = (contour_index, self._start_index(contour_index, number))

    def remove_point(self, ref: PointRef):
        """Remove a point.

        Removing an on-curve point joins its neighbors, and removing the last two on-curve points removes the contour.
        Removing a cubic handle makes its segment quadratic around the other handle, and removing a quadratic control makes it straight.
        """
        contour_index, index = ref
        contour = self.contours[contour_index]
        segments = _split(contour)
        number = self.segment_of(ref)
        point = self.point(ref)
        self.selected = None
        if point.is_on_curve:
            if len(segments) <= 2:
                del self.contours[contour_index]
                return
            # The segment before this point and the one after it become one, keeping the handles at the far ends.
            before_start, before_controls = segments[number - 1]
            after_controls = segments[number][1]
            end = segments[(number + 1) % len(segments)][0]
            if before_controls or after_controls:
                first = before_controls[0] if len(before_controls) == 2 else _toward(before_start, end, 1 / 3, PointKind.CUBIC)
                last = after_controls[-1] if len(after_controls) == 2 else _toward(end, before_start, 1 / 3, PointKind.CUBIC)
                merged = [first, last]
            else:
                merged = []
            segments[number - 1] = (before_start, merged)
            del segments[number]
        else:
            start, controls = segments[number]
            remaining = [c for c in controls if c is not point] if point.kind is PointKind.CUBIC else []
            segments[number] = (start, [Point(c.x, c.y, PointKind.QUADRATIC) for c in remaining])
        self.contours[contour_index] = _rebuild(segments)

    def clear(self):
        """Remove everything, so the Glyph is blank."""
        self.contours = []
        self._drop_open()
        self.selected = None

    def hit(self, x: float, y: float, reach: float) -> PointRef | None:
        """The closed contours' point nearest (x, y), if one is within `reach` em units. On-curve points win ties."""
        best: tuple[float, int, PointRef] | None = None
        for contour_index, contour in enumerate(self.contours):
            for index, point in enumerate(contour.points):
                distance = ((point.x - x) ** 2 + (point.y - y) ** 2) ** 0.5
                if distance <= reach:
                    key = (distance, 0 if point.is_on_curve else 1, (contour_index, index))
                    if best is None or key[:2] < best[:2]:
                        best = key
        return best[2] if best is not None else None

    def hits_start(self, x: float, y: float, reach: float) -> bool:
        """Whether (x, y) is on the open contour's first point, so a pen click there closes it."""
        if not self.can_close():
            return False
        first = self.open[0]
        return ((first.x - x) ** 2 + (first.y - y) ** 2) ** 0.5 <= reach

    # Undo and redo.

    def snapshot(self) -> DrawingSnapshot:
        """What's drawn, as frozen values, to put back with restore. What's picked isn't in it, since picking isn't a change."""
        return (tuple(self.contours), tuple(self.open), self._out_handle, self._first_in_handle)

    def restore(self, snapshot: DrawingSnapshot):
        """Put back what was drawn when the snapshot was taken. The picked point stays picked if it's still there."""
        contours, open_points, self._out_handle, self._first_in_handle = snapshot
        self.contours, self.open = list(contours), list(open_points)
        selected = self.selected
        if selected is not None and not (selected[0] < len(self.contours) and selected[1] < len(self.contours[selected[0]].points)):
            self.selected = None

    def _start_index(self, contour_index: int, number: int) -> int:
        return [i for i, point in enumerate(self.contours[contour_index].points) if point.is_on_curve][number]

def contour_path(contour: Contour) -> QPainterPath:
    """A closed contour as a Qt path, in em units with y up."""
    path = QPainterPath()
    segments = contour.segments()
    path.moveTo(segments[0].start.x, segments[0].start.y)
    for segment in segments:
        _add_segment(path, segment.controls, segment.end)
    path.closeSubpath()
    return path

def _add_segment(path: QPainterPath, controls: tuple[Point, ...] | list[Point], end: Point):
    if len(controls) == 2:
        path.cubicTo(controls[0].x, controls[0].y, controls[1].x, controls[1].y, end.x, end.y)
    elif len(controls) == 1:
        path.quadTo(controls[0].x, controls[0].y, end.x, end.y)
    else:
        path.lineTo(end.x, end.y)

def outline_path(outline: Outline) -> QPainterPath:
    """An outline as a Qt path, in em units with y up. Overlaps fill by the even-odd rule, so inner contours make holes."""
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)
    for contour in outline.contours:
        path.addPath(contour_path(contour))
    return path

def glyph_pixmap(outline: Outline, size: int, color: str | None = None, ratio: float = 2.0) -> QPixmap:
    """Draw an outline into a square image, `size` pixels across, with the em square filling it.

    :param color: A theme token or a hex color. It's the theme's text color by default.
    """
    image = QPixmap(round(size * ratio), round(size * ratio))
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(ratio, ratio)
    # The em square, from the descender to the ascender, fills the image, with y flipped to point down.
    scale = size / EM
    painter.translate((size - DEFAULT_ADVANCE_WIDTH * scale) / 2, ASCENDER * scale)
    painter.scale(scale, -scale)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(theme.colors.get(color or "text", color or "text")))
    painter.drawPath(outline_path(outline))
    painter.end()
    image.setDevicePixelRatio(ratio)
    return image

class GlyphCanvas(QWidget):
    """Where the Glyph is drawn: the em square with its baseline, the outline, and its points and handles."""

    # Sent after every change to the drawing.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    # How much room there is around the em square, in em units.
    MARGIN = 150
    # How close, in pixels, the mouse has to be to grab a point.
    REACH = 8
    # How far, in pixels, the pen has to be dragged before it pulls out handles.
    DRAG_START = 4

    def __init__(self, drawing: GlyphDrawing, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.drawing = drawing
        self.tool = Tool.PEN
        # The Script's guide lines and the Glyph's width, which the editor's metrics panel keeps up to date.
        self.guide_lines = DEFAULT_GUIDE_LINES
        self.advance_width = DEFAULT_ADVANCE_WIDTH
        self._dragging: str | None = None
        self._press: QPointF | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(False)
        self.setMinimumSize(320, 320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.changed.connect(self.update)

    def sizeHint(self) -> QSize:
        return QSize(520, 520)

    @property
    def is_dragging(self) -> bool:
        """Whether the mouse is partway through a drag. The drag is recorded for undo when it lets go, as one step."""
        return self._dragging is not None

    def set_tool(self, tool: Tool):
        # Picking another tool finishes the contour the pen was drawing.
        if tool is not Tool.PEN and self.drawing.is_drawing:
            self.drawing.finish()
            self.changed.emit()
        self.tool = tool
        self.setCursor(Qt.CursorShape.CrossCursor if tool is Tool.PEN else Qt.CursorShape.ArrowCursor)
        self.update()

    # Turning em units into pixels and back.

    def _view(self) -> tuple[float, float, float]:
        # The scale, and where em (0, 0) lands on the widget.
        left, right = -self.MARGIN, max(self.advance_width, 0) + self.MARGIN
        bottom, top = self.guide_lines.bottom - self.MARGIN, self.guide_lines.top + self.MARGIN
        scale = min(self.width() / (right - left), self.height() / (top - bottom))
        x0 = (self.width() - (right - left) * scale) / 2 - left * scale
        y0 = (self.height() - (top - bottom) * scale) / 2 + top * scale
        return scale, x0, y0

    def to_widget(self, x: float, y: float) -> QPointF:
        scale, x0, y0 = self._view()
        return QPointF(x0 + x * scale, y0 - y * scale)

    def to_em(self, position: QPointF) -> tuple[int, int]:
        scale, x0, y0 = self._view()
        return round((position.x() - x0) / scale), round((y0 - position.y()) / scale)

    def _reach(self) -> float:
        return self.REACH / self._view()[0]

    # The mouse and keys.

    def mousePressEvent(self, a0: QMouseEvent | None):
        if a0 is None or a0.button() != Qt.MouseButton.LeftButton:
            return
        x, y = self.to_em(a0.position())
        self._press = a0.position()
        if self.tool is Tool.PEN:
            if self.drawing.hits_start(x, y, self._reach()):
                self.drawing.close()
                self._dragging = None
            else:
                self.drawing.add_point(x, y)
                self._dragging = "handle"
        else:
            self.drawing.selected = self.drawing.hit(x, y, self._reach())
            self._dragging = "point" if self.drawing.selected is not None else None
        self.setFocus()
        self.update()
        self.changed.emit()

    def mouseMoveEvent(self, a0: QMouseEvent | None):
        if a0 is None or self._dragging is None or self._press is None:
            return
        x, y = self.to_em(a0.position())
        if self._dragging == "handle":
            moved = a0.position() - self._press
            if abs(moved.x()) + abs(moved.y()) >= self.DRAG_START:
                self.drawing.pull_handle(x, y)
        elif self.drawing.selected is not None:
            self.drawing.move_point(self.drawing.selected, x, y)
        self.update()
        self.changed.emit()

    def mouseReleaseEvent(self, a0: QMouseEvent | None):
        dragged = self._dragging is not None
        self._dragging = None
        self._press = None
        if dragged:
            # The drag is over, so it's one step to undo.
            self.changed.emit()

    def keyPressEvent(self, a0: QKeyEvent | None):
        if a0 is None:
            return
        if a0.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.drawing.selected is not None:
            self.drawing.remove_point(self.drawing.selected)
        elif a0.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.drawing.is_drawing:
            # Finish the contour instead of closing the dialog.
            self.drawing.finish()
        else:
            super().keyPressEvent(a0)
            return
        self.update()
        self.changed.emit()

    # Drawing.

    def paintEvent(self, a0: QPaintEvent | None):
        colors = theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(colors["surface"]))
        scale, x0, y0 = self._view()

        # First, the grid, the guide lines, and the metric lines.
        # Imported here, since the metrics panel's preview needs outline_path from this module.
        from glyph_metrics_panel import paint_guides
        paint_guides(self, painter)

        # Then the outline, filled the way it'll show, in em units.
        painter.save()
        painter.translate(x0, y0)
        painter.scale(scale, -scale)
        fill = QColor(colors["text"])
        fill.setAlphaF(0.18)
        painter.setBrush(fill)
        painter.setPen(QPen(QColor(colors["text"]), 1.5 / scale))
        painter.drawPath(outline_path(self.drawing.outline()))
        # The open contour is just a line so far.
        if self.drawing.open:
            path = QPainterPath()
            points = self.drawing.open
            path.moveTo(points[0].x, points[0].y)
            controls: list[Point] = []
            for point in points[1:]:
                if point.is_on_curve:
                    _add_segment(path, controls, point)
                    controls = []
                else:
                    controls.append(point)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(colors["accent"]), 1.5 / scale))
            painter.drawPath(path)
        painter.restore()

        # Finally, the handles and the points on top.
        for contour_index, contour in enumerate(self.drawing.contours):
            self._draw_points(painter, list(contour.points), True, contour_index)
        if self.drawing.open:
            self._draw_points(painter, self.drawing.open, False, None)
            if self.drawing._out_handle is not None:
                self._draw_handle(painter, self.drawing.open[-1], self.drawing._out_handle, False)
            if self.drawing._first_in_handle is not None:
                self._draw_handle(painter, self.drawing.open[0], self.drawing._first_in_handle, False)
        painter.end()

    def _draw_points(self, painter: QPainter, points: list[Point], closed: bool, contour_index: int | None):
        count = len(points)
        # The lines from each control point to the on-curve points it belongs to.
        for index, point in enumerate(points):
            if point.is_on_curve:
                continue
            neighbors = [(index - 1) % count, (index + 1) % count] if closed else [i for i in (index - 1, index + 1) if 0 <= i < count]
            for neighbor in neighbors:
                if points[neighbor].is_on_curve:
                    self._draw_handle(painter, points[neighbor], point, False)
        for index, point in enumerate(points):
            selected = contour_index is not None and self.drawing.selected == (contour_index, index)
            self._draw_point(painter, point, selected)

    def _draw_handle(self, painter: QPainter, anchor: Point, handle: Point, selected: bool):
        painter.setPen(QPen(QColor(theme.color("muted")), 1))
        painter.drawLine(self.to_widget(anchor.x, anchor.y), self.to_widget(handle.x, handle.y))
        if handle not in self.drawing.open and not any(handle in c.points for c in self.drawing.contours):
            self._draw_point(painter, handle, selected)

    def _draw_point(self, painter: QPainter, point: Point, selected: bool):
        colors = theme.colors
        center = self.to_widget(point.x, point.y)
        painter.setPen(QPen(QColor(colors["accent"] if selected else colors["text"]), 1.5))
        painter.setBrush(QColor(colors["accent"] if selected else colors["surface"]))
        # On-curve points are squares, cubic handles are circles, and quadratic controls are diamonds.
        if point.is_on_curve:
            painter.drawRect(QRectF(center.x() - 4, center.y() - 4, 8, 8))
        elif point.kind is PointKind.CUBIC:
            painter.drawEllipse(center, 3.5, 3.5)
        else:
            path = QPainterPath()
            path.moveTo(center.x(), center.y() - 5)
            path.lineTo(center.x() + 5, center.y())
            path.lineTo(center.x(), center.y() + 5)
            path.lineTo(center.x() - 5, center.y())
            path.closeSubpath()
            painter.drawPath(path)

class GlyphEditor(QDialog):
    """Draw a Grapheme's Glyph with Bézier tools, then save it to the Project's Glyphs."""

    def __init__(self, project: Project, grapheme: Grapheme, parent: QWidget | None = None):
        super().__init__(parent)
        self.project = project
        self.grapheme = grapheme
        self.setWindowTitle(f"Glyph for {grapheme.name}")
        self.drawing = self._new_drawing()
        outer = QVBoxLayout(self)

        # First, the tools: the pen and the pointer, then what to make the picked segment.
        tools = QHBoxLayout()
        self.pen_button = Button("Pen", "pen-tool", "tool", "Click to add corner points, or click and drag for a smooth point. "
                                 "Click the first point to close the shape.", self)
        self.select_button = Button("Select", "mouse-pointer-2", "tool", "Drag points and handles to move them", self)
        for button, tool in ((self.pen_button, Tool.PEN), (self.select_button, Tool.SELECT)):
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, tool=tool: self.set_tool(tool))
            tools.addWidget(button)
        tools.addSpacing(12)
        self.line_button = Button("Line", "minus", tooltip="Make the picked segment a straight line", parent=self)
        self.quadratic_button = Button("Quadratic", "spline", tooltip="Make the picked segment a quadratic curve, with one control point", parent=self)
        self.cubic_button = Button("Cubic", "spline-pointer", tooltip="Make the picked segment a cubic curve, with two handles", parent=self)
        for button, kind in ((self.line_button, SegmentKind.LINE), (self.quadratic_button, SegmentKind.QUADRATIC), (self.cubic_button, SegmentKind.CUBIC)):
            button.clicked.connect(lambda _=False, kind=kind: self.set_segment_kind(kind))
            tools.addWidget(button)
        tools.addStretch()
        self.undo = UndoControls(self._snapshot, self._restore, self)
        self.undo.add_to(tools)
        tools.addSpacing(12)
        self.remove_point_button = Button(icon="trash-2", variant="danger", tooltip="Remove the picked point (Delete)", parent=self)
        self.remove_point_button.clicked.connect(self.remove_point)
        tools.addWidget(self.remove_point_button)
        self.clear_button = Button("Clear", "eraser", tooltip="Remove the whole drawing", parent=self)
        self.clear_button.clicked.connect(self.clear)
        tools.addWidget(self.clear_button)
        outer.addLayout(tools)
        self.tools = tools

        # Then the canvas, and what's picked on it, with the spacing and guide lines beside it.
        from glyph_metrics_panel import GlyphMetricsPanel
        self.canvas = self._new_canvas()
        self.canvas.changed.connect(self._update)
        self.metrics = GlyphMetricsPanel(project, grapheme, self.canvas, self)
        self.canvas.changed.connect(self.metrics.refresh)
        self.metrics.changed.connect(self._update)
        middle = QHBoxLayout()
        middle.addWidget(self.canvas, 1)
        middle.addWidget(self.metrics)
        outer.addLayout(middle, 1)
        self.status = label("", "muted", self)
        self.status.setWordWrap(True)
        outer.addWidget(self.status)

        # Finally, the buttons.
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.undo.take_keys_from_fields(self.metrics)
        # A Glyph with something in it opens on the pointer, so it's ready to fix up. A blank one opens on the pen.
        self.set_tool(Tool.SELECT if self.drawing.contours else Tool.PEN)

    def _new_drawing(self) -> GlyphDrawing:
        # What's edited. A subclass can edit more than the outline (see freehand_editor.py).
        return GlyphDrawing(self.project.glyphs.outline(self.grapheme))

    def _new_canvas(self) -> GlyphCanvas:
        return GlyphCanvas(self.drawing, self)

    def set_tool(self, tool: Tool):
        self.canvas.set_tool(tool)
        self.pen_button.setChecked(tool is Tool.PEN)
        self.select_button.setChecked(tool is Tool.SELECT)
        self._update()

    def set_segment_kind(self, kind: SegmentKind):
        if self.drawing.selected is None:
            return
        self.drawing.set_segment_kind(self.drawing.selected, kind)
        self.canvas.update()
        self._update()

    def remove_point(self):
        if self.drawing.selected is None:
            return
        self.drawing.remove_point(self.drawing.selected)
        self.canvas.update()
        self._update()

    def clear(self):
        self.drawing.clear()
        self.canvas.update()
        self._update()

    # Undo and redo.

    def _is_dragging(self) -> bool:
        # Whether something's partway through a drag, so the change isn't a step to undo yet.
        return self.canvas.is_dragging

    def _snapshot(self) -> tuple:
        # Everything Cancel would throw away: the drawing, and the spacing and guide lines.
        return (self.drawing.snapshot(), self.metrics.advance_width, self.metrics.guide_lines)

    def _restore(self, snapshot: object):
        assert isinstance(snapshot, tuple)
        drawing, advance_width, guide_lines = snapshot
        self.drawing.restore(drawing)
        self.metrics.show_metrics(advance_width, guide_lines)
        # Undoing back into a shape the pen was drawing carries on drawing it.
        if self.drawing.is_drawing:
            self.set_tool(Tool.PEN)
        self.canvas.update()
        self._update()

    def _update(self):
        # Every change comes through here, so it's recorded for undo.
        if not self._is_dragging():
            self.undo.record()
        drawing = self.drawing
        selected = drawing.selected
        for button in (self.line_button, self.quadratic_button, self.cubic_button, self.remove_point_button):
            button.setEnabled(selected is not None)
        self.clear_button.setEnabled(bool(drawing.contours or drawing.open))
        if drawing.is_drawing:
            self.status.setText("Click the first point to close the shape, or press Enter.")
        elif selected is not None:
            point = drawing.point(selected)
            segment = drawing.contours[selected[0]].segments()[drawing.segment_of(selected)]
            what = "On-curve point" if point.is_on_curve else "Control point"
            self.status.setText(f"{what} at {point.x}, {point.y}. Its segment is a {str(segment.kind).lower()}.")
        elif drawing.contours:
            count = len(drawing.contours)
            self.status.setText(f"{count} shape{'' if count == 1 else 's'}. Pick a point to move it or change its segment.")
        else:
            self.status.setText("Nothing drawn yet. Use the Pen to draw a closed shape on the em square.")

    def outline(self) -> Outline:
        """What the Glyph will be saved as, with any open contour closed."""
        self.drawing.finish()
        return self.drawing.outline()

    def accept(self):
        # Saving an empty drawing takes the Glyph away, so the Grapheme is shown from its code point again.
        outline = self.outline()
        if outline.is_empty:
            self.project.glyphs.remove(self.grapheme)
        else:
            self.project.glyphs.set_outline(self.grapheme, outline)
        self.metrics.save()
        super().accept()

    # Drawing Logograms in order, after seeding a logography (see logography_seed.py and entry_rules_card.py).

    def offer_next_undrawn(self, caption: str, has_next: bool):
        """Show what's being drawn, like the Entry's Gloss and Form, and a Next Undrawn button that saves and moves on.

        Clicking it, or pressing Ctrl+Enter, saves like Save does, and sets wants_next so the caller opens the next one.
        """
        self.wants_next = False
        self.drawing_for = label(caption, None, self)
        self.drawing_for.setWordWrap(True)
        layout = self.layout()
        if isinstance(layout, QVBoxLayout):
            layout.insertWidget(0, self.drawing_for)
        self.next_button = Button("Next Undrawn", "skip-forward", "primary", "Save this Glyph and draw the next Logogram that has none (Ctrl+Enter)", self)
        self.next_button.setEnabled(has_next)
        self.next_button.clicked.connect(self.save_and_next)
        self.buttons.addButton(self.next_button, QDialogButtonBox.ButtonRole.ActionRole)
        for keys in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.activated.connect(self.save_and_next)

    def save_and_next(self):
        if not self.next_button.isEnabled():
            return
        self.wants_next = True
        self.accept()

__all__ = ["GlyphCanvas", "GlyphDrawing", "GlyphEditor", "Tool", "glyph_pixmap", "outline_path"]
