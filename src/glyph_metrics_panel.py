# glyph_metrics_panel.py
#
# The Glyph editor's side panel for spacing: the Glyph's width and side bearings, the Script's guide lines,
# and a preview of the Script's Glyphs set next to each other. paint_guides draws the guide lines and the
# metric lines on the editor's canvas.
#
# Changes are kept here until the editor saves, so Cancel throws them away like it does the drawing.

from typing import TYPE_CHECKING

from PyQt6.QtCore import QPointF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QFormLayout, QSpinBox, QVBoxLayout, QWidget

from glyph_run import GlyphRunView
from glyphs import DEFAULT_ADVANCE_WIDTH, MAX_COORDINATE, MIN_COORDINATE, Outline, side_bearings, with_side_bearings
from guide_lines import MAX_HEIGHT, MIN_HEIGHT, GuideLines
from theme import theme
from widgets import label
from wordweaver_project import Project
from writing import Grapheme

if TYPE_CHECKING:
    from glyph_editor import GlyphCanvas

# The guide heights you can change, by GuideLines field, with their labels. The baseline is always 0.
GUIDE_FIELDS = (("ascender", "Ascender"), ("cap_height", "Cap height"), ("x_height", "x-height"), ("descender", "Descender"))

def _spin_box(low: int, high: int, tooltip: str, parent: QWidget) -> QSpinBox:
    box = QSpinBox(parent)
    box.setRange(low, high)
    box.setSingleStep(10)
    box.setSuffix(" units")
    box.setToolTip(tooltip)
    # Only change things once the number is typed in, not at every key.
    box.setKeyboardTracking(False)
    return box

class GlyphMetricsPanel(QWidget):
    """The width, side bearings, and guide lines of the Glyph being drawn, with a preview of the Script's Glyphs."""

    # Sent when the width, side bearings, or guide lines change.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, project: Project, grapheme: Grapheme, canvas: "GlyphCanvas", parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.project = project
        self.grapheme = grapheme
        self.canvas = canvas
        self.script = project.scripts.get(grapheme.script_id)
        glyph = project.glyphs.get(grapheme)
        self.advance_width = glyph.advance_width if glyph is not None else DEFAULT_ADVANCE_WIDTH
        self.guide_lines = self.script.guide_lines if self.script is not None else GuideLines()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, the Glyph's own spacing.
        layout.addWidget(label("SPACING", "section", self))
        spacing = QFormLayout()
        self.width_input = _spin_box(0, MAX_COORDINATE, "How far along the next Glyph starts", self)
        self.left_input = _spin_box(MIN_COORDINATE, MAX_COORDINATE, "The gap before the shape. Changing it moves the shape.", self)
        self.right_input = _spin_box(MIN_COORDINATE, MAX_COORDINATE, "The gap after the shape. Changing it changes the width.", self)
        self.width_input.valueChanged.connect(self._on_width)
        self.left_input.valueChanged.connect(lambda value: self._on_bearing(left=value))
        self.right_input.valueChanged.connect(lambda value: self._on_bearing(right=value))
        spacing.addRow("Glyph width", self.width_input)
        spacing.addRow("Left side", self.left_input)
        spacing.addRow("Right side", self.right_input)
        layout.addLayout(spacing)

        # Then the guide lines, which every Glyph in the Script shares.
        layout.addWidget(label("GUIDE LINES", "section", self))
        script_name = self.script.name if self.script is not None else "the Script"
        note = label(f"Shared by every Glyph in {script_name}. The baseline is at 0.", "muted", self)
        note.setWordWrap(True)
        layout.addWidget(note)
        guides = QFormLayout()
        self.guide_inputs: dict[str, QSpinBox] = {}
        for field, name in GUIDE_FIELDS:
            low, high = MIN_HEIGHT, MAX_HEIGHT
            if field == "ascender":
                low = 0
            elif field == "descender":
                high = 0
            box = _spin_box(low, high, f"How high the {name.lower()} line is above the baseline", self)
            box.valueChanged.connect(lambda value, field=field: self._on_guide(field, value))
            guides.addRow(name, box)
            self.guide_inputs[field] = box
        layout.addLayout(guides)

        # Finally, the Script's Glyphs next to each other, with this one as it's being drawn.
        layout.addWidget(label("PREVIEW", "section", self))
        self.preview = GlyphRunView(32, self)
        layout.addWidget(self.preview)
        layout.addStretch()
        self.setMinimumWidth(220)
        self._show_on_canvas()
        self.refresh()

    def outline(self) -> Outline:
        return self.canvas.drawing.outline()

    def side_bearings(self) -> tuple[int, int]:
        """The (left, right) side bearings of what's drawn so far."""
        return side_bearings(self.outline(), self.advance_width)

    def refresh(self):
        """Show the numbers for the drawing as it is now. Call it after the drawing changes."""
        left, right = self.side_bearings()
        boxes = [self.width_input, self.left_input, self.right_input, *self.guide_inputs.values()]
        for box in boxes:
            box.blockSignals(True)
        self.width_input.setValue(self.advance_width)
        self.left_input.setValue(left)
        self.right_input.setValue(right)
        for field, box in self.guide_inputs.items():
            box.setValue(getattr(self.guide_lines, field))
        for box in boxes:
            box.blockSignals(False)
        # Without a shape, there's nothing for the left side bearing to move.
        self.left_input.setEnabled(not self.outline().is_empty)
        self._fill_preview()

    def _fill_preview(self):
        if self.script is None:
            return
        glyphs = []
        for grapheme in self.script:
            if grapheme is self.grapheme:
                glyphs.append((self.outline(), self.advance_width))
            else:
                glyph = self.project.glyphs.get(grapheme)
                if glyph is not None:
                    glyphs.append((glyph.outline, glyph.advance_width))
        self.preview.set_glyphs(glyphs, self.script.direction, self.guide_lines)

    def _on_width(self, value: int):
        self.advance_width = value
        self._changed()

    def _on_bearing(self, left: int | None = None, right: int | None = None):
        drawing = self.canvas.drawing
        # Moving the shape needs it closed first, like switching tools does.
        drawing.finish()
        from freehand_editor import FreehandGlyphDrawing
        before = drawing.outline()
        try:
            outline, width = with_side_bearings(before, self.advance_width, left, right)
            if isinstance(drawing, FreehandGlyphDrawing):
                # The raw freehand shapes move with the contours, so turning Smoothness refits them where they are now.
                drawing.shift_freehand(side_bearings(outline, width)[0] - side_bearings(before, self.advance_width)[0], 0)
        except ValueError:
            # It would go off the em grid or make the width less than 0, so put the numbers back.
            self.refresh()
            return
        self.advance_width = width
        drawing.contours = list(outline.contours)
        self._changed()

    def _on_guide(self, field: str, value: int):
        try:
            self.guide_lines = self.guide_lines.changed(**{field: value})
        except ValueError:
            self.refresh()
            return
        self._changed()

    def show_metrics(self, advance_width: int, guide_lines: GuideLines):
        """Show this width and these guide lines, like after an undo, without sending changed."""
        self.advance_width, self.guide_lines = advance_width, guide_lines
        self._show_on_canvas()
        self.refresh()

    def _changed(self):
        self._show_on_canvas()
        self.refresh()
        self.changed.emit()

    def _show_on_canvas(self):
        self.canvas.advance_width = self.advance_width
        self.canvas.guide_lines = self.guide_lines
        self.canvas.update()

    def save(self):
        """Put the width and guide lines into the Project. Call it after the outline is saved."""
        if self.project.glyphs.get(self.grapheme) is not None:
            self.project.glyphs.set_advance_width(self.grapheme, self.advance_width)
        if self.script is not None:
            self.script.guide_lines = self.guide_lines

