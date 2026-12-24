# interlinear_view.py
#
# Shows a Sentence as an Interlinear Gloss: each word is a column with its spelling, its Morpheme breakdown, and its Gloss,
# and the columns wrap like words in a paragraph. The free translation goes underneath.
# The lines themselves come from interlinear.py, so this file only lays them out.
# It can also copy the Sentence as LaTeX, or save its whole Text as a .tex file, from interlinear_latex.py,
# or export the Text's Sentences as a PDF, with interlinear_pdf_dialog.py.

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QGuiApplication
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from interlinear import InterlinearGloss, InterlinearWord
from interlinear_latex import sentence_latex, text_latex
from interlinear_pdf_dialog import ExportInterlinearDialog
from texts import Text
from script_text import ScriptWriter, WrittenLabel
from widgets import Button, FlowLayout, label
from writing import Script

if TYPE_CHECKING:
    from wordweaver_project import Language, Project

UNKNOWN_TIP = "This word isn't in the Lexicon yet, so it has no Morpheme breakdown. Coin it to gloss it."
STALE_TIP = "This word's Values don't pick a cell of its Paradigm any more."

class InterlinearColumn(QWidget):
    """One word of an Interlinear Gloss: how it's written, its Morphemes, and their Glosses, one over the other."""

    def __init__(self, word: InterlinearWord, font: QFont | None = None, parent: QWidget | None = None, writer: ScriptWriter | None = None,
                 script: Script | None = None):
        """
        :param writer: Draws the word with the Script's Glyphs, when it's spelled in an Orthography of `script`.
        """
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.word = word
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        flagged = word.is_unknown or word.has_gaps or not word.fits_paradigm
        self.text_label = WrittenLabel(word.text, "error" if flagged else "cardTitle", self)
        if writer is not None and script is not None:
            self.text_label.set_written((writer.write(word.text, script),))
        if font is not None:
            self.text_label.setFont(font)
        if flagged:
            # The error role only sets the color, so give it the same size and weight as the other words.
            self.text_label.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.morphemes_label = label(word.morphemes, "ipa", self)
        self.gloss_label = label(word.gloss, "muted", self)
        for line in (self.text_label, self.morphemes_label, self.gloss_label):
            line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(line)
        if word.is_unknown:
            self.setToolTip(UNKNOWN_TIP)
        elif word.has_gaps and word.word is not None and word.word.spelling is not None:
            self.setToolTip(f"No Spelling Rule for {', '.join(f'/{s}/' for s in word.word.spelling.missing)}")
        elif not word.fits_paradigm:
            self.setToolTip(STALE_TIP)

