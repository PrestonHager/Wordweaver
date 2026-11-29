# sound_change_catalog_dialog.py

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from sound_change_catalog import CatalogEntry, catalog
from widgets import Button, DialogBody, available_size, fit_to_screen, label

class SoundChangeCatalogDialog(QDialog):
    """Lists the Change catalog, each kind of change with its technical name and plain description side by side.

    Picking one and pressing Add gives back that entry in `picked`. The Sound Changes dialog adds its template to the link,
    or opens a Semantic Change's editor, since you write its new Definition.
    """

    def __init__(self, parent: QWidget | None=None, entries: list[CatalogEntry] | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.entries = entries if entries is not None else catalog(None)
        self.setWindowTitle("Change Catalog")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        help = label("Pick a common kind of sound change to add it as a template, then adjust it to fit your Language. "
                     "The Semantic Changes at the end, like Broadening, give words a new meaning you write yourself.", "muted", self)
        help.setWordWrap(True)
        layout.addWidget(help)

        # The name and plain description go side by side, so you learn the terms as you go, with the template after them.
        self.list = QTreeWidget(self)
        self.list.setColumnCount(3)
        self.list.setHeaderLabels(["Change", "What it means", "Template"])
        self.list.setRootIsDecorated(False)
        self.list.setUniformRowHeights(True)
        self.list.setMinimumHeight(240)
        for entry in self.entries:
            self.list.addTopLevelItem(QTreeWidgetItem([entry.name, entry.description, entry.template]))
        for column in range(3):
            self.list.resizeColumnToContents(column)
        self.list.currentItemChanged.connect(self._on_picked)
        self.list.itemDoubleClicked.connect(self.accept)
        layout.addWidget(self.list)

        # Then what the picked one does, with an example and anything its template can't do yet.
        self.details = label("", None, self)
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        self.note = label("", "muted", self)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.buttons.addButton(self.add_button, QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self._on_picked(None)
        # Wide enough to show every column, as long as that fits on the screen.
        available = available if available is not None else available_size(self)
        columns = sum(self.list.columnWidth(column) for column in range(3)) + 48
        self.setMinimumWidth(min(max(560, columns), available.width()))
        fit_to_screen(self, self.body, available=available)

    @property
    def picked(self) -> CatalogEntry | None:
        """The catalog entry that's picked, if any."""
        item = self.list.currentItem()
        index = self.list.indexOfTopLevelItem(item) if item is not None else -1
        return self.entries[index] if 0 <= index < len(self.entries) else None

    def pick(self, name: str):
        """Pick the entry with a technical name, like Lenition."""
        for i, entry in enumerate(self.entries):
            if entry.name == name:
                self.list.setCurrentItem(self.list.topLevelItem(i))
                return

    def accept(self):
        if self.picked is not None:
            super().accept()

    def _on_picked(self, item: QTreeWidgetItem | None):
        entry = self.picked
        self.add_button.setEnabled(entry is not None)
        if entry is None:
            self.details.setText("")
            self.note.setText("")
            self.note.hide()
            return
        text = f"{entry.title}\n{entry.template}"
        if entry.example is not None:
            text += f"\n{entry.example_text}"
        self.details.setText(text)
        self.note.setText(entry.note)
        self.note.setVisible(bool(entry.note))

__all__ = ["SoundChangeCatalogDialog"]
