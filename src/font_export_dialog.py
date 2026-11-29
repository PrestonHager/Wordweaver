# font_export_dialog.py
#
# The dialog that exports a Script as an OpenType font: you set the font's name and version, pick where to save it,
# and it shows how to install the font. The font itself is built by font_export.py.

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QLineEdit, QVBoxLayout, QWidget

from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Project
from writing import FontVersion, Script, check_font_name

if TYPE_CHECKING:
    # fontTools is only loaded once a font is exported.
    from font_export import ExportedFont

def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"

class ExportFontDialog(QDialog):
    """Exports a Script as an OpenType font, with the name and version you set, then shows how to install it."""

    def __init__(self, project: Project, script: Script, parent: QWidget | None = None, available: QSize | None = None):
        super().__init__(parent)
        self.project = project
        self.script = script
        # What was exported and where, once it has been.
        self.exported: "ExportedFont | None" = None
        self.files: tuple[Path, Path] | None = None
        self.setWindowTitle("Export Font")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, the form: the font's name and version.
        self.form = QWidget(body)
        form_layout = QVBoxLayout(self.form)
        form_layout.setContentsMargins(0, 0, 0, 0)
        intro = label(f"Export {script.name} as an OpenType font, so you can install it and use your Glyphs in other apps.", None, self.form)
        intro.setWordWrap(True)
        form_layout.addWidget(intro)
        fields = QFormLayout()
        self.name_input = QLineEdit(script.export_font_name, self.form)
        self.name_input.setPlaceholderText(script.name)
        self.name_input.setToolTip("The name apps list the font by. Leave it empty to name it after the Script.")
        fields.addRow("Font name", self.name_input)
        self.version_input = QLineEdit(str(script.export_font_version), self.form)
        self.version_input.setPlaceholderText("1.000")
        self.version_input.setToolTip("Change the version each time you export, like 1.001, so you can tell the fonts apart.")
        fields.addRow("Version", self.version_input)
        form_layout.addLayout(fields)

        # Then what goes in it.
        glyphs = project.glyphs
        drawn = [g for g in script if glyphs.get(g) is not None]
        self.left_out = [g for g in script if glyphs.get(g) is None]
        self.summary = label(f"{_plural(len(drawn), 'Glyph')} will go in the font, each on its Grapheme's code point.", "muted", self.form)
        self.summary.setWordWrap(True)
        form_layout.addWidget(self.summary)
        self.left_out_note = label("", "muted", self.form)
        self.left_out_note.setWordWrap(True)
        if self.left_out:
            names = ", ".join(g.name for g in self.left_out[:8]) + (", …" if len(self.left_out) > 8 else "")
            self.left_out_note.setText(f"{_plural(len(self.left_out), 'Grapheme')} without a Glyph won't be in it: {names}.")
        self.left_out_note.setVisible(bool(self.left_out))
        form_layout.addWidget(self.left_out_note)
        self.error = label("", "error", self.form)
        self.error.setWordWrap(True)
        self.error.hide()
        form_layout.addWidget(self.error)
        layout.addWidget(self.form)

        # After exporting, where it went and how to install it.
        self.saved_note = label("", None, body)
        self.saved_note.setWordWrap(True)
        self.saved_note.hide()
        layout.addWidget(self.saved_note)
        self.instructions = label("", "muted", body)
        self.instructions.setWordWrap(True)
        self.instructions.hide()
        layout.addWidget(self.instructions)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Export…")
        self.buttons.accepted.connect(self.export)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(420)
        self._available = available
        fit_to_screen(self, self.body, available=available)

    def choose_file(self, suggested: str) -> str | None:
        """Ask where to save the font, starting from a suggested file name. None if the user cancels."""
        file, _ = QFileDialog.getSaveFileName(self, "Export Font", suggested, "TrueType Font (*.ttf);;All Files (*)")
        if not file:
            return None
        return file if Path(file).suffix else f"{file}.ttf"

    def export(self):
        """Keep the name and version on the Script, build the font, and save it with its install instructions."""
        if self.exported is not None:
            # It's been exported, so the button is Close now.
            self.accept()
            return
        try:
            name = check_font_name(self.name_input.text())
            version = FontVersion.parse(self.version_input.text() or "1.000")
        except ValueError as e:
            self._show_error(str(e))
            return
        old = self.script.export_font_name, self.script.export_font_version
        self.script.export_font_name, self.script.export_font_version = name, version
        exported = self.project.export_font(self.script)
        file = self.choose_file(exported.file_name)
        if file is None:
            # Nothing was exported, so nothing is changed.
            self.script.export_font_name, self.script.export_font_version = old
            return
        try:
            self.files = exported.write(file)
        except OSError as e:
            self.script.export_font_name, self.script.export_font_version = old
            self._show_error(f"Couldn't save the font: {e}")
            return
        self.exported = exported
        self._show_done()

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.show()

    def _show_done(self):
        assert self.exported is not None and self.files is not None
        font_path, instructions_path = self.files
        self.form.hide()
        self.saved_note.setText(f"Saved {self.exported.family} {self.exported.version} to {font_path}, "
                          f"and how to install it to {instructions_path.name} next to it.")
        self.saved_note.show()
        self.instructions.setText(instructions_path.read_text(encoding="utf-8").strip())
        self.instructions.show()
        cancel = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if cancel is not None:
            cancel.hide()
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Close")
        # The instructions are longer than the form, so the dialog grows to show them, as far as the screen lets it.
        fit_to_screen(self, self.body, available=self._available)

__all__ = ["ExportFontDialog"]
