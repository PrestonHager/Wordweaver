# pdf_document.py

"""A small document model and the one PDF renderer every PDF export shares.

An export builds a Document out of blocks, and render_pdf turns it into the PDF's bytes:

- Heading: a title (level 0) or a section heading (levels 1 to 3).
- Paragraph: body text made of Runs, each plain, bold, italic, or in small caps.
- Table: rows of cells, with the first row as a header unless it's turned off.
- InterlinearBlock: a word-by-word gloss, with one column per word and a free translation under it.
- PageBreak: starts a new page, like after a title page.

Every block is set in Charis SIL, an IPA font bundled in fonts/charis_sil under the SIL Open Font License,
and the font is embedded in the PDF, so it looks the same on any computer.
Exports build Documents from the domain and never use ReportLab themselves, so the renderer can change without them.

Text in a Script's own font
---------------------------

Spellings in an invented Script are set in the Script's exported font (font_export.py), so they show its Glyphs:

1. Add the font to the Document with ``font = document.add_script_font(glyphs, script)``. It gives back the font's name,
   or "" when the Script has no Glyphs, which means the IPA font, so callers don't need to check.
2. Pass that name as ``font=`` to a Run or a Heading. Table cells and an InterlinearBlock's lines can be a Run (or a tuple
   of Runs) instead of a string, to set them in it too. ``document.add_font(name, data)`` adds any other TrueType font.

Each character a Run's font doesn't have, like a Grapheme without a Glyph or the space between two words, falls back
to the IPA font, so text never goes missing. Every font a Document uses is embedded, as a subset of the characters in it.
A Script's font has only a regular style, so bold or italic Runs in it look regular.
"""

import dataclasses
import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

if TYPE_CHECKING:
    from descriptors import Descriptor
    from glyphs import Glyphs
    from writing import Script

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
    """A piece of text in one style. The font is the name of one added to the Document, and "" is the IPA font.

    Small caps are set as capitals at a smaller size, since ReportLab can't turn on a font's own small caps.
    The text is kept as it is, so a PDF reader copies PST as PST.
    """
    text: str
    bold: bool = False
    italic: bool = False
    font: str = ""
    small_caps: bool = False

# A Table cell or an InterlinearBlock line: plain text in the IPA font, or Runs, which can be in another font.
Cell = str | Run | tuple[Run, ...]

@dataclass(frozen=True)
class Heading:
    """A heading. Level 0 is a document title, set large and centred, and levels 1 to 3 are sections and subsections.

    The font is the name of one added to the Document, like a Script's for a dictionary's letter headings.
    """
    text: str
    level: int = 1
    font: str = ""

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

def descriptor_paragraphs(descriptors: Iterable["Descriptor"]) -> list[Paragraph]:
    """A title page's lines for Descriptors, like "Era: Bronze Age", centred, in their order. Ones without a value are left out."""
    return [Paragraph((Run(f"{d.name}: ", bold=True), Run(d.value)), centred=True) for d in descriptors if d.value]

@dataclass(frozen=True)
class Table:
    """Rows of text cells. Short rows are padded with empty cells. The first row is a header unless `header` is off."""
    rows: tuple[tuple[Cell, ...], ...]
    header: bool = True

@dataclass(frozen=True)
class InterlinearBlock:
    """A word-by-word gloss. Each word is a column of lines, like ("ʃat-i", "cat-PL"), and the translation goes under them.

    Columns that don't fit on one line wrap onto the next, like they do in a book.
    """
    words: tuple[tuple[Cell, ...], ...]
    translation: str = ""

@dataclass(frozen=True)
class PageBreak:
    """Starts a new page."""

Block = Heading | Paragraph | Table | InterlinearBlock | PageBreak

@dataclass
class Document:
    """A document to render as a PDF: its title and author for the PDF's properties, its blocks in order,
    and the TrueType fonts its Runs can be set in, besides the IPA font, by name.
    """
    title: str
    author: str = ""
    blocks: list[Block] = field(default_factory=list)
    fonts: dict[str, bytes] = field(default_factory=dict)

    def add(self, *blocks: Block) -> "Document":
        """Add blocks at the end. It returns the Document, so calls can be chained."""
        self.blocks.extend(blocks)
        return self

    def add_font(self, name: str, data: bytes) -> str:
        """Add a TrueType font, so Runs with ``font=name`` are set in it. It replaces one with the same name, and gives back the name.

        :raises ValueError: If the name is empty, since that's the IPA font.
        """
        if not name:
            raise ValueError("A font needs a name, since \"\" is the IPA font")
        self.fonts[name] = data
        return name

    def add_script_font(self, glyphs: "Glyphs", script: "Script") -> str:
        """Add a Script's exported font, and give back its name for Runs, like "Script 12".

        It's "" when none of the Script's Graphemes has a Glyph, so its text is set in the IPA font like any other.
        Adding the same Script again gives back the same name without building the font again.
        """
        name = f"Script {script.id}"
        if name in self.fonts:
            return name
        from font_export import export_font
        exported = export_font(glyphs, script)
        if not exported.glyph_names:
            return ""
        return self.add_font(name, exported.data)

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

