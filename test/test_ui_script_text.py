# test/test_ui_script_text.py
#
# Graphemes with a Glyph are drawn from it everywhere a Script's text is shown (#133).

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent, QModelIndex, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QAbstractItemView, QApplication, QStyle, QStyleOptionViewItem

from glyphs import Contour, Outline, Point
from lexicon import AffixType, Form, MorphemeRole
from main import App
from script_text import WRITTEN_ROLE, DrawnGlyph, WrittenText
from texts import WordToken
from theme import theme
from wordweaver_project import Project
from writing import ComponentPlacement, WritingDirection

app = QApplication.instance() or QApplication([])

def box(left: int, bottom: int, right: int, top: int) -> Outline:
    return Outline((Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom))),))

# Glyphs that fill their whole em square, so painting one leaves a solid block that text never would.
TINCO = box(0, -200, 1000, 800)
PARMA = box(100, -200, 900, 800)

def written_parts(index: QModelIndex) -> tuple:
    return index.data(WRITTEN_ROLE) or ()

def glyphs_in(parts) -> list[DrawnGlyph]:
    return [run for part in parts if isinstance(part, WrittenText) for run in part.runs if isinstance(run, DrawnGlyph)]

def paint_index(view: QAbstractItemView, index: QModelIndex, selected: bool = False) -> QImage:
    """Paint one item with its view's delegate, the way the view would."""
    rect = view.visualRect(index)
    option = QStyleOptionViewItem()
    option.initFrom(view)
    option.rect = rect.translated(-rect.topLeft())
    option.widget = view
    if selected:
        option.state |= QStyle.StateFlag.State_Selected
    image = QImage(max(rect.width(), 1), max(rect.height(), 1), QImage.Format.Format_ARGB32)
    image.fill(QColor("#00000000"))
    painter = QPainter(image)
    delegate = view.itemDelegateForIndex(index)
    assert delegate is not None
    delegate.paint(painter, option, index)
    painter.end()
    return image

def has_block(image: QImage, color: str, size: int = 6) -> bool:
    """Whether there's a solid square of `color`, `size` pixels across: a drawn Glyph, since text strokes are thinner."""
    wanted = QColor(color).name()
    solid = [[image.pixelColor(x, y).alpha() == 255 and image.pixelColor(x, y).name() == wanted for x in range(image.width())]
             for y in range(image.height())]
    for y in range(image.height() - size + 1):
        for x in range(image.width() - size + 1):
            if all(solid[y + dy][x + dx] for dy in range(size) for dx in range(size)):
                return True
    return False

