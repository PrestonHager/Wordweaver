# orthography_page.py
#
# The Orthographies page: how the picked Language writes its Forms, as Orthographies with Spelling Rules,
# the gap report of Forms the rules can't spell, and reading spelled text back into Forms.

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                             QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from collation_card import CollationCard
from composition_card import CompositionCard
from context_picker import ContextSidePicker
from conventions_card import ConventionsCard
from entry_rules_card import EntryRulesCard
from input_method_card import InputMethodCard
from logogram_input import InputContext, LogogramInput
from ipa_input import IpaLineEdit
from lexicon import Form
from orthography import Orthography, SpelledPiece, SpellingRule, SpellingUnit, WritingSystemType
from glyphs import Glyphs
from script_fonts import script_fonts, set_text_font
from script_text import ScriptWriter, WrittenTextDelegate, set_written
from script_change_dialog import ScriptChangeDialog
from scripts_page import script_font
from sound_context import Context
from spelling_reader import Candidate, TextReading
from theme import theme
from widgets import Button, Card, EmptyState, PageHeader, label
from wordweaver_project import Language, Project

# What a rule shows for a Grapheme that was removed from its Script.
REMOVED_GRAPHEME = "(removed)"
BROKEN_TIP = "A Grapheme this rule writes was removed from the Script, so the rule spells nothing until you fix it."
# What a rule shows when its context names a Phoneme or Class that was removed from the Language.
BROKEN_CONTEXT_TIP = ("This rule's context names a Phoneme or Class that was removed from the Language, so the rule spells nothing. "
                      "Give it a new context, or it won't be saved.")
# What the Where column shows for a rule with no context.
EVERYWHERE = "everywhere"
# What each unit does, for the unit picker and the rule table.
UNIT_TIPS = {
    SpellingUnit.PHONEMES: "Writes these Phonemes wherever they are.",
    SpellingUnit.SYLLABLE: "Writes a whole syllable, or the start of one, for a syllabary. "
                           "It's tried before the Phoneme rules, and the Form is split into syllables with the Phonotactics.",
    SpellingUnit.VOWEL_MARK: "Writes a vowel that comes right after a consonant in its syllable, as a mark, for an abugida. "
                             "Leave the Graphemes empty for the inherent vowel. Elsewhere the vowel's Phoneme rule writes it.",
}
# The size Read Back shows typed text in, in the Script's font.
READ_POINT_SIZE = 14
# How many candidate Forms Read Back lists for one word before saying how many more there are.
SHOWN_CANDIDATES = 12

def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"

