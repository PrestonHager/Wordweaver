# grammar_page.py

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from grammar import GrammaticalCategory, MorphologicalType, PartOfSpeech, Value, WordOrder
from leipzig import leipzig_abbreviation
from widgets import Button, Card, PageHeader, label
from wordweaver_project import Language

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
            item = QListWidgetItem(f"{part_of_speech.name}    {count} Entr{'y' if count == 1 else 'ies'}", self.list)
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
            item = QListWidgetItem(f"{category.name}    {len(category.values)} Value{'' if len(category.values) == 1 else 's'}", self.list)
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
            item = QListWidgetItem(f"{value.name}    {value.abbreviation}" if value.abbreviation else value.name, self.values_list)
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
        # Its Values go with it, so ask first if it has any.
        if picked.values:
            answer = QMessageBox.question(self, "Remove Grammatical Category",
                                          f"Remove \"{picked.name}\" and its {len(picked.values)} Value{'' if len(picked.values) == 1 else 's'}?")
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
        self.language.grammar.remove_value(value)
        self.values_list.setCurrentItem(None)
        self.value_input.clear()
        self.abbreviation_input.clear()
        self._show_value_error(None)
        self._changed()

class WordOrderCard(Card):
    """Picks the Language's Word Order and Morphological Type."""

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

    def _on_word_order(self, _index: int):
        if self.language is not None:
            self.language.grammar.word_order = self.word_order.currentData()

    def _on_morphological_type(self, _index: int):
        if self.language is not None:
            self.language.grammar.morphological_type = self.morphological_type.currentData()

class GrammarPage(QWidget):
    """Edit one Language's Grammar."""

    # Sent whenever the Grammar changes, so the Lexicon can show it.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.language: Language | None = None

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
        self.parts_of_speech_card = PartsOfSpeechCard(body)
        self.parts_of_speech_card.changed.connect(self.changed)
        layout.addWidget(self.parts_of_speech_card)
        self.categories_card = CategoriesCard(body)
        self.categories_card.changed.connect(self.changed)
        # Categories link to Parts of Speech, so show the new ones there too.
        self.parts_of_speech_card.changed.connect(self.categories_card.refresh)
        layout.addWidget(self.categories_card)
        self.word_order_card = WordOrderCard(body)
        layout.addWidget(self.word_order_card)
        layout.addStretch()

    def set_language(self, language: Language | None):
        self.language = language
        self.header.subtitle.setText(f"How the words of {language.name} work." if language is not None else "")
        self.parts_of_speech_card.set_language(language)
        self.categories_card.set_language(language)
        self.word_order_card.set_language(language)

    def showEvent(self, event):
        # Entries get their Part of Speech in the Lexicon, so recount them whenever this page comes up.
        super().showEvent(event)
        self.parts_of_speech_card.refresh()

__all__ = ["CategoriesCard", "GrammarPage", "PartsOfSpeechCard", "WordOrderCard"]
