# test/test_ui_grammaticalization.py
#
# Grammaticalization (#119) on the Sound Changes page: typed as notation, built by picking the word, previewed as Grammar, and added from the catalog.

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QWidget

from category_change_dialog import GrammarPreviewDialog
from grammaticalization import GrammaticalizationChange
from grammaticalization_dialog import NEW_VALUE, GrammaticalizationBuilder, preview_grammaticalization
from language_change import ChangeKind
from lexicon import AffixType, MorphemeRole
from sound_change_catalog import catalog
from sound_changes_page import SoundChangesPage
from stages_dialog import stage_grammar_rows
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class GrammaticalizationUITestCase(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "o", "t", "e", "d", "n", "ə", "ɡ", "ɪ", "ŋ"])
        grammar = self.proto.grammar
        self.verb = grammar.add_part_of_speech("Verb")
        self.tense = grammar.add_category("Tense", [self.verb])
        grammar.add_value(self.tense, "present", "PRS")
        self.past = grammar.add_value(self.tense, "past", "PST")
        suffix = self.proto.lexicon.add("te", ["PST"])
        self.proto.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(self.verb), [self.past], suffix)
        self.go = self.proto.lexicon.add("kot", ["go"])
        grammar.set_part_of_speech(self.go, self.verb)
        self.eat = self.proto.lexicon.add("ed", ["eat"])
        grammar.set_part_of_speech(self.eat, self.verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.widgets: list[QWidget] = []

    def tearDown(self):
        for widget in self.widgets:
            widget.deleteLater()

    def keep[T: QWidget](self, widget: T) -> T:
        self.widgets.append(widget)
        return widget

    def dialog(self) -> SoundChangesPage:
        return self.keep(SoundChangesPage(self.project, self.daughter))

class TestTyping(GrammaticalizationUITestCase):
    def test_adding_and_saving_from_the_notation_box(self):
        dialog = self.dialog()
        dialog.notation_input.setText("Grammaticalize kot > suffix = Tense: +future (FUT)")
        self.assertTrue(dialog.error.isHidden())
        dialog.name_input.setText("Grammaticalization")
        dialog.add_button.click()
        [change] = self.descents.changes(self.link)
        assert isinstance(change, GrammaticalizationChange)
        self.assertEqual((change.kind, change.name), (ChangeKind.GRAMMATICALIZATION, "Grammaticalization"))
        self.assertIs(dialog.selected, change)
        self.assertTrue(dialog.save_button.isEnabled())
        self.assertFalse(dialog.scope_button.isEnabled())
        self.assertIn("the word it turns into an Affix", dialog.scope_label.text())
        dialog.notation_input.setText("Grammaticalize ed > prefix = Tense: +future")
        dialog.save_button.click()
        self.assertEqual(change.notation, "Grammaticalize ed ‘eat’ > prefix = Tense: +future")
        self.assertEqual(self.descents.changes(self.link), [change])

    def test_bad_notation_is_reported_as_you_type(self):
        dialog = self.dialog()
        dialog.notation_input.setText("Grammaticalize sit > suffix = Tense: +future")
        self.assertFalse(dialog.error.isHidden())
        self.assertIn("no Entry sit", dialog.error.text())

    def test_a_change_keeps_its_kind(self):
        self.descents.add_grammaticalization(self.link, "Grammaticalize kot > suffix = Tense: +future")
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        dialog.notation_input.setText("+Value Tense: future")
        dialog.save_button.click()
        self.assertIn("keeps its kind", dialog.error.text())
        dialog.notation_input.setText("o > u")
        dialog.save_button.click()
        self.assertIn("keeps its kind", dialog.error.text())

    def test_preview_shows_the_affix_and_the_grammar(self):
        dialog = self.dialog()
        dialog.notation_input.setText("Grammaticalize kot > suffix /nə/ = Tense: +future (FUT)")
        with mock.patch.object(GrammarPreviewDialog, "exec") as shown:
            dialog.preview()
        shown.assert_called_once()
        self.assertTrue(dialog.error.isHidden())
        preview = self.keep(preview_grammaticalization(self.project, self.link, "Grammaticalize kot > suffix /nə/ = Tense: +future (FUT)", None))
        text = preview.summary.text()
        self.assertIn("Makes the suffix /nə/ ‘future’ from the word kot ‘go’", text)
        self.assertIn("Adds the Value future to Tense.", text)
        self.assertIn("Adds 1 Inflection rule that attaches it.", text)

class TestBuilder(GrammaticalizationUITestCase):
    def builder(self, notation: str="", index=None) -> GrammaticalizationBuilder:
        return self.keep(GrammaticalizationBuilder(self.project, self.link, index, notation))

    def test_it_builds_a_new_value(self):
        builder = self.builder()
        self.assertEqual(builder.word.currentText(), "kot ‘go’")
        self.assertFalse(builder.form.isRowVisible(builder.name_input))
        builder.value.setCurrentText(NEW_VALUE)
        self.assertTrue(builder.form.isRowVisible(builder.name_input))
        builder.name_input.setText("future")
        builder.abbreviation_input.setText("FUT")
        builder.shape_input.setText("nə")
        self.assertEqual(builder.notation(), "Grammaticalize kot ‘go’ > suffix /nə/ = Tense: +future (FUT)")
        self.assertEqual(builder.problem(), "")
        builder.side.setCurrentText("prefix")
        builder.value.setCurrentText("past")
        builder.word.setCurrentText("ed ‘eat’")
        self.assertEqual(builder.notation(), "Grammaticalize ed ‘eat’ > prefix /nə/ = Tense: past")

    def test_it_wont_accept_what_it_cant_read(self):
        builder = self.builder()
        builder.value.setCurrentText(NEW_VALUE)
        builder.name_input.setText("")
        self.assertTrue(builder.problem())
        self.assertFalse(builder.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled())  # pyright: ignore[reportOptionalMemberAccess]

    def test_it_starts_from_a_change_and_keeps_its_other_values(self):
        aspect = self.proto.grammar.add_category("Aspect", [self.verb])
        self.proto.grammar.add_value(aspect, "perfective", "PFV")
        notation = "Grammaticalize ed ‘eat’ > prefix /nə/ = Tense: +future (FUT), Aspect: perfective"
        builder = self.builder(notation)
        self.assertEqual((builder.word.currentText(), builder.side.currentText(), builder.shape_input.text()), ("ed ‘eat’", "prefix", "nə"))
        self.assertEqual((builder.value.currentText(), builder.name_input.text(), builder.abbreviation_input.text()), (NEW_VALUE, "future", "FUT"))
        self.assertEqual(builder.notation(), notation)

    def test_the_add_menu_opens_the_builder_and_adds_what_it_builds(self):
        dialog = self.dialog()
        [action] = [a for a in dialog.add_menu.actions() if a.text() == "Grammaticalization…"]

        def build(builder: GrammaticalizationBuilder):
            builder.value.setCurrentText(NEW_VALUE)
            builder.name_input.setText("future")
            return QDialog.DialogCode.Accepted
        with mock.patch.object(GrammaticalizationBuilder, "exec", new=build):
            action.trigger()
        [change] = self.descents.changes(self.link)
        self.assertEqual(change.notation, "Grammaticalize kot ‘go’ > suffix = Tense: +future")
        # It takes the catalog's technical name and plain description.
        entry = catalog(ChangeKind.GRAMMATICALIZATION)[0]
        self.assertEqual((change.name, change.description), (entry.name, entry.description))
        self.assertIs(dialog.selected, change)
        self.assertEqual(dialog.builder_button.text(), "Edit")

    def test_edit_opens_the_builder_on_the_picked_one(self):
        change = self.descents.add_grammaticalization(self.link, "Grammaticalize kot > suffix = Tense: +future")
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)

        def build(builder: GrammaticalizationBuilder):
            self.assertEqual(builder.name_input.text(), "future")
            builder.side.setCurrentText("prefix")
            return QDialog.DialogCode.Accepted
        with mock.patch.object(GrammaticalizationBuilder, "exec", new=build):
            dialog.builder_button.click()
        self.assertEqual(self.descents.changes(self.link), [change])
        self.assertEqual(change.notation, "Grammaticalize kot ‘go’ > prefix = Tense: +future")

    def test_cancelling_the_builder_adds_nothing(self):
        dialog = self.dialog()
        with mock.patch.object(GrammaticalizationBuilder, "exec", return_value=QDialog.DialogCode.Rejected):
            dialog.add_from_catalog(catalog(ChangeKind.GRAMMATICALIZATION)[0])
        self.assertEqual(self.descents.changes(self.link), [])

class TestRecalculating(GrammaticalizationUITestCase):
    def test_the_stages_grammar_shows_the_affix(self):
        self.descents.add_grammaticalization(self.link, "Grammaticalize kot > suffix = Tense: +future")
        stage = self.descents.add_stage(self.link, "Late")
        rows = dict(stage_grammar_rows(self.descents.stage_language(stage)))
        self.assertTrue(any("future +/kot/" in line for line in rows["Inflection Classes and rules"]))

    def test_the_catalog_dialog_lists_it(self):
        self.assertIn("Grammaticalization", [entry.name for entry in catalog(None)])

if __name__ == "__main__":
    unittest.main()
