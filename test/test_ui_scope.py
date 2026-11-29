# test/test_ui_scope.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QApplication, QListWidget

from language_change import REGULAR, Scope, ScopeKind
from scope_dialog import ScopeDialog, scope_text
from sound_changes_dialog import SoundChangesDialog, change_text
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

def rows(checklist: QListWidget) -> list[str]:
    return [item.text() for item in (checklist.item(i) for i in range(checklist.count())) if item is not None]

def check(checklist: QListWidget, text: str, checked: bool=True):
    item = next(item for item in (checklist.item(i) for i in range(checklist.count())) if item is not None and item.text() == text)
    item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)

def checked(checklist: QListWidget) -> list[str]:
    items = (checklist.item(i) for i in range(checklist.count()))
    return [item.text() for item in items if item is not None and item.checkState() == Qt.CheckState.Checked]

class TestScopeUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["b", "r", "i", "d", "k", "a", "t"])
        self.verb = self.proto.grammar.add_part_of_speech("verb")
        self.strong = self.proto.grammar.add_inflection_class(self.verb, "strong")
        self.old = self.project.tags.add("old")
        self.brid = self.proto.lexicon.add("brid", ["bird"])
        self.kita = self.proto.lexicon.add("kita", ["sing"])
        self.proto.grammar.set_part_of_speech(self.kita, self.verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.dialogs: list = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()

    def scope_dialog(self, scope: Scope=REGULAR) -> ScopeDialog:
        dialog = ScopeDialog(self.proto, scope, available=QSize(1280, 800))
        self.dialogs.append(dialog)
        return dialog

    def test_lists_the_parents_entries_and_filters(self):
        dialog = self.scope_dialog()
        self.assertTrue(dialog.regular_button.isChecked())
        self.assertEqual(rows(dialog.entries), ["/brid/ 'bird'", "/kita/ 'sing'"])
        self.assertEqual(rows(dialog.parts_of_speech), ["verb"])
        self.assertEqual(rows(dialog.inflection_classes), ["verb: Default", "verb: strong"])
        self.assertEqual(rows(dialog.tags), ["old"])
        # Entries are only picked for a Sporadic Change.
        self.assertFalse(dialog.entries.isEnabled())
        self.assertEqual(dialog.scope(), REGULAR)

    def test_picking_a_sporadic_scope(self):
        dialog = self.scope_dialog()
        dialog.sporadic_button.setChecked(True)
        self.assertTrue(dialog.entries.isEnabled())
        check(dialog.entries, "/brid/ 'bird'")
        check(dialog.tags, "old")
        scope = dialog.scope()
        self.assertIs(scope.kind, ScopeKind.SPORADIC)
        self.assertEqual(scope.entry_ids, {self.brid.id})
        self.assertEqual(scope.tags, {self.old})
        # Switching back to Regular drops the picked Entries but keeps the filters.
        dialog.regular_button.setChecked(True)
        self.assertEqual(dialog.scope(), Scope.regular(tags=[self.old]))

    def test_picking_filters(self):
        dialog = self.scope_dialog()
        check(dialog.parts_of_speech, "verb")
        check(dialog.inflection_classes, "verb: strong")
        self.assertEqual(dialog.scope(), Scope.regular([self.verb], [self.strong]))

    def test_opens_with_the_changes_scope(self):
        dialog = self.scope_dialog(Scope.sporadic([self.kita], parts_of_speech=[self.verb]))
        self.assertTrue(dialog.sporadic_button.isChecked())
        self.assertEqual(checked(dialog.entries), ["/kita/ 'sing'"])
        self.assertEqual(checked(dialog.parts_of_speech), ["verb"])
        self.assertEqual(checked(dialog.tags), [])

    def test_search_hides_other_entries(self):
        dialog = self.scope_dialog(Scope.sporadic([]))
        dialog.search.setText("bird")
        visible = [item.text() for item in (dialog.entries.item(i) for i in range(dialog.entries.count())) if item is not None and not item.isHidden()]
        self.assertEqual(visible, ["/brid/ 'bird'"])

    def test_empty_sections_say_so(self):
        other = self.project.add_language("Other")
        dialog = ScopeDialog(other, REGULAR, available=QSize(1280, 800))
        self.dialogs.append(dialog)
        self.assertFalse(dialog.parts_of_speech.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def test_short_screen_scrolls_and_keeps_the_buttons(self):
        dialog = ScopeDialog(self.proto, REGULAR, available=QSize(100000, 100000))
        self.dialogs.append(dialog)
        natural = dialog.size()
        available = QSize(natural.width() + 40, natural.height() // 2)
        dialog = ScopeDialog(self.proto, REGULAR, available=available)
        self.dialogs.append(dialog)
        dialog.show()
        app.processEvents()
        self.assertTrue(dialog.body.is_capped())
        self.assertLessEqual(dialog.height(), available.height())
        self.assertTrue(dialog.rect().contains(dialog.buttons.geometry()))
        dialog.close()

    def test_scope_text(self):
        self.assertEqual(scope_text(REGULAR, self.proto), "Regular")
        self.assertEqual(scope_text(Scope.sporadic([self.brid]), self.proto), "Sporadic: 1 Entry")
        self.assertEqual(scope_text(Scope.sporadic([self.brid, self.kita], [self.verb], [self.strong], [self.old]), self.proto),
                         "Sporadic: 2 Entries · verb · verb: strong · tagged old")

    def test_the_changes_list_shows_each_scope(self):
        plain = self.project.descents.add_sound_change(self.link, "i > e")
        sporadic = self.project.descents.add_sound_change(self.link, "r > ir / b_i", "Metathesis")
        self.project.descents.set_scope(sporadic, Scope.sporadic([self.brid]))
        self.assertEqual(change_text(plain, self.proto), "i > e")
        self.assertEqual(change_text(sporadic, self.proto), "r > ir / b_i   Metathesis   [Sporadic: 1 Entry]")
        dialog = SoundChangesDialog(self.project, self.daughter)
        self.dialogs.append(dialog)
        self.assertEqual(rows(dialog.list), ["i > e", "r > ir / b_i   Metathesis   [Sporadic: 1 Entry]"])
        dialog.list.setCurrentRow(0)
        self.assertEqual(dialog.scope_label.text(), "Scope: Regular")

    def test_the_scope_button_sets_the_picked_changes_scope(self):
        dialog = SoundChangesDialog(self.project, self.daughter)
        self.dialogs.append(dialog)
        # There's nothing to scope until a Change is added.
        self.assertFalse(dialog.scope_button.isEnabled())
        dialog.notation_input.setText("i > e")
        dialog.add_button.click()
        [change] = self.project.descents.changes(self.link)
        self.assertTrue(dialog.scope_button.isEnabled())

        def pick_sporadic(scope_dialog: ScopeDialog):
            scope_dialog.sporadic_button.setChecked(True)
            check(scope_dialog.entries, "/kita/ 'sing'")
            return ScopeDialog.DialogCode.Accepted

        with mock.patch.object(ScopeDialog, "exec", pick_sporadic):
            dialog.scope_button.click()
        self.assertEqual(change.scope, Scope.sporadic([self.kita]))
        self.assertEqual(dialog.scope_label.text(), "Scope: Sporadic: 1 Entry")
        self.assertEqual(rows(dialog.list), ["i > e   [Sporadic: 1 Entry]"])
        # Cancelling leaves it alone.
        with mock.patch.object(ScopeDialog, "exec", lambda d: ScopeDialog.DialogCode.Rejected):
            dialog.scope_button.click()
        self.assertEqual(change.scope, Scope.sporadic([self.kita]))
        self.project.recalculate(self.daughter)
        self.assertEqual([str(e.form) for e in self.daughter.lexicon], ["brid", "keta"])

if __name__ == "__main__":
    unittest.main()
