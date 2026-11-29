# conventions_card.py
#
# The Conventions card on the Orthographies page: how the picked Orthography writes Texts,
# with its capitalization, the Graphemes for each punctuation mark, and what goes between words.

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem,
                             QWidget)

from conventions import Capitalization, WordBreak
from orthography import Orthography
from glyphs import Glyphs
from script_fonts import script_fonts, set_text_font
from script_text import ScriptWriter, WrittenLabel, WrittenTextDelegate, set_written
from scripts_page import script_font
from texts_page import text_font
from theme import theme
from widgets import Button, Card, label
from wordweaver_project import Language

# What a mark shows for a Grapheme that was removed from its Script, like a broken Spelling Rule.
REMOVED_GRAPHEME = "(removed)"
BROKEN_MARK_TIP = "A Grapheme this mark is written with was removed from the Script, so it's written as typed until you fix it."
BROKEN_SEPARATOR = "The separator Grapheme was removed from the Script, so words are split by spaces until you pick another."

class ConventionsCard(Card):
    """An Orthography's conventions for written text: capitalization, punctuation, and word breaks."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so spellings are drawn with them.
        self.glyphs: Glyphs | None = None
        self.language: Language | None = None
        self.orthography: Orthography | None = None

        self.content.addWidget(label("CONVENTIONS", "section", self))
        how_to = label("How Texts are written in this Orthography. They don't change how each Form is spelled.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # First, capitalization.
        capitals = QHBoxLayout()
        capitals.addWidget(label("Capitalization", "muted", self))
        self.capitalization_picker = QComboBox(self)
        self.capitalization_picker.setToolTip("Whether the first word of each Sentence starts with a capital")
        for capitalization in Capitalization:
            self.capitalization_picker.addItem(str(capitalization), int(capitalization))
        self.capitalization_picker.currentIndexChanged.connect(self._on_capitalization_picked)
        capitals.addWidget(self.capitalization_picker)
        capitals.addStretch()
        self.content.addLayout(capitals)
        self.no_case = label("", "muted", self)
        self.no_case.setWordWrap(True)
        self.content.addWidget(self.no_case)

        # Then word breaks.
        breaks = QHBoxLayout()
        breaks.addWidget(label("Between words", "muted", self))
        self.word_break_picker = QComboBox(self)
        self.word_break_picker.setToolTip("What's written between two words: a space, a separator Grapheme like ·, or nothing")
        for word_break in WordBreak:
            self.word_break_picker.addItem(str(word_break), int(word_break))
        self.word_break_picker.currentIndexChanged.connect(self._on_word_break_picked)
        breaks.addWidget(self.word_break_picker)
        self.separator_input = QLineEdit(self)
        self.separator_input.setPlaceholderText("Separator, like · or U+00B7")
        self.separator_input.setToolTip("The Grapheme written between words")
        self.separator_input.returnPressed.connect(self.set_separator)
        breaks.addWidget(self.separator_input, 1)
        self.separator_button = Button("Set", "check", tooltip="Split words with this Grapheme", parent=self)
        self.separator_button.clicked.connect(self.set_separator)
        breaks.addWidget(self.separator_button)
        self.content.addLayout(breaks)
        self.separator_warning = label(BROKEN_SEPARATOR, "error", self)
        self.separator_warning.setWordWrap(True)
        self.content.addWidget(self.separator_warning)

        # Then punctuation.
        self.content.addWidget(label("Punctuation", "muted", self))
        self.table = QTableWidget(0, 3, self)
        self.table.setHorizontalHeaderLabels(["Mark", "Written", "Graphemes"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(110)
        # The written marks are drawn with the Script's Glyphs.
        self.table.setItemDelegate(WrittenTextDelegate(self.table))
        self.table.setMaximumHeight(200)
        vertical = self.table.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_mark_picked)
        self.content.addWidget(self.table)
        row = QHBoxLayout()
        self.mark_input = QLineEdit(self)
        self.mark_input.setPlaceholderText("Mark, like ?")
        self.mark_input.returnPressed.connect(self.set_mark)
        row.addWidget(self.mark_input, 1)
        row.addWidget(label("→", "muted", self))
        self.mark_graphemes_input = QLineEdit(self)
        self.mark_graphemes_input.setPlaceholderText("Graphemes, like ; or U+E010")
        self.mark_graphemes_input.returnPressed.connect(self.set_mark)
        row.addWidget(self.mark_graphemes_input, 1)
        self.set_mark_button = Button("Set", "plus", "primary", tooltip="Write this mark with these Graphemes", parent=self)
        self.set_mark_button.clicked.connect(self.set_mark)
        row.addWidget(self.set_mark_button)
        self.remove_mark_button = Button("Remove", "trash-2", "danger", tooltip="Write the picked mark as typed again", parent=self)
        self.remove_mark_button.clicked.connect(self.remove_mark)
        row.addWidget(self.remove_mark_button)
        self.content.addLayout(row)
        hint = label("Marks that aren't in the table are written as typed. Leave the Graphemes empty to leave a mark out.", "muted", self)
        hint.setWordWrap(True)
        self.content.addWidget(hint)

        # And how the first Sentence of the Language's Texts comes out, so the conventions can be checked.
        self.preview = WrittenLabel("", None, self)
        self.preview.setWordWrap(True)
        self.content.addWidget(self.preview)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        theme.changed.connect(self.refresh)

    def set_orthography(self, language: Language | None, orthography: Orthography | None):
        self.language = language
        self.orthography = orthography
        self.mark_input.clear()
        self.mark_graphemes_input.clear()
        self.error.hide()
        self.table.clearSelection()
        separator = orthography.conventions.separator if orthography is not None else None
        self.separator_input.setText(self._typed([separator]) if separator is not None else "")
        self.refresh()

    def refresh(self):
        orthography = self.orthography
        if orthography is None:
            return
        conventions = orthography.conventions
        self.capitalization_picker.blockSignals(True)
        self.capitalization_picker.setCurrentIndex(list(Capitalization).index(conventions.capitalization))
        self.capitalization_picker.blockSignals(False)
        self.no_case.setText(f"{orthography.script.name} has no capital letters, so nothing is capitalized.")
        self.no_case.setVisible(not conventions.has_case)
        self.word_break_picker.blockSignals(True)
        self.word_break_picker.setCurrentIndex(list(WordBreak).index(conventions.word_break))
        self.word_break_picker.blockSignals(False)
        is_separator = conventions.word_break is WordBreak.SEPARATOR
        # A line edit can only show text, so a drawn separator comes from the Glyphs loaded as a font.
        font = text_font(self.separator_input, orthography) or QFont(self.separator_input.font())
        set_text_font(self.separator_input, script_fonts.with_glyphs(font, self.glyphs, orthography.script))
        self.separator_warning.setVisible(conventions.separator_is_broken)
        self.separator_input.setEnabled(is_separator)
        self.separator_button.setEnabled(is_separator)
        self._fill_table(orthography)
        self._show_preview(orthography)

    def _fill_table(self, orthography: Orthography):
        conventions = orthography.conventions
        picked = self.picked()
        font = script_font(orthography.script)
        writer = ScriptWriter(self.glyphs)
        muted = QBrush(QColor(theme.color("muted")))
        danger = QBrush(QColor(theme.color("danger")))
        marks = conventions.marks
        self.table.blockSignals(True)
        self.table.setRowCount(len(marks))
        for row, mark in enumerate(marks):
            graphemes = conventions.punctuation_graphemes(mark)
            mark_item = QTableWidgetItem(mark)
            mark_item.setData(Qt.ItemDataRole.UserRole, mark)
            self.table.setItem(row, 0, mark_item)
            written = QTableWidgetItem("(left out)")
            if graphemes:
                set_written(written, (writer.write(conventions.write_mark(mark), orthography.script),))
                written.setFont(font)
            else:
                written.setForeground(muted)
            self.table.setItem(row, 1, written)
            names = QTableWidgetItem(" + ".join(g.name if g is not None else REMOVED_GRAPHEME for g in graphemes) or "nothing")
            if conventions.is_broken(mark):
                for item in (mark_item, written, names):
                    item.setForeground(danger)
                    item.setToolTip(BROKEN_MARK_TIP)
            self.table.setItem(row, 2, names)
        self.table.resizeRowsToContents()
        self.table.clearSelection()
        if picked is not None and picked in marks:
            self.table.selectRow(marks.index(picked))
        self.table.blockSignals(False)
        self.table.setVisible(bool(marks))
        self._update_buttons()

    def _show_preview(self, orthography: Orthography):
        # The first Sentence with words in any of the Language's Texts.
        sentence = None
        if self.language is not None:
            sentence = next((s for text in self.language.texts for s in text if s.tokens), None)
        if sentence is None or self.language is None:
            self.preview.hide()
            return
        self.preview.set_written((ScriptWriter(self.glyphs).write(self.language.texts.spell(sentence, orthography).text(), orthography.script),))
        font = text_font(self, orthography)
        if font is not None:
            self.preview.setFont(font)
        self.preview.setToolTip("The first Sentence of the Language's Texts, written in this Orthography")
        self.preview.show()

    def picked(self) -> str | None:
        rows = {index.row() for index in self.table.selectedIndexes()}
        if len(rows) != 1:
            return None
        item = self.table.item(rows.pop(), 0)
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _on_mark_picked(self):
        # Fill the boxes with the picked mark, so it's ready to change.
        picked = self.picked()
        if picked is not None and self.orthography is not None:
            self.mark_input.setText(picked)
            self.mark_graphemes_input.setText(self._typed(self.orthography.conventions.punctuation_graphemes(picked)))
        self._update_buttons()

    @staticmethod
    def _typed(graphemes) -> str:
        # How Graphemes are typed in a box: as themselves, or as code points for Private Use ones.
        return "".join(g.text if g.text is not None and not g.is_private_use else g.notation for g in graphemes if g is not None)

    def _update_buttons(self):
        self.remove_mark_button.setEnabled(self.picked() is not None)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _done(self):
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def _on_capitalization_picked(self, index: int):
        if self.orthography is None or index < 0:
            return
        self.orthography.conventions.capitalization = Capitalization(self.capitalization_picker.itemData(index))
        self._done()

    def _on_word_break_picked(self, index: int):
        if self.orthography is None or index < 0:
            return
        word_break = WordBreak(self.word_break_picker.itemData(index))
        if word_break is WordBreak.SEPARATOR:
            # Use what's in the box. With nothing there yet, the box opens for one and the old word break stays for now.
            if not self.separator_input.text().strip():
                self.separator_input.setEnabled(True)
                self.separator_button.setEnabled(True)
                self.separator_input.setFocus()
                return
            self.set_separator()
            return
        self.orthography.conventions.set_word_break(word_break)
        self._done()

    def set_separator(self):
        if self.orthography is None:
            return
        try:
            graphemes = self.orthography.parse_graphemes(self.separator_input.text())
            if len(graphemes) != 1:
                raise ValueError("Type one Grapheme to write between words")
            self.orthography.conventions.set_word_break(WordBreak.SEPARATOR, graphemes[0])
        except ValueError as e:
            self._show_error(str(e))
            return
        self._done()

    def set_mark(self):
        if self.orthography is None:
            return
        try:
            graphemes = self.orthography.parse_graphemes(self.mark_graphemes_input.text())
            self.orthography.conventions.set_punctuation(self.mark_input.text(), graphemes)
        except ValueError as e:
            self._show_error(str(e))
            return
        self.mark_input.clear()
        self.mark_graphemes_input.clear()
        self.table.clearSelection()
        self._done()
        self.mark_input.setFocus()

    def remove_mark(self):
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        self.orthography.conventions.remove_punctuation(picked)
        self.mark_input.clear()
        self.mark_graphemes_input.clear()
        self.table.clearSelection()
        self._done()

__all__ = ["ConventionsCard"]
