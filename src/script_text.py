# script_text.py
#
# Text written in a Script, shown the way the Script looks: each Grapheme with a Glyph is drawn from its outline,
# and everything else is text in the Script's font, as before.
# Spellings are already strings of their Graphemes' code points (every Grapheme has one, see private_use.py),
# so anything that spells only has to hand its string over with its Script.
#
# A line of the UI can mix plain text with written text, like "/ʃat/  ⟨…⟩  cat" in the Lexicon. It's a tuple of parts,
# each a plain str or a WrittenText. TextLayout lays those parts out and paints them, WrittenTextDelegate draws them in
# list and table items, and WrittenLabel is a label that shows them.

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache

from PyQt6.QtCore import QModelIndex, QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QFontInfo, QFontMetricsF, QPainter, QPainterPath, QPaintEvent, QPalette
from PyQt6.QtWidgets import (QApplication, QLabel, QListWidgetItem, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableWidgetItem,
                             QWidget)

from glyph_editor import outline_path
from glyphs import EM, Glyphs, Outline
from theme import theme
from writing import Grapheme, Script, WritingDirection

# Writes the characters between them right to left whatever they are, since a drawn Grapheme's Private Use code point
# would otherwise read left to right, and Unicode doesn't know which way an invented script goes.
RIGHT_TO_LEFT_OVERRIDE = "‮"
POP_DIRECTIONAL_FORMATTING = "‬"

# Items with written text keep their parts here. Their display text is still the plain string, for copying and searching.
WRITTEN_ROLE = Qt.ItemDataRole.UserRole + 32

@dataclass(frozen=True)
class DrawnGlyph:
    """A Grapheme drawn from its Glyph: the outline, and how far along the next one starts, in em units."""
    outline: Outline
    advance_width: int

@dataclass(frozen=True)
class WrittenText:
    """A string written in a Script, split into runs of characters shown as text and Graphemes drawn from their Glyphs.

    The runs are in the order they're read. Right to left Scripts are flipped when they're laid out.
    """
    text: str
    runs: tuple[str | DrawnGlyph, ...]
    direction: WritingDirection
    # The Script's font family, or "" for the app's own.
    font: str
    # The highest and lowest guide lines of the Script, in em units, which is how much room a Glyph takes above and below the baseline.
    top: int
    bottom: int

    @property
    def has_glyphs(self) -> bool:
        return any(isinstance(run, DrawnGlyph) for run in self.runs)

    def __str__(self) -> str:
        return self.text

# A line of text that may have written text in it. Plain strs can have line breaks.
Parts = Sequence["str | WrittenText"]

def plain_text(parts: Parts) -> str:
    """The parts as a plain string, with written text as its code points."""
    return "".join(str(part) for part in parts)

def has_glyphs(parts: Parts) -> bool:
    """Whether any of the parts draws a Glyph, so it can't be shown as plain text."""
    return any(isinstance(part, WrittenText) and part.has_glyphs for part in parts)

