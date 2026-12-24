# font_export.py
#
# Export a Script as an OpenType font, so its Glyphs can be used in other apps (spec #24).
#
# The font is a TrueType-flavoured OpenType font (.ttf, with a glyf table), built with fontTools:
# - TrueType outlines are quadratic, so cubic curves are turned into quadratic ones within a unit (cu2qu). TrueType is
#   what every system, browser and PDF writer can use, which is why it's picked over a CFF (.otf) font.
# - A Glyph fills with the even-odd rule (see glyphs.py), but a font fills with the nonzero one. So each outline is run
#   through skia-pathops first, which removes the overlaps and gives the contours the right directions (clockwise
#   outsides, counterclockwise holes), and the font looks the same as the app.
# - A composed Glyph is exported flattened, as an ordinary glyph with its composed outline, not as a glyf composite.
#   Each of its Components is cleaned up on its own and then they're joined, so Components that overlap are filled
#   where they cross instead of leaving a hole, like the composed Glyph editor shows them.
# - Every Grapheme with a Glyph gets one glyph, in the Script's order, named after the Grapheme, and a cmap entry from
#   its code point. Graphemes without a Glyph are left out, so another font can show them.
# - The font also has .notdef, a space (unless the Script draws its own), the Script's guide lines as its vertical
#   metrics, and the name and version set on the Script.
#
# This module doesn't use Qt, so it can be tested and used without the app.

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

import pathops
from fontTools.agl import toUnicode
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import Glyph as TTGlyph

from glyph_composition import Transform
from glyphs import EM, Glyphs, Outline, SegmentKind
from writing import Grapheme, Script, WritingDirection, code_point_notation

# How far a quadratic curve can be from the cubic one it stands for, in em units.
MAX_CURVE_ERROR = 1.0
# How wide the space is, when the Script doesn't draw one: a quarter of the em, like most fonts.
SPACE_WIDTH = EM // 4
SPACE = 0x0020
NO_BREAK_SPACE = 0x00A0
# How wide the .notdef box is, which shows for a character the font doesn't have.
NOTDEF_WIDTH = EM // 2
# The longest glyph name a font should have.
MAX_GLYPH_NAME_LENGTH = 63
# fsSelection bits: a regular style, and line spacing from the typographic ascender and descender.
_REGULAR = 1 << 6
_USE_TYPO_METRICS = 1 << 7

@dataclass(frozen=True)
class ExportedFont:
    """A Script exported as a font: the .ttf file, what's in it, and short instructions for installing it."""
    data: bytes
    family: str
    version: str
    # A file name for it, like "Tengwar-Regular.ttf".
    file_name: str
    # Each exported Grapheme's glyph name, by the Grapheme's ID.
    glyph_names: dict[int, str]
    # The Graphemes that aren't in the font, because they don't have a Glyph yet.
    left_out: list[Grapheme] = field(default_factory=list)
    instructions: str = ""

    def write(self, file: str | Path) -> tuple[Path, Path]:
        """Save the font to a file, and its install instructions next to it, like "MyScript-Regular - How to install.txt".

        The instructions name the font file it was really saved as. Gives back both paths.

        :raises OSError: If either file can't be written.
        """
        font_path = Path(file)
        instructions_path = font_path.with_name(f"{font_path.stem} - How to install.txt")
        font_path.write_bytes(self.data)
        instructions_path.write_text(self.instructions.replace(self.file_name, font_path.name), encoding="utf-8")
        return font_path, instructions_path

