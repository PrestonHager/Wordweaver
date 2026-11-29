# test/test_ui_word_order_shift.py
# Adding and editing Word Order Shifts in the Sound Changes dialog, and the report on carried Texts (#124).

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QApplication, QDialog

from grammar import WordOrder
from recalculation_report_dialog import RecalculationReportDialog, report_summary
from sound_change_catalog import catalog
from sound_changes_dialog import SoundChangesDialog
from texts import PunctuationToken, WordToken
from theme import theme
from word_order_shift import WordOrderShift, add_word_order_shift
from word_order_shift_dialog import WordOrderShiftDialog
from wordweaver_project import LanguageKind, Project

app = QApplication.instance() or QApplication([])

class TestWordOrderShiftUI(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["k", "a", "t", "o", "m", "n"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("noun")
        self.verb = grammar.add_part_of_speech("verb")
        self.action = grammar.add_part_of_speech("action")
        self.dog = self.proto.lexicon.add("kato", ["dog"])
        self.cat = self.proto.lexicon.add("mato", ["cat"])
        self.sees = self.proto.lexicon.add("nama", ["see"])
        grammar.set_part_of_speech(self.dog, self.noun)
        grammar.set_part_of_speech(self.cat, self.noun)
        grammar.set_part_of_speech(self.sees, self.verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.widgets: list[QDialog] = []

    def tearDown(self):
        for widget in self.widgets:
            widget.deleteLater()

    def dialog(self) -> SoundChangesDialog:
        dialog = SoundChangesDialog(self.project, self.daughter)
        self.widgets.append(dialog)
        return dialog

    def add_action(self, dialog: SoundChangesDialog):
        # The Add menu's item for a Word Order Shift, which opens its dialog.
        return next(action for action in dialog.add_menu.actions() if action.text() == "Word Order Shift…")

    def checked(self, checklist) -> list[str]:
        items = (checklist.item(i) for i in range(checklist.count()))
        return [item.text() for item in items if item is not None and item.checkState() == Qt.CheckState.Checked]

    def test_the_shift_dialog_starts_from_the_links_word_order(self):
        dialog = WordOrderShiftDialog(self.proto, WordOrder.SOV)
        self.widgets.append(dialog)
        self.assertEqual(dialog.orders(), (WordOrder.SOV, WordOrder.SVO))
        self.assertEqual(self.checked(dialog.verbs), ["verb"])
        self.assertEqual(self.checked(dialog.nouns), ["noun"])
        self.assertIn("so it runs", dialog.hint.text())
        # One from another order says it won't run, and the same order twice can't be OK'd.
        dialog.old_order.setCurrentIndex(dialog.old_order.findData(int(WordOrder.VSO)))
        self.assertIn("won't do anything", dialog.hint.text())
        dialog.new_order.setCurrentIndex(dialog.new_order.findData(int(WordOrder.VSO)))
        ok = dialog.buttons.button(dialog.buttons.StandardButton.Ok)
        assert ok is not None
        self.assertFalse(ok.isEnabled())
        self.assertFalse(dialog.error.isHidden())

    def test_add_and_edit_a_shift_from_the_changes_dialog(self):
        dialog = self.dialog()

        def fill(shift_dialog: WordOrderShiftDialog):
            shift_dialog.name_input.setText("Verb fronting")
            shift_dialog.verbs.item(2).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
            return QDialog.DialogCode.Accepted

        with mock.patch.object(WordOrderShiftDialog, "exec", new=fill):
            self.add_action(dialog).trigger()
        [change] = self.descents.changes(self.link)
        assert isinstance(change, WordOrderShift)
        self.assertEqual((change.notation, change.name), ("SOV > SVO", "Verb fronting"))
        self.assertEqual(change.verbs, {self.verb, self.action})
        self.assertIs(dialog.selected, change)
        # The Add menu goes through the catalog entry, so the plain description starts as the catalog's.
        self.assertEqual(dialog.list.item(0).text(), "SOV > SVO   Verb fronting: the usual order of subject, verb, and object changes")  # pyright: ignore[reportOptionalMemberAccess]
        # Picked, it's edited in its own dialog, so Build becomes Edit, and it has no Scope, notation, or Preview.
        self.assertEqual(dialog.builder_button.text(), "Edit")
        self.assertFalse(dialog.scope_button.isEnabled())
        self.assertTrue(dialog.notation_input.isReadOnly())
        self.assertFalse(dialog.preview_button.isEnabled())
        self.assertIn("whole Language", dialog.scope_label.text())

        def edit(shift_dialog: WordOrderShiftDialog):
            self.assertEqual(shift_dialog.orders(), (WordOrder.SOV, WordOrder.SVO))
            shift_dialog.new_order.setCurrentIndex(shift_dialog.new_order.findData(int(WordOrder.VSO)))
            return QDialog.DialogCode.Accepted

        with mock.patch.object(WordOrderShiftDialog, "exec", new=edit):
            dialog.builder_button.click()
        self.assertEqual(change.notation, "SOV > VSO")
        self.assertEqual(len(self.descents.changes(self.link)), 1)
        # Its name and description save from the form like any Change's.
        dialog.description_input.setText("the verb goes first")
        dialog.save_button.click()
        self.assertEqual(change.description, "the verb goes first")
        # Picking nothing puts the form back for Sound Changes.
        dialog._refresh(None)
        self.assertFalse(dialog.notation_input.isReadOnly())
        self.assertEqual(dialog.builder_button.text(), "Build")

    def test_cancelling_adds_nothing(self):
        dialog = self.dialog()
        with mock.patch.object(WordOrderShiftDialog, "exec", return_value=QDialog.DialogCode.Rejected):
            self.add_action(dialog).trigger()
        self.assertEqual(self.descents.changes(self.link), [])

    def test_the_catalog_opens_its_dialog_with_its_name(self):
        dialog = self.dialog()

        def accept(shift_dialog: WordOrderShiftDialog):
            self.assertEqual(shift_dialog.name_input.text(), "Word Order Shift")
            return QDialog.DialogCode.Accepted

        with mock.patch.object(WordOrderShiftDialog, "exec", new=accept):
            dialog.add_from_catalog(next(entry for entry in catalog(None) if entry.name == "Word Order Shift"))
        [change] = self.descents.changes(self.link)
        assert isinstance(change, WordOrderShift)
        self.assertIs(dialog.selected, change)

    def test_the_report_says_what_was_reordered_and_left(self):
        story = self.proto.texts.add("Story")
        story.add_sentence([WordToken(self.dog.id), WordToken(self.cat.id), WordToken(self.sees.id), PunctuationToken(".")])
        story.add_sentence([WordToken(self.dog.id), WordToken(self.cat.id)])
        self.proto.texts.set_carried(story)
        add_word_order_shift(self.descents, self.link, WordOrder.SOV, WordOrder.SVO)
        report = self.project.recalculate(self.daughter)
        summary = report_summary(self.daughter, report)
        self.assertIn("1 carried Text rebuilt. 1 was put in the new Word Order.", summary)
        self.assertIn("1 carried Sentence keeps the old Word Order", summary)
        dialog = RecalculationReportDialog(self.daughter, report, available=QSize(1200, 900))
        self.widgets.append(dialog)
        groups = [dialog.tree.topLevelItem(i) for i in range(dialog.tree.topLevelItemCount())]
        group = next(g for g in groups if g is not None and g.text(0).startswith("Sentences in the old Word Order"))
        self.assertEqual(group.child(0).text(0), "kato mato")  # pyright: ignore[reportOptionalMemberAccess]
        # Still listed when nothing else changed.
        again = self.project.recalculate(self.daughter)
        self.assertIn("1 carried Sentence keeps the old Word Order", report_summary(self.daughter, again))

if __name__ == '__main__':
    unittest.main()
