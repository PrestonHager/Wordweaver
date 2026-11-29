# test/test_ui_change_preview.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QPushButton

from change_preview_dialog import PreviewDialog, TraceDialog, entry_text
from sound_changes_page import SoundChangesPage
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestChangePreviewUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p", "u"])
        self.kata = self.proto.lexicon.add("kata", ["dog"])
        self.pupu = self.proto.lexicon.add("pupu", ["egg"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)
        self.dialogs = []
        # Keep each preview and trace that opens, without showing it.
        self.opened: list = []

        def keep(dialog) -> int:
            self.opened.append(dialog)
            return 0
        self.keep = keep

    def tearDown(self):
        for dialog in self.dialogs + self.opened:
            dialog.deleteLater()

    def dialog(self) -> SoundChangesPage:
        dialog = SoundChangesPage(self.project, self.daughter)
        self.dialogs.append(dialog)
        return dialog

    def cells(self, dialog: PreviewDialog) -> list[list[str]]:
        table = dialog.table
        return [[item.text() if item is not None else "" for item in (table.item(r, c) for c in range(table.columnCount()))]
                for r in range(table.rowCount())]

    def daughter_forms(self) -> list[str]:
        return [str(e.form) for e in self.daughter.lexicon]

    def test_preview_a_new_change_without_adding_it(self):
        dialog = self.dialog()
        dialog.notation_input.setText("t > d / V_V")
        with mock.patch.object(PreviewDialog, "exec", self.keep):
            dialog.preview_button.click()
        [preview] = self.opened
        self.assertIsInstance(preview, PreviewDialog)
        self.assertEqual(self.cells(preview), [["/kata/ 'dog'", "/kata/", "/kada/"]])
        self.assertIn("1 of 2 Entries", preview.summary.text())
        # Nothing was added, and the daughter is the same.
        self.assertEqual(self.project.descents.changes(self.link), [])
        self.assertEqual(self.daughter_forms(), ["kata", "pupu"])
        # Adding it and Recalculating does what the preview said.
        dialog.add_button.click()
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter_forms(), ["kada", "pupu"])

    def test_preview_an_edit_to_the_picked_change(self):
        change = self.project.descents.add_sound_change(self.link, "t > d")
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        dialog.notation_input.setText("p > b / V_V")
        with mock.patch.object(PreviewDialog, "exec", self.keep):
            dialog.preview_button.click()
        [preview] = self.opened
        # Without the picked Change, kata stays kata, and with the edit, only pupu changes.
        self.assertEqual(self.cells(preview), [["/pupu/ 'egg'", "/pupu/", "/pubu/"]])
        self.assertEqual(change.notation, "t > d")

    def test_preview_that_changes_nothing_says_so(self):
        dialog = self.dialog()
        dialog.notation_input.setText("k > g / _#")
        with mock.patch.object(PreviewDialog, "exec", self.keep):
            dialog.preview_button.click()
        [preview] = self.opened
        self.assertIn("No Entry", preview.summary.text())
        self.assertFalse(preview.table.isVisibleTo(preview))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def test_bad_or_empty_notation_does_not_open_a_preview(self):
        dialog = self.dialog()
        with mock.patch.object(PreviewDialog, "exec", self.keep):
            dialog.preview_button.click()
            self.assertIn("Write a Change to preview", dialog.error.text())
            dialog.notation_input.setText("t >")
            dialog.preview_button.click()
        self.assertEqual(self.opened, [])
        self.assertIn("after the >", dialog.error.text())

    def test_trace_steps_through_each_enabled_change(self):
        voicing = self.project.descents.add_sound_change(self.link, "p > b / V_V", "Voicing")
        off = self.project.descents.add_sound_change(self.link, "u > a")
        off.enabled = False
        self.project.descents.add_sound_change(self.link, "k > g")
        dialog = self.dialog()
        with mock.patch.object(TraceDialog, "exec", self.keep):
            dialog.trace_button.click()
        [trace] = self.opened
        self.assertIsInstance(trace, TraceDialog)
        self.assertIs(trace.entry, self.kata)
        # Start, then each enabled Change. The turned-off one isn't there.
        self.assertEqual(trace.forms(), ["/kata/", "/kata/", "/gata/"])
        first = trace.table.item(1, 0)
        assert first is not None
        self.assertEqual(first.text(), "p > b / V_V   Voicing")
        self.assertIn("/gata/", trace.outcome.text())
        # Pick another Entry.
        trace.entry_picker.setCurrentIndex(1)
        self.assertIs(trace.entry, self.pupu)
        self.assertEqual(trace.forms(), ["/pupu/", "/pubu/", "/pubu/"])
        assert trace.trace is not None
        self.assertIs(trace.trace.steps[0].change, voicing)
        # Its last step is what Recalculation gives the daughter.
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter_forms(), ["gata", "pubu"])

    def test_trace_starts_on_a_given_entry_and_copes_with_none(self):
        trace = TraceDialog(self.project, self.link, self.pupu)
        self.opened.append(trace)
        self.assertIs(trace.entry, self.pupu)
        self.assertIn("no Changes turned on", trace.outcome.text())
        empty = self.project.add_language("Empty")
        child = self.project.add_daughter(empty, "Child")
        none = TraceDialog(self.project, self.project.descents.links_into(child)[0])
        self.opened.append(none)
        self.assertIsNone(none.entry)
        self.assertTrue(none.empty.isVisibleTo(none))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def test_entry_text(self):
        self.assertEqual(entry_text(self.kata), "/kata/ 'dog'")

    def test_the_changes_page_fits_its_buttons_in_the_narrowest_window(self):
        # Reorder, catalog, Scope, Preview, and Trace all added buttons, so the look-only ones share the Scope row.
        # The window is at least 900 wide and the sidebar takes 232, so the page always has 668.
        page = SoundChangesPage(self.project, self.daughter)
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
