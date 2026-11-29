# borrow_dialog.py

from collections.abc import Callable

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from ipa_input import IpaLineEdit
from lexicon import Entry, Form, SearchField, check_form
from loanwords import Adaptation, adapt
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

def form_problems(form: Form, language: Language) -> list[str]:
    """What a Form breaks in a Language, as lines of text: sounds its Phoneme Inventory doesn't have, and its Phonotactics."""
    check = check_form(form, language.inventory.symbols)
    lines = [f"/{symbol}/ isn't in {language.name}'s Phoneme Inventory." for symbol in check.unknown]
    lines += [f"{text} isn't an IPA consonant or vowel." for text in check.invalid]
    lines += [violation.message for violation in language.phonotactics.check(form)]
    return lines

class SourceEntryPicker(QWidget):
    """Picks a Language other than the borrower, then one of its Entries, with a Gloss search like the Lexicon page's.

    The Borrow and Calque dialogs and the Entry editor's Add Etymon dialog all pick the source Entry with this.
    """

    picked_changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, sources: list[Language], prompt: str, keep: Callable[[Entry], bool] | None=None, parent: QWidget | None=None):
        """
        :param sources: list[Language]: The Languages to pick from, in order.
        :param prompt: str: What goes above the Language picker, like "Borrow a word into X from".
        :param keep: Callable[[Entry], bool] | None: Which Entries to list. Every Entry is listed without it.
        """
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.sources = sources
        self.keep = keep
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        # First, the Language to take a word from.
        layout.addWidget(label(prompt, None, self))
        self.source_picker = QComboBox(self)
        for language in self.sources:
            self.source_picker.addItem(language.name, language.id)
        layout.addWidget(self.source_picker)
        self.no_sources = label("There's no other Language to borrow from. Add one on the Overview.", "muted", self)
        self.no_sources.setWordWrap(True)
        layout.addWidget(self.no_sources)
        # Then its Entries.
        self.search_box = QLineEdit(self)
        self.search_box.setPlaceholderText("Search Glosses")
        self.search_box.setClearButtonEnabled(True)
        layout.addWidget(self.search_box)
        self.entry_list = QListWidget(self)
        self.entry_list.setMinimumHeight(140)
        layout.addWidget(self.entry_list)
        self.source_picker.currentIndexChanged.connect(self.update_entries)
        self.search_box.textChanged.connect(self.update_entries)
        self.entry_list.currentItemChanged.connect(lambda *_: self.picked_changed.emit())

    @property
    def source(self) -> Language | None:
        """The Language picked to take a word from."""
        id = self.source_picker.currentData()
        return next((language for language in self.sources if language.id == id), None)

    def picked(self) -> Entry | None:
        """The Entry picked."""
        item = self.entry_list.currentItem()
        source = self.source
        if item is None or source is None:
            return None
        return source.lexicon.get(item.data(Qt.ItemDataRole.UserRole))

    def update_entries(self):
        """List the picked Language's Entries again, and pick the first one."""
        source = self.source
        self.source_picker.setVisible(bool(self.sources))
        self.no_sources.setVisible(not self.sources)
        self.entry_list.blockSignals(True)
        self.entry_list.clear()
        if source is not None:
            for entry in source.lexicon.search(self.search_box.text(), SearchField.GLOSS):
                if self.keep is not None and not self.keep(entry):
                    continue
                item = QListWidgetItem(f"/{entry.form}/  {'; '.join(entry.glosses)}")
                item.setData(Qt.ItemDataRole.UserRole, entry.id)
                self.entry_list.addItem(item)
        if self.entry_list.count():
            self.entry_list.setCurrentRow(0)
        self.entry_list.blockSignals(False)
        self.picked_changed.emit()

