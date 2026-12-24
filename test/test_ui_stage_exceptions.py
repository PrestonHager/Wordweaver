# test/test_ui_stage_exceptions.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QMessageBox, QWidget

from change_preview_dialog import TraceDialog
from descent_exception import DefinitionContent
from entry_editor import EntryEditor, exception_text
from lexicon import Form
from main import App
from stages_dialog import DROP, MOVE_TO_END, StagesDialog, ask_about_exceptions
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestStageExceptionsUI(unittest.TestCase):
    """Proto-Test kata "dog" and taka "fish", and a daughter with a > e, then Middle Test, then t > d / V_V."""

    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "e", "i", "t", "d"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.proto.lexicon.add("taka", ["fish"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.daughter.inventory.set_symbols(self.proto.inventory.symbols)
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "a > e")
        self.descents.add_sound_change(self.link, "t > d / V_V")
        self.stage = self.descents.add_stage(self.link, "Middle Test", 1)
        self.project.recalculate(self.daughter)
        self.entry = next(e for e in self.daughter.lexicon if e.glosses == ("dog",))
        self.widgets: list = []

    def tearDown(self):
        for widget in self.widgets:
            if isinstance(widget, App):
                widget.project = None
            widget.deleteLater()

    def keep(self, widget):
        self.widgets.append(widget)
        return widget

    def editor(self, entry=None) -> EntryEditor:
        return self.keep(EntryEditor(self.daughter, entry or self.entry, descents=self.descents))

    def test_the_editor_keeps_the_form_at_the_picked_stage(self):
        editor = self.editor()
        picker = editor.stage_picker
        assert picker is not None
        self.assertEqual([picker.itemText(i) for i in range(picker.count())], ["The end of the link", "At Middle Test"])
        self.assertEqual(picker.currentIndex(), 0)
        editor.form_input.setText("kita")
        picker.setCurrentIndex(1)
        editor.accept()
        exception = self.descents.exception_of(self.entry)
        assert exception is not None
        self.assertEqual((str(exception.form), exception.stage_id), ("kita", self.stage.id))
        # Recalculating runs t > d on it after the Stage.
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.entry.form), "kida")
        # Opening it again picks the Stage and says where it's kept.
        again = self.editor()
        assert again.stage_picker is not None and again.exception_label is not None
        self.assertEqual(again.stage_picker.currentIndex(), 1)
        self.assertIn("keeps the Form /kita/ at Middle Test (the Changes make /kete/ there)", again.exception_label.text())
        # Picking the end without editing the Form moves it there.
        again.stage_picker.setCurrentIndex(0)
        again.accept()
        moved = self.descents.exception_of(self.entry)
        assert moved is not None
        self.assertEqual((moved.id, moved.stage_id), (exception.id, None))

    def test_no_picker_without_stages(self):
        self.descents.remove_stage(self.stage)
        self.assertIsNone(self.editor().stage_picker)
        coinage = self.daughter.lexicon.add("tete", ["egg"])
        self.assertIsNone(self.editor(coinage).stage_picker)

    def test_exception_text(self):
        exception = self.descents.add_exception(self.entry, form=Form(["k", "i", "t", "a"]), stage=self.stage)
        self.assertEqual(exception_text(exception, self.descents), "keeps the Form /kita/ at Middle Test (the Changes make /kete/ there)")
        fish = next(e for e in self.daughter.lexicon if e.glosses == ("fish",))
        definitions = self.descents.add_exception(fish, definitions=[DefinitionContent(("eel",))], stage=self.stage)
        self.assertEqual(exception_text(definitions, self.descents), "keeps the Definitions at Middle Test")

    def test_the_lexicon_page_says_where_it_is(self):
        window = self.keep(App(self.project))
        self.descents.add_exception(self.entry, form=Form(["k", "i", "t", "a"]), stage=self.stage)
        window._open_page("lexicon", self.daughter)
        page = window.lexicon_page
        rows = [item.text() for item in (page.lexicon_list.item(i) for i in range(page.lexicon_list.count())) if item is not None]
        self.assertIn("/kede/  dog  ✎ Exception at Middle Test", rows)

    def test_removing_a_stage_asks_about_its_exceptions(self):
        self.descents.add_exception(self.entry, form=Form(["k", "i", "t", "a"]), stage=self.stage)
        dialog = self.keep(StagesDialog(self.project, self.daughter))
        dialog.list.setCurrentRow(1)
        self.assertIs(dialog.selected, self.stage)
        # The Stage's Lexicon marks the kept Form.
        cell = dialog.table.item(0, 2)
        assert cell is not None
        self.assertEqual(cell.text(), "/kita/  ✎")
        self.assertIn("Exception at Middle Test", cell.toolTip())
        # Cancelling keeps the Stage.
        with mock.patch("stages_dialog.ask_about_exceptions", return_value=None) as ask:
            dialog.remove_button.click()
        self.assertEqual(ask.call_args.args[1:], (self.stage, 1))
        self.assertEqual(self.descents.stages(self.link), [self.stage])
        with mock.patch("stages_dialog.ask_about_exceptions", return_value=MOVE_TO_END):
            dialog.remove_button.click()
        self.assertEqual(self.descents.stages(self.link), [])
        [exception] = self.descents.exceptions(self.link)
        self.assertIsNone(exception.stage_id)

    def test_removing_a_stage_can_drop_its_exceptions(self):
        self.descents.add_exception(self.entry, form=Form(["k", "i", "t", "a"]), stage=self.stage)
        dialog = self.keep(StagesDialog(self.project, self.daughter))
        dialog.list.setCurrentRow(1)
        with mock.patch("stages_dialog.ask_about_exceptions", return_value=DROP):
            dialog.remove_button.click()
        self.assertEqual(self.descents.exceptions(self.link), [])

    def test_a_stage_without_exceptions_is_removed_without_asking(self):
        dialog = self.keep(StagesDialog(self.project, self.daughter))
        dialog.list.setCurrentRow(1)
        with mock.patch("stages_dialog.ask_about_exceptions") as ask:
            dialog.remove_button.click()
        ask.assert_not_called()
        self.assertEqual(self.descents.stages(self.link), [])

    def test_the_question_has_both_choices(self):
        def answer(box: QMessageBox) -> int:
            self.assertEqual(box.text(), "One Exception is attached at Middle Test. What should happen to it?")
            self.assertEqual([b.text() for b in box.buttons() if b is not box.button(QMessageBox.StandardButton.Cancel)],
                             ["Move to the End", "Remove It"])
            next(b for b in box.buttons() if b.text() == "Remove It").click()
            return 0
        with mock.patch.object(QMessageBox, "exec", answer):
            self.assertEqual(ask_about_exceptions(self.keep(QWidget()), self.stage, 1), DROP)

    def test_trace_shows_the_exception_row(self):
        self.descents.add_exception(self.entry, form=Form(["k", "i", "t", "a"]), stage=self.stage)
        trace = self.keep(TraceDialog(self.project, self.link, self.dog))
        self.assertEqual(trace.forms(), ["/kata/", "/kete/", "/kita/", "/kida/"])
        row = trace.table.item(2, 0)
        assert row is not None
        self.assertEqual(row.text(), "✎ Exception at Middle Test")
        self.assertIn("/kida/", trace.outcome.text())
        self.assertIn("with its Exception", trace.outcome.text())

if __name__ == "__main__":
    unittest.main()
