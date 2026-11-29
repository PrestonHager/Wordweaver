# test/test_ui_reanalysis.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog, QLabel

from entry_editor import EntryEditor
from lexicon import AffixType, MorphemeRole
from lexicon_page import LexiconPage
from reanalysis import ReanalysedPart, ReanalysisChange
from reanalysis_dialog import ReanalysisDialog
from sound_change_catalog import REANALYSIS, catalog
from sound_changes_dialog import SoundChangesDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestReanalysisUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["a", "n", "p", "r", "o", "b"])
        lexicon = self.proto.lexicon
        self.indefinite = lexicon.add("a", ["INDEF"])
        lexicon.set_morpheme_role(self.indefinite, MorphemeRole.AFFIX, AffixType.PREFIX)
        self.napron = lexicon.add("napron", ["apron"])
        lexicon.set_morpheme_role(self.napron, MorphemeRole.ROOT)
        self.word = lexicon.add("anapron", ["an apron"])
        lexicon.set_morphemes(self.word, [self.indefinite, self.napron])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.widgets = []

    def tearDown(self):
        for widget in self.widgets:
            widget.deleteLater()

    def keep(self, widget):
        self.widgets.append(widget)
        return widget

    def reanalysis_dialog(self, change=None) -> ReanalysisDialog:
        return self.keep(ReanalysisDialog(self.project, self.link, change, available=QSize(100000, 100000)))

    def test_it_starts_from_the_words_breakdown(self):
        dialog = self.reanalysis_dialog()
        self.assertEqual(dialog.word, self.word)
        self.assertEqual(dialog.breakdown_input.text(), "a+napron")
        self.assertIn("a + napron 'INDEF-apron'", dialog.old_label.text())
        self.assertEqual(dialog.parts(), [ReanalysedPart.keep(self.indefinite), ReanalysedPart.keep(self.napron)])
        self.assertEqual((dialog.name_input.text(), dialog.description_input.text()),
                         ("Reanalysis", "a word's parts get reinterpreted, like a napron becoming an apron"))

    def test_moving_the_boundary_adds_a_reanalysis(self):
        dialog = self.reanalysis_dialog()
        dialog.breakdown_input.setText("an+apron")
        self.assertEqual(len(dialog.rows), 2)
        self.assertEqual(dialog.parts(), [ReanalysedPart.affix(AffixType.PREFIX, "INDEF"), ReanalysedPart.root("apron")])
        dialog.rows[1].gloss.setText("apron; smock")
        dialog.accept()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        [change] = self.descents.changes(self.link)
        assert isinstance(change, ReanalysisChange)
        self.assertEqual((change.entry_id, change.boundaries), (self.word.id, (2,)))
        self.assertEqual(change.parts[1], ReanalysedPart.root("apron", "smock"))
        self.assertEqual(change.name, "Reanalysis")
        self.descents.recalculate(self.daughter)
        word = next(e for e in self.daughter.lexicon if e.form == self.word.form)
        self.assertEqual([str(m.form) for m in self.daughter.lexicon.morphemes_of(word)], ["an", "apron"])

    def test_a_part_can_keep_one_of_the_parents_morphemes(self):
        dialog = self.reanalysis_dialog()
        dialog.breakdown_input.setText("an+apron")
        row = dialog.rows[0]
        row.kind.setCurrentIndex(row.kind.findData(self.indefinite.id))
        self.assertFalse(row.gloss.isEnabled())
        self.assertEqual(dialog.parts()[0], ReanalysedPart.keep(self.indefinite))

    def test_a_breakdown_that_doesnt_fit_says_so(self):
        dialog = self.reanalysis_dialog()
        dialog.breakdown_input.setText("an+aprun")
        self.assertTrue(dialog.error.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertIn("/anapron/", dialog.error.text())
        dialog.accept()
        self.assertEqual(self.descents.changes(self.link), [])
        dialog.breakdown_input.setText("an+apron")
        self.assertFalse(dialog.error.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        dialog.rows[1].gloss.setText(" ")
        dialog.accept()
        self.assertIn("Gloss", dialog.error.text())
        self.assertEqual(self.descents.changes(self.link), [])

    def test_redrawing_starts_from_the_change(self):
        change = self.descents.add_reanalysis(self.link, self.word, [2], [ReanalysedPart.affix(AffixType.PREFIX, "a"), ReanalysedPart.root("cloth")],
                                              "Mine", "my words")
        dialog = self.reanalysis_dialog(change)
        self.assertEqual(dialog.breakdown_input.text(), "an+apron")
        self.assertEqual(dialog.parts(), list(change.parts))
        self.assertEqual(dialog.name_input.text(), "Mine")
        dialog.breakdown_input.setText("ana+pron")
        dialog.accept()
        self.assertEqual(change.boundaries, (3,))
        self.assertEqual(self.descents.changes(self.link), [change])

    def test_the_catalog_opens_the_editor(self):
        dialog = self.keep(SoundChangesDialog(self.project, self.daughter))
        entry = next(e for e in catalog(None) if e.kind == REANALYSIS)
        def accept(editor):
            editor.breakdown_input.setText("an+apron")
            editor.accept()
            return QDialog.DialogCode.Accepted
        with mock.patch.object(ReanalysisDialog, "exec", accept):
            dialog.add_from_catalog(entry)
        [change] = self.descents.changes(self.link)
        assert isinstance(change, ReanalysisChange)
        self.assertIs(dialog.selected, change)
        self.assertIn("anapron → an + apron", dialog.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        # Picked, its notation is read-only, Build becomes Edit, and Save keeps a new name.
        self.assertTrue(dialog.notation_input.isReadOnly())
        self.assertEqual(dialog.builder_button.text(), "Edit")
        dialog.name_input.setText("Rebracketing")
        dialog.save_button.click()
        self.assertEqual(change.name, "Rebracketing")
        self.assertEqual(change.boundaries, (2,))

    def test_edit_redraws_the_picked_reanalysis(self):
        change = self.descents.add_reanalysis(self.link, self.word, [2])
        dialog = self.keep(SoundChangesDialog(self.project, self.daughter))
        dialog.list.setCurrentRow(0)
        def redraw(editor):
            self.assertIs(editor.change, change)
            editor.breakdown_input.setText("ana+pron")
            editor.accept()
            return QDialog.DialogCode.Accepted
        with mock.patch.object(ReanalysisDialog, "exec", redraw):
            dialog.builder_button.click()
        self.assertEqual(change.boundaries, (3,))
        # Picking a Sound Change puts Build back.
        self.descents.add_sound_change(self.link, "p > b")
        dialog._refresh(self.descents.changes(self.link)[1])
        self.assertEqual(dialog.builder_button.text(), "Build")
        self.assertFalse(dialog.notation_input.isReadOnly())

    def test_preview_lists_a_word_it_has_to_skip(self):
        change = self.descents.add_reanalysis(self.link, self.word, [2])
        self.descents.add_sound_change(self.link, "p > ∅", index=0)
        rows = self.descents.preview_change(change)
        self.assertEqual([row.entry for row in rows], [self.word])
        self.assertIsNotNone(rows[0].problem)

    def test_the_lexicon_and_editor_say_which_change_made_a_morpheme(self):
        self.descents.add_reanalysis(self.link, self.word, [2], name="Reanalysis")
        self.descents.recalculate(self.daughter)
        apron = next(e for e in self.daughter.lexicon if e.made_by is not None and str(e.form) == "apron")
        page = self.keep(LexiconPage())
        page.refresh(self.project, self.daughter)
        texts = [item.text() for item in (page.lexicon_list.item(i) for i in range(page.lexicon_list.count())) if item is not None]
        self.assertTrue(any("/apron/" in text and "made by Reanalysis from Proto-Test" in text for text in texts))
        self.assertTrue(any("= an- + apron" in text for text in texts))
        editor = self.keep(EntryEditor(self.daughter, apron, descents=self.descents))
        self.assertTrue(any("made by Reanalysis from Proto-Test" in w.text() for w in editor.findChildren(QLabel)))

if __name__ == "__main__":
    unittest.main()
