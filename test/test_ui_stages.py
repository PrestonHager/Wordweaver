# test/test_ui_stages.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QMessageBox, QWidget

from main import App
from pages import LanguageCard
from promote import promotion_plan
from stages_dialog import StagesDialog, ask_to_promote, promotion_text, stage_place_text
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class StagesUITestCase(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p", "u", "o"])
        self.proto.lexicon.add("katu", ["dog"])
        self.proto.lexicon.add("paku", ["water"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "u > o")
        self.descents.add_sound_change(self.link, "k > g / V_V")
        self.dialogs: list[StagesDialog] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()

    def dialog(self) -> StagesDialog:
        dialog = StagesDialog(self.project, self.daughter)
        self.dialogs.append(dialog)
        return dialog

    def rows(self, dialog: StagesDialog) -> list[str]:
        return [item.text() for item in (dialog.list.item(i) for i in range(dialog.list.count())) if item is not None]

    def table(self, dialog: StagesDialog) -> list[list[str]]:
        return [[dialog.table.item(row, column).text() for column in range(dialog.table.columnCount())]  # pyright: ignore[reportOptionalMemberAccess]
                for row in range(dialog.table.rowCount())]

class TestStagesUI(StagesUITestCase):
    def test_stages_show_between_the_changes(self):
        self.descents.add_stage(self.link, "Middle", 1)
        self.descents.add_stage(self.link, "Start", 0)
        self.assertEqual(self.rows(self.dialog()), ["Start", "1.  u > o", "Middle", "2.  k > g / V_V"])

    def test_add_rename_move_and_remove(self):
        dialog = self.dialog()
        # With a Change picked, a new Stage goes right after it.
        dialog.list.setCurrentRow(0)
        dialog.name_input.setText("Middle Proto-Test")
        dialog.add_button.click()
        [stage] = self.descents.stages(self.link)
        self.assertEqual((stage.name, stage.position), ("Middle Proto-Test", 1))
        self.assertIs(dialog.selected, stage)
        self.assertEqual(self.rows(dialog), ["1.  u > o", "Middle Proto-Test", "2.  k > g / V_V"])
        dialog.name_input.setText("Old Test")
        dialog.save_button.click()
        self.assertEqual(stage.name, "Old Test")
        self.assertEqual(self.descents.stages(self.link), [stage])
        dialog.down_button.click()
        self.assertEqual(stage.position, 2)
        self.assertFalse(dialog.down_button.isEnabled())
        dialog.up_button.click()
        dialog.up_button.click()
        self.assertEqual(stage.position, 0)
        self.assertFalse(dialog.up_button.isEnabled())
        self.assertEqual(self.rows(dialog), ["Old Test", "1.  u > o", "2.  k > g / V_V"])
        dialog.remove_button.click()
        self.assertEqual(self.descents.stages(self.link), [])
        self.assertFalse(dialog.remove_button.isEnabled())

    def test_with_nothing_picked_a_stage_goes_at_the_end(self):
        dialog = self.dialog()
        dialog.name_input.setText("Late")
        dialog.name_input.returnPressed.emit()
        [stage] = self.descents.stages(self.link)
        self.assertEqual(stage.position, 2)

    def test_a_blank_name_is_reported(self):
        dialog = self.dialog()
        dialog.add_button.click()
        self.assertEqual(self.descents.stages(self.link), [])
        self.assertTrue(dialog.error.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertIn("name", dialog.error.text())

    def test_picking_a_stage_shows_its_lexicon(self):
        stage = self.descents.add_stage(self.link, "Middle", 1)
        dialog = self.dialog()
        self.assertEqual(dialog.table.rowCount(), 0)
        dialog.list.setCurrentRow(1)
        self.assertIs(dialog.selected, stage)
        self.assertEqual(self.table(dialog), [["dog", "/katu/", "/kato/"], ["water", "/paku/", "/pako/"]])
        self.assertIn("after 1 change", dialog.lexicon_title.text())
        # Picking a Change clears it.
        dialog.list.setCurrentRow(0)
        self.assertIsNone(dialog.selected)
        self.assertEqual(dialog.table.rowCount(), 0)

    def test_place_text(self):
        self.assertEqual(stage_place_text(self.descents.add_stage(self.link, "A", 0)), "Before any Changes")
        self.assertEqual(stage_place_text(self.descents.add_stage(self.link, "B", 1)), "After 1 Change")
        self.assertEqual(stage_place_text(self.descents.add_stage(self.link, "C", 2)), "After 2 Changes")

    def test_two_parents_pick_the_link(self):
        other = self.project.add_language("Substrate")
        other.inventory.set_symbols(["m", "a"])
        second = self.descents.link(other, self.daughter)
        self.descents.add_stage(second, "Mixed")
        dialog = self.dialog()
        self.assertTrue(dialog.link_picker.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        dialog.link_picker.setCurrentIndex(1)
        self.assertIs(dialog.link, second)
        self.assertEqual(self.rows(dialog), ["Mixed"])
        self.assertIn("Substrate", dialog.help.text())

    def test_the_daughters_card_opens_the_dialog(self):
        window = App(self.project)
        try:
            layout = window.overview_page.cards
            cards = {card.language.name: card for card in (layout.itemAt(i).widget() for i in range(layout.count())) if isinstance(card, LanguageCard)}  # pyright: ignore[reportOptionalMemberAccess]
            self.assertIsNone(cards["Proto-Test"].stages_button)
            self.assertIsNotNone(cards["Test"].stages_button)

            def add_stage(dialog: StagesDialog):
                dialog.name_input.setText("Middle")
                dialog.add_button.click()
                return 0

            with mock.patch.object(StagesDialog, "exec", add_stage):
                window.overview_page.stages_requested.emit(self.daughter)
            self.assertEqual([stage.name for stage in self.descents.stages(self.link)], ["Middle"])
        finally:
            window.project = None
            window.deleteLater()

class TestPromoteUI(StagesUITestCase):
    def test_promote_asks_first_then_makes_the_language(self):
        stage = self.descents.add_stage(self.link, "Middle Test", 1)
        dialog = self.dialog()
        self.assertFalse(dialog.promote_button.isEnabled())
        dialog.list.setCurrentRow(1)
        self.assertTrue(dialog.promote_button.isEnabled())
        with mock.patch("stages_dialog.ask_to_promote", return_value=False) as ask:
            dialog.promote_button.click()
        ask.assert_called_once()
        self.assertEqual(len(self.project.languages), 2)
        with mock.patch("stages_dialog.ask_to_promote", return_value=True):
            dialog.promote_button.click()
        [middle] = dialog.promoted
        self.assertEqual(middle.name, "Middle Test")
        self.assertEqual(self.descents.parents(self.daughter), [middle])
        self.assertEqual(self.descents.stages(self.link), [])
        with self.assertRaises(ValueError):
            self.descents.descent_of_stage(stage)
        # The list now shows the link from the new Language, with the one Change left on it.
        self.assertEqual(dialog.link_picker.itemText(0), "From Middle Test")
        self.assertEqual(self.rows(dialog), ["1.  k > g / V_V"])
        self.assertIn("Middle Test", dialog.help.text())
        self.assertIsNone(dialog.selected)

    def test_the_question_says_what_it_does(self):
        stage = self.descents.add_stage(self.link, "Middle Test", 1)
        self.project.recalculate(self.daughter)
        dog = next(iter(self.daughter.lexicon))
        self.descents.add_exception(dog, form=dog.form, stage=stage)
        text = promotion_text(stage, promotion_plan(self.descents, stage))
        self.assertIn("between Proto-Test and Test", text)
        self.assertIn("The 1 Change before it go on the link from Proto-Test to Middle Test", text)
        self.assertIn("1 Exception at or before the Stage move", text)
        self.assertIn("Recalculating it gives the same Forms", text)

        def answer(box: QMessageBox):
            box.button(QMessageBox.StandardButton.Cancel).click()  # pyright: ignore[reportOptionalMemberAccess]
            return 0
        parent = QWidget()
        try:
            with mock.patch.object(QMessageBox, "exec", answer):
                self.assertFalse(ask_to_promote(parent, stage, promotion_plan(self.descents, stage)))

            def accept(box: QMessageBox):
                next(b for b in box.buttons() if b.text() == "Promote").click()
                return 0
            with mock.patch.object(QMessageBox, "exec", accept):
                self.assertTrue(ask_to_promote(parent, stage, promotion_plan(self.descents, stage)))
        finally:
            parent.deleteLater()

    def test_the_window_says_it_promoted(self):
        self.descents.add_stage(self.link, "Middle Test", 1)
        window = App(self.project)
        try:
            def promote(dialog: StagesDialog):
                dialog.list.setCurrentRow(1)
                with mock.patch("stages_dialog.ask_to_promote", return_value=True):
                    dialog.promote_button.click()
                return 0

            with mock.patch.object(StagesDialog, "exec", promote):
                window.overview_page.stages_requested.emit(self.daughter)
            self.assertEqual([l.name for l in self.project.languages], ["Proto-Test", "Test", "Middle Test"])
            self.assertIn("Promoted Middle Test to a Language between Proto-Test and Test", window.status_bar.currentMessage())
        finally:
            window.project = None
            window.deleteLater()

    def test_the_buttons_fit(self):
        self.descents.add_stage(self.link, "Middle Test", 1)
        for mode in ("light", "dark"):
            theme.mode = mode
            theme.apply(app)
            dialog = self.dialog()
            dialog.list.setCurrentRow(1)
            dialog.resize(dialog.minimumWidth(), dialog.height())
            dialog.show()
            app.processEvents()
            for button in (dialog.add_button, dialog.save_button, dialog.remove_button, dialog.down_button, dialog.promote_button):
                if button.text():
                    # Icon-only buttons are a fixed 32px by design.
                    self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())
                right = button.mapToGlobal(button.rect().topRight()).x()
                self.assertLessEqual(right, dialog.mapToGlobal(dialog.rect().topRight()).x(), f"{button.text() or button.toolTip()} in {mode}")
            dialog.hide()

if __name__ == "__main__":
    unittest.main()