class OrthographyListCard(Card):
    """Lists a Language's Orthographies, with a box to add, rename, and remove them, and to mark one as primary."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with the picked Orthography, or None.
    orthography_picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.project: Project | None = None
        self.language: Language | None = None

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        title_row.addWidget(label("ORTHOGRAPHIES", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("An Orthography writes the Language's Forms in one of the Project's Scripts. "
                       "A Language can have several, like a native script and a romanization, with one marked as primary.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Then the list.
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(180)
        self.list.currentItemChanged.connect(self._on_picked)
        self.content.addWidget(self.list)

        # Now the name box, the Script for a new one, and the buttons.
        row = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like Romanization")
        self.name_input.returnPressed.connect(self.add_orthography)
        row.addWidget(self.name_input, 1)
        row.addWidget(label("in", "muted", self))
        self.script_picker = QComboBox(self)
        self.script_picker.setToolTip("The Script a new Orthography writes with")
        self.script_picker.setMinimumWidth(120)
        row.addWidget(self.script_picker)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_orthography)
        row.addWidget(self.add_button)
        self.content.addLayout(row)
        buttons = QHBoxLayout()
        self.rename_button = Button("Rename", "pencil", parent=self)
        self.rename_button.clicked.connect(self.rename_orthography)
        buttons.addWidget(self.rename_button)
        self.primary_button = Button("Make Primary", "check", tooltip="Show this Orthography first, as the Language's main way of writing", parent=self)
        self.primary_button.clicked.connect(self.make_primary)
        buttons.addWidget(self.primary_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_orthography)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        self.content.addLayout(buttons)
        self.no_scripts = label("Add a Script on the Scripts page first, so an Orthography has something to write with.", "muted", self)
        self.no_scripts.setWordWrap(True)
        self.content.addWidget(self.no_scripts)

        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

    def set_language(self, project: Project | None, language: Language | None):
        self.project = project
        self.language = language
        self.name_input.clear()
        self.error.hide()
        self.list.setCurrentItem(None)
        self.refresh()

    def refresh(self):
        language = self.language
        orthographies = list(language.orthographies) if language is not None else []
        primary = language.orthographies.primary if language is not None else None
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        for orthography in orthographies:
            text = f"{orthography.name}    {orthography.script.name}, {str(orthography.writing_system_type).lower()}"
            if orthography is primary:
                text += "    (primary)"
            item = QListWidgetItem(text, self.list)
            item.setData(Qt.ItemDataRole.UserRole, orthography.id)
            if orthography is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(orthographies)))
        # The Scripts can change on the Scripts page, so refill the picker each time.
        scripts = list(self.project.scripts) if self.project is not None else []
        current = self.script_picker.currentData()
        self.script_picker.clear()
        for script in scripts:
            self.script_picker.addItem(script.name, script.id)
        self.script_picker.setCurrentIndex(max(self.script_picker.findData(current), 0))
        self.no_scripts.setVisible(not scripts)
        self._update_buttons()

    def picked(self) -> Orthography | None:
        item = self.list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.orthographies.get(item.data(Qt.ItemDataRole.UserRole))

    def pick(self, orthography: Orthography | None):
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item is not None and orthography is not None and item.data(Qt.ItemDataRole.UserRole) == orthography.id:
                self.list.setCurrentItem(item)
                return
        self.list.setCurrentItem(None)

    def _on_picked(self):
        # Put the picked name in the box, so it's ready to rename.
        picked = self.picked()
        if picked is not None:
            self.name_input.setText(picked.name)
        self._update_buttons()
        self.orthography_picked.emit(picked)

    def _update_buttons(self):
        picked = self.picked()
        self.add_button.setEnabled(self.script_picker.count() > 0)
        self.rename_button.setEnabled(picked is not None)
        self.remove_button.setEnabled(picked is not None)
        self.primary_button.setEnabled(picked is not None and self.language is not None and picked is not self.language.orthographies.primary)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def add_orthography(self):
        if self.project is None or self.language is None:
            return
        script = self.project.scripts.get(self.script_picker.currentData()) if self.script_picker.count() else None
        if script is None:
            self._show_error("Pick a Script for the Orthography to write with")
            return
        try:
            orthography = self.language.orthographies.add(self.name_input.text(), script)
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.name_input.clear()
        self.refresh()
        self.pick(orthography)
        self.changed.emit()

    def rename_orthography(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        try:
            self.language.orthographies.rename(picked, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def make_primary(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        self.language.orthographies.primary = picked
        self.refresh()
        self.changed.emit()

    def remove_orthography(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        rule_count = len(picked) + len(picked.entry_rules)
        if rule_count:
            answer = QMessageBox.question(self, "Remove Orthography", f"Remove {picked.name} and its {_plural(rule_count, 'Spelling Rule')}?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.language.orthographies.remove(picked)
        self._show_error(None)
        self.name_input.clear()
        self.list.setCurrentItem(None)
        self.refresh()
        self.changed.emit()

class OrthographyCard(Card):
    """One Orthography's Writing System Type and Spelling Rules."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent once the Orthography writes with another Script, which every card on the page shows.
    script_changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so spellings are drawn with them.
        self.glyphs: Glyphs | None = None
        # The Project, which the page sets, for moving the Orthography to another of its Scripts.
        self.project: Project | None = None
        self.language: Language | None = None
        self.orthography: Orthography | None = None

        self.title = label("", "cardTitle", self)
        self.content.addWidget(self.title)

        # First, the Script it writes with and its label.
        settings = QHBoxLayout()
        self.script_label = label("", "muted", self)
        settings.addWidget(self.script_label)
        self.move_script_button = Button("Move to Script…", "arrow-right-left", parent=self,
                                         tooltip="Write with another Script, like one of its own, and bring its Graphemes and Glyphs along")
        self.move_script_button.clicked.connect(self.move_to_script)
        settings.addWidget(self.move_script_button)
        settings.addSpacing(16)
        settings.addWidget(label("Writing System Type", "muted", self))
        self.type_picker = QComboBox(self)
        self.type_picker.setToolTip("How the Orthography uses its Script. It's only a label and doesn't change spelling.")
        for kind in WritingSystemType:
            self.type_picker.addItem(str(kind), int(kind))
        self.type_picker.currentIndexChanged.connect(self._on_type_picked)
        settings.addWidget(self.type_picker)
        settings.addStretch()
        self.content.addLayout(settings)

        # Then the Spelling Rules.
        rules_title = QHBoxLayout()
        rules_title.addWidget(label("SPELLING RULES", "section", self))
        self.count = label("0", "badge")
        rules_title.addWidget(self.count)
        rules_title.addStretch()
        self.content.addLayout(rules_title)
        how_to = label("Each rule writes a Phoneme or a sequence of Phonemes with Graphemes. The longest rule that fits wins, "
                       "so a rule for /ts/ beats the rules for /t/ and /s/. A rule can say where it applies, like between vowels, "
                       "and of two rules for the same Phonemes, the one with more context wins, then the higher one. "
                       "Syllable rules write a whole syllable, and vowel mark rules put a vowel on the consonant before it.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        self.table = QTableWidget(0, 5, self)
        self.table.setHorizontalHeaderLabels(["Phonemes", "Spelling", "Graphemes", "Unit", "Where"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(200)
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

        # And the boxes and buttons to add and change them.
        row = QHBoxLayout()
        self.unit_picker = QComboBox(self)
        for unit in SpellingUnit:
            self.unit_picker.addItem(str(unit), int(unit))
            self.unit_picker.setItemData(self.unit_picker.count() - 1, UNIT_TIPS[unit], Qt.ItemDataRole.ToolTipRole)
        self.unit_picker.setToolTip("What the rule matches: Phonemes anywhere, a syllable, or a vowel mark")
        row.addWidget(self.unit_picker)
        self.phonemes_input = IpaLineEdit(self)
        self.phonemes_input.setPlaceholderText("Phonemes, like ʃ or ts")
        self.phonemes_input.returnPressed.connect(self.add_rule)
        row.addWidget(self.phonemes_input, 1)
        row.addWidget(label("→", "muted", self))
        self.graphemes_input = QLineEdit(self)
        self.graphemes_input.setPlaceholderText("Graphemes, like sh or U+E000")
        self.graphemes_input.returnPressed.connect(self.add_rule)
        row.addWidget(self.graphemes_input, 1)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_rule)
        row.addWidget(self.add_button)
        self.content.addLayout(row)
        # Where the rule applies, in the same A_B notation as Allophone Rules.
        where = QHBoxLayout()
        where.addWidget(label("Where", "muted", self))
        self.before_picker = ContextSidePicker("What has to come right before the Phonemes", self)
        where.addWidget(self.before_picker)
        where.addWidget(label("_", "muted", self))
        self.after_picker = ContextSidePicker("What has to come right after the Phonemes", self)
        where.addWidget(self.after_picker)
        where.addStretch()
        self.content.addLayout(where)
        buttons = QHBoxLayout()
        self.update_button = Button("Update", "pencil", tooltip="Give the picked rule this unit, these Phonemes, Graphemes, and context", parent=self)
        self.update_button.clicked.connect(self.update_rule)
        buttons.addWidget(self.update_button)
        self.up_button = Button(icon="arrow-up", tooltip="Move the picked rule up, so it wins ties", parent=self)
        self.up_button.clicked.connect(lambda: self.move_rule(-1))
        buttons.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Move the picked rule down", parent=self)
        self.down_button.clicked.connect(lambda: self.move_rule(1))
        buttons.addWidget(self.down_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_rule)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        # Abjads leave the vowels out, so they get a button that adds a rule writing nothing for each one.
        self.leave_out_button = Button("Leave Out Vowels", "eraser",
                                       tooltip="Add a rule that writes nothing for each vowel that doesn't have a rule yet", parent=self)
        self.leave_out_button.clicked.connect(self.leave_out_vowels)
        buttons.addWidget(self.leave_out_button)
        self.content.addLayout(buttons)
        hint = label("Type Graphemes as the characters themselves, or as code points like U+E000. Leave them empty for Phonemes that aren't written.", "muted", self)
        hint.setWordWrap(True)
        self.content.addWidget(hint)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        theme.changed.connect(self.refresh)

    def set_orthography(self, language: Language | None, orthography: Orthography | None):
        self.language = language
        self.orthography = orthography
        self.phonemes_input.clear()
        self.graphemes_input.clear()
        self.before_picker.set_side(None)
        self.after_picker.set_side(None)
        # A syllabary is mostly syllable rules, so start there.
        syllabary = orthography is not None and orthography.writing_system_type is WritingSystemType.SYLLABARY
        self.unit_picker.setCurrentIndex(list(SpellingUnit).index(SpellingUnit.SYLLABLE if syllabary else SpellingUnit.PHONEMES))
        self.error.hide()
        self.table.clearSelection()
        self.refresh()

    def refresh(self):
        orthography = self.orthography
        if orthography is None:
            return
        # The Phonemes and Classes can change on the Phonology page, so refill the context pickers each time.
        self.before_picker.set_language(self.language)
        self.after_picker.set_language(self.language)
        self.leave_out_button.setVisible(orthography.writing_system_type is WritingSystemType.ABJAD)
        self.title.setText(orthography.name)
        self.script_label.setText(f"Writes with {orthography.script.name}")
        self.move_script_button.setEnabled(self.project is not None)
        self.type_picker.blockSignals(True)
        self.type_picker.setCurrentIndex(list(WritingSystemType).index(orthography.writing_system_type))
        self.type_picker.blockSignals(False)
        self._fill_table(orthography)

    def _fill_table(self, orthography: Orthography):
        picked = self.picked()
        font = script_font(orthography.script)
        writer = ScriptWriter(self.glyphs)
        muted = QBrush(QColor(theme.color("muted")))
        danger = QBrush(QColor(theme.color("danger")))
        rules = orthography.rules
        self.table.blockSignals(True)
        self.table.setRowCount(len(rules))
        for row, rule in enumerate(rules):
            phonemes = QTableWidgetItem(f"/{rule.notation}/")
            phonemes.setData(Qt.ItemDataRole.UserRole, rule.id)
            self.table.setItem(row, 0, phonemes)
            graphemes = orthography.graphemes_of(rule)
            shown = QTableWidgetItem("(inherent vowel)" if rule.unit is SpellingUnit.VOWEL_MARK else "(not written)")
            if graphemes:
                set_written(shown, (writer.graphemes(graphemes, orthography.script),))
                shown.setFont(font)
            else:
                shown.setForeground(muted)
            self.table.setItem(row, 1, shown)
            names = QTableWidgetItem(" + ".join(g.name if g is not None else REMOVED_GRAPHEME for g in graphemes) or "nothing")
            unit = QTableWidgetItem(str(rule.unit))
            unit.setToolTip(UNIT_TIPS[rule.unit])
            if rule.unit is SpellingUnit.PHONEMES:
                unit.setForeground(muted)
            self.table.setItem(row, 3, unit)
            where = QTableWidgetItem(EVERYWHERE if rule.context.is_empty else str(rule.context))
            if rule.context.is_empty:
                where.setForeground(muted)
            if orthography.is_broken(rule):
                tip = BROKEN_CONTEXT_TIP if not orthography.context_is_live(rule) else BROKEN_TIP
                for item in (phonemes, shown, names, unit, where):
                    item.setForeground(danger)
                    item.setToolTip(tip)
            self.table.setItem(row, 2, names)
            self.table.setItem(row, 4, where)
        self.table.resizeRowsToContents()
        self.table.clearSelection()
        if picked is not None and picked in rules:
            self.table.selectRow(rules.index(picked))
        self.table.blockSignals(False)
        self.count.setText(str(len(rules)))
        self._update_buttons()

    def picked(self) -> SpellingRule | None:
        if self.orthography is None:
            return None
        rows = {index.row() for index in self.table.selectedIndexes()}
        if len(rows) != 1:
            return None
        item = self.table.item(rows.pop(), 0)
        return self.orthography.get_rule(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def _on_rule_picked(self):
        # Fill the boxes with the picked rule, so it's ready to change.
        picked = self.picked()
        if picked is not None and self.orthography is not None:
            self.unit_picker.setCurrentIndex(list(SpellingUnit).index(picked.unit))
            self.phonemes_input.setText(picked.notation)
            graphemes = self.orthography.graphemes_of(picked)
            # Graphemes without a code point can't be typed, so they're left out of the box.
            self.graphemes_input.setText("".join(g.text if g.text is not None and not g.is_private_use else g.notation
                                                 for g in graphemes if g is not None))
            # A side that was removed from the Language isn't a choice, so it shows as anything.
            self.before_picker.set_side(picked.context.before)
            self.after_picker.set_side(picked.context.after)
        self._update_buttons()

    def _update_buttons(self):
        picked = self.picked()
        rules = self.orthography.rules if self.orthography is not None else []
        self.update_button.setEnabled(picked is not None)
        self.remove_button.setEnabled(picked is not None)
        self.up_button.setEnabled(picked is not None and rules.index(picked) > 0)
        self.down_button.setEnabled(picked is not None and rules.index(picked) < len(rules) - 1)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def move_to_script(self):
        """Open Move to Script, which makes the Orthography write with another Script and brings its Graphemes along."""
        if self.project is None or self.orthography is None:
            return
        dialog = ScriptChangeDialog(self.project, self.orthography, self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.change is None:
            return
        self.script_changed.emit()

    def _on_type_picked(self, index: int):
        if self.orthography is None or index < 0:
            return
        self.orthography.writing_system_type = WritingSystemType(self.type_picker.itemData(index))
        self.leave_out_button.setVisible(self.orthography.writing_system_type is WritingSystemType.ABJAD)
        self.changed.emit()

    def _read_inputs(self):
        # Split the Phonemes the way Forms are, so the Language's own Phonemes like t͡s stay in one piece.
        assert self.orthography is not None
        symbols = self.language.inventory.symbols if self.language is not None else []
        phonemes = Form.parse(self.phonemes_input.text(), symbols)
        context = Context(self.before_picker.side(), self.after_picker.side())
        unit = SpellingUnit(self.unit_picker.currentData())
        return phonemes, self.orthography.parse_graphemes(self.graphemes_input.text()), context, unit

    def add_rule(self):
        if self.orthography is None:
            return
        try:
            self.orthography.add_rule(*self._read_inputs())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.phonemes_input.clear()
        self.graphemes_input.clear()
        self.before_picker.set_side(None)
        self.after_picker.set_side(None)
        self.table.clearSelection()
        self.refresh()
        self.table.scrollToBottom()
        self.changed.emit()
        self.phonemes_input.setFocus()

    def update_rule(self):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        try:
            self.orthography.set_rule(picked, *self._read_inputs())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def move_rule(self, step: int):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        self.orthography.move_rule(picked, self.orthography.rules.index(picked) + step)
        self.refresh()
        self.changed.emit()

    def leave_out_vowels(self):
        if self.orthography is None or self.language is None:
            return
        added = self.orthography.leave_out(p.symbol for p in self.language.inventory if p.ipa.is_vowel)
        if not added:
            self._show_error("Every vowel already has a rule of its own")
            return
        self._show_error(None)
        self.refresh()
        self.table.scrollToBottom()
        self.changed.emit()

    def remove_rule(self):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        self.orthography.remove_rule(picked)
        self._show_error(None)
        self.phonemes_input.clear()
        self.graphemes_input.clear()
        self.table.clearSelection()
        self.refresh()
        self.changed.emit()

def _block_notation(piece: SpelledPiece) -> str:
    # A missing block, as its syllable and the Graphemes it would be built from, like /kan/ (ㄱ + ㅏ + ㄴ).
    parts = " + ".join(g.text if g.text is not None else g.name for part in piece.parts for g in part.graphemes)
    return f"/{''.join(piece.phonemes)}/ ({parts})"

class GapCard(Card):
    """The gap report: every Form the picked Orthography can't fully spell, and the Phonemes that had no rule."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so spellings are drawn with them.
        self.glyphs: Glyphs | None = None
        title_row = QHBoxLayout()
        title_row.addWidget(label("GAPS", "section", self))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        self.summary = label("", "muted", self)
        self.summary.setWordWrap(True)
        self.content.addWidget(self.summary)
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setItemDelegate(WrittenTextDelegate(self.list, "text"))
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(220)
        self.content.addWidget(self.list)

    def show_gaps(self, language: Language | None, orthography: Orthography | None):
        self.list.clear()
        if language is None or orthography is None:
            return
        gaps = language.spelling_gaps(orthography)
        writer = ScriptWriter(self.glyphs)
        for gap in gaps:
            # A syllable the rules spelled, but that has no block, needs a Grapheme in the Script rather than a rule.
            no_block = set(gap.spelling.missing_blocks)
            reasons = []
            no_rule = [f"/{symbol}/" for symbol in gap.missing if symbol not in no_block]
            if no_rule:
                reasons.append(f"no rule for {', '.join(no_rule)}")
            if no_block:
                reasons.append(f"no block for {', '.join(_block_notation(piece) for piece in gap.spelling.gaps if piece.is_missing_block)}")
            item = QListWidgetItem(self.list)
            set_written(item, (f"/{gap.entry.form}/  ", writer.write(gap.spelling.text(), orthography.script), f"    {'; '.join(reasons)}"))
            item.setData(Qt.ItemDataRole.UserRole, gap.entry.id)
        missing_blocks = set(symbol for gap in gaps for symbol in gap.spelling.missing_blocks)
        missing = list(dict.fromkeys(symbol for gap in gaps for symbol in gap.missing if symbol not in missing_blocks))
        self.count.setText(str(len(gaps)))
        self.list.setVisible(bool(gaps))
        if gaps:
            fixes = []
            if missing:
                fixes.append(f"Add rules for {', '.join(f'/{symbol}/' for symbol in missing)}")
            if missing_blocks:
                fixes.append(f"build {_plural(len(missing_blocks), 'block')} from Components on the Scripts page, or add a Composition Rule for their layout,")
            fix = " and ".join(fixes)
            self.summary.setText(f"{_plural(len(gaps), 'Form')} can't be fully spelled. "
                                 f"{fix[0].upper()}{fix[1:]} to fill the gaps. A ? marks each one.")
        else:
            self.summary.setText(f"{orthography.name} can spell every Form in the Lexicon.")

class ReadBackCard(Card):
    """Read text written in the picked Orthography back into the Forms it spells, with every candidate when it's ambiguous."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so spellings are drawn with them.
        self.glyphs: Glyphs | None = None
        self.language: Language | None = None
        self.orthography: Orthography | None = None
        self.reading: TextReading | None = None
        self.content.addWidget(label("READ BACK", "section", self))
        how_to = label("Type or paste text written in this Orthography to see the Forms it spells. Where it could be more than one Form, "
                       "like an abjad that leaves vowels out, you get every one, with Lexicon Entries first.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        row = QHBoxLayout()
        self.text_input = QLineEdit(self)
        self.text_input.setPlaceholderText("Text to read, like shala")
        self.text_input.returnPressed.connect(self.read)
        # A logography is typed by readings, like pinyin.
        self.ime = LogogramInput(self.text_input, self.input_context)
        row.addWidget(self.text_input, 1)
        self.read_button = Button("Read", "scan-text", "primary", tooltip="Read the text back into Forms", parent=self)
        self.read_button.clicked.connect(self.read)
        row.addWidget(self.read_button)
        self.content.addLayout(row)
        self.summary = label("", "muted", self)
        self.summary.setWordWrap(True)
        self.summary.hide()
        self.content.addWidget(self.summary)
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setItemDelegate(WrittenTextDelegate(self.list, "text"))
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(320)
        self.list.hide()
        self.content.addWidget(self.list)
        theme.changed.connect(self._show)

    def input_context(self) -> InputContext | None:
        if self.language is None or self.orthography is None:
            return None
        return InputContext(self.language, self.orthography, self.glyphs)

    def set_orthography(self, language: Language | None, orthography: Orthography | None):
        """Show an Orthography. The typed text is kept and read again, so changing the rules shows what changed."""
        self.language = language
        self.orthography = orthography
        self.ime.refresh()
        if orthography is not None:
            # A line edit can only show text, so drawn Graphemes come from the Glyphs loaded as a font.
            set_text_font(self.text_input, script_fonts.with_glyphs(script_font(orthography.script, READ_POINT_SIZE), self.glyphs, orthography.script))
        if self.text_input.text().strip():
            self.read()
        else:
            self.reading = None
            self._show()

    def read(self):
        if self.language is None or self.orthography is None or self.orthography not in self.language.orthographies:
            self.reading = None
        else:
            self.reading = self.language.read_spelling(self.orthography, self.text_input.text())
        self._show()

    def _show(self):
        self.list.clear()
        reading = self.reading
        if reading is None or not reading.words or self.orthography is None:
            self.summary.hide()
            self.list.hide()
            return
        muted = QBrush(QColor(theme.color("muted")))
        danger = QBrush(QColor(theme.color("danger")))
        font = script_font(self.orthography.script, READ_POINT_SIZE)
        writer = ScriptWriter(self.glyphs)
        for word in reading.words:
            heading = QListWidgetItem(self.list)
            set_written(heading, ("⟨", writer.write(word.text, self.orthography.script), "⟩"))
            heading.setFont(font)
            if word.failure is not None:
                item = QListWidgetItem(f"    {word.failure.message}", self.list)
                item.setForeground(danger)
                continue
            for candidate in word.candidates[:SHOWN_CANDIDATES]:
                item = QListWidgetItem(f"    /{candidate.form}/{_describe(candidate)}", self.list)
                if not candidate.is_entry:
                    item.setForeground(muted)
                if candidate.entries:
                    item.setData(Qt.ItemDataRole.UserRole, candidate.entries[0].id)
            hidden = len(word.candidates) - SHOWN_CANDIDATES
            if hidden > 0 or word.truncated:
                more = f"and {hidden} more" if hidden > 0 else "and maybe more"
                if word.truncated:
                    more += ". There are too many ways to read this word to try them all, but Lexicon Entries are always found"
                QListWidgetItem(f"    …{more}", self.list).setForeground(muted)
            for ambiguity in word.ambiguities:
                QListWidgetItem(f"    {ambiguity.message}", self.list).setForeground(muted)
        self.list.show()
        self.summary.setText(_summary(reading))
        self.summary.show()

def _describe(candidate: Candidate) -> str:
    # What goes after a candidate Form: the Entries that have it, and whether it breaks the Phonotactics.
    notes = []
    if candidate.entries:
        glosses = ", ".join(f"‘{entry.glosses[0]}’" if entry.glosses else "an Entry" for entry in candidate.entries)
        notes.append(f"{glosses} in the Lexicon")
    if candidate.breaks_phonotactics:
        notes.append("breaks the Phonotactics")
    return f"    {', '.join(notes)}" if notes else ""

def _summary(reading: TextReading) -> str:
    words = len(reading.words)
    failed = sum(1 for word in reading.words if not word.is_read)
    ambiguous = sum(1 for word in reading.words if word.is_ambiguous)
    parts = [f"Read {_plural(words, 'word')}."]
    if ambiguous:
        parts.append(f"{_plural(ambiguous, 'word')} can be read more than one way.")
    if failed:
        parts.append(f"{_plural(failed, 'word')} couldn't be read.")
    if not ambiguous and not failed:
        parts.append("Each one spells exactly one Form.")
    return " ".join(parts)

class OrthographyPage(QWidget):
    """Edit the picked Language's Orthographies and their Spelling Rules, and see what they can't spell."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.project: Project | None = None
        self.language: Language | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        self.scroll_area = scroll
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        body = QWidget(scroll)
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)

        self.header = PageHeader("Orthographies", "", body)
        layout.addWidget(self.header)
        self.list_card = OrthographyListCard(body)
        self.list_card.changed.connect(self._on_list_changed)
        self.list_card.orthography_picked.connect(self._show_orthography)
        layout.addWidget(self.list_card)
        self.orthography_card = OrthographyCard(body)
        self.orthography_card.changed.connect(self._on_orthography_changed)
        self.orthography_card.script_changed.connect(self._on_script_changed)
        layout.addWidget(self.orthography_card)
        self.entry_rules_card = EntryRulesCard(body)
        self.entry_rules_card.changed.connect(self._on_orthography_changed)
        self.entry_rules_card.script_changed.connect(self._on_script_changed)
        layout.addWidget(self.entry_rules_card)
        self.input_method_card = InputMethodCard(body)
        self.input_method_card.changed.connect(self.changed.emit)
        layout.addWidget(self.input_method_card)
        self.composition_card = CompositionCard(body)
        self.composition_card.changed.connect(self._on_orthography_changed)
        layout.addWidget(self.composition_card)
        self.conventions_card = ConventionsCard(body)
        self.conventions_card.changed.connect(self._on_conventions_changed)
        layout.addWidget(self.conventions_card)
        self.collation_card = CollationCard(body)
        self.collation_card.changed.connect(self.changed.emit)
        layout.addWidget(self.collation_card)
        self.gap_card = GapCard(body)
        layout.addWidget(self.gap_card)
        self.read_card = ReadBackCard(body)
        layout.addWidget(self.read_card)
        self.empty = EmptyState("spell-check", "Pick an Orthography", "Pick an Orthography above to see its Spelling Rules, or add one.", body)
        layout.addWidget(self.empty)
        layout.addStretch()
        self._show_orthography(None)

    def set_language(self, project: Project | None, language: Language | None):
        self.project = project
        self.language = language
        # Spellings are drawn with the Project's Glyphs on every card.
        glyphs = project.glyphs if project is not None else None
        for card in (self.orthography_card, self.entry_rules_card, self.input_method_card, self.conventions_card, self.collation_card, self.gap_card,
                     self.read_card):
            card.glyphs = glyphs
        self.entry_rules_card.project = project
        self.orthography_card.project = project
        self.list_card.set_language(project, language)
        self._update_header()
        # Start on the primary Orthography, so there's something to look at.
        self.list_card.pick(language.orthographies.primary if language is not None else None)
        self._show_orthography(self.list_card.picked())

    def refresh(self):
        """Redraw everything, keeping the picked Orthography, after the Scripts or the Lexicon changed somewhere else."""
        self.list_card.refresh()
        self._update_header()
        self._show_orthography(self.list_card.picked())

    def showEvent(self, a0):
        # The Lexicon and Scripts can change on other pages, so the rules and gaps are redrawn on the way in.
        super().showEvent(a0)
        if self.language is not None:
            self.refresh()

    def show_input_method(self, orthography: Orthography):
        """Pick a logography and scroll to its input method, like from the Keyboard Layout card."""
        self.list_card.pick(orthography)
        self._show_orthography(orthography)
        self.scroll_area.ensureWidgetVisible(self.input_method_card)

    def _update_header(self):
        name = self.language.name if self.language is not None else ""
        self.header.subtitle.setText(f"How {name} writes its Forms, in the Project's Scripts.")

    def _show_orthography(self, orthography: Orthography | None):
        # Picking the same one again keeps the picked rule and what's typed in the boxes.
        if orthography is not self.orthography_card.orthography:
            self.orthography_card.set_orthography(self.language, orthography)
            self.entry_rules_card.set_orthography(self.language, orthography)
            self.input_method_card.set_orthography(self.language, orthography)
            self.composition_card.set_orthography(orthography)
        else:
            self.orthography_card.refresh()
            self.entry_rules_card.refresh()
            self.input_method_card.refresh()
            self.composition_card.refresh()
        if orthography is not self.conventions_card.orthography:
            self.conventions_card.set_orthography(self.language, orthography)
        else:
            self.conventions_card.refresh()
        if orthography is not self.collation_card.orthography:
            self.collation_card.set_orthography(orthography)
        else:
            self.collation_card.refresh()
        self.gap_card.show_gaps(self.language, orthography)
        self.read_card.set_orthography(self.language, orthography)
        self.orthography_card.setVisible(orthography is not None)
        self.entry_rules_card.setVisible(orthography is not None)
        # Only a logography has an input method, which the card works out for itself.
        if orthography is None:
            self.input_method_card.hide()
        self.composition_card.setVisible(orthography is not None)
        self.conventions_card.setVisible(orthography is not None)
        self.collation_card.setVisible(orthography is not None)
        self.gap_card.setVisible(orthography is not None)
        self.read_card.setVisible(orthography is not None)
        self.empty.setVisible(orthography is None)

    def _on_list_changed(self):
        self._update_header()
        # The picked Orthography may have been renamed or removed.
        self._show_orthography(self.list_card.picked())
        self.changed.emit()

    def _on_orthography_changed(self):
        # The list shows each one's Writing System Type, and the gaps follow the rules.
        self.list_card.refresh()
        # Only a logography offers to seed itself from the Lexicon, so that follows the Writing System Type.
        self.entry_rules_card.refresh()
        # New Entry Rules are new Logograms to type, and the Writing System Type says whether there's an input method.
        self.input_method_card.refresh()
        self.gap_card.show_gaps(self.language, self.orthography_card.orthography)
        self.read_card.set_orthography(self.language, self.orthography_card.orthography)
        # The preview of how a Sentence is written follows the Spelling Rules too.
        self.conventions_card.refresh()
        self.changed.emit()

    def _on_script_changed(self):
        # Every card shows the Orthography's Script, and the Scripts page and Lexicon show its Graphemes.
        self.refresh()
        self.changed.emit()

    def _on_conventions_changed(self):
        # Texts are written with the conventions, so the Texts page follows, and Read Back splits words with them.
        self.read_card.set_orthography(self.language, self.orthography_card.orthography)
        self.changed.emit()

__all__ = ["BROKEN_CONTEXT_TIP", "EVERYWHERE", "SHOWN_CANDIDATES", "GapCard", "OrthographyCard", "OrthographyListCard", "OrthographyPage", "ReadBackCard"]
