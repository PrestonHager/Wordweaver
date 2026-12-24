# composed_glyph_editor.py
#
# The composed Glyph editor: see a composed Grapheme's Glyph built from its Components' Glyphs, and move and scale each
# Component in it, by dragging it on the canvas or with the numbers beside it.
# From here you can also draw an override by hand, or clear one so the Glyph follows its Components again.
#
# Changes are kept here until Save, so Cancel throws them away like the other Glyph editors do.

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QListWidget, QListWidgetItem, QSpinBox,
                             QVBoxLayout, QWidget)

from glyph_composition import Composition, PlacedComponent
from glyph_editor import GlyphCanvas, GlyphDrawing, outline_path
from glyphs import DEFAULT_ADVANCE_WIDTH, MAX_COORDINATE, Outline
from theme import theme
from undo_history import UndoControls
from widgets import Button, label
from wordweaver_project import Project
from writing import FULL_SCALE, MAX_OFFSET, MAX_SCALE, MIN_SCALE, Component, Grapheme

class ComposedCanvas(GlyphCanvas):
    """Shows a composed Glyph's parts on the em square, each one filled on its own, and lets you drag the picked one to move it."""

    # Sent with a Component's index when it's clicked, or None for empty space.
    picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with how far the picked Component was dragged, in em units, while it's being dragged.
    dragged = pyqtSignal(int, int)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        # The base canvas's drawing is only what's shown, so its guide lines and side bearings are drawn for it.
        super().__init__(GlyphDrawing(), parent)
        self.composition: Composition | None = None
        # A drawn override is shown instead of the parts, with the parts faint underneath.
        self.override: Outline | None = None
        self.picked_index: int | None = None
        self._drag_from: tuple[int, int] | None = None
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def show_composition(self, composition: Composition, override: Outline | None):
        self.composition = composition
        self.override = override
        self.drawing = GlyphDrawing(override if override is not None else composition.outline)
        self.update()

    def part_at(self, x: float, y: float) -> int | None:
        """The index of the Component drawn at an em point, the topmost one first. Missing ones are found by their spot."""
        if self.composition is None:
            return None
        for part in reversed(self.composition.parts):
            if part.outline is not None:
                bounds = part.outline.ink_bounds()
                if bounds is not None and bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                    return part.index
            elif part.cell is not None and part.cell.left <= x <= part.cell.right and part.cell.bottom <= y <= part.cell.top:
                return part.index
        return None

    def mousePressEvent(self, a0: QMouseEvent | None):
        if a0 is None or a0.button() != Qt.MouseButton.LeftButton:
            return
        x, y = self.to_em(a0.position())
        index = self.part_at(x, y)
        self.picked.emit(index)
        self._drag_from = (x, y) if index is not None and self.override is None else None

    def mouseMoveEvent(self, a0: QMouseEvent | None):
        if a0 is None or self._drag_from is None:
            return
        x, y = self.to_em(a0.position())
        dx, dy = x - self._drag_from[0], y - self._drag_from[1]
        if dx or dy:
            self._drag_from = (x, y)
            self.dragged.emit(dx, dy)

    @property
    def is_dragging(self) -> bool:
        return self._drag_from is not None

    def mouseReleaseEvent(self, a0: QMouseEvent | None):
        dragged = self._drag_from is not None
        self._drag_from = None
        if dragged:
            # The drag is over, so it's one step to undo.
            self.changed.emit()

    def keyPressEvent(self, a0: QKeyEvent | None):
        # The Bézier tools' keys don't do anything here.
        QWidget.keyPressEvent(self, a0)

    def paintEvent(self, a0: QPaintEvent | None):
        colors = theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(colors["surface"]))
        from glyph_metrics_panel import paint_guides
        paint_guides(self, painter)
        scale, x0, y0 = self._view()
        parts = self.composition.parts if self.composition is not None else ()

        painter.save()
        painter.translate(x0, y0)
        painter.scale(scale, -scale)
        # Each part is filled on its own, so parts that overlap add up instead of cutting holes in each other.
        for part in parts:
            if part.outline is None:
                continue
            picked = part.index == self.picked_index
            color = QColor(colors["accent" if picked and self.override is None else "text"])
            fill = QColor(color)
            fill.setAlphaF(0.08 if self.override is not None else (0.35 if picked else 0.22))
            painter.setBrush(fill)
            if self.override is None:
                painter.setPen(QPen(color, (1.5 if picked else 1) / scale))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPath(outline_path(part.outline))
        if self.override is not None:
            fill = QColor(colors["text"])
            fill.setAlphaF(0.22)
            painter.setBrush(fill)
            painter.setPen(QPen(QColor(colors["text"]), 1.5 / scale))
            painter.drawPath(outline_path(self.override))
        painter.restore()

        # A Component without a Glyph shows as a dashed box where it'll go, with its name.
        for part in parts:
            if part.outline is None and part.cell is not None:
                self._draw_cell(painter, part, colors["warning"], Qt.PenStyle.DashLine, part.grapheme.name)
        # And the picked Component's spot is outlined, so you can see where its placement puts it.
        picked = next((part for part in parts if part.index == self.picked_index), None)
        if picked is not None and picked.outline is not None and picked.cell is not None and self.override is None:
            self._draw_cell(painter, picked, colors["accent"], Qt.PenStyle.DotLine, None)
        painter.end()

    def _draw_cell(self, painter: QPainter, part: PlacedComponent, color: str, style: Qt.PenStyle, text: str | None):
        cell = part.cell
        assert cell is not None
        rect = QRectF(self.to_widget(cell.left, cell.top), self.to_widget(cell.right, cell.bottom)).adjusted(2, 2, -2, -2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(color), 1.5, style))
        painter.drawRect(rect)
        if text is not None:
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)