class BorrowDialog(QDialog):
    """Picks an Entry from another Language and borrows it as a Loanword, with its Form adapted to the borrower.

    The adapted Form can be changed before borrowing, and it's checked against the borrower's Phonotactics as you type.
    A Loanword that follows its source keeps the adapted Form, since each Recalculation adapts the source's Form again.
    """

    def __init__(self, project: Project, borrower: Language, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.borrower = borrower
        self.borrowed: Entry | None = None
        self.adaptation: Adaptation | None = None
        self.setWindowTitle("Borrow a Loanword")

        # The fields go in a body that scrolls on a short screen, so the buttons below it always show.
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, the Language and the Entry to borrow. Unfinished Entries have no Form to borrow, so they're left out.
        self.source_entry = SourceEntryPicker([language for language in project.languages if language is not borrower],
                                              f"Borrow a word into {borrower.name} from", lambda entry: not entry.is_unfinished, self)
        layout.addWidget(self.source_entry)
        self.sources = self.source_entry.sources
        self.no_sources = self.source_entry.no_sources
        self.search_box = self.source_entry.search_box
        self.entry_list = self.source_entry.entry_list

        # Then the adapted Form, which can be changed, and what the adaptation did to it.
        layout.addWidget(label("Form", "muted", self))
        self.form_input = IpaLineEdit(self)
        self.form_input.setPlaceholderText("Pick a word to borrow")
        layout.addWidget(self.form_input)
        self.steps = label("", "muted", self)
        self.steps.setWordWrap(True)
        layout.addWidget(self.steps)
        # Anything the Form still breaks shows here, so you can fix it by hand.
        self.problems = label("", "error", self)
        self.problems.setWordWrap(True)
        layout.addWidget(self.problems)
        self.follow_box = QCheckBox("Follow source", self)
        self.follow_box.setToolTip("Recalculating this Language updates the Loanword from its source, adapting the Form again")
        self.follow_box.toggled.connect(self._update_follow)
        layout.addWidget(self.follow_box)
        self.follow_note = label("When the source changes, Recalculating updates this Loanword. Editing it by hand later stops that.", "muted", self)
        self.follow_note.setWordWrap(True)
        self.follow_note.hide()
        layout.addWidget(self.follow_note)
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)

        # Finally, the buttons.
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Borrow")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        # The updates need the buttons, so we only hook things up now.
        self.source_entry.picked_changed.connect(self._update_adaptation)
        self.form_input.textChanged.connect(self._update_problems)
        self.source_entry.update_entries()
        self.setMinimumWidth(380)
        fit_to_screen(self, self.body, available=available)

    @property
    def source(self) -> Language | None:
        """The Language picked to borrow from."""
        return self.source_entry.source

    def picked(self) -> Entry | None:
        """The Entry picked to borrow."""
        return self.source_entry.picked()

    def _update_adaptation(self):
        # Adapt the picked Entry's Form, and put the result in the Form field for any changes.
        entry = self.picked()
        self.adaptation = adapt(entry.form, self.borrower.phonotactics) if entry is not None else None
        if self.adaptation is None:
            self.steps.setText("")
            self.form_input.setText("")
        else:
            changes = "; ".join(self.adaptation.steps)
            self.steps.setText(f"From /{self.adaptation.source}/: {changes}." if changes else
                               f"/{self.adaptation.source}/ already fits {self.borrower.name}.")
            self.form_input.setText(str(self.adaptation.form))
        self.steps.setVisible(bool(self.steps.text()))
        self._update_follow()

    def _update_follow(self):
        # A followed Loanword's Form is what the adaptation makes, so the field goes back to that and can't be edited.
        follows = self.follow_box.isChecked()
        self.follow_note.setVisible(follows)
        self.form_input.setReadOnly(follows)
        if follows and self.adaptation is not None and self.form_input.text() != str(self.adaptation.form):
            self.form_input.setText(str(self.adaptation.form))
        self._update_problems()

    def _update_problems(self):
        # Check the Form as it is in the field, so hand edits are checked too.
        form = self.form()
        lines = form_problems(form, self.borrower) if form is not None else []
        if lines and self.adaptation is not None and not self.adaptation.ok and str(form) == str(self.adaptation.form):
            # The repair couldn't make it fit, so say so, and that the Form can be fixed by hand.
            lines.insert(0, f"This couldn't be made to fit {self.borrower.name}'s Phonotactics. You can edit the Form above.")
        self.problems.setText("\n".join(lines))
        self.problems.setVisible(bool(lines))
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(self.picked() is not None and form is not None and bool(form.phonemes))

    def form(self) -> Form | None:
        """The Form in the field, or None if it's blank."""
        text = self.form_input.text()
        return Form.parse(text, self.borrower.inventory.symbols) if text.strip() else None

    def accept(self):
        entry = self.picked()
        form = self.form()
        if entry is None or form is None:
            return
        self.borrowed = self.project.borrow(entry, self.borrower, form, self.follow_box.isChecked())
        super().accept()

__all__ = ["BorrowDialog", "SourceEntryPicker", "form_problems"]
