# test/test_ui_ipa_input.py

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QWidget

from entry_editor import EntryEditor
from ipa_input import IpaLineEdit, IpaPalette, IpaSettings, find_inventory, ipa_settings
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class IpaSettingsTestCase(unittest.TestCase):
    """Keeps the IPA preferences in a temporary file, so the tests don't touch the real ones."""

    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.settings_file = os.path.join(self.temp_dir.name, "settings.ini")
        ipa_settings.use(QSettings(self.settings_file, QSettings.Format.IniFormat))
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["t", "a", "ʔ", "ə"])

    def tearDown(self):
        ipa_settings.use(QSettings(os.path.join(self.temp_dir.name, "after.ini"), QSettings.Format.IniFormat))
        self.temp_dir.cleanup()

    def type_text(self, field: IpaLineEdit, text: str):
        # QTest.keyClicks sends each character as a key press, like typing.
        QTest.keyClicks(field, text)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.

class TestEntryEditorForm(IpaSettingsTestCase):
    def setUp(self):
        super().setUp()
        self.editor = EntryEditor(self.language)
        self.editor.show()
        self.editor.activateWindow()
        QTest.qWaitForWindowActive(self.editor)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.field = self.editor.form_input
        self.field.setFocus()

    def tearDown(self):
        self.editor.close()
        self.editor.deleteLater()
        super().tearDown()

    def open_palette(self) -> IpaPalette:
        self.field.ipa.action.trigger()
        palette = self.field.ipa.palette()
        self.assertTrue(palette.isVisible())
        return palette

    def test_form_is_an_ipa_field_with_a_palette_button(self):
        self.assertIsInstance(self.field, IpaLineEdit)
        self.assertEqual(self.field.objectName(), "IpaInput")
        self.assertIn(self.field.ipa.action, self.field.actions())

    def test_palette_shows_the_inventory_first(self):
        palette = self.open_palette()
        self.assertEqual([b.symbol for b in palette.inventory_buttons], ["t", "a", "ʔ", "ə"])
        layout = palette.layout()
        assert layout is not None
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertLess(widgets.index(palette.inventory_row), widgets.index(palette.tabs))
        # The full IPA follows in tabs, with names in the tooltips.
        self.assertEqual(palette.tabs.tabText(0), "Consonants")
        self.assertIn("voiceless glottal plosive", palette.buttons["ʔ"].toolTip())
        self.assertIn("Shortcut: \\?", palette.buttons["ʔ"].toolTip())

    def test_clicking_inserts_at_the_cursor_and_keeps_focus(self):
        self.field.setText("kta")
        self.field.setCursorPosition(1)
        palette = self.open_palette()
        palette.buttons["ə"].click()
        self.assertEqual(self.field.text(), "kəta")
        self.assertEqual(self.field.cursorPosition(), 2)
        self.assertIs(palette.target, self.field)
        self.assertIs(QApplication.focusWidget(), self.field)
        # The Form check sees the new text, like it does when you type.
        self.assertEqual(list(self.editor.form_warnings.add_buttons), ["k"])
        # It closes after one symbol when it isn't pinned.
        self.assertFalse(palette.isVisible())

    def test_clicking_replaces_the_selection(self):
        self.field.setText("kata")
        self.field.setSelection(1, 1)
        self.open_palette().buttons["ɛ"].click()
        self.assertEqual(self.field.text(), "kɛta")

    def test_glottal_stop_in_two_clicks(self):
        # One click opens the palette and one inserts it, from the Inventory or the chart.
        self.open_palette().inventory_buttons[2].click()
        self.open_palette().buttons["ʔ"].click()
        self.assertEqual(self.field.text(), "ʔʔ")

    def test_pinned_palette_stays_open(self):
        palette = self.open_palette()
        palette.pin.click()
        for symbol in ("ʃ", "ə", "ŋ"):
            palette.buttons[symbol].click()
        self.assertTrue(palette.isVisible())
        self.assertEqual(self.field.text(), "ʃəŋ")
        self.assertEqual([b.symbol for b in palette.recent_buttons], ["ŋ", "ə", "ʃ"])
        palette.pin.click()
        palette.hide()

    def test_one_palette_per_window(self):
        self.assertIs(self.field.ipa.palette(), IpaPalette.for_field(self.field))

    def test_escape_closes_the_palette_first(self):
        palette = self.open_palette()
        QTest.keyClick(self.field, Qt.Key.Key_Escape)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertFalse(palette.isVisible())
        self.assertTrue(self.editor.isVisible())

    def test_recent_symbols_are_remembered(self):
        self.open_palette().buttons["ɔ"].click()
        self.open_palette().buttons["ɨ"].click()
        # A new run reads them back from the settings file.
        saved = IpaSettings(QSettings(self.settings_file, QSettings.Format.IniFormat))
        self.assertEqual(saved.recent, ["ɨ", "ɔ"])
        palette = self.open_palette()
        self.assertEqual([b.symbol for b in palette.recent_buttons], ["ɨ", "ɔ"])
        palette.hide()

    def test_shortcuts_are_off_by_default(self):
        self.assertFalse(ipa_settings.shortcuts)
        self.type_text(self.field, "\\?a\\@")
        self.assertEqual(self.field.text(), "\\?a\\@")

    def test_shortcuts_convert_as_you_type(self):
        palette = self.open_palette()
        palette.shortcuts.click()
        palette.hide()
        self.assertTrue(ipa_settings.shortcuts)
        self.type_text(self.field, "ka\\?a")
        self.assertEqual(self.field.text(), "kaʔa")
        self.type_text(self.field, "\\@`")
        self.assertEqual(self.field.text(), "kaʔaɚ")
        # A plain ? or @ stays itself.
        self.type_text(self.field, "?@")
        self.assertEqual(self.field.text(), "kaʔaɚ?@")
        # Undo turns the symbol back into what was typed.
        self.field.setText("")
        self.type_text(self.field, "\\N")
        self.assertEqual(self.field.text(), "ŋ")
        self.field.undo()
        self.assertEqual(self.field.text(), "\\N")
        # The setting is kept for the next run.
        saved = IpaSettings(QSettings(self.settings_file, QSettings.Format.IniFormat))
        self.assertTrue(saved.shortcuts)

    def test_shortcuts_work_after_a_symbol_outside_the_bmp(self):
        # Qt counts 𝼆 as two characters and Python as one.
        ipa_settings.shortcuts = True
        self.type_text(self.field, r"a\\Ca\@`t\__s")
        self.assertEqual(self.field.text(), "a𝼆aɚt͡s")
        self.field.setCursorPosition(4)
        self.type_text(self.field, r"\\F")
        self.assertEqual(self.field.text(), "a𝼆a𝼄ɚt͡s")
        self.assertEqual(self.field.cursorPosition(), 6)

    def test_shortcut_that_grows_past_a_plain_character(self):
        # The _ stays in the field until the ! finishes the longer shortcut.
        ipa_settings.shortcuts = True
        self.type_text(self.field, r"\t`_")
        self.assertEqual(self.field.text(), "ʈ_")
        self.type_text(self.field, "!")
        self.assertEqual(self.field.text(), "ǃ")

    def test_palette_names_both_kinds_of_code(self):
        tooltip = self.field.ipa.palette().shortcuts.toolTip()
        self.assertIn("X-SAMPA", tooltip)
        self.assertIn("Z-SAMPA", tooltip)

    def test_setting_text_never_converts(self):
        ipa_settings.shortcuts = True
        self.field.setText("\\?")
        self.assertEqual(self.field.text(), "\\?")

class TestEveryIpaField(IpaSettingsTestCase):
    def setUp(self):
        super().setUp()
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        super().tearDown()

    def test_pages_use_the_ipa_field(self):
        fields: list[QWidget] = [
            self.window.phonology_page.symbol_input,
            self.window.phonology_page.allophones_card.allophone_input,
            self.window.phonotactics_page.check_card.form_input,
            self.window.texts_page.text_card.coin_form_input,
            self.window.orthography_page.orthography_card.phonemes_input,
            self.window.sound_changes_page.notation_input,
        ]
        for field in fields:
            self.assertIsInstance(field, IpaLineEdit)

    def test_pages_find_their_language(self):
        self.assertEqual(find_inventory(self.window.phonotactics_page.check_card.form_input), ["t", "a", "ʔ", "ə"])
        # The Sound Changes page finds it from the window, which knows the picked Language.
        self.assertEqual(find_inventory(self.window.sound_changes_page.notation_input), ["t", "a", "ʔ", "ə"])

    def test_field_without_a_language_has_an_empty_inventory(self):
        field = IpaLineEdit()
        self.assertEqual(find_inventory(field), [])
        field.deleteLater()

if __name__ == "__main__":
    unittest.main()
