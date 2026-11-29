# dictionary_export_dialog.py
#
# The dialog that exports a Language's printable dictionary as a PDF: you write the short description for its title page,
# then pick where to save it. The dictionary itself is built by dictionary_export.py and rendered by pdf_document.py.

from pathlib import Path

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFileDialog, QPlainTextEdit, QVBoxLayout, QWidget

from exports import export_dictionary_pdf
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

def _entries(count: int, kind: str = "") -> str:
    # Like "1 Entry" or "3 unfinished Entries".
    return f"{count} {kind}{'Entry' if count == 1 else 'Entries'}"

class ExportDictionaryDialog(QDialog):
    """Exports a Language's dictionary as a PDF, with the description you write on its title page.

    The description is kept on the Language, so it's filled in next time.
    """

    def __init__(self, project: Project, language: Language, parent: QWidget | None = None, available: QSize | None = None):
        super().__init__(parent)
        self.project = project
        self.language = language
        # Where the dictionary was saved, once it has been.
        self.file: Path | None = None
        self.setWindowTitle("Export Dictionary")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = label(f"Export the {language.name} Lexicon as a printable dictionary, sorted by the primary Orthography's spelling.", None, body)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        layout.addWidget(label("Description for the title page", None, body))
        self.description_input = QPlainTextEdit(language.description, body)
        self.description_input.setPlaceholderText(f"A short description of {language.name}, like who speaks it and where.")
        self.description_input.setTabChangesFocus(True)
        self.description_input.setFixedHeight(90)
        layout.addWidget(self.description_input)

        # Then what goes in it.
        words = sum(1 for entry in language.lexicon if not entry.is_unfinished)
        unfinished = sum(1 for entry in language.lexicon if entry.is_unfinished)
        orthography = language.orthographies.primary
        spelled = f"spelled in {orthography.name}" if orthography is not None else "listed by their Form, since there's no Orthography yet"
        summary = f"{_entries(words)} will go in it, {spelled}."
        if unfinished:
            summary += f" {_entries(unfinished, 'unfinished ')} without a Form won't."
        self.summary = label(summary, "muted", body)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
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
            ok.setText("Export…")
        self.buttons.accepted.connect(self.export)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    def choose_file(self, suggested: str) -> str | None:
        """Ask where to save the dictionary, starting from a suggested file name. None if the user cancels."""
        file, _ = QFileDialog.getSaveFileName(self, "Export Dictionary", suggested, "PDF Document (*.pdf);;All Files (*)")
        if not file:
            return None
        return file if Path(file).suffix else f"{file}.pdf"

    def export(self):
        """Keep the description on the Language, build the dictionary, and save it where the user picks."""
        file = self.choose_file(f"{self.language.name} Dictionary.pdf")
        if file is None:
            # Nothing was exported, so nothing is changed.
            return
        old = self.language.description
        self.language.description = self.description_input.toPlainText().strip()
        try:
            export_dictionary_pdf(self.project, self.language, file)
        except OSError as e:
            self.language.description = old
            self.error.setText(f"Couldn't save the dictionary: {e}")
            self.error.show()
            return
        self.file = Path(file)
        self.accept()

__all__ = ["ExportDictionaryDialog"]
