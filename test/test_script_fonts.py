# test/test_script_fonts.py
#
# A Script's Glyphs loaded into Qt as a font (#135's export), for widgets that can only show text (#133).

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))
sys.path.append(str(Path(__file__).resolve().parent))

from PyQt6.QtCore import QEvent
from PyQt6.QtGui import QFont, QFontDatabase, QRawFont
from PyQt6.QtWidgets import QApplication

from glyphs import Contour, Outline, Point
from lexicon import Form
from main import App
from script_fonts import ScriptFonts, script_fonts
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

def box(left: int, right: int) -> Outline:
    return Outline((Contour((Point(left, 0), Point(left, 700), Point(right, 700), Point(right, 0))),))

def supports(family: str, code_point: int) -> bool:
    raw = QRawFont.fromFont(QFont(family))
    return raw.isValid() and raw.familyName() == family and raw.supportsCharacter(code_point)

class TestScriptFonts(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Tengwar")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.letter_a = self.script.add_grapheme("a")
        self.fonts = ScriptFonts()

    def test_no_glyphs_no_font(self):
        self.assertIsNone(self.fonts.family(self.project.glyphs, self.script))
        font = QFont("Serif")
        self.assertIs(self.fonts.with_glyphs(font, self.project.glyphs, self.script), font)
        self.assertIs(self.fonts.with_glyphs(font, None, self.script), font)

    def test_drawn_graphemes_are_in_the_font(self):
        self.project.glyphs.set_outline(self.tinco, box(100, 600))
        family = self.fonts.family(self.project.glyphs, self.script)
        assert family is not None
        self.assertIn(family, QFontDatabase.families())
        self.assertTrue(supports(family, self.tinco.code_point))  # pyright: ignore[reportArgumentType]  It has one.
        # Undrawn Graphemes aren't in it, so they fall back to the Script's font.
        self.assertFalse(supports(family, ord("a")))
        font = self.fonts.with_glyphs(QFont("Serif"), self.project.glyphs, self.script)
        self.assertEqual(font.families()[:2], [family, "Serif"])

    def test_cached_until_the_glyphs_change(self):
        self.project.glyphs.set_outline(self.tinco, box(100, 600))
        family = self.fonts.family(self.project.glyphs, self.script)
        self.assertEqual(self.fonts.family(self.project.glyphs, self.script), family)
        self.assertEqual(self.fonts._builds, 1)
        # A change makes a new font under a new family, and the old one goes.
        self.project.glyphs.set_advance_width(self.tinco, 700)
        changed = self.fonts.family(self.project.glyphs, self.script)
        self.assertNotEqual(changed, family)
        self.assertNotIn(family, QFontDatabase.families())
        # Removing the last Glyph removes the font.
        self.project.glyphs.remove(self.tinco)
        self.assertIsNone(self.fonts.family(self.project.glyphs, self.script))
        self.assertNotIn(changed, QFontDatabase.families())

class TestTextOnlyWidgets(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.add("t")
        self.script = self.project.scripts.add("Tengwar")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.stem = self.script.add_grapheme(name="stem")
        self.project.glyphs.set_outline(self.tinco, box(100, 600))
        self.orthography = self.language.orthographies.add("Tengwar mode", self.script)
        self.orthography.add_rule("t", [self.tinco])
        self.language.lexicon.add(Form(["t"]), ["this"])
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def test_read_back_and_separator_boxes_use_the_glyph_font(self):
        family = script_fonts.family(self.project.glyphs, self.script)
        self.window.nav_buttons["orthographies"].click()
        page = self.window.orthography_page
        self.assertEqual(page.read_card.text_input.font().families()[0], family)
        # Typing a drawn Grapheme in the box shows its Glyph: a solid block, which text never draws.
        from test_ui_script_text import has_block
        box_input = page.read_card.text_input
        box_input.setText(self.tinco.text * 3)  # pyright: ignore[reportOptionalOperand]  It has a code point.
        box_input.resize(300, 60)
        self.assertTrue(has_block(box_input.grab().toImage(), theme.color("text"), size=4))
        self.assertEqual(page.conventions_card.separator_input.font().families()[0], family)

    def test_pickers_use_the_glyph_font(self):
        family = script_fonts.family(self.project.glyphs, self.script)
        self.window.nav_buttons["scripts"].click()
        page = self.window.scripts_page
        # The Components card's picker shows a drawn Grapheme as its character, drawn by the font.
        page.script_card.table.selectRow(1)
        picker = page.components_card.part_picker
        self.assertEqual(picker.font().families()[0], family)
        self.assertEqual(picker.itemText(picker.findData(self.tinco.id)), f"{self.tinco.text}  tinco")
        # So does the Keyboard Layout's Grapheme picker.
        keyboard = page.keyboard_card
        keyboard.key_caps["AD01"].click()
        self.assertEqual(keyboard.grapheme_picker.font().families()[0], family)

if __name__ == "__main__":
    unittest.main()
