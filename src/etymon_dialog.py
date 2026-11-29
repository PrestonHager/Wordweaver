# etymon_dialog.py

from collections.abc import Iterable

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from borrow_dialog import SourceEntryPicker
from lexicon import Entry, EtymonKind
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language

# The kinds you can add by hand. Inherited Etymons follow Descent links, so only Recalculation adds them.
BORROWING_KINDS = (EtymonKind.LOANWORD, EtymonKind.CALQUE)

def borrowing_text(kind: EtymonKind, language: Language, earlier: Entry) -> str:
    """An Etymon as a line of text, from its kind and its earlier Entry, like "Borrowed as a Loanword from X: /kat/ 'cat'"."""
    how = "Inherited from" if kind is EtymonKind.INHERITED else f"Borrowed as a {kind} from"
    return f"{how} {language.name}: /{earlier.form}/ '{'; '.join(earlier.glosses)}'"

class AddEtymonDialog(QDialog):
    """Picks another Entry that an Entry came from, and whether it came as a Loanword or a Calque.

    Nothing changes until the Entry editor is saved, so this only says what was picked.
    """

    def __init__(self, sources: list[Language], exclude: Iterable[int]=(), parent: QWidget | None=None, available: QSize | None=None):
        """
        :param sources: list[Language]: The Languages it can come from, which are every other Language in the Project.
        :param exclude: Iterable[int]: The IDs of Entries that are already its Etymons, so they aren't listed again.
        """
        super().__init__(parent)
        self.kind: EtymonKind | None = None
        self.earlier: Entry | None = None
        self.language: Language | None = None
        self.setWindowTitle("Add Etymon")
        exclude = set(exclude)

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(label("Borrowed as a", None, self))
        self.kind_picker = QComboBox(self)
        for kind in BORROWING_KINDS:
            self.kind_picker.addItem(str(kind), kind)
        self.kind_picker.setToolTip("A Loanword takes the word itself, and a Calque builds its meaning from the borrower's own Morphemes")
        layout.addWidget(self.kind_picker)
        self.source_entry = SourceEntryPicker(sources, "from this word in", lambda entry: entry.id not in exclude, self)
        layout.addWidget(self.source_entry)
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.source_entry.picked_changed.connect(self._update_ok)
        self.source_entry.update_entries()
        self.setMinimumWidth(380)
        fit_to_screen(self, self.body, available=available)

    def _update_ok(self):
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(self.source_entry.picked() is not None)

    def accept(self):
        earlier = self.source_entry.picked()
        if earlier is None:
            return
        self.kind = self.kind_picker.currentData()
        self.earlier = earlier
        self.language = self.source_entry.source
        super().accept()

__all__ = ["AddEtymonDialog", "BORROWING_KINDS", "borrowing_text"]