def export_font(glyphs: Glyphs, script: Script) -> ExportedFont:
    """Build a Script's font from its Graphemes' Glyphs. See the top of this module for what goes in it."""
    family = script.export_font_family[:MAX_GLYPH_NAME_LENGTH]
    version = str(script.export_font_version)
    ps_name = postscript_name(family, script)
    guides = script.guide_lines

    # First, which Graphemes go in and what their glyphs are called.
    drawn = [(g, glyph) for g in script if (glyph := glyphs.get(g)) is not None]
    left_out = [g for g in script if glyphs.get(g) is None]
    names = glyph_names([g for g, _ in drawn])
    order = [".notdef"]
    cmap: dict[int, str] = {}
    code_points = {g.code_point for g, _ in drawn}
    if SPACE not in code_points:
        order.append("space")
        cmap[SPACE] = "space"
        if NO_BREAK_SPACE not in code_points:
            cmap[NO_BREAK_SPACE] = "space"
    for g, _ in drawn:
        order.append(names[g.id])
        if g.code_point is not None:
            cmap[g.code_point] = names[g.id]

    # Then their outlines and widths.
    tt_glyphs: dict[str, TTGlyph] = {".notdef": _notdef_glyph(guides.ascender)}
    widths = {".notdef": NOTDEF_WIDTH}
    if "space" in order:
        tt_glyphs["space"] = TTGlyphPen(None).glyph()
        widths["space"] = SPACE_WIDTH
    for g, glyph in drawn:
        tt_glyphs[names[g.id]] = _tt_glyph(nonzero_path(glyphs, g))
        widths[names[g.id]] = glyph.advance_width

    builder = FontBuilder(EM, isTTF=True)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap(cmap)
    builder.setupGlyf(tt_glyphs)
    glyf = builder.font["glyf"]
    bounds = {}
    for name in order:
        tt_glyph = glyf[name]
        tt_glyph.recalcBounds(glyf)
        bounds[name] = (tt_glyph.xMin, tt_glyph.yMin, tt_glyph.xMax, tt_glyph.yMax) if tt_glyph.numberOfContours else None
    # The left side bearing is measured from the exported glyph itself, after its curves were made quadratic.
    builder.setupHorizontalMetrics({name: (widths[name], box[0] if box else 0) for name, box in bounds.items()})
    inked = [box for box in bounds.values() if box is not None]
    top = max([guides.ascender] + [box[3] for box in inked])
    bottom = min([guides.descender] + [box[1] for box in inked])
    # Lines are spaced by the guide lines, and Windows only cuts off what's past the tallest and lowest glyphs.
    builder.setupHorizontalHeader(ascent=guides.ascender, descent=guides.descender, lineGap=0)
    if script.direction is WritingDirection.TOP_TO_BOTTOM:
        # Top to bottom text steps down by the guide lines' height, and each glyph starts at the ascender.
        height = guides.ascender - guides.descender
        builder.setupVerticalMetrics({name: (height, guides.ascender - box[3] if box else 0) for name, box in bounds.items()})
        builder.setupVerticalHeader(ascent=EM // 2, descent=-(EM // 2), lineGap=0)
    builder.setupNameTable({
        "familyName": family,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{version};{ps_name}",
        "fullName": f"{family} Regular",
        "version": f"Version {version}",
        "psName": ps_name,
        "description": f"Made with Wordweaver from the Script {script.name}.",
    }, mac=False)
    builder.setupOS2(
        version=4, usWeightClass=400, usWidthClass=5, fsSelection=_REGULAR | _USE_TYPO_METRICS, fsType=0,
        sTypoAscender=guides.ascender, sTypoDescender=guides.descender, sTypoLineGap=0,
        usWinAscent=max(0, top), usWinDescent=max(0, -bottom),
        sxHeight=guides.x_height, sCapHeight=guides.cap_height,
        usDefaultChar=0, usBreakChar=SPACE, usMaxContext=0,
        yStrikeoutPosition=guides.x_height // 2, yStrikeoutSize=EM // 20)
    os2 = builder.font["OS/2"]
    os2.updateFirstAndLastCharIndex(builder.font)
    if hasattr(os2, "recalcCodePageRanges"):
        os2.recalcCodePageRanges(builder.font)
    builder.setupPost(underlinePosition=max(guides.descender // 2, -EM), underlineThickness=EM // 20)
    builder.updateHead(fontRevision=script.export_font_version.major + script.export_font_version.minor / 1000)

    out = BytesIO()
    builder.save(out)
    file_name = f"{ps_name}.ttf"
    return ExportedFont(out.getvalue(), family, version, file_name, {g.id: names[g.id] for g, _ in drawn}, left_out,
                        install_instructions(script, family, version, file_name, [g for g, _ in drawn]))

def nonzero_path(glyphs: Glyphs, grapheme: Grapheme, transform: Transform | None = None) -> pathops.Path:
    """A Grapheme's Glyph as a path that fills the same with the nonzero rule as the Glyph does with the even-odd one.

    A composed Glyph (without a hand-drawn one) is its Components' paths joined, each cleaned up on its own, so where
    they overlap is filled. Nested Components are followed down, and the transforms are put together before rounding.
    """
    glyph = glyphs.get(grapheme)
    if glyph is None:
        return pathops.Path()
    if glyph.is_composed:
        joined = pathops.Path(fillType=pathops.FillType.WINDING)
        for part in glyphs.composition(grapheme).parts:
            placed = part.transform if transform is None else part.transform.then(transform)
            joined.addPath(nonzero_path(glyphs, part.grapheme, placed))
        return pathops.simplify(joined, clockwise=True)
    outline = glyph.outline if transform is None else transform.outline(glyph.outline)
    return even_odd_to_nonzero(outline)

def even_odd_to_nonzero(outline: Outline) -> pathops.Path:
    """Remove an outline's overlaps, so it fills the same with the nonzero rule. Outsides run clockwise and holes counterclockwise."""
    path = pathops.Path(fillType=pathops.FillType.EVEN_ODD)
    _draw(outline, path.getPen())
    return pathops.simplify(path, clockwise=True)

def _draw(outline: Outline, pen):
    for contour in outline.contours:
        segments = contour.segments()
        pen.moveTo((segments[0].start.x, segments[0].start.y))
        for segment in segments:
            end = (segment.end.x, segment.end.y)
            controls = [(c.x, c.y) for c in segment.controls]
            if segment.kind is SegmentKind.LINE:
                pen.lineTo(end)
            elif segment.kind is SegmentKind.QUADRATIC:
                pen.qCurveTo(*controls, end)
            else:
                pen.curveTo(*controls, end)
        pen.closePath()

def _tt_glyph(path: pathops.Path) -> TTGlyph:
    # Cubic curves become quadratic ones, and the points are rounded to whole units.
    pen = TTGlyphPen(None)
    path.draw(Cu2QuPen(pen, MAX_CURVE_ERROR, reverse_direction=False, all_quadratic=True))
    return pen.glyph()

def _notdef_glyph(ascender: int) -> TTGlyph:
    # The usual box with a box-shaped hole: clockwise outside, counterclockwise inside.
    pen = TTGlyphPen(None)
    inset = EM // 20
    left, right = inset, NOTDEF_WIDTH - inset
    top, bottom = max(ascender, 2 * inset + 1), 0
    outside = [(left, bottom), (left, top), (right, top), (right, bottom)]
    inside = [(left + inset, bottom + inset), (right - inset, bottom + inset), (right - inset, top - inset), (left + inset, top - inset)]
    for points in (outside, inside):
        pen.moveTo(points[0])
        for point in points[1:]:
            pen.lineTo(point)
        pen.closePath()
    return pen.glyph()

def glyph_name(grapheme: Grapheme) -> str:
    """A glyph name for a Grapheme: its name in plain letters, digits and underscores, like "latin_small_letter_a".

    A name with nothing left after that, like one in another script, is named after its code point, like "uniE000".
    So is a name that apps would read as some other character, like "sun" (☼) or "one" (1) for a Logogram: apps that copy
    text out of a PDF go by glyph names (the Adobe Glyph List), so it gets its code point in front, like "uniE000.sun".
    """
    plain = unicodedata.normalize("NFKD", grapheme.name).encode("ascii", "ignore").decode()
    name = re.sub(r"[^A-Za-z0-9]+", "_", plain).strip("_")[:MAX_GLYPH_NAME_LENGTH]
    code_name = _code_point_name(grapheme)
    if not name or name[0].isdigit():
        return code_name
    read_as = toUnicode(name)
    if read_as and read_as != grapheme.text and code_name != name:
        return f"{code_name}.{name}"[:MAX_GLYPH_NAME_LENGTH]
    return name

def _code_point_name(grapheme: Grapheme) -> str:
    # The glyph name that stands for the Grapheme's code point, like "uniE000".
    if grapheme.code_point is None:
        return f"grapheme{grapheme.id}"
    return f"uni{grapheme.code_point:04X}" if grapheme.code_point <= 0xFFFF else f"u{grapheme.code_point:05X}"

def glyph_names(graphemes: Iterable[Grapheme]) -> dict[int, str]:
    """A different glyph name for each Grapheme, by its ID. Names that would be the same get .2, .3 and so on."""
    taken = {".notdef", "space"}
    names = {}
    for grapheme in graphemes:
        base = glyph_name(grapheme)
        name, count = base, 1
        while name in taken:
            count += 1
            name = f"{base[:MAX_GLYPH_NAME_LENGTH - len(str(count)) - 1]}.{count}"
        taken.add(name)
        names[grapheme.id] = name
    return names

def postscript_name(family: str, script: Script) -> str:
    """The font's PostScript name, like "MyScript-Regular": the family in plain letters and digits, with no spaces."""
    plain = unicodedata.normalize("NFKD", family).encode("ascii", "ignore").decode()
    name = re.sub(r"[^A-Za-z0-9]+", "", plain) or f"WordweaverScript{script.id}"
    return f"{name[:MAX_GLYPH_NAME_LENGTH - len('-Regular')]}-Regular"

def install_instructions(script: Script, family: str, version: str, file_name: str, graphemes: list[Grapheme]) -> str:
    """Short instructions for installing and using the font, to go next to it."""
    lines = [
        f"{family} {version}",
        f"The font for the Script {script.name}, exported from Wordweaver.",
        "",
        "To install it:",
        f"- Windows: right-click {file_name} and click Install.",
        f"- macOS: double-click {file_name}, then click Install in Font Book.",
        f"- Linux: copy {file_name} into ~/.local/share/fonts, then run fc-cache -f.",
        "",
        f"Then pick \"{family}\" as the font in any app.",
    ]
    private = [g.code_point for g in graphemes if g.code_point is not None and g.is_private_use]
    if private:
        where = (f"code point {code_point_notation(private[0])}" if len(private) == 1
                 else f"code points {code_point_notation(min(private))} to {code_point_notation(max(private))}")
        lines.append(f"Its own symbols are on Private Use Area {where}, so they only show in this font.")
    if script.direction is WritingDirection.RIGHT_TO_LEFT:
        lines.append("The Script is written right to left. Private Use Area characters run left to right unless you set the text "
                     "direction to right to left in your app.")
    elif script.direction is WritingDirection.TOP_TO_BOTTOM:
        lines.append("The Script is written top to bottom. The font has vertical spacing, so use your app's vertical text layout.")
    lines += ["",
              "To update it, uninstall the old version first. A Grapheme keeps its code point in every export, "
              "so text you've already typed keeps working with the newer font."]
    return "\n".join(lines) + "\n"

__all__ = ["ExportedFont", "MAX_CURVE_ERROR", "SPACE_WIDTH", "even_odd_to_nonzero", "export_font", "glyph_name", "glyph_names",
           "install_instructions", "nonzero_path", "postscript_name"]
