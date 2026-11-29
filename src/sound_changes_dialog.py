# sound_changes_dialog.py

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout,
                             QWidget)

from descent import Descent
from language_change import REGULAR, LanguageChange, Scope
from scope_dialog import ScopeDialog, scope_text
from sound_change import NotationError, SoundChange
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

def change_text(change: LanguageChange, parent: Language | None=None) -> str:
    """One Change as a line in a list, like "p > b / V_V   Lenition: a sound softens", with "(off)" when it's turned off.

    Given the link's parent, it also shows a Scope that isn't plain Regular, like "[Sporadic: 2 Entries · verb]".
    """
    text = change.notation
    about = ": ".join(part for part in (change.name, change.description) if part)
    if about:
        text += f"   {about}"
    if parent is not None and change.scope != REGULAR:
        text += f"   [{scope_text(change.scope, parent)}]"
    if not change.enabled:
        text += "   (off)"
    return text

class SoundChangesDialog(QDialog):
    """Lists the Sound Changes on the links into a daughter Language and lets you add, edit, and remove them.

    Edits go straight into the Project. The daughter only changes when it's Recalculated.
    """

    def __init__(self, project: Project, daughter: Language, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.daughter = daughter
        self.links = project.descents.links_into(daughter)
        self.selected: LanguageChange | None = None
        self.setWindowTitle(f"Sound Changes into {daughter.name}")

        # The fields go in a body that scrolls on a short screen, so the buttons below it always show.
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, which parent's link, when there's more than one.
        self.link_picker = QComboBox(self)
        for descent in self.links:
            self.link_picker.addItem(f"From {project.descents.parent_of(descent).name}", descent.id)
        self.link_picker.setVisible(len(self.links) > 1)
        self.link_picker.currentIndexChanged.connect(self._on_link_picked)
        layout.addWidget(self.link_picker)
        self.help = label("", "muted", self)
        self.help.setWordWrap(True)
        layout.addWidget(self.help)

        # Then the Changes, in the order they run.
        self.list = QListWidget(self)
        self.list.setMinimumHeight(140)
        self.list.currentItemChanged.connect(self._on_picked)
        layout.addWidget(self.list)

        # Now the form: the notation, then the technical name and plain description.
        self.notation_input = QLineEdit(self)
        self.notation_input.setObjectName("IpaInput")
        self.notation_input.setPlaceholderText("Like p > b / V_V")
        self.notation_input.textChanged.connect(self._check_notation)
        self.notation_input.returnPressed.connect(self.save_change)
        layout.addWidget(self.notation_input)
        names = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like Lenition")
        names.addWidget(self.name_input, 1)
        self.description_input = QLineEdit(self)
        self.description_input.setPlaceholderText("Plain description, like a sound softens")
        names.addWidget(self.description_input, 2)
        layout.addLayout(names)
        # The Scope is picked in its own dialog, and saved as soon as it's picked.
        scope_row = QHBoxLayout()
        self.scope_label = label("", "muted", self)
        scope_row.addWidget(self.scope_label, 1)
        self.scope_button = Button("Scope", "funnel", "ghost", tooltip="Pick which Entries the Change applies to", parent=self)
        self.scope_button.clicked.connect(self.edit_scope)
        scope_row.addWidget(self.scope_button)
        layout.addLayout(scope_row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)

        # Then the buttons for the Change.
        buttons = QHBoxLayout()
        self.add_button = Button("Add Change", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_change)
        buttons.addWidget(self.add_button)
        self.save_button = Button("Save Changes", "save", parent=self)
        self.save_button.clicked.connect(self.save_change)
        buttons.addWidget(self.save_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_change)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close.rejected.connect(self.reject)
        outer.addWidget(close)
        self._on_link_picked()
        # Start in the notation box, so the list doesn't pick its first Change as soon as it gets focus.
        self.notation_input.setFocus()
        self.setMinimumWidth(460)
        fit_to_screen(self, self.body, available=available)

    @property
    def link(self) -> Descent | None:
        """The link whose Changes are showing."""
        index = self.link_picker.currentIndex()
        return self.links[index] if 0 <= index < len(self.links) else None

    def changes(self) -> list[LanguageChange]:
        link = self.link
        return self.project.descents.changes(link) if link is not None else []

    def add_change(self):
        link = self.link
        if link is None:
            return
        try:
            change = self.project.descents.add_sound_change(link, self.notation_input.text(), self.name_input.text(), self.description_input.text())
        except NotationError as e:
            self._show_error(str(e))
            return
        self._refresh(change)

    def save_change(self):
        """Save the form into the picked Change, or add a new one if none is picked."""
        change = self.selected
        if not isinstance(change, SoundChange):
            self.add_change()
            return
        try:
            self.project.descents.set_notation(change, self.notation_input.text())
        except NotationError as e:
            self._show_error(str(e))
            return
        change.name = self.name_input.text()
        change.description = self.description_input.text()
        self._refresh(change)

    def edit_scope(self):
        """Open the Scope dialog for the picked Change, and save the Scope if it's OK'd."""
        change, link = self.selected, self.link
        if change is None or link is None:
            return
        dialog = ScopeDialog(self.project.descents.parent_of(link), change.scope, self)
        if dialog.exec() == ScopeDialog.DialogCode.Accepted:
            self.set_scope(dialog.scope())

    def set_scope(self, scope: Scope):
        """Give the picked Change a new Scope."""
        if self.selected is None:
            return
        self.project.descents.set_scope(self.selected, scope)
        self._refresh(self.selected)

    def remove_change(self):
        if self.selected is None:
            return
        self.project.descents.remove_change(self.selected)
        self._refresh(None)

    def _on_link_picked(self):
        link = self.link
        if link is not None:
            parent = self.project.descents.parent_of(link)
            self.help.setText(f"Write each one like p > b / V_V. Classes like V and C are {parent.name}'s, # is the edge of a word, "
                              "and ∅ (or 0) is nothing. They run from top to bottom, each on what the ones before it made. "
                              f"Recalculate {self.daughter.name} to see what they do to its Entries.")
        self._refresh(None)

    def _refresh(self, picked: LanguageChange | None):
        # Refill the list, keeping `picked` selected, and clear the form when nothing is.
        self.list.blockSignals(True)
        self.list.clear()
        parent = self.project.descents.parent_of(self.link) if self.link is not None else None
        for change in self.changes():
            item = QListWidgetItem(change_text(change, parent))
            item.setData(Qt.ItemDataRole.UserRole, change.id)
            self.list.addItem(item)
            if change is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self._pick(picked)

    def _on_picked(self, item: QListWidgetItem | None):
        id = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        self._pick(next((c for c in self.changes() if c.id == id), None))

    def _pick(self, change: LanguageChange | None):
        self.selected = change
        self.notation_input.blockSignals(True)
        self.notation_input.setText(change.notation if change is not None else "")
        self.notation_input.blockSignals(False)
        self.name_input.setText(change.name if change is not None else "")
        self.description_input.setText(change.description if change is not None else "")
        self.save_button.setEnabled(isinstance(change, SoundChange))
        self.remove_button.setEnabled(change is not None)
        self.scope_button.setEnabled(change is not None)
        link = self.link
        if change is not None and link is not None:
            self.scope_label.setText(f"Scope: {scope_text(change.scope, self.project.descents.parent_of(link))}")
        else:
            self.scope_label.setText("Scope: Regular. Add the Change first to pick its Scope.")
        self._show_error("")

    def _check_notation(self, text: str):
        # Say what's wrong as it's typed, but not while the box is still empty.
        link = self.link
        if link is None or not text.strip():
            self._show_error("")
            return
        try:
            self.project.descents.read_notation(link, text)
        except NotationError as e:
            self._show_error(str(e))
            return
        self._show_error("")

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["SoundChangesDialog", "change_text"]
