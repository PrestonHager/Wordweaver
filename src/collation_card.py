# collation_card.py
#
# The Collation Order of an Orthography, on the Orthographies page: the order its spellings are sorted in,
# like in the Printable Dictionary. Without one, they sort in the Script's Grapheme order.

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QWidget

from glyphs import Glyphs
from orthography import Orthography
from script_fonts import script_fonts, set_text_font
from texts_page import text_font
from widgets import Button, Card, label
from writing import Grapheme

# How many Graphemes the summary shows before it says how many more there are.
SHOWN_GRAPHEMES = 40

def _typed(graphemes: list[Grapheme]) -> str:
    # How Graphemes are typed in the box: as themselves, or as code points for Private Use ones, with spaces between.
    return " ".join(g.text if g.text is not None and not g.is_private_use else g.notation for g in graphemes)

class CollationCard(Card):
    """An Orthography's Collation Order, typed as its Graphemes in order, with a button to go back to the Script's order."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so the box can draw Graphemes with them.
        self.glyphs: Glyphs | None = None
        self.orthography: Orthography | None = None

        self.content.addWidget(label("COLLATION ORDER", "section", self))
        how_to = label("The order spellings are sorted in, like in the dictionary. Type the Graphemes in order. "
                       "Ones you leave out come after, in the Script's order, and a capital sorts with its small letter.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        row = QHBoxLayout()
        self.order_input = QLineEdit(self)
        self.order_input.setPlaceholderText("Graphemes in order, like a b c d or U+E000 U+E001")
        self.order_input.returnPressed.connect(self.set_order)
        row.addWidget(self.order_input, 1)
        self.set_button = Button("Set", "check", "primary", tooltip="Sort spellings in this order", parent=self)
        self.set_button.clicked.connect(self.set_order)
        row.addWidget(self.set_button)
        self.reset_button = Button("Use Script Order", "rotate-ccw", tooltip="Sort spellings in the Script's Grapheme order", parent=self)
        self.reset_button.clicked.connect(self.reset)
        row.addWidget(self.reset_button)
        self.content.addLayout(row)
        self.summary = label("", "muted", self)
        self.summary.setWordWrap(True)
        self.content.addWidget(self.summary)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

    def set_orthography(self, orthography: Orthography | None):
        self.orthography = orthography
        self.error.hide()
        self.order_input.setText(_typed(orthography.collation) if orthography is not None else "")
        self.refresh()

    def refresh(self):
        orthography = self.orthography
        if orthography is None:
            return
        # A line edit can only show text, so drawn Graphemes come from the Glyphs loaded as a font.
        font = text_font(self.order_input, orthography) or QFont(self.order_input.font())
        set_text_font(self.order_input, script_fonts.with_glyphs(font, self.glyphs, orthography.script))
        collation = orthography.collation
        self.reset_button.setEnabled(bool(collation))
        if collation:
            shown = collation[:SHOWN_GRAPHEMES]
            more = len(collation) - len(shown)
            # Private Use Graphemes can't show in a label without their font, so they're named instead.
            names = (g.text if g.text is not None and not g.is_private_use else g.name for g in shown)
            self.summary.setText(f"Sorted {' '.join(names)}" + (f" and {more} more" if more else "")
                                 + ", then the rest in the Script's order.")
        else:
            self.summary.setText(f"Sorted in {orthography.script.name}'s Grapheme order, since no Collation Order is set.")

    def set_order(self):
        if self.orthography is None:
            return
        try:
            self.orthography.set_collation(self.orthography.parse_graphemes(self.order_input.text()))
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            return
        self._done()

    def reset(self):
        if self.orthography is None:
            return
        self.orthography.set_collation([])
        self.order_input.clear()
        self._done()

    def _done(self):
        self.error.hide()
        self.refresh()
        self.changed.emit()

__all__ = ["CollationCard"]
