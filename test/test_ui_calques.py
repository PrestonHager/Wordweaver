# test/test_ui_calques.py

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

from calque_dialog import CalqueDialog
from entry_editor import EntryEditor, MorphemePicker
from etymon_dialog import AddEtymonDialog
from lexicon import AffixType, EtymonKind, MorphemeRole
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestCalqueUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Calques")
        self.lender = self.project.add_language("Lender")
        self.skyscraper = self.lender.lexicon.add("skaiskreipa", ["skyscraper"])
        self.far = self.lender.lexicon.add("tele", ["far"])
        self.other = self.project.add_language("Other")
        self.sight = self.other.lexicon.add("visio", ["sight"])
        self.borrower = self.project.add_language("Borrower")
        self.borrower.inventory.set_symbols(["s", "i", "e", "l", "o", "r", "a", "t"])
        for structure in ("CV", "CVC", "V", "VC"):
            self.borrower.phonotactics.add_syllable_structure(structure)
        lexicon = self.borrower.lexicon
        self.sky = lexicon.add("sielo", ["sky"])
        lexicon.set_morpheme_role(self.sky, MorphemeRole.ROOT)
        self.scrape = lexicon.add("rasa", ["scrape"])
        lexicon.set_morpheme_role(self.scrape, MorphemeRole.ROOT)
        self.agent = lexicon.add("tor", ["AGT"])
        lexicon.set_morpheme_role(self.agent, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def ok_button(self, dialog: QDialog):
        button = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)  # pyright: ignore[reportAttributeAccessIssue]
        assert button is not None
        return button

    def test_dialog_builds_the_form_from_the_morphemes(self):
        dialog = CalqueDialog(self.project, self.borrower)
        self.assertEqual(dialog.source_entry.sources, [self.lender, self.other])
        self.assertIs(dialog.picked(), self.skyscraper)
        self.assertEqual(dialog.choices(), [self.sky, self.scrape, self.agent])
        self.assertTrue(dialog.no_morphemes.isHidden())
        # It can't be made until it has a Morpheme.
        self.assertFalse(self.ok_button(dialog).isEnabled())
        # Each Morpheme is picked like in the Entry editor, and the Form follows them.
        picks = iter([self.sky, self.scrape, self.agent])

        def pick(picker: MorphemePicker):
            picker.picked = next(picks)
            return QDialog.DialogCode.Accepted

        with mock.patch.object(MorphemePicker, "exec", new=pick):
            dialog.add_morpheme_button.click()
            dialog.add_morpheme_button.click()
        self.assertEqual(dialog.form_input.text(), "sielorasa")
        self.assertEqual(dialog.breakdown_label.text(), "sielo + rasa\nsky-scrape")
        self.assertTrue(self.ok_button(dialog).isEnabled())
        # Reordering changes the Form too.
        dialog.morpheme_list.setCurrentRow(1)
        dialog.move_morpheme(-1)
        self.assertEqual(dialog.form_input.text(), "rasasielo")
        # A Form changed by hand is kept when more Morphemes are added.
        dialog.form_input.setText("rasieltor")
        with mock.patch.object(MorphemePicker, "exec", new=pick):
            dialog.add_morpheme_button.click()
        self.assertEqual(dialog.form_input.text(), "rasieltor")
        self.assertEqual(dialog.morphemes(), [self.scrape, self.sky, self.agent])
        # It's checked against the borrower's Inventory as you type.
        dialog.form_input.setText("rasq")
        self.assertIn("/q/ isn't in Borrower's Phoneme Inventory.", dialog.problems.text())
        dialog.form_input.setText("rasieltor")
        self.assertTrue(dialog.problems.isHidden())
        # Removing every Morpheme turns the button off again.
        for _ in range(3):
            dialog.morpheme_list.setCurrentRow(0)
            dialog.remove_morpheme()
        self.assertFalse(self.ok_button(dialog).isEnabled())
        dialog.deleteLater()

    def test_dialog_makes_the_calque(self):
        dialog = CalqueDialog(self.project, self.borrower)
        dialog.source_entry.search_box.setText("sky")
        dialog._add(self.sky)
        dialog._add(self.scrape)
        dialog.accept()
        calque = dialog.calque
        assert calque is not None
        self.assertEqual(str(calque.form), "sielorasa")
        self.assertEqual(calque.glosses, ("skyscraper",))
        self.assertEqual(self.borrower.lexicon.morphemes_of(calque), [self.sky, self.scrape])
        self.assertIs(calque.etymons[0].kind, EtymonKind.CALQUE)
        dialog.deleteLater()

    def test_borrower_without_morphemes(self):
        dialog = CalqueDialog(self.project, self.lender)
        self.assertEqual(dialog.choices(), [])
        self.assertFalse(dialog.no_morphemes.isHidden())
        self.assertFalse(dialog.add_morpheme_button.isEnabled())
        dialog.deleteLater()

    def test_calque_from_the_lexicon_page_and_see_its_etymon(self):
        self.window._open_page("lexicon", self.borrower)
        page = self.window.lexicon_page

        def make(dialog: CalqueDialog):
            dialog._add(self.sky)
            dialog._add(self.scrape)
            dialog.accept()
            return QDialog.DialogCode.Accepted

        with mock.patch.object(CalqueDialog, "exec", new=make):
            page.calque_button.click()
        calque = next(entry for entry in self.borrower.lexicon if entry.etymons)
        # The new Entry is picked, and says where it came from.
        self.assertIn("Borrowed as a Calque from Lender: /skaiskreipa/ 'skyscraper'", page.derivation_label.text())
        editor = EntryEditor(self.borrower, calque, descents=self.project.descents)
        self.assertEqual(editor.etymon_fields.texts(), ["Borrowed as a Calque from Lender: /skaiskreipa/ 'skyscraper'"])
        self.assertEqual(editor.morpheme_fields.morphemes(), [self.sky, self.scrape])
        editor.deleteLater()

    def test_entry_editor_adds_and_removes_etymons(self):
        word = self.borrower.lexicon.add("televisio", ["television"])
        editor = EntryEditor(self.borrower, word, descents=self.project.descents)
        fields = editor.etymon_fields
        self.assertFalse(fields.empty_label.isHidden())
        picks = iter([(EtymonKind.LOANWORD, self.far), (EtymonKind.LOANWORD, self.sight), (EtymonKind.CALQUE, self.skyscraper)])
        seen = []

        def pick(dialog: AddEtymonDialog):
            kind, earlier = next(picks)
            # Only the other Languages are listed, and not the words it already came from.
            seen.append([dialog.source_entry.picked()])
            dialog.kind_picker.setCurrentIndex(dialog.kind_picker.findData(kind))
            languages = dialog.source_entry.sources
            dialog.source_entry.source_picker.setCurrentIndex(languages.index(next(l for l in languages if earlier in l.lexicon)))
            for row in range(dialog.source_entry.entry_list.count()):
                dialog.source_entry.entry_list.setCurrentRow(row)
                if dialog.source_entry.picked() is earlier:
                    break
            dialog.accept()
            return QDialog.DialogCode.Accepted

        with mock.patch.object(AddEtymonDialog, "exec", new=pick):
            for _ in range(3):
                fields.add_button.click()
        self.assertEqual(seen, [[self.skyscraper], [self.skyscraper], [self.skyscraper]])
        self.assertEqual(fields.texts(), ["Borrowed as a Loanword from Lender: /tele/ 'far'",
                                          "Borrowed as a Loanword from Other: /visio/ 'sight'",
                                          "Borrowed as a Calque from Lender: /skaiskreipa/ 'skyscraper'"])
        # Nothing changes until it's saved.
        self.assertEqual(word.etymons, ())
        fields.etymon_list.setCurrentRow(2)
        fields.remove_button.click()
        editor.accept()
        self.assertEqual([(e.kind, e.earlier_entry_id) for e in word.etymons],
                         [(EtymonKind.LOANWORD, self.far.id), (EtymonKind.LOANWORD, self.sight.id)])
        # Opening it again, the words it came from aren't offered again, and one can be removed.
        editor = EntryEditor(self.borrower, word, descents=self.project.descents)
        def look(dialog: AddEtymonDialog):
            entries = dialog.source_entry.entry_list
            seen.append([entries.item(row).text() for row in range(entries.count())])  # pyright: ignore[reportOptionalMemberAccess]
            return QDialog.DialogCode.Rejected

        with mock.patch.object(AddEtymonDialog, "exec", new=look):
            editor.etymon_fields.add_button.click()
        self.assertEqual(seen[-1], ["/skaiskreipa/  skyscraper"])
        editor.etymon_fields.etymon_list.setCurrentRow(0)
        editor.etymon_fields.remove_button.click()
        editor.accept()
        self.assertEqual([e.earlier_entry_id for e in word.etymons], [self.sight.id])

    def test_inherited_etymons_cant_be_removed(self):
        daughter = self.project.add_daughter(self.lender, "Daughter")
        [first, _] = self.project.recalculate(daughter).added
        editor = EntryEditor(daughter, first, descents=self.project.descents)
        fields = editor.etymon_fields
        fields.etymon_list.setCurrentRow(0)
        self.assertFalse(fields.remove_button.isEnabled())
        fields.remove_etymon()
        self.assertEqual(len(fields.texts()), 1)
        # A Borrowing added on top of it can be.
        fields._add(EtymonKind.LOANWORD, self.sight, self.other)
        self.assertTrue(fields.remove_button.isEnabled())
        editor.accept()
        self.assertTrue(first.is_inherited)
        self.assertEqual([e.kind for e in first.etymons], [EtymonKind.INHERITED, EtymonKind.LOANWORD])
        editor.deleteLater()

    def test_without_descents_etymons_are_only_shown(self):
        loan = self.project.borrow(self.far, self.borrower, "tele")
        editor = EntryEditor(self.borrower, loan)
        self.assertEqual(editor.etymon_fields.texts(), [f"Borrowed as a Loanword from Entry {self.far.id}"])
        self.assertTrue(editor.etymon_fields.add_button.isHidden())
        editor.deleteLater()
        # And a Coinage doesn't get the row.
        coinage = EntryEditor(self.borrower, self.sky)
        self.assertTrue(coinage.etymon_fields.isHidden())
        coinage.deleteLater()

    def test_new_entry_can_get_etymons(self):
        editor = EntryEditor(self.borrower, descents=self.project.descents)
        editor.form_input.setText("tele")
        editor.glosses_input.setPlainText("far")
        editor.etymon_fields._add(EtymonKind.LOANWORD, self.far, self.lender)
        editor.accept()
        entry = editor.entry
        assert entry is not None
        self.assertEqual([e.earlier_entry_id for e in entry.etymons], [self.far.id])

    def test_short_screen_scrolls_and_keeps_the_buttons(self):
        roomy = CalqueDialog(self.project, self.borrower, available=QSize(100000, 100000))
        roomy.show()
        app.processEvents()
        available = QSize(roomy.width() + 40, roomy.height() // 2)
        dialog = CalqueDialog(self.project, self.borrower, available=available)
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
