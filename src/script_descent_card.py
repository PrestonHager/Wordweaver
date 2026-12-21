# script_descent_card.py
#
# Script descent on the Scripts page: the Source Grapheme the picked Grapheme evolved from, in any Script, the chain back from it,
# and Glyph Derivation, which redraws its Glyph from its source's with named steps (see glyph_derivation.py).

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from glyph_derivation import derived_outline, derive_glyph, parse_steps
from glyph_editor import glyph_pixmap
from widgets import Button, Card, DialogBody, fit_to_screen, label
from wordweaver_project import Project
from writing import Grapheme, Script

# How big the Derive dialog draws the source and the result, in pixels.
PREVIEW_SIZE = 120
STEPS_HELP = ("One step per line, in order: drop_strokes 2 (take out the 2nd piece), simplify 20, angular, round 30, rotate 90, "
              "mirror (or mirror vertical), scale 0.8 (or scale 1 0.8 for width and height). "
              "simplify and round need a Glyph drawn by hand.")

def grapheme_in_script(project: Project, grapheme: Grapheme) -> str:
    """A Grapheme's name and its Script's, like "ka (Runes)"."""
    script = project.scripts.script_of(grapheme)
    return f"{grapheme.name} ({script.name})" if script is not None else grapheme.name

class SourceCard(Card):
    """The picked Grapheme's Source Grapheme, which it evolved from, and what evolved from it."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.project: Project | None = None
        self.grapheme: Grapheme | None = None

        self.content.addWidget(label("SOURCE GRAPHEME", "section", self))
        how_to = label("Say which Grapheme this one evolved from, in this Script or any other, to keep the Script's history. "
                       "Then Derive Glyph redraws its source's Glyph with steps, like simplify or rotate.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        self.chain = label("", None, self)
        self.chain.setWordWrap(True)
        self.content.addWidget(self.chain)

        row = QHBoxLayout()
        self.script_picker = QComboBox(self)
        self.script_picker.setToolTip("The Script the source is in")
        self.script_picker.currentIndexChanged.connect(self._fill_graphemes)
        row.addWidget(self.script_picker)
        self.grapheme_picker = QComboBox(self)
        self.grapheme_picker.setToolTip("The Grapheme it evolved from")
        self.grapheme_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.grapheme_picker.setMinimumContentsLength(12)
        row.addWidget(self.grapheme_picker, 1)
        self.set_button = Button("Set Source", "history", "primary", tooltip="Say it evolved from this Grapheme", parent=self)
        self.set_button.clicked.connect(self.set_source)
        row.addWidget(self.set_button)
        self.content.addLayout(row)
        row = QHBoxLayout()
        self.derive_button = Button("Derive Glyph", "wand-sparkles", tooltip="Redraw its Glyph from its source's, with steps", parent=self)
        self.derive_button.clicked.connect(self.derive)
        row.addWidget(self.derive_button)
        row.addStretch()
        self.clear_button = Button("Clear Source", "x", variant="ghost", tooltip="Say it didn't evolve from another Grapheme", parent=self)
        self.clear_button.clicked.connect(self.clear_source)
        row.addWidget(self.clear_button)
        self.content.addLayout(row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        self.descendants = label("", "muted", self)
        self.descendants.setWordWrap(True)
        self.content.addWidget(self.descendants)

    def set_grapheme(self, project: Project | None, grapheme: Grapheme | None):
        self.project = project
        self.grapheme = grapheme
        self._show_error(None)
        self.refresh()

    def refresh(self):
        project, grapheme = self.project, self.grapheme
        if project is None or grapheme is None:
            return
        scripts = project.scripts
        chain = scripts.source_chain(grapheme)
        if chain:
            self.chain.setText("Evolved from " + " ← ".join(grapheme_in_script(project, g) for g in chain))
        else:
            self.chain.setText("No Source Grapheme yet.")
        derived = scripts.derived_from(grapheme)
        self.descendants.setText(("Evolved into: " + ", ".join(grapheme_in_script(project, g) for g in derived)) if derived else "")
        self.descendants.setVisible(bool(derived))
        # Start the pickers on its source, or on its own Script.
        source = scripts.source_of(grapheme)
        start = scripts.script_of(source) if source is not None else scripts.script_of(grapheme)
        self.script_picker.blockSignals(True)
        self.script_picker.clear()
        for script in scripts:
            self.script_picker.addItem(script.name, script.id)
        if start is not None:
            self.script_picker.setCurrentIndex(max(0, self.script_picker.findData(start.id)))
        self.script_picker.blockSignals(False)
        self._fill_graphemes()
        if source is not None:
            self.grapheme_picker.setCurrentIndex(max(0, self.grapheme_picker.findData(source.id)))
        self.clear_button.setEnabled(source is not None)
        glyph = project.glyphs.get(source) if source is not None else None
        self.derive_button.setEnabled(glyph is not None)
        self.derive_button.setToolTip("Redraw its Glyph from its source's, with steps" if glyph is not None else
                                      "Give it a source with a Glyph first")

    def _picked_script(self) -> Script | None:
        if self.project is None:
            return None
        id = self.script_picker.currentData()
        return self.project.scripts.get(id) if id is not None else None

    def _fill_graphemes(self):
        self.grapheme_picker.clear()
        script = self._picked_script()
        if script is not None:
            for grapheme in script:
                if grapheme is not self.grapheme:
                    self.grapheme_picker.addItem(grapheme.name, grapheme.id)
        self.set_button.setEnabled(self.grapheme_picker.count() > 0)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(bool(message))

    def set_source(self):
        if self.project is None or self.grapheme is None:
            return
        id = self.grapheme_picker.currentData()
        source = self.project.scripts.grapheme(id) if id is not None else None
        if source is None:
            return
        try:
            self.project.scripts.set_source(self.grapheme, source)
        except (KeyError, ValueError) as e:
            self._show_error(str(e).strip("'\""))
            return
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def clear_source(self):
        if self.project is None or self.grapheme is None:
            return
        self.project.scripts.set_source(self.grapheme, None)
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def derive(self):
        if self.project is None or self.grapheme is None:
            return
        source = self.project.scripts.source_of(self.grapheme)
        if source is None:
            return
        if DeriveGlyphDialog(self.project, source, self.grapheme, self).exec() == QDialog.DialogCode.Accepted:
            self.refresh()
            self.changed.emit()

class DeriveGlyphDialog(QDialog):
    """Redraw a Grapheme's Glyph from its Source Grapheme's with steps, showing the source and what the steps make of it."""

    def __init__(self, project: Project, source: Grapheme, target: Grapheme, parent: QWidget | None = None, available: QSize | None = None):
        super().__init__(parent)
        self.project = project
        self.source = source
        self.target = target
        self.setWindowTitle(f"Derive {target.name}'s Glyph")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = label(f"Redraw {target.name}'s Glyph from {grapheme_in_script(project, source)}'s. "
                      f"Its own Glyph is replaced, and {source.name} stays as it is.", None, body)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        previews = QHBoxLayout()
        self.source_preview = self._preview(body, source.name)
        previews.addWidget(self.source_preview[0])
        previews.addWidget(label("→", "muted", body))
        self.result_preview = self._preview(body, target.name)
        previews.addWidget(self.result_preview[0])
        previews.addStretch()
        layout.addLayout(previews)
        layout.addWidget(label("Steps", None, body))
        self.steps_input = QPlainTextEdit(body)
        self.steps_input.setPlaceholderText("simplify 20\nrotate 15")
        self.steps_input.setTabChangesFocus(True)
        self.steps_input.setFixedHeight(100)
        self.steps_input.textChanged.connect(self._update_preview)
        layout.addWidget(self.steps_input)
        help = label(STEPS_HELP, "muted", body)
        help.setWordWrap(True)
        layout.addWidget(help)
        self.error = label("", "error", body)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Derive")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(480)
        outline = project.glyphs.outline(source)
        if outline is not None:
            self.source_preview[1].setPixmap(glyph_pixmap(outline, PREVIEW_SIZE))
        self._update_preview()
        fit_to_screen(self, self.body, available=available)

    def _preview(self, parent: QWidget, name: str) -> tuple[QWidget, QLabel]:
        box = QWidget(parent)
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        image = QLabel(box)
        image.setFixedSize(PREVIEW_SIZE, PREVIEW_SIZE)
        column.addWidget(image)
        column.addWidget(label(name, "muted", box), 0, Qt.AlignmentFlag.AlignHCenter)
        return box, image

    def _steps(self):
        return parse_steps(self.steps_input.toPlainText())

    def _update_preview(self):
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok) if hasattr(self, "buttons") else None
        try:
            outline, _ = derived_outline(self.project.glyphs, self.source, self._steps())
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            self.result_preview[1].clear()
            if ok is not None:
                ok.setEnabled(False)
            return
        self.error.hide()
        self.result_preview[1].setPixmap(glyph_pixmap(outline, PREVIEW_SIZE))
        if ok is not None:
            ok.setEnabled(True)

    def accept(self):
        try:
            derive_glyph(self.project.glyphs, self.source, self.target, self._steps())
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            return
        super().accept()

__all__ = ["DeriveGlyphDialog", "SourceCard", "grapheme_in_script"]
