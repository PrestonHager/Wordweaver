# pdf_document.py

"""A small document model and the one PDF renderer every PDF export shares.

An export builds a Document out of blocks, and render_pdf turns it into the PDF's bytes:

- Heading: a title (level 0) or a section heading (levels 1 to 3).
- Paragraph: body text made of Runs, each plain, bold, italic, or in small caps.
- Table: rows of cells, with the first row as a header unless it's turned off.
- InterlinearBlock: a word-by-word gloss, with one column per word and a free translation under it. A line can be plain text or Runs.
- PageBreak: starts a new page, like after a title page.

Every block is set in Charis SIL, an IPA font bundled in fonts/charis_sil under the SIL Open Font License,
and the font is embedded in the PDF, so it looks the same on any computer.
Exports build Documents from the domain and never use ReportLab themselves, so the renderer can change without them.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

FONT_DIR = Path(__file__).parent / "fonts" / "charis_sil"
FONT_NAME = "CharisSIL"
# The font's four styles, by the name ReportLab knows each by.
FONT_FILES = {
    FONT_NAME: "CharisSIL-Regular.ttf",
    f"{FONT_NAME}-Bold": "CharisSIL-Bold.ttf",
    f"{FONT_NAME}-Italic": "CharisSIL-Italic.ttf",
    f"{FONT_NAME}-BoldItalic": "CharisSIL-BoldItalic.ttf",
}

@dataclass(frozen=True)
class Run:
    """A piece of a Paragraph's text, in one style.

    Small caps are set as capitals at a smaller size, since ReportLab can't turn on a font's own small caps.
    The text is kept as it is, so a PDF reader copies PST as PST.
    """
    text: str
    bold: bool = False
    italic: bool = False
    small_caps: bool = False

@dataclass(frozen=True)
class Heading:
    """A heading. Level 0 is a document title, set large and centred, and levels 1 to 3 are sections and subsections."""
    text: str
    level: int = 1

    def __post_init__(self):
        if not 0 <= self.level <= 3:
            raise ValueError(f"A Heading's level is 0 to 3, not {self.level}")

@dataclass(frozen=True)
class Paragraph:
    """Body text, made of Runs. A hanging indent pushes every line but the first in, like a dictionary entry."""
    runs: tuple[Run, ...]
    hanging_indent: bool = False
    centred: bool = False

    @classmethod
    def plain(cls, text: str, centred: bool = False) -> "Paragraph":
        """A Paragraph of plain text."""
        return cls((Run(text),), centred=centred)

    @property
    def text(self) -> str:
        """The Paragraph's text without its styles."""
        return "".join(run.text for run in self.runs)

@dataclass(frozen=True)
class Table:
    """Rows of text cells. Short rows are padded with empty cells. The first row is a header unless `header` is off."""
    rows: tuple[tuple[str, ...], ...]
    header: bool = True

@dataclass(frozen=True)
class InterlinearBlock:
    """A word-by-word gloss. Each word is a column of lines, like ("ʃat-i", "cat-PL"), and the translation goes under them.

    A line is plain text, or Runs when part of it is styled, like a gloss with its abbreviations in small caps.
    Columns that don't fit on one line wrap onto the next, like they do in a book.
    """
    words: tuple[tuple["str | tuple[Run, ...]", ...], ...]
    translation: str = ""

@dataclass(frozen=True)
class PageBreak:
    """Starts a new page."""

Block = Heading | Paragraph | Table | InterlinearBlock | PageBreak

@dataclass
class Document:
    """A document to render as a PDF: its title and author for the PDF's properties, and its blocks in order."""
    title: str
    author: str = ""
    blocks: list[Block] = field(default_factory=list)

    def add(self, *blocks: Block) -> "Document":
        """Add blocks at the end. It returns the Document, so calls can be chained."""
        self.blocks.extend(blocks)
        return self

# How far, in points, the lines after the first in a hanging-indent Paragraph go in.
HANGING_INDENT = 18
# The space between an InterlinearBlock's columns.
_COLUMN_GAP = 10
# How big small caps are next to the text around them.
SMALL_CAPS_SCALE = 0.8

