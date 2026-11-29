# test/test_ui_logography_seed.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication, QDialog

from freehand_editor import FreehandGlyphEditor
from lexicon import Form
from main import App
from orthography import WritingSystemType
from seed_logography_dialog import SeedLogographyDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

def draw_triangle(editor: FreehandGlyphEditor):
    drawing = editor.drawing
    drawing.add_point(100, 0)
    drawing.add_point(500, 700)
    drawing.add_point(900, 0)
    drawing.close()

class TestSeedLogography(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("s", "o", "l", "p", "a"):
            self.language.inventory.add(symbol)
        self.sun = self.language.lexicon.add(Form(["s", "o", "l"]), ["sun"])
        self.fire = self.language.lexicon.add(Form(["p", "a"]), ["fire"])
        self.sea = self.language.lexicon.add(Form(["s", "a"]), ["sea"])
        self.glyphs = self.project.scripts.add("Glyphs")
        self.orthography = self.language.orthographies.add("Glyphs", self.glyphs, WritingSystemType.LOGOGRAPHY)
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.entry_rules_card
        self.dialog_summary = ""
        self.window.nav_buttons["orthographies"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def seed(self, pick=lambda dialog: None):
        # Open Seed from Unused Words, let `pick` set its filters, and click Seed.
        def run(dialog: SeedLogographyDialog):
            pick(dialog)
            self.dialog_summary = dialog.summary.text()
            dialog.seed_button.click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
            return dialog.result()
        with mock.patch.object(SeedLogographyDialog, "exec", run):
            self.card.seed_button.click()

    def test_seed_only_shows_for_logographies(self):
        self.assertFalse(self.card.seed_row.isHidden())
        self.orthography.writing_system_type = WritingSystemType.ALPHABET
        self.page.refresh()
        self.assertTrue(self.card.seed_row.isHidden())

    def test_seed_from_the_card_and_undo(self):
        self.assertFalse(self.card.draw_button.isEnabled())
        self.assertTrue(self.card.undo_seed_button.isHidden())
        self.seed()
        self.assertEqual(self.dialog_summary, "Adds 3 Graphemes and 3 Entry rules.")
        self.assertEqual(self.card.table.rowCount(), 3)
        self.assertEqual([g.name for g in self.glyphs], ["sun", "fire", "sea"])
        self.assertEqual(self.orthography.spell(self.sun).graphemes, (self.glyphs.graphemes[0],))
        # Every Entry is spelled now, so there are no gaps left.
        self.assertEqual(self.page.gap_card.count.text(), "0")
        self.assertEqual(self.card.draw_button.text(), "Draw Logograms (3)")
        self.assertIn("Added 3 Logograms", self.card.seed_note.text())
        # Seeding again has nothing to add.
        dialog = SeedLogographyDialog(self.language, self.orthography)
        self.assertFalse(dialog.seed_button.isEnabled())  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertIn("already has", dialog.summary.text())
        self.card.undo_seed_button.click()
        self.assertEqual(len(self.glyphs), 0)
        self.assertEqual(self.orthography.entry_rules, [])
        self.assertTrue(self.card.undo_seed_button.isHidden())
        self.assertIn("Removed 3", self.card.seed_note.text())

    def test_seed_filters(self):
        tags = self.language.lexicon.tags
        assert tags is not None
        hot = tags.add("hot")
        self.language.lexicon.tag(self.sun, hot)
        self.language.lexicon.tag(self.fire, hot)
        noun = self.language.grammar.add_part_of_speech("noun")
        self.language.grammar.set_part_of_speech(self.fire, noun)
        self.language.grammar.set_part_of_speech(self.sea, noun)

        def pick(dialog: SeedLogographyDialog):
            dialog.tag_filter.setCurrentIndex(dialog.tag_filter.findData(hot.id))
            self.assertEqual(dialog.list.count(), 2)
            dialog.part_of_speech_filter.setCurrentIndex(dialog.part_of_speech_filter.findData(noun.id))
        self.seed(pick)
        self.assertEqual(self.dialog_summary, "Adds 1 Grapheme and 1 Entry rule.")
        self.assertEqual([r.entry_id for r in self.orthography.entry_rules], [self.fire.id])

    def test_draw_logograms_in_order_with_next_undrawn(self):
        self.seed()
        sun, fire, sea = self.glyphs.graphemes
        opened = []

        def run(editor: FreehandGlyphEditor):
            # Draw each one, showing its Gloss and Form, and move on with Next Undrawn, then Ctrl+Enter, then Save on the last.
            opened.append((editor.grapheme, editor.drawing_for.text(), editor.next_button.isEnabled()))
            draw_triangle(editor)
            if len(opened) == 1:
                editor.next_button.click()
            elif len(opened) == 2:
                shortcut = next(s for s in editor.findChildren(QShortcut) if s.key() == QKeySequence("Ctrl+Return"))
                shortcut.activated.emit()
            else:
                editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
            return editor.result()
        with mock.patch.object(FreehandGlyphEditor, "exec", run):
            self.card.draw_button.click()
        self.assertEqual([o[0] for o in opened], [sun, fire, sea])
        self.assertIn("sun", opened[0][1])
        self.assertIn("/sol/", opened[0][1])
        self.assertIn("3 Logograms left", opened[0][1])
        self.assertIn("/pa/", opened[1][1])
        # The last one has no next.
        self.assertEqual([o[2] for o in opened], [True, True, False])
        self.assertTrue(all(g.has_glyph for g in (sun, fire, sea)))
        # The links are kept: each Entry is still spelled with its own Grapheme.
        self.assertEqual(self.orthography.spell(self.fire).graphemes, (fire,))
        self.assertEqual(self.card.draw_button.text(), "Draw Logograms")
        self.assertFalse(self.card.draw_button.isEnabled())
        # Drawn Logograms aren't removed by Undo Seed.
        self.card.undo_seed_button.click()
        self.assertEqual(len(self.glyphs), 3)
        self.assertIn("Kept 3", self.card.seed_note.text())

    def test_cancel_stops_drawing(self):
        self.seed()
        opened = []

        def run(editor: FreehandGlyphEditor):
            opened.append(editor.grapheme)
            editor.reject()
            return QDialog.DialogCode.Rejected
        with mock.patch.object(FreehandGlyphEditor, "exec", run):
            self.card.draw_button.click()
        self.assertEqual(len(opened), 1)
        self.assertEqual(self.card.draw_button.text(), "Draw Logograms (3)")

if __name__ == "__main__":
    unittest.main()