def _shown(grapheme: Grapheme) -> str:
    # A Grapheme as it's named here: by name if it's drawn, since its Glyph wins over its code point, otherwise as text too.
    # A Private Use character needs its Script's font, so it's left out.
    shown = grapheme.text is not None and not grapheme.has_glyph and not grapheme.is_private_use
    return f"{grapheme.text}  {grapheme.name}" if shown else grapheme.name

def _spin_box(low: int, high: int, suffix: str, tooltip: str, parent: QWidget) -> QSpinBox:
    box = QSpinBox(parent)
    box.setRange(low, high)
    box.setSingleStep(10)
    box.setSuffix(suffix)
    box.setToolTip(tooltip)
    box.setKeyboardTracking(False)
    return box

def _scale_box(tooltip: str, parent: QWidget) -> QDoubleSpinBox:
    box = QDoubleSpinBox(parent)
    box.setDecimals(1)
    box.setRange(MIN_SCALE * 100 / FULL_SCALE, MAX_SCALE * 100 / FULL_SCALE)
    box.setSingleStep(5)
    box.setSuffix(" %")
    box.setToolTip(tooltip)
    box.setKeyboardTracking(False)
    return box

class ComposedGlyphEditor(QDialog):
    """See a composed Grapheme's Glyph, move and scale its Components in it, and draw or clear an override."""

    # What exec() gives back when the user picks Draw by hand. The changes so far are saved first.
    DRAW_BY_HAND = 2

    def __init__(self, project: Project, grapheme: Grapheme, parent: QWidget | None = None):
        super().__init__(parent)
        self.project = project
        self.grapheme = grapheme
        self.script = project.scripts.get(grapheme.script_id)
        self.setWindowTitle(f"Composed Glyph for {grapheme.name}")
        glyphs = project.glyphs
        # What's being changed, kept until Save.
        self.components: list[Component] = grapheme.components
        glyph = glyphs.get(grapheme)
        self.advance_width = glyph.advance_width if glyph is not None else DEFAULT_ADVANCE_WIDTH
        self.override: Outline | None = glyph.outline if glyphs.has_override(grapheme) and glyph is not None else None
        outer = QVBoxLayout(self)

        # First, the toolbar, which only has Undo and Redo.
        tools = QHBoxLayout()
        tools.addStretch()
        self.undo = UndoControls(self._snapshot, self._restore, self)
        self.undo.add_to(tools)
        outer.addLayout(tools)

        middle = QHBoxLayout()
        self.canvas = ComposedCanvas(self)
        self.canvas.picked.connect(self.pick)
        self.canvas.dragged.connect(self.drag)
        self.canvas.changed.connect(self._record)
        middle.addWidget(self.canvas, 1)

        # Beside the canvas: the Components, then the picked one's move and scale, then the width.
        side = QVBoxLayout()
        side.addWidget(label("COMPONENTS", "section", self))
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMaximumHeight(140)
        self.list.currentRowChanged.connect(lambda row: self.pick(row if row >= 0 else None))
        side.addWidget(self.list)
        form = QFormLayout()
        self.x_input = _spin_box(-MAX_OFFSET - 1, MAX_OFFSET, " units", "How far it's moved right from where its placement puts it", self)
        self.y_input = _spin_box(-MAX_OFFSET - 1, MAX_OFFSET, " units", "How far it's moved up from where its placement puts it", self)
        self.width_scale = _scale_box("How wide it is, compared with the spot its placement gives it", self)
        self.height_scale = _scale_box("How tall it is, compared with the spot its placement gives it", self)
        self.x_input.valueChanged.connect(lambda _: self._on_adjust())
        self.y_input.valueChanged.connect(lambda _: self._on_adjust())
        self.width_scale.valueChanged.connect(lambda _: self._on_adjust())
        self.height_scale.valueChanged.connect(lambda _: self._on_adjust())
        form.addRow("Move right", self.x_input)
        form.addRow("Move up", self.y_input)
        form.addRow("Width", self.width_scale)
        form.addRow("Height", self.height_scale)
        side.addLayout(form)
        self.reset_button = Button("Reset", "rotate-ccw", tooltip="Put it back where its placement puts it, at its normal size", parent=self)
        self.reset_button.clicked.connect(self.reset)
        side.addWidget(self.reset_button)

        side.addWidget(label("SPACING", "section", self))
        spacing = QFormLayout()
        self.width_input = _spin_box(0, MAX_COORDINATE, " units", "How far along the next Glyph starts", self)
        self.width_input.valueChanged.connect(self._on_width)
        spacing.addRow("Glyph width", self.width_input)
        side.addLayout(spacing)

        side.addWidget(label("DRAWN BY HAND", "section", self))
        self.override_note = label("", "muted", self)
        self.override_note.setWordWrap(True)
        side.addWidget(self.override_note)
        row = QHBoxLayout()
        self.draw_button = Button("Draw by hand", "pen-tool", tooltip="Draw this Glyph yourself, starting from the composed one. "
                                  "It stops following its Components until you clear it.", parent=self)
        self.draw_button.clicked.connect(self.draw_by_hand)
        row.addWidget(self.draw_button)
        self.follow_button = Button("Follow Components", "component", tooltip="Throw the drawing away, "
                                    "so the Glyph is built from its Components again", parent=self)
        self.follow_button.clicked.connect(self.follow_components)
        row.addWidget(self.follow_button)
        side.addLayout(row)
        side.addStretch()
        panel = QWidget(self)
        panel.setLayout(side)
        panel.setMinimumWidth(240)
        middle.addWidget(panel)
        outer.addLayout(middle, 1)

        self.status = label("", "muted", self)
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)

        if self.script is not None:
            self.canvas.guide_lines = self.script.guide_lines
        self.undo.take_keys_from_fields(self)
        self._fill_list()
        self.pick(0 if self.components else None)

    # What's shown.

    def composition(self) -> Composition:
        """The composed Glyph with the changes made here so far."""
        return self.project.glyphs.composition(self.grapheme, self.components)

    def picked_index(self) -> int | None:
        return self.canvas.picked_index

    def _fill_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        parts = {part.index: part for part in self.composition().parts}
        for index, component in enumerate(self.components):
            part = parts.get(index)
            name = _shown(part.grapheme) if part is not None else "?"
            missing = "  (not drawn yet)" if part is None or part.is_missing else ""
            item = QListWidgetItem(f"{name}, {str(component.placement).lower()}{missing}")
            self.list.addItem(item)
        self.list.blockSignals(False)

    def _refresh(self):
        composition = self.composition()
        self.canvas.advance_width = self.advance_width
        self.canvas.show_composition(composition, self.override)
        index = self.picked_index()
        component = self.components[index] if index is not None else None
        boxes = (self.x_input, self.y_input, self.width_scale, self.height_scale, self.width_input)
        for box in boxes:
            box.blockSignals(True)
        if component is not None:
            self.x_input.setValue(component.offset[0])
            self.y_input.setValue(component.offset[1])
            self.width_scale.setValue(component.scale[0] * 100 / FULL_SCALE)
            self.height_scale.setValue(component.scale[1] * 100 / FULL_SCALE)
        self.width_input.setValue(self.advance_width)
        for box in boxes:
            box.blockSignals(False)
        # Moving Components doesn't change a drawn override, so they're only changed while it follows them.
        adjustable = component is not None and self.override is None
        for widget in (self.x_input, self.y_input, self.width_scale, self.height_scale):
            widget.setEnabled(adjustable)
        self.reset_button.setEnabled(adjustable and component is not None and component.is_adjusted)
        self.follow_button.setEnabled(self.override is not None)
        # Only a Glyph that shows has a width to set.
        self.width_input.setEnabled(composition.is_complete or self.override is not None)
        self.override_note.setText("This Glyph is drawn by hand, so it doesn't follow its Components. "
                                   "Follow Components to build it from them again." if self.override is not None else
                                   "Built from its Components' Glyphs, so it changes when they do.")
        missing = composition.missing
        if missing and self.override is None:
            names = ", ".join(_shown(g) for g in missing)
            self.status.setText(f"Draw the Glyph for {names} to finish this one. Until then, {_shown(self.grapheme)} shows from its code point.")
        elif self.override is not None:
            self.status.setText("Shown as drawn. The Components are faint underneath.")
        elif component is not None:
            self.status.setText("Drag the picked Component to move it, or change its numbers. Its dotted box is where its placement puts it.")
        else:
            self.status.setText("Click a Component to pick it.")
        self._record()

    # Undo and redo.

    def _record(self):
        # Every change shows through _refresh, so it's recorded there, except partway through a drag, so a drag is one step.
        if not self.canvas.is_dragging:
            self.undo.record()

    def _snapshot(self) -> tuple:
        # Everything Cancel would throw away. Which Component is picked isn't a change.
        return (tuple(self.components), self.advance_width, self.override)

    def _restore(self, snapshot: object):
        assert isinstance(snapshot, tuple)
        components, self.advance_width, self.override = snapshot
        self.components = list(components)
        self.pick(self.picked_index())

    # Changing it.

    def pick(self, index: int | None):
        """Pick the Component at this index, or none."""
        if index is not None and not 0 <= index < len(self.components):
            index = None
        self.canvas.picked_index = index
        self.list.blockSignals(True)
        self.list.setCurrentRow(index if index is not None else -1)
        self.list.blockSignals(False)
        self._refresh()

    def _set_component(self, index: int, component: Component):
        self.components[index] = component
        self._refresh()

    def _on_adjust(self):
        index = self.picked_index()
        if index is None:
            return
        offset = (self.x_input.value(), self.y_input.value())
        scale = (round(self.width_scale.value() * FULL_SCALE / 100), round(self.height_scale.value() * FULL_SCALE / 100))
        old = self.components[index]
        self._set_component(index, Component(old.grapheme_id, old.role, old.placement, offset, scale))

    def drag(self, dx: int, dy: int):
        """Move the picked Component by dx, dy, like dragging it on the canvas does."""
        index = self.picked_index()
        if index is None or self.override is not None:
            return
        old = self.components[index]
        offset = (max(-MAX_OFFSET - 1, min(MAX_OFFSET, old.offset[0] + dx)), max(-MAX_OFFSET - 1, min(MAX_OFFSET, old.offset[1] + dy)))
        self._set_component(index, Component(old.grapheme_id, old.role, old.placement, offset, old.scale))

    def reset(self):
        """Put the picked Component back where its placement puts it, at its normal size."""
        index = self.picked_index()
        if index is not None:
            old = self.components[index]
            self._set_component(index, Component(old.grapheme_id, old.role, old.placement))

    def _on_width(self, value: int):
        self.advance_width = value
        self._refresh()

    def follow_components(self):
        """Throw away the drawn override, so the Glyph follows its Components again once it's saved."""
        self.override = None
        self._refresh()

    def draw_by_hand(self):
        """Save the changes so far, then close so the Glyph editor can open on this Grapheme (see ScriptCard.edit_glyph)."""
        self.save()
        self.done(self.DRAW_BY_HAND)

    # Saving.

    def save(self):
        """Put the changes into the Project."""
        script, glyphs = self.script, self.project.glyphs
        if script is not None:
            for index, (old, new) in enumerate(zip(self.grapheme.components, self.components)):
                if new != old:
                    script.change_component(self.grapheme, index, offset=new.offset, scale=new.scale)
        if self.override is None and glyphs.has_override(self.grapheme):
            glyphs.clear_override(self.grapheme)
        glyph = glyphs.get(self.grapheme)
        if glyph is not None and glyph.advance_width != self.advance_width:
            glyphs.set_advance_width(self.grapheme, self.advance_width)

    def accept(self):
        self.save()
        super().accept()

__all__ = ["ComposedCanvas", "ComposedGlyphEditor"]
