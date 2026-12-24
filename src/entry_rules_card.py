# entry_rules_card.py
#
# The Entry-level Spelling Rules of an Orthography, on the Orthographies page: each one writes a whole Entry
# with its own Graphemes, like a logogram, and wins over the sound-level rules.

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QCompleter, QDialog, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem,
                             QWidget)

from entry_spelling import EntrySpellingRule
from freehand_editor import FreehandGlyphEditor
from lexicon import Entry
from logography_seed import SeededLogogram, UndrawnLogogram, next_undrawn, undrawn_logograms, unseed
from orthography import Orthography, WritingSystemType
from glyphs import Glyphs
from seed_logography_dialog import SeedLogographyDialog
from script_text import ScriptWriter, WrittenTextDelegate, set_written
from scripts_page import script_font
from theme import theme
from widgets import Button, Card, label
from wordweaver_project import Language, Project

# What a rule shows for a Grapheme that was removed from its Script.
REMOVED_GRAPHEME = "(removed)"
BROKEN_TIP = "A Grapheme this rule writes was removed from the Script, so the Entry is spelled by its sound until you fix it."

def entry_label(entry: Entry) -> str:
    """An Entry as the picker and table show it: its Form and first Gloss, like /sol/ sun."""
    form = "(no Form yet)" if entry.is_unfinished else f"/{entry.form}/"
    gloss = entry.glosses[0] if entry.glosses else ""
    return f"{form}  {gloss}".strip()

def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"

def drawing_caption(logogram: UndrawnLogogram, left: int) -> str:
    """What the Glyph editor says it's drawing in Draw Logograms: the Entry's Gloss and Form, and how many are left."""
    entry = logogram.entry
    gloss = "; ".join(entry.glosses) or logogram.grapheme.name
    return f"Drawing “{gloss}”  /{entry.form}/   ·   {_plural(left, 'Logogram')} left to draw"

class EntryRulesCard(Card):
    """An Orthography's Entry-level Spelling Rules, with boxes to add, change, and remove them."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent once a seed started the Orthography on a new Script, which every card on the page shows.
    script_changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so spellings are drawn with them.
        self.glyphs: Glyphs | None = None
        self.language: Language | None = None
        self.orthography: Orthography | None = None
        # The Project, which the page sets, for drawing Logograms and undoing a seed.
        self.project: Project | None = None
        # What the last seed added, so it can be undone while you're on this Orthography.
        self.last_seed: list[SeededLogogram] = []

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
        self._add_seed_row()
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        theme.changed.connect(self.refresh)

    def _add_seed_row(self):
        # Seeding a logography from the Lexicon, then drawing the new Logograms in order. Only logographies show it.
        self.seed_row = QWidget(self)
        row = QHBoxLayout(self.seed_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.seed_button = Button("Seed from Unused Words…", "wand-sparkles",
                                  tooltip="Give each Entry without an Entry rule its own new Grapheme, named after its Gloss", parent=self)
        self.seed_button.clicked.connect(self.seed)
        row.addWidget(self.seed_button)
        self.draw_button = Button("Draw Logograms", "pen-tool", tooltip="Draw the Glyphs of the Logograms that don't have one yet, one after another",
                                  parent=self)
        self.draw_button.clicked.connect(self.draw_logograms)
        row.addWidget(self.draw_button)
        self.undo_seed_button = Button("Undo Seed", "history", tooltip="Remove the Graphemes and Entry rules the last seed added, if nothing uses them yet",
                                       parent=self)
        self.undo_seed_button.clicked.connect(self.undo_seed)
        row.addWidget(self.undo_seed_button)
        row.addStretch()
        self.content.addWidget(self.seed_row)
        self.seed_note = label("", "muted", self)
        self.seed_note.setWordWrap(True)
        self.seed_note.hide()
        self.content.addWidget(self.seed_note)

    def set_orthography(self, language: Language | None, orthography: Orthography | None):
        if orthography is not self.orthography:
            self.last_seed = []
            self.seed_note.hide()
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
        self._update_seed_row(language, orthography)

    def _update_seed_row(self, language: Language, orthography: Orthography):
        self.seed_row.setVisible(orthography.writing_system_type is WritingSystemType.LOGOGRAPHY)
        undrawn = len(undrawn_logograms(language, orthography))
        self.draw_button.setText(f"Draw Logograms ({undrawn})" if undrawn else "Draw Logograms")
        self.draw_button.setEnabled(undrawn > 0 and self.project is not None)
        self.undo_seed_button.setVisible(bool(self.last_seed))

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

    def seed(self):
        """Open Seed from Unused Words, and remember what it added so it can be undone."""
        if self.language is None or self.orthography is None:
            return
        dialog = SeedLogographyDialog(self.language, self.orthography, self, self.project)
        if dialog.exec() != QDialog.DialogCode.Accepted or not (dialog.seeded or dialog.script_change):
            return
        self.last_seed = dialog.seeded
        where = f" to {self.orthography.script.name}" if dialog.script_change is not None else ""
        self._show_note(f"Added {_plural(len(dialog.seeded), 'Logogram')}{where}. Click Draw Logograms to draw their Glyphs, "
                        f"then export {self.orthography.script.name}'s font on the Scripts page.")
        self._show_error(None)
        self.table.clearSelection()
        self.refresh()
        if dialog.script_change is not None:
            self.script_changed.emit()
        else:
            self.changed.emit()

    def undo_seed(self):
        """Remove what the last seed added, keeping any Logogram that's been drawn or is used somewhere else since."""
        if self.project is None or self.orthography is None or not self.last_seed:
            return
        removed = unseed(self.project, self.orthography, self.last_seed)
        kept = len(self.last_seed) - len(removed)
        self.last_seed = []
        note = f"Removed {_plural(len(removed), 'seeded Logogram')}."
        if kept:
            note += f" Kept {kept}, since {'it has' if kept == 1 else 'they have'} a Glyph or {'is' if kept == 1 else 'are'} used somewhere else now."
        self._show_note(note)
        self.table.clearSelection()
        self.refresh()
        if removed:
            self.changed.emit()

    def draw_logograms(self):
        """Open the Glyph editor on each Logogram without a Glyph in turn. Next Undrawn, or Ctrl+Enter, saves and moves on."""
        if self.project is None or self.language is None or self.orthography is None:
            return
        language, orthography = self.language, self.orthography
        logogram = next_undrawn(language, orthography)
        saved = False
        while logogram is not None:
            following = next_undrawn(language, orthography, logogram.grapheme)
            editor = FreehandGlyphEditor(self.project, logogram.grapheme, self)
            editor.offer_next_undrawn(drawing_caption(logogram, len(undrawn_logograms(language, orthography))), following is not None)
            if editor.exec() != QDialog.DialogCode.Accepted:
                break
            saved = True
            if not editor.wants_next:
                break
            logogram = next_undrawn(language, orthography, logogram.grapheme)
        self.refresh()
        if saved:
            self.changed.emit()

    def _show_note(self, message: str):
        self.seed_note.setText(message)
        self.seed_note.show()

__all__ = ["EntryRulesCard", "drawing_caption", "entry_label"]
