# texts_page.py
#
# The Texts page: stories, poems, and examples written in the picked Language.
# Each Sentence is typed as a line, and every word is linked to an Entry and the Paradigm cell it uses.
# The Sentences can be shown in IPA or any of the Language's Orthographies.

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                             QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from interlinear import interlinear_gloss
from glyphs import Glyphs
from interlinear_view import InterlinearView
from ipa_input import IpaLineEdit
from logogram_input import InputContext, LogogramInput
from logogram_readings import has_input_method
from lexicon import Form
from orthography import Orthography
from script_fonts import script_fonts, set_text_font
from script_text import ScriptWriter, WrittenText, WrittenTextDelegate, set_written
from scripts_page import script_font
from seed_text_dialog import SeedTextDialog, WordsYouNeedDialog
from seed_texts import add_missing_words, missing_words, seed_text, seed_texts
from texts import ResolvedToken, Sentence, SpelledSentence, Text, UnknownWordToken, WordToken, join_tokens
from theme import theme
from widgets import Button, Card, EmptyState, PageHeader, label
from wordweaver_project import Language, Project
from writing import WritingDirection

# The view picker's choice for showing Sentences in IPA, without an Orthography.
IPA_VIEW = "IPA"
UNKNOWN_TIP = "This word isn't in the Lexicon yet. Pick it below to coin it as a new Entry."
CARRY_TIP = ("Rebuild this Text in each daughter Language when it's Recalculated, with its words in the daughter's Forms. "
             "Unticking it leaves the daughters' copies as Texts of their own.")
EDITED_NOTE = "Edited by hand, so Recalculating keeps it"
WORDS_PLACEHOLDER = "Words, in IPA or spelled, like ʃati mira."
# The size Logograms are typed at in the words box.
WORDS_POINT_SIZE = 16
STALE_TIP = "This word's Values don't pick a cell of its Paradigm any more, so it shows the Entry's own Form."

def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"

def _values_text(resolved: ResolvedToken) -> str:
    # The Values as Leipzig abbreviations, like PL.ACC.
    return ".".join(value.abbreviation for value in resolved.values)

def text_font(widget: QWidget, orthography: Orthography | None) -> QFont | None:
    """The widget's own font in the Orthography's Script's font family, so Private Use Graphemes show at the usual size."""
    if orthography is None or not orthography.script.font:
        return None
    font = QFont(widget.font())
    font.setFamily(orthography.script.font)
    return font

def warnings_of(spelled: SpelledSentence) -> list[str]:
    """What to warn about in a written-out Sentence: unknown words, gaps in the spelling, and words that don't fit their Paradigm."""
    warnings = []
    if spelled.unknown:
        warnings.append(f"Not in the Lexicon: {', '.join(t.text for t in spelled.unknown)}")
    if spelled.gaps and spelled.orthography is not None:
        missing = dict.fromkeys(symbol for t in spelled.gaps if t.spelling is not None for symbol in t.spelling.missing)
        warnings.append(f"{spelled.orthography.name} has no rule for {', '.join(f'/{symbol}/' for symbol in missing)}")
    stale = [t.text for t in spelled.tokens if not t.resolved.fits_paradigm]
    if stale:
        warnings.append(f"Doesn't fit its Paradigm any more: {', '.join(stale)}")
    return warnings

