import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from pypdf import PdfReader

from interlinear_pdf_dialog import ExportInterlinearDialog
from lexicon import AffixType, Form, MorphemeRole
from main import App
from texts_page import IPA_VIEW
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestInterlinearView(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("ʃ", "a", "t", "m", "i", "r", "d", "u", "p"):
            self.language.inventory.add(symbol)
        lexicon, grammar = self.language.lexicon, self.language.grammar
        # Nouns mark number with the suffix -i.
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        self.singular = grammar.add_value(number, "singular", "SG")
        self.plural = grammar.add_value(number, "plural", "PL")
        suffix = lexicon.add("i", ["PL"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [self.plural], suffix)
        self.cat = lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        grammar.set_part_of_speech(self.cat, noun)
        self.sees = lexicon.add("mira", ["see"])
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.roman = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("m", "m"), ("i", "i"), ("r", "r")):
            self.roman.add_rule(phonemes, self.roman.parse_graphemes(text))
        self.window = App(self.project)
        self.page = self.window.texts_page
        self.card = self.page.text_card
        self.view = self.card.interlinear
        self.window.nav_buttons["texts"].click()
        self.page.list_card.name_input.setText("Story")
        self.page.list_card.add_button.click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def add_sentence(self, words: str, translation: str = ""):
        self.card.new_button.click()
        self.card.words_input.setText(words)
        self.card.translation_input.setText(translation)
        self.card.add_button.click()
        self.card.pick(self.language.texts.find("Story").sentences[-1])  # pyright: ignore[reportOptionalMemberAccess]  It's there.

    def columns(self) -> list[tuple[str, str, str]]:
        return [(c.text_label.text(), c.morphemes_label.text(), c.gloss_label.text()) for c in self.view.column_widgets()]

    def test_picked_sentence_shows_as_an_interlinear_gloss(self):
        self.assertFalse(self.view.empty.isHidden())
        self.add_sentence("ʃati mira.", "The cats see.")
        self.assertTrue(self.view.empty.isHidden())
        self.assertEqual(self.columns(), [("shati", "ʃat-i", "cat-PL"), ("mira.", "mira", "see")])
        self.assertEqual(self.view.translation.text(), "‘The cats see.’")
        self.assertFalse(self.view.translation.isHidden())
        # Picking nothing clears it.
        self.card.pick(None)
        self.assertEqual(self.columns(), [])
        self.assertFalse(self.view.empty.isHidden())
        self.assertFalse(self.view.copy_button.isEnabled())

    def test_first_line_follows_the_view_picker(self):
        self.add_sentence("ʃat mira")
        self.assertEqual(self.columns()[0], ("shat", "ʃat", "cat.SG"))
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findText(IPA_VIEW))
        self.assertEqual(self.columns()[0], ("ʃat", "ʃat", "cat.SG"))
        self.assertTrue(self.view.translation.isHidden())

    def test_unknown_word_is_flagged(self):
        self.add_sentence("dupa mira")
        column = self.view.column_widgets()[0]
        self.assertEqual(self.columns()[0], ("dupa", "dupa", "?"))
        self.assertEqual(column.text_label.property("role"), "error")
        self.assertIn("isn't in the Lexicon", column.toolTip())
        self.assertEqual(self.view.column_widgets()[1].text_label.property("role"), "cardTitle")

    def test_copy_puts_the_lined_up_text_on_the_clipboard(self):
        self.add_sentence("ʃati mira.", "The cats see.")
        self.view.copy_button.click()
        clipboard = QApplication.clipboard()
        assert clipboard is not None
        self.assertEqual(clipboard.text(), "shati   mira.\nʃat-i   mira\ncat-PL  see\n‘The cats see.’")

    def test_copy_as_latex(self):
        self.assertFalse(self.view.copy_latex_button.isEnabled())
        self.add_sentence("ʃati mira.", "The cats see.")
        self.assertTrue(self.view.copy_latex_button.isEnabled())
        self.view.copy_latex_button.click()
        clipboard = QApplication.clipboard()
        assert clipboard is not None
        latex = clipboard.text()
        self.assertTrue(latex.startswith("% An Interlinear Gloss in Testish"))
        self.assertIn("\\gla shati mira. //\n\\glb ʃat-i mira //\n\\glc cat-\\textsc{pl} see //\n\\glft ‘The cats see.’ //", latex)
        # It's spelled the way the view shows it.
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findText(IPA_VIEW))
        self.view.copy_latex_button.click()
        self.assertIn("\\gla ʃati mira. //", clipboard.text())

    def test_save_text_as_latex(self):
        self.assertFalse(self.view.save_latex_button.isEnabled())
        self.add_sentence("ʃati mira.", "The cats see.")
        self.add_sentence("ʃat", "A cat.")
        self.assertTrue(self.view.save_latex_button.isEnabled())
        with tempfile.TemporaryDirectory() as directory:
            file = os.path.join(directory, "Story")
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(file, "")) as ask:
                self.view.save_latex_button.click()
            # It suggests the Text's name, adds .tex, and saves every Sentence, not just the one shown.
            self.assertEqual(ask.call_args.args[2], "Story.tex")
            latex = Path(f"{file}.tex").read_text(encoding="utf-8")
            self.assertTrue(latex.startswith("% Interlinear Glosses of Story in Testish"))
            self.assertEqual(latex.count("\\begingl"), 2)
            self.assertIn("\\gla shati mira. //", latex)
            self.assertIn("\\gla shat //", latex)
            # Cancelling saves nothing, and a file that can't be written says so.
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=("", "")), \
                    mock.patch.object(QMessageBox, "warning") as warning:
                self.view.save_latex_button.click()
            warning.assert_not_called()
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(os.path.join(directory, "missing", "Story.tex"), "")), \
                    mock.patch.object(QMessageBox, "warning") as warning:
                self.view.save_latex_button.click()
            self.assertEqual(warning.call_args.args[1], "Couldn't Save LaTeX")

    def test_save_text_as_pdf(self):
        self.assertFalse(self.view.save_pdf_button.isEnabled())
        self.add_sentence("ʃati mira.", "The cats see.")
        self.add_sentence("ʃat", "A cat.")
        self.add_sentence("mira", "Sees.")
        self.assertTrue(self.view.save_pdf_button.isEnabled())
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findData(self.roman.id))
        with mock.patch.object(ExportInterlinearDialog, "exec") as run:
            dialog = self.view.save_pdf()
        run.assert_called_once()
        assert dialog is not None
        # Every Sentence is ticked to start with, spelled the way the view shows them.
        self.assertEqual(dialog.orthography, self.roman)
        self.assertEqual([dialog.sentence_list.item(i).text() for i in range(3)],  # pyright: ignore[reportOptionalMemberAccess]  They're there.
                         ["1. shati mira.  ‘The cats see.’", "2. shat  ‘A cat.’", "3. mira  ‘Sees.’"])
        self.assertEqual(len(dialog.picked()), 3)
        self.assertEqual(dialog.summary.text(), "All 3 Sentences will go in it.")
        # None can't be exported, and the Sentences you tick go in.
        dialog.none_button.click()
        self.assertFalse(dialog.export_button.isEnabled())  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        dialog.sentence_list.item(0).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        dialog.sentence_list.item(2).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertEqual(dialog.summary.text(), "2 of 3 Sentences will go in it, numbered as they are in the Text.")
        self.assertTrue(dialog.export_button.isEnabled())  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        with tempfile.TemporaryDirectory() as directory:
            file = os.path.join(directory, "Story")
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(file, "")) as ask:
                dialog.export_button.click()  # pyright: ignore[reportOptionalMemberAccess]  It's there.
            self.assertEqual(ask.call_args.args[2], "Story Interlinear Glosses.pdf")
            self.assertEqual(dialog.file, Path(f"{file}.pdf"))
            text = "\n".join(page.extract_text() for page in PdfReader(f"{file}.pdf").pages)
            self.assertIn("(1) shati mira.", text)
            self.assertIn("cat-PL see", text)
            self.assertIn("(3) mira", text)
            self.assertNotIn("A cat.", text)
            # A file that can't be written says so in the dialog.
            dialog = ExportInterlinearDialog(self.project, self.language, self.language.texts.find("Story"), None)  # pyright: ignore[reportArgumentType]  It's there.
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(os.path.join(directory, "missing", "Story.pdf"), "")):
                dialog.export()
            self.assertIsNone(dialog.file)
            self.assertTrue(dialog.error.text().startswith("Couldn't save the Interlinear Glosses"))
            dialog.deleteLater()

    def test_grammar_edits_reach_the_gloss(self):
        self.add_sentence("ʃati")
        self.language.grammar.set_abbreviation(self.plural, "PLU")
        self.page.refresh()
        self.assertEqual(self.columns(), [("shati", "ʃat-i", "cat-PLU")])

if __name__ == '__main__':
    unittest.main()
