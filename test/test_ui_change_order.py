# test/test_ui_change_order.py
#
# Dragging Sound Changes into a new order and turning them off and on in the Sound Changes dialog (#75).

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QAbstractItemView, QApplication, QListWidgetItem

from sound_changes_dialog import SoundChangesDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestChangeOrderUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "e", "s", "t"])
        self.proto.lexicon.add("ka", ["dog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.front = self.project.descents.add_sound_change(self.link, "a > e")
        self.palatal = self.project.descents.add_sound_change(self.link, "k > s / _e")
        self.dialogs: list[SoundChangesDialog] = []

    def tearDown(self):
        theme.mode = "light"
        for dialog in self.dialogs:
            dialog.deleteLater()

    def dialog(self) -> SoundChangesDialog:
        dialog = SoundChangesDialog(self.project, self.daughter)
        self.dialogs.append(dialog)
        return dialog

    def item(self, dialog: SoundChangesDialog, row: int) -> QListWidgetItem:
        item = dialog.list.item(row)
        assert item is not None
        return item

    def texts(self, dialog: SoundChangesDialog) -> list[str]:
        return [self.item(dialog, row).text() for row in range(dialog.list.count())]

    def daughter_forms(self) -> list[str]:
        self.project.recalculate(self.daughter)
        return [str(entry.form) for entry in self.daughter.lexicon]

    def test_the_list_can_be_dragged(self):
        dialog = self.dialog()
        self.assertIs(dialog.list.dragDropMode(), QAbstractItemView.DragDropMode.InternalMove)
        item = self.item(dialog, 0)
        self.assertTrue(item.flags() & Qt.ItemFlag.ItemIsDragEnabled)
        # A drop always lands between two Changes, never onto one.
        self.assertFalse(item.flags() & Qt.ItemFlag.ItemIsDropEnabled)
        self.assertIn("Drag", dialog.help.text())

    def test_dragging_a_change_reorders_the_link(self):
        dialog = self.dialog()
        self.assertEqual(self.daughter_forms(), ["se"])
        dialog.list.setCurrentRow(1)
        # Move the second item to the top, the way a drag does, where it stays the current item, and say so.
        dialog.list.insertItem(0, dialog.list.takeItem(1))
        dialog.list.setCurrentRow(0)
        dialog.list.dropped.emit()
        self.assertEqual(self.project.descents.changes(self.link), [self.palatal, self.front])
        self.assertEqual(self.texts(dialog), ["k > s / _e", "a > e"])
        # The dragged Change is still the picked one.
        self.assertIs(dialog.selected, self.palatal)
        self.assertEqual(dialog.notation_input.text(), "k > s / _e")
        # k > s now runs before a > e makes its e.
        self.assertEqual(self.daughter_forms(), ["ke"])

    def test_up_and_down_buttons_move_the_picked_change(self):
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        self.assertFalse(dialog.up_button.isEnabled())
        self.assertTrue(dialog.down_button.isEnabled())
        dialog.down_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [self.palatal, self.front])
        self.assertIs(dialog.selected, self.front)
        self.assertEqual(dialog.list.currentRow(), 1)
        self.assertTrue(dialog.up_button.isEnabled())
        self.assertFalse(dialog.down_button.isEnabled())
        dialog.up_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [self.front, self.palatal])
        # With nothing picked, neither does anything.
        dialog.list.setCurrentRow(-1)
        self.assertFalse(dialog.up_button.isEnabled())
        self.assertFalse(dialog.down_button.isEnabled())

    def test_unticking_turns_a_change_off_and_greys_it_out(self):
        dialog = self.dialog()
        item = self.item(dialog, 0)
        self.assertEqual(item.checkState(), Qt.CheckState.Checked)
        self.assertEqual(item.foreground().color(), QColor(theme.color("text")))
        item.setCheckState(Qt.CheckState.Unchecked)
        self.assertFalse(self.front.enabled)
        item = self.item(dialog, 0)
        self.assertEqual(item.text(), "a > e   (off)")
        self.assertEqual(item.foreground().color(), QColor(theme.color("muted")))
        self.assertIn("Recalculation skips it", item.toolTip())
        # It stays in its place, and Recalculation skips it.
        self.assertEqual(self.project.descents.changes(self.link), [self.front, self.palatal])
        self.assertEqual(self.daughter_forms(), ["ka"])
        item.setCheckState(Qt.CheckState.Checked)
        self.assertTrue(self.front.enabled)
        self.assertEqual(self.item(dialog, 0).text(), "a > e")
        self.assertEqual(self.daughter_forms(), ["se"])

    def test_changes_that_are_off_show_unticked_when_the_dialog_opens(self):
        self.palatal.enabled = False
        dialog = self.dialog()
        item = self.item(dialog, 1)
        self.assertEqual(item.checkState(), Qt.CheckState.Unchecked)
        self.assertEqual(item.foreground().color(), QColor(theme.color("muted")))

    def test_editing_an_off_change_keeps_it_off(self):
        self.front.enabled = False
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        dialog.notation_input.setText("a > i")
        dialog.save_button.click()
        self.assertFalse(self.front.enabled)
        self.assertEqual(self.item(dialog, 0).checkState(), Qt.CheckState.Unchecked)

    def test_dark_mode_recolors_off_changes(self):
        self.front.enabled = False
        dialog = self.dialog()
        theme.mode = "dark"
        theme.apply(app)
        self.assertEqual(self.item(dialog, 0).foreground().color(), QColor(theme.color("muted")))
        self.assertEqual(self.item(dialog, 1).foreground().color(), QColor(theme.color("text")))

if __name__ == "__main__":
    unittest.main()
