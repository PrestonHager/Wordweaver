# entry_rules_card.py
#
# The Entry-level Spelling Rules of an Orthography, on the Orthographies page: each one writes a whole Entry
# with its own Graphemes, like a logogram, and wins over the sound-level rules.

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QCompleter, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem,
                             QWidget)

from entry_spelling import EntrySpellingRule
from lexicon import Entry
from orthography import Orthography
from glyphs import Glyphs
from script_text import ScriptWriter, WrittenTextDelegate, set_written
from scripts_page import script_font
from theme import theme
from widgets import Button, Card, label
from wordweaver_project import Language

# What a rule shows for a Grapheme that was removed from its Script.
REMOVED_GRAPHEME = "(removed)"
BROKEN_TIP = "A Grapheme this rule writes was removed from the Script, so the Entry is spelled by its sound until you fix it."

def entry_label(entry: Entry) -> str:
    """An Entry as the picker and table show it: its Form and first Gloss, like /sol/ sun."""
    form = "(no Form yet)" if entry.is_unfinished else f"/{entry.form}/"
    gloss = entry.glosses[0] if entry.glosses else ""
    return f"{form}  {gloss}".strip()

class EntryRulesCard(Card):
    """An Orthography's Entry-level Spelling Rules, with boxes to add, change, and remove them."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so spellings are drawn with them.
        self.glyphs: Glyphs | None = None
        self.language: Language | None = None
        self.orthography: Orthography | None = None

        title_row = QHBoxLayout()
        title_row.addWidget(label("ENTRY RULES", "section", self))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("An Entry rule writes a whole Entry with its own Graphemes, like a logogram, and wins over the Spelling Rules. "
                       "A word built from Morphemes that all have one is written with theirs.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        self.table = QTableWidget(0, 3, self)
        self.table.setHorizontalHeaderLabels(["Entry", "Spelling", "Graphemes"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(140)
        # The spellings are drawn with the Script's Glyphs.
        self.table.setItemDelegate(WrittenTextDelegate(self.table))
        vertical = self.table.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_rule_picked)
        self.content.addWidget(self.table)

        # The Entry picker can be typed in to find an Entry in a big Lexicon.
        row = QHBoxLayout()
        self.entry_picker = QComboBox(self)
        self.entry_picker.setEditable(True)
        self.entry_picker.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.entry_picker.setToolTip("The Entry to write with its own Graphemes. Type to find one.")
        self.entry_picker.setMinimumWidth(160)
        completer = self.entry_picker.completer()
        if completer is not None:
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        row.addWidget(self.entry_picker, 1)
        row.addWidget(label("→", "muted", self))
        self.graphemes_input = QLineEdit(self)
        self.graphemes_input.setPlaceholderText("Graphemes, like U+E000")
        self.graphemes_input.returnPressed.connect(self.add_rule)
        row.addWidget(self.graphemes_input, 1)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_rule)
        row.addWidget(self.add_button)
        self.content.addLayout(row)
        buttons = QHBoxLayout()
        self.update_button = Button("Update", "pencil", tooltip="Give the picked Entry these Graphemes", parent=self)
        self.update_button.clicked.connect(self.update_rule)
        buttons.addWidget(self.update_button)
        self.remove_button = Button("Remove", "trash-2", "danger", tooltip="Spell the picked Entry by its sound again", parent=self)
        self.remove_button.clicked.connect(self.remove_rule)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        self.content.addLayout(buttons)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        theme.changed.connect(self.refresh)

    def set_orthography(self, language: Language | None, orthography: Orthography | None):
        self.language = language
        self.orthography = orthography
        self.graphemes_input.clear()
        self.error.hide()
        self.table.clearSelection()
        self.refresh()

    def refresh(self):
        orthography = self.orthography
        if orthography is None or self.language is None:
            return
        self._fill_picker(self.language)
        self._fill_table(self.language, orthography)

    def _fill_picker(self, language: Language):
        # The Lexicon can change on its own page, so refill the picker each time, keeping the picked Entry.
        current = self.entry_picker.currentData()
        self.entry_picker.blockSignals(True)
        self.entry_picker.clear()
        for entry in language.lexicon:
            self.entry_picker.addItem(entry_label(entry), entry.id)
        self.entry_picker.setCurrentIndex(max(self.entry_picker.findData(current), 0))
        self.entry_picker.blockSignals(False)

    def _fill_table(self, language: Language, orthography: Orthography):
        picked = self.picked()
        font = script_font(orthography.script)
        writer = ScriptWriter(self.glyphs)
        danger = QBrush(QColor(theme.color("danger")))
        rules = orthography.entry_rules
        self.table.blockSignals(True)
        self.table.setRowCount(len(rules))
        for row, rule in enumerate(rules):
            entry = language.lexicon.get(rule.entry_id)
            entry_item = QTableWidgetItem(entry_label(entry) if entry is not None else f"Entry {rule.entry_id}")
            entry_item.setData(Qt.ItemDataRole.UserRole, rule.id)
            self.table.setItem(row, 0, entry_item)
            graphemes = orthography.graphemes_of(rule)
            shown = QTableWidgetItem()
            set_written(shown, (writer.graphemes(graphemes, orthography.script),))
            shown.setFont(font)
            self.table.setItem(row, 1, shown)
            names = QTableWidgetItem(" + ".join(g.name if g is not None else REMOVED_GRAPHEME for g in graphemes))
            if orthography.is_broken(rule):
                for item in (entry_item, shown, names):
                    item.setForeground(danger)
                    item.setToolTip(BROKEN_TIP)
            self.table.setItem(row, 2, names)
        self.table.resizeRowsToContents()
        self.table.clearSelection()
        if picked is not None and picked in rules:
            self.table.selectRow(rules.index(picked))
        self.table.blockSignals(False)
        self.count.setText(str(len(rules)))
        self._update_buttons()

    def picked(self) -> EntrySpellingRule | None:
        if self.orthography is None:
            return None
        rows = {index.row() for index in self.table.selectedIndexes()}
        if len(rows) != 1:
            return None
        item = self.table.item(rows.pop(), 0)
        return self.orthography.get_entry_rule(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def picked_entry(self) -> Entry | None:
        """The Entry in the picker. Typed text has to match one of its Entries."""
        if self.language is None:
            return None
        index = self.entry_picker.findText(self.entry_picker.currentText())
        if index < 0:
            return None
        return self.language.lexicon.get(self.entry_picker.itemData(index))

    def _on_rule_picked(self):
        # Fill the boxes with the picked rule, so it's ready to change.
        picked = self.picked()
        if picked is not None and self.orthography is not None:
            self.entry_picker.setCurrentIndex(max(self.entry_picker.findData(picked.entry_id), 0))
            graphemes = self.orthography.graphemes_of(picked)
            self.graphemes_input.setText("".join(g.text if g.text is not None and not g.is_private_use else g.notation
                                                 for g in graphemes if g is not None))
        self._update_buttons()

    def _update_buttons(self):
        picked = self.picked()
        self.add_button.setEnabled(self.entry_picker.count() > 0)
        self.update_button.setEnabled(picked is not None)
        self.remove_button.setEnabled(picked is not None)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def add_rule(self):
        if self.orthography is None:
            return
        entry = self.picked_entry()
        if entry is None:
            self._show_error("Pick an Entry from the Lexicon")
            return
        try:
            self.orthography.add_entry_rule(entry, self.orthography.parse_graphemes(self.graphemes_input.text()))
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.graphemes_input.clear()
        self.table.clearSelection()
        self.refresh()
        self.table.scrollToBottom()
        self.changed.emit()

    def update_rule(self):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        try:
            self.orthography.set_entry_rule(picked, self.orthography.parse_graphemes(self.graphemes_input.text()))
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def remove_rule(self):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        self.orthography.remove_entry_rule(picked)
        self._show_error(None)
        self.graphemes_input.clear()
        self.table.clearSelection()
        self.refresh()
        self.changed.emit()

__all__ = ["EntryRulesCard", "entry_label"]