class TextListCard(Card):
    """Lists a Language's Texts, with a box to add, rename, and remove them."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with the picked Text, or None.
    text_picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None

        title_row = QHBoxLayout()
        title_row.addWidget(label("TEXTS", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("A Text is a story, a poem, or a set of examples written in the Language. "
                       "Each word in it points at an Entry, so editing the Lexicon or the Grammar reaches every Text.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(160)
        self.list.currentItemChanged.connect(self._on_picked)
        self.content.addWidget(self.list)

        row = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like The North Wind and the Sun")
        self.name_input.returnPressed.connect(self.add_text)
        row.addWidget(self.name_input, 1)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_text)
        row.addWidget(self.add_button)
        self.seed_button = Button("New Text from Seed…", "sprout", tooltip="Start a Text from a well-known passage, like The North Wind and the Sun, "
                                  "with its English Sentences ready to translate", parent=self)
        self.seed_button.clicked.connect(self.add_from_seed)
        row.addWidget(self.seed_button)
        self.rename_button = Button("Rename", "pencil", parent=self)
        self.rename_button.clicked.connect(self.rename_text)
        row.addWidget(self.rename_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_text)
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
        self.list.setCurrentItem(None)
        self.refresh()

    def refresh(self):
        texts = list(self.language.texts) if self.language is not None else []
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        for text in texts:
            item = QListWidgetItem(f"{text.name}    {_plural(len(text), 'Sentence')}", self.list)
            item.setData(Qt.ItemDataRole.UserRole, text.id)
            if text is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(texts)))
        self._update_buttons()

    def picked(self) -> Text | None:
        item = self.list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.texts.get(item.data(Qt.ItemDataRole.UserRole))

    def pick(self, text: Text | None):
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item is not None and text is not None and item.data(Qt.ItemDataRole.UserRole) == text.id:
                self.list.setCurrentItem(item)
                return
        self.list.setCurrentItem(None)

    def _on_picked(self):
        picked = self.picked()
        if picked is not None:
            self.name_input.setText(picked.name)
        self._update_buttons()
        self.text_picked.emit(picked)

    def _update_buttons(self):
        picked = self.picked()
        self.add_button.setEnabled(self.language is not None)
        self.seed_button.setEnabled(self.language is not None)
        self.rename_button.setEnabled(picked is not None)
        self.remove_button.setEnabled(picked is not None)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def add_text(self):
        if self.language is None:
            return
        try:
            text = self.language.texts.add(self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.name_input.clear()
        self.refresh()
        self.pick(text)
        self.changed.emit()

    def add_from_seed(self) -> Text | None:
        """Pick a bundled text and add a Text from it, then offer to add the words it needs that aren't in the Lexicon yet."""
        if self.language is None:
            return None
        try:
            seeds = seed_texts()
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Couldn't Read Seed Texts", str(e))
            return None
        if not seeds:
            QMessageBox.information(self, "No Seed Texts", "There aren't any texts to seed from.")
            return None
        dialog = SeedTextDialog(seeds, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        seed = dialog.picked()
        if seed is None:
            return None
        text = seed_text(self.language.texts, seed)
        self._show_error(None)
        self.name_input.clear()
        self.refresh()
        self.pick(text)
        self.changed.emit()
        # Then the words you'll need. Skipping it leaves the Text as it is.
        words = missing_words(self.language.lexicon, seed.words)
        if words:
            needed = WordsYouNeedDialog(text.name, words, self)
            if needed.exec() == QDialog.DialogCode.Accepted and needed.ticked():
                add_missing_words(self.language.lexicon, needed.ticked())
                self.changed.emit()
        return text

    def rename_text(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        try:
            self.language.texts.rename(picked, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def remove_text(self):
        picked = self.picked()
        if picked is None or self.language is None:
            return
        if len(picked):
            answer = QMessageBox.question(self, "Remove Text", f"Remove {picked.name} and its {_plural(len(picked), 'Sentence')}?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.language.texts.remove(picked)
        self._show_error(None)
        self.name_input.clear()
        self.list.setCurrentItem(None)
        self.refresh()
        self.changed.emit()

class TextCard(Card):
    """One Text's Sentences, shown in IPA or an Orthography, with the boxes to type and translate them,
    and the words of the picked Sentence with the Entries they point at."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.project: Project | None = None
        self.language: Language | None = None
        self.text: Text | None = None
        # The Project's Glyphs, which the page sets, so spelled Sentences are drawn with them.
        self.glyphs: Glyphs | None = None

        # First, the title and which Orthography to show the Sentences in.
        title_row = QHBoxLayout()
        self.title = label("", "cardTitle", self)
        title_row.addWidget(self.title)
        title_row.addStretch()
        title_row.addWidget(label("Show in", "muted", self))
        self.view_picker = QComboBox(self)
        self.view_picker.setToolTip("Show the Sentences in IPA, or spelled in one of the Language's Orthographies")
        self.view_picker.setMinimumWidth(140)
        self.view_picker.currentIndexChanged.connect(self._on_view_picked)
        title_row.addWidget(self.view_picker)
        self.content.addLayout(title_row)

        # Whether it's carried into the daughters, and where a carried copy came from.
        self.carry_box = QCheckBox("Carry into daughter Languages", self)
        self.carry_box.setToolTip(CARRY_TIP)
        self.carry_box.toggled.connect(self.set_carried)
        self.content.addWidget(self.carry_box)
        self.carried_note = label("", "muted", self)
        self.carried_note.setWordWrap(True)
        self.carried_note.hide()
        self.content.addWidget(self.carried_note)

        # Then the Sentences.
        sentences_title = QHBoxLayout()
        sentences_title.addWidget(label("SENTENCES", "section", self))
        self.count = label("0", "badge")
        sentences_title.addWidget(self.count)
        sentences_title.addStretch()
        self.content.addLayout(sentences_title)
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(140)
        self.list.setWordWrap(True)
        self.list.setItemDelegate(WrittenTextDelegate(self.list, "text"))
        self.list.currentItemChanged.connect(self._on_sentence_picked)
        self.content.addWidget(self.list)
        buttons = QHBoxLayout()
        self.new_button = Button("New Sentence", "plus", tooltip="Clear the boxes to type a new Sentence", parent=self)
        self.new_button.clicked.connect(self.new_sentence)
        buttons.addWidget(self.new_button)
        self.up_button = Button(icon="arrow-up", tooltip="Move the picked Sentence up", parent=self)
        self.up_button.clicked.connect(lambda: self.move_sentence(-1))
        buttons.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Move the picked Sentence down", parent=self)
        self.down_button.clicked.connect(lambda: self.move_sentence(1))
        buttons.addWidget(self.down_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_sentence)
        buttons.addWidget(self.remove_button)
        self.rebuild_button = Button("Rebuild", "refresh-cw", tooltip="Stop keeping your edits to the picked Sentence, "
                                     "so the next Recalculation rebuilds it from the parent's", parent=self)
        self.rebuild_button.clicked.connect(self.rebuild_sentence)
        buttons.addWidget(self.rebuild_button)
        buttons.addStretch()
        self.content.addLayout(buttons)

        # Now the boxes to type a Sentence and its free translation.
        self.words_input = QLineEdit(self)
        self.words_input.setPlaceholderText(WORDS_PLACEHOLDER)
        self.words_input.returnPressed.connect(self.save_sentence)
        # Shown in a logography, the words are typed by their readings, like pinyin.
        self.ime = LogogramInput(self.words_input, self.input_context)
        self.content.addWidget(self.words_input)
        row = QHBoxLayout()
        self.translation_input = QLineEdit(self)
        self.translation_input.setPlaceholderText("Free translation, like The cats see.")
        self.translation_input.returnPressed.connect(self.save_sentence)
        row.addWidget(self.translation_input, 1)
        self.add_button = Button("Add", "plus", "primary", tooltip="Add these words as a new Sentence", parent=self)
        self.add_button.clicked.connect(self.add_sentence)
        row.addWidget(self.add_button)
        self.update_button = Button("Update", "pencil", tooltip="Give the picked Sentence these words and translation", parent=self)
        self.update_button.clicked.connect(self.update_sentence)
        row.addWidget(self.update_button)
        self.content.addLayout(row)
        hint = label("Each word is matched to an Entry or one of its inflected forms, by its IPA or its spelling. "
                     "A word that isn't in the Lexicon is flagged, and you can coin it below.", "muted", self)
        hint.setWordWrap(True)
        self.content.addWidget(hint)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

        # Then the picked Sentence as an Interlinear Gloss, spelled in the Orthography picked above.
        self.interlinear = InterlinearView(self)
        self.content.addWidget(self.interlinear)

        # Finally, the picked Sentence's words.
        words_title = QHBoxLayout()
        words_title.addWidget(label("WORDS", "section", self))
        words_title.addStretch()
        self.content.addLayout(words_title)
        self.words = QTableWidget(0, 4, self)
        self.words.setHorizontalHeaderLabels(["Word", "Form", "Entry", "Values"])
        self.words.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.words.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.words.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.words.setMinimumHeight(140)
        self.words.setItemDelegate(WrittenTextDelegate(self.words))
        vertical = self.words.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.words.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.words.itemSelectionChanged.connect(self._on_word_picked)
        self.content.addWidget(self.words)
        # For a word that could be several Entries, like a Homophone, pick which one it is.
        self.choice_row = QWidget(self)
        choice = QHBoxLayout(self.choice_row)
        choice.setContentsMargins(0, 0, 0, 0)
        choice.addWidget(label("This word is", "muted", self.choice_row))
        self.choice_picker = QComboBox(self.choice_row)
        self.choice_picker.activated.connect(self._on_choice_picked)
        choice.addWidget(self.choice_picker, 1)
        self.content.addWidget(self.choice_row)
        # And for a word that isn't in the Lexicon, coin it.
        self.coin_row = QWidget(self)
        coin = QHBoxLayout(self.coin_row)
        coin.setContentsMargins(0, 0, 0, 0)
        coin.addWidget(label("Coin as", "muted", self.coin_row))
        self.coin_form_input = IpaLineEdit(self.coin_row)
        self.coin_form_input.setPlaceholderText("Form, in IPA")
        coin.addWidget(self.coin_form_input, 1)
        self.coin_gloss_input = QLineEdit(self.coin_row)
        self.coin_gloss_input.setPlaceholderText("Gloss, like dog")
        self.coin_gloss_input.returnPressed.connect(self.coin_word)
        coin.addWidget(self.coin_gloss_input, 1)
        self.coin_button = Button("Coin Entry", "plus", "primary", tooltip="Add this word to the Lexicon, and use it everywhere it's typed", parent=self.coin_row)
        self.coin_button.clicked.connect(self.coin_word)
        coin.addWidget(self.coin_button)
        self.content.addWidget(self.coin_row)
        theme.changed.connect(self.refresh)

    def set_text(self, language: Language | None, text: Text | None):
        self.language = language
        self.text = text
        self.words_input.clear()
        self.translation_input.clear()
        self.error.hide()
        self.list.setCurrentItem(None)
        self.refresh()

    def input_context(self) -> InputContext | None:
        """What the words box is typed in, for its input method: the Orthography the Sentences are shown in."""
        orthography = self.orthography()
        if self.language is None or orthography is None:
            return None
        return InputContext(self.language, orthography, self.glyphs)

    def _update_words_input(self):
        # In a logography with an input method, the box shows Logograms in the Script's font. Otherwise it's left as it is.
        orthography = self.orthography()
        if has_input_method(orthography):
            assert orthography is not None
            set_text_font(self.words_input, script_fonts.with_glyphs(script_font(orthography.script, WORDS_POINT_SIZE), self.glyphs,
                                                                     orthography.script))
            self.words_input.setPlaceholderText("Words, typed by their readings, like sun then Space.")
        else:
            self.words_input.setFont(QFont())
            self.words_input.setStyleSheet("")
            self.words_input.setPlaceholderText(WORDS_PLACEHOLDER)
        self.ime.refresh()

    def orthography(self) -> Orthography | None:
        """The Orthography the Sentences are shown in, or None for IPA."""
        if self.language is None:
            return None
        return self.language.orthographies.get(self.view_picker.currentData() or 0)

    def picked(self) -> Sentence | None:
        item = self.list.currentItem()
        if item is None or self.text is None:
            return None
        return self.text.get_sentence(item.data(Qt.ItemDataRole.UserRole))

    def pick(self, sentence: Sentence | None):
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item is not None and sentence is not None and item.data(Qt.ItemDataRole.UserRole) == sentence.id:
                self.list.setCurrentItem(item)
                return
        self.list.setCurrentItem(None)

    def refresh(self):
        if self.text is None or self.language is None:
            return
        self.title.setText(self.text.name)
        self._fill_carried()
        self._fill_view_picker()
        self._update_words_input()
        self._fill_list()
        self._fill_words()

    def _fill_carried(self):
        assert self.text is not None and self.language is not None
        self.carry_box.blockSignals(True)
        self.carry_box.setChecked(self.text.carried)
        self.carry_box.blockSignals(False)
        note = self.carried_note_text()
        self.carried_note.setText(note or "")
        self.carried_note.setVisible(note is not None)
        self.rebuild_button.setVisible(self.text.carried_from is not None)

    def carried_note_text(self) -> str | None:
        """Where a carried copy comes from, like "Carried from Story in Proto-Test…", or None for a Text of the Language's own."""
        if self.text is None or self.language is None or self.text.carried_from is None:
            return None
        source = None
        if self.project is not None:
            source = next(((text, parent) for parent in self.project.descents.parents(self.language)
                           if (text := parent.texts.get(self.text.carried_from)) is not None), None)
        if source is None:
            return ("Carried from a Text that's gone from its parent. "
                    f"Recalculating {self.language.name} makes this Text its own, keeping its Sentences.")
        text, parent = source
        return (f"Carried from {text.name} in {parent.name}. Recalculating {self.language.name} rebuilds its Sentences from the parent's, "
                "but keeps the ones you edit here and the ones you add.")

    def set_carried(self, carried: bool):
        if self.text is None or self.language is None:
            return
        self.language.texts.set_carried(self.text, carried)
        self.changed.emit()

    def rebuild_sentence(self):
        picked = self.picked()
        if picked is None or self.text is None:
            return
        self.text.rebuild_sentence(picked)
        self._fill_list()
        self.changed.emit()

    def _fill_view_picker(self):
        # The Orthographies can change on their page, so refill the picker each time, keeping the choice.
        # A new Text starts on the primary Orthography.
        assert self.language is not None
        current = self.view_picker.currentData() if self.view_picker.count() else None
        primary = self.language.orthographies.primary
        self.view_picker.blockSignals(True)
        self.view_picker.clear()
        self.view_picker.addItem(IPA_VIEW, 0)
        for orthography in self.language.orthographies.by_primary():
            self.view_picker.addItem(orthography.name, orthography.id)
        index = self.view_picker.findData(current) if current is not None else -1
        if index < 0:
            index = self.view_picker.findData(primary.id) if primary is not None else 0
        self.view_picker.setCurrentIndex(max(index, 0))
        self.view_picker.blockSignals(False)

    def spelled(self, sentence: Sentence) -> SpelledSentence:
        assert self.language is not None
        return self.language.texts.spell(sentence, self.orthography())

    def _fill_list(self):
        assert self.text is not None
        picked = self.picked()
        orthography = self.orthography()
        font = text_font(self.list, orthography)
        writer = ScriptWriter(self.glyphs)
        danger = QBrush(QColor(theme.color("danger")))
        self.list.blockSignals(True)
        self.list.clear()
        for number, sentence in enumerate(self.text.sentences, start=1):
            spelled = self.spelled(sentence)
            line = spelled.text()
            # The Sentence is drawn with its Script's Glyphs.
            parts: list[str | WrittenText] = [f"{number}. ", writer.write(line, orthography.script) if line and orthography is not None else line or "(no words yet)"]
            text = ""
            if sentence.translation:
                text += f"\n    ‘{sentence.translation}’"
            warnings = warnings_of(spelled)
            text += "".join(f"\n    ⚠ {warning}" for warning in warnings)
            if sentence.is_hand_edited:
                text += f"\n    ✎ {EDITED_NOTE}"
            item = QListWidgetItem(self.list)
            set_written(item, parts + [text])
            item.setData(Qt.ItemDataRole.UserRole, sentence.id)
            if font is not None:
                item.setFont(font)
            if orthography is not None and orthography.script.direction is WritingDirection.RIGHT_TO_LEFT:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight)
            if warnings:
                item.setForeground(danger)
                item.setToolTip("\n".join(warnings))
            if sentence is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(self.text)))
        self._update_buttons()

    def _fill_interlinear(self, sentence: Sentence | None):
        if sentence is None or self.language is None:
            self.interlinear.show_gloss(None)
            return
        orthography = self.orthography()
        self.interlinear.show_gloss(interlinear_gloss(self.language, sentence, orthography), text_font(self.interlinear, orthography), ScriptWriter(self.glyphs),
                                     self.language, self.text, self.project)

    def _fill_words(self):
        sentence = self.picked()
        self._fill_interlinear(sentence)
        tokens = self.spelled(sentence).tokens if sentence is not None else ()
        words = [t for t in tokens if not t.resolved.is_punctuation]
        danger = QBrush(QColor(theme.color("danger")))
        orthography = self.orthography()
        font = text_font(self.words, orthography)
        writer = ScriptWriter(self.glyphs)
        picked_row = self._picked_word_row()
        self.words.blockSignals(True)
        self.words.setRowCount(len(words))
        for row, spelled in enumerate(words):
            resolved = spelled.resolved
            entry = resolved.entry
            word = QTableWidgetItem(spelled.text)
            if orthography is not None:
                set_written(word, (writer.write(spelled.text, orthography.script),))
            word.setData(Qt.ItemDataRole.UserRole, tokens.index(spelled))
            if font is not None:
                word.setFont(font)
            form = QTableWidgetItem(f"/{resolved.form}/" if resolved.form is not None else "")
            meaning = QTableWidgetItem("; ".join(entry.glosses) if entry is not None else "(not in the Lexicon)")
            values = QTableWidgetItem(_values_text(resolved))
            cells = (word, form, meaning, values)
            tip = UNKNOWN_TIP if resolved.is_unknown else STALE_TIP if not resolved.fits_paradigm else ""
            if tip or spelled.has_gaps:
                for item in cells:
                    item.setForeground(danger)
                    item.setToolTip(tip or f"No Spelling Rule for {', '.join(f'/{s}/' for s in spelled.spelling.missing)}")  # pyright: ignore[reportOptionalMemberAccess]  has_gaps means there's a Spelling.
            for column, item in enumerate(cells):
                self.words.setItem(row, column, item)
        self.words.resizeRowsToContents()
        self.words.clearSelection()
        if picked_row is not None and picked_row < len(words):
            self.words.selectRow(picked_row)
        self.words.blockSignals(False)
        self._on_word_picked()

    def _picked_word_row(self) -> int | None:
        rows = {index.row() for index in self.words.selectedIndexes()}
        return rows.pop() if len(rows) == 1 else None

    def picked_token_index(self) -> int | None:
        """Where the picked word is in its Sentence's tokens, or None."""
        row = self._picked_word_row()
        item = self.words.item(row, 0) if row is not None else None
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _update_buttons(self):
        picked = self.picked()
        sentences = self.text.sentences if self.text is not None else []
        self.update_button.setEnabled(picked is not None)
        self.remove_button.setEnabled(picked is not None)
        self.rebuild_button.setEnabled(picked is not None and picked.is_hand_edited)
        self.up_button.setEnabled(picked is not None and sentences.index(picked) > 0)
        self.down_button.setEnabled(picked is not None and sentences.index(picked) < len(sentences) - 1)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _on_view_picked(self):
        self._update_words_input()
        self._fill_list()
        self._fill_words()
        self._fill_inputs()

    def _on_sentence_picked(self):
        self._fill_inputs()
        self.words.clearSelection()
        self._fill_words()
        self._update_buttons()

    def _fill_inputs(self):
        # Put the picked Sentence in the boxes, ready to change.
        # A word with a gap in its spelling is written in IPA, so it's still matched when the boxes are read back.
        sentence = self.picked()
        if sentence is None:
            return
        spelled = self.spelled(sentence)
        self.words_input.setText(join_tokens((str(t.resolved.form) if t.has_gaps else t.text, t.resolved.is_punctuation) for t in spelled.tokens))
        self.translation_input.setText(sentence.translation)

    def _read_tokens(self, keep=()):
        assert self.language is not None
        return self.language.texts.parse(self.words_input.text(), self.orthography(), keep)

    def save_sentence(self):
        # Enter changes the picked Sentence, or adds a new one when none is picked.
        if self.picked() is not None:
            self.update_sentence()
        else:
            self.add_sentence()

    def new_sentence(self):
        self.list.setCurrentItem(None)
        self.words_input.clear()
        self.translation_input.clear()
        self._show_error(None)
        self.words_input.setFocus()

    def add_sentence(self):
        if self.text is None:
            return
        if not self.words_input.text().strip():
            self._show_error("Type the Sentence's words first")
            return
        sentence = self.text.add_sentence(self._read_tokens(), self.translation_input.text())
        self._show_error(None)
        self.words_input.clear()
        self.translation_input.clear()
        self._fill_list()
        self.pick(sentence)
        self.list.scrollToBottom()
        self.changed.emit()

    def update_sentence(self):
        picked = self.picked()
        if picked is None or self.text is None:
            return
        self.text.set_tokens(picked, self._read_tokens(picked.tokens))
        self.text.set_translation(picked, self.translation_input.text())
        self._show_error(None)
        self._fill_list()
        self._fill_words()
        self.changed.emit()

    def move_sentence(self, step: int):
        picked = self.picked()
        if picked is None or self.text is None:
            return
        self.text.move_sentence(picked, self.text.sentences.index(picked) + step)
        self._fill_list()
        self.changed.emit()

    def remove_sentence(self):
        picked = self.picked()
        if picked is None or self.text is None:
            return
        self.text.remove_sentence(picked)
        self.new_sentence()
        self._fill_list()
        self._fill_words()
        self.changed.emit()

    def _picked_token(self):
        sentence = self.picked()
        index = self.picked_token_index()
        if sentence is None or index is None or index >= len(sentence.tokens):
            return None, None, None
        return sentence, index, sentence.tokens[index]

    def _on_word_picked(self):
        sentence, index, token = self._picked_token()
        # A known word that could be other Entries or cells too gets a picker.
        self.choice_picker.clear()
        candidates = []
        if isinstance(token, WordToken) and self.language is not None and sentence is not None and index is not None:
            spelled = self.spelled(sentence).tokens[index]
            typed = str(spelled.resolved.form) if spelled.has_gaps else spelled.text
            candidates = self.language.texts.candidates(typed, self.orthography())
            for candidate in candidates:
                entry = self.language.lexicon.get(candidate.entry_id)
                if entry is None:
                    continue
                cell = self.language.grammar.paradigm(entry).cell(candidate.value_ids)
                values = ".".join(value.abbreviation for value in cell.values)
                self.choice_picker.addItem(f"{'; '.join(entry.glosses)}{'  ' + values if values else ''}", candidate)
            self.choice_picker.setCurrentIndex(max(candidates.index(token), 0) if token in candidates else 0)
        self.choice_row.setVisible(len(candidates) > 1)
        # An unknown word can be coined, starting from what was typed.
        unknown = isinstance(token, UnknownWordToken)
        self.coin_row.setVisible(unknown)
        if unknown:
            assert isinstance(token, UnknownWordToken)
            self.coin_form_input.setText(token.text)
            self.coin_gloss_input.clear()

    def _on_choice_picked(self, choice: int):
        sentence, index, _ = self._picked_token()
        candidate = self.choice_picker.itemData(choice)
        if sentence is None or index is None or self.text is None or candidate is None:
            return
        tokens = list(sentence.tokens)
        tokens[index] = candidate
        self.text.set_tokens(sentence, tokens)
        self._fill_list()
        self._fill_words()
        self.changed.emit()

    def coin_word(self):
        _, _, token = self._picked_token()
        if not isinstance(token, UnknownWordToken) or self.language is None:
            return
        symbols = self.language.inventory.symbols
        try:
            entry = self.language.texts.coin(token.text, Form.parse(self.coin_form_input.text(), symbols), [self.coin_gloss_input.text()])
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self._fill_list()
        self._fill_words()
        self.changed.emit()
        return entry

class TextsPage(QWidget):
    """Write Texts in the picked Language, and read them in any of its Orthographies."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.project: Project | None = None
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

        self.header = PageHeader("Texts", "", body)
        layout.addWidget(self.header)
        self.list_card = TextListCard(body)
        self.list_card.changed.connect(self._on_list_changed)
        self.list_card.text_picked.connect(self._show_text)
        layout.addWidget(self.list_card)
        self.text_card = TextCard(body)
        self.text_card.changed.connect(self._on_text_changed)
        layout.addWidget(self.text_card)
        self.empty = EmptyState("scroll-text", "Pick a Text", "Pick a Text above to read and write its Sentences, or add one.", body)
        layout.addWidget(self.empty)
        layout.addStretch()
        self._show_text(None)

    def set_language(self, project: Project | None, language: Language | None):
        self.project = project
        self.language = language
        self.text_card.project = project
        self.text_card.glyphs = project.glyphs if project is not None else None
        self.list_card.set_language(language)
        self._update_header()
        texts = list(language.texts) if language is not None else []
        self.list_card.pick(texts[0] if texts else None)
        self._show_text(self.list_card.picked())

    def refresh(self):
        """Redraw everything, keeping the picked Text, after the Lexicon, Grammar, or Orthographies changed somewhere else."""
        self.list_card.refresh()
        self._update_header()
        self._show_text(self.list_card.picked())

    def showEvent(self, a0):
        # The Lexicon, Grammar, and Orthographies change on other pages, so the Sentences are redrawn on the way in.
        super().showEvent(a0)
        if self.language is not None:
            self.refresh()

    def _update_header(self):
        name = self.language.name if self.language is not None else ""
        self.header.subtitle.setText(f"Stories, poems, and examples written in {name}.")

    def _show_text(self, text: Text | None):
        # Picking the same one again keeps the picked Sentence and what's typed in the boxes.
        if text is not self.text_card.text:
            self.text_card.set_text(self.language, text)
        else:
            self.text_card.refresh()
        self.text_card.setVisible(text is not None)
        self.empty.setVisible(text is None)

    def _on_list_changed(self):
        self._update_header()
        self._show_text(self.list_card.picked())
        self.changed.emit()

    def _on_text_changed(self):
        # The list shows each Text's number of Sentences, and a coined Entry reaches the Lexicon.
        self.list_card.refresh()
        self.changed.emit()

__all__ = ["CARRY_TIP", "EDITED_NOTE", "IPA_VIEW", "TextCard", "TextListCard", "TextsPage", "warnings_of"]
