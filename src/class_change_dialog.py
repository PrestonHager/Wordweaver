# class_change_dialog.py
#
# Picking the Inflection Classes for an Analogy or an Inflection Class Merge (analogy.py), with its technical name and plain description.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout, QWidget

from analogy import Analogy, InflectionClassMerge, check_merge
from grammar import InflectionClass
from language_change import ChangeKind
from sound_change_catalog import ANALOGY, INFLECTION_CLASS_MERGE, CatalogEntry, catalog
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language

def class_text(inflection_class: InflectionClass, language: Language) -> str:
    """A Class with its Part of Speech, like "Verb: Strong", since Classes are named within their Part of Speech."""
    part_of_speech = language.grammar.get_part_of_speech(inflection_class.part_of_speech_id)
    return f"{part_of_speech.name}: {inflection_class.name}" if part_of_speech is not None else inflection_class.name

class ClassChangeDialog(QDialog):
    """Picks the parent's Inflection Classes for an Analogy or an Inflection Class Merge, and its name and description.

    It doesn't change anything itself. `classes()` gives what's picked, for CatalogEntry.add_to, or `model()`, `merged()`, and `into()`.
    It starts from the kind's catalog entry, or `entry` if it's given. Given a Change, it starts from that one's Classes, name, and description,
    for editing it.
    """

    def __init__(self, language: Language, kind: ChangeKind, change: Analogy | InflectionClassMerge | None=None, parent: QWidget | None=None,
                 available: QSize | None=None, entry: CatalogEntry | None=None):
        super().__init__(parent)
        self.language = language
        self.kind = kind
        if entry is None:
            catalog_kind = ANALOGY if kind is ChangeKind.ANALOGY else INFLECTION_CLASS_MERGE
            entry = next(e for e in catalog(None) if e.kind == catalog_kind)
        self.setWindowTitle(entry.name)
        grammar = language.grammar

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        about = label(f"{entry.title}.", "muted", self)
        about.setWordWrap(True)
        layout.addWidget(about)
        form = QFormLayout()
        classes = grammar.inflection_classes
        if kind is ChangeKind.ANALOGY:
            help = label("The Entries in the Change's Scope move into this Class and inflect by its rules. "
                         "Only Entries of its Part of Speech can move. Pick the Scope once it's added.", "muted", self)
            self.model_picker = self._picker(classes, change.model if isinstance(change, Analogy) else None)
            form.addRow("Model Class:", self.model_picker)
        else:
            help = label("Every Entry in the first Class moves into the second, and the first Class and its rules are gone from the daughter. "
                         "A Part of Speech's default Class can't go, so merge other Classes into it.", "muted", self)
            self.merged_picker = self._picker([c for c in classes if not c.is_default], change.merged if isinstance(change, InflectionClassMerge) else None)
            self.into_picker = QComboBox(self)
            self.into_picker.currentIndexChanged.connect(self._check)
            self.merged_picker.currentIndexChanged.connect(lambda: self._fill_into(None))
            form.addRow("Merge:", self.merged_picker)
            form.addRow("Into:", self.into_picker)
            self._fill_into(change.into if isinstance(change, InflectionClassMerge) else None)
        help.setWordWrap(True)
        layout.addWidget(help)
        self.name_input = QLineEdit(change.name if change is not None else entry.name, self)
        self.name_input.setPlaceholderText(f"Name, like {entry.name}")
        form.addRow("Name:", self.name_input)
        self.description_input = QLineEdit(change.description if change is not None else entry.description, self)
        self.description_input.setPlaceholderText("Plain description")
        form.addRow("Description:", self.description_input)
        layout.addLayout(form)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self._check()
        self.setMinimumWidth(380)
        fit_to_screen(self, self.body, available=available)

    def model(self) -> InflectionClass | None:
        return self._picked(self.model_picker) if self.kind is ChangeKind.ANALOGY else None

    def merged(self) -> InflectionClass | None:
        return self._picked(self.merged_picker) if self.kind is ChangeKind.INFLECTION_CLASS_MERGE else None

    def into(self) -> InflectionClass | None:
        return self._picked(self.into_picker) if self.kind is ChangeKind.INFLECTION_CLASS_MERGE else None

    def classes(self) -> tuple[InflectionClass, ...]:
        """The picked Classes, in the order CatalogEntry.add_to takes them: the model, or the merged Class and the one it merges into."""
        picked = (self.model(),) if self.kind is ChangeKind.ANALOGY else (self.merged(), self.into())
        return tuple(c for c in picked if c is not None)

    def name(self) -> str:
        return self.name_input.text()

    def description(self) -> str:
        return self.description_input.text()

    def accept(self):
        if self._check():
            super().accept()

    def _picker(self, classes: list[InflectionClass], picked: InflectionClass | None) -> QComboBox:
        picker = QComboBox(self)
        for inflection_class in classes:
            picker.addItem(class_text(inflection_class, self.language), inflection_class.id)
            if inflection_class is picked:
                picker.setCurrentIndex(picker.count() - 1)
        picker.currentIndexChanged.connect(self._check)
        return picker

    def _fill_into(self, picked: InflectionClass | None):
        # The Classes the picked one can merge into: the others of its Part of Speech.
        merged = self._picked(self.merged_picker)
        picked = picked or self._picked(self.into_picker)
        self.into_picker.blockSignals(True)
        self.into_picker.clear()
        if merged is not None:
            part_of_speech = self.language.grammar.get_part_of_speech(merged.part_of_speech_id)
            others = [c for c in self.language.grammar.inflection_classes_for(part_of_speech) if c is not merged] if part_of_speech else []
            for inflection_class in others:
                self.into_picker.addItem(class_text(inflection_class, self.language), inflection_class.id)
                if inflection_class is picked:
                    self.into_picker.setCurrentIndex(self.into_picker.count() - 1)
        self.into_picker.blockSignals(False)
        self._check()

    def _picked(self, picker: QComboBox) -> InflectionClass | None:
        id = picker.currentData()
        return self.language.grammar.get_inflection_class(id) if id is not None else None

    def _check(self) -> bool:
        # Say what's missing, and only let it be OK'd once the Classes can be used.
        if not hasattr(self, "error"):
            return False
        message = ""
        if self.kind is ChangeKind.ANALOGY:
            if self.model() is None:
                message = f"{self.language.name} has no Inflection Classes yet. Add them on the Grammar page."
        else:
            merged, into = self.merged(), self.into()
            if merged is None or into is None:
                message = f"{self.language.name} needs a Part of Speech with two Inflection Classes or more to merge them."
            else:
                try:
                    check_merge(merged, into)
                except ValueError as e:
                    message = str(e)
        self.error.setText(message)
        self.error.setVisible(bool(message))
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok) if hasattr(self, "buttons") else None
        if ok is not None:
            ok.setEnabled(not message)
        return not message

__all__ = ["ClassChangeDialog", "class_text"]