class ScriptWriter:
    """Turns strings in a Script into WrittenText, with the Glyph of the Grapheme on each code point that has one.

    It remembers the Glyphs it finds, so make a new one each time a view is filled, after the Glyphs may have changed.
    """

    def __init__(self, glyphs: Glyphs | None):
        """
        :param glyphs: The Project's Glyphs, or None to show everything as text.
        """
        self.glyphs = glyphs
        self._drawn: dict[int, dict[str, DrawnGlyph | None]] = {}
        self._graphemes: dict[int, dict[str, Grapheme]] = {}

    def glyph(self, script: Script, character: str) -> DrawnGlyph | None:
        """How the Script's Grapheme on this character is drawn, or None if it isn't one of its Graphemes or has no Glyph."""
        drawn = self._drawn.setdefault(script.id, {})
        if character not in drawn:
            drawn[character] = self._find(script, character)
        return drawn[character]

    def _find(self, script: Script, character: str) -> DrawnGlyph | None:
        if self.glyphs is None:
            return None
        graphemes = self._graphemes.get(script.id)
        if graphemes is None:
            # A Script's code points are almost always different, but if two Graphemes share one, the first wins, like in the table.
            graphemes = {}
            for grapheme in script.graphemes:
                if grapheme.text is not None:
                    graphemes.setdefault(grapheme.text, grapheme)
            self._graphemes[script.id] = graphemes
        grapheme = graphemes.get(character)
        glyph = self.glyphs.get(grapheme) if grapheme is not None else None
        if glyph is None:
            return None
        return DrawnGlyph(glyph.outline, glyph.advance_width)

    def write(self, text: str, script: Script) -> WrittenText:
        """The text as its Script shows it."""
        runs: list[str | DrawnGlyph] = []
        for character in text:
            glyph = self.glyph(script, character)
            if glyph is not None:
                runs.append(glyph)
            elif runs and isinstance(runs[-1], str):
                runs[-1] += character
            else:
                runs.append(character)
        guide_lines = script.guide_lines
        return WrittenText(text, tuple(runs), script.direction, script.font, guide_lines.top, guide_lines.bottom)

    def graphemes(self, graphemes: Iterable[Grapheme | None], script: Script) -> WrittenText:
        """Graphemes as their Script shows them. None is a Grapheme that was removed, and is left out."""
        return self.write("".join(g.text for g in graphemes if g is not None and g.text is not None), script)

@dataclass(frozen=True)
class TextPiece:
    """Some text at x on its line, in a font."""
    text: str
    font: QFont
    x: float
    width: float

@dataclass(frozen=True)
class GlyphPiece:
    """A Glyph with its origin at x on its line's baseline, scaled by `scale` pixels per em unit."""
    outline: Outline
    x: float
    width: float
    scale: float

@dataclass
class LaidOutLine:
    pieces: list[TextPiece | GlyphPiece]
    width: float
    # How far the line reaches above and below its baseline, in pixels.
    ascent: float
    descent: float

    @property
    def height(self) -> float:
        return self.ascent + self.descent

def _tokens(text: str) -> list[str]:
    # Words and the spaces between them, which is where lines can wrap.
    return re.findall(r"\s+|\S+", text)

def _ink_width(word: "_Word") -> float:
    # A word's width without the space at its end, which can hang past the end of a line.
    trailing = sum(p.width for p in word.pieces[-1:] if isinstance(p, TextPiece) and p.text.isspace())
    return word.width - trailing

def glyph_scale(font: QFont) -> float:
    """Pixels per em unit for Glyphs shown next to text in this font, so the em square is as big as the font's."""
    pixels = QFontInfo(font).pixelSize() or QFontMetricsF(font).height()
    return pixels / EM

@dataclass
class _Word:
    """Pieces that stay on one line together, with their x measured from the word's start, and the space after them."""
    pieces: list[TextPiece | GlyphPiece]
    width: float
    ascent: float
    descent: float
    # Words of the same right to left written text share a group, and go right to left on each line they're on.
    group: int | None = None
    # A line break comes after it.
    breaks: bool = False