def register_fonts():
    """Register the bundled IPA font with ReportLab. It's safe to call more than once."""
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    registered = pdfmetrics.getRegisteredFontNames()
    for name, file in FONT_FILES.items():
        if name not in registered:
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file)))
    # Map bold and italic in Paragraph markup onto the font's own styles.
    addMapping(FONT_NAME, 0, 0, FONT_NAME)
    addMapping(FONT_NAME, 1, 0, f"{FONT_NAME}-Bold")
    addMapping(FONT_NAME, 0, 1, f"{FONT_NAME}-Italic")
    addMapping(FONT_NAME, 1, 1, f"{FONT_NAME}-BoldItalic")

def render_pdf(document: Document) -> bytes:
    """Render a Document as an A4 PDF with the bundled IPA font embedded, and return its bytes.

    The same Document always gives the same bytes, since the PDF's dates and ID don't change between runs.
    """
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate

    register_fonts()
    out = io.BytesIO()
    template = SimpleDocTemplate(out, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                                 title=document.title, author=document.author, creator="Wordweaver", invariant=True,
                                 # The canvas starts in the IPA font, so the PDF has no font that isn't embedded.
                                 initialFontName=FONT_NAME)
    styles = _styles()
    flowables = [flowable for block in document.blocks for flowable in _flowables(block, styles, template.width)]
    template.build(flowables, onFirstPage=lambda canvas, doc: None, onLaterPages=_page_number)
    return out.getvalue()

def _styles() -> dict:
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.styles import ParagraphStyle
    body = ParagraphStyle("Body", fontName=FONT_NAME, bulletFontName=FONT_NAME, fontSize=10.5, leading=14, spaceAfter=5)
    return {
        "body": body,
        "centred": ParagraphStyle("Centred", parent=body, alignment=TA_CENTER, fontSize=12, leading=16, spaceAfter=10),
        "hanging": ParagraphStyle("Hanging", parent=body, leftIndent=HANGING_INDENT, firstLineIndent=-HANGING_INDENT),
        "cell": ParagraphStyle("Cell", parent=body, spaceAfter=0),
        "header": ParagraphStyle("Header", parent=body, fontName=f"{FONT_NAME}-Bold", spaceAfter=0),
        # A styled line of an InterlinearBlock, sized like its plain lines.
        "gloss": ParagraphStyle("Gloss", parent=body, leading=12.5, spaceAfter=0),
        "translation": ParagraphStyle("Translation", parent=body, spaceBefore=2, spaceAfter=10),
        0: ParagraphStyle("Title", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=30, leading=36, alignment=TA_CENTER, spaceBefore=180, spaceAfter=24),
        1: ParagraphStyle("Heading1", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=18, leading=22, spaceBefore=14, spaceAfter=8),
        2: ParagraphStyle("Heading2", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=14, leading=18, spaceBefore=10, spaceAfter=6),
        3: ParagraphStyle("Heading3", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=4),
    }

def _markup(runs: Iterable[Run], size: float = 10.5) -> str:
    # ReportLab's Paragraph reads a little XML, so the text is escaped and the styles become tags.
    # `size` is the style's font size, which small caps are made smaller than.
    parts = []
    for run in runs:
        text = escape(run.text).replace("\n", "<br/>")
        if run.small_caps:
            text = f'<font size="{size * SMALL_CAPS_SCALE:g}">{text.upper()}</font>'
        if run.bold:
            text = f"<b>{text}</b>"
        if run.italic:
            text = f"<i>{text}</i>"
        parts.append(text)
    return "".join(parts)

def _flowables(block: Block, styles: dict, width: float) -> list:
    from reportlab.platypus import PageBreak as RLPageBreak, Paragraph as RLParagraph
    if isinstance(block, Heading):
        return [RLParagraph(_markup((Run(block.text),)), styles[block.level])]
    if isinstance(block, Paragraph):
        style = styles["centred"] if block.centred else styles["hanging"] if block.hanging_indent else styles["body"]
        return [RLParagraph(_markup(block.runs, style.fontSize), style)]
    if isinstance(block, Table):
        return [_table(block, styles)] if block.rows else []
    if isinstance(block, InterlinearBlock):
        return _interlinear(block, styles, width)
    return [RLPageBreak()]

