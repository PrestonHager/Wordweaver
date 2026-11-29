# test/test_ui_sound_changes.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from main import App
from pages import LanguageCard
from sound_changes_dialog import SoundChangesDialog, change_text
from theme import theme
from lexicon import Form
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSoundChangesUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p"])
        self.proto.lexicon.add("kata", ["dog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.dialogs: list[SoundChangesDialog] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()

    def dialog(self) -> SoundChangesDialog:
        dialog = SoundChangesDialog(self.project, self.daughter)
        self.dialogs.append(dialog)
        return dialog

    def notations(self, dialog: SoundChangesDialog) -> list[str]:
        return [item.text() for item in (dialog.list.item(i) for i in range(dialog.list.count())) if item is not None]

    def test_add_edit_and_remove(self):
        dialog = self.dialog()
        dialog.notation_input.setText("t > d / V_V")
        dialog.name_input.setText("Lenition")
        dialog.description_input.setText("a sound softens")
        dialog.add_button.click()
        [change] = self.project.descents.changes(self.link)
        self.assertEqual((change.notation, change.name, change.description), ("t > d / V_V", "Lenition", "a sound softens"))
        self.assertEqual(self.notations(dialog), ["t > d / V_V   Lenition: a sound softens"])
        # The new Change is picked, so saving edits it in place.
        dialog.notation_input.setText("t > s / V_V")
        dialog.save_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [change])
        self.assertEqual(change.notation, "t > s / V_V")
        dialog.remove_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [])
        self.assertEqual(dialog.list.count(), 0)
        self.assertFalse(dialog.remove_button.isEnabled())

    def test_bad_notation_is_reported_as_you_type(self):
        dialog = self.dialog()
        dialog.notation_input.setText("t >")
        self.assertTrue(dialog.error.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertIn("after the >", dialog.error.text())
        dialog.add_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [])
        dialog.notation_input.setText("t > d")
        self.assertFalse(dialog.error.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def test_picking_a_change_fills_the_form(self):
        first = self.project.descents.add_sound_change(self.link, "p > b", "Voicing")
        self.project.descents.add_sound_change(self.link, "k > g")
        dialog = self.dialog()
        self.assertEqual(self.notations(dialog), ["p > b   Voicing", "k > g"])
        dialog.list.setCurrentRow(0)
        self.assertIs(dialog.selected, first)
        self.assertEqual((dialog.notation_input.text(), dialog.name_input.text()), ("p > b", "Voicing"))

    def test_turned_off_changes_say_so(self):
        change = self.project.descents.add_sound_change(self.link, "p > b")
        change.enabled = False
        self.assertEqual(change_text(change), "p > b   (off)")

    def test_two_parents_pick_the_link(self):
        other = self.project.add_language("Substrate")
        other.inventory.set_symbols(["m", "a"])
        second = self.project.descents.link(other, self.daughter)
        self.project.descents.add_sound_change(second, "m > n")
        dialog = self.dialog()
        self.assertTrue(dialog.link_picker.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertEqual(dialog.list.count(), 0)
        dialog.link_picker.setCurrentIndex(1)
        self.assertIs(dialog.link, second)
        self.assertEqual(self.notations(dialog), ["m > n"])
        self.assertIn("Substrate's", dialog.help.text())

    def test_the_daughters_card_opens_the_dialog_and_recalculating_runs_the_changes(self):
        window = App(self.project)
        try:
            layout = window.overview_page.cards
            cards = {card.language.name: card for card in (layout.itemAt(i).widget() for i in range(layout.count())) if isinstance(card, LanguageCard)}  # pyright: ignore[reportOptionalMemberAccess]
            self.assertIsNone(cards["Proto-Test"].changes_button)
            self.assertIsNotNone(cards["Test"].changes_button)

            def add_change(dialog: SoundChangesDialog):
                dialog.notation_input.setText("t > d / V_V")
                dialog.add_button.click()
                return 0

            with mock.patch.object(SoundChangesDialog, "exec", add_change):
                window.overview_page.changes_requested.emit(self.daughter)
            window.recalculate(self.daughter)
            self.assertEqual([str(e.form) for e in self.daughter.lexicon], ["kada"])
        finally:
            window.project = None
            window.deleteLater()

    def test_recalculating_reports_forms_that_cant_be_split(self):
        self.proto.phonotactics.add_syllable_structure("(C)V(C)")
        self.project.descents.add_sound_change(self.project.descents.links_into(self.daughter)[0], "t > d / {Coda}")
        self.proto.lexicon.add(Form.parse("ttat", self.proto.inventory.symbols), ["clump"])
        window = App(self.project)
        try:
            window.recalculate(self.daughter)
            self.assertIn("Some Changes skipped 1 Form.", window.status_bar.currentMessage())
            box = window.change_problems
            self.assertTrue(box.isVisible())
            self.assertIn("/ttat/ can't be split into syllables", box.detailedText())
            box.close()
        finally:
            window.project = None
            window.deleteLater()

    def test_help_mentions_braces(self):
        self.assertIn("{Coda}", self.dialog().help.text())

if __name__ == "__main__":
    unittest.main()
