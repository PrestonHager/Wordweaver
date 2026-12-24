# test/test_script_text.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QModelIndex, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter
from PyQt6.QtWidgets import QApplication, QListWidget, QListWidgetItem, QStyleOptionViewItem

from glyphs import Contour, Outline, Point
from guide_lines import GuideLines
from script_text import (DrawnGlyph, GlyphPiece, ScriptWriter, TextLayout, TextPiece, WrittenLabel, WrittenText, WrittenTextDelegate,
                         glyph_scale, has_glyphs, plain_text, set_written)
from theme import theme
from wordweaver_project import Project
from writing import ComponentPlacement, WritingDirection

app = QApplication.instance() or QApplication([])

def box(left: int, bottom: int, right: int, top: int) -> Outline:
    return Outline((Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom))),))

# A Glyph that fills its whole em square, so painting it leaves solid ink to look for.
FULL = box(0, -200, 1000, 800)

def render(paint, width: int = 200, height: int = 60) -> QImage:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("#00000000"))
    painter = QPainter(image)
    paint(painter)
    painter.end()
    return image

def inked(image: QImage, color: str | None = None) -> set[tuple[int, int]]:
    """The pixels that were painted, or that were painted in `color`."""
    found = set()
    for y in range(image.height()):
        for x in range(image.width()):
            pixel = image.pixelColor(x, y)
            if pixel.alpha() == 255 and (color is None or pixel.name() == QColor(color).name()):
                found.add((x, y))
    return found

