# dictionary_export_dialog.py
#
# The dialog that exports a Language's printable dictionary as a PDF: you write the short description for its title page,
# pick which directions go in and which Tags or Parts of Speech to limit it to, then pick where to save it.
# The dictionary itself is built by dictionary_export.py and rendered by pdf_document.py.

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QListWidget, QListWidgetItem, QPlainTextEdit, QVBoxLayout, QWidget

from dictionary_export import DictionaryOptions, gloss_language_name
from exports import export_dictionary_pdf
from grammar import PartOfSpeech
from tags import Tag
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

def _entries(count: int, kind: str = "") -> str:
    # Like "1 Entry" or "3 unfinished Entries".
    return f"{count} {kind}{'Entry' if count == 1 else 'Entries'}"

def _checklist(names: list[tuple[str, int]], parent: QWidget) -> QListWidget:
    # A list of names to check, each holding its record ID. Nothing starts checked, which means no filter.
    checklist = QListWidget(parent)
    for name, id in names:
        item = QListWidgetItem(name)
        item.setData(Qt.ItemDataRole.UserRole, id)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Unchecked)
        checklist.addItem(item)
    checklist.setMaximumHeight(110)
    return checklist

def _checked(checklist: QListWidget) -> frozenset[int]:
    items = (checklist.item(row) for row in range(checklist.count()))
    return frozenset(item.data(Qt.ItemDataRole.UserRole) for item in items if item is not None and item.checkState() == Qt.CheckState.Checked)

class ExportDictionaryDialog(QDialog):
    """Exports a Language's dictionary as a PDF, with the description you write on its title page.

    You pick the directions, conlang to native language and the native-language index, and can limit it to some
    Tags or Parts of Speech for a themed word list. The description is kept on the Language, so it's filled in next time.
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
        intro = label(f"Export the {language.name} Lexicon as a printable dictionary, sorted by the primary Orthography's "
                      "spelling in its Collation Order.", None, body)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        layout.addWidget(label("Description for the title page", None, body))
        self.description_input = QPlainTextEdit(language.description, body)
        self.description_input.setPlaceholderText(f"A short description of {language.name}, like who speaks it and where.")
        self.description_input.setTabChangesFocus(True)
        self.description_input.setFixedHeight(90)
        layout.addWidget(self.description_input)

        # Which directions go in.
        native = gloss_language_name(project.gloss_language)
        layout.addWidget(label("Directions", None, body))
        self.conlang_box = QCheckBox(f"{language.name} to {native}, sorted by spelling", body)
        self.conlang_box.setChecked(True)
        self.native_box = QCheckBox(f"{native} to {language.name}, sorted by Gloss", body)
        self.native_box.setChecked(True)
        for box in (self.conlang_box, self.native_box):
            box.toggled.connect(self._update)
            layout.addWidget(box)

        # Which Entries go in. With nothing checked, every Entry does.
        tags = sorted(project.tags, key=lambda tag: tag.name.casefold())
        parts_of_speech = language.grammar.parts_of_speech
        self.tag_list = _checklist([(tag.name, tag.id) for tag in tags], body)
        self.part_of_speech_list = _checklist([(part.name, part.id) for part in parts_of_speech], body)
        if tags or parts_of_speech:
            hint = label("Check Tags or Parts of Speech to make a themed word list. Leave them unchecked to include every Entry.", "muted", body)
            hint.setWordWrap(True)
            layout.addWidget(hint)
        for title, checklist, shown in (("Only Entries with any of these Tags", self.tag_list, bool(tags)),
                                        ("Only these Parts of Speech", self.part_of_speech_list, bool(parts_of_speech))):
            if shown:
                layout.addWidget(label(title, None, body))
                layout.addWidget(checklist)
            else:
                checklist.hide()
            checklist.itemChanged.connect(self._update)

        # Then what goes in it.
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
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Export…")
        self.buttons.accepted.connect(self.export)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(420)
        self._update()
        fit_to_screen(self, self.body, available=available)

    def options(self) -> DictionaryOptions | None:
        """What's picked, or None while neither direction is."""
        if not (self.conlang_box.isChecked() or self.native_box.isChecked()):
            return None
        return DictionaryOptions(self.conlang_box.isChecked(), self.native_box.isChecked(), _checked(self.tag_list),
                                 _checked(self.part_of_speech_list))

    def _update(self):
        # The summary counts what passes the filters, and Export needs a direction.
        options = self.options()
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(options is not None)
        if options is None:
            self.summary.setText("Pick at least one direction.")
            return
        lexicon = self.language.lexicon
        words = sum(1 for entry in lexicon if not entry.is_unfinished and options.includes(entry))
        unfinished = sum(1 for entry in lexicon if entry.is_unfinished and options.includes(entry))
        left_out = sum(1 for entry in lexicon if not entry.is_unfinished and not options.includes(entry))
        orthography = self.language.orthographies.primary
        spelled = f"spelled in {orthography.name}" if orthography is not None else "listed by their Form, since there's no Orthography yet"
        summary = f"{_entries(words)} will go in it, {spelled}."
        if left_out:
            summary += f" {_entries(left_out)} the filters leave out won't."
        if unfinished:
            summary += f" {_entries(unfinished, 'unfinished ')} without a Form won't."
        self.summary.setText(summary)

    def checked_tags(self) -> list[Tag]:
        """The Tags checked to filter by."""
        return [tag for tag in self.project.tags if tag.id in _checked(self.tag_list)]

    def checked_parts_of_speech(self) -> list[PartOfSpeech]:
        """The Parts of Speech checked to filter by."""
        return [part for part in self.language.grammar.parts_of_speech if part.id in _checked(self.part_of_speech_list)]

    def choose_file(self, suggested: str) -> str | None:
        """Ask where to save the dictionary, starting from a suggested file name. None if the user cancels."""
        file, _ = QFileDialog.getSaveFileName(self, "Export Dictionary", suggested, "PDF Document (*.pdf);;All Files (*)")
        if not file:
            return None
        return file if Path(file).suffix else f"{file}.pdf"

    def export(self):
        """Keep the description on the Language, build the dictionary, and save it where the user picks."""
        options = self.options()
        if options is None:
            return
        file = self.choose_file(f"{self.language.name} Dictionary.pdf")
        if file is None:
            # Nothing was exported, so nothing is changed.
            return
        old = self.language.description
        self.language.description = self.description_input.toPlainText().strip()
        try:
            export_dictionary_pdf(self.project, self.language, file, conlang_to_native=options.conlang_to_native,
                                  native_to_conlang=options.native_to_conlang, tags=self.checked_tags(),
                                  parts_of_speech=self.checked_parts_of_speech())
        except OSError as e:
            self.language.description = old
            self.error.setText(f"Couldn't save the dictionary: {e}")
            self.error.show()
            return
        self.file = Path(file)
        self.accept()

__all__ = ["ExportDictionaryDialog"]