@dataclass(frozen=True)
class _Font:
    # A Document's font as ReportLab knows it, and the characters it has.
    name: str
    characters: frozenset[int]

# The Document's fonts by their names in it.
_Fonts = dict[str, _Font]

# How long the start of a font's own PostScript name can be, before the part made from its contents.
_MAX_POSTSCRIPT_PREFIX = 46

def _register_document_fonts(document: Document) -> _Fonts:
    # ReportLab keeps fonts for the whole process, by their names and by their PostScript names, so it would reuse the
    # first of two fonts with the same PostScript name, like a Script's from before its Glyphs changed. So each font's
    # PostScript name gets a part made from its contents, like "Tengwar-Regular-0123456789abcdef", and it's registered by that.
    import io

    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    fonts = {}
    registered = pdfmetrics.getRegisteredFontNames()
    for key, data in document.fonts.items():
        name, data = _uniquely_named(data)
        if name not in registered:
            pdfmetrics.registerFont(TTFont(name, io.BytesIO(data)))
            # It only has a regular style, so bold and italic markup keep to it.
            for bold in (0, 1):
                for italic in (0, 1):
                    addMapping(name, bold, italic, name)
        font = pdfmetrics.getFont(name)
        fonts[key] = _Font(name, frozenset(font.face.charToGlyph))  # pyright: ignore[reportAttributeAccessIssue]  Only a TTFont has a face.
    return fonts

def _uniquely_named(data: bytes) -> tuple[str, bytes]:
    # The font with its contents' hash added to its PostScript name, and that name.
    import io

    from fontTools.ttLib import TTFont as FontFile
    font = FontFile(io.BytesIO(data))
    names = font["name"]
    original = "".join(c for c in (names.getDebugName(6) or "Font") if c.isascii() and c.isalnum() or c in "-_")  # pyright: ignore[reportAttributeAccessIssue]  fontTools' table classes are dynamic.
    name = f"{original[:_MAX_POSTSCRIPT_PREFIX]}-{hashlib.sha256(data).hexdigest()[:16]}"
    for record in [record for record in names.names if record.nameID == 6]:  # pyright: ignore[reportAttributeAccessIssue]
        names.setName(name, 6, record.platformID, record.platEncID, record.langID)  # pyright: ignore[reportAttributeAccessIssue]
    out = io.BytesIO()
    font.save(out)
    return name, out.getvalue()

def render_pdf(document: Document) -> bytes:
    """Render a Document as an A4 PDF with the bundled IPA font and the Document's own fonts embedded, and return its bytes.

    The same Document always gives the same bytes, since the PDF's dates and ID don't change between runs.

    :raises ValueError: If a Run's font isn't one of the Document's.
    """
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate

    register_fonts()
    fonts = _register_document_fonts(document)
    out = io.BytesIO()
    template = SimpleDocTemplate(out, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                                 title=document.title, author=document.author, creator="Wordweaver", invariant=True,
                                 # The canvas starts in the IPA font, so the PDF has no font that isn't embedded.
                                 initialFontName=FONT_NAME)
    styles = _styles()
    flowables = [flowable for block in document.blocks for flowable in _flowables(block, styles, template.width, fonts)]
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
        # A line of an InterlinearBlock set from Runs, as tall as a plain line in the table.
        "interlinear": ParagraphStyle("Interlinear", parent=body, spaceAfter=0, leading=body.fontSize * 1.2),
        "header": ParagraphStyle("Header", parent=body, fontName=f"{FONT_NAME}-Bold", spaceAfter=0),
        "translation": ParagraphStyle("Translation", parent=body, spaceBefore=2, spaceAfter=10),
        0: ParagraphStyle("Title", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=30, leading=36, alignment=TA_CENTER, spaceBefore=180, spaceAfter=24),
        1: ParagraphStyle("Heading1", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=18, leading=22, spaceBefore=14, spaceAfter=8),
        2: ParagraphStyle("Heading2", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=14, leading=18, spaceBefore=10, spaceAfter=6),
        3: ParagraphStyle("Heading3", parent=body, fontName=f"{FONT_NAME}-Bold", fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=4),
    }

def _runs(cell: Cell) -> tuple[Run, ...]:
    if isinstance(cell, str):
        return (Run(cell),)
    if isinstance(cell, Run):
        return (cell,)
    return cell

def _segments(run: Run, fonts: _Fonts) -> list[tuple[str, str]]:
    # The Run's text split into the pieces its font has and the pieces it falls back to the IPA font for, as
    # (ReportLab font name, text), with "" for the IPA font.
    if not run.font:
        return [("", run.text)] if run.text else []
    font = fonts.get(run.font)
    if font is None:
        raise ValueError(f"The font {run.font!r} isn't one of the Document's, so add it with Document.add_font first")
    segments: list[tuple[str, str]] = []
    for character in run.text:
        name = font.name if ord(character) in font.characters else ""
        if segments and segments[-1][0] == name:
            segments[-1] = (name, segments[-1][1] + character)
        else:
            segments.append((name, character))
    return segments