class InterlinearView(QWidget):
    """A Sentence's Interlinear Gloss, with buttons to copy it as plain text with the columns lined up or as LaTeX,
    to save its whole Text as a .tex file, and to export its Text's Sentences as a PDF."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.gloss: InterlinearGloss | None = None
        # The Language and Text the Sentence is in, for the LaTeX and PDF exports, and the Project, for the PDF export.
        self.language: "Language | None" = None
        self.text: Text | None = None
        self.project: "Project | None" = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title = QHBoxLayout()
        title.addWidget(label("INTERLINEAR GLOSS", "section", self))
        title.addStretch()
        self.copy_button = Button("Copy", "copy", tooltip="Copy the Interlinear Gloss as plain text, lined up in columns", parent=self)
        self.copy_button.clicked.connect(self.copy)
        title.addWidget(self.copy_button)
        self.copy_latex_button = Button("Copy as LaTeX", "copy", tooltip="Copy the Interlinear Gloss as an expex example to paste into a paper",
                                        parent=self)
        self.copy_latex_button.clicked.connect(self.copy_latex)
        title.addWidget(self.copy_latex_button)
        self.save_latex_button = Button("Save .tex…", "download", tooltip="Save every Sentence of the Text as LaTeX, one expex example each",
                                        parent=self)
        self.save_latex_button.clicked.connect(self.save_latex)
        title.addWidget(self.save_latex_button)
        self.save_pdf_button = Button("Save PDF…", "download", tooltip="Export the Text's Interlinear Glosses as a PDF, with the Sentences you pick",
                                      parent=self)
        self.save_pdf_button.clicked.connect(self.save_pdf)
        title.addWidget(self.save_pdf_button)
        layout.addLayout(title)

        self.columns_widget = QWidget(self)
        self.columns = FlowLayout(self.columns_widget, spacing=18)
        layout.addWidget(self.columns_widget)
        self.translation = label("", None, self)
        self.translation.setWordWrap(True)
        self.translation.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.translation)
        self.empty = label("Pick a Sentence to see it as an Interlinear Gloss.", "muted", self)
        layout.addWidget(self.empty)
        self.show_gloss(None)

    def show_gloss(self, gloss: InterlinearGloss | None, font: QFont | None = None, writer: ScriptWriter | None = None,
                   language: "Language | None" = None, text: Text | None = None, project: "Project | None" = None):
        """Show an Interlinear Gloss, with the first line in `font` if the Script has its own, or nothing.

        :param writer: Draws the first line with its Script's Glyphs.
        :param language: The Language the Sentence is in, so it can be copied as LaTeX.
        :param text: The Text the Sentence is in, so the whole Text can be saved as LaTeX.
        :param project: The Project the Language is in, so the Text can be exported as a PDF.
        """
        self.gloss = gloss
        self.language = language if gloss is not None else None
        self.text = text if gloss is not None else None
        self.project = project if gloss is not None else None
        # The old columns are only deleted once the event loop gets to them, so hide them now.
        for column in self.column_widgets():
            column.hide()
        self.columns.clear()
        for word in gloss.words if gloss is not None else ():
            script = gloss.orthography.script if gloss is not None and gloss.orthography is not None else None
            self.columns.addWidget(InterlinearColumn(word, font, self.columns_widget, writer, script))
        self.translation.setText(gloss.translation_line if gloss is not None else "")
        self.translation.setVisible(bool(gloss is not None and gloss.translation))
        self.empty.setVisible(gloss is None)
        self.columns_widget.setVisible(gloss is not None)
        self.copy_button.setEnabled(gloss is not None and bool(gloss.words))
        self.copy_latex_button.setEnabled(self.copy_button.isEnabled() and self.language is not None)
        self.save_latex_button.setEnabled(self.language is not None and self.text is not None)
        self.save_pdf_button.setEnabled(self.save_latex_button.isEnabled() and self.project is not None)
        self.columns_widget.updateGeometry()

    def column_widgets(self) -> list[InterlinearColumn]:
        """The word columns, in order."""
        widgets = [self.columns.itemAt(i).widget() for i in range(self.columns.count())]  # pyright: ignore[reportOptionalMemberAccess]  Every item is a column.
        return [w for w in widgets if isinstance(w, InterlinearColumn)]

    def copy(self):
        """Put the Interlinear Gloss on the clipboard as plain text, lined up in columns for a fixed-width font."""
        clipboard = QGuiApplication.clipboard()
        if self.gloss is not None and clipboard is not None:
            clipboard.setText(str(self.gloss))

    def copy_latex(self):
        """Put the Interlinear Gloss on the clipboard as LaTeX, one expex example with a comment on how to compile it."""
        clipboard = QGuiApplication.clipboard()
        if self.gloss is not None and self.language is not None and clipboard is not None:
            clipboard.setText(sentence_latex(self.language, self.gloss.sentence, self.gloss.orthography))

    def save_latex(self):
        """Ask where to save the Text's Interlinear Glosses as LaTeX, spelled like the one shown, and save them there."""
        if self.gloss is None or self.language is None or self.text is None:
            return
        file, _ = QFileDialog.getSaveFileName(self, "Save as LaTeX", f"{self.text.name}.tex", "LaTeX (*.tex);;All Files (*)")
        if not file:
            return
        if not Path(file).suffix:
            file = f"{file}.tex"
        try:
            Path(file).write_text(text_latex(self.language, self.text, self.gloss.orthography), encoding="utf-8")
        except OSError as e:
            QMessageBox.warning(self, "Couldn't Save LaTeX", str(e))

    def save_pdf(self) -> ExportInterlinearDialog | None:
        """Open the dialog that exports the Text's Interlinear Glosses as a PDF, spelled like the one shown, with every Sentence ticked.

        It returns the dialog once it's closed, so the caller can tell where it was saved.
        """
        if self.gloss is None or self.language is None or self.text is None or self.project is None:
            return None
        dialog = ExportInterlinearDialog(self.project, self.language, self.text, self.gloss.orthography, self)
        dialog.exec()
        return dialog

__all__ = ["InterlinearColumn", "InterlinearView"]
