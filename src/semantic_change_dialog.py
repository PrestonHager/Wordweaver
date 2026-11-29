# semantic_change_dialog.py
#
# The editor for one Semantic Change, opened from the Sound Changes dialog: its kind, which Definition it changes,
# the new Definition in your own words, and what happens to the Concept Reference. It can preview the Change before saving it.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLineEdit, QSpinBox, QVBoxLayout, QWidget

from change_preview_dialog import PreviewDialog
from descent import Descent
from language_change import REGULAR
from lexicon import ConceptReference
from semantic_change import SemanticChange, SemanticKind, new_definition
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Project

# What happens to the changed Definition's Concept Reference, in the order the picker shows them.
CLEAR, KEEP, LINK = range(3)

def kind_text(kind: SemanticKind) -> str:
    """A kind with its technical name and plain description, like "Broadening: a word's meaning gets wider"."""
    return f"{kind.title}: {kind.description}" if kind.description else kind.title

def split_list(text: str, separator: str=";") -> list[str]:
    """Split what was typed into a list, like "dog; hound" into ["dog", "hound"], dropping blanks."""
    return [part.strip() for part in text.split(separator) if part.strip()]

class SemanticChangeDialog(QDialog):
    """Adds a Semantic Change to a link, or edits one, so the Entries in its Scope get a new Definition in your own words.

    Pass `change` to edit it, or `kind` and `index` for a new one. OK saves it into the Project and keeps it in `change`.
    The Scope is picked in the Sound Changes dialog, like for any Change, so a new one starts Regular.
    """

    def __init__(self, project: Project, descent: Descent, change: SemanticChange | None=None, kind: SemanticKind=SemanticKind.BROADENING,
                 index: int | None=None, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.descent = descent
        self.change = change
        self.index = index
        parent_language = project.descents.parent_of(descent)
        daughter = project.descents.daughter_of(descent)
        self.setWindowTitle("Edit Semantic Change" if change is not None else "Add Semantic Change")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        self.help = label(f"A Semantic Change gives words from {parent_language.name} a new meaning in {daughter.name}. "
                          "The kind names what happened, and the new Definition, written in your own words, is what the Entries end up with. "
                          "Pick its Scope in the Changes list, like Sporadic for one word or a Tag for a group of them.", "muted", self)
        self.help.setWordWrap(True)
        layout.addWidget(self.help)

        form = QFormLayout()
        # Each kind shows its technical name next to its plain description, so you learn the terms as you go.
        self.kind_picker = QComboBox(self)
        for k in SemanticKind:
            self.kind_picker.addItem(kind_text(k), int(k))
        form.addRow("Kind", self.kind_picker)
        self.position_input = QSpinBox(self)
        self.position_input.setRange(1, 99)
        self.position_input.setPrefix("Definition ")
        self.position_input.setToolTip("Which of each Entry's Definitions it changes. Most Entries only have one.")
        form.addRow("Changes", self.position_input)
        self.glosses_input = QLineEdit(self)
        self.glosses_input.setPlaceholderText("The new Glosses, like dog; hound")
        self.glosses_input.textChanged.connect(lambda: self._show_error(""))
        form.addRow("Glosses", self.glosses_input)
        self.terms_input = QLineEdit(self)
        self.terms_input.setPlaceholderText("Technical terms, if any, like inalienable")
        form.addRow("Terms", self.terms_input)
        self.description_input = QLineEdit(self)
        self.description_input.setPlaceholderText("What it means now, in your own words")
        form.addRow("Description", self.description_input)
        # The old Concept Reference is cleared by default, since the meaning no longer matches it.
        concept_row = QHBoxLayout()
        self.concept_picker = QComboBox(self)
        self.concept_picker.addItems(["Clear it", "Keep it", "Link to"])
        self.concept_picker.setToolTip("A changed meaning usually doesn't match its dictionary sense any more, so it's cleared unless you say so")
        self.concept_picker.currentIndexChanged.connect(self._on_concept_picked)
        concept_row.addWidget(self.concept_picker)
        self.concept_input = QLineEdit(self)
        self.concept_input.setPlaceholderText("Like oewn:oewn-02084071-n")
        concept_row.addWidget(self.concept_input, 1)
        form.addRow("Concept Reference", concept_row)
        layout.addLayout(form)

        preview_row = QHBoxLayout()
        preview_row.addStretch()
        self.preview_button = Button("Preview", "eye", "ghost", tooltip="See which Entries would mean something new", parent=self)
        self.preview_button.clicked.connect(self.preview)
        preview_row.addWidget(self.preview_button)
        layout.addLayout(preview_row)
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

        if change is not None:
            self._fill(change)
        else:
            self.kind_picker.setCurrentIndex(list(SemanticKind).index(kind))
        self._on_concept_picked()
        self.glosses_input.setFocus()
        self.setMinimumWidth(460)
        fit_to_screen(self, self.body, available=available)

    @property
    def kind(self) -> SemanticKind:
        return SemanticKind(self.kind_picker.currentData())

    def candidate(self) -> SemanticChange:
        """The Change the form describes, not on any link, for previewing and checking.

        :raises ValueError: If the form can't be a Semantic Change, like with no Gloss or a Concept Reference that can't be read.
        """
        definition = new_definition(split_list(self.glosses_input.text()), split_list(self.terms_input.text(), ","),
                                    self.description_input.text(), self._concept_reference())
        # A new one has ID 0, which is never handed out, and the Regular Scope it'll start with.
        id, scope = (self.change.id, self.change.scope) if self.change is not None else (0, REGULAR)
        return SemanticChange(id, self.kind, definition, self.position_input.value() - 1, self.concept_picker.currentIndex() == KEEP, scope=scope)

    def preview(self):
        """Show what the Change in the form would do to every Entry, in place of the one being edited or as a new one."""
        try:
            candidate = self.candidate()
        except ValueError as e:
            self._show_error(str(e))
            return
        descents = self.project.descents
        if self.change is not None:
            rows = descents.preview_change(self.change, candidate=candidate)
        else:
            rows = descents.preview_new_change(self.descent, candidate, self.index)
        PreviewDialog(self.project, self.descent, f"{self.kind.title} {candidate.notation}", rows, self).exec()

    def accept(self):
        """Save the form into the Change, or add it to the link, and close. If something's wrong, say so and stay open."""
        try:
            candidate = self.candidate()
        except ValueError as e:
            self._show_error(str(e))
            return
        definition = candidate.definition
        descents = self.project.descents
        try:
            if self.change is None:
                self.change = descents.add_semantic_change(self.descent, candidate.semantic_kind, definition.glosses, definition.terms,
                                                           definition.description, candidate.position, candidate.keeps_concept_reference,
                                                           definition.concept_reference, index=self.index)
            else:
                descents.set_semantic(self.change, candidate.semantic_kind, definition.glosses, definition.terms, definition.description,
                                      candidate.position, candidate.keeps_concept_reference, definition.concept_reference)
        except ValueError as e:
            self._show_error(str(e))
            return
        super().accept()

    def _fill(self, change: SemanticChange):
        definition = change.definition
        self.kind_picker.setCurrentIndex(list(SemanticKind).index(change.semantic_kind))
        self.position_input.setValue(change.position + 1)
        self.glosses_input.setText("; ".join(definition.glosses))
        self.terms_input.setText(", ".join(definition.terms))
        self.description_input.setText(definition.description)
        if change.keeps_concept_reference:
            self.concept_picker.setCurrentIndex(KEEP)
        elif definition.concept_reference is not None:
            self.concept_picker.setCurrentIndex(LINK)
            self.concept_input.setText(str(definition.concept_reference))

    def _concept_reference(self) -> ConceptReference | None:
        # The new Concept Reference to link, if "Link to" is picked.
        if self.concept_picker.currentIndex() != LINK:
            return None
        text = self.concept_input.text().strip()
        if not text:
            raise ValueError("Write the Concept Reference to link, like oewn:oewn-02084071-n, or pick Clear it")
        return ConceptReference.parse(text)

    def _on_concept_picked(self):
        self.concept_input.setEnabled(self.concept_picker.currentIndex() == LINK)
        self._show_error("")

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["SemanticChangeDialog", "kind_text", "split_list"]
