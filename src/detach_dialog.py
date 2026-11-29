# detach_dialog.py
#
# Asks before detaching a daughter from one of its parents, and says what detaching will do.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from descent import Descent, DetachReport
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

def _count(n: int, noun: str, plural: str | None=None) -> str:
    return f"{n} {noun if n == 1 else plural or noun + 's'}"

def detach_text(parent: Language, daughter: Language, plan: DetachReport) -> str:
    """What detaching `daughter` from `parent` will do, in a few plain sentences, from detach_plan."""
    entries = _count(len(plan.ordinary), "inherited Entry", "inherited Entries")
    lines = [f"{entries} from {parent.name} will become ordinary Entries that you edit by hand. They keep their Forms, "
             f"and Recalculating {daughter.name} won't change them, so later edits to {parent.name} won't flow down."]
    if plan.folded:
        lines.append(f"{_count(len(plan.folded), 'Exception')} will be folded into {'its Entry' if len(plan.folded) == 1 else 'their Entries'}.")
    if plan.irregular_forms:
        lines.append(f"{_count(plan.irregular_forms, 'Irregular Form')} from Recalculation will become hand-made.")
    gone = [text for n, text in ((plan.changes, _count(plan.changes, "Change")), (plan.stages, _count(plan.stages, "Stage"))) if n]
    if gone:
        lines.append(f"The link's {' and '.join(gone)} will be removed.")
    lines.append("Their Etymons stay, so you can still see where they came from.")
    return " ".join(lines)

class DetachDialog(QDialog):
    """Asks which parent to detach a daughter from, when it has more than one, and says what that will do.

    It doesn't change anything itself: once it's accepted, `descent` is the link to pass to Descents.detach.
    """

    def __init__(self, project: Project, daughter: Language, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.daughter = daughter
        self.links = project.descents.links_into(daughter)
        self.setWindowTitle(f"Detach {daughter.name}")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        # First, which parent, when there's more than one.
        self.link_picker = QComboBox(self)
        for descent in self.links:
            self.link_picker.addItem(f"From {project.descents.parent_of(descent).name}", descent.id)
        self.link_picker.setVisible(len(self.links) > 1)
        self.link_picker.currentIndexChanged.connect(self._update_text)
        layout.addWidget(self.link_picker)
        # Then what that will do.
        self.text = label("", None, self)
        self.text.setWordWrap(True)
        layout.addWidget(self.text)
        note = label("This can't be undone, but you can add the parent again and Recalculate to get new inherited Entries.", "muted", self)
        note.setWordWrap(True)
        layout.addWidget(note)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        self.detach_button = Button("Detach", "unlink", "danger", parent=self)
        buttons.addButton(self.detach_button, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        self._update_text()
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    @property
    def descent(self) -> Descent | None:
        """The link picked to detach, or None if the daughter has no parents."""
        index = self.link_picker.currentIndex()
        return self.links[index] if 0 <= index < len(self.links) else None

    def _update_text(self):
        descent = self.descent
        if descent is None:
            self.text.setText(f"{self.daughter.name} doesn't descend from any Language.")
            self.detach_button.setEnabled(False)
            return
        descents = self.project.descents
        self.text.setText(detach_text(descents.parent_of(descent), self.daughter, descents.detach_plan(descent)))
        self.detach_button.setEnabled(True)

__all__ = ["DetachDialog", "detach_text"]
