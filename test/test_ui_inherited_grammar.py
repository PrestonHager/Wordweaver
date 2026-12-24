# test/test_ui_inherited_grammar.py
#
# The Grammar page, Stages dialog, and Recalculation report with a daughter's computed Grammar (ADR 0005).

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QMessageBox

from grammar import WordOrder
from grammar_exception import GrammarRecordKind
from lexicon import AffixType, MorphemeRole
from main import App
from recalculation_report_dialog import RecalculationReportDialog, grammar_rows, report_summary
from stages_dialog import StagesDialog, stage_grammar_rows
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestInheritedGrammarUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["f", "t", "o", "i", "s"])
        grammar = self.proto.grammar
        noun = grammar.add_part_of_speech("Noun")
        self.number = grammar.add_category("Number", [noun])
        grammar.add_value(self.number, "singular")
        self.plural = grammar.add_value(self.number, "plural")
        suffix = self.proto.lexicon.add("i", ["PL"])
        self.proto.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [self.plural], suffix)
        foot = self.proto.lexicon.add("fot", ["foot"])
        grammar.set_part_of_speech(foot, noun)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "t > s / _i")
        self.project.recalculate(self.daughter)
        self.window = App(self.project)
        self.dialogs = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()
        self.window.project = None
        self.window.deleteLater()

    def show(self, language):
        self.window.language = language
        self.window._update_project_view()
        return self.window.grammar_page

    def pick_value(self, page, name: str):
        card = page.categories_card
        card.list.setCurrentRow(0)
        row = next(i for i in range(card.values_list.count()) if card.values_list.item(i).text().startswith(name))  # pyright: ignore[reportOptionalMemberAccess]
        card.values_list.setCurrentRow(row)
        return card

    def test_inherited_records_are_marked(self):
        page = self.show(self.daughter)
        self.assertFalse(page.inherited_card.isHidden())
        self.assertIn("comes from Proto-Test", page.inherited_card.text.text())
        self.assertIn("inherited", page.parts_of_speech_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]
        card = self.pick_value(page, "plural")
        self.assertTrue(card.values_list.currentItem().text().endswith("inherited"))  # pyright: ignore[reportOptionalMemberAccess]
        # The parent's own Grammar isn't inherited, so it has no card or marks.
        page = self.show(self.proto)
        self.assertTrue(page.inherited_card.isHidden())
        self.assertNotIn("inherited", page.parts_of_speech_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]

    def test_hand_edits_on_the_page_are_kept(self):
        page = self.show(self.daughter)
        card = self.pick_value(page, "plural")
        card.value_input.setText("many")
        card.save_value()
        [exception] = self.descents.grammar_exceptions_into(self.daughter)
        self.assertEqual((exception.kind, exception.name), (GrammarRecordKind.VALUE, "many"))
        self.assertIn("1 is kept now", page.inherited_card.text.text())
        # It survives Recalculating, and the page shows it after.
        self.window.recalculate(self.daughter)
        card = self.pick_value(page, "many")
        self.assertTrue(card.values_list.currentItem().text().startswith("many"))  # pyright: ignore[reportOptionalMemberAccess]

    def test_word_order_is_kept(self):
        page = self.show(self.daughter)
        box = page.word_order_card.word_order
        box.setCurrentIndex(box.findData(WordOrder.VSO))
        exception = self.descents.grammar_exception_of(self.daughter, GrammarRecordKind.WORD_ORDER)
        assert exception is not None
        self.assertEqual(exception.setting, int(WordOrder.VSO))

    def test_a_recalculation_is_not_taken_for_a_hand_edit(self):
        page = self.show(self.daughter)
        self.proto.grammar.rename_value(self.plural, "many")
        self.window.recalculate(self.daughter)
        # The next edit on the page only keeps what it changed.
        card = self.pick_value(page, "singular")
        card.abbreviation_input.setText("S")
        card.save_value()
        [exception] = self.descents.grammar_exceptions_into(self.daughter)
        self.assertEqual(exception.kept_parts, ["abbreviation"])

    def test_undoing_kept_edits(self):
        page = self.show(self.daughter)
        card = self.pick_value(page, "plural")
        card.value_input.setText("many")
        card.save_value()
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            page.inherited_card.undo_kept_edits()
        self.assertEqual(self.descents.grammar_exceptions_into(self.daughter), [])
        self.assertFalse(page.inherited_card.undo_button.isEnabled())
        self.window.recalculate(self.daughter)
        self.assertEqual([v.name for v in self.daughter.grammar.categories[0].values], ["singular", "plural"])

    def test_the_stages_dialog_shows_the_grammar(self):
        stage = self.descents.add_stage(self.link, "Middle", 0)
        dialog = StagesDialog(self.project, self.daughter)
        self.dialogs.append(dialog)
        dialog.list.setCurrentRow(0)
        self.assertIs(dialog.selected, stage)
        groups = [dialog.grammar_tree.topLevelItem(i).text(0) for i in range(dialog.grammar_tree.topLevelItemCount())]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(groups, ["Word Order and Morphological Type", "Parts of Speech", "Grammatical Categories", "Inflection Classes and rules"])
        rows = dict(stage_grammar_rows(self.descents.stage_language(stage)))
        self.assertEqual(rows["Grammatical Categories"], ["Number: singular (SG), plural (PL), for Noun"])
        self.assertEqual(rows["Inflection Classes and rules"], ["Noun Default: plural +/i/"])
        self.assertIn("Lexicon and Grammar", dialog.lexicon_title.text())

    def test_the_report_lists_grammar_changes(self):
        self.proto.grammar.add_value(self.number, "dual")
        self.proto.grammar.word_order = WordOrder.SVO
        report = self.project.recalculate(self.daughter)
        self.assertIn("Grammar: 1 new, 1 changed, 0 removed.", report_summary(self.daughter, report))
        self.assertEqual(grammar_rows(report, self.daughter.grammar),
                         [("Grammar added", ["Value dual (DU)"]), ("Grammar changed", ["Word Order, now SVO"])])
        dialog = RecalculationReportDialog(self.daughter, report)
        self.dialogs.append(dialog)
        groups = [dialog.tree.topLevelItem(i).text(0) for i in range(dialog.tree.topLevelItemCount())]  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(groups, ["Grammar added (1)", "Grammar changed (1)"])

if __name__ == "__main__":
    unittest.main()