def _small_caps(run: Run) -> Run:
    # A small-caps Run's text as it's drawn, in capitals.
    return dataclasses.replace(run, text=run.text.upper()) if run.small_caps else run

def _markup(runs: Iterable[Run], fonts: _Fonts, size: float = 10.5) -> str:
    # ReportLab's Paragraph reads a little XML, so the text is escaped and the styles and fonts become tags.
    # `size` is the style's font size, which small caps are made smaller than.
    parts = []
    for run in runs:
        for font, piece in _segments(_small_caps(run), fonts):
            text = escape(piece).replace("\n", "<br/>")
            if run.small_caps:
                text = f'<font size="{size * SMALL_CAPS_SCALE:g}">{text}</font>'
            if run.bold:
                text = f"<b>{text}</b>"
            if run.italic:
                text = f"<i>{text}</i>"
            if font:
                text = f'<font name="{font}">{text}</font>'
            parts.append(text)
    return "".join(parts)

def _width(cell: Cell, fonts: _Fonts, size: float) -> float:
    # How wide a cell's text is set on one line.
    from reportlab.pdfbase.pdfmetrics import stringWidth
    total = 0.0
    for run in _runs(cell):
        ipa = FONT_NAME + ("-BoldItalic" if run.bold and run.italic else "-Bold" if run.bold else "-Italic" if run.italic else "")
        run_size = size * SMALL_CAPS_SCALE if run.small_caps else size
        total += sum(stringWidth(piece, font or ipa, run_size) for font, piece in _segments(_small_caps(run), fonts))
    return total

def _flowables(block: Block, styles: dict, width: float, fonts: _Fonts) -> list:
    from reportlab.platypus import PageBreak as RLPageBreak, Paragraph as RLParagraph
    if isinstance(block, Heading):
        return [RLParagraph(_markup((Run(block.text, font=block.font),), fonts), styles[block.level])]
    if isinstance(block, Paragraph):
        style = styles["centred"] if block.centred else styles["hanging"] if block.hanging_indent else styles["body"]
        return [RLParagraph(_markup(block.runs, fonts, style.fontSize), style)]
    if isinstance(block, Table):
        return [_table(block, styles, fonts)] if block.rows else []
    if isinstance(block, InterlinearBlock):
        return _interlinear(block, styles, width, fonts)
    return [RLPageBreak()]

def _table(table: Table, styles: dict, fonts: _Fonts):
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph as RLParagraph, Table as RLTable, TableStyle
    columns = max(len(row) for row in table.rows)
    cells = []
    for number, row in enumerate(table.rows):
        style = styles["header"] if table.header and number == 0 else styles["cell"]
        cells.append([RLParagraph(_markup(_runs(cell), fonts), style) for cell in tuple(row) + ("",) * (columns - len(row))])
    # Tables start each cell in Helvetica unless told otherwise, which would put a font in the PDF that isn't embedded.
    commands = [("FONTNAME", (0, 0), (-1, -1), FONT_NAME), ("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if table.header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")))
    return RLTable(cells, repeatRows=1 if table.header else 0, style=TableStyle(commands), hAlign="LEFT")

def _interlinear(block: InterlinearBlock, styles: dict, width: float, fonts: _Fonts) -> list:
    from reportlab.platypus import Paragraph as RLParagraph, Table as RLTable, TableStyle
    if not block.words:
        return [RLParagraph(_markup((Run(block.translation),), fonts), styles["translation"])] if block.translation else []
    size = styles["cell"].fontSize
    lines = max(len(word) for word in block.words)
    words: list[tuple[Cell, ...]] = [tuple(word) + ("",) * (lines - len(word)) for word in block.words]
    widths = [max(_width(line, fonts, size) for line in word) + _COLUMN_GAP for word in words]
    # Plain text goes in the cell as it is, and Runs, which can change font partway, as a one-line Paragraph.
    line_style = styles["interlinear"]
    # Break the columns into rows that each fit across the page.
    flowables = []
    for start, end in _wrap(widths, width):
        cells = [[word[line] if isinstance(word[line], str) else RLParagraph(_markup(_runs(word[line]), fonts, size), line_style)
                  for word in words[start:end]] for line in range(lines)]
        flowables.append(RLTable(cells, colWidths=widths[start:end], hAlign="LEFT", style=TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), FONT_NAME), ("FONTSIZE", (0, 0), (-1, -1), size),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)])))
    if block.translation:
        flowables.append(RLParagraph(_markup((Run(block.translation),), fonts), styles["translation"]))
    return flowables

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

__all__ = ["FONT_DIR", "FONT_NAME", "HANGING_INDENT", "Block", "Cell", "Document", "Heading", "InterlinearBlock", "PageBreak", "Paragraph", "Run", "descriptor_paragraphs",
           "SMALL_CAPS_SCALE", "Table", "register_fonts", "render_pdf"]
