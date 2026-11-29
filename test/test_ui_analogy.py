# test/test_ui_analogy.py
#
# Adding and editing Analogies and Inflection Class Merges in the Sound Changes dialog (#121).

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox

from analogy import Analogy, InflectionClassMerge
from class_change_dialog import ClassChangeDialog
from language_change import ChangeKind, Scope
from sound_change_catalog import ANALOGY, INFLECTION_CLASS_MERGE, LEVELING, catalog
from sound_change_catalog_dialog import SoundChangeCatalogDialog
from sound_changes_dialog import SoundChangesDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

ANALOGY_ENTRY = next(e for e in catalog(None) if e.kind == ANALOGY)
CLASS_MERGE_ENTRY = next(e for e in catalog(None) if e.kind == INFLECTION_CLASS_MERGE)

class TestClassChangesUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "i", "o"])
        grammar = self.proto.grammar
        self.verb = grammar.add_part_of_speech("Verb")
        self.weak = grammar.default_inflection_class(self.verb)
        self.strong = grammar.add_inflection_class(self.verb, "Strong")
        self.mixed = grammar.add_inflection_class(self.verb, "Mixed")
        self.kit = self.proto.lexicon.add("kit", ["cut"])
        grammar.set_part_of_speech(self.kit, self.verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.widgets: list[QDialog] = []

    def tearDown(self):
        for widget in self.widgets:
            widget.deleteLater()

    def dialog(self) -> SoundChangesDialog:
        dialog = SoundChangesDialog(self.project, self.daughter)
        self.widgets.append(dialog)
        return dialog

    def class_dialog(self, kind: ChangeKind, change=None) -> ClassChangeDialog:
        dialog = ClassChangeDialog(self.proto, kind, change, available=QSize(1200, 900))
        self.widgets.append(dialog)
        return dialog

    def test_the_catalog_lists_both_kinds_with_their_names_and_descriptions(self):
        dialog = SoundChangeCatalogDialog()
        self.widgets.append(dialog)
        rows = [dialog.list.topLevelItem(i) for i in range(dialog.list.topLevelItemCount())]
        names = [(row.text(0), row.text(1)) for row in rows if row is not None]
        self.assertIn((ANALOGY_ENTRY.name, ANALOGY_ENTRY.description), names)
        self.assertIn((CLASS_MERGE_ENTRY.name, CLASS_MERGE_ENTRY.description), names)
        self.assertIn(("Leveling", next(e for e in catalog(None) if e.kind == LEVELING).description), names)

    def test_add_an_analogy_from_the_catalog_and_pick_its_scope(self):
        dialog = self.dialog()
        with mock.patch.object(ClassChangeDialog, "exec", return_value=QDialog.DialogCode.Accepted), \
             mock.patch.object(ClassChangeDialog, "model", return_value=self.strong):
            dialog.add_from_catalog(ANALOGY_ENTRY)
        [change] = self.project.descents.changes(self.link)
        assert isinstance(change, Analogy)
        self.assertEqual((change.model, change.name, change.description), (self.strong, ANALOGY_ENTRY.name, ANALOGY_ENTRY.description))
        self.assertIs(dialog.selected, change)
        self.assertTrue(dialog.notation_input.isReadOnly())
        self.assertFalse(dialog.preview_button.isEnabled())
        self.assertTrue(dialog.scope_button.isEnabled())
        dialog.set_scope(Scope.sporadic([self.kit]))
        self.assertIn("Sporadic: 1 Entry", dialog.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]
        # Saving the form only saves the name and description.
        dialog.name_input.setText("Strong Analogy")
        dialog.save_button.click()
        self.assertEqual(change.name, "Strong Analogy")
        self.project.recalculate(self.daughter)
        inherited = next(iter(self.daughter.lexicon))
        self.assertEqual(self.daughter.grammar.inflection_class_of(inherited).name, "Strong")

    def test_cancelling_the_classes_adds_nothing(self):
        dialog = self.dialog()
        with mock.patch.object(ClassChangeDialog, "exec", return_value=QDialog.DialogCode.Rejected):
            dialog.add_from_catalog(CLASS_MERGE_ENTRY)
        self.assertEqual(self.project.descents.changes(self.link), [])

    def test_add_a_merge(self):
        dialog = self.dialog()
        merge = dialog.add_class_change(CLASS_MERGE_ENTRY, [self.mixed, self.strong])
        self.assertIsInstance(merge, InflectionClassMerge)
        self.assertEqual(dialog.list.item(0).text(), f"Mixed → Strong   {CLASS_MERGE_ENTRY.title}")  # pyright: ignore[reportOptionalMemberAccess]
        # A merge takes its whole Class, so it has no Scope to pick.
        self.assertFalse(dialog.scope_button.isEnabled())
        # Classes that can't merge say why.
        self.assertIsNone(dialog.add_class_change(CLASS_MERGE_ENTRY, [self.weak, self.strong]))
        self.assertFalse(dialog.error.isHidden())
        self.assertEqual(len(self.project.descents.changes(self.link)), 1)

    def test_double_clicking_edits_the_classes(self):
        dialog = self.dialog()
        change = dialog.add_class_change(ANALOGY_ENTRY, [self.strong])
        with mock.patch.object(ClassChangeDialog, "exec", return_value=QDialog.DialogCode.Accepted), \
             mock.patch.object(ClassChangeDialog, "model", return_value=self.mixed):
            dialog.list.itemDoubleClicked.emit(dialog.list.item(0))
        assert isinstance(change, Analogy)
        self.assertIs(change.model, self.mixed)
        self.assertEqual(dialog.list.item(0).text(), f"Analogy → Mixed   {ANALOGY_ENTRY.title}")  # pyright: ignore[reportOptionalMemberAccess]

    def test_the_analogy_dialog_picks_any_class(self):
        dialog = self.class_dialog(ChangeKind.ANALOGY)
        self.assertEqual([dialog.model_picker.itemText(i) for i in range(dialog.model_picker.count())],
                         [f"Verb: {self.weak.name}", "Verb: Strong", "Verb: Mixed"])
        self.assertEqual(dialog.name(), ANALOGY_ENTRY.name)
        dialog.model_picker.setCurrentIndex(1)
        self.assertIs(dialog.model(), self.strong)

    def test_the_merge_dialog_only_offers_classes_that_can_go_and_others_of_their_part_of_speech(self):
        dialog = self.class_dialog(ChangeKind.INFLECTION_CLASS_MERGE)
        self.assertEqual([dialog.merged_picker.itemText(i) for i in range(dialog.merged_picker.count())], ["Verb: Strong", "Verb: Mixed"])
        self.assertEqual([dialog.into_picker.itemText(i) for i in range(dialog.into_picker.count())], [f"Verb: {self.weak.name}", "Verb: Mixed"])
        dialog.merged_picker.setCurrentIndex(1)
        self.assertEqual([dialog.into_picker.itemText(i) for i in range(dialog.into_picker.count())], [f"Verb: {self.weak.name}", "Verb: Strong"])
        self.assertIs(dialog.merged(), self.mixed)
        ok = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert ok is not None
        self.assertTrue(ok.isEnabled())

    def test_the_merge_dialog_says_when_nothing_can_merge(self):
        self.proto.grammar.remove_inflection_class(self.strong)
        self.proto.grammar.remove_inflection_class(self.mixed)
        dialog = self.class_dialog(ChangeKind.INFLECTION_CLASS_MERGE)
        ok = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert ok is not None
        self.assertFalse(ok.isEnabled())
        self.assertFalse(dialog.error.isHidden())

    def test_editing_starts_from_the_change(self):
        merge = self.project.descents.add_class_merge(self.link, self.mixed, self.weak, "Merge", "they fall together")
        dialog = self.class_dialog(ChangeKind.INFLECTION_CLASS_MERGE, merge)
        self.assertEqual((dialog.merged(), dialog.into(), dialog.name(), dialog.description()), (self.mixed, self.weak, "Merge", "they fall together"))

if __name__ == "__main__":
    unittest.main()