def paint_guides(canvas: "GlyphCanvas", painter: QPainter):
    """Draw the grid, the Script's guide lines, and the Glyph's metric lines on the canvas, under the outline."""
    colors = theme.colors
    guides, width, margin = canvas.guide_lines, canvas.advance_width, canvas.MARGIN
    left, right = -margin, max(width, 0) + margin
    bottom, top = guides.bottom - margin, guides.top + margin

    # First, a light grid every 100 units.
    painter.setPen(QPen(QColor(colors["border"]), 1))
    for x in range(left // 100 * 100 + 100, right, 100):
        painter.drawLine(canvas.to_widget(x, bottom), canvas.to_widget(x, top))
    for y in range(bottom // 100 * 100 + 100, top, 100):
        painter.drawLine(canvas.to_widget(left, y), canvas.to_widget(right, y))

    # Then the guide lines across, with their names. The baseline is solid, and the others are dashed.
    font = painter.font()
    font.setPointSizeF(max(font.pointSizeF() * 0.85, 7))
    painter.setFont(font)
    for name, height in guides.lines():
        style = Qt.PenStyle.SolidLine if name == "Baseline" else Qt.PenStyle.DashLine
        painter.setPen(QPen(QColor(colors["muted"]), 1.5 if name == "Baseline" else 1, style))
        painter.drawLine(canvas.to_widget(left, height), canvas.to_widget(right, height))
        painter.setPen(QColor(colors["muted"]))
        painter.drawText(canvas.to_widget(left, height) + QPointF(4, -3), name)

    # Then the metric lines: where the Glyph starts and where the next one starts, from the descender to the ascender.
    painter.setPen(QPen(QColor(colors["accent"]), 1.5))
    for x in (0, width):
        painter.drawLine(canvas.to_widget(x, bottom), canvas.to_widget(x, top))
    # And the edges of the shape, so the side bearings show as the gaps between them and the metric lines.
    bounds = canvas.drawing.outline().ink_bounds()
    if bounds is not None:
        painter.setPen(QPen(QColor(colors["accent"]), 1, Qt.PenStyle.DotLine))
        for x in (bounds[0], bounds[2]):
            painter.drawLine(canvas.to_widget(x, guides.bottom), canvas.to_widget(x, guides.top))
        lsb, rsb = side_bearings(canvas.drawing.outline(), width)
        painter.setPen(QColor(colors["accent"]))
        y = bottom + margin / 3
        painter.drawText(canvas.to_widget(min(0, bounds[0]), y) + QPointF(4, 0), str(lsb))
        painter.drawText(canvas.to_widget(max(width, bounds[2]), y) + QPointF(4, 0), str(rsb))
    painter.setPen(QColor(colors["accent"]))
    painter.drawText(canvas.to_widget(width, top) + QPointF(4, 14), f"Width {width}")

__all__ = ["GUIDE_FIELDS", "GlyphMetricsPanel", "paint_guides"]
