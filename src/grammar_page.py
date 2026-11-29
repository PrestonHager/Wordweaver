# grammar_page.py
#
# A daughter's Grammar is inherited from its first parent and Recalculated like its Entries (ADR 0005), so the page marks inherited records
# and keeps hand edits to them as Grammar Exceptions (see GrammarPage.keep_edits).

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from grammar_exception import GrammarContent
from icons import icon
from context_picker import ContextSidePicker
from entry_editor import morpheme_notation
from grammar import DerivationRule, GrammaticalCategory, InflectionAction, InflectionClass, InflectionRule, MorphologicalType, PartOfSpeech, Value, WordOrder, root_change_notation
from leipzig import leipzig_abbreviation
from morphological_type import TypeReading, mismatch_text, type_mismatch, type_name
from lexicon import AffixType, Entry, MorphemeRole
from sound_context import Context, check_context
from theme import theme
from widgets import Button, Card, PageHeader, label
from wordweaver_project import Language, Project

# Put after an inherited record's name in the lists, so you can tell it from the Language's own.
INHERITED = "    inherited"

def _inherited(record) -> str:
    return INHERITED if record.is_inherited else ""

class PartsOfSpeechCard(Card):
    """Lists a Language's Parts of Speech, with a box to add, rename, and remove them."""

    # Sent whenever a Part of Speech changes, so the Lexicon can show the new names.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        title_row.addWidget(label("PARTS OF SPEECH", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Add the Parts of Speech your Language has, like noun or verb. "
                       "You don't have to use the English ones.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Then the list, with how many Entries have each one.
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(220)
        self.list.currentItemChanged.connect(self._on_picked)
        self.content.addWidget(self.list)

        # Now the name box and the buttons.
        row = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like noun")
        self.name_input.returnPressed.connect(self.add_part_of_speech)
        row.addWidget(self.name_input, 1)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_part_of_speech)
        row.addWidget(self.add_button)
        self.rename_button = Button("Rename", "pencil", parent=self)
        self.rename_button.clicked.connect(self.rename_part_of_speech)
        row.addWidget(self.rename_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_part_of_speech)
        row.addWidget(self.remove_button)
        self.content.addLayout(row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

    def set_language(self, language: Language | None):
        self.language = language
        self.name_input.clear()
        self.error.hide()
        self.refresh()

    def refresh(self):
        parts = self.language.grammar.parts_of_speech if self.language is not None else []
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        for part_of_speech in parts:
            assert self.language is not None
            count = len(self.language.lexicon.with_part_of_speech(part_of_speech))
            item = QListWidgetItem(f"{part_of_speech.name}    {count} Entr{'y' if count == 1 else 'ies'}{_inherited(part_of_speech)}", self.list)
            item.setData(Qt.ItemDataRole.UserRole, part_of_speech.id)
            if part_of_speech is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(parts)))
        self._update_buttons()

    def picked(self) -> PartOfSpeech | None:
        item = self.list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.grammar.get_part_of_speech(item.data(Qt.ItemDataRole.UserRole))

    def _on_picked(self):
        # Put the picked name in the box, so it's ready to rename.
        picked = self.picked()
        if picked is not None:
            self.name_input.setText(picked.name)
        self._update_buttons()

    def _update_buttons(self):
        picked = self.picked() is not None
        self.rename_button.setEnabled(picked)
        self.remove_button.setEnabled(picked)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def add_part_of_speech(self):
        if self.language is None:
            return
        try:
            self.language.grammar.add_part_of_speech(self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.name_input.clear()
        self.list.setCurrentItem(None)
        self.refresh()
        self.changed.emit()

    def rename_part_of_speech(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        try:
            self.language.grammar.rename_part_of_speech(picked, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def remove_part_of_speech(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        # Removing one clears it from its Entries, so ask first if any have it.
        count = len(self.language.lexicon.with_part_of_speech(picked))
        if count:
            entries = "1 Entry has" if count == 1 else f"{count} Entries have"
            answer = QMessageBox.question(self, "Remove Part of Speech",
                                          f"{entries} the Part of Speech \"{picked.name}\". Remove it and clear it from them?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.language.grammar.remove_part_of_speech(picked)
        self._show_error(None)
        self.name_input.clear()
        self.refresh()
        self.changed.emit()

class CategoriesCard(Card):
    """Lists a Language's Grammatical Categories in order, with the Parts of Speech each applies to and its Values."""

    # Sent whenever a Category or Value changes.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        title_row.addWidget(label("GRAMMATICAL CATEGORIES", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Add what your Language marks, like tense, number, or case, then give each one its Values. "
                       "Paradigms list them in this order.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Then the Categories on the left, and the picked Category's links and Values on the right.
        body = QHBoxLayout()
        left = QVBoxLayout()
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumWidth(200)
        self.list.setMinimumHeight(120)
        self.list.setMaximumHeight(260)
        self.list.currentItemChanged.connect(self._on_picked)
        left.addWidget(self.list)
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like tense")
        self.name_input.returnPressed.connect(self.add_category)
        left.addWidget(self.name_input)
        row = QHBoxLayout()
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_category)
        row.addWidget(self.add_button)
        self.rename_button = Button("Rename", "pencil", parent=self)
        self.rename_button.clicked.connect(self.rename_category)
        row.addWidget(self.rename_button)
        self.up_button = Button(icon="arrow-up", tooltip="Move this Category up", parent=self)
        self.up_button.clicked.connect(lambda: self.move_category(-1))
        row.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Move this Category down", parent=self)
        self.down_button.clicked.connect(lambda: self.move_category(1))
        row.addWidget(self.down_button)
        self.remove_button = Button(icon="trash-2", variant="danger", tooltip="Remove this Category and its Values", parent=self)
        self.remove_button.clicked.connect(self.remove_category)
        row.addWidget(self.remove_button)
        row.addStretch()
        left.addLayout(row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        left.addWidget(self.error)
        left.addStretch()
        body.addLayout(left, 1)

        self.editor = QWidget(self)
        editor_layout = QVBoxLayout(self.editor)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        # Tick the Parts of Speech the Category applies to.
        editor_layout.addWidget(label("APPLIES TO", "section", self.editor))
        self.parts_list = QListWidget(self.editor)
        self.parts_list.setObjectName("EntryList")
        self.parts_list.setMaximumHeight(120)
        self.parts_list.itemChanged.connect(self._on_part_toggled)
        editor_layout.addWidget(self.parts_list)
        self.no_parts = label("Add Parts of Speech above to link them.", "muted", self.editor)
        editor_layout.addWidget(self.no_parts)
        # Now the Values, each with its gloss abbreviation.
        editor_layout.addWidget(label("VALUES", "section", self.editor))
        self.values_list = QListWidget(self.editor)
        self.values_list.setObjectName("EntryList")
        self.values_list.setMinimumHeight(80)
        self.values_list.setMaximumHeight(220)
        self.values_list.currentItemChanged.connect(self._on_value_picked)
        editor_layout.addWidget(self.values_list)
        value_row = QHBoxLayout()
        self.value_input = QLineEdit(self.editor)
        self.value_input.setPlaceholderText("Value, like past")
        self.value_input.textChanged.connect(self._suggest_abbreviation)
        self.value_input.returnPressed.connect(self.add_value)
        value_row.addWidget(self.value_input, 1)
        self.abbreviation_input = QLineEdit(self.editor)
        self.abbreviation_input.setPlaceholderText("Abbr.")
        self.abbreviation_input.setToolTip("The gloss abbreviation, like PST. Leave it blank to use the standard Leipzig one.")
        self.abbreviation_input.setMaximumWidth(90)
        self.abbreviation_input.returnPressed.connect(self.add_value)
        value_row.addWidget(self.abbreviation_input)
        editor_layout.addLayout(value_row)
        value_buttons = QHBoxLayout()
        self.add_value_button = Button("Add", "plus", "primary", parent=self.editor)
        self.add_value_button.clicked.connect(self.add_value)
        value_buttons.addWidget(self.add_value_button)
        self.save_value_button = Button("Save", "pencil", tooltip="Save the name and abbreviation", parent=self.editor)
        self.save_value_button.clicked.connect(self.save_value)
        value_buttons.addWidget(self.save_value_button)
        self.value_up_button = Button(icon="arrow-up", tooltip="Move this Value up", parent=self.editor)
        self.value_up_button.clicked.connect(lambda: self.move_value(-1))
        value_buttons.addWidget(self.value_up_button)
        self.value_down_button = Button(icon="arrow-down", tooltip="Move this Value down", parent=self.editor)
        self.value_down_button.clicked.connect(lambda: self.move_value(1))
        value_buttons.addWidget(self.value_down_button)
        self.remove_value_button = Button(icon="trash-2", variant="danger", tooltip="Remove this Value", parent=self.editor)
        self.remove_value_button.clicked.connect(self.remove_value)
        value_buttons.addWidget(self.remove_value_button)
        value_buttons.addStretch()
        editor_layout.addLayout(value_buttons)
        self.value_error = label("", "error", self.editor)
        self.value_error.setWordWrap(True)
        self.value_error.hide()
        editor_layout.addWidget(self.value_error)
        editor_layout.addStretch()
        body.addWidget(self.editor, 1)
        self.content.addLayout(body)

    def set_language(self, language: Language | None):
        self.language = language
        self.name_input.clear()
        self.value_input.clear()
        self.abbreviation_input.clear()
        self.list.setCurrentItem(None)
        self._show_error(None)
        self._show_value_error(None)
        self.refresh()

    def refresh(self):
        # First, refill the Categories, keeping the pick.
        categories = self.language.grammar.categories if self.language is not None else []
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        for category in categories:
            item = QListWidgetItem(f"{category.name}    {len(category.values)} Value{'' if len(category.values) == 1 else 's'}{_inherited(category)}", self.list)
            item.setData(Qt.ItemDataRole.UserRole, category.id)
            if category is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(categories)))
        # Then the picked Category's side.
        self._refresh_editor()
        self._update_buttons()

    def _refresh_editor(self):
        category = self.picked()
        self.editor.setEnabled(category is not None)
        # Tick the Parts of Speech it applies to.
        parts = self.language.grammar.parts_of_speech if self.language is not None else []
        self.parts_list.blockSignals(True)
        self.parts_list.clear()
        for part_of_speech in parts:
            item = QListWidgetItem(part_of_speech.name, self.parts_list)
            item.setData(Qt.ItemDataRole.UserRole, part_of_speech.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            linked = category is not None and part_of_speech.id in category.part_of_speech_ids
            item.setCheckState(Qt.CheckState.Checked if linked else Qt.CheckState.Unchecked)
        self.parts_list.blockSignals(False)
        self.parts_list.setVisible(bool(parts))
        self.no_parts.setVisible(not parts)
        # And list its Values, keeping the picked one.
        picked_value = self.picked_value()
        self.values_list.blockSignals(True)
        self.values_list.clear()
        for value in category.values if category is not None else ():
            text = f"{value.name}    {value.abbreviation}" if value.abbreviation else value.name
            item = QListWidgetItem(text + _inherited(value), self.values_list)
            item.setData(Qt.ItemDataRole.UserRole, value.id)
            if value is picked_value:
                self.values_list.setCurrentItem(item)
        self.values_list.blockSignals(False)

    def picked(self) -> GrammaticalCategory | None:
        item = self.list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.grammar.get_category(item.data(Qt.ItemDataRole.UserRole))

    def picked_value(self) -> Value | None:
        item = self.values_list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.grammar.get_value(item.data(Qt.ItemDataRole.UserRole))

    def _on_picked(self):
        # Put the picked name in the box, so it's ready to rename, and start the Values fresh.
        picked = self.picked()
        if picked is not None:
            self.name_input.setText(picked.name)
        self.values_list.setCurrentItem(None)
        self.value_input.clear()
        self.abbreviation_input.clear()
        self._show_value_error(None)
        self._refresh_editor()
        self._update_buttons()

    def _on_value_picked(self):
        picked = self.picked_value()
        if picked is not None:
            self.value_input.setText(picked.name)
            self.abbreviation_input.setText(picked.abbreviation)
        self._update_buttons()

    def _suggest_abbreviation(self, text: str):
        # Show the Leipzig abbreviation the Value would get, so you know you can leave it blank.
        self.abbreviation_input.setPlaceholderText(leipzig_abbreviation(text) or "Abbr.")

    def _update_buttons(self):
        category = self.picked()
        row = self.list.currentRow()
        self.rename_button.setEnabled(category is not None)
        self.remove_button.setEnabled(category is not None)
        self.up_button.setEnabled(category is not None and row > 0)
        self.down_button.setEnabled(category is not None and row < self.list.count() - 1)
        value = self.picked_value()
        value_row = self.values_list.currentRow()
        self.save_value_button.setEnabled(value is not None)
        self.remove_value_button.setEnabled(value is not None)
        self.value_up_button.setEnabled(value is not None and value_row > 0)
        self.value_down_button.setEnabled(value is not None and value_row < self.values_list.count() - 1)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _show_value_error(self, message: str | None):
        self.value_error.setText(message or "")
        self.value_error.setVisible(message is not None)

    def _changed(self):
        self.refresh()
        self.changed.emit()

    def add_category(self):
        if self.language is None:
            return
        try:
            category = self.language.grammar.add_category(self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self._changed()
        # Pick the new one, so you can give it Values right away.
        self.list.setCurrentRow(self.language.grammar.categories.index(category))

    def rename_category(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        try:
            self.language.grammar.rename_category(picked, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self._changed()

    def move_category(self, step: int):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        self.language.grammar.move_category(picked, self.list.currentRow() + step)
        self._changed()

    def remove_category(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        # Its Values go with it, and the Inflection rules that mark them, so ask first if it has any.
        if picked.values:
            rules = {rule.id for value in picked.values for rule in self.language.grammar.rules_marking(value)}
            also = f", and {len(rules)} Inflection rule{'' if len(rules) == 1 else 's'} that mark{'s' if len(rules) == 1 else ''} them" if rules else ""
            # Irregular Forms of cells with its Values go too.
            irregular = {f.id for value in picked.values for f in self.language.grammar.irregular_forms_with(value)}
            if irregular:
                also += f", and {_count(len(irregular), 'Irregular Form')}"
            answer = QMessageBox.question(self, "Remove Grammatical Category",
                                          f"Remove \"{picked.name}\" and its {len(picked.values)} Value{'' if len(picked.values) == 1 else 's'}{also}?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.language.grammar.remove_category(picked)
        self._show_error(None)
        self.name_input.clear()
        self._changed()

    def _on_part_toggled(self, item: QListWidgetItem):
        category = self.picked()
        if category is None or self.language is None:
            return
        grammar = self.language.grammar
        part_of_speech = grammar.get_part_of_speech(item.data(Qt.ItemDataRole.UserRole))
        if part_of_speech is None:
            return
        if item.checkState() == Qt.CheckState.Checked:
            grammar.link_category(category, part_of_speech)
        else:
            grammar.unlink_category(category, part_of_speech)
        self.changed.emit()

    def add_value(self):
        category = self.picked()
        if category is None or self.language is None:
            return
        # A blank abbreviation means use the Leipzig one, if there is one.
        abbreviation = self.abbreviation_input.text().strip() or None
        try:
            self.language.grammar.add_value(category, self.value_input.text(), abbreviation)
        except ValueError as e:
            self._show_value_error(str(e))
            return
        self._show_value_error(None)
        self.values_list.setCurrentItem(None)
        self.value_input.clear()
        self.abbreviation_input.clear()
        self._changed()

    def save_value(self):
        value = self.picked_value()
        if value is None or self.language is None:
            return
        grammar = self.language.grammar
        abbreviation = self.abbreviation_input.text()
        # Renaming can update a Leipzig abbreviation by itself, so only set it when you changed it.
        touched = abbreviation.strip() != value.abbreviation
        try:
            grammar.rename_value(value, self.value_input.text())
        except ValueError as e:
            self._show_value_error(str(e))
            return
        if touched:
            grammar.set_abbreviation(value, abbreviation)
        self.abbreviation_input.setText(value.abbreviation)
        self._show_value_error(None)
        self._changed()

    def move_value(self, step: int):
        value = self.picked_value()
        if value is None or self.language is None:
            return
        self.language.grammar.move_value(value, self.values_list.currentRow() + step)
        self._changed()

    def remove_value(self):
        value = self.picked_value()
        if value is None or self.language is None:
            return
        # The Inflection rules that mark it go with it, so ask first if there are any.
        # The same goes for Irregular Forms of cells with it.
        rules = self.language.grammar.rules_marking(value)
        irregular = self.language.grammar.irregular_forms_with(value)
        if rules or irregular:
            lost = [_count(len(rules), "Inflection rule"), _count(len(irregular), "Irregular Form")]
            answer = QMessageBox.question(self, "Remove Value",
                                          f"Remove \"{value.name}\"? That also removes {' and '.join(item for item in lost if item)}.")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.language.grammar.remove_value(value)
        self.values_list.setCurrentItem(None)
        self.value_input.clear()
        self.abbreviation_input.clear()
        self._show_value_error(None)
        self._changed()

class InflectionRulesCard(Card):
    """Lists the Inflection rules of one of a Part of Speech's Inflection Classes in order, with a box to add and edit them.

    Each rule marks one or more Values and attaches a prefix or suffix Affix Entry, or changes a sound in the Root.
    """

    # Sent whenever a rule changes, so the Paradigms can be shown again.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None

        # First, the title, a short how-to, and the Part of Speech picker.
        title_row = QHBoxLayout()
        title_row.addWidget(label("INFLECTION RULES", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Pick the Values a rule marks and the prefix or suffix Affix it attaches, or the sound it changes in the Root, like i → a for sing and sang. "
                       "Rules run from the top down, so suffixes stack in this order. Tick two Values for a fusional ending. "
                       "Rules that mark the same Values are alternatives, and the first whose condition fits is used.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        picker_row = QHBoxLayout()
        picker_row.addWidget(label("Part of Speech", "muted", self))
        self.part_of_speech_picker = QComboBox(self)
        self.part_of_speech_picker.setMinimumWidth(160)
        self.part_of_speech_picker.currentIndexChanged.connect(self._on_part_of_speech_picked)
        picker_row.addWidget(self.part_of_speech_picker)
        picker_row.addWidget(label("Class", "muted", self))
        self.class_picker = QComboBox(self)
        self.class_picker.setMinimumWidth(140)
        self.class_picker.currentIndexChanged.connect(self._on_class_picked)
        picker_row.addWidget(self.class_picker)
        picker_row.addStretch()
        self.content.addLayout(picker_row)
        self.no_parts = label("Add a Part of Speech above to give it Inflection rules.", "muted", self)
        self.content.addWidget(self.no_parts)

        # Then the rules on the left, and the Values and Affix for a rule on the right.
        self.body = QWidget(self)
        body = QHBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        self.list = QListWidget(self.body)
        self.list.setObjectName("EntryList")
        self.list.setMinimumWidth(200)
        self.list.setMinimumHeight(120)
        self.list.setMaximumHeight(260)
        self.list.currentItemChanged.connect(self._on_picked)
        left.addWidget(self.list)
        row = QHBoxLayout()
        self.add_button = Button("Add", "plus", "primary", parent=self.body)
        self.add_button.clicked.connect(self.add_rule)
        row.addWidget(self.add_button)
        self.save_button = Button("Save", "pencil", tooltip="Save the picked rule's Values, Affix, and condition", parent=self.body)
        self.save_button.clicked.connect(self.save_rule)
        row.addWidget(self.save_button)
        self.up_button = Button(icon="arrow-up", tooltip="Run this rule earlier", parent=self.body)
        self.up_button.clicked.connect(lambda: self.move_rule(-1))
        row.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Run this rule later", parent=self.body)
        self.down_button.clicked.connect(lambda: self.move_rule(1))
        row.addWidget(self.down_button)
        self.remove_button = Button(icon="trash-2", variant="danger", tooltip="Remove this rule", parent=self.body)
        self.remove_button.clicked.connect(self.remove_rule)
        row.addWidget(self.remove_button)
        row.addStretch()
        left.addLayout(row)
        self.error = label("", "error", self.body)
        self.error.setWordWrap(True)
        self.error.hide()
        left.addWidget(self.error)
        left.addStretch()
        body.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(label("MARKS", "section", self.body))
        self.values_list = QListWidget(self.body)
        self.values_list.setObjectName("EntryList")
        self.values_list.setMaximumHeight(180)
        right.addWidget(self.values_list)
        self.no_values = label("Link Grammatical Categories with Values to this Part of Speech first.", "muted", self.body)
        self.no_values.setWordWrap(True)
        right.addWidget(self.no_values)
        self._add_action_picker(right)
        self.attaches_label = label("ATTACHES", "section", self.body)
        right.addWidget(self.attaches_label)
        self.affix_picker = QComboBox(self.body)
        right.addWidget(self.affix_picker)
        self.no_affixes = label("Make a prefix or suffix Affix Entry in the Lexicon first.", "muted", self.body)
        self.no_affixes.setWordWrap(True)
        right.addWidget(self.no_affixes)
        self._add_change_fields(right)
        self._add_condition_fields(right)
        right.addStretch()
        body.addLayout(right, 1)
        self.content.addWidget(self.body)

    def _add_condition_fields(self, layout: QVBoxLayout):
        # The condition reads before _ after, where the _ is the Affix, like Vowel _ for after a vowel.
        layout.addWidget(label("WHEN", "section", self.body))
        row = QHBoxLayout()
        self.before_picker = ContextSidePicker("What comes before the Affix", self.body)
        row.addWidget(self.before_picker, 1)
        row.addWidget(label("_", parent=self.body))
        self.after_picker = ContextSidePicker("What comes after the Affix", self.body)
        row.addWidget(self.after_picker, 1)
        layout.addLayout(row)
        hint = label("The _ is where the Affix goes, or the sound that changes. Leave both on anything to always use it.", "muted", self.body)
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def _picked_condition(self) -> Context:
        return Context(self.before_picker.side(), self.after_picker.side())

    def _refresh_condition(self, rule: InflectionRule | None):
        # Show the picked rule's condition, or keep what was picked when nothing's picked.
        self.before_picker.set_language(self.language)
        self.after_picker.set_language(self.language)
        if rule is not None:
            self.before_picker.set_side(rule.condition.before)
            self.after_picker.set_side(rule.condition.after)

    def _add_action_picker(self, layout: QVBoxLayout):
        # A rule either attaches an Affix or changes a sound in the Root, and only that one's fields are shown.
        layout.addWidget(label("DOES", "section", self.body))
        self.action_picker = QComboBox(self.body)
        self.action_picker.addItem("Attach an Affix", int(InflectionAction.AFFIX))
        self.action_picker.addItem("Change a sound in the Root", int(InflectionAction.ROOT_CHANGE))
        self.action_picker.currentIndexChanged.connect(self._show_action_fields)
        layout.addWidget(self.action_picker)

    def _add_change_fields(self, layout: QVBoxLayout):
        # The change reads X → Y, and the WHEN row under it is the A_B.
        self.changes_label = label("CHANGES", "section", self.body)
        layout.addWidget(self.changes_label)
        self.change_row = QWidget(self.body)
        row = QHBoxLayout(self.change_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.change_from_picker = QComboBox(self.change_row)
        self.change_from_picker.setToolTip("The sound in the Root that changes")
        row.addWidget(self.change_from_picker, 1)
        row.addWidget(label("→", parent=self.change_row))
        self.change_to_picker = QComboBox(self.change_row)
        self.change_to_picker.setToolTip("What it turns into, or nothing to drop it")
        row.addWidget(self.change_to_picker, 1)
        layout.addWidget(self.change_row)
        self.no_phonemes = label("Add Phonemes to the Phoneme Inventory first.", "muted", self.body)
        self.no_phonemes.setWordWrap(True)
        layout.addWidget(self.no_phonemes)

    def _picked_action(self) -> InflectionAction:
        return InflectionAction(self.action_picker.currentData())

    def _refresh_change(self, rule: InflectionRule | None):
        # First, refill the X and Y pickers from the Phoneme Inventory, keeping what was picked.
        phonemes = list(self.language.inventory) if self.language is not None else []
        if rule is not None and rule.is_root_change:
            picked_from = rule.change_from.symbol if rule.change_from is not None else None
            picked_to = rule.change_to.symbol if rule.change_to is not None else ""
        else:
            picked_from, picked_to = self.change_from_picker.currentData(), self.change_to_picker.currentData()
        self.change_from_picker.clear()
        self.change_to_picker.clear()
        # Y can be nothing, which deletes the sound. Its data is "" so it isn't mixed up with no pick at all.
        self.change_to_picker.addItem("∅ nothing", "")
        for phoneme in phonemes:
            self.change_from_picker.addItem(f"/{phoneme.symbol}/", phoneme.symbol)
            self.change_to_picker.addItem(f"/{phoneme.symbol}/", phoneme.symbol)
        self.change_from_picker.setCurrentIndex(max(self.change_from_picker.findData(picked_from), 0))
        # A new pick for Y starts on the second Phoneme, so X → Y changes something.
        to_index = self.change_to_picker.findData(picked_to)
        self.change_to_picker.setCurrentIndex(to_index if to_index >= 0 else min(2, self.change_to_picker.count() - 1))
        # Then show the rule's action.
        if rule is not None:
            self.action_picker.setCurrentIndex(self.action_picker.findData(int(rule.action)))
        self._show_action_fields()

    def _show_action_fields(self):
        root_change = self._picked_action() is InflectionAction.ROOT_CHANGE
        has_affixes = self.affix_picker.count() > 0
        self.attaches_label.setVisible(not root_change)
        self.affix_picker.setVisible(not root_change and has_affixes)
        self.no_affixes.setVisible(not root_change and not has_affixes)
        has_phonemes = self.change_from_picker.count() > 0
        self.changes_label.setVisible(root_change)
        self.change_row.setVisible(root_change and has_phonemes)
        self.no_phonemes.setVisible(root_change and not has_phonemes)

    def _picked_change(self) -> tuple[str | None, str | None]:
        # Y of "" is nothing, which deletes the sound.
        return self.change_from_picker.currentData(), self.change_to_picker.currentData() or None

    def set_language(self, language: Language | None):
        self.language = language
        self.list.setCurrentItem(None)
        self._show_error(None)
        self.refresh()

    def picked_part_of_speech(self) -> PartOfSpeech | None:
        if self.language is None:
            return None
        id = self.part_of_speech_picker.currentData()
        return self.language.grammar.get_part_of_speech(id) if id is not None else None

    def inflection_class(self) -> InflectionClass | None:
        part_of_speech = self.picked_part_of_speech()
        if part_of_speech is None or self.language is None:
            return None
        picked = self.language.grammar.get_inflection_class(self.class_picker.currentData())
        if picked is not None and picked.part_of_speech_id == part_of_speech.id:
            return picked
        return self.language.grammar.default_inflection_class(part_of_speech)

    def show_class(self, inflection_class: InflectionClass):
        """Show the rules of an Inflection Class, picking its Part of Speech too."""
        self.part_of_speech_picker.setCurrentIndex(max(self.part_of_speech_picker.findData(inflection_class.part_of_speech_id), 0))
        self._refresh_class_picker()
        self.class_picker.setCurrentIndex(max(self.class_picker.findData(inflection_class.id), 0))

    def _refresh_class_picker(self):
        # Fill in the picked Part of Speech's Classes, default first, keeping the pick if it's still there.
        part_of_speech = self.picked_part_of_speech()
        classes = self.language.grammar.inflection_classes_for(part_of_speech) if self.language is not None and part_of_speech is not None else []
        picked_id = self.class_picker.currentData()
        self.class_picker.blockSignals(True)
        self.class_picker.clear()
        for inflection_class in classes:
            self.class_picker.addItem(inflection_class.name, inflection_class.id)
        self.class_picker.setCurrentIndex(max(self.class_picker.findData(picked_id), 0))
        self.class_picker.blockSignals(False)
        self.class_picker.setVisible(bool(classes))

    def _on_class_picked(self):
        self.list.setCurrentItem(None)
        self._show_error(None)
        self._refresh_rules()
        self._refresh_choices()
        self._update_buttons()

    def picked(self) -> InflectionRule | None:
        item = self.list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.grammar.get_inflection_rule(item.data(Qt.ItemDataRole.UserRole))

    def refresh(self):
        # First, refill the Part of Speech picker, keeping the pick.
        grammar = self.language.grammar if self.language is not None else None
        parts = grammar.parts_of_speech if grammar is not None else []
        picked_id = self.part_of_speech_picker.currentData()
        self.part_of_speech_picker.blockSignals(True)
        self.part_of_speech_picker.clear()
        for part_of_speech in parts:
            self.part_of_speech_picker.addItem(part_of_speech.name, part_of_speech.id)
        self.part_of_speech_picker.setCurrentIndex(max(self.part_of_speech_picker.findData(picked_id), 0))
        self.part_of_speech_picker.blockSignals(False)
        self.part_of_speech_picker.setVisible(bool(parts))
        self.no_parts.setVisible(not parts)
        self.body.setVisible(bool(parts))
        self._refresh_class_picker()
        # Then the rules, the Values they can mark, and the Affixes.
        self._refresh_rules()
        self._refresh_choices()
        self._update_buttons()

    def _refresh_rules(self):
        inflection_class = self.inflection_class()
        rules = inflection_class.rules if inflection_class is not None else ()
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        # Number the rules, since their order decides which one wins.
        for number, rule in enumerate(rules, 1):
            item = QListWidgetItem(f"{number}. {self._describe(rule)}{_inherited(rule)}", self.list)
            item.setData(Qt.ItemDataRole.UserRole, rule.id)
            if rule is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(rules)))

    def _describe(self, rule: InflectionRule) -> str:
        # Show the Values the way a gloss would, like PST.PL, then the Affix, like -tum.
        assert self.language is not None
        grammar = self.language.grammar
        values = ".".join(v.abbreviation or v.name for v in grammar.values_of_rule(rule))
        if rule.is_root_change:
            return self._describe_root_change(rule, values)
        affix = grammar.affix_of(rule)
        text = f"{values}    {morpheme_notation(affix) if affix is not None else '?'}"
        if affix is not None and affix.glosses:
            text += f"  ‘{affix.glosses[0]}’"
        if not rule.condition.is_empty:
            text += f"  / {rule.condition}"
        # A rule whose Category was unlinked, or whose Affix isn't a prefix or suffix anymore, doesn't do anything.
        part_of_speech = self.picked_part_of_speech()
        applies = part_of_speech is not None and all(
            part_of_speech.id in grammar.category_of(v).part_of_speech_ids for v in grammar.values_of_rule(rule))
        if not applies or affix is None or affix.affix_type not in (AffixType.PREFIX, AffixType.SUFFIX) or not grammar.condition_is_live(rule):
            text += "  (not used)"
        return text

    def _describe_root_change(self, rule: InflectionRule, values: str) -> str:
        # Show it like PST    i → a / _ŋ, with the condition as part of the change.
        assert self.language is not None
        grammar = self.language.grammar
        text = f"{values}    {root_change_notation(rule)}"
        part_of_speech = self.picked_part_of_speech()
        applies = part_of_speech is not None and all(
            part_of_speech.id in grammar.category_of(v).part_of_speech_ids for v in grammar.values_of_rule(rule))
        if not applies or not grammar.rule_is_live(rule):
            text += "  (not used)"
        return text

    def _refresh_choices(self):
        # Tick the picked rule's Values, or keep what was ticked when nothing's picked.
        rule = self.picked()
        grammar = self.language.grammar if self.language is not None else None
        part_of_speech = self.picked_part_of_speech()
        ticked = set(rule.value_ids) if rule is not None else set(self._ticked_value_ids())
        self.values_list.clear()
        categories = grammar.categories_for(part_of_speech) if grammar is not None and part_of_speech is not None else []
        for category in categories:
            for value in category.values:
                item = QListWidgetItem(f"{category.name}: {value.name}", self.values_list)
                item.setData(Qt.ItemDataRole.UserRole, value.id)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if value.id in ticked else Qt.CheckState.Unchecked)
        has_values = self.values_list.count() > 0
        self.values_list.setVisible(has_values)
        self.no_values.setVisible(not has_values)
        # Then the prefix and suffix Affixes, picking the rule's one.
        picked_affix = rule.affix_id if rule is not None else self.affix_picker.currentData()
        self.affix_picker.clear()
        affixes = self.language.lexicon.with_role(MorphemeRole.AFFIX) if self.language is not None else []
        for affix in affixes:
            if affix.affix_type in (AffixType.PREFIX, AffixType.SUFFIX):
                gloss = f"  ‘{affix.glosses[0]}’" if affix.glosses else ""
                self.affix_picker.addItem(f"{morpheme_notation(affix)}{gloss}", affix.id)
        self.affix_picker.setCurrentIndex(max(self.affix_picker.findData(picked_affix), 0))
        has_affixes = self.affix_picker.count() > 0
        self.affix_picker.setVisible(has_affixes)
        self.no_affixes.setVisible(not has_affixes)
        self._refresh_condition(rule)
        self._refresh_change(rule)

    def _ticked_value_ids(self) -> list[int]:
        items = (self.values_list.item(i) for i in range(self.values_list.count()))
        return [item.data(Qt.ItemDataRole.UserRole) for item in items if item is not None and item.checkState() == Qt.CheckState.Checked]

    def _ticked_values(self) -> list[Value]:
        assert self.language is not None
        grammar = self.language.grammar
        return [v for id in self._ticked_value_ids() if (v := grammar.get_value(id)) is not None]

    def _picked_affix(self) -> Entry | None:
        id = self.affix_picker.currentData()
        return self.language.lexicon.get(id) if self.language is not None and id is not None else None

    def _on_part_of_speech_picked(self):
        self._refresh_class_picker()
        self.list.setCurrentItem(None)
        self._show_error(None)
        self.values_list.clear()
        self._refresh_rules()
        self._refresh_choices()
        self._update_buttons()

    def _on_picked(self):
        self._show_error(None)
        self._refresh_choices()
        self._update_buttons()

    def _update_buttons(self):
        rule = self.picked()
        row = self.list.currentRow()
        self.save_button.setEnabled(rule is not None)
        self.remove_button.setEnabled(rule is not None)
        self.up_button.setEnabled(rule is not None and row > 0)
        self.down_button.setEnabled(rule is not None and row < self.list.count() - 1)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _changed(self):
        self._show_error(None)
        self._refresh_rules()
        self._update_buttons()
        self.changed.emit()

    def add_rule(self):
        inflection_class = self.inflection_class()
        if inflection_class is None or self.language is None:
            return
        grammar = self.language.grammar
        try:
            if self._picked_action() is InflectionAction.ROOT_CHANGE:
                change_from, change_to = self._picked_change()
                if change_from is None:
                    self._show_error("Pick the sound to change.")
                    return
                rule = grammar.add_root_change_rule(inflection_class, self._ticked_values(), change_from, change_to, condition=self._picked_condition())
            else:
                affix = self._picked_affix()
                if affix is None:
                    self._show_error("Pick a prefix or suffix Affix to attach.")
                    return
                rule = grammar.add_inflection_rule(inflection_class, self._ticked_values(), affix, condition=self._picked_condition())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._changed()
        # Pick the new rule, so you can see what it marks.
        self.list.setCurrentRow(inflection_class.rules.index(rule))

    def save_rule(self):
        rule = self.picked()
        if rule is None or self.language is None:
            return
        affix = self._picked_affix()
        grammar = self.language.grammar
        root_change = self._picked_action() is InflectionAction.ROOT_CHANGE
        change_from, change_to = self._picked_change()
        if root_change and change_from is None:
            self._show_error("Pick the sound to change.")
            return
        # The Grammar refuses X → X too, but we check here so the Values aren't changed first.
        if root_change and change_from == change_to:
            self._show_error(f"/{change_from}/ → /{change_to}/ doesn't change anything")
            return
        if not root_change and affix is None and rule.is_root_change:
            self._show_error("Pick a prefix or suffix Affix to attach.")
            return
        try:
            # First, check the condition and the Values, so a bad one doesn't leave the rule half changed.
            condition = check_context(self._picked_condition(), self.language.inventory, self.language.classes)
            if root_change:
                assert change_from is not None
                grammar.edit_inflection_rule(rule, self._ticked_values())
                grammar.set_root_change(rule, change_from, change_to)
            else:
                grammar.edit_inflection_rule(rule, self._ticked_values(), affix)
            grammar.set_inflection_condition(rule, condition)
        except ValueError as e:
            self._show_error(str(e))
            return
        self._changed()

    def move_rule(self, step: int):
        rule = self.picked()
        if rule is None or self.language is None:
            return
        self.language.grammar.move_inflection_rule(rule, self.list.currentRow() + step)
        self._changed()

    def remove_rule(self):
        rule = self.picked()
        if rule is None or self.language is None:
            return
        self.language.grammar.remove_inflection_rule(rule)
        self.list.setCurrentItem(None)
        self._changed()

class InflectionClassesCard(Card):
    """Lists a Part of Speech's Inflection Classes, default first, with a box to add, rename, and remove them."""

    # Sent whenever a Class changes, so the rules card and the Lexicon can show it.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with the Class you pick, so the rules card can show its rules.
    class_picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None

        # First, the title, a short how-to, and the Part of Speech picker.
        title_row = QHBoxLayout()
        title_row.addWidget(label("INFLECTION CLASSES", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Split a Part of Speech into groups that inflect differently, like strong and weak verbs. "
                       "Entries use the default Class unless you pick another in the Entry editor.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        picker_row = QHBoxLayout()
        picker_row.addWidget(label("Part of Speech", "muted", self))
        self.part_of_speech_picker = QComboBox(self)
        self.part_of_speech_picker.setMinimumWidth(160)
        self.part_of_speech_picker.currentIndexChanged.connect(self._on_part_of_speech_picked)
        picker_row.addWidget(self.part_of_speech_picker)
        picker_row.addStretch()
        self.content.addLayout(picker_row)
        self.no_parts = label("Add a Part of Speech above to give it Inflection Classes.", "muted", self)
        self.content.addWidget(self.no_parts)

        # Then the Classes, with how many Entries are in each, and the name box and buttons.
        self.body = QWidget(self)
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget(self.body)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(180)
        self.list.currentItemChanged.connect(self._on_picked)
        body.addWidget(self.list)
        row = QHBoxLayout()
        self.name_input = QLineEdit(self.body)
        self.name_input.setPlaceholderText("Name, like strong")
        self.name_input.returnPressed.connect(self.add_class)
        row.addWidget(self.name_input, 1)
        self.add_button = Button("Add", "plus", "primary", parent=self.body)
        self.add_button.clicked.connect(self.add_class)
        row.addWidget(self.add_button)
        self.rename_button = Button("Rename", "pencil", parent=self.body)
        self.rename_button.clicked.connect(self.rename_class)
        row.addWidget(self.rename_button)
        self.remove_button = Button("Remove", "trash-2", "danger", tooltip="Remove this Class and its rules. Its Entries go back to the default.",
                                    parent=self.body)
        self.remove_button.clicked.connect(self.remove_class)
        row.addWidget(self.remove_button)
        body.addLayout(row)
        self.error = label("", "error", self.body)
        self.error.setWordWrap(True)
        self.error.hide()
        body.addWidget(self.error)
        self.content.addWidget(self.body)

    def set_language(self, language: Language | None):
        self.language = language
        self.name_input.clear()
        self.list.setCurrentItem(None)
        self._show_error(None)
        self.refresh()

    def picked_part_of_speech(self) -> PartOfSpeech | None:
        if self.language is None:
            return None
        id = self.part_of_speech_picker.currentData()
        return self.language.grammar.get_part_of_speech(id) if id is not None else None

    def picked(self) -> InflectionClass | None:
        item = self.list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.grammar.get_inflection_class(item.data(Qt.ItemDataRole.UserRole))

    def refresh(self):
        # First, refill the Part of Speech picker, keeping the pick.
        parts = self.language.grammar.parts_of_speech if self.language is not None else []
        picked_id = self.part_of_speech_picker.currentData()
        self.part_of_speech_picker.blockSignals(True)
        self.part_of_speech_picker.clear()
        for part_of_speech in parts:
            self.part_of_speech_picker.addItem(part_of_speech.name, part_of_speech.id)
        self.part_of_speech_picker.setCurrentIndex(max(self.part_of_speech_picker.findData(picked_id), 0))
        self.part_of_speech_picker.blockSignals(False)
        self.part_of_speech_picker.setVisible(bool(parts))
        self.no_parts.setVisible(not parts)
        self.body.setVisible(bool(parts))
        # Then the Classes.
        self._refresh_classes()

    def _refresh_classes(self):
        part_of_speech = self.picked_part_of_speech()
        classes = self.language.grammar.inflection_classes_for(part_of_speech) if self.language is not None and part_of_speech is not None else []
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        for inflection_class in classes:
            assert self.language is not None
            count = len(self.language.lexicon.with_inflection_class(inflection_class))
            default = "  (default)" if inflection_class.is_default else ""
            item = QListWidgetItem(f"{inflection_class.name}{default}    {count} Entr{'y' if count == 1 else 'ies'}{_inherited(inflection_class)}", self.list)
            item.setData(Qt.ItemDataRole.UserRole, inflection_class.id)
            if inflection_class is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(classes)))
        self._update_buttons()

    def _on_part_of_speech_picked(self):
        self.list.setCurrentItem(None)
        self.name_input.clear()
        self._show_error(None)
        self._refresh_classes()

    def _on_picked(self):
        # Put the picked name in the box, so it's ready to rename, and show its rules.
        picked = self.picked()
        if picked is not None:
            self.name_input.setText(picked.name)
            self.class_picked.emit(picked)
        self._update_buttons()

    def _update_buttons(self):
        picked = self.picked()
        self.rename_button.setEnabled(picked is not None)
        # Every Part of Speech needs its default Class, so only the others can go.
        self.remove_button.setEnabled(picked is not None and not picked.is_default)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _changed(self):
        self._show_error(None)
        self._refresh_classes()
        self.changed.emit()

    def add_class(self):
        part_of_speech = self.picked_part_of_speech()
        if part_of_speech is None or self.language is None:
            return
        try:
            self.language.grammar.add_inflection_class(part_of_speech, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self.name_input.clear()
        self.list.setCurrentItem(None)
        self._changed()

    def rename_class(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        try:
            self.language.grammar.rename_inflection_class(picked, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._changed()

    def remove_class(self):
        picked = self.picked()
        if picked is None or self.language is None or picked.is_default:
            return
        # Its rules go with it and its Entries go back to the default, so ask first if it has either.
        count = len(self.language.lexicon.with_inflection_class(picked))
        if count or picked.rules:
            entries = f"{count} Entr{'y' if count == 1 else 'ies'}"
            rules = f"{len(picked.rules)} Inflection rule{'' if len(picked.rules) == 1 else 's'}"
            answer = QMessageBox.question(self, "Remove Inflection Class",
                                          f"\"{picked.name}\" has {entries} and {rules}. Remove it, drop its rules, and move its Entries to the default Class?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.language.grammar.remove_inflection_class(picked)
        self.name_input.clear()
        self.list.setCurrentItem(None)
        self._changed()

class DerivationRulesCard(Card):
    """Lists a Language's Derivation rules, with a box to add, edit, and remove them.

    Each rule takes an Entry of one Part of Speech and makes a new one of another by attaching a prefix or suffix Affix.
    """

    # Sent whenever a rule changes, so the Lexicon's Derive action sees it.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        title_row.addWidget(label("DERIVATION RULES", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("A rule makes a new Entry from an existing one, like -ness turning an adjective into a noun. "
                       "Use Derive on the Lexicon page to apply one.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        self.no_parts = label("Add a Part of Speech above to give it Derivation rules.", "muted", self)
        self.content.addWidget(self.no_parts)

        # Then the rules on the left, and the pickers for a rule on the right.
        self.body = QWidget(self)
        body = QHBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        self.list = QListWidget(self.body)
        self.list.setObjectName("EntryList")
        self.list.setMinimumWidth(200)
        self.list.setMinimumHeight(100)
        self.list.setMaximumHeight(220)
        self.list.currentItemChanged.connect(self._on_picked)
        left.addWidget(self.list)
        row = QHBoxLayout()
        self.add_button = Button("Add", "plus", "primary", parent=self.body)
        self.add_button.clicked.connect(self.add_rule)
        row.addWidget(self.add_button)
        self.save_button = Button("Save", "pencil", tooltip="Save the picked rule's Parts of Speech and Affix", parent=self.body)
        self.save_button.clicked.connect(self.save_rule)
        row.addWidget(self.save_button)
        self.remove_button = Button(icon="trash-2", variant="danger", tooltip="Remove this rule", parent=self.body)
        self.remove_button.clicked.connect(self.remove_rule)
        row.addWidget(self.remove_button)
        row.addStretch()
        left.addLayout(row)
        self.error = label("", "error", self.body)
        self.error.setWordWrap(True)
        self.error.hide()
        left.addWidget(self.error)
        left.addStretch()
        body.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(label("FROM", "section", self.body))
        self.source_picker = QComboBox(self.body)
        right.addWidget(self.source_picker)
        right.addWidget(label("TO", "section", self.body))
        self.target_picker = QComboBox(self.body)
        right.addWidget(self.target_picker)
        right.addWidget(label("ATTACHES", "section", self.body))
        self.affix_picker = QComboBox(self.body)
        right.addWidget(self.affix_picker)
        self.no_affixes = label("Make a prefix or suffix Affix Entry in the Lexicon first.", "muted", self.body)
        self.no_affixes.setWordWrap(True)
        right.addWidget(self.no_affixes)
        right.addStretch()
        body.addLayout(right, 1)
        self.content.addWidget(self.body)

    def set_language(self, language: Language | None):
        self.language = language
        self.list.setCurrentItem(None)
        self._show_error(None)
        self.refresh()

    def picked(self) -> DerivationRule | None:
        item = self.list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.grammar.get_derivation_rule(item.data(Qt.ItemDataRole.UserRole))

    def refresh(self):
        grammar = self.language.grammar if self.language is not None else None
        parts = grammar.parts_of_speech if grammar is not None else []
        self.no_parts.setVisible(not parts)
        self.body.setVisible(bool(parts))
        self._refresh_rules()
        self._refresh_choices()
        self._update_buttons()

    def _refresh_rules(self):
        rules = self.language.grammar.derivation_rules if self.language is not None else []
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        for rule in rules:
            item = QListWidgetItem(self._describe(rule), self.list)
            item.setData(Qt.ItemDataRole.UserRole, rule.id)
            if rule is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(rules)))

    def _describe(self, rule: DerivationRule) -> str:
        # Show it like "adjective → noun    -nes  ‘NMLZ’".
        assert self.language is not None
        grammar = self.language.grammar
        affix = grammar.affix_of(rule)
        text = f"{grammar.source_of(rule).name} → {grammar.target_of(rule).name}    {morpheme_notation(affix) if affix is not None else '?'}"
        if affix is not None and affix.glosses:
            text += f"  ‘{affix.glosses[0]}’"
        # The Affix can be made a Root or an infix after the rule was made, and then the rule can't be used.
        if affix is None or affix.affix_type not in (AffixType.PREFIX, AffixType.SUFFIX):
            text += "  (not used)"
        return text

    def _refresh_choices(self):
        # Fill the pickers, picking the rule's choices, or keeping what was picked when nothing's picked.
        rule = self.picked()
        grammar = self.language.grammar if self.language is not None else None
        parts = grammar.parts_of_speech if grammar is not None else []
        for picker, rule_id in ((self.source_picker, rule.source_part_of_speech_id if rule is not None else None),
                                (self.target_picker, rule.target_part_of_speech_id if rule is not None else None)):
            picked_id = rule_id if rule_id is not None else picker.currentData()
            picker.clear()
            for part_of_speech in parts:
                picker.addItem(part_of_speech.name, part_of_speech.id)
            picker.setCurrentIndex(max(picker.findData(picked_id), 0))
        picked_affix = rule.affix_id if rule is not None else self.affix_picker.currentData()
        self.affix_picker.clear()
        affixes = self.language.lexicon.with_role(MorphemeRole.AFFIX) if self.language is not None else []
        for affix in affixes:
            if affix.affix_type in (AffixType.PREFIX, AffixType.SUFFIX):
                gloss = f"  ‘{affix.glosses[0]}’" if affix.glosses else ""
                self.affix_picker.addItem(f"{morpheme_notation(affix)}{gloss}", affix.id)
        self.affix_picker.setCurrentIndex(max(self.affix_picker.findData(picked_affix), 0))
        has_affixes = self.affix_picker.count() > 0
        self.affix_picker.setVisible(has_affixes)
        self.no_affixes.setVisible(not has_affixes)

    def _picked_part_of_speech(self, picker: QComboBox) -> PartOfSpeech | None:
        id = picker.currentData()
        return self.language.grammar.get_part_of_speech(id) if self.language is not None and id is not None else None

    def _picked_affix(self) -> Entry | None:
        id = self.affix_picker.currentData()
        return self.language.lexicon.get(id) if self.language is not None and id is not None else None

    def _on_picked(self):
        self._show_error(None)
        self._refresh_choices()
        self._update_buttons()

    def _update_buttons(self):
        rule = self.picked()
        self.save_button.setEnabled(rule is not None)
        self.remove_button.setEnabled(rule is not None)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _changed(self):
        self._show_error(None)
        self._refresh_rules()
        self._update_buttons()
        self.changed.emit()

    def add_rule(self):
        if self.language is None:
            return
        source = self._picked_part_of_speech(self.source_picker)
        target = self._picked_part_of_speech(self.target_picker)
        affix = self._picked_affix()
        if source is None or target is None:
            return
        if affix is None:
            self._show_error("Pick a prefix or suffix Affix to attach.")
            return
        try:
            rule = self.language.grammar.add_derivation_rule(source, target, affix)
        except ValueError as e:
            self._show_error(str(e))
            return
        self._changed()
        # Pick the new rule, so you can see it.
        self.list.setCurrentRow(self.language.grammar.derivation_rules.index(rule))

    def save_rule(self):
        rule = self.picked()
        if rule is None or self.language is None:
            return
        try:
            self.language.grammar.edit_derivation_rule(rule, self._picked_part_of_speech(self.source_picker),
                                                       self._picked_part_of_speech(self.target_picker), self._picked_affix())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._changed()

    def remove_rule(self):
        rule = self.picked()
        if rule is None or self.language is None:
            return
        # The Entries it made stay, so we only warn when there are some.
        made = self.language.grammar.derived_with(rule)
        if made:
            question = (f"Remove this Derivation rule? The {len(made)} Entr{'y' if len(made) == 1 else 'ies'} it made will stay, "
                        "but won't say which rule made them anymore.")
            if QMessageBox.question(self, "Remove Derivation Rule", question) != QMessageBox.StandardButton.Yes:
                return
        self.language.grammar.remove_derivation_rule(rule)
        self.list.setCurrentItem(None)
        self._changed()

class WordOrderCard(Card):
    """Picks the Language's Word Order and Morphological Type."""

    # Sent whenever either one is picked.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None
        self.content.addWidget(label("WORD ORDER AND MORPHOLOGICAL TYPE", "section"))
        how_to = label("How sentences are put together and how words are built. These only describe the Language for now.",
                       "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # First, the Word Order box.
        row = QHBoxLayout()
        row.addWidget(label("Word Order", parent=self))
        self.word_order = QComboBox(self)
        for order, text in ((WordOrder.SOV, "SOV (subject, object, verb)"), (WordOrder.SVO, "SVO (subject, verb, object)"),
                            (WordOrder.VSO, "VSO (verb, subject, object)"), (WordOrder.VOS, "VOS (verb, object, subject)"),
                            (WordOrder.OVS, "OVS (object, verb, subject)"), (WordOrder.OSV, "OSV (object, subject, verb)"),
                            (WordOrder.FREE, "Free (any order)")):
            self.word_order.addItem(text, order)
        self.word_order.currentIndexChanged.connect(self._on_word_order)
        row.addWidget(self.word_order)
        row.addStretch()
        self.content.addLayout(row)

        # Then the Morphological Type box.
        row = QHBoxLayout()
        row.addWidget(label("Morphological Type", parent=self))
        self.morphological_type = QComboBox(self)
        for kind, text in ((MorphologicalType.ISOLATING, "Isolating (one morpheme per word)"),
                           (MorphologicalType.AGGLUTINATIVE, "Agglutinative (affixes stack, one meaning each)"),
                           (MorphologicalType.FUSIONAL, "Fusional (one affix, many meanings)"),
                           (MorphologicalType.POLYSYNTHETIC, "Polysynthetic (whole sentences in one word)")):
            self.morphological_type.addItem(text, kind)
        self.morphological_type.currentIndexChanged.connect(self._on_morphological_type)
        row.addWidget(self.morphological_type)
        row.addStretch()
        self.content.addLayout(row)

        # Under it, a hint when the Grammar no longer looks like the type picked (#126). Only "Use" changes the type, never the app.
        self.type_hint = MorphologicalTypeHint(self)
        self.type_hint.use_button.clicked.connect(self._use_hinted_type)
        self.content.addWidget(self.type_hint)

    def set_language(self, language: Language | None):
        self.language = language
        # Set the boxes without their signals, so showing a Language doesn't count as editing it.
        for box in (self.word_order, self.morphological_type):
            box.blockSignals(True)
        if language is not None:
            self.word_order.setCurrentIndex(self.word_order.findData(language.grammar.word_order))
            self.morphological_type.setCurrentIndex(self.morphological_type.findData(language.grammar.morphological_type))
        for box in (self.word_order, self.morphological_type):
            box.blockSignals(False)
            box.setEnabled(language is not None)
        self.refresh_hint()

    def refresh_hint(self):
        """Show the hint when the Grammar looks like another Morphological Type than the one picked, and hide it otherwise."""
        reading = type_mismatch(self.language.grammar, self.language.lexicon) if self.language is not None else None
        self.type_hint.show_reading(self.language, reading)

    def _use_hinted_type(self):
        # Picking it in the box counts as the user's edit, so a daughter keeps it as a Grammar Exception.
        reading = self.type_hint.reading
        if reading is not None:
            self.morphological_type.setCurrentIndex(self.morphological_type.findData(reading.type))

    def _on_word_order(self, _index: int):
        if self.language is not None:
            self.language.grammar.word_order = self.word_order.currentData()
            self.changed.emit()

    def _on_morphological_type(self, _index: int):
        if self.language is not None:
            self.language.grammar.morphological_type = self.morphological_type.currentData()
            self.changed.emit()
            self.refresh_hint()

class MorphologicalTypeHint(QFrame):
    """A note that the Grammar looks like another Morphological Type than its label, with why and a button to use that type.

    It's a hint, not an error: the label is the user's, so only the button changes it.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("hint", True)
        self.reading: TypeReading | None = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        self.icon = label("", parent=self)
        self.icon.setFixedSize(QSize(16, 16))
        self.icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        self.text = label("", parent=self)
        self.text.setWordWrap(True)
        layout.addWidget(self.text, 1)
        self.use_button = Button("", parent=self)
        layout.addWidget(self.use_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self._draw_icon()
        theme.changed.connect(self._draw_icon)
        self.hide()

    def _draw_icon(self):
        try:
            self.icon.setPixmap(icon("info", "accent", size=16).pixmap(QSize(16, 16)))
        except RuntimeError:
            # The widget was deleted, so stop updating it.
            theme.changed.disconnect(self._draw_icon)

    def show_reading(self, language: Language | None, reading: TypeReading | None):
        self.reading = reading
        self.setVisible(language is not None and reading is not None)
        if language is None or reading is None:
            return
        self.text.setText(mismatch_text(language.grammar, reading) + " It's your label, so the app won't change it.")
        self.use_button.setText(f"Use {type_name(reading.type).capitalize()}")
        self.use_button.setToolTip(f"Set {language.name}'s Morphological Type to {type_name(reading.type)}")

class InheritedGrammarCard(Card):
    """Says where a daughter's Grammar comes from, and how many hand edits to it are kept, with a button to undo them. Hidden for a Language with no parents."""

    # Sent when the kept edits are undone.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None
        self.project: Project | None = None
        self.content.addWidget(label("INHERITED GRAMMAR", "section"))
        self.text = label("", "muted", self)
        self.text.setWordWrap(True)
        self.content.addWidget(self.text)
        row = QHBoxLayout()
        self.undo_button = Button("Undo Kept Edits", "history", tooltip="Drop the Grammar Exceptions, so the next Recalculation brings back the parent's Grammar", parent=self)
        self.undo_button.clicked.connect(self.undo_kept_edits)
        row.addWidget(self.undo_button)
        row.addStretch()
        self.content.addLayout(row)
        self.hide()

    def set_language(self, language: Language | None, project: Project | None):
        self.language = language
        self.project = project
        self.refresh()

    def refresh(self):
        descent = self.project.descents.grammar_link(self.language) if self.project is not None and self.language is not None else None
        self.setVisible(descent is not None)
        if descent is None or self.project is None or self.language is None:
            return
        parent = self.project.descents.parent_of(descent)
        kept = len(self.project.descents.grammar_exceptions(descent))
        text = (f"{self.language.name}'s Grammar comes from {parent.name}, through its Language Changes, and Recalculating brings "
                f"{parent.name}'s edits down. The parts marked inherited come from there. Your edits to them, and to the Word Order "
                "and Morphological Type, are kept as Grammar Exceptions, so Recalculating doesn't undo them. ")
        text += f"{kept} {'is' if kept == 1 else 'are'} kept now." if kept else "None are kept yet."
        self.text.setText(text)
        self.undo_button.setEnabled(bool(kept))

    def undo_kept_edits(self):
        if self.project is None or self.language is None:
            return
        exceptions = self.project.descents.grammar_exceptions_into(self.language)
        if not exceptions:
            return
        question = (f"Drop the {len(exceptions)} kept edit{'' if len(exceptions) == 1 else 's'} to {self.language.name}'s inherited Grammar?\n\n"
                    f"The next time you Recalculate {self.language.name}, its inherited Grammar goes back to what its parent's makes.")
        if QMessageBox.question(self, "Undo Kept Edits", question) != QMessageBox.StandardButton.Yes:
            return
        for exception in exceptions:
            self.project.descents.remove_grammar_exception(exception)
        self.refresh()
        self.changed.emit()

class GrammarPage(QWidget):
    """Edit one Language's Grammar."""

    # Sent whenever the Grammar changes, so the Lexicon can show it.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.language: Language | None = None
        self.project: Project | None = None
        # What the Grammar held before the edit being made, so a daughter's hand edits can be kept (see keep_edits).
        self._before: GrammarContent | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        body = QWidget(scroll)
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)

        self.header = PageHeader("Grammar", "", body)
        layout.addWidget(self.header)
        self.inherited_card = InheritedGrammarCard(body)
        layout.addWidget(self.inherited_card)
        self.parts_of_speech_card = PartsOfSpeechCard(body)
        self.parts_of_speech_card.changed.connect(self.changed)
        layout.addWidget(self.parts_of_speech_card)
        self.categories_card = CategoriesCard(body)
        self.categories_card.changed.connect(self.changed)
        # Categories link to Parts of Speech, so show the new ones there too.
        self.parts_of_speech_card.changed.connect(self.categories_card.refresh)
        layout.addWidget(self.categories_card)
        self.classes_card = InflectionClassesCard(body)
        self.classes_card.changed.connect(self.changed)
        self.parts_of_speech_card.changed.connect(self.classes_card.refresh)
        layout.addWidget(self.classes_card)
        self.rules_card = InflectionRulesCard(body)
        self.rules_card.changed.connect(self.changed)
        # Rules pick from the Parts of Speech and Values, so show those changes there too.
        self.parts_of_speech_card.changed.connect(self.rules_card.refresh)
        self.categories_card.changed.connect(self.rules_card.refresh)
        # Rules belong to a Class, so the rules card follows the Classes card.
        self.classes_card.changed.connect(self.rules_card.refresh)
        self.classes_card.class_picked.connect(self.rules_card.show_class)
        layout.addWidget(self.rules_card)
        self.derivation_card = DerivationRulesCard(body)
        self.derivation_card.changed.connect(self.changed)
        # Derivation rules pick from the Parts of Speech too.
        self.parts_of_speech_card.changed.connect(self.derivation_card.refresh)
        layout.addWidget(self.derivation_card)
        self.word_order_card = WordOrderCard(body)
        layout.addWidget(self.word_order_card)
        layout.addStretch()
        # Every edit on the page goes through a card's changed signal, so that's where hand edits to a daughter's Grammar are kept.
        for card in (self.parts_of_speech_card, self.categories_card, self.classes_card, self.rules_card, self.derivation_card, self.word_order_card):
            card.changed.connect(self.keep_edits)
        self.word_order_card.changed.connect(self.changed)
        self.inherited_card.changed.connect(self.changed)
        # Any edit can change which Morphological Type the Grammar looks like.
        for card in (self.parts_of_speech_card, self.categories_card, self.classes_card, self.rules_card, self.derivation_card, self.inherited_card):
            card.changed.connect(self.word_order_card.refresh_hint)

    def keep_edits(self):
        """Keep what was just hand-edited in a daughter's inherited Grammar as Grammar Exceptions, so Recalculating doesn't undo it.

        It compares the Grammar with what it held before the edit. Nothing happens for a Language with no parents.
        """
        if self.project is not None and self.language is not None and self._before is not None:
            self.project.descents.keep_grammar_edits(self.language, self._before)
        self._remember()
        self.inherited_card.refresh()

    def _remember(self):
        # Take what the Grammar holds now, to compare the next edit with.
        self._before = GrammarContent.of(self.language.grammar) if self.language is not None else None

    def set_language(self, language: Language | None, project: Project | None = None):
        self.language = language
        if project is not None:
            self.project = project
        self._remember()
        self.inherited_card.set_language(language, self.project)
        self.header.subtitle.setText(f"How the words of {language.name} work." if language is not None else "")
        self.parts_of_speech_card.set_language(language)
        self.categories_card.set_language(language)
        self.classes_card.set_language(language)
        self.rules_card.set_language(language)
        self.derivation_card.set_language(language)
        self.word_order_card.set_language(language)

    def showEvent(self, event):
        # Entries get their Part of Speech and Affixes in the Lexicon, so look at them again whenever this page comes up.
        super().showEvent(event)
        self.parts_of_speech_card.refresh()
        self.classes_card.refresh()
        self.rules_card.refresh()
        self.derivation_card.refresh()
        # A Recalculation may have changed the Grammar since, which isn't a hand edit.
        self._remember()
        self.inherited_card.refresh()
        # So can the Lexicon and Recalculation.
        self.word_order_card.refresh_hint()

def _count(count: int, noun: str) -> str:
    # Say how many, like "1 Irregular Form" or "2 Irregular Forms", or nothing for none.
    if not count:
        return ""
    return f"{count} {noun}{'' if count == 1 else 's'}"

__all__ = ["CategoriesCard", "DerivationRulesCard", "GrammarPage", "InflectionClassesCard", "InflectionRulesCard", "InheritedGrammarCard", "MorphologicalTypeHint",
           "PartsOfSpeechCard", "WordOrderCard"]
