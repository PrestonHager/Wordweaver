# calque_dialog.py

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QListWidget, QPushButton, QVBoxLayout, QWidget

from borrow_dialog import SourceEntryPicker, form_problems
from descent import calque_form
from entry_editor import MorphemePicker, breakdown_text, morpheme_item_text
from ipa_input import IpaLineEdit
from lexicon import Entry, Form
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

class CalqueDialog(QDialog):
    """Picks an Entry from another Language and makes a Calque of it, built from the borrower's own Morphemes.

    The Form starts as the Morphemes' Forms joined in order, and can be changed before making the Calque.
    """

    def __init__(self, project: Project, borrower: Language, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.borrower = borrower
        self.calque: Entry | None = None
        self._morphemes: list[Entry] = []
        # The Morphemes the Form was last filled in from, to tell whether it's been changed by hand.
        self._shown: list[Entry] = []
        self.setWindowTitle("Make a Calque")

        # The fields go in a body that scrolls on a short screen, so the buttons below it always show.
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, the word whose meaning is being borrowed. A Calque doesn't take its Form, so even unfinished Entries are listed.
        self.source_entry = SourceEntryPicker([language for language in project.languages if language is not borrower],
                                              f"Make a Calque in {borrower.name} of a word from", parent=self)
        layout.addWidget(self.source_entry)

        # Then the borrower's own Morphemes that build it, in order, like a word's Morpheme breakdown.
        layout.addWidget(label(f"Built from these {borrower.name} Morphemes, in order", "muted", self))
        self.morpheme_list = QListWidget(self)
        self.morpheme_list.setMaximumHeight(110)
        layout.addWidget(self.morpheme_list)
        morpheme_buttons = QHBoxLayout()
        self.add_morpheme_button = QPushButton("Add Morpheme…", self)
        self.add_morpheme_button.clicked.connect(self.add_morpheme)
        morpheme_buttons.addWidget(self.add_morpheme_button)
        for text, slot in (("Remove", self.remove_morpheme), ("Move Up", lambda: self.move_morpheme(-1)),
                           ("Move Down", lambda: self.move_morpheme(1))):
            button = QPushButton(text, self)
            button.clicked.connect(slot)
            morpheme_buttons.addWidget(button)
        layout.addLayout(morpheme_buttons)
        self.no_morphemes = label(f"{borrower.name} has no Roots or Affixes yet. Make some with the Morpheme field in the Entry editor.", "muted", self)
        self.no_morphemes.setWordWrap(True)
        layout.addWidget(self.no_morphemes)
        self.breakdown_label = label("", None, self)
        self.breakdown_label.setWordWrap(True)
        layout.addWidget(self.breakdown_label)

        # Then the Form, which follows the Morphemes until it's changed by hand, and what it breaks.
        layout.addWidget(label("Form", "muted", self))
        self.form_input = IpaLineEdit(self)
        self.form_input.setPlaceholderText("Add the Morphemes it's built from")
        layout.addWidget(self.form_input)
        self.problems = label("", "error", self)
        self.problems.setWordWrap(True)
        layout.addWidget(self.problems)
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)

        # Finally, the buttons.
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Make Calque")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        # The updates need the buttons, so we only hook things up now.
        self.source_entry.picked_changed.connect(self._update_problems)
        self.form_input.textChanged.connect(self._update_problems)
        self.source_entry.update_entries()
        self._refresh_list(0)
        self.setMinimumWidth(380)
        fit_to_screen(self, self.body, available=available)

    def picked(self) -> Entry | None:
        """The Entry picked to make a Calque of."""
        return self.source_entry.picked()

    def morphemes(self) -> list[Entry]:
        """The borrower's Morphemes picked to build the Calque, in order."""
        return list(self._morphemes)

    def choices(self) -> list[Entry]:
        """Every Root and Affix in the borrower's Lexicon."""
        return self.borrower.lexicon.with_role()

    def add_morpheme(self):
        picker = MorphemePicker(self.choices(), self)
        if picker.exec() == QDialog.DialogCode.Accepted and picker.picked is not None:
            self._add(picker.picked)

    def _add(self, morpheme: Entry):
        self._morphemes.append(morpheme)
        self._refresh_list(len(self._morphemes) - 1)

    def remove_morpheme(self):
        row = self.morpheme_list.currentRow()
        if 0 <= row < len(self._morphemes):
            del self._morphemes[row]
            self._refresh_list(min(row, len(self._morphemes) - 1))

    def move_morpheme(self, step: int):
        row = self.morpheme_list.currentRow()
        if not (0 <= row < len(self._morphemes) and 0 <= row + step < len(self._morphemes)):
            return
        self._morphemes[row], self._morphemes[row + step] = self._morphemes[row + step], self._morphemes[row]
        self._refresh_list(row + step)

    def _refresh_list(self, row: int):
        # A Form typed by hand is kept, but one that just followed the old Morphemes follows the new ones.
        follows = self.form_input.text() == str(calque_form(self._shown))
        self._shown = list(self._morphemes)
        self.morpheme_list.clear()
        for morpheme in self._morphemes:
            self.morpheme_list.addItem(morpheme_item_text(morpheme))
        self.morpheme_list.setCurrentRow(row)
        has_choices = bool(self.choices())
        self.add_morpheme_button.setEnabled(has_choices)
        self.no_morphemes.setVisible(not has_choices)
        self.breakdown_label.setText(breakdown_text(self._morphemes))
        self.breakdown_label.setVisible(bool(self._morphemes))
        if follows:
            self.form_input.setText(str(calque_form(self._morphemes)))
        self._update_problems()

    def _update_problems(self):
        # Check the Form as it is in the field, so hand edits are checked too.
        form = self.form()
        lines = form_problems(form, self.borrower) if form is not None else []
        self.problems.setText("\n".join(lines))
        self.problems.setVisible(bool(lines))
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(self.picked() is not None and bool(self._morphemes) and form is not None and bool(form.phonemes))

    def form(self) -> Form | None:
        """The Form in the field, or None if it's blank."""
        text = self.form_input.text()
        return Form.parse(text, self.borrower.inventory.symbols) if text.strip() else None

    def accept(self):
        entry = self.picked()
        form = self.form()
        if entry is None or form is None or not self._morphemes:
            return
        self.calque = self.project.calque(entry, self.borrower, self._morphemes, form)
        super().accept()

__all__ = ["CalqueDialog"]
