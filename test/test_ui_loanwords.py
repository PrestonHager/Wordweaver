# test/test_ui_loanwords.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox

from borrow_dialog import BorrowDialog
from entry_editor import EntryEditor
from lexicon import EtymonKind
from main import App
from phonotactics import ConstraintAtom, SyllablePart
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestLoanwordUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Loans")
        self.lender = self.project.add_language("Lender")
        self.lender.inventory.set_symbols(["k", "a", "t", "θ"])
        self.cat = self.lender.lexicon.add("kat", ["cat"])
        self.thatch = self.lender.lexicon.add("θak", ["thatch"])
        # Unfinished Entries have no Form to borrow.
        self.unfinished = self.lender.lexicon.add("", ["unfinished"])
        self.borrower = self.project.add_language("Borrower")
        self.borrower.inventory.set_symbols(["k", "t", "s", "a", "i"])
        self.borrower.phonotactics.add_syllable_structure("CV")
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def ok_button(self, dialog: BorrowDialog):
        button = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert button is not None
        return button

    def test_dialog_adapts_the_picked_form(self):
        dialog = BorrowDialog(self.project, self.borrower)
        # Only the other Languages can lend a word, and the first Entry is picked to start with.
        self.assertEqual(dialog.sources, [self.lender])
        self.assertIs(dialog.picked(), self.cat)
        self.assertEqual(dialog.entry_list.count(), 2)
        self.assertEqual(dialog.form_input.text(), "kati")
        self.assertIn("added /i/ after /t/", dialog.steps.text())
        self.assertTrue(dialog.problems.isHidden())
        self.assertTrue(self.ok_button(dialog).isEnabled())
        # Searching narrows the list, and picking another Entry adapts that one.
        dialog.search_box.setText("thatch")
        self.assertIs(dialog.picked(), self.thatch)
        self.assertEqual(dialog.form_input.text(), "saki")
        self.assertIn("/θ/ became /s/", dialog.steps.text())
        dialog.accept()
        loanword = dialog.borrowed
        assert loanword is not None
        self.assertEqual(str(loanword.form), "saki")
        self.assertIs(loanword.etymons[0].kind, EtymonKind.LOANWORD)
        self.assertEqual(loanword.etymons[0].earlier_entry_id, self.thatch.id)
        dialog.deleteLater()

    def test_hand_edited_form_is_checked_and_kept(self):
        dialog = BorrowDialog(self.project, self.borrower)
        dialog.form_input.setText("kat")
        # It breaks CV, so the check says so, but you can still borrow it.
        self.assertFalse(dialog.problems.isHidden())
        self.assertIn("can't be split into syllables", dialog.problems.text())
        dialog.form_input.setText("kaθa")
        self.assertIn("/θ/ isn't in Borrower's Phoneme Inventory.", dialog.problems.text())
        dialog.form_input.setText("taka")
        self.assertTrue(dialog.problems.isHidden())
        dialog.accept()
        assert dialog.borrowed is not None
        self.assertEqual(str(dialog.borrowed.form), "taka")
        # A blank Form can't be borrowed.
        second = BorrowDialog(self.project, self.borrower)
        second.form_input.setText("")
        self.assertFalse(self.ok_button(second).isEnabled())
        dialog.deleteLater()
        second.deleteLater()

    def test_form_that_cant_be_repaired_says_so(self):
        # Every vowel is banned, so the adaptation can't fit anything.
        self.borrower.phonotactics.add_constraint([ConstraintAtom("V", True)], SyllablePart.NUCLEUS)
        dialog = BorrowDialog(self.project, self.borrower)
        self.assertFalse(dialog.problems.isHidden())
        self.assertIn("couldn't be made to fit Borrower's Phonotactics. You can edit the Form", dialog.problems.text())
        # You can still edit it and borrow what you typed.
        self.assertTrue(dialog.form_input.isEnabled())
        self.assertTrue(self.ok_button(dialog).isEnabled())
        dialog.deleteLater()

    def test_nothing_to_borrow_from(self):
        project = Project("Alone")
        language = project.add_language("Only")
        dialog = BorrowDialog(project, language)
        self.assertFalse(dialog.no_sources.isHidden())
        self.assertIsNone(dialog.picked())
        self.assertFalse(self.ok_button(dialog).isEnabled())
        dialog.deleteLater()

    def test_borrow_from_the_lexicon_page_and_see_its_etymon(self):
        self.window._open_page("lexicon", self.borrower)
        page = self.window.lexicon_page

        def borrow(dialog: BorrowDialog):
            dialog.accept()
            return QDialog.DialogCode.Accepted

        with mock.patch.object(BorrowDialog, "exec", new=borrow):
            page.borrow_button.click()
        [loanword] = list(self.borrower.lexicon)
        self.assertEqual(str(loanword.form), "kati")
        # The new Entry is picked, and says where it came from.
        self.assertIn("Borrowed as a Loanword from Lender: /kat/ 'cat'", page.derivation_label.text())
        editor = EntryEditor(self.borrower, loanword, descents=self.project.descents)
        assert editor.etymons_label is not None
        self.assertEqual(editor.etymons_label.text(), "Borrowed as a Loanword from Lender: /kat/ 'cat'")
        editor.deleteLater()

    def test_short_screen_scrolls_and_keeps_the_buttons(self):
        roomy = BorrowDialog(self.project, self.borrower, available=QSize(100000, 100000))
        roomy.show()
        app.processEvents()
        available = QSize(roomy.width() + 40, roomy.height() // 2)
        dialog = BorrowDialog(self.project, self.borrower, available=available)
        dialog.show()
        app.processEvents()
        self.assertTrue(dialog.body.is_capped())
        self.assertLessEqual(dialog.height(), available.height())
        self.assertTrue(dialog.buttons.isVisible())
        self.assertTrue(dialog.rect().contains(dialog.buttons.geometry()))
        for shown in (roomy, dialog):
            shown.close()
            shown.deleteLater()

if __name__ == "__main__":
    unittest.main()