def _table(table: Table, styles: dict):
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph as RLParagraph, Table as RLTable, TableStyle
    columns = max(len(row) for row in table.rows)
    cells = []
    for number, row in enumerate(table.rows):
        style = styles["header"] if table.header and number == 0 else styles["cell"]
        cells.append([RLParagraph(_markup((Run(text),)), style) for text in tuple(row) + ("",) * (columns - len(row))])
    # Tables start each cell in Helvetica unless told otherwise, which would put a font in the PDF that isn't embedded.
    commands = [("FONTNAME", (0, 0), (-1, -1), FONT_NAME), ("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if table.header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")))
    return RLTable(cells, repeatRows=1 if table.header else 0, style=TableStyle(commands), hAlign="LEFT")

def _interlinear(block: InterlinearBlock, styles: dict, width: float) -> list:
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus import Paragraph as RLParagraph, Table as RLTable, TableStyle
    if not block.words:
        return [RLParagraph(_markup((Run(block.translation),)), styles["translation"])] if block.translation else []
    size = styles["cell"].fontSize
    lines = max(len(word) for word in block.words)
    words = [tuple(word) + ("",) * (lines - len(word)) for word in block.words]

    def line_width(line: "str | tuple[Run, ...]") -> float:
        if isinstance(line, str):
            return stringWidth(line, FONT_NAME, size)
        return sum(stringWidth(run.text.upper(), FONT_NAME, size * SMALL_CAPS_SCALE) if run.small_caps
                   else stringWidth(run.text, _run_font(run), size) for run in line)

    def cell(line: "str | tuple[Run, ...]"):
        # Runs need a Paragraph for their styles, which mustn't wrap, so it's given the room the column was measured for.
        return line if isinstance(line, str) else RLParagraph(_markup(line, size), styles["gloss"])

    widths = [max(line_width(line) for line in word) + _COLUMN_GAP for word in words]
    # Break the columns into rows that each fit across the page.
    flowables = []
    for start, end in _wrap(widths, width):
        cells = [[cell(word[line]) for word in words[start:end]] for line in range(lines)]
        flowables.append(RLTable(cells, colWidths=widths[start:end], hAlign="LEFT", style=TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), FONT_NAME), ("FONTSIZE", (0, 0), (-1, -1), size),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)])))
    if block.translation:
        flowables.append(RLParagraph(_markup((Run(block.translation),)), styles["translation"]))
    return flowables

def _run_font(run: Run) -> str:
    # The name ReportLab knows a Run's style of the font by.
    if run.bold and run.italic:
        return f"{FONT_NAME}-BoldItalic"
    if run.bold:
        return f"{FONT_NAME}-Bold"
    return f"{FONT_NAME}-Italic" if run.italic else FONT_NAME

def _wrap(widths: Sequence[float], width: float) -> list[tuple[int, int]]:
    # Each row takes as many columns as fit, and always at least one, so a very wide word still shows.
    rows = []
    start, used = 0, 0.0
    for i, column in enumerate(widths):
        if i > start and used + column > width:
            rows.append((start, i))
            start, used = i, 0.0
        used += column
    rows.append((start, len(widths)))
    return rows

def _page_number(canvas, doc):
    # Every page but the first, which is usually a title page, gets its number at the bottom.
    canvas.saveState()
    canvas.setFont(FONT_NAME, 9)
    canvas.drawCentredString(doc.pagesize[0] / 2, doc.bottomMargin / 2, str(doc.page))
    canvas.restoreState()

__all__ = ["FONT_DIR", "FONT_NAME", "HANGING_INDENT", "Block", "Document", "Heading", "InterlinearBlock", "PageBreak", "Paragraph", "Run",
           "SMALL_CAPS_SCALE", "Table", "register_fonts", "render_pdf"]
