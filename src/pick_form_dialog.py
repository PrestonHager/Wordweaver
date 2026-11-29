# pick_form_dialog.py

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QButtonGroup, QDialog, QDialogButtonBox, QRadioButton, QVBoxLayout, QWidget

from descent import Descents
from lexicon import Entry, Form
from widgets import DialogBody, fit_to_screen, label

def competing_options(descents: Descents, entry: Entry) -> list[tuple[Form, str]]:
    """Each different Form an Entry's parents give it, with the parents that give it, like (/kada/, "/kada/ from West").

    They're in the Entry's Etymon order, and parents that agree share one option.
    """
    by_form: dict[Form, list[str]] = {}
    for candidate in descents.competing_forms(entry):
        by_form.setdefault(candidate.form, []).append(descents.parent_of(candidate.descent).name)
    return [(form, f"/{form}/ from {' and '.join(names)}" if form.phonemes else f"(no Form) from {' and '.join(names)}")
            for form, names in by_form.items()]

def competing_text(descents: Descents, entry: Entry) -> str:
    """One line about an Entry's Competing Forms for the Lexicon page, or "" if its parents agree."""
    if not descents.has_competing_forms(entry):
        return ""
    options = "; ".join(text for _, text in competing_options(descents, entry))
    if descents.is_unpicked(entry):
        return f"Competing Forms: {options}. None picked yet, so it has the first one."
    return f"Competing Forms: {options}. Picked /{entry.form}/."

class PickFormDialog(QDialog):
    """Picks one of the Forms an inherited Entry's parents give it. Nothing changes here: the Lexicon page keeps the pick as an Exception."""

    def __init__(self, descents: Descents, entry: Entry, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.form: Form | None = None
        self.setWindowTitle("Pick a Form")
        exception = descents.exception_of(entry)
        picked = exception.form if exception is not None else None

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = label(f"The parents give '{'; '.join(entry.glosses) or '(no Gloss)'}' different Forms. "
                      "Pick the one it keeps. Recalculating keeps your pick, and you can remove it on the Lexicon page to pick again.", "muted", self)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.group = QButtonGroup(self)
        self.options: list[tuple[QRadioButton, Form]] = []
        for form, text in competing_options(descents, entry):
            button = QRadioButton(text, self)
            button.setChecked(form == picked)
            self.group.addButton(button)
            layout.addWidget(button)
            self.options.append((button, form))
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.group.buttonToggled.connect(self._update_ok)
        self._update_ok()
        self.setMinimumWidth(380)
        fit_to_screen(self, self.body, available=available)

    def picked(self) -> Form | None:
        return next((form for button, form in self.options if button.isChecked()), None)

    def _update_ok(self):
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(self.picked() is not None)

    def accept(self):
        form = self.picked()
        if form is None:
            return
        self.form = form
        super().accept()

__all__ = ["PickFormDialog", "competing_options", "competing_text"]
