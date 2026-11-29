# test/test_ui_polysemy.py
#
# The split and merger editors, and the Changes dialog's Semantic menu for them (#117).

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog

from language_change import ChangeKind
from polysemy import SemanticMerger, SemanticSplit
from polysemy_dialog import STAYS, MergerDialog, SplitDialog, polysemy_text
from sound_change_catalog import catalog
from sound_changes_dialog import SoundChangesDialog
from stages_dialog import StagesDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

BIG = QSize(100000, 100000)

class TestPolysemyUI(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "b", "n"])
        lexicon = self.proto.lexicon
        self.banka = lexicon.add("banka", ["shore"])
        lexicon.add_definition(self.banka, ["bench"])
        lexicon.add_definition(self.banka, ["heap"])
        self.kata = lexicon.add("kata", ["hound"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)
        self.dialogs: list[QDialog] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()

    def keep(self, dialog):
        self.dialogs.append(dialog)
        return dialog

    def answering(self, dialog: SoundChangesDialog, answer):
        # Open the changes dialog's split and merger editors without showing them: each one is answered by `answer` instead.
        make = dialog.polysemy_dialog
        def made(*args, **kwargs):
            editor = make(*args, **kwargs)
            if editor is not None:
                self.dialogs.append(editor)
                editor.exec = lambda: answer(editor)  # pyright: ignore[reportAttributeAccessIssue]
            return editor
        return mock.patch.object(dialog, "polysemy_dialog", side_effect=made)

    def test_the_semantic_menu_ends_with_split_and_merger(self):
        dialog = self.keep(SoundChangesDialog(self.project, self.daughter))
        texts = [action.text() for action in dialog.semantic_menu.actions()]
        # They're in the Add menu's Semantic Change submenu, after the six named kinds.
        self.assertEqual(texts[-2:], ["Semantic split: a word with several meanings becomes separate words…",
                                      "Semantic merger: two of a word's meanings become one…"])
        self.assertEqual(f"{polysemy_text(ChangeKind.SEMANTIC_MERGER)}…", texts[-1])

    def test_the_split_editor_only_offers_polysemous_entries(self):
        editor = self.keep(SplitDialog(self.project, self.link, available=BIG))
        self.assertEqual(editor.entries, [self.banka])
        self.assertEqual(editor.table.rowCount(), 3)
        # The last Definition splits off by default.
        self.assertEqual([p.currentText() for p in editor.pickers], [STAYS, STAYS, "New Entry 1"])
        self.assertEqual(editor.groups(), [[2]])

    def test_adding_a_split_from_the_menu(self):
        dialog = self.keep(SoundChangesDialog(self.project, self.daughter))
        def pick(editor: SplitDialog) -> int:
            self.assertIsInstance(editor, SplitDialog)
            editor.goes_to(1, 2)
            editor.goes_to(2, 2)
            editor.accept()
            return editor.result()
        with self.answering(dialog, pick):
            dialog.semantic_menu.actions()[-2].trigger()
        [change] = self.descents.changes(self.link)
        assert isinstance(change, SemanticSplit)
        # New Entry numbers no Definition went to are left out, so this is one new Entry.
        self.assertEqual((change.entry_id, change.groups), (self.banka.id, ((1, 2),)))
        self.assertIs(dialog.selected, change)
        self.assertTrue(dialog.notation_input.isReadOnly())
        # Build becomes Edit, which opens the split's editor.
        self.assertEqual(dialog.builder_button.text(), "Edit")
        self.assertTrue(dialog.builder_button.isEnabled())

    def test_editing_a_split_fills_it_in_and_saves_it(self):
        change = self.descents.add_split(self.link, self.banka, [[1], [2]])
        editor = self.keep(SplitDialog(self.project, self.link, change, available=BIG))
        self.assertEqual(editor.groups(), [[1], [2]])
        editor.goes_to(1, 0)
        editor.accept()
        self.assertEqual(change.groups, ((2,),))

    def test_a_split_that_takes_everything_is_refused(self):
        editor = self.keep(SplitDialog(self.project, self.link, available=BIG))
        for position in range(3):
            editor.goes_to(position, 1)
        editor.accept()
        self.assertFalse(editor.error.isHidden())
        self.assertIn("at least one", editor.error.text())
        self.assertEqual(self.descents.changes(self.link), [])

    def test_a_split_with_nothing_to_split_says_so(self):
        self.proto.lexicon.remove(self.banka)
        editor = self.keep(SplitDialog(self.project, self.link, available=BIG))
        self.assertFalse(editor.empty.isHidden())
        editor.accept()
        self.assertIn("Pick an Entry", editor.error.text())

    def test_the_merger_editor_adds_and_edits(self):
        editor = self.keep(MergerDialog(self.project, self.link, available=BIG))
        self.assertEqual((editor.first_input.value(), editor.second_input.value()), (1, 2))
        editor.accept()
        [change] = self.descents.changes(self.link)
        assert isinstance(change, SemanticMerger)
        editor = self.keep(MergerDialog(self.project, self.link, change, available=BIG))
        editor.second_input.setValue(3)
        editor.accept()
        self.assertEqual((change.first, change.second), (0, 2))
        editor = self.keep(MergerDialog(self.project, self.link, change, available=BIG))
        editor.second_input.setValue(1)
        editor.accept()
        self.assertFalse(editor.error.isHidden())
        self.assertEqual(change.second, 2)

    def test_edit_opens_the_picked_merger(self):
        change = self.descents.add_merger(self.link)
        dialog = self.keep(SoundChangesDialog(self.project, self.daughter))
        dialog._refresh(change)
        opened = []
        def answer(editor) -> int:
            opened.append(editor)
            return QDialog.DialogCode.Rejected
        with self.answering(dialog, answer):
            dialog.builder_button.click()
        [editor] = opened
        self.assertIsInstance(editor, MergerDialog)
        self.assertIs(editor.change, change)

    def test_the_catalog_opens_the_editor(self):
        dialog = self.keep(SoundChangesDialog(self.project, self.daughter))
        opened = []
        def answer(editor) -> int:
            opened.append(type(editor))
            return QDialog.DialogCode.Rejected
        with self.answering(dialog, answer):
            for kind in (ChangeKind.SEMANTIC_SPLIT, ChangeKind.SEMANTIC_MERGER):
                dialog.add_from_catalog(catalog(kind)[0])
        self.assertEqual(opened, [SplitDialog, MergerDialog])
        self.assertEqual(self.descents.changes(self.link), [])

    def test_preview_lists_the_split_entry(self):
        editor = self.keep(SplitDialog(self.project, self.link, available=BIG))
        shown = []
        with mock.patch("polysemy_dialog.PreviewDialog.exec", new=lambda d: shown.append(self.keep(d)) or 0):
            editor.preview()
        self.assertEqual(len(shown), 1)
        self.assertEqual(self.descents.preview_new_change(self.link, editor.candidate())[0].entry, self.banka)

    def test_a_stage_lists_the_split_entries(self):
        self.descents.add_split(self.link, self.banka, [[1]])
        self.descents.add_stage(self.link, "Late Test", 1)
        dialog = self.keep(StagesDialog(self.project, self.daughter))
        # The list has the split, then the Stage after it.
        dialog.list.setCurrentRow(1)
        texts = [dialog.table.item(row, 0).text() for row in range(dialog.table.rowCount())]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(len(texts), 3)
        self.assertTrue(texts[-1].startswith("bench"))
        self.assertIn("Split off", dialog.table.item(2, 0).toolTip())  # pyright: ignore[reportOptionalMemberAccess]

if __name__ == "__main__":
    unittest.main()
