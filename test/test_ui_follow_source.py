# test/test_ui_follow_source.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from borrow_dialog import BorrowDialog
from entry_editor import EntryEditor
from lexicon import MorphemeRole
from main import App
from pages import LanguageCard
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestFollowSourceUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Loans")
        self.lender = self.project.add_language("Lender")
        self.lender.inventory.set_symbols(["k", "a", "o", "t"])
        self.cat = self.lender.lexicon.add("kat", ["cat"])
        self.borrower = self.project.add_language("Borrower")
        self.borrower.inventory.set_symbols(["k", "t", "a", "o", "i"])
        self.borrower.phonotactics.add_syllable_structure("CV")
        self.descents = self.project.descents
        self.window = App(self.project)

    def tearDown(self):
        if self.window.report_dialog is not None:
            self.window.report_dialog.close()
        self.window.project = None
        self.window.deleteLater()

    def card(self, name: str) -> LanguageCard:
        layout = self.window.overview_page.cards
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        return next(card for card in widgets if isinstance(card, LanguageCard) and card.language.name == name)

    def test_the_borrow_dialog_can_follow_the_source(self):
        dialog = BorrowDialog(self.project, self.borrower)
        self.assertFalse(dialog.follow_box.isChecked())
        dialog.form_input.setText("kato")
        # Following keeps the adapted Form, since Recalculating adapts the source again.
        dialog.follow_box.setChecked(True)
        self.assertEqual(dialog.form_input.text(), "kati")
        self.assertTrue(dialog.form_input.isReadOnly())
        self.assertFalse(dialog.follow_note.isHidden())
        dialog.accept()
        loanword = dialog.borrowed
        assert loanword is not None
        self.assertTrue(loanword.etymons[0].follows_source)
        # Without it, the Form can be edited and the Loanword doesn't follow.
        dialog = BorrowDialog(self.project, self.borrower)
        dialog.follow_box.setChecked(True)
        dialog.follow_box.setChecked(False)
        self.assertFalse(dialog.form_input.isReadOnly())
        dialog.form_input.setText("kato")
        dialog.accept()
        assert dialog.borrowed is not None
        self.assertEqual(str(dialog.borrowed.form), "kato")
        self.assertFalse(dialog.borrowed.etymons[0].follows_source)

    def test_the_entry_editor_turns_follow_source_on_and_off(self):
        loanword = self.project.borrow(self.cat, self.borrower)
        editor = EntryEditor(self.borrower, loanword, descents=self.descents)
        fields = editor.etymon_fields
        self.assertTrue(fields.follow_box.isEnabled())
        self.assertFalse(fields.follow_box.isChecked())
        fields.follow_box.setChecked(True)
        self.assertEqual(fields.texts(), ["Borrowed as a Loanword from Lender: /kat/ 'cat' (follows its source)"])
        # Nothing changes until OK.
        self.assertFalse(loanword.etymons[0].follows_source)
        editor.accept()
        self.assertTrue(loanword.etymons[0].follows_source)
        editor = EntryEditor(self.borrower, loanword, descents=self.descents)
        self.assertTrue(editor.etymon_fields.follow_box.isChecked())
        editor.etymon_fields.follow_box.setChecked(False)
        editor.accept()
        self.assertFalse(loanword.etymons[0].follows_source)

    def test_a_hand_edit_in_the_editor_stops_following(self):
        loanword = self.project.borrow(self.cat, self.borrower, follows_source=True)
        editor = EntryEditor(self.borrower, loanword, descents=self.descents)
        editor.form_input.setText("kato")
        editor.accept()
        self.assertEqual(str(loanword.form), "kato")
        self.assertFalse(loanword.etymons[0].follows_source)
        # Ticking it again while editing keeps it on, so the next Recalculation puts the adapted Form back.
        editor = EntryEditor(self.borrower, loanword, descents=self.descents)
        editor.form_input.setText("koto")
        editor.etymon_fields.follow_box.setChecked(True)
        editor.accept()
        self.assertTrue(loanword.etymons[0].follows_source)
        self.window.recalculate(self.borrower)
        self.assertEqual(str(loanword.form), "kati")

    def test_only_loanwords_can_be_ticked(self):
        root = self.borrower.lexicon.add("ko", ["hit"])
        self.borrower.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        calque = self.project.calque(self.cat, self.borrower, [root])
        editor = EntryEditor(self.borrower, calque, descents=self.descents)
        self.assertFalse(editor.etymon_fields.follow_box.isEnabled())
        self.assertIn("Calque", editor.etymon_fields.follow_box.toolTip())
        editor.deleteLater()
        # Without the Descent links, the Etymons are only shown.
        editor = EntryEditor(self.borrower, calque)
        self.assertTrue(editor.etymon_fields.follow_box.isHidden())
        editor.deleteLater()

    def test_the_overview_shows_a_borrower_out_of_date(self):
        loanword = self.project.borrow(self.cat, self.borrower, follows_source=True)
        self.window._open_page("overview", self.borrower)
        # It has no parents, but it can be Recalculated for its followed Loanword.
        card = self.card("Borrower")
        self.assertIsNone(card.out_of_date_badge)
        assert card.recalculate_button is not None and card.descent_label is not None
        self.assertIn("follow their source", card.descent_label.text())
        self.assertIsNone(card.recalculate_button.property("variant"))
        # The lender has nothing to Recalculate.
        self.assertIsNone(self.card("Lender").recalculate_button)
        self.lender.lexicon.edit(self.cat, form="kot")
        self.window._open_page("lexicon", self.borrower)
        self.window._open_page("overview", self.borrower)
        card = self.card("Borrower")
        badge = card.out_of_date_badge
        assert badge is not None and card.recalculate_button is not None
        self.assertIn("Loanwords that follow their source changed in: Lender", badge.toolTip())
        self.assertEqual(card.recalculate_button.property("variant"), "primary")
        card.recalculate_button.click()
        self.assertEqual(str(loanword.form), "koti")
        self.assertIsNone(self.card("Borrower").out_of_date_badge)
        # The report lists the updated Loanword.
        assert self.window.report_dialog is not None
        self.assertIn("1 changed", self.window.report_dialog.summary.text())

    def test_one_badge_names_parents_and_lenders(self):
        daughter = self.project.add_daughter(self.lender, "Daughter")
        self.project.borrow(self.cat, daughter, follows_source=True)
        self.lender.lexicon.edit(self.cat, form="kot")
        self.window._open_page("overview", daughter)
        badge = self.card("Daughter").out_of_date_badge
        assert badge is not None
        self.assertEqual(badge.toolTip().splitlines(), ["Changed since it was last Recalculated: Lender",
                                                        "Loanwords that follow their source changed in: Lender"])

if __name__ == "__main__":
    unittest.main()
