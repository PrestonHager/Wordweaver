# grammar_sketch_dialog.py
#
# The dialog that exports a Language's Grammar Sketch as a PDF: you write the title page's description, turn each section
# on or off, and write each section's notes, then pick where to save it. The Sketch itself is built by grammar_sketch.py
# and rendered by pdf_document.py.

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QPlainTextEdit, QVBoxLayout,
                             QWidget)

from exports import export_grammar_sketch_pdf
from grammar_sketch import SECTIONS, GrammarSketchSettings
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

# The role each section's list item keeps its key in.
_KEY = Qt.ItemDataRole.UserRole

class ExportGrammarSketchDialog(QDialog):
    """Exports a Language's Grammar Sketch as a PDF, with the sections you turn on and the notes you write for each.

    The description, the section choices, and the notes are kept on the Language once it's exported, so they're filled in
    next time. Cancelling, or cancelling the file picker, changes nothing.
    """

    def __init__(self, project: Project, language: Language, parent: QWidget | None = None, available: QSize | None = None):
        super().__init__(parent)
        self.project = project
        self.language = language
        # Where the Sketch was saved, once it has been.
        self.file: Path | None = None
        # The notes being edited, by section key, so switching sections doesn't lose them.
        self._notes = {s.key: language.grammar_sketch.notes(s.key) for s in SECTIONS}
        self.setWindowTitle("Export Grammar Sketch")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = label(f"Export a readable write-up of {language.name} as a PDF. Turn off the sections you don't want, "
                      "and add your own notes to any section. They go under its heading, before the tables.", None, body)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        layout.addWidget(label("Description for the title page", None, body))
        self.description_input = QPlainTextEdit(language.description, body)
        self.description_input.setPlaceholderText(f"A short description of {language.name}, like who speaks it and where.")
        self.description_input.setTabChangesFocus(True)
        self.description_input.setFixedHeight(70)
        layout.addWidget(self.description_input)

        # The sections on the left, and the notes of the one that's picked on the right.
        columns = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(label("Sections", None, body))
        self.section_list = QListWidget(body)
        self.section_list.setObjectName("EntryList")
        part = None
        for item in SECTIONS:
            if item.part != part:
                part = item.part
                header = QListWidgetItem(part)
                header.setFlags(Qt.ItemFlag.NoItemFlags)
                font = header.font()
                font.setBold(True)
                header.setFont(font)
                self.section_list.addItem(header)
            row = QListWidgetItem(item.title)
            row.setData(_KEY, item.key)
            row.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            row.setCheckState(Qt.CheckState.Checked if language.grammar_sketch.is_included(item.key) else Qt.CheckState.Unchecked)
            self.section_list.addItem(row)
        self.section_list.setMinimumWidth(220)
        self.section_list.setMinimumHeight(260)
        left.addWidget(self.section_list)
        columns.addLayout(left)
        right = QVBoxLayout()
        self.notes_label = label("Notes", None, body)
        right.addWidget(self.notes_label)
        self.notes_input = QPlainTextEdit(body)
        self.notes_input.setTabChangesFocus(True)
        self.notes_input.setMinimumWidth(320)
        right.addWidget(self.notes_input)
        columns.addLayout(right, 1)
        layout.addLayout(columns)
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

        self._current: str | None = None
        self.section_list.currentItemChanged.connect(self._show_notes)
        self.notes_input.textChanged.connect(self._keep_notes)
        first = self._item(SECTIONS[0].key) if SECTIONS else None
        if first is not None:
            self.section_list.setCurrentItem(first)
        self.setMinimumWidth(640)
        fit_to_screen(self, self.body, available=available)

    def _item(self, key: str) -> QListWidgetItem | None:
        for row in range(self.section_list.count()):
            item = self.section_list.item(row)
            if item is not None and item.data(_KEY) == key:
                return item
        return None

    def select(self, key: str):
        """Pick a section, to edit its notes."""
        item = self._item(key)
        if item is None:
            raise KeyError(key)
        self.section_list.setCurrentItem(item)

    def set_included(self, key: str, included: bool):
        """Turn a section on or off, like ticking its box."""
        item = self._item(key)
        if item is None:
            raise KeyError(key)
        item.setCheckState(Qt.CheckState.Checked if included else Qt.CheckState.Unchecked)

    def is_included(self, key: str) -> bool:
        item = self._item(key)
        return item is not None and item.checkState() == Qt.CheckState.Checked

    def _show_notes(self, item: QListWidgetItem | None, _previous: QListWidgetItem | None = None):
        self._current = None
        if item is None or item.data(_KEY) is None:
            # A part's heading has no notes of its own.
            self.notes_label.setText("Notes")
            self.notes_input.setPlainText("")
            self.notes_input.setEnabled(False)
            return
        key = item.data(_KEY)
        self.notes_label.setText(f"Notes for {item.text()}")
        self.notes_input.setEnabled(True)
        self.notes_input.setPlaceholderText(f"Anything you'd like to say about the {item.text()}. A blank line starts a new paragraph.")
        self.notes_input.setPlainText(self._notes.get(key, ""))
        self._current = key

    def _keep_notes(self):
        if self._current is not None:
            self._notes[self._current] = self.notes_input.toPlainText()

    def choose_file(self, suggested: str) -> str | None:
        """Ask where to save the Sketch, starting from a suggested file name. None if the user cancels."""
        file, _ = QFileDialog.getSaveFileName(self, "Export Grammar Sketch", suggested, "PDF Document (*.pdf);;All Files (*)")
        if not file:
            return None
        return file if Path(file).suffix else f"{file}.pdf"

    def export(self):
        """Keep the description, section choices, and notes on the Language, build the Sketch, and save it where the user picks."""
        file = self.choose_file(f"{self.language.name} Grammar Sketch.pdf")
        if file is None:
            # Nothing was exported, so nothing is changed.
            return
        old_description, old_settings = self.language.description, self.language.grammar_sketch
        settings = GrammarSketchSettings()
        # Settings of sections this version doesn't know about are kept as they were.
        for key, included, notes in old_settings.changed():
            settings.set_included(key, included)
            settings.set_notes(key, notes)
        for item in SECTIONS:
            settings.set_included(item.key, self.is_included(item.key))
            settings.set_notes(item.key, self._notes.get(item.key, ""))
        self.language.description = self.description_input.toPlainText().strip()
        self.language.grammar_sketch = settings
        try:
            export_grammar_sketch_pdf(self.project, self.language, file)
        except OSError as e:
            self.language.description, self.language.grammar_sketch = old_description, old_settings
            self.error.setText(f"Couldn't save the Grammar Sketch: {e}")
            self.error.show()
            return
        self.file = Path(file)
        self.accept()

__all__ = ["ExportGrammarSketchDialog"]
