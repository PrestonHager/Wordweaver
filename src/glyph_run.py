# glyph_run.py
#
# Glyphs set next to each other, spaced by their metrics: each one starts where the one before it advanced to.
# lay_out works out where each Glyph goes without any Qt, and GlyphRunView draws a run in a widget.

from collections.abc import Iterable
from dataclasses import dataclass

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPaintEvent
from PyQt6.QtWidgets import QSizePolicy, QWidget

from glyph_editor import outline_path
from glyphs import Glyph, Glyphs, Outline
from guide_lines import DEFAULT_GUIDE_LINES, GuideLines
from theme import theme
from writing import Grapheme, WritingDirection

@dataclass(frozen=True)
class PlacedGlyph:
    """One Glyph in a run: its outline, and where its origin (x = 0 on its baseline) goes, in em units with y up."""
    outline: Outline
    x: int
    y: int

@dataclass(frozen=True)
class GlyphRun:
    """Glyphs laid out in lines, in em units with y up.

    The first line's baseline is at y = 0, and each line after it is one line height lower.
    """
    glyphs: tuple[PlacedGlyph, ...]
    # How wide the widest line is, and how many lines there are.
    width: int
    lines: int
    # The guide lines the run was laid out with, which give how tall each line is.
    guide_lines: GuideLines

    @property
    def line_height(self) -> int:
        return line_height(self.guide_lines)

    @property
    def height(self) -> int:
        return self.lines * self.line_height

def line_height(guide_lines: GuideLines) -> int:
    """How far apart lines of Glyphs are: from the highest guide line to the lowest."""
    return max(guide_lines.top - guide_lines.bottom, 1)

def lay_out(glyphs: Iterable[tuple[Outline, int]], direction: WritingDirection = WritingDirection.LEFT_TO_RIGHT,
            guide_lines: GuideLines = DEFAULT_GUIDE_LINES, line_width: int | None = None) -> GlyphRun:
    """Set Glyphs next to each other, each given as its (outline, advance width).

    Left to right, each one starts at the advance width of the one before. Right to left, the first one is on the right.
    Top to bottom, they go down one line height at a time, since Glyphs don't have heights of their own yet.

    :param line_width: For left to right and right to left, start a new line before a Glyph would go past this many em units.
    """
    items = list(glyphs)
    if direction is WritingDirection.TOP_TO_BOTTOM:
        step = line_height(guide_lines)
        placed = tuple(PlacedGlyph(outline, 0, -i * step) for i, (outline, _) in enumerate(items))
        return GlyphRun(placed, max((width for _, width in items), default=0), len(items), guide_lines)
    # First break the Glyphs into lines, then place each line.
    lines: list[list[tuple[Outline, int]]] = [[]]
    used = 0
    for outline, width in items:
        if line_width is not None and lines[-1] and used + width > line_width:
            lines.append([])
            used = 0
        lines[-1].append((outline, width))
        used += width
    widest = max(sum(width for _, width in line) for line in lines)
    step = line_height(guide_lines)
    placed_list: list[PlacedGlyph] = []
    for number, line in enumerate(lines):
        pen = 0
        for outline, width in line:
            # Right to left, each Glyph's box ends where the one before it began, starting from the right edge.
            x = widest - pen - width if direction is WritingDirection.RIGHT_TO_LEFT else pen
            placed_list.append(PlacedGlyph(outline, x, -number * step))
            pen += width
    return GlyphRun(tuple(placed_list), widest, len(lines) if items else 0, guide_lines)

def drawn_glyphs(glyphs: Glyphs, graphemes: Iterable[Grapheme]) -> list[Glyph]:
    """The Glyphs of the Graphemes that have one, in order."""
    return [glyph for glyph in (glyphs.get(grapheme) for grapheme in graphemes) if glyph is not None]

class GlyphRunView(QWidget):
    """Draws Glyphs next to each other, spaced by their metrics, in the Script's direction. Long runs wrap onto more lines."""

    def __init__(self, line_pixels: int = 40, parent: QWidget | None = None):
        """
        :param line_pixels: How many pixels tall a line is, from the highest guide line to the lowest.
        """
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.line_pixels = line_pixels
        self._glyphs: list[tuple[Outline, int]] = []
        self.direction = WritingDirection.LEFT_TO_RIGHT
        self.guide_lines = DEFAULT_GUIDE_LINES
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        theme.changed.connect(self.update)

    def set_glyphs(self, glyphs: Iterable[tuple[Outline, int]], direction: WritingDirection = WritingDirection.LEFT_TO_RIGHT,
                   guide_lines: GuideLines = DEFAULT_GUIDE_LINES):
        """Show these (outline, advance width) pairs."""
        self._glyphs = list(glyphs)
        self.direction = direction
        self.guide_lines = guide_lines
        self.updateGeometry()
        self.update()

    @property
    def scale(self) -> float:
        """Pixels per em unit."""
        return self.line_pixels / line_height(self.guide_lines)

    def run(self, width: int | None = None) -> GlyphRun:
        """The run laid out to fit `width` pixels, or the widget's own width."""
        pixels = self.width() if width is None else width
        return lay_out(self._glyphs, self.direction, self.guide_lines, max(int(pixels / self.scale), 1))

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, a0: int) -> int:
        return max(round(self.run(a0).height * self.scale), self.line_pixels)

    def sizeHint(self) -> QSize:
        width = round(lay_out(self._glyphs, self.direction, self.guide_lines).width * self.scale)
        return QSize(min(width, 480), self.heightForWidth(min(width, 480) or 480))

    def minimumSizeHint(self) -> QSize:
        return QSize(self.line_pixels, self.line_pixels)

    def paintEvent(self, a0: QPaintEvent | None):
        run = self.run()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.color("text")))
        scale = self.scale
        # Right to left lines hug the right edge, like right to left text does.
        left = max(self.width() / scale - run.width, 0) if self.direction is WritingDirection.RIGHT_TO_LEFT else 0
        for glyph in run.glyphs:
            painter.save()
            # Each line's top is its highest guide line, and y is flipped to point down.
            painter.scale(scale, -scale)
            painter.translate(left + glyph.x, glyph.y - self.guide_lines.top)
            painter.drawPath(outline_path(glyph.outline))
            painter.restore()
        painter.end()

__all__ = ["GlyphRun", "GlyphRunView", "PlacedGlyph", "drawn_glyphs", "lay_out", "line_height"]
