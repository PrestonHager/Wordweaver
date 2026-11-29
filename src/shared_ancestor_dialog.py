# shared_ancestor_dialog.py
#
# Shows a suggested shared ancestor for a parent's daughters: which Changes they share, and what accepting it does.
# It doesn't change anything itself. Once it's accepted, the window calls Project.add_shared_ancestor with `suggestion` and `name`.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLineEdit, QListWidget, QVBoxLayout, QWidget

from shared_ancestor import SharedAncestor, suggested_name, suggestion_text
from sound_changes_dialog import change_text
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

def _names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

def ancestor_text(project: Project, suggestion: SharedAncestor, name: str) -> str:
    """What accepting a suggestion does, in a few plain sentences."""
    descents = project.descents
    parent = suggestion.parent.name
    name = name.strip() or "the new Language"
    daughters = _names([descents.daughter_of(link).name for link in suggestion.links])
    changes = "this Change" if suggestion.count == 1 else f"these {suggestion.count} Changes"
    return (f"{name} goes between {parent} and {daughters}. The link from {parent} to {name} gets {changes}, "
            f"and each daughter's link keeps the Changes after them, in the same order. Exceptions stay with their daughters. "
            f"The daughters then show out of date. Recalculating them gives the same Forms.")

class SharedAncestorDialog(QDialog):
    """Shows the shared ancestors suggested for a parent's daughters, one at a time, with the Changes they share and a name for it.

    Nothing changes until it's accepted: then `suggestion` and `name` are what to pass to Project.add_shared_ancestor.
    """

    def __init__(self, project: Project, parent_language: Language, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.parent_language = parent_language
        self.suggestions = project.shared_ancestors(parent_language)
        self.setWindowTitle(f"Shared ancestor for {parent_language.name}'s daughters")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        # First, which suggestion, when there's more than one.
        self.picker = QComboBox(self)
        for suggestion in self.suggestions:
            self.picker.addItem(suggestion_text(project.descents, suggestion))
        self.picker.setVisible(len(self.suggestions) > 1)
        self.picker.currentIndexChanged.connect(self._update)
        layout.addWidget(self.picker)
        # Then the shared Changes.
        self.heading = label("", None, self)
        self.heading.setWordWrap(True)
        layout.addWidget(self.heading)
        self.changes = QListWidget(self)
        layout.addWidget(self.changes)
        # Then the new Language's name, and what accepting does.
        layout.addWidget(label("Name of the new Language", "muted", self))
        self.name_edit = QLineEdit(self)
        self.name_edit.textChanged.connect(self._update_text)
        layout.addWidget(self.name_edit)
        self.text = label("", "muted", self)
        self.text.setWordWrap(True)
        layout.addWidget(self.text)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        self.accept_button = Button("Add ancestor", "git-fork", "primary", parent=self)
        buttons.addButton(self.accept_button, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        self._update()
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    @property
    def suggestion(self) -> SharedAncestor | None:
        """The suggestion picked, or None if there are none."""
        index = self.picker.currentIndex()
        return self.suggestions[index] if 0 <= index < len(self.suggestions) else None

    @property
    def name(self) -> str:
        """The name typed for the new Language."""
        return self.name_edit.text().strip()

    def _update(self):
        suggestion = self.suggestion
        self.changes.clear()
        if suggestion is None:
            self.heading.setText(f"None of {self.parent_language.name}'s daughters start with the same Changes.")
            self.name_edit.setText("")
            self._update_text()
            return
        descents = self.project.descents
        self.heading.setText(f"{suggestion_text(descents, suggestion)} from {suggestion.parent.name}:")
        for change in suggestion.changes:
            self.changes.addItem(change_text(change, suggestion.parent))
        # The list is as tall as its Changes, up to eight rows, and scrolls after that.
        rows = min(max(len(suggestion.changes), 2), 8)
        self.changes.setFixedHeight(rows * max(self.changes.sizeHintForRow(0), 1) + 2 * self.changes.frameWidth() + 8)
        self.name_edit.setText(suggested_name(descents, suggestion))
        self._update_text()

    def _update_text(self):
        suggestion = self.suggestion
        self.text.setText(ancestor_text(self.project, suggestion, self.name_edit.text()) if suggestion is not None else "")
        self.accept_button.setEnabled(suggestion is not None and bool(self.name))

__all__ = ["SharedAncestorDialog", "ancestor_text"]
