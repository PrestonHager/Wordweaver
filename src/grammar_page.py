# grammar_page.py

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from grammar import PartOfSpeech
from grammar import MorphologicalType, WordOrder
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

    # Sent when the Grammar changes in a way the Lexicon shows.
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
        self.word_order_card = WordOrderCard(body)
        layout.addWidget(self.word_order_card)
        layout.addStretch()

    def set_language(self, language: Language | None):
        self.language = language
        self.header.subtitle.setText(f"How the words of {language.name} work." if language is not None else "")
        self.parts_of_speech_card.set_language(language)
        self.word_order_card.set_language(language)

    def showEvent(self, event):
        # Entries get their Part of Speech in the Lexicon, so recount them whenever this page comes up.
        super().showEvent(event)
        self.parts_of_speech_card.refresh()

__all__ = ["GrammarPage", "PartsOfSpeechCard", "WordOrderCard"]
