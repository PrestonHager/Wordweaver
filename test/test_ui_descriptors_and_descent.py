# test/test_ui_descriptors_and_descent.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtWidgets import QApplication, QDialog

from descriptors import Descriptor
from descriptors_card import LanguageDetailsDialog
from freehand import FreehandDrawing
from main import App
from pages import LanguageCard
from pen_stroke import PenStroke
from script_descent_card import DeriveGlyphDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class UiCase(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("World")
        self.sea = self.project.add_language("Sea")
        self.pictures = self.project.scripts.add("Pictures")
        self.runes = self.project.scripts.add("Runes")
        self.road = self.pictures.add_grapheme(name="road")
        self.ka = self.runes.add_grapheme(name="ka")
        self.project.glyphs.fit_drawing(self.road, FreehandDrawing(strokes=(PenStroke(((100, 700), (500, 700)), 60),
                                                                            PenStroke(((300, 700), (300, 0)), 60))))
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

class TestLanguageDetails(UiCase):
    def card(self) -> LanguageCard:
        layout = self.window.overview_page.cards
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        return next(card for card in widgets if isinstance(card, LanguageCard))

    def test_the_dialog_edits_the_description_and_descriptors(self):
        self.sea.description = "Spoken on the coast"
        dialog = LanguageDetailsDialog(self.sea)
        self.assertEqual(dialog.description_input.toPlainText(), "Spoken on the coast")
        card = dialog.descriptors_card
        card.name_input.setText("Era")
        card.value_input.setText("Bronze Age")
        card.add_button.click()
        card.name_input.setText("Region")
        card.add_button.click()
        self.assertEqual(card.table.rowCount(), 2)
        # Nothing changes until OK.
        self.assertEqual(len(self.sea.descriptors), 0)
        dialog.description_input.setPlainText("Spoken on the islands")
        dialog.accept()
        self.assertEqual(self.sea.description, "Spoken on the islands")
        self.assertEqual(list(self.sea.descriptors), [Descriptor("Era", "Bronze Age"), Descriptor("Region", "")])

    def test_cancel_changes_nothing(self):
        dialog = LanguageDetailsDialog(self.sea)
        dialog.descriptors_card.name_input.setText("Era")
        dialog.descriptors_card.add_button.click()
        dialog.reject()
        self.assertEqual(len(self.sea.descriptors), 0)

    def test_the_card_opens_it(self):
        with mock.patch("main.LanguageDetailsDialog") as dialog:
            dialog.return_value.exec.return_value = QDialog.DialogCode.Rejected
            self.card().details_button.click()
        dialog.assert_called_once()
        self.assertIs(dialog.call_args.args[0], self.sea)

class TestDescriptorsCard(UiCase):
    def setUp(self):
        super().setUp()
        self.window.nav_buttons["scripts"].click()
        self.page = self.window.scripts_page
        self.page.list_card.pick(self.runes)
        self.page._show_script(self.runes)
        self.card = self.page.descriptors_card

    def add(self, name: str, value: str = ""):
        self.card.name_input.setText(name)
        self.card.value_input.setText(value)
        self.card.add_button.click()

    def test_it_edits_the_picked_scripts_descriptors(self):
        self.assertFalse(self.card.isHidden())
        self.add("Era", "Iron Age")
        self.add("Region", "North")
        self.assertEqual(self.runes.descriptors.names, ["Era", "Region"])
        self.card.table.selectRow(1)
        self.card.up_button.click()
        self.assertEqual(self.runes.descriptors.names, ["Region", "Era"])
        self.card.table.selectRow(1)
        self.card.value_input.setText("Late Iron Age")
        self.card.update_button.click()
        self.assertEqual(self.runes.descriptors.value("Era"), "Late Iron Age")
        self.card.table.selectRow(0)
        self.card.remove_button.click()
        self.assertEqual(self.runes.descriptors.names, ["Era"])

    def test_a_name_it_already_has_is_an_error(self):
        self.add("Era")
        self.add("era")
        self.assertFalse(self.card.error.isHidden())
        self.assertEqual(len(self.runes.descriptors), 1)

class TestSourceCard(UiCase):
    def setUp(self):
        super().setUp()
        self.window.nav_buttons["scripts"].click()
        self.page = self.window.scripts_page
        self.page.list_card.pick(self.runes)
        self.page._show_script(self.runes)
        self.page.script_card.table.selectRow(0)
        self.card = self.page.source_card

    def set_source(self, script, grapheme):
        self.card.script_picker.setCurrentIndex(self.card.script_picker.findData(script.id))
        self.card.grapheme_picker.setCurrentIndex(self.card.grapheme_picker.findData(grapheme.id))
        self.card.set_button.click()

    def test_set_a_source_in_another_script(self):
        self.assertIs(self.card.grapheme, self.ka)
        self.assertIn("No Source Grapheme", self.card.chain.text())
        self.assertFalse(self.card.derive_button.isEnabled())
        self.set_source(self.pictures, self.road)
        self.assertIs(self.project.scripts.source_of(self.ka), self.road)
        self.assertIn("road (Pictures)", self.card.chain.text())
        self.assertTrue(self.card.derive_button.isEnabled())
        self.card.clear_button.click()
        self.assertIsNone(self.project.scripts.source_of(self.ka))

    def test_a_loop_is_an_error(self):
        self.project.scripts.set_source(self.road, self.ka)
        self.card.refresh()
        self.set_source(self.pictures, self.road)
        self.assertFalse(self.card.error.isHidden())
        self.assertIsNone(self.project.scripts.source_of(self.ka))

    def test_derive_its_glyph(self):
        self.set_source(self.pictures, self.road)
        dialog = DeriveGlyphDialog(self.project, self.road, self.ka)
        self.assertIsNotNone(dialog.result_preview[1].pixmap())
        dialog.steps_input.setPlainText("spin 90")
        self.assertFalse(dialog.error.isHidden())
        dialog.steps_input.setPlainText("drop_strokes 1\nmirror vertical")
        self.assertTrue(dialog.error.isHidden())
        dialog.accept()
        glyph = self.project.glyphs.get(self.ka)
        assert glyph is not None and glyph.drawing is not None
        self.assertEqual(len(glyph.drawing.strokes), 1)

    def test_the_card_opens_the_dialog(self):
        self.set_source(self.pictures, self.road)
        with mock.patch("script_descent_card.DeriveGlyphDialog") as dialog:
            dialog.return_value.exec.return_value = QDialog.DialogCode.Rejected
            self.card.derive_button.click()
        self.assertEqual(dialog.call_args.args[1:3], (self.road, self.ka))

if __name__ == '__main__':
    unittest.main()
