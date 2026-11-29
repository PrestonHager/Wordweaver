# composition_card.py
#
# The Composition Rules of an Orthography, on the Orthographies page: each one is the layout of a block,
# like Left + Right + Below, and with any, each syllable is written as one block, like Hangul.

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem, QWidget

from block_composition import CompositionRule, blocks
from orthography import Orthography
from theme import theme
from widgets import Button, Card, label
from writing import ComponentPlacement

# How many Graphemes a block can have here. The model takes any number, but Hangul needs at most three.
SLOTS = 4
# What an optional slot shows when it's not used.
UNUSED = "—"

class CompositionCard(Card):
    """An Orthography's Composition Rules, with pickers to add, change, reorder, and remove them."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.orthography: Orthography | None = None

        title_row = QHBoxLayout()
        title_row.addWidget(label("BLOCKS", "section", self))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("A Composition Rule writes each syllable as one block, like Hangul writes ㄱ + ㅏ + ㄴ as 간. "
                       "The block is a Grapheme of the Script built from the syllable's Graphemes, in order, placed like the rule says. "
                       "A syllable with no block in the Script is a gap. Without any rules, syllables aren't composed.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        self.table = QTableWidget(0, 3, self)
        self.table.setHorizontalHeaderLabels(["Layout", "Graphemes", "Blocks"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(120)
        vertical = self.table.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_rule_picked)
        self.content.addWidget(self.table)

        # One placement picker per Grapheme. The first two are needed, and the rest can be left unused.
        row = QHBoxLayout()
        self.slots: list[QComboBox] = []
        for index in range(SLOTS):
            if index:
                row.addWidget(label("+", "muted", self))
            slot = QComboBox(self)
            if index >= 2:
                slot.addItem(UNUSED, None)
            for placement in ComponentPlacement:
                slot.addItem(str(placement), int(placement))
            slot.setToolTip(f"Where the syllable's {_ordinal(index)} Grapheme goes in the block")
            row.addWidget(slot)
            self.slots.append(slot)
        self.slots[1].setCurrentIndex(self.slots[1].findData(int(ComponentPlacement.RIGHT)))
        row.addStretch()
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_rule)
        row.addWidget(self.add_button)
        self.content.addLayout(row)
        buttons = QHBoxLayout()
        self.update_button = Button("Update", "pencil", tooltip="Give the picked rule this layout", parent=self)
        self.update_button.clicked.connect(self.update_rule)
        buttons.addWidget(self.update_button)
        self.up_button = Button(icon="arrow-up", tooltip="Move the picked rule up, so it's tried first", parent=self)
        self.up_button.clicked.connect(lambda: self.move_rule(-1))
        buttons.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Move the picked rule down", parent=self)
        self.down_button.clicked.connect(lambda: self.move_rule(1))
        buttons.addWidget(self.down_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_rule)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        self.from_script_button = Button("Use the Script's Layouts", "combine",
                                         tooltip="Add a rule for each layout the Script's blocks are built in that doesn't have one yet", parent=self)
        self.from_script_button.clicked.connect(self.add_script_layouts)
        buttons.addWidget(self.from_script_button)
        self.content.addLayout(buttons)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        theme.changed.connect(self.refresh)

    def set_orthography(self, orthography: Orthography | None):
        self.orthography = orthography
        self.error.hide()
        self.table.clearSelection()
        self.refresh()

    def refresh(self):
        orthography = self.orthography
        if orthography is None:
            return
        picked = self.picked()
        rules = orthography.composition_rules
        # How many of the Script's blocks each rule can find. The Script can change on its own page, so it's worked out each time.
        by_key = blocks(orthography.script)
        self.table.blockSignals(True)
        self.table.setRowCount(len(rules))
        for row, rule in enumerate(rules):
            layout = QTableWidgetItem(rule.notation)
            layout.setData(Qt.ItemDataRole.UserRole, rule.id)
            self.table.setItem(row, 0, layout)
            self.table.setItem(row, 1, QTableWidgetItem(str(len(rule))))
            found = sum(1 for key in by_key if tuple(placement for _, placement in key) == rule.placements)
            count = QTableWidgetItem(str(found))
            if not found:
                count.setToolTip("None of the Script's Graphemes are built in this layout yet")
            self.table.setItem(row, 2, count)
        self.table.resizeRowsToContents()
        self.table.clearSelection()
        if picked is not None and picked in rules:
            self.table.selectRow(rules.index(picked))
        self.table.blockSignals(False)
        self.count.setText(str(len(rules)))
        self._update_buttons()

    def picked(self) -> CompositionRule | None:
        if self.orthography is None:
            return None
        rows = {index.row() for index in self.table.selectedIndexes()}
        if len(rows) != 1:
            return None
        item = self.table.item(rows.pop(), 0)
        return self.orthography.get_composition_rule(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def layout_input(self) -> list[ComponentPlacement]:
        """The placements picked in the slots, leaving out unused ones."""
        return [ComponentPlacement(slot.currentData()) for slot in self.slots if slot.currentData() is not None]

    def _on_rule_picked(self):
        # Fill the pickers with the picked rule, so it's ready to change.
        picked = self.picked()
        if picked is not None:
            for index, slot in enumerate(self.slots):
                data = int(picked.placements[index]) if index < len(picked) else None
                slot.setCurrentIndex(max(slot.findData(data), 0))
        self._update_buttons()

    def _update_buttons(self):
        picked = self.picked()
        rules = self.orthography.composition_rules if self.orthography is not None else []
        self.update_button.setEnabled(picked is not None)
        self.remove_button.setEnabled(picked is not None)
        self.up_button.setEnabled(picked is not None and rules.index(picked) > 0)
        self.down_button.setEnabled(picked is not None and rules.index(picked) < len(rules) - 1)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _done(self):
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def add_rule(self):
        if self.orthography is None:
            return
        try:
            self.orthography.add_composition_rule(self.layout_input())
        except ValueError as e:
            self._show_error(str(e))
            return
        self.table.clearSelection()
        self._done()

    def update_rule(self):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        try:
            self.orthography.set_composition_rule(picked, self.layout_input())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._done()

    def move_rule(self, step: int):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        self.orthography.move_composition_rule(picked, self.orthography.composition_rules.index(picked) + step)
        self._done()

    def remove_rule(self):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        self.orthography.remove_composition_rule(picked)
        self.table.clearSelection()
        self._done()

    def add_script_layouts(self):
        if self.orthography is None:
            return
        if not self.orthography.add_script_layouts():
            self._show_error(f"Every layout {self.orthography.script.name}'s blocks are built in already has a rule. "
                             "Build blocks from Components on the Scripts page.")
            return
        self.table.clearSelection()
        self._done()

def _ordinal(index: int) -> str:
    return ("first", "second", "third", "fourth", "fifth", "sixth")[index] if index < 6 else f"{index + 1}th"

__all__ = ["CompositionCard", "SLOTS", "UNUSED"]
