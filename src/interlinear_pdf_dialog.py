# interlinear_pdf_dialog.py
#
# The dialog that exports a Text's Interlinear Glosses as a PDF: you tick the Sentences to put in, all of them to start with,
# then pick where to save it. The PDF itself is built by interlinear_pdf.py and rendered by pdf_document.py.

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QVBoxLayout,
                             QWidget)

from exports import export_interlinear_pdf
from orthography import Orthography
from texts import Sentence, Text
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

class ExportInterlinearDialog(QDialog):
    """Exports a Text's Interlinear Glosses as a PDF, with the Sentences you tick, spelled in the Orthography the Text is shown in."""

    def __init__(self, project: Project, language: Language, text: Text, orthography: Orthography | None, parent: QWidget | None = None,
                 available: QSize | None = None):
        """
        :param orthography: What the first line is spelled in, or None for IPA.
        """
        super().__init__(parent)
        self.project = project
        self.language = language
        self.text = text
        self.orthography = orthography
        # Where the PDF was saved, once it has been.
        self.file: Path | None = None
        self.setWindowTitle("Export Interlinear Glosses")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        spelled = f"spelled in {orthography.name}" if orthography is not None else "in IPA"
        intro = label(f"Export the Interlinear Glosses of {text.name} as a PDF, {spelled}. Tick the Sentences to put in it.", None, body)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.sentence_list = QListWidget(body)
        for number, sentence in enumerate(text.sentences, 1):
            item = QListWidgetItem(self._sentence_label(number, sentence), self.sentence_list)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setData(Qt.ItemDataRole.UserRole, sentence.id)
        self.sentence_list.setMinimumHeight(180)
        self.sentence_list.itemChanged.connect(self._update)
        layout.addWidget(self.sentence_list)
        picks = QHBoxLayout()
        self.all_button = Button("All", tooltip="Tick every Sentence", parent=body)
        self.all_button.clicked.connect(lambda: self._tick_all(Qt.CheckState.Checked))
        picks.addWidget(self.all_button)
        self.none_button = Button("None", tooltip="Untick every Sentence", parent=body)
        self.none_button.clicked.connect(lambda: self._tick_all(Qt.CheckState.Unchecked))
        picks.addWidget(self.none_button)
        picks.addStretch()
        layout.addLayout(picks)
        self.summary = label("", "muted", body)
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
        self.export_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if self.export_button is not None:
            self.export_button.setText("Export…")
        self.buttons.accepted.connect(self.export)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(460)
        self._update()
        fit_to_screen(self, self.body, available=available)

    def picked(self) -> list[Sentence]:
        """The ticked Sentences, in the Text's order."""
        ticked = set()
        for row in range(self.sentence_list.count()):
            item = self.sentence_list.item(row)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                ticked.add(item.data(Qt.ItemDataRole.UserRole))
        return [s for s in self.text.sentences if s.id in ticked]

    def set_picked(self, sentences: list[Sentence]):
        """Tick just these Sentences."""
        ids = {s.id for s in sentences}
        for row in range(self.sentence_list.count()):
            item = self.sentence_list.item(row)
            if item is not None:
                item.setCheckState(Qt.CheckState.Checked if item.data(Qt.ItemDataRole.UserRole) in ids else Qt.CheckState.Unchecked)

    def choose_file(self, suggested: str) -> str | None:
        """Ask where to save the PDF, starting from a suggested file name. None if the user cancels."""
        file, _ = QFileDialog.getSaveFileName(self, "Export Interlinear Glosses", suggested, "PDF Document (*.pdf);;All Files (*)")
        if not file:
            return None
        return file if Path(file).suffix else f"{file}.pdf"

    def export(self):
        """Build the PDF from the ticked Sentences and save it where the user picks."""
        sentences = self.picked()
        if not sentences:
            return
        file = self.choose_file(f"{self.text.name} Interlinear Glosses.pdf")
        if file is None:
            return
        try:
            export_interlinear_pdf(self.project, self.language, self.text, sentences, self.orthography, file)
        except OSError as e:
            self.error.setText(f"Couldn't save the Interlinear Glosses: {e}")
            self.error.show()
            return
        self.file = Path(file)
        self.accept()

    def _sentence_label(self, number: int, sentence: Sentence) -> str:
        # Like "1. shati mira. ‘The cats see.’", spelled the way the PDF will be.
        line = f"{number}. {self.language.texts.spell(sentence, self.orthography).text()}"
        return f"{line}  ‘{sentence.translation}’" if sentence.translation else line

    def _tick_all(self, state: Qt.CheckState):
        for row in range(self.sentence_list.count()):
            item = self.sentence_list.item(row)
            if item is not None:
                item.setCheckState(state)

    def _update(self, *_):
        count = len(self.picked())
        total = len(self.text.sentences)
        if count == total:
            self.summary.setText(f"All {total} Sentences will go in it." if total != 1 else "The 1 Sentence will go in it.")
        else:
            self.summary.setText(f"{count} of {total} Sentences will go in it, numbered as they are in the Text.")
        if self.export_button is not None:
            self.export_button.setEnabled(count > 0)

__all__ = ["ExportInterlinearDialog"]
