# interlinear_view.py
#
# Shows a Sentence as an Interlinear Gloss: each word is a column with its spelling, its Morpheme breakdown, and its Gloss,
# and the columns wrap like words in a paragraph. The free translation goes underneath.
# The lines themselves come from interlinear.py, so this file only lays them out.

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QGuiApplication
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from interlinear import InterlinearGloss, InterlinearWord
from script_text import ScriptWriter, WrittenLabel
from widgets import Button, FlowLayout, label
from writing import Script

UNKNOWN_TIP = "This word isn't in the Lexicon yet, so it has no Morpheme breakdown. Coin it to gloss it."
STALE_TIP = "This word's Values don't pick a cell of its Paradigm any more."

class InterlinearColumn(QWidget):
    """One word of an Interlinear Gloss: how it's written, its Morphemes, and their Glosses, one over the other."""

    def __init__(self, word: InterlinearWord, font: QFont | None = None, parent: QWidget | None = None, writer: ScriptWriter | None = None,
                 script: Script | None = None):
        """
        :param writer: Draws the word with the Script's Glyphs, when it's spelled in an Orthography of `script`.
        """
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.word = word
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        flagged = word.is_unknown or word.has_gaps or not word.fits_paradigm
        self.text_label = WrittenLabel(word.text, "error" if flagged else "cardTitle", self)
        if writer is not None and script is not None:
            self.text_label.set_written((writer.write(word.text, script),))
        if font is not None:
            self.text_label.setFont(font)
        if flagged:
            # The error role only sets the color, so give it the same size and weight as the other words.
            self.text_label.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.morphemes_label = label(word.morphemes, "ipa", self)
        self.gloss_label = label(word.gloss, "muted", self)
        for line in (self.text_label, self.morphemes_label, self.gloss_label):
            line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(line)
        if word.is_unknown:
            self.setToolTip(UNKNOWN_TIP)
        elif word.has_gaps and word.word is not None and word.word.spelling is not None:
            self.setToolTip(f"No Spelling Rule for {', '.join(f'/{s}/' for s in word.word.spelling.missing)}")
        elif not word.fits_paradigm:
            self.setToolTip(STALE_TIP)

class InterlinearView(QWidget):
    """A Sentence's Interlinear Gloss, with a button to copy it as plain text with the columns lined up."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.gloss: InterlinearGloss | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title = QHBoxLayout()
        title.addWidget(label("INTERLINEAR GLOSS", "section", self))
        title.addStretch()
        self.copy_button = Button("Copy", "copy", tooltip="Copy the Interlinear Gloss as plain text, lined up in columns", parent=self)
        self.copy_button.clicked.connect(self.copy)
        title.addWidget(self.copy_button)
        layout.addLayout(title)

        self.columns_widget = QWidget(self)
        self.columns = FlowLayout(self.columns_widget, spacing=18)
        layout.addWidget(self.columns_widget)
        self.translation = label("", None, self)
        self.translation.setWordWrap(True)
        self.translation.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.translation)
        self.empty = label("Pick a Sentence to see it as an Interlinear Gloss.", "muted", self)
        layout.addWidget(self.empty)
        self.show_gloss(None)

    def show_gloss(self, gloss: InterlinearGloss | None, font: QFont | None = None, writer: ScriptWriter | None = None):
        """Show an Interlinear Gloss, with the first line in `font` if the Script has its own, or nothing.

        :param writer: Draws the first line with its Script's Glyphs.
        """
        self.gloss = gloss
        # The old columns are only deleted once the event loop gets to them, so hide them now.
        for column in self.column_widgets():
            column.hide()
        self.columns.clear()
        for word in gloss.words if gloss is not None else ():
            script = gloss.orthography.script if gloss is not None and gloss.orthography is not None else None
            self.columns.addWidget(InterlinearColumn(word, font, self.columns_widget, writer, script))
        self.translation.setText(gloss.translation_line if gloss is not None else "")
        self.translation.setVisible(bool(gloss is not None and gloss.translation))
        self.empty.setVisible(gloss is None)
        self.columns_widget.setVisible(gloss is not None)
        self.copy_button.setEnabled(gloss is not None and bool(gloss.words))
        self.columns_widget.updateGeometry()

    def column_widgets(self) -> list[InterlinearColumn]:
        """The word columns, in order."""
        widgets = [self.columns.itemAt(i).widget() for i in range(self.columns.count())]  # pyright: ignore[reportOptionalMemberAccess]  Every item is a column.
        return [w for w in widgets if isinstance(w, InterlinearColumn)]

    def copy(self):
        """Put the Interlinear Gloss on the clipboard as plain text, lined up in columns for a fixed-width font."""
        clipboard = QGuiApplication.clipboard()
        if self.gloss is not None and clipboard is not None:
            clipboard.setText(str(self.gloss))

__all__ = ["InterlinearColumn", "InterlinearView"]
