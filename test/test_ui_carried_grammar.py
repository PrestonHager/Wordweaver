# test/test_ui_carried_grammar.py
# The Recalculation report on carried words a Grammatical Change couldn't map (#125).

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication

from recalculation_report_dialog import RecalculationReportDialog, report_summary
from test.test_carried_grammar import CarriedGrammarCase  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from texts import WordToken
from theme import theme

app = QApplication.instance() or QApplication([])

class TestUnmappedReport(CarriedGrammarCase):
    def setUp(self):
        super().setUp()
        theme.mode = "light"
        theme.apply(app)
        self.widgets = []

    def tearDown(self):
        for widget in self.widgets:
            widget.deleteLater()
        super().tearDown()

    def test_the_report_lists_sentences_with_a_word_to_fix(self):
        # ed-ta kot: the past ed-ta can't take kot as its future, so kot is flagged.
        self.say(WordToken(self.eat.id, (self.past.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.say(WordToken(self.eat.id, (self.present.id, self.singular.id)), WordToken(self.go.id, (self.present.id, self.singular.id)))
        self.grammaticalize()
        report = self.project.recalculate(self.daughter)
        self.assertIn("1 carried Sentence has a word a Grammatical Change couldn't map", report_summary(self.daughter, report))
        dialog = RecalculationReportDialog(self.daughter, report, available=QSize(1200, 900))
        self.widgets.append(dialog)
        groups = [dialog.tree.topLevelItem(i) for i in range(dialog.tree.topLevelItemCount())]
        group = next(g for g in groups if g is not None and g.text(0).startswith("Sentences with a word to fix"))
        self.assertEqual(group.text(0), "Sentences with a word to fix (1)")
        self.assertEqual(group.child(0).text(0), "edta kot")  # pyright: ignore[reportOptionalMemberAccess]
        # Still listed when nothing else changed, and the tree shows it.
        again = self.project.recalculate(self.daughter)
        self.assertTrue(again.is_empty)
        self.assertIn("1 carried Sentence has a word", report_summary(self.daughter, again))
        dialog = RecalculationReportDialog(self.daughter, again, available=QSize(1200, 900))
        self.widgets.append(dialog)
        self.assertFalse(dialog.tree.isHidden())

if __name__ == '__main__':
    unittest.main()