class TextLayout:
    """Parts laid out in lines, left to right, starting from (0, 0) at the top left, in pixels.

    Written text in a right to left Script is laid out right to left inside its place on the line, word by word.
    Top to bottom Scripts are laid out left to right, since a line of a list or table only goes across.

    :param width: Wrap lines between words to fit this many pixels. Lines don't wrap without it.
    """

    def __init__(self, parts: Parts, font: QFont, width: float | None = None):
        self.font = font
        metrics = QFontMetricsF(font)
        self._spacing = metrics.leading()
        self._ascent, self._descent = metrics.ascent(), metrics.descent()
        words: list[_Word] = []
        for group, part in enumerate(parts):
            if isinstance(part, WrittenText):
                self._add_written(words, part, group)
                continue
            for number, chunk in enumerate(part.split("\n")):
                if number:
                    self._break(words)
                for token in _tokens(chunk):
                    self._add_text(words, token, font)
        self.lines = self._fill(words, width)

    @staticmethod
    def _break(words: list[_Word]):
        if not words or words[-1].breaks:
            words.append(_Word([], 0, 0, 0))
        words[-1].breaks = True

    def _word(self, words: list[_Word], starts: bool, group: int | None) -> _Word:
        # Spaces end a word, so a piece after one starts the next word.
        if starts or not words or words[-1].breaks or words[-1].group != group:
            words.append(_Word([], 0, 0, 0, group))
        return words[-1]

    def _add_text(self, words: list[_Word], token: str, font: QFont, group: int | None = None, shown: str | None = None):
        metrics = QFontMetricsF(font)
        is_space = token.isspace()
        previous = words[-1] if words else None
        starts = previous is None or (bool(previous.pieces) and isinstance(previous.pieces[-1], TextPiece) and previous.pieces[-1].text.isspace())
        word = self._word(words, starts and not is_space, group)
        width = metrics.horizontalAdvance(shown or token)
        word.pieces.append(TextPiece(shown or token, font, word.width, width))
        word.width += width
        word.ascent = max(word.ascent, metrics.ascent())
        word.descent = max(word.descent, metrics.descent())

    def _add_written(self, words: list[_Word], written: WrittenText, group: int):
        font = QFont(self.font)
        if written.font:
            font.setFamily(written.font)
        scale = glyph_scale(font)
        right_to_left = written.direction is WritingDirection.RIGHT_TO_LEFT
        first = len(words)
        for run in written.runs:
            if isinstance(run, DrawnGlyph):
                previous = words[-1] if words else None
                starts = previous is None or (bool(previous.pieces) and isinstance(previous.pieces[-1], TextPiece) and previous.pieces[-1].text.isspace())
                word = self._word(words, starts or len(words) == first, group if right_to_left else None)
                width = run.advance_width * scale
                word.pieces.append(GlyphPiece(run.outline, word.width, width, scale))
                word.width += width
                word.ascent = max(word.ascent, written.top * scale)
                word.descent = max(word.descent, -written.bottom * scale)
                continue
            for token in _tokens(run):
                shown = f"{RIGHT_TO_LEFT_OVERRIDE}{token}{POP_DIRECTIONAL_FORMATTING}" if right_to_left and not token.isspace() else None
                if right_to_left and len(words) == first:
                    words.append(_Word([], 0, 0, 0, group))
                self._add_text(words, token, font, group if right_to_left else None, shown)
        if right_to_left:
            # Each word reads right to left, so its pieces go the other way.
            for word in words[first:]:
                flipped: list[TextPiece | GlyphPiece] = []
                for piece in reversed(word.pieces):
                    x = word.width - piece.x - piece.width
                    flipped.append(TextPiece(piece.text, piece.font, x, piece.width) if isinstance(piece, TextPiece)
                                   else GlyphPiece(piece.outline, x, piece.width, piece.scale))
                word.pieces = flipped

    def _fill(self, words: list[_Word], width: float | None) -> list[LaidOutLine]:
        # First split the words into lines, breaking before a word that wouldn't fit.
        rows: list[list[_Word]] = [[]]
        used = 0.0
        for word in words:
            if width is not None and rows[-1] and used + _ink_width(word) > width:
                rows.append([])
                used = 0.0
            rows[-1].append(word)
            used += word.width
            if word.breaks:
                rows.append([])
                used = 0.0
        # Then place each line's words, flipping runs of the same right to left text.
        lines = []
        for row in rows:
            ordered: list[_Word] = []
            index = 0
            while index < len(row):
                end = index + 1
                while row[index].group is not None and end < len(row) and row[end].group == row[index].group:
                    end += 1
                ordered += reversed(row[index:end]) if row[index].group is not None else row[index:end]
                index = end
            line = LaidOutLine([], 0, self._ascent, self._descent)
            for word in ordered:
                line.pieces += [TextPiece(p.text, p.font, line.width + p.x, p.width) if isinstance(p, TextPiece)
                                else GlyphPiece(p.outline, line.width + p.x, p.width, p.scale) for p in word.pieces]
                line.width += word.width
                line.ascent = max(line.ascent, word.ascent)
                line.descent = max(line.descent, word.descent)
            lines.append(line)
        return lines

    @property
    def width(self) -> float:
        return max((line.width for line in self.lines), default=0)

    @property
    def height(self) -> float:
        return sum(line.height for line in self.lines) + self._spacing * max(len(self.lines) - 1, 0)

    def size(self) -> QSize:
        return QSize(int(self.width + 0.999), int(self.height + 0.999))

    def paint(self, painter: QPainter, rect: QRectF, color: QColor, alignment: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft):
        """Paint the lines inside `rect`, lined up by `alignment`, with text and Glyphs in `color`."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(rect)
        top = rect.top()
        if alignment & Qt.AlignmentFlag.AlignVCenter:
            top += (rect.height() - self.height) / 2
        elif alignment & Qt.AlignmentFlag.AlignBottom:
            top += rect.height() - self.height
        for line in self.lines:
            left = rect.left()
            if alignment & Qt.AlignmentFlag.AlignRight:
                left += rect.width() - line.width
            elif alignment & Qt.AlignmentFlag.AlignHCenter:
                left += (rect.width() - line.width) / 2
            baseline = top + line.ascent
            for piece in line.pieces:
                if isinstance(piece, TextPiece):
                    painter.setPen(color)
                    painter.setFont(piece.font)
                    painter.drawText(QPointF(left + piece.x, baseline), piece.text)
                    continue
                painter.save()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                # The outline's y points up from the baseline, so flip it.
                painter.translate(left + piece.x, baseline)
                painter.scale(piece.scale, -piece.scale)
                painter.drawPath(_path(piece.outline))
                painter.restore()
            top += line.height + self._spacing
        painter.restore()

@lru_cache(maxsize=1024)
def _path(outline: Outline) -> QPainterPath:
    # Outlines don't change once made, so the same one is turned into a path once, however often it's painted.
    return outline_path(outline)

def set_written(item: QListWidgetItem | QTableWidgetItem, parts: Parts):
    """Show the parts in a list or table item drawn by a WrittenTextDelegate.

    The item's text is the plain string either way. Its parts are only kept when there's a Glyph to draw,
    so a Script without Glyphs is shown just like before.
    """
    item.setText(plain_text(parts))
    item.setData(WRITTEN_ROLE, tuple(parts) if has_glyphs(parts) else None)

class WrittenTextDelegate(QStyledItemDelegate):
    """Draws items that have written text, set with set_written, with their Glyphs. Other items are drawn as usual."""

    def __init__(self, parent: QWidget | None = None, selected_color: str | None = None):
        """
        :param selected_color: The theme color of picked items' text, for lists whose stylesheet sets one.
            By default it's the palette's, like a table's.
        """
        super().__init__(parent)
        self.selected_color = selected_color

    @staticmethod
    def parts(index: QModelIndex) -> Parts | None:
        return index.data(WRITTEN_ROLE) or None

    def paint(self, painter: QPainter | None, option: QStyleOptionViewItem, index: QModelIndex):
        parts = self.parts(index)
        if parts is None or painter is None:
            super().paint(painter, option, index)
            return
        view = QStyleOptionViewItem(option)
        self.initStyleOption(view, index)
        widget = view.widget
        style = widget.style() if widget is not None else QApplication.style()
        assert style is not None
        # Let the style draw the background, the selection, and any icon or check box, then draw the text ourselves.
        view.text = ""
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, view, painter, widget)
        rect = QRectF(style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, view, widget))
        # Leave the same gap from the edges that the style leaves around text.
        margin = style.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, view, widget) + 1
        rect.adjust(margin, 0, -margin, 0)
        if view.state & QStyle.StateFlag.State_Selected:
            color = QColor(theme.color(self.selected_color)) if self.selected_color else view.palette.color(QPalette.ColorRole.HighlightedText)
        else:
            color = view.palette.color(QPalette.ColorRole.Text)
        wrap = rect.width() if view.features & QStyleOptionViewItem.ViewItemFeature.WrapText else None
        TextLayout(parts, view.font, wrap).paint(painter, rect, color, view.displayAlignment)

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        hint = super().sizeHint(option, index)
        parts = self.parts(index)
        if parts is None:
            return hint
        # The usual size is for the plain text, so swap its size for the written text's.
        view = QStyleOptionViewItem(option)
        self.initStyleOption(view, index)
        wraps = bool(view.features & QStyleOptionViewItem.ViewItemFeature.WrapText) and view.rect.width() > 0
        # A wrapped item is as wide as the view, so its text wraps at that width less the padding the style puts around the text.
        padding = hint.width() - TextLayout((plain_text(parts),), view.font).size().width()
        wrap = max(view.rect.width() - padding, 1) if wraps else None
        plain = TextLayout((plain_text(parts),), view.font, wrap).size()
        written = TextLayout(parts, view.font, wrap).size()
        width = hint.width() if wraps else max(hint.width() + written.width() - plain.width(), 0)
        return QSize(width, max(hint.height() + written.height() - plain.height(), hint.height()))

class WrittenLabel(QLabel):
    """A label that can show written text with its Glyphs. Without Glyphs, it's a plain label showing the text."""

    def __init__(self, text: str = "", role: str | None = None, parent: QWidget | None = None):
        super().__init__(text, parent)
        if role is not None:
            self.setProperty("role", role)
        self._parts: tuple[str | WrittenText, ...] | None = None

    @property
    def parts(self) -> tuple[str | WrittenText, ...] | None:
        """The parts it's drawing with Glyphs, or None if it's showing its text as usual."""
        return self._parts

    def set_written(self, parts: Parts):
        self._parts = tuple(parts) if has_glyphs(parts) else None
        self.setText(plain_text(parts))
        self.updateGeometry()
        self.update()

    def setText(self, a0: str | None):
        # Plain text from outside replaces the written text.
        if self._parts is not None and a0 != plain_text(self._parts):
            self._parts = None
        super().setText(a0)

    def _layout(self, width: float | None = None) -> TextLayout | None:
        return TextLayout(self._parts, self.font(), width if self.wordWrap() else None) if self._parts is not None else None

    def _grown(self, layout: TextLayout) -> QSize:
        # The layout's size with the label's margins around it.
        extra = 2 * self.margin()
        return layout.size().grownBy(self.contentsMargins()) + QSize(extra, extra)

    def sizeHint(self) -> QSize:
        layout = self._layout()
        return super().sizeHint() if layout is None else self._grown(layout)

    def minimumSizeHint(self) -> QSize:
        if self._parts is None:
            return super().minimumSizeHint()
        # A word-wrapped label can get as narrow as its widest word.
        if self.wordWrap():
            layout = TextLayout(self._parts, self.font(), 1)
            return QSize(layout.size().width(), self._grown(TextLayout(self._parts, self.font())).height())
        return self.sizeHint()

    def heightForWidth(self, a0: int) -> int:
        if self._parts is None:
            return super().heightForWidth(a0)
        margins = self.contentsMargins()
        inner = a0 - margins.left() - margins.right() - 2 * self.margin()
        return self._grown(TextLayout(self._parts, self.font(), max(inner, 1))).height()

    def paintEvent(self, a0: QPaintEvent | None):
        layout = self._layout()
        if layout is None:
            super().paintEvent(a0)
            return
        rect = QRectF(self.contentsRect()).adjusted(self.margin(), self.margin(), -self.margin(), -self.margin())
        layout = self._layout(rect.width())
        assert layout is not None
        painter = QPainter(self)
        layout.paint(painter, rect, self.palette().color(self.foregroundRole()), self.alignment())
        painter.end()

__all__ = ["DrawnGlyph", "GlyphPiece", "LaidOutLine", "Parts", "ScriptWriter", "TextLayout", "TextPiece", "WRITTEN_ROLE", "WrittenLabel",
           "WrittenText", "WrittenTextDelegate", "glyph_scale", "has_glyphs", "plain_text", "set_written"]
