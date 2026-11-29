# test/test_ui_semantic_changes.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog, QPushButton

from change_preview_dialog import PreviewDialog, TraceDialog
from language_change import Scope
from lexicon import ConceptReference
from recalculation_report_dialog import RecalculationReportDialog, meaning_rows, report_summary
from semantic_change import SemanticChange, SemanticKind
from semantic_change_dialog import CLEAR, KEEP, LINK, SemanticChangeDialog, kind_text
from sound_change_catalog import catalog
from sound_change_catalog_dialog import SoundChangeCatalogDialog
from sound_changes_page import SoundChangesPage, change_text
from stages_dialog import StagesDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

DOG = ConceptReference.parse("oewn:oewn-02084071-n")

class TestSemanticChangesUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p", "s", "i", "n", "u"])
        self.kata = self.proto.lexicon.add("kata", ["hound"])
        self.sinu = self.proto.lexicon.add("sinu", ["foolish"])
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

    def changes_dialog(self) -> SoundChangesPage:
        return self.keep(SoundChangesPage(self.project, self.daughter))

    def editor(self, change: SemanticChange | None=None, kind: SemanticKind=SemanticKind.BROADENING) -> SemanticChangeDialog:
        return self.keep(SemanticChangeDialog(self.project, self.link, change, kind, available=QSize(100000, 100000)))

    def answering(self, dialog: SoundChangesPage, answer):
        # Open the Sound Changes page's Semantic Change editors without showing them: each one is answered by `answer` instead.
        make = dialog.semantic_dialog
        def made(*args, **kwargs):
            editor = make(*args, **kwargs)
            if editor is not None:
                self.dialogs.append(editor)
                editor.exec = lambda: answer(editor)  # pyright: ignore[reportAttributeAccessIssue]
            return editor
        return mock.patch.object(dialog, "semantic_dialog", side_effect=made)

    def broadening(self) -> SemanticChange:
        change = self.descents.add_semantic_change(self.link, SemanticKind.BROADENING, ["dog"])
        self.descents.set_scope(change, Scope.sporadic([self.kata]))
        return change

    def test_the_semantic_menu_lists_each_kind_with_its_plain_description(self):
        dialog = self.changes_dialog()
        texts = [action.text() for action in dialog.semantic_menu.actions()]
        # The six named kinds, then the two for Polysemy after a separator (test_ui_polysemy.py).
        self.assertEqual(texts[:len(SemanticKind)], [kind_text(kind) for kind in SemanticKind])
        self.assertEqual(texts[0], "Broadening: a word's meaning gets wider")
        # It's in the Add menu next to the notation box, with the other kinds that aren't typed.
        self.assertIs(dialog.add_menu_button.menu(), dialog.add_menu)
        self.assertIn(dialog.semantic_menu.menuAction(), dialog.add_menu.actions())

    def test_adding_one_from_the_menu_opens_its_editor(self):
        dialog = self.changes_dialog()
        def write(editor: SemanticChangeDialog) -> int:
            self.assertIs(editor.kind, SemanticKind.AMELIORATION)
            editor.glosses_input.setText("nice; kind")
            editor.accept()
            return editor.result()
        with self.answering(dialog, write):
            dialog.semantic_menu.actions()[2].trigger()
        [change] = self.descents.changes(self.link)
        assert isinstance(change, SemanticChange)
        self.assertEqual((change.semantic_kind, change.definition.glosses), (SemanticKind.AMELIORATION, ("nice", "kind")))
        self.assertIs(dialog.selected, change)
        self.assertEqual(change_text(change), "Definition 1 → 'nice; kind'   Amelioration: a word's meaning gets nicer")

    def test_picking_one_swaps_the_notation_tools_for_its_editor(self):
        change = self.broadening()
        self.descents.add_sound_change(self.link, "k > t")
        dialog = self.changes_dialog()
        dialog.show()
        dialog.list.setCurrentRow(0)
        self.assertIs(dialog.selected, change)
        self.assertTrue(dialog.notation_input.isReadOnly())
        self.assertEqual(dialog.notation_input.text(), "Definition 1 → 'dog'")
        # Build becomes Edit, which opens its editor.
        self.assertEqual(dialog.builder_button.text(), "Edit")
        self.assertTrue(dialog.builder_button.isEnabled())
        self.assertTrue(dialog.save_button.isEnabled())
        # Save keeps the name and description, like for a Sound Change.
        dialog.name_input.setText("Dog drift")
        dialog.save_button.click()
        self.assertEqual(change.name, "Dog drift")
        self.assertEqual(change.definition.glosses, ("dog",))
        dialog.list.setCurrentRow(1)
        self.assertFalse(dialog.notation_input.isReadOnly())
        self.assertEqual(dialog.builder_button.text(), "Build")
        dialog.close()

    def test_edit_opens_the_picked_change(self):
        change = self.broadening()
        dialog = self.changes_dialog()
        dialog.list.setCurrentRow(0)
        def edit(editor: SemanticChangeDialog) -> int:
            self.assertIs(editor.change, change)
            self.assertEqual(editor.glosses_input.text(), "dog")
            editor.glosses_input.setText("canine")
            editor.accept()
            return editor.result()
        with self.answering(dialog, edit):
            dialog.builder_button.click()
        self.assertEqual(change.definition.glosses, ("canine",))
        self.assertIn("canine", dialog.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]

    def test_the_editor_fills_in_and_saves_every_part(self):
        change = self.descents.add_semantic_change(self.link, SemanticKind.METAPHOR, ["foot of a hill"], ["landform"], "the bottom",
                                                   position=1, concept_reference=DOG)
        editor = self.editor(change)
        self.assertEqual((editor.kind, editor.position_input.value(), editor.glosses_input.text(), editor.terms_input.text(),
                          editor.description_input.text(), editor.concept_picker.currentIndex(), editor.concept_input.text()),
                         (SemanticKind.METAPHOR, 2, "foot of a hill", "landform", "the bottom", LINK, str(DOG)))
        editor.kind_picker.setCurrentIndex(list(SemanticKind).index(SemanticKind.METONYMY))
        editor.position_input.setValue(1)
        editor.terms_input.setText("place, body part")
        editor.concept_picker.setCurrentIndex(KEEP)
        self.assertFalse(editor.concept_input.isEnabled())
        editor.accept()
        self.assertEqual(editor.result(), QDialog.DialogCode.Accepted)
        self.assertEqual((change.semantic_kind, change.position, change.definition.terms, change.keeps_concept_reference, change.definition.concept_reference),
                         (SemanticKind.METONYMY, 0, ("place", "body part"), True, None))
        self.assertEqual(change.name, "Metonymy")

    def test_the_editor_says_whats_wrong_and_stays_open(self):
        editor = self.editor()
        editor.show()
        editor.accept()
        self.assertTrue(editor.error.isVisible())
        self.assertIn("Gloss", editor.error.text())
        editor.glosses_input.setText("dog")
        self.assertFalse(editor.error.isVisible())
        editor.concept_picker.setCurrentIndex(LINK)
        editor.accept()
        self.assertIn("Concept Reference", editor.error.text())
        editor.concept_input.setText("nowhere")
        editor.accept()
        self.assertTrue(editor.error.isVisible())
        self.assertEqual(self.descents.changes(self.link), [])
        editor.concept_picker.setCurrentIndex(CLEAR)
        editor.accept()
        self.assertEqual(len(self.descents.changes(self.link)), 1)
        editor.close()

    def test_preview_shows_the_old_and_new_meanings(self):
        change = self.broadening()
        rows = self.descents.preview_change(change)
        preview = self.keep(PreviewDialog(self.project, self.link, "Broadening", rows, available=QSize(100000, 100000)))
        self.assertIn("1 of 2 Entries", preview.summary.text())
        self.assertEqual(preview.table.item(0, 1).text(), "/kata/ 'hound'")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(preview.table.item(0, 2).text(), "/kata/ 'dog'")  # pyright: ignore[reportOptionalMemberAccess]
        # The editor previews what's in the form, without saving it.
        editor = self.editor(change)
        editor.glosses_input.setText("canine")
        shown: list[PreviewDialog] = []
        with mock.patch("semantic_change_dialog.PreviewDialog.exec", new=lambda d: shown.append(self.keep(d)) or 0):
            editor.preview()
        self.assertEqual(shown[0].table.item(0, 2).text(), "/kata/ 'canine'")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(change.definition.glosses, ("dog",))

    def test_trace_shows_a_meaning_column(self):
        self.broadening()
        trace = self.keep(TraceDialog(self.project, self.link, self.kata, available=QSize(100000, 100000)))
        self.assertFalse(trace.table.isColumnHidden(2))
        self.assertEqual(trace.meanings(), ["'hound'", "'dog'"])
        self.assertIn("It means 'dog' there", trace.outcome.text())
        plain = self.keep(TraceDialog(self.project, self.link, self.sinu, available=QSize(100000, 100000)))
        self.assertTrue(plain.table.isColumnHidden(2))

    def test_the_catalog_lists_the_semantic_kinds_and_opens_the_editor(self):
        catalog_dialog = self.keep(SoundChangeCatalogDialog(available=QSize(100000, 100000)))
        catalog_dialog.pick("Pejoration")
        self.assertIn("Pejoration: a word's meaning gets worse", catalog_dialog.details.text())
        self.assertIn("'blessed' comes to mean 'silly'", catalog_dialog.details.text())
        dialog = self.changes_dialog()
        opened = []
        def write(editor: SemanticChangeDialog) -> int:
            opened.append(editor.kind)
            editor.reject()
            return editor.result()
        with self.answering(dialog, write):
            dialog.add_from_catalog(next(e for e in catalog(None) if e.name == "Narrowing"))
        self.assertEqual(opened, [SemanticKind.NARROWING])
        self.assertEqual(self.descents.changes(self.link), [])

    def test_the_report_lists_changed_meanings(self):
        self.broadening()
        report = self.project.recalculate(self.daughter)
        self.assertIn("1 Entry means something new.", report_summary(self.daughter, report))
        self.assertEqual(meaning_rows(report), [("/kata/", "'hound'", "'dog'")])
        dialog = self.keep(RecalculationReportDialog(self.daughter, report, available=QSize(100000, 100000)))
        groups = [dialog.tree.topLevelItem(i).text(0) for i in range(dialog.tree.topLevelItemCount())]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIn("Meaning changed (1)", groups)

    def test_stages_show_the_meaning_at_the_stage(self):
        self.broadening()
        self.descents.add_stage(self.link, "Late", 1)
        self.descents.add_stage(self.link, "Early", 0)
        dialog = self.keep(StagesDialog(self.project, self.daughter))
        rows = [dialog.list.item(i).text() for i in range(dialog.list.count())]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(rows, ["Early", "1.  Definition 1 → 'dog'   Broadening: a word's meaning gets wider", "Late"])
        dialog.list.setCurrentRow(0)
        self.assertEqual(dialog.table.item(0, 0).text(), "hound")  # pyright: ignore[reportOptionalMemberAccess]
        dialog.list.setCurrentRow(2)
        self.assertEqual(dialog.table.item(0, 0).text(), "dog  (was hound)")  # pyright: ignore[reportOptionalMemberAccess]

    def test_the_changes_page_still_fits_its_buttons_in_the_narrowest_window(self):
        # The window is at least 900 wide and the sidebar takes 232, so the page always has 668.
        page = SoundChangesPage(self.project, self.daughter)
        self.keep(page)
        page.resize(QSize(660, 600))
        page.show()
        app.processEvents()
        self.assertLessEqual(page.card.width(), 660 - 64)
        for button in page.findChildren(QPushButton):
            if button.isVisible() and button.text():
                self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())
        page.close()

if __name__ == "__main__":
    unittest.main()
