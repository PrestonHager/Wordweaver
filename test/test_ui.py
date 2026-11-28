import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from main import App
from lexicon import Form
from phonotactics import ConstraintAtom, ConstraintMode, SyllablePart
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestApp(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["p", "a"])
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def test_welcome_without_project(self):
        window = App(None)
        self.assertIs(window.root.currentWidget(), window.welcome)
        self.assertFalse(window.menu_actions["save"].isEnabled())
        window.deleteLater()

    def test_workspace_with_project(self):
        self.assertIs(self.window.root.currentWidget(), self.window.workspace)
        self.assertIs(self.window.pages.currentWidget(), self.window.overview_page)
        self.assertEqual(self.window.language_picker.currentText(), "Testish")
        self.assertTrue(self.project.is_dirty)

    def test_chart_toggles_inventory(self):
        page = self.window.phonology_page
        self.assertTrue(page.buttons["p"].isChecked())
        # Clicking a chart button adds the sound, and clicking again removes it.
        page.buttons["t"].click()
        self.assertIn("t", self.language.inventory)
        page.buttons["t"].click()
        self.assertNotIn("t", self.language.inventory)
        self.assertEqual(page.count.text(), "2")

    def test_typed_symbol(self):
        page = self.window.phonology_page
        # A mark that isn't a sound shows an error and can't be added.
        page.symbol_input.setText("ʰ")
        self.assertTrue(page.error.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertFalse(page.add_button.isEnabled())
        page.add_symbol()
        self.assertNotIn("ʰ", self.language.inventory)
        # An off-chart sound is added.
        page.symbol_input.setText("ǀ")
        page.add_symbol()
        self.assertIn("ǀ", self.language.inventory)
        self.assertEqual(page.symbol_input.text(), "")

    def test_chip_removes_phoneme(self):
        page = self.window.phonology_page
        chip = page.chips.itemAt(0).widget()
        chip.removed.emit(chip.text)
        self.assertNotIn("p", self.language.inventory)
        self.assertFalse(page.buttons["p"].isChecked())

    def test_card_opens_phonology_for_its_language(self):
        other = self.project.add_language("Other")
        self.window._update_project_view()
        self.window.overview_page.phonology_requested.emit(other)
        self.assertIs(self.window.language, other)
        self.assertIs(self.window.pages.currentWidget(), self.window.phonology_page)
        self.assertTrue(self.window.nav_buttons["phonology"].isChecked())

    def test_lexicon_inventory_change_redraws_phonology(self):
        # A Phoneme added from the Entry editor shows up on the chart without switching Language.
        self.language.inventory.add("t")
        self.window.lexicon_page.inventory_changed.emit()
        self.assertTrue(self.window.phonology_page.buttons["t"].isChecked())
        self.assertEqual(self.window.phonology_page.count.text(), "3")

    def test_dark_theme_applies(self):
        theme.mode = "dark"
        theme.apply(app)
        self.assertTrue(theme.is_dark)
        self.assertEqual(self.window.theme_button.toolTip(), "Switch to light mode")

    def test_phonotactics_page_builds_and_checks(self):
        self.window.nav_buttons["phonotactics"].click()
        page = self.window.phonotactics_page
        self.assertIs(self.window.pages.currentWidget(), page)
        card = page.structures_card
        # First, build (C)V(C) with the label buttons, then add it.
        buttons = {card.labels.itemAt(i).widget().text(): card.labels.itemAt(i).widget() for i in range(card.labels.count())}
        self.assertTrue({"C", "V", "N", "S"} <= buttons.keys())
        card.optional.setChecked(True)
        buttons["C"].click()
        card.optional.setChecked(False)
        buttons["V"].click()
        card.optional.setChecked(True)
        buttons["C"].click()
        self.assertEqual(card.notation_input.text(), "(C)V(C)")
        self.assertEqual(card.preview.parts, {SyllablePart.ONSET: ["(C)"], SyllablePart.NUCLEUS: ["V"], SyllablePart.CODA: ["(C)"]})
        card.add_button.click()
        self.assertEqual([s.notation for s in self.language.phonotactics.syllable_structures], ["(C)V(C)"])
        self.assertEqual(card.count.text(), "1")
        # Then check a Form that fits and one that doesn't.
        page.check_card.form_input.setText("papa")
        self.assertEqual(page.check_card.syllables.text(), "/pa.pa/")
        page.check_card.form_input.setText("ppa")
        self.assertIn("can't be split", page.check_card.result.text())
        # A bad structure shows an error and isn't added.
        card.notation_input.setText("CC")
        card.add_structure()
        self.assertTrue(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(len(self.language.phonotactics.syllable_structures), 1)

    def test_class_label_from_classes_card(self):
        card = self.window.phonology_page.classes_card
        stop = self.language.get_class("Stop")
        card.selected = stop
        card.refresh()
        card.label_input.setText("P")
        card.rename()
        self.assertEqual(stop.label, "P")
        # A label that's taken leaves both the name and label as they were.
        card.name_input.setText("Plosive")
        card.label_input.setText("V")
        card.rename()
        self.assertEqual((stop.name, stop.label), ("Stop", "P"))
        self.assertTrue(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
    def test_lexicon_lists_entries_that_break_the_phonotactics(self):
        self.language.inventory.set_symbols(["p", "t", "a"])
        self.language.phonotactics.add_syllable_structure("CV(C)")
        self.language.lexicon.add(Form.parse("pa"), ["fish"])
        broken = self.language.lexicon.add(Form.parse("pat"), ["bird"])
        self.window.nav_buttons["lexicon"].click()
        page = self.window.lexicon_page
        page.breaking_filter.setChecked(True)
        self.assertEqual(page.lexicon_list.count(), 0)
        # First, ban stops in the Coda from the Phonotactics page, and the Lexicon picks it up.
        constraints = self.window.phonotactics_page.constraints_card
        constraints.add_atom("S", True)
        constraints.part.setCurrentIndex(constraints.part.findData(SyllablePart.CODA))
        constraints.add_constraint()
        self.assertEqual(page.lexicon_list.count(), 1)
        item = page.lexicon_list.item(0)
        self.assertIn("/pat/", item.text())
        self.assertIn("⚠", item.text())
        self.assertIn("syllable 1", item.toolTip())
        # Then open it in the Entry editor, without showing the dialog.
        page.lexicon_list.setCurrentItem(item)
        with mock.patch("lexicon_page.EntryEditor") as editor:
            editor.return_value.added_phonemes = []
            page.edit_entry()
        self.assertIs(editor.call_args.args[1], broken)
        # Finally, removing the constraint clears the list again.
        constraints.list.setCurrentRow(0)
        constraints.remove_constraint()
        self.assertEqual(page.lexicon_list.count(), 0)

    def test_switch_a_constraint_off_from_the_card(self):
        self.language.inventory.set_symbols(["p", "t", "a"])
        self.language.phonotactics.add_syllable_structure("CV(C)")
        self.language.lexicon.add(Form.parse("pat"), ["bird"])
        self.project.save(os.path.join(self.temp_dir(), "test.wwproj"))
        self.window.nav_buttons["lexicon"].click()
        lexicon = self.window.lexicon_page
        lexicon.breaking_filter.setChecked(True)
        phonotactics_page = self.window.phonotactics_page
        changes = []
        phonotactics_page.rules_changed.connect(lambda: changes.append(True))
        # First, ban stops in the Coda, which starts on.
        constraints = phonotactics_page.constraints_card
        constraints.add_atom("S", True)
        constraints.part.setCurrentIndex(constraints.part.findData(SyllablePart.CODA))
        constraints.add_constraint()
        constraint = self.language.phonotactics.constraints[0]
        item = constraints.list.item(0)
        assert item is not None
        self.assertEqual(item.checkState(), Qt.CheckState.Checked)
        self.assertNotIn("(off)", item.text())
        self.assertEqual(lexicon.lexicon_list.count(), 1)
        check = phonotactics_page.check_card
        check.form_input.setText("pat")
        check.check()
        self.assertIn("breaks", check.result.text())
        # Now untick it. It stays listed, greyed out, and the Form passes.
        changes.clear()
        item.setCheckState(Qt.CheckState.Unchecked)
        self.assertFalse(constraint.enabled)
        self.assertEqual(constraints.list.count(), 1)
        self.assertIn("(off)", constraints.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(changes, [True])
        self.assertTrue(self.project.is_dirty)
        self.assertEqual(self.language.phonotactics.check("pat"), [])
        self.assertEqual(check.result.text(), "Fits the Phonotactics.")
        self.assertEqual(lexicon.lexicon_list.count(), 0)
        # Then tick it again, and it's back on.
        constraints.list.item(0).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertTrue(constraint.enabled)
        self.assertEqual(lexicon.lexicon_list.count(), 1)

    def test_add_a_place_match_from_the_card(self):
        self.language.inventory.set_symbols(["p", "t", "m", "n", "a"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        self.window.nav_buttons["phonotactics"].click()
        page = self.window.phonotactics_page
        constraints = page.constraints_card
        # The match row only shows once you pick that mode.
        self.assertFalse(constraints.match_box.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        constraints.mode.setCurrentIndex(constraints.mode.findData(ConstraintMode.MATCH))
        self.assertTrue(constraints.match_box.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(constraints.across.text(), "In the next syllable")
        # First, a match needs exactly one first spot.
        constraints.add_constraint()
        self.assertTrue(constraints.error.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(self.language.phonotactics.constraints, [])
        # Now add a Coda Nasal that matches the place of the next Onset.
        constraints.add_atom("N", True)
        constraints.part.setCurrentIndex(constraints.part.findData(SyllablePart.CODA))
        self.assertEqual(constraints.target_part.currentData(), SyllablePart.ONSET)
        self.assertEqual(constraints.target.currentText(), "Any Phoneme")
        constraints.add_constraint()
        self.assertFalse(constraints.error.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(constraints.list.item(0).text(), "Coda Nasal matches place of next Onset")  # pyright: ignore[reportOptionalMemberAccess]
        # Then the Form check flags /anpa/ and passes /ampa/.
        check = page.check_card
        check.form_input.setText("anpa")
        check.check()
        self.assertIn("Coda Nasal matches place of next Onset, in syllable 1, /an/", check.result.text())
        check.form_input.setText("ampa")
        check.check()
        self.assertEqual(check.result.text(), "Fits the Phonotactics.")
        # A target from the list goes on the rule too.
        constraints.add_atom("m", False)
        constraints.target.setCurrentIndex(constraints.target.findText("Stop"))
        constraints.add_constraint()
        self.assertEqual(constraints.list.item(1).text(), "Coda m matches place of Stop in next Onset")  # pyright: ignore[reportOptionalMemberAccess]
        # Finally, removing it takes it out of the list.
        constraints.list.setCurrentRow(0)
        constraints.remove_constraint()
        self.assertEqual(len(self.language.phonotactics.constraints), 1)
        self.assertEqual(self.language.phonotactics.check("anpa"), [])

    def temp_dir(self) -> str:
        # Save somewhere that goes away after the test, so we can check the Project gets marked dirty.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return folder.name

if __name__ == "__main__":
    unittest.main()
