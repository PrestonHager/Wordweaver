# test/test_ui_leveling.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog, QWidget

from language_change import Scope
from leveling import DESCRIPTION, Leveling
from sound_change_catalog_dialog import SoundChangeCatalogDialog
from sound_changes_page import SoundChangesPage, change_text
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestLevelingUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p"])
        self.dog = self.proto.lexicon.add("kapa", ["dog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "p > b / a_a")
        self.dialogs: list[QWidget] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()

    def changes_dialog(self) -> SoundChangesPage:
        dialog = SoundChangesPage(self.project, self.daughter)
        self.dialogs.append(dialog)
        return dialog

    def test_adding_one_from_the_catalog(self):
        catalog_dialog = SoundChangeCatalogDialog(available=QSize(100000, 100000))
        self.dialogs.append(catalog_dialog)
        catalog_dialog.pick("Leveling")
        self.assertIn(DESCRIPTION, catalog_dialog.details.text())
        self.assertTrue(catalog_dialog.note.isVisibleTo(catalog_dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        dialog = self.changes_dialog()

        def pick(d: SoundChangeCatalogDialog):
            d.pick("Leveling")
            return QDialog.DialogCode.Accepted
        with mock.patch.object(SoundChangeCatalogDialog, "exec", pick):
            dialog.catalog_button.click()
        changes = self.descents.changes(self.link)
        self.assertEqual(len(changes), 2)
        leveling = changes[1]
        assert isinstance(leveling, Leveling)
        # It's picked, shown with its technical name and plain description, and its notation can't be rewritten or previewed.
        self.assertIs(dialog.selected, leveling)
        item = dialog.list.item(1)
        assert item is not None
        self.assertEqual(item.text(), f"level   Leveling: {DESCRIPTION}")
        self.assertTrue(dialog.notation_input.isReadOnly())
        self.assertFalse(dialog.builder_button.isEnabled())
        self.assertFalse(dialog.preview_button.isEnabled())
        self.assertTrue(dialog.scope_button.isEnabled())
        self.assertTrue(dialog.save_button.isEnabled())
        # Picking a Sound Change makes the notation editable again.
        dialog.list.setCurrentRow(0)
        self.assertFalse(dialog.notation_input.isReadOnly())
        self.assertTrue(dialog.preview_button.isEnabled())

    def test_saving_its_name_scope_and_order(self):
        leveling = self.descents.add_leveling(self.link)
        dialog = self.changes_dialog()
        dialog.list.setCurrentRow(1)
        dialog.name_input.setText("Paradigm leveling")
        dialog.description_input.setText("plurals go regular")
        dialog.save_button.click()
        self.assertEqual((leveling.name, leveling.description, leveling.notation), ("Paradigm leveling", "plurals go regular", "level"))
        self.assertEqual(len(self.descents.changes(self.link)), 2)
        dialog.set_scope(Scope.sporadic([self.dog]))
        self.assertEqual(leveling.scope, Scope.sporadic([self.dog]))
        self.assertIn("Sporadic", change_text(leveling, self.proto))
        dialog.move_change(-1)
        self.assertIs(self.descents.changes(self.link)[0], leveling)

if __name__ == "__main__":
    unittest.main()
