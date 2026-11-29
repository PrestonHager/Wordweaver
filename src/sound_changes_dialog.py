# sound_changes_dialog.py

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QDropEvent
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLineEdit, QListWidget,
                             QListWidgetItem, QVBoxLayout, QWidget)

from category_change import CategoryChange, is_category_notation
from category_change_dialog import CategoryChangeBuilder, preview_category_change
from change_preview_dialog import PreviewDialog, TraceDialog
from descent import Descent
from grammaticalization import GrammaticalizationChange, is_grammaticalization_notation
from grammaticalization_dialog import GrammaticalizationBuilder, preview_grammaticalization
from language_change import REGULAR, LanguageChange, Scope
from scope_dialog import ScopeDialog, scope_text
from sound_change import NotationError, SoundChange
from sound_change_builder import SoundChangeBuilder
from theme import theme
from sound_change_catalog import CatalogEntry
from sound_change_catalog_dialog import SoundChangeCatalogDialog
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

class ChangeList(QListWidget):
    """A list of Changes you can drag into a new order. It says when a drag has moved one, so the dialog can save the new order."""

    dropped = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None=None):
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def dropEvent(self, event: QDropEvent | None):
        super().dropEvent(event)
        self.dropped.emit()

    def ids(self) -> list[int]:
        """The IDs of the Changes, in the order the list shows them."""
        items = (self.item(row) for row in range(self.count()))
        return [item.data(Qt.ItemDataRole.UserRole) for item in items if item is not None]

