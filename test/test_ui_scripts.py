import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtWidgets import QApplication, QMessageBox

from main import App
from theme import theme
from wordweaver_project import Project, WritingDirection

app = QApplication.instance() or QApplication([])

class TestScriptsPage(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.window = App(self.project)
        self.page = self.window.scripts_page
        self.list_card = self.page.list_card
        self.card = self.page.script_card

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def open_page(self):
        self.window.nav_buttons["scripts"].click()
        self.assertIs(self.window.pages.currentWidget(), self.page)

    def add_script(self, name: str):
        self.list_card.name_input.setText(name)
        self.list_card.add_button.click()

    def add_grapheme(self, code_point: str, name: str = ""):
        self.card.code_point_input.setText(code_point)
        self.card.name_input.setText(name)
        self.card.add_button.click()

    def pick_grapheme(self, row: int):
        self.card.table.selectRow(row)

    def test_page_is_in_the_sidebar_and_starts_empty(self):
        self.open_page()
        self.assertTrue(self.window.menu_actions["scripts"].isEnabled())
        self.assertEqual(self.list_card.count.text(), "0")
        self.assertTrue(self.card.isHidden())
        self.assertFalse(self.page.empty.isHidden())

    def test_add_rename_and_remove_scripts(self):
        self.open_page()
        self.add_script("Runes")
        script = self.project.scripts.find("Runes")
        assert script is not None
        # The new Script is picked and shown.
        self.assertIs(self.list_card.picked(), script)
        self.assertFalse(self.card.isHidden())
        self.assertEqual(self.card.title.text(), "Runes")
        self.assertIn("1 Script", self.page.header.subtitle.text())
        # A taken name shows an error instead.
        self.add_script("runes")
        self.assertFalse(self.list_card.error.isHidden())
        self.assertEqual(len(self.project.scripts), 1)
        self.list_card.name_input.setText("Futhark")
        self.list_card.rename_button.click()
        self.assertEqual(script.name, "Futhark")
        self.assertEqual(self.card.title.text(), "Futhark")
        # An empty Script goes without asking.
        self.list_card.remove_button.click()
        self.assertEqual(len(self.project.scripts), 0)
        self.assertTrue(self.card.isHidden())

    def test_removing_a_script_with_graphemes_asks_first(self):
        self.add_script("Mine")
        self.add_grapheme("a")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
            self.list_card.remove_button.click()
        question.assert_called_once()
        self.assertEqual(len(self.project.scripts), 1)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.list_card.remove_button.click()
        self.assertEqual(len(self.project.scripts), 0)

    def test_start_from_a_preset(self):
        self.open_page()
        self.list_card.preset_picker.setCurrentText("Cyrillic")
        self.list_card.preset_button.click()
        script = self.project.scripts.find("Cyrillic")
        assert script is not None
        self.assertEqual(self.card.table.rowCount(), 66)
        self.assertEqual(self.card.table.item(0, 0).text(), "А")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIn("66 Graphemes", self.list_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Doing it again needs a new name, which the name box gives it.
        self.list_card.preset_button.click()
        self.assertFalse(self.list_card.error.isHidden())
        self.list_card.name_input.setText("Russian")
        self.list_card.preset_button.click()
        self.assertIsNotNone(self.project.scripts.find("Russian"))
        # Hebrew comes in right to left.
        self.list_card.name_input.clear()
        self.list_card.preset_picker.setCurrentText("Hebrew")
        self.list_card.preset_button.click()
        self.assertEqual(self.card.direction_picker.currentText(), "Right to left")

    def test_direction_and_font(self):
        self.add_script("Mine")
        script = self.project.scripts.find("Mine")
        assert script is not None
        self.add_grapheme("a")
        self.add_grapheme("b")
        self.card.direction_picker.setCurrentIndex(list(WritingDirection).index(WritingDirection.TOP_TO_BOTTOM))
        self.assertEqual(script.direction, WritingDirection.TOP_TO_BOTTOM)
        self.assertEqual(self.card.preview.text(), "a\nb")
        self.card.direction_picker.setCurrentIndex(list(WritingDirection).index(WritingDirection.RIGHT_TO_LEFT))
        self.assertEqual(self.card.preview.text(), "ab")
        # The first font is the app's own, and a font that isn't installed is kept.
        self.assertEqual(self.card.font_picker.itemData(0), "")
        script.font = "Some Font Nobody Has"
        self.card.refresh()
        self.assertEqual(self.card.font_picker.currentText(), "Some Font Nobody Has (not installed)")
        self.assertEqual(self.card.table.item(0, 0).font().family(), "Some Font Nobody Has")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.card.font_picker.setCurrentIndex(0)
        self.assertEqual(script.font, "")

    def test_add_update_and_remove_graphemes(self):
        self.add_script("Tengwar")
        script = self.project.scripts.find("Tengwar")
        assert script is not None
        self.add_grapheme("U+E000", "tinco")
        self.add_grapheme("a")
        self.add_grapheme("", "unwritten")
        self.assertEqual([g.name for g in script], ["tinco", "latin small letter a", "unwritten"])
        table = self.card.table
        self.assertEqual(table.item(0, 0).text(), "")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIn("Private Use", table.item(0, 2).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # One without a code point gets the next free Private Use one, after the hand-set U+E000.
        self.assertEqual(script.graphemes[2].code_point, 0xE001)
        self.assertIn("U+E001  Private Use", table.item(2, 2).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(self.card.preview.text(), "\ue000a\ue001")
        # Bad input shows an error and adds nothing.
        self.add_grapheme("U+0061")
        self.assertFalse(self.card.error.isHidden())
        self.add_grapheme("")
        self.assertEqual(len(script), 3)
        # Picking a row fills the boxes, ready to update it.
        self.pick_grapheme(2)
        self.assertEqual(self.card.name_input.text(), "unwritten")
        self.assertEqual(self.card.code_point_input.text(), "U+E001")
        # Emptying the code point keeps the automatic one.
        self.card.code_point_input.setText("")
        self.card.name_input.setText("parma")
        self.card.update_button.click()
        self.assertTrue(self.card.error.isHidden())
        self.assertEqual((script.graphemes[2].name, script.graphemes[2].code_point), ("parma", 0xE001))
        self.pick_grapheme(2)
        self.card.code_point_input.setText("U+E005")
        self.card.update_button.click()
        self.assertEqual(script.graphemes[2].code_point, 0xE005)
        # A blank name changes nothing.
        self.pick_grapheme(1)
        self.card.code_point_input.setText("b")
        self.card.name_input.setText(" ")
        self.card.update_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.assertEqual(script.graphemes[1].code_point, 0x61)
        self.pick_grapheme(1)
        self.card.remove_button.click()
        self.assertEqual([g.name for g in script], ["tinco", "parma"])
        self.assertIn("2 Graphemes", self.list_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_switching_language_keeps_the_picked_script(self):
        self.add_script("One")
        self.add_script("Two")
        two = self.project.scripts.find("Two")
        self.window.language = self.project.add_language("Other")
        self.window._update_project_view()
        self.assertIs(self.list_card.picked(), two)

    def test_saved_scripts_show_after_opening(self):
        self.project.scripts.add_from_preset("Latin")
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            window = App(Project.load(file))
            try:
                page = window.scripts_page
                self.assertEqual(page.list_card.count.text(), "1")
                self.assertEqual(page.script_card.table.rowCount(), 52)
            finally:
                window.project = None
                window.deleteLater()

if __name__ == "__main__":
    unittest.main()
