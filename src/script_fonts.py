# script_fonts.py
#
# Each Script's drawn Glyphs, loaded into Qt as a font while the app runs, so widgets that can only show text
# (line edits, combo boxes) show drawn Graphemes from their Glyphs too. Views that can draw use script_text.py instead.
#
# The font is the same one Export Font makes (font_export.py), renamed to a family only this app uses, so an older
# version the user installed can't stand in for it. It's built the first time it's asked for after the Glyphs change,
# and cached by what's in them, so asking again costs a few lookups.

from io import BytesIO

from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import QWidget

from glyphs import Glyphs
from writing import Script

class ScriptFonts:
    """The in-process fonts of the Scripts with Glyphs, one for each Script, rebuilt when its Glyphs change."""

    def __init__(self):
        # Script ID -> (what the font was built from, Qt's font ID, family).
        self._loaded: dict[int, tuple[tuple, int, str]] = {}
        self._builds = 0

    def family(self, glyphs: Glyphs, script: Script) -> str | None:
        """The family of the Script's in-process font, or None if none of its Graphemes is drawn."""
        key = _contents(glyphs, script)
        loaded = self._loaded.get(script.id)
        if loaded is not None and loaded[0] == key:
            return loaded[2]
        if loaded is not None:
            QFontDatabase.removeApplicationFont(loaded[1])
            del self._loaded[script.id]
        if not key[1]:
            return None
        from font_export import export_font
        self._builds += 1
        family = f"Wordweaver Script {script.id}.{self._builds}"
        font_id = QFontDatabase.addApplicationFontFromData(_renamed(export_font(glyphs, script).data, family))
        if font_id < 0:
            return None
        self._loaded[script.id] = (key, font_id, family)
        return family

    def with_glyphs(self, font: QFont, glyphs: Glyphs | None, script: Script) -> QFont:
        """A copy of `font` that shows the Script's drawn Graphemes from their Glyphs and everything else as before."""
        family = self.family(glyphs, script) if glyphs is not None else None
        if family is None:
            return font
        font = QFont(font)
        font.setFamilies([family, *font.families()])
        return font

def set_text_font(widget: QWidget, font: QFont):
    """Show a text-only widget in `font`, such as one from ScriptFonts.with_glyphs.

    The app's stylesheet sets a font family on every widget, which wins over setFont once the widget is polished,
    so the families go in the widget's own stylesheet too.
    """
    widget.setFont(font)
    families = ", ".join(f'"{family}"' for family in font.families() if '"' not in family)
    widget.setStyleSheet(f"font-family: {families};" if families else "")

def _contents(glyphs: Glyphs, script: Script) -> tuple:
    # Everything the font is built from. Outlines are immutable values, so they compare by shape.
    drawn = []
    for grapheme in script:
        glyph = glyphs.get(grapheme)
        if glyph is not None:
            drawn.append((grapheme.code_point, glyph.outline, glyph.advance_width))
    return (script.guide_lines, tuple(drawn), script.direction)

def _renamed(data: bytes, family: str) -> bytes:
    # The exported font with its family and PostScript names swapped for ones only this app uses.
    from fontTools.ttLib import TTFont
    font = TTFont(BytesIO(data))
    names = font["name"]
    postscript = family.replace(" ", "").replace(".", "-")
    for name_id, value in ((1, family), (3, postscript), (4, f"{family} Regular"), (6, f"{postscript}-Regular")):
        names.setName(value, name_id, 3, 1, 0x409)  # pyright: ignore[reportAttributeAccessIssue]  fontTools' table classes are dynamic.
    out = BytesIO()
    font.save(out)
    return out.getvalue()

# One for the whole app, since Qt's application fonts are too.
script_fonts = ScriptFonts()

__all__ = ["ScriptFonts", "script_fonts", "set_text_font"]