class SoundChangesDialog(QDialog):
    """Lists the Sound Changes on the links into a daughter Language and lets you add, edit, remove, reorder, and turn them off.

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

        # Then the Changes, in the order they run. Drag one to move it, and untick it to turn it off.
        self.list = ChangeList(self)
        self.list.setMinimumHeight(140)
        self.list.currentItemChanged.connect(self._on_picked)
        self.list.itemChanged.connect(self._on_switched)
        self.list.dropped.connect(self._on_dropped)
        theme.changed.connect(self._style_items)
        layout.addWidget(self.list)

        # Now the form: the notation, then the technical name and plain description.
        self.notation_input = QLineEdit(self)
        self.notation_input.setObjectName("IpaInput")
        self.notation_input.setPlaceholderText("Like p > b / V_V")
        self.notation_input.textChanged.connect(self._check_notation)
        self.notation_input.returnPressed.connect(self.save_change)
        # Build fills in the notation by asking plain questions, so it sits next to it, which keeps the button row narrow.
        notation_row = QHBoxLayout()
        notation_row.addWidget(self.notation_input, 1)
        self.builder_button = Button("Build", "wand-sparkles", tooltip="Build a Change by answering plain questions, no notation needed",
                                     parent=self)
        self.builder_button.clicked.connect(self.open_builder)
        notation_row.addWidget(self.builder_button)
        # Category Changes (#118) are built the same way, by picking what the daughter gains or loses.
        self.category_button = Button("Category", "list-plus", tooltip="Add or remove a Grammatical Category or Value, no notation needed",
                                      parent=self)
        self.category_button.clicked.connect(self.open_category_builder)
        notation_row.addWidget(self.category_button)
        # So is Grammaticalization (#119), by picking the word that becomes an Affix and what the Affix marks.
        self.affix_button = Button("Affix", "paperclip", tooltip="Turn a word into an Affix (Grammaticalization), no notation needed", parent=self)
        self.affix_button.clicked.connect(self.open_grammaticalization_builder)
        notation_row.addWidget(self.affix_button)
        layout.addLayout(notation_row)
        names = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like Lenition")
        names.addWidget(self.name_input, 1)
        self.description_input = QLineEdit(self)
        self.description_input.setPlaceholderText("Plain description, like a sound softens")
        names.addWidget(self.description_input, 2)
        layout.addLayout(names)
        # The Scope is picked in its own dialog, and saved as soon as it's picked.
        # Preview and Trace only look, so they sit with it, apart from the buttons that edit, which keeps both rows narrow.
        scope_row = QHBoxLayout()
        self.scope_label = label("", "muted", self)
        self.scope_label.setWordWrap(True)
        scope_row.addWidget(self.scope_label, 1)
        self.scope_button = Button("Scope", "funnel", "ghost", tooltip="Pick which Entries the Change applies to", parent=self)
        self.scope_button.clicked.connect(self.edit_scope)
        scope_row.addWidget(self.scope_button)
        self.preview_button = Button("Preview", "eye", "ghost", tooltip="See what the Change in the form would do to every Entry", parent=self)
        self.preview_button.clicked.connect(self.preview)
        scope_row.addWidget(self.preview_button)
        self.trace_button = Button("Trace", "history", "ghost", tooltip="Step one Entry through the Changes", parent=self)
        self.trace_button.clicked.connect(self.trace)
        scope_row.addWidget(self.trace_button)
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
        self.catalog_button = Button("From Catalog", "book-open", parent=self)
        self.catalog_button.setToolTip("Pick a common kind of sound change, like Lenition, and adjust its template")
        self.catalog_button.clicked.connect(self.open_catalog)
        buttons.addWidget(self.catalog_button)
        self.save_button = Button("Save Changes", "save", parent=self)
        self.save_button.clicked.connect(self.save_change)
        buttons.addWidget(self.save_button)
        self.up_button = Button(icon="arrow-up", tooltip="Run this Change earlier", parent=self)
        self.up_button.clicked.connect(lambda: self.move_change(-1))
        buttons.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Run this Change later", parent=self)
        self.down_button.clicked.connect(lambda: self.move_change(1))
        buttons.addWidget(self.down_button)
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
            if is_grammaticalization_notation(self.notation_input.text()):
                change = self.project.descents.add_grammaticalization(link, self.notation_input.text(), self.name_input.text(),
                                                                      self.description_input.text())
            elif is_category_notation(self.notation_input.text()):
                change = self.project.descents.add_category_change(link, self.notation_input.text(), self.name_input.text(),
                                                                   self.description_input.text())
            else:
                change = self.project.descents.add_sound_change(link, self.notation_input.text(), self.name_input.text(),
                                                                self.description_input.text())
        except NotationError as e:
            self._show_error(str(e))
            return
        self._refresh(change)

    def open_catalog(self):
        """Pick a kind of sound change from the catalog and add its template."""
        dialog = SoundChangeCatalogDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.picked is not None:
            self.add_from_catalog(dialog.picked)

    def add_from_catalog(self, entry: CatalogEntry):
        """Add a catalog entry's template Changes to the link, with its name and description, and pick the first one to edit.

        If the template can't be read for this parent, like when it has no Class labelled V, nothing's added.
        The template goes in the form instead, with what's wrong, so you can fix it and add it yourself.
        """
        link = self.link
        if link is None:
            return
        try:
            added = entry.add_to(self.project.descents, link)
        except NotationError as e:
            self._refresh(None)
            self.notation_input.setText(entry.changes[0])
            self.name_input.setText(entry.name)
            self.description_input.setText(entry.description)
            self._show_error(str(e))
            return
        self._refresh(added[0])

    def save_change(self):
        """Save the form into the picked Change, or add a new one if none is picked."""
        change = self.selected
        if not isinstance(change, (SoundChange, CategoryChange, GrammaticalizationChange)):
            self.add_change()
            return
        text = self.notation_input.text()
        try:
            # A Change keeps its kind, so a Sound Change can't be rewritten as a Category Change, or the other way around.
            if (isinstance(change, CategoryChange) != is_category_notation(text)
                    or isinstance(change, GrammaticalizationChange) != is_grammaticalization_notation(text)):
                raise NotationError("A Change keeps its kind. Remove it and add the new one instead")
            if isinstance(change, GrammaticalizationChange):
                self.project.descents.set_grammaticalization_notation(change, text)
            elif isinstance(change, CategoryChange):
                self.project.descents.set_category_notation(change, text)
            else:
                self.project.descents.set_notation(change, text)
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

    def open_builder(self):
        """Build a Change in plain language, starting from the picked Change or what's in the notation box, and save it."""
        link = self.link
        if link is None:
            return
        builder = SoundChangeBuilder(self.project, link, self.notation_input.text(), self)
        if builder.exec() == QDialog.DialogCode.Accepted and builder.rule() is not None:
            self.notation_input.setText(builder.notation())
            self.save_change()
        builder.deleteLater()

    def open_category_builder(self):
        """Build a Category Change by picking what to add or remove, starting from the picked one or the notation box, and save it."""
        link = self.link
        if link is None:
            return
        builder = CategoryChangeBuilder(self.project, link, self._place(), self.notation_input.text(), self)
        if builder.exec() == QDialog.DialogCode.Accepted:
            self.notation_input.setText(builder.notation())
            if isinstance(self.selected, CategoryChange):
                self.save_change()
            else:
                self.add_change()
        builder.deleteLater()

    def open_grammaticalization_builder(self):
        """Build a Grammaticalization by picking the word and what its Affix marks, starting from the picked one or the notation box, and save it."""
        link = self.link
        if link is None:
            return
        builder = GrammaticalizationBuilder(self.project, link, self._place(), self.notation_input.text(), self)
        if builder.exec() == QDialog.DialogCode.Accepted:
            self.notation_input.setText(builder.notation())
            if isinstance(self.selected, GrammaticalizationChange):
                self.save_change()
            else:
                self.add_change()
        builder.deleteLater()

    def _place(self) -> int | None:
        # Where Category and Grammaticalization notation is read: at the picked Change of that kind, or the end for a new one.
        changes = self.changes()
        grammatical = isinstance(self.selected, (CategoryChange, GrammaticalizationChange))
        return changes.index(self.selected) if grammatical and self.selected in changes else None

    def remove_change(self):
        if self.selected is None:
            return
        self.project.descents.remove_change(self.selected)
        self._refresh(None)

    def move_change(self, step: int):
        """Move the picked Change `step` places, so -1 runs it one Change earlier."""
        change = self.selected
        if change is None:
            return
        index = self.changes().index(change) + step
        if index < 0:
            return
        self.project.descents.move_change(change, index)
        self._refresh(change)

    def _on_switched(self, item: QListWidgetItem):
        # The box is the switch, so ticking it turns the Change on and unticking turns it off.
        change = self._change_for(item)
        if change is None:
            return
        enabled = item.checkState() == Qt.CheckState.Checked
        if enabled == change.enabled:
            return
        change.enabled = enabled
        self.list.blockSignals(True)
        self._style_item(item, change)
        self.list.blockSignals(False)

    def _on_dropped(self):
        # A drag moved a Change in the list, so put the link's Changes in the order the list shows now.
        changes = {change.id: change for change in self.changes()}
        for index, id in enumerate(self.list.ids()):
            change = changes.get(id)
            if change is not None:
                self.project.descents.move_change(change, index)
        # The dragged Change is the list's current one, so it stays picked.
        self._refresh(self._change_for(self.list.currentItem()) or self.selected)
    def preview(self):
        """Show what the notation in the form would do to every Entry: as an edit to the picked Change, or as a new one on the end."""
        link = self.link
        text = self.notation_input.text()
        if link is None:
            return
        if not text.strip():
            self._show_error("Write a Change to preview, like p > b / V_V")
            return
        if is_grammaticalization_notation(text):
            # A Grammaticalization makes an Affix and a rule, so its preview is the Grammar before and after it too.
            try:
                preview_grammaticalization(self.project, link, text, self._place(), self).exec()
            except NotationError as e:
                self._show_error(str(e))
            return
        if is_category_notation(text):
            # A Category Change only changes the Grammar, so its preview is the Grammar before and after it.
            try:
                preview_category_change(self.project, link, text, self._place(), self).exec()
            except NotationError as e:
                self._show_error(str(e))
            return
        try:
            if isinstance(self.selected, SoundChange):
                rows = self.project.descents.preview_change(self.selected, text)
            else:
                rows = self.project.descents.preview_notation(link, text)
        except NotationError as e:
            self._show_error(str(e))
            return
        PreviewDialog(self.project, link, text.strip(), rows, self).exec()

    def trace(self):
        """Step one of the parent's Entries through the link's Changes."""
        link = self.link
        if link is not None:
            TraceDialog(self.project, link, parent=self).exec()

    def _on_link_picked(self):
        link = self.link
        if link is not None:
            parent = self.project.descents.parent_of(link)
            self.help.setText(f"Write each one like p > b / V_V. Classes like V and C are {parent.name}'s, # is the edge of a word, "
                              "and ∅ (or 0) is nothing. Braces name syllable positions and Suprasegmentals, like k > x / {Coda}, "
                              "V > ə / {unstressed}, or V > {tone ˩} / _b. Category Changes add or remove a Grammatical Category or Value, "
                              "like +Value Number: dual (DU) or -Category Case. A Grammaticalization turns a word into an Affix, "
                              "like Grammaticalize ɡoɪŋ > suffix = Tense: +future (FUT). They run from top to bottom, each on what the ones before it made. "
                              "Drag a Change to run it earlier or later, and untick it to turn it off without removing it. "
                              f"Preview or Trace to see what they would do, and Recalculate {self.daughter.name} to make it so.")
        self._refresh(None)

    def _refresh(self, picked: LanguageChange | None):
        # Refill the list, keeping `picked` selected, and clear the form when nothing is.
        self.list.blockSignals(True)
        self.list.clear()
        for change in self.changes():
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, change.id)
            # Items can be dragged, but not dropped onto, so a drop always lands between two Changes.
            item.setFlags((item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsDragEnabled) & ~Qt.ItemFlag.ItemIsDropEnabled)
            self._style_item(item, change)
            self.list.addItem(item)
            if change is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self._pick(picked)

    def _style_item(self, item: QListWidgetItem, change: LanguageChange):
        # Changes that are off are greyed out and say so, so you can spot them at a glance. Any Scope that isn't plain Regular shows too.
        link = self.link
        item.setText(change_text(change, self.project.descents.parent_of(link) if link is not None else None))
        item.setCheckState(Qt.CheckState.Checked if change.enabled else Qt.CheckState.Unchecked)
        item.setForeground(QColor(theme.color("text" if change.enabled else "muted")))
        item.setToolTip("On. Untick to turn it off. Drag it to run it earlier or later." if change.enabled else
                        "Off, so Recalculation skips it. Tick to turn it back on.")

    def _style_items(self):
        # The theme changed, so recolor the items to match.
        self.list.blockSignals(True)
        for row in range(self.list.count()):
            item = self.list.item(row)
            change = self._change_for(item) if item is not None else None
            if item is not None and change is not None:
                self._style_item(item, change)
        self.list.blockSignals(False)

    def _change_for(self, item: QListWidgetItem | None) -> LanguageChange | None:
        id = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return next((c for c in self.changes() if c.id == id), None)

    def _on_picked(self, item: QListWidgetItem | None):
        self._pick(self._change_for(item))

    def _pick(self, change: LanguageChange | None):
        self.selected = change
        self.notation_input.blockSignals(True)
        self.notation_input.setText(change.notation if change is not None else "")
        self.notation_input.blockSignals(False)
        self.name_input.setText(change.name if change is not None else "")
        self.description_input.setText(change.description if change is not None else "")
        self.save_button.setEnabled(isinstance(change, (SoundChange, CategoryChange, GrammaticalizationChange)))
        self.remove_button.setEnabled(change is not None)
        changes = self.changes()
        index = changes.index(change) if change in changes else -1
        self.up_button.setEnabled(index > 0)
        self.down_button.setEnabled(0 <= index < len(changes) - 1)
        # A Category Change only changes the Grammar, so it has no Entries to pick.
        self.scope_button.setEnabled(change is not None and not isinstance(change, (CategoryChange, GrammaticalizationChange)))
        link = self.link
        if isinstance(change, GrammaticalizationChange):
            carries = link is not None and self.project.descents.grammar_link(self.daughter) is link
            self.scope_label.setText("Scope: the word it turns into an Affix." if carries else
                                     f"Scope: the word it turns into an Affix. Only {self.daughter.name}'s first link carries its Grammar, "
                                     "so no rule attaches the Affix here.")
        elif isinstance(change, CategoryChange):
            carries = link is not None and self.project.descents.grammar_link(self.daughter) is link
            self.scope_label.setText("Scope: the whole Grammar." if carries else
                                     f"Only {self.daughter.name}'s first link carries its Grammar, so this Change does nothing here.")
        elif change is not None and link is not None:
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
            if is_grammaticalization_notation(text):
                self.project.descents.read_grammaticalization_notation(link, text, self._place())
            elif is_category_notation(text):
                self.project.descents.read_category_notation(link, text, self._place())
            else:
                self.project.descents.read_notation(link, text)
        except NotationError as e:
            self._show_error(str(e))
            return
        self._show_error("")

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["ChangeList", "SoundChangesDialog", "change_text"]
