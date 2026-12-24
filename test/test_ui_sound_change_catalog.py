# test/test_ui_sound_change_catalog.py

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

from sound_change_catalog import catalog
from sound_change_catalog_dialog import SoundChangeCatalogDialog
from sound_changes_page import SoundChangesPage
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSoundChangeCatalogUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p"])
        self.proto.lexicon.add("kapa", ["dog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.dialogs: list[QWidget] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()

    def changes_dialog(self) -> SoundChangesPage:
        dialog = SoundChangesPage(self.project, self.daughter)
        self.dialogs.append(dialog)
        return dialog

    def catalog_dialog(self) -> SoundChangeCatalogDialog:
        dialog = SoundChangeCatalogDialog(available=QSize(100000, 100000))
        self.dialogs.append(dialog)
        return dialog

    def test_lists_names_and_plain_descriptions_side_by_side(self):
        dialog = self.catalog_dialog()
        entries = catalog(None)
        self.assertEqual(dialog.list.topLevelItemCount(), len(entries))
        rows = [dialog.list.topLevelItem(i) for i in range(dialog.list.topLevelItemCount())]
        self.assertEqual([(row.text(0), row.text(1), row.text(2)) for row in rows if row is not None],
                         [(e.name, e.description, e.template) for e in entries])
        # Nothing's picked at first, so there's nothing to add.
        self.assertIsNone(dialog.picked)
        self.assertFalse(dialog.add_button.isEnabled())

    def test_picking_shows_the_template_example_and_note(self):
        dialog = self.catalog_dialog()
        dialog.pick("Lenition")
        self.assertEqual(dialog.picked, next(e for e in catalog() if e.name == "Lenition"))
        self.assertTrue(dialog.add_button.isEnabled())
        self.assertIn("Lenition: a sound softens", dialog.details.text())
        self.assertIn("p > b / V_V", dialog.details.text())
        self.assertIn("/lupu/ becomes /lubu/", dialog.details.text())
        self.assertFalse(dialog.note.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        dialog.pick("Tonogenesis")
        self.assertTrue(dialog.note.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertIn("Syllable Structures", dialog.note.text())

    def test_add_accepts_only_with_a_pick(self):
        dialog = self.catalog_dialog()
        dialog.accept()
        self.assertEqual(dialog.result(), 0)
        dialog.pick("Merger")
        dialog.add_button.click()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)

    def test_picking_from_the_catalog_adds_a_change_ready_to_edit(self):
        dialog = self.changes_dialog()

        def pick_lenition(catalog_dialog: SoundChangeCatalogDialog):
            catalog_dialog.pick("Lenition")
            catalog_dialog.add_button.click()
            return catalog_dialog.result()

        with mock.patch.object(SoundChangeCatalogDialog, "exec", pick_lenition):
            dialog.catalog_button.click()
        [change] = self.project.descents.changes(self.link)
        self.assertEqual((change.notation, change.name, change.description), ("p > b / V_V", "Lenition", "a sound softens"))
        # The list shows the name and description, and the new Change is picked, so you can adjust it right away.
        self.assertEqual(dialog.list.item(0).text(), "p > b / V_V   Lenition: a sound softens")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIs(dialog.selected, change)
        dialog.notation_input.setText("k > g / V_V")
        dialog.save_button.click()
        self.assertEqual((change.notation, change.name), ("k > g / V_V", "Lenition"))

    def test_cancelling_the_catalog_adds_nothing(self):
        dialog = self.changes_dialog()
        with mock.patch.object(SoundChangeCatalogDialog, "exec", lambda d: QDialog.DialogCode.Rejected):
            dialog.catalog_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [])

    def test_chain_shift_adds_every_change_in_order(self):
        dialog = self.changes_dialog()
        dialog.add_from_catalog(next(e for e in catalog() if e.name == "Chain shift"))
        self.assertEqual([c.notation for c in self.project.descents.changes(self.link)], ["e > i", "ɛ > e", "a > ɛ"])
        self.assertEqual(dialog.list.count(), 3)
        self.assertEqual(dialog.list.currentRow(), 0)

    def test_a_template_that_doesnt_fit_goes_in_the_form(self):
        # The parent has no Class labelled V, so the template can't be read there.
        next(c for c in self.proto.classes if c.label == "V").label = ""
        dialog = self.changes_dialog()
        dialog.add_from_catalog(next(e for e in catalog() if e.name == "Lenition"))
        self.assertEqual(self.project.descents.changes(self.link), [])
        self.assertEqual((dialog.notation_input.text(), dialog.name_input.text(), dialog.description_input.text()),
                         ("p > b / V_V", "Lenition", "a sound softens"))
        self.assertTrue(dialog.error.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertIn("V", dialog.error.text())
        # Fixing it and adding it keeps the catalog's name and description.
        dialog.notation_input.setText("p > b / a_a")
        dialog.add_button.click()
        [change] = self.project.descents.changes(self.link)
        self.assertEqual((change.notation, change.name, change.description), ("p > b / a_a", "Lenition", "a sound softens"))

if __name__ == "__main__":
    unittest.main()