class TestGlyphsWhereTheScriptIsUsed(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("t", "a", "p", "i"):
            self.language.inventory.add(symbol)
        # Tengwar draws /t/ and /p/, and writes /a/ with a plain letter, so spellings mix Glyphs and text.
        self.script = self.project.scripts.add("Tengwar")
        self.tinco = self.script.add_grapheme(None, "tinco")
        self.parma = self.script.add_grapheme(None, "parma")
        self.letter_a = self.script.add_grapheme("a")
        self.letter_i = self.script.add_grapheme("i")
        self.project.glyphs.set_outline(self.tinco, TINCO)
        self.project.glyphs.set_outline(self.parma, PARMA)
        self.orthography = self.language.orthographies.add("Tengwar mode", self.script)
        for phonemes, grapheme in (("t", self.tinco), ("p", self.parma), ("a", self.letter_a), ("i", self.letter_i)):
            self.orthography.add_rule(phonemes, [grapheme])
        self.lexicon = self.language.lexicon
        self.drawn_entry = self.lexicon.add(Form(["t", "a"]), ["this"])
        self.plain_entry = self.lexicon.add(Form(["a", "i"]), ["plain"])
        # The window is opened once each test has set up its Project.
        self._window: App | None = None

    @property
    def window(self) -> App:
        if self._window is None:
            self._window = App(self.project)
        return self._window

    def tearDown(self):
        if self._window is not None:
            self._window.project = None
            self._window.deleteLater()
        theme.mode = "light"
        theme.apply(app)
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def tengwar(self, *graphemes) -> str:
        return self.script.text(list(graphemes))

    def lexicon_index(self, entry) -> QModelIndex:
        view = self.window.lexicon_page.lexicon_list
        for row in range(view.count()):
            item = view.item(row)
            assert item is not None
            if item.data(Qt.ItemDataRole.UserRole) == entry.id:
                return view.indexFromItem(item)
        self.fail(f"{entry} isn't in the Lexicon")

    def show(self, page: str):
        self.window.resize(1200, 900)
        self.window.show()
        self.window.nav_buttons[page].click()
        app.processEvents()

    # The Lexicon.

    def test_lexicon_draws_spellings_with_glyphs(self):
        self.show("lexicon")
        view = self.window.lexicon_page.lexicon_list
        index = self.lexicon_index(self.drawn_entry)
        # The item's text is still the plain string, with the drawn Grapheme's code point.
        self.assertTrue(index.data().startswith(f"/ta/  ⟨{self.tengwar(self.tinco, self.letter_a)}⟩"))
        self.assertEqual(glyphs_in(written_parts(index)), [DrawnGlyph(TINCO, 1000)])
        self.assertTrue(has_block(paint_index(view, index), theme.color("text")))
        # A spelling without any Glyphs is shown just like before.
        plain = self.lexicon_index(self.plain_entry)
        self.assertEqual(written_parts(plain), ())
        self.assertIn("⟨ai⟩", plain.data())

    def test_lexicon_follows_the_theme_and_selection(self):
        self.show("lexicon")
        view = self.window.lexicon_page.lexicon_list
        # Picked Entries keep the text color on their soft accent background.
        self.assertTrue(has_block(paint_index(view, self.lexicon_index(self.drawn_entry), selected=True), theme.color("text")))
        theme.mode = "dark"
        theme.apply(app)
        app.processEvents()
        self.assertTrue(has_block(paint_index(view, self.lexicon_index(self.drawn_entry)), theme.color("text")))

    def test_editing_a_glyph_updates_the_lexicon(self):
        self.show("lexicon")
        self.project.glyphs.set_outline(self.tinco, PARMA)
        # The Scripts page says so after every Glyph edit.
        self.window.scripts_page.changed.emit()
        self.assertEqual(glyphs_in(written_parts(self.lexicon_index(self.drawn_entry))), [DrawnGlyph(PARMA, 1000)])

    def test_composed_graphemes_show_their_composed_glyph(self):
        syllable = self.script.add_grapheme(None, "ta")
        self.script.add_component(syllable, self.tinco, placement=ComponentPlacement.LEFT)
        self.script.add_component(syllable, self.parma, placement=ComponentPlacement.RIGHT)
        self.orthography.add_rule(["t", "a"], [syllable])
        self.show("lexicon")
        composed = self.project.glyphs.outline(syllable)
        assert composed is not None
        self.assertEqual(glyphs_in(written_parts(self.lexicon_index(self.drawn_entry))), [DrawnGlyph(composed, 1000)])

    def test_paradigm_tables_spell_their_cells(self):
        grammar = self.language.grammar
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        grammar.add_value(number, "singular", "SG")
        plural = grammar.add_value(number, "plural", "PL")
        suffix = self.lexicon.add("p", ["PL"])
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [plural], suffix)
        grammar.set_part_of_speech(self.drawn_entry, noun)
        # Cells are only checked against the Phonotactics once there's a Syllable Structure (#20), and /tap/ breaks this one.
        self.language.phonotactics.add_syllable_structure("CV")
        self.show("lexicon")
        page = self.window.lexicon_page
        page.lexicon_list.setCurrentIndex(self.lexicon_index(self.drawn_entry))
        app.processEvents()
        table = page.paradigm_table
        self.assertEqual(table.item(0, 1).text(), f"/tap/  ⟨{self.tengwar(self.tinco, self.letter_a, self.parma)}⟩")  # pyright: ignore[reportOptionalMemberAccess]
        index = table.model().index(0, 1)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(glyphs_in(written_parts(index)), [DrawnGlyph(TINCO, 1000), DrawnGlyph(PARMA, 1000)])
        # The Glyphs take the cell's color, which here warns that /tap/ breaks the Phonotactics.
        self.assertTrue(has_block(paint_index(table, index), table.item(0, 1).foreground().color().name()))  # pyright: ignore[reportOptionalMemberAccess]

    # The Orthographies page.

    def test_orthography_page_draws_rules_gaps_and_read_back(self):
        # /u/ has no rule, so /tu/ is a gap.
        self.language.inventory.add("u")
        self.lexicon.add(Form(["t", "u"]), ["gap"])
        self.show("orthographies")
        page = self.window.orthography_page
        # The rule table's Spelling column.
        table = page.orthography_card.table
        index = table.model().index(0, 1)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(index.data(), self.tengwar(self.tinco))
        self.assertTrue(has_block(paint_index(table, index), theme.color("text")))
        # A picked row is drawn in the selection's text color.
        self.assertTrue(has_block(paint_index(table, index, selected=True), theme.color("accent_text")))
        self.assertEqual(written_parts(table.model().index(2, 1)), ())  # pyright: ignore[reportOptionalMemberAccess]  ⟨a⟩ has no Glyph.
        self.assertEqual(table.model().index(2, 1).data(), "a")  # pyright: ignore[reportOptionalMemberAccess]
        # The Gaps list.
        gaps = page.gap_card.list
        self.assertEqual(gaps.count(), 1)
        gap = gaps.indexFromItem(gaps.item(0))
        self.assertEqual(glyphs_in(written_parts(gap)), [DrawnGlyph(TINCO, 1000)])
        # Read Back, with the typed text drawn too.
        read = page.read_card
        read.text_input.setText(self.tengwar(self.tinco, self.letter_a))
        read.read()
        heading = read.list.indexFromItem(read.list.item(0))
        self.assertEqual(glyphs_in(written_parts(heading)), [DrawnGlyph(TINCO, 1000)])
        self.assertTrue(has_block(paint_index(read.list, heading), theme.color("text")))

    def test_entry_rules_and_conventions_draw_glyphs(self):
        self.orthography.add_entry_rule(self.plain_entry, [self.parma])
        self.orthography.conventions.set_punctuation(".", [self.tinco])
        text = self.language.texts.add("Story")
        text.add_sentence([WordToken(self.drawn_entry.id)])
        self.show("orthographies")
        page = self.window.orthography_page
        entry_rules = page.entry_rules_card.table
        index = entry_rules.model().index(0, 1)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(glyphs_in(written_parts(index)), [DrawnGlyph(PARMA, 1000)])
        marks = page.conventions_card.table
        index = marks.model().index(0, 1)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(glyphs_in(written_parts(index)), [DrawnGlyph(TINCO, 1000)])
        # The preview of the first Sentence is drawn too.
        preview = page.conventions_card.preview
        self.assertIsNotNone(preview.parts)
        self.assertTrue(has_block(preview.grab().toImage(), theme.color("text")))

    # The Texts page.

    def test_texts_draw_sentences_words_and_the_interlinear_gloss(self):
        text = self.language.texts.add("Story")
        text.add_sentence([WordToken(self.drawn_entry.id), WordToken(self.plain_entry.id)], "this plain")
        self.show("texts")
        card = self.window.texts_page.text_card
        sentences = card.list
        index = sentences.indexFromItem(sentences.item(0))
        self.assertTrue(index.data().startswith(f"1. {self.tengwar(self.tinco, self.letter_a)} ai\n"))
        self.assertEqual(glyphs_in(written_parts(index)), [DrawnGlyph(TINCO, 1000)])
        self.assertTrue(has_block(paint_index(sentences, index), theme.color("text")))
        sentences.setCurrentRow(0)
        app.processEvents()
        words = card.words
        self.assertEqual(glyphs_in(written_parts(words.model().index(0, 0))), [DrawnGlyph(TINCO, 1000)])  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(written_parts(words.model().index(1, 0)), ())  # pyright: ignore[reportOptionalMemberAccess]  ai has no Glyphs.
        columns = card.interlinear.column_widgets()
        self.assertIsNotNone(columns[0].text_label.parts)
        self.assertIsNone(columns[1].text_label.parts)
        self.assertTrue(has_block(columns[0].text_label.grab().toImage(), theme.color("text")))

    def test_right_to_left_scripts_read_right_to_left(self):
        self.script.direction = WritingDirection.RIGHT_TO_LEFT
        text = self.language.texts.add("Story")
        text.add_sentence([WordToken(self.drawn_entry.id)])
        self.show("texts")
        sentences = self.window.texts_page.text_card.list
        index = sentences.indexFromItem(sentences.item(0))
        written = [part for part in written_parts(index) if isinstance(part, WrittenText)]
        self.assertEqual(written[0].direction, WritingDirection.RIGHT_TO_LEFT)
        image = paint_index(sentences, index)
        # The item is right-aligned, and the Glyph, read first, is on the right.
        self.assertTrue(has_block(image.copy(image.width() // 2, 0, image.width() // 2, image.height()), theme.color("text")))
        self.assertFalse(has_block(image.copy(0, 0, image.width() // 2, image.height()), theme.color("text")))

    def test_ipa_view_has_no_glyphs(self):
        text = self.language.texts.add("Story")
        text.add_sentence([WordToken(self.drawn_entry.id)])
        self.show("texts")
        card = self.window.texts_page.text_card
        card.view_picker.setCurrentIndex(card.view_picker.findText("IPA"))
        app.processEvents()
        self.assertEqual(written_parts(card.list.indexFromItem(card.list.item(0))), ())

if __name__ == "__main__":
    unittest.main()
