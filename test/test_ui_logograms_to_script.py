# test/test_ui_logograms_to_script.py
#
# Getting seeded and drawn Logograms into a Script of their own, then into its font and Keyboard Layout (#308).

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from fontTools.agl import toUnicode
from fontTools.ttLib import TTFont
from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox

from font_export_dialog import ExportFontDialog
from freehand_editor import FreehandGlyphEditor
from lexicon import Form
from main import App
from orthography import WritingSystemType
from script_change_dialog import NEW_SCRIPT, ScriptChangeDialog
from seed_logography_dialog import THIS_SCRIPT, SeedLogographyDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

GLOSSES = ["sun", "one", "water", "a", "fire", "sun"]

def draw_triangle(editor: FreehandGlyphEditor):
    drawing = editor.drawing
    drawing.add_point(100, 0)
    drawing.add_point(500, 700)
    drawing.add_point(900, 0)
    drawing.close()

class LogogramsTestCase(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.folder = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("s", "o", "l", "p", "a", "k"):
            self.language.inventory.add(symbol)
        forms = [["s", "o", "l"], ["o", "k"], ["a", "k", "a"], ["a"], ["p", "a"], ["s", "o"]]
        self.entries = [self.language.lexicon.add(Form(form), [gloss]) for form, gloss in zip(forms, GLOSSES)]
        # The logography was added on the Latin Script, which the romanization writes with.
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.roman = self.language.orthographies.add("Roman", self.latin)
        self.logography = self.language.orthographies.add("Logo", self.latin, WritingSystemType.LOGOGRAPHY)
        self.window = App(self.project)
        self.orthographies = self.window.orthography_page
        self.scripts = self.window.scripts_page
        # The Scripts page was looked at before seeding, so it has to catch up afterwards.
        self.window.nav_buttons["scripts"].click()
        self.window.nav_buttons["orthographies"].click()
        self.orthographies.list_card.pick(self.logography)

    def tearDown(self):
        self.folder.cleanup()
        self.window.project = None
        self.window.deleteLater()

    def seed(self, pick=lambda dialog: None):
        # Open Seed from Unused Words, let `pick` change it, and click Seed.
        seen = {}

        def run(dialog: SeedLogographyDialog):
            seen["default"] = dialog.script_picker.currentData()
            seen["note"] = dialog.script_note.text()
            pick(dialog)
            dialog.seed_button.click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
            return dialog.result()
        with mock.patch.object(SeedLogographyDialog, "exec", run):
            self.orthographies.entry_rules_card.seed_button.click()
        return seen

    def draw_all(self):
        def run(editor: FreehandGlyphEditor):
            draw_triangle(editor)
            if editor.next_button.isEnabled():
                editor.next_button.click()
            else:
                editor.buttons.button(editor.buttons.StandardButton.Save).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
            return editor.result()
        with mock.patch.object(FreehandGlyphEditor, "exec", run):
            self.orthographies.entry_rules_card.draw_button.click()

class TestSeedDrawExport(LogogramsTestCase):
    def test_seed_then_draw_then_the_scripts_page_then_the_font(self):
        seen = self.seed()
        # Latin is shared and has its letters, so the seed starts the logography on a Script of its own.
        self.assertEqual(seen["default"], NEW_SCRIPT)
        self.assertIn("Roman (Testish) writes with it too", seen["note"])
        self.assertIn("52 other Graphemes", seen["note"])
        script = self.logography.script
        self.assertEqual(script.name, "Logo")
        self.assertEqual(len(script), 6)
        self.assertEqual(len(self.latin), 52)
        self.assertEqual(self.orthographies.orthography_card.script_label.text(), "Writes with Logo")
        self.draw_all()
        self.assertTrue(all(g.has_glyph for g in script))

        # The Scripts page shows them, though it was opened before they were there.
        self.window.nav_buttons["scripts"].click()
        self.scripts.list_card.pick(script)
        names = [self.scripts.list_card.list.item(row).text() for row in range(self.scripts.list_card.list.count())]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIn("Logo    6 Graphemes", names)
        card = self.scripts.script_card
        self.assertEqual(card.table.rowCount(), 6)
        self.assertEqual([card.table.item(row, 1).text() for row in range(6)], GLOSSES)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertTrue(all(not card.table.item(row, 0).icon().isNull() for row in range(6)))  # pyright: ignore[reportOptionalMemberAccess]
        self.assertTrue(card.export_button.isEnabled())
        # The keyboard says a logography wants an input method.
        keyboard = self.scripts.keyboard_card
        self.assertFalse(keyboard.input_method_note.isHidden())
        self.assertIn("Logo is a logography", keyboard.input_method_note.text())
        self.assertIn("input method", keyboard.input_method_note.text())

        # Export Font writes every drawn Logogram at its Private Use code point.
        file = str(Path(self.folder.name) / "Logo.ttf")
        with mock.patch.object(ExportFontDialog, "exec", lambda dialog: self.export(dialog, file)):
            card.export_button.click()
        font = TTFont(file)
        mapping = font.getBestCmap()
        assert mapping is not None
        for grapheme in script:
            assert grapheme.code_point is not None
            self.assertTrue(grapheme.is_private_use)
            name = mapping[grapheme.code_point]
            # Apps that copy text out of a PDF read the glyph name as the Logogram's own character, not ☼ or 1.
            self.assertIn(toUnicode(name), ("", grapheme.text))
        self.assertEqual(len({mapping[g.code_point] for g in script if g.code_point is not None}), 6)
        self.assertEqual(mapping[self.logography.spell(self.entries[0]).graphemes[0].code_point], "uniE000.sun")  # pyright: ignore[reportArgumentType]

    def export(self, dialog: ExportFontDialog, file: str) -> int:
        with mock.patch.object(dialog, "choose_file", return_value=file):
            dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        return QDialog.DialogCode.Accepted

    def test_seeding_into_the_shared_script_still_shows_on_the_scripts_page(self):
        self.seed(lambda dialog: dialog.script_picker.setCurrentIndex(dialog.script_picker.findData(THIS_SCRIPT)))
        self.assertIs(self.logography.script, self.latin)
        self.window.nav_buttons["scripts"].click()
        self.scripts.list_card.pick(self.latin)
        card = self.scripts.script_card
        self.assertEqual(card.table.rowCount(), 58)
        self.assertEqual(card.count.text(), "58")
        # A big Script can be searched, by a Gloss or a code point.
        self.assertFalse(card.search_input.isHidden())
        card.search_input.setText("sun")
        self.assertEqual(card.count.text(), "2 of 58")
        shown = [card.table.item(row, 1).text() for row in range(58) if not card.table.isRowHidden(row)]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(shown, ["sun", "sun"])
        card.search_input.setText("U+0061")
        self.assertEqual(card.count.text(), "1 of 58")
        card.search_input.clear()
        self.assertEqual(card.count.text(), "58")

    def test_a_taken_name_for_the_new_script(self):
        self.project.scripts.add("Logo")

        def pick(dialog: SeedLogographyDialog):
            self.assertEqual(dialog.script_name_input.text(), "Logo 2")
            dialog.script_name_input.setText("latin")
            dialog.seed_button.click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
            self.assertIn("already a Script called 'Latin'", dialog.error.text())
            self.assertIsNone(dialog.script_change)
            dialog.script_name_input.setText("Logo 2")
        self.seed(pick)
        self.assertEqual(self.logography.script.name, "Logo 2")

class TestMoveToScript(LogogramsTestCase):
    def test_moving_an_orthography_and_its_logograms(self):
        self.seed(lambda dialog: dialog.script_picker.setCurrentIndex(dialog.script_picker.findData(THIS_SCRIPT)))
        a = self.latin.grapheme_for(ord("a"))
        assert a is not None
        self.roman.add_rule(["a"], [a])
        self.logography.add_rule(["a"], [a])
        logograms = self.latin.graphemes[52:]
        card = self.orthographies.orthography_card
        seen = {}

        def run(dialog: ScriptChangeDialog):
            seen["default"] = dialog.script_picker.currentData()
            seen["summary"] = dialog.summary.text()
            dialog.copy_box.setChecked(True)
            seen["copy"] = dialog.summary.text()
            dialog.copy_box.setChecked(False)
            dialog.move_button.click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
            return dialog.result()
        with mock.patch.object(ScriptChangeDialog, "exec", run):
            card.move_script_button.click()
        self.assertEqual(seen["default"], NEW_SCRIPT)
        self.assertIn("Moves 6 Graphemes with their Glyphs to Logo", seen["summary"])
        self.assertIn("Copies 1 Grapheme with their Glyphs to Logo, since Roman (Testish) still uses them in Latin", seen["summary"])
        self.assertIn("Copies 7 Graphemes", seen["copy"])
        script = self.logography.script
        self.assertEqual(script.name, "Logo")
        self.assertEqual(script.graphemes[:6], logograms)
        self.assertEqual(card.script_label.text(), "Writes with Logo")
        self.assertEqual(len(self.latin), 52)
        # The Entry rules still write the same Graphemes.
        self.assertEqual(self.logography.spell(self.entries[0]).graphemes, (logograms[0],))
        rules = self.orthographies.entry_rules_card.table
        self.assertEqual(rules.rowCount(), 6)
        self.assertEqual(rules.item(0, 2).text(), "sun")  # pyright: ignore[reportOptionalMemberAccess]
        # The list says which Script it writes with.
        item = self.orthographies.list_card.list.item(1)
        assert item is not None
        self.assertIn("Logo, logography", item.text())

    def test_cancel_changes_nothing(self):
        with mock.patch.object(ScriptChangeDialog, "exec", lambda dialog: QDialog.DialogCode.Rejected):
            self.orthographies.orthography_card.move_script_button.click()
        self.assertIs(self.logography.script, self.latin)
        self.assertEqual(len(self.project.scripts), 1)

    def test_moving_to_a_script_that_has_its_letters(self):
        greek = self.project.scripts.add("Other")
        other_a = greek.add_grapheme("a")
        a = self.latin.grapheme_for(ord("a"))
        assert a is not None
        self.logography.add_rule(["a"], [a])
        dialog = ScriptChangeDialog(self.project, self.logography, self.orthographies)
        self.addCleanup(dialog.deleteLater)
        dialog.script_picker.setCurrentIndex(dialog.script_picker.findData(greek.id))
        self.assertTrue(dialog.name_input.isHidden())
        self.assertIn("with the ones Other has already, like latin small letter a", dialog.summary.text())
        dialog.move_button.click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertIs(self.logography.script, greek)
        self.assertEqual(self.logography.rules[0].grapheme_ids, (other_a.id,))

class TestKeyboardNote(unittest.TestCase):
    def test_an_alphabet_has_no_note(self):
        theme.mode = "light"
        theme.apply(app)
        project = Project("Test Project")
        language = project.add_language("Testish")
        latin = project.scripts.add_from_preset("Latin")
        language.orthographies.add("Roman", latin)
        window = App(project)
        self.addCleanup(window.deleteLater)
        window.nav_buttons["scripts"].click()
        keyboard = window.scripts_page.keyboard_card
        self.assertTrue(keyboard.input_method_note.isHidden())
        self.assertEqual(keyboard.input_method_text(), "")
        # A Script with more Graphemes than there are keys gets it too, even without a logography.
        for _ in range(200):
            latin.add_grapheme(None, "mark")
        self.assertIn("Latin has 252 Graphemes", keyboard.input_method_text())
        window.project = None

if __name__ == "__main__":
    unittest.main()