class TestScriptWriter(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Tengwar")
        self.drawn = self.script.add_grapheme(None, "tinco")
        self.typed = self.script.add_grapheme("a")
        self.project.glyphs.set_outline(self.drawn, FULL)
        self.writer = ScriptWriter(self.project.glyphs)

    def test_drawn_graphemes_become_glyphs_and_the_rest_stays_text(self):
        text = self.script.text([self.drawn, self.typed, self.typed, self.drawn]) + "?"
        written = self.writer.write(text, self.script)
        self.assertEqual(written.text, text)
        self.assertEqual(written.runs, (DrawnGlyph(FULL, 1000), "aa", DrawnGlyph(FULL, 1000), "?"))
        self.assertTrue(written.has_glyphs)
        self.assertEqual(str(written), text)

    def test_without_glyphs_everything_is_text(self):
        text = self.script.text([self.drawn, self.typed])
        written = ScriptWriter(None).write(text, self.script)
        self.assertEqual(written.runs, (text,))
        self.assertFalse(written.has_glyphs)

    def test_a_character_from_another_script_is_text(self):
        other = self.project.scripts.add("Other")
        stranger = other.add_grapheme(None, "stranger")
        self.project.glyphs.set_outline(stranger, FULL)
        written = self.writer.write(other.text([stranger]), self.script)
        self.assertFalse(written.has_glyphs)

    def test_it_carries_the_script_direction_font_and_guide_lines(self):
        self.script.direction = WritingDirection.RIGHT_TO_LEFT
        self.script.font = "Noto Sans"
        self.script.guide_lines = GuideLines(ascender=900, descender=-300, cap_height=700, x_height=500)
        written = self.writer.write("a", self.script)
        self.assertEqual((written.direction, written.font, written.top, written.bottom), (WritingDirection.RIGHT_TO_LEFT, "Noto Sans", 900, -300))

    def test_composed_graphemes_show_once_every_component_is_drawn(self):
        left, right = self.script.add_grapheme(None, "left"), self.script.add_grapheme(None, "right")
        both = self.script.add_grapheme(None, "both")
        self.script.add_component(both, left, placement=ComponentPlacement.LEFT)
        self.script.add_component(both, right, placement=ComponentPlacement.RIGHT)
        self.project.glyphs.set_outline(left, box(0, 0, 500, 500))
        text = self.script.text([both])
        # One Component isn't drawn yet, so it's still text.
        self.assertFalse(ScriptWriter(self.project.glyphs).write(text, self.script).has_glyphs)
        self.project.glyphs.set_outline(right, box(0, 0, 500, 500))
        written = ScriptWriter(self.project.glyphs).write(text, self.script)
        self.assertEqual(written.runs, (DrawnGlyph(self.project.glyphs.outline(both), 1000),))  # pyright: ignore[reportArgumentType]  It's drawn now.

    def test_a_new_writer_sees_edited_glyphs(self):
        text = self.script.text([self.drawn])
        self.assertEqual(self.writer.write(text, self.script).runs, (DrawnGlyph(FULL, 1000),))
        small = box(0, 0, 100, 100)
        self.project.glyphs.set_outline(self.drawn, small)
        self.project.glyphs.set_advance_width(self.drawn, 400)
        self.assertEqual(ScriptWriter(self.project.glyphs).write(text, self.script).runs, (DrawnGlyph(small, 400),))

    def test_graphemes_leave_out_removed_ones(self):
        written = self.writer.graphemes([self.typed, None, self.drawn], self.script)
        self.assertEqual(written.runs, ("a", DrawnGlyph(FULL, 1000)))

    def test_parts(self):
        written = self.writer.write(self.script.text([self.drawn]), self.script)
        parts = ("/ta/  ⟨", written, "⟩")
        self.assertEqual(plain_text(parts), f"/ta/  ⟨{written.text}⟩")
        self.assertTrue(has_glyphs(parts))
        self.assertFalse(has_glyphs(("plain", self.writer.write("a", self.script))))

class TestTextLayout(unittest.TestCase):
    def setUp(self):
        self.font = QFont()
        self.font.setPixelSize(20)
        self.glyph = DrawnGlyph(FULL, 1000)
        self.narrow = DrawnGlyph(box(0, 0, 500, 500), 500)

    def written(self, runs, direction=WritingDirection.LEFT_TO_RIGHT) -> WrittenText:
        return WrittenText("", tuple(runs), direction, "", 800, -200)

    def test_glyphs_are_as_big_as_the_font(self):
        self.assertAlmostEqual(glyph_scale(self.font), 20 / 1000)
        layout = TextLayout(("ab", self.written([self.glyph, self.narrow])), self.font)
        text, wide, narrow = layout.lines[0].pieces
        assert isinstance(text, TextPiece) and isinstance(wide, GlyphPiece) and isinstance(narrow, GlyphPiece)
        # Each Glyph starts where the one before it advanced to.
        self.assertAlmostEqual(wide.x, text.width)
        self.assertAlmostEqual(wide.width, 20)
        self.assertAlmostEqual(narrow.x, text.width + 20)
        self.assertAlmostEqual(layout.width, text.width + 30)

    def test_right_to_left_written_text_is_flipped(self):
        layout = TextLayout((self.written([self.glyph, self.narrow], WritingDirection.RIGHT_TO_LEFT),), self.font)
        first, second = layout.lines[0].pieces
        # The narrow Glyph is read second, so it's on the left.
        assert isinstance(first, GlyphPiece) and isinstance(second, GlyphPiece)
        self.assertEqual((first.outline, second.outline), (self.narrow.outline, self.glyph.outline))
        self.assertLess(first.x, second.x)

    def test_right_to_left_text_runs_read_right_to_left(self):
        layout = TextLayout((self.written(["ab", self.glyph], WritingDirection.RIGHT_TO_LEFT),), self.font)
        glyph, text = layout.lines[0].pieces
        assert isinstance(glyph, GlyphPiece) and isinstance(text, TextPiece)
        # Even letters Unicode reads left to right go right to left in a right to left Script.
        self.assertEqual(text.text, "‮ab‬")

    def test_top_to_bottom_goes_across_on_one_line(self):
        layout = TextLayout((self.written([self.glyph, self.glyph], WritingDirection.TOP_TO_BOTTOM),), self.font)
        self.assertEqual(len(layout.lines), 1)
        self.assertAlmostEqual(layout.width, 40)

    def test_line_breaks_start_new_lines(self):
        layout = TextLayout(("1. ", self.written([self.glyph]), "\n    ‘cat’"), self.font)
        self.assertEqual(len(layout.lines), 2)
        self.assertGreater(layout.height, layout.lines[0].height)

    def test_wraps_between_words(self):
        word = self.written([self.glyph, self.glyph, " ", self.glyph, self.glyph])
        self.assertEqual(len(TextLayout((word,), self.font).lines), 1)
        lines = TextLayout((word,), self.font, 50).lines
        # Each word is 40 pixels wide, so the second one goes on its own line, and a word isn't split.
        self.assertEqual([len([p for p in line.pieces if isinstance(p, GlyphPiece)]) for line in lines], [2, 2])
        # A word wider than the line still goes on one line.
        self.assertEqual(len(TextLayout((word,), self.font, 10).lines), 2)

    def test_right_to_left_words_wrap_in_reading_order(self):
        first, second = DrawnGlyph(box(0, 0, 100, 100), 1000), DrawnGlyph(box(0, 0, 200, 200), 1000)
        word = self.written([first, " ", second], WritingDirection.RIGHT_TO_LEFT)
        lines = TextLayout((word,), self.font).lines
        glyphs = [p for p in lines[0].pieces if isinstance(p, GlyphPiece)]
        # On one line, the first word read is on the right.
        self.assertEqual([g.outline for g in sorted(glyphs, key=lambda g: g.x)], [second.outline, first.outline])
        # Wrapped, the first word read is on the first line.
        lines = TextLayout((word,), self.font, 25).lines
        self.assertEqual([[p.outline for p in line.pieces if isinstance(p, GlyphPiece)] for line in lines], [[first.outline], [second.outline]])

    def test_tall_guide_lines_make_the_line_taller(self):
        plain = TextLayout(("a",), self.font).height
        tall = WrittenText("", (self.glyph,), WritingDirection.LEFT_TO_RIGHT, "", 3000, -200)
        self.assertGreater(TextLayout((tall,), self.font).height, plain)

    def test_paints_glyphs_in_the_color(self):
        layout = TextLayout((self.written([self.glyph]),), self.font)
        image = render(lambda painter: layout.paint(painter, QRectF(0, 0, 200, 60), QColor("#ff0000")))
        red = inked(image, "#ff0000")
        # The Glyph fills its em square: 20 pixels across, from the left edge.
        self.assertIn((10, 10), red)
        self.assertNotIn((30, 10), red)

    def test_paints_right_aligned(self):
        layout = TextLayout((self.written([self.glyph]),), self.font)
        image = render(lambda painter: layout.paint(painter, QRectF(0, 0, 200, 60), QColor("#ff0000"), Qt.AlignmentFlag.AlignRight))
        red = inked(image, "#ff0000")
        self.assertIn((190, 10), red)
        self.assertNotIn((10, 10), red)

class TestWrittenWidgets(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.written = WrittenText("", (DrawnGlyph(FULL, 1000),), WritingDirection.LEFT_TO_RIGHT, "", 800, -200)

    def tearDown(self):
        theme.mode = "light"
        theme.apply(app)

    def test_items_keep_their_plain_text(self):
        item = QListWidgetItem()
        set_written(item, ("⟨", self.written, "⟩"))
        self.assertEqual(item.text(), "⟨⟩")
        self.assertIsNotNone(item.data(Qt.ItemDataRole.UserRole + 32))
        # Without a Glyph, nothing is kept, so the item is drawn like any other.
        set_written(item, ("⟨a⟩",))
        self.assertIsNone(item.data(Qt.ItemDataRole.UserRole + 32))

    def paint_item(self, selected: bool, selected_color: str | None = None) -> QImage:
        view = QListWidget()
        view.resize(240, 80)
        item = QListWidgetItem(view)
        set_written(item, (self.written,))
        delegate = WrittenTextDelegate(view, selected_color)
        option = QStyleOptionViewItem()
        option.initFrom(view)
        option.rect = QRect(0, 0, 200, 40)
        option.widget = view
        if selected:
            option.state |= option.state.State_Selected
        index = view.indexFromItem(item)
        self.assertIsInstance(index, QModelIndex)
        return render(lambda painter: delegate.paint(painter, option, index), 200, 40)

    def test_delegate_draws_glyphs_in_the_text_color(self):
        self.assertTrue(inked(self.paint_item(False), theme.color("text")))
        theme.mode = "dark"
        theme.apply(app)
        self.assertTrue(inked(self.paint_item(False), theme.color("text")))

    def test_delegate_draws_picked_items_in_the_selection_color(self):
        self.assertTrue(inked(self.paint_item(True), theme.color("accent_text")))
        self.assertTrue(inked(self.paint_item(True, "text"), theme.color("text")))
        self.assertFalse(inked(self.paint_item(True, "text"), theme.color("accent_text")))

    def test_delegate_makes_room_for_glyphs(self):
        view = QListWidget()
        delegate = WrittenTextDelegate(view)
        item = QListWidgetItem(view)
        wide = WrittenText("", (DrawnGlyph(FULL, 5000),), WritingDirection.LEFT_TO_RIGHT, "", 800, -200)
        set_written(item, (wide,))
        option = QStyleOptionViewItem()
        option.initFrom(view)
        hint = delegate.sizeHint(option, view.indexFromItem(item))
        self.assertGreaterEqual(hint.width(), TextLayout((wide,), view.font()).width)

    def test_label_draws_glyphs_and_falls_back_to_text(self):
        written_label = WrittenLabel()
        written_label.set_written(("⟨", self.written, "⟩"))
        self.assertEqual(written_label.text(), "⟨⟩")
        self.assertIsNotNone(written_label.parts)
        written_label.resize(written_label.sizeHint())
        self.assertTrue(inked(written_label.grab().toImage(), theme.color("text")))
        # Plain text replaces the written text.
        written_label.setText("plain")
        self.assertIsNone(written_label.parts)

if __name__ == "__main__":
    unittest.main()
