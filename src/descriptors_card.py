# descriptors_card.py
#
# Editing Descriptors, the named values like Era or Region that the user adds to a Language or a Script (see descriptors.py).
# The same card is on the Scripts page, for the picked Script, and in a Language's Details dialog.

from PyQt6.QtCore import QSize, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLineEdit, QPlainTextEdit, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from descriptors import Descriptors
from widgets import Button, Card, DialogBody, fit_to_screen, label
from wordweaver_project import Language

class DescriptorsCard(Card):
    """A list of Descriptors to add to, rename, edit, reorder and take from. It changes the Descriptors it's given straight away."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None, how_to: str = ""):
        super().__init__(parent)
        self.descriptors: Descriptors | None = None

        title_row = QHBoxLayout()
        title_row.addWidget(label("DESCRIPTORS", "section", self))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        self.how_to = label(how_to or "Add your own details, like Era or Region, each with a name and a value. "
                            "Exports and generated docs show them in this order.", "muted", self)
        self.how_to.setWordWrap(True)
        self.content.addWidget(self.how_to)

        self.table = QTableWidget(0, 2, self)
        self.table.setHorizontalHeaderLabels(["Name", "Value"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(120)
        vertical = self.table.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_picked)
        self.content.addWidget(self.table)

        row = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like Era")
        self.name_input.returnPressed.connect(self.add_descriptor)
        row.addWidget(self.name_input, 1)
        self.value_input = QLineEdit(self)
        self.value_input.setPlaceholderText("Value, like Bronze Age")
        self.value_input.returnPressed.connect(self.add_descriptor)
        row.addWidget(self.value_input, 2)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_descriptor)
        row.addWidget(self.add_button)
        self.content.addLayout(row)
        row = QHBoxLayout()
        self.update_button = Button("Update", "pencil", tooltip="Give the picked Descriptor this name and value", parent=self)
        self.update_button.clicked.connect(self.update_descriptor)
        row.addWidget(self.update_button)
        self.up_button = Button(icon="arrow-up", tooltip="Move this Descriptor earlier", parent=self)
        self.up_button.clicked.connect(lambda: self.move_descriptor(-1))
        row.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Move this Descriptor later", parent=self)
        self.down_button.clicked.connect(lambda: self.move_descriptor(1))
        row.addWidget(self.down_button)
        row.addStretch()
        self.remove_button = Button("Remove", "trash-2", "danger", tooltip="Take this Descriptor off", parent=self)
        self.remove_button.clicked.connect(self.remove_descriptor)
        row.addWidget(self.remove_button)
        self.content.addLayout(row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        self.set_descriptors(None)

    def set_descriptors(self, descriptors: Descriptors | None):
        self.descriptors = descriptors
        self.name_input.clear()
        self.value_input.clear()
        self._show_error(None)
        self.refresh()

    def refresh(self, pick: int | None = None):
        descriptors = list(self.descriptors) if self.descriptors is not None else []
        self.count.setText(str(len(descriptors)))
        self.table.blockSignals(True)
        self.table.setRowCount(len(descriptors))
        for row, descriptor in enumerate(descriptors):
            self.table.setItem(row, 0, QTableWidgetItem(descriptor.name))
            self.table.setItem(row, 1, QTableWidgetItem(descriptor.value))
        self.table.clearSelection()
        if pick is not None and 0 <= pick < len(descriptors):
            self.table.selectRow(pick)
        self.table.blockSignals(False)
        self._update_buttons()

    def picked(self) -> int | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() is not None else []  # pyright: ignore[reportOptionalMemberAccess]  Checked.
        return rows[0].row() if rows else None

    def _on_picked(self):
        index = self.picked()
        if index is not None and self.descriptors is not None:
            descriptor = self.descriptors[index]
            self.name_input.setText(descriptor.name)
            self.value_input.setText(descriptor.value)
        self._show_error(None)
        self._update_buttons()

    def _update_buttons(self):
        has = self.descriptors is not None
        index = self.picked()
        count = len(self.descriptors) if self.descriptors is not None else 0
        for widget in (self.name_input, self.value_input, self.add_button):
            widget.setEnabled(has)
        self.update_button.setEnabled(index is not None)
        self.remove_button.setEnabled(index is not None)
        self.up_button.setEnabled(index is not None and index > 0)
        self.down_button.setEnabled(index is not None and index < count - 1)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(bool(message))

    def add_descriptor(self):
        if self.descriptors is None:
            return
        try:
            self.descriptors.add(self.name_input.text(), self.value_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self.name_input.clear()
        self.value_input.clear()
        self.name_input.setFocus()
        self.refresh()
        self._show_error(None)
        self.changed.emit()

    def update_descriptor(self):
        index = self.picked()
        if self.descriptors is None or index is None:
            return
        try:
            self.descriptors.set(index, self.name_input.text(), self.value_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self.refresh(index)
        self.changed.emit()

    def move_descriptor(self, step: int):
        index = self.picked()
        if self.descriptors is None or index is None:
            return
        self.descriptors.move(index, index + step)
        self.refresh(max(0, min(index + step, len(self.descriptors) - 1)))
        self.changed.emit()

    def remove_descriptor(self):
        index = self.picked()
        if self.descriptors is None or index is None:
            return
        self.descriptors.remove(index)
        self.name_input.clear()
        self.value_input.clear()
        self.refresh()
        self.changed.emit()

class LanguageDetailsDialog(QDialog):
    """A Language's description and Descriptors. They're only changed when you click OK, so Cancel leaves them as they were."""

    def __init__(self, language: Language, parent: QWidget | None = None, available: QSize | None = None):
        super().__init__(parent)
        self.language = language
        self.setWindowTitle(f"{language.name} Details")
        # The Descriptors being edited, so Cancel can drop them.
        self.descriptors = Descriptors(language.descriptors)

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(label("Description", None, body))
        self.description_input = QPlainTextEdit(language.description, body)
        self.description_input.setPlaceholderText(f"A short description of {language.name}, like who speaks it and where. "
                                                  "It goes on the title page of exports.")
        self.description_input.setTabChangesFocus(True)
        self.description_input.setFixedHeight(80)
        layout.addWidget(self.description_input)
        self.descriptors_card = DescriptorsCard(body, f"Add your own details about {language.name}, like Era or Region, "
                                                      "each with a name and a value. Exports and generated docs show them in this order.")
        self.descriptors_card.set_descriptors(self.descriptors)
        layout.addWidget(self.descriptors_card)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(520)
        fit_to_screen(self, self.body, available=available)

    def accept(self):
        self.language.description = self.description_input.toPlainText().strip()
        self.language.descriptors.replace(self.descriptors)
        super().accept()

__all__ = ["DescriptorsCard", "LanguageDetailsDialog"]
