# test/test_ui_morphological_type.py
#
# The Grammar page's hint when a Language's Grammar looks like another Morphological Type than its label, and its "Use" button (#126).

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from grammar import MorphologicalType
from grammar_exception import GrammarRecordKind
from lexicon import AffixType, MorphemeRole
from main import App
from recalculation_report_dialog import RecalculationReportDialog, type_hint_text
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestMorphologicalTypeHintUI(unittest.TestCase):
    """A Proto-Language with a past -ta and a plural -pi, and a daughter whose link fuses them into -tapi."""

    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "t", "p", "a", "i"])
        grammar = self.proto.grammar
        verb = grammar.add_part_of_speech("Verb")
        tense = grammar.add_category("Tense", [verb])
        grammar.add_value(tense, "present")
        self.past = grammar.add_value(tense, "past")
        number = grammar.add_category("Number", [verb])
        grammar.add_value(number, "singular")
        self.plural = grammar.add_value(number, "plural")
        self.ta = self.suffix("ta", "PST")
        self.pi = self.suffix("pi", "PL")
        self.verbs = grammar.default_inflection_class(verb)
        grammar.add_inflection_rule(self.verbs, [self.past], self.ta)
        grammar.add_inflection_rule(self.verbs, [self.plural], self.pi)
        grammar.set_part_of_speech(self.proto.lexicon.add("kata", ["cut"]), verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)
        self.window = App(self.project)
        self.dialogs = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()
        if getattr(self.window, "report_dialog", None) is not None:
            self.window.report_dialog.deleteLater()
        self.window.project = None
        self.window.deleteLater()

    def suffix(self, form: str, gloss: str):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return entry

    def show(self, language):
        self.window.language = language
        self.window._update_project_view()
        return self.window.grammar_page

    def test_no_hint_when_it_matches(self):
        for language in (self.proto, self.daughter):
            page = self.show(language)
            self.assertTrue(page.word_order_card.type_hint.isHidden())

    def test_hint_after_fusion(self):
        self.descents.add_fusion(self.link, self.ta, self.pi, "Fusion", "two Affixes merge into one")
        self.window.recalculate(self.daughter)
        # The report says so too.
        dialog = self.window.report_dialog
        self.assertFalse(dialog.type_hint.isHidden())
        self.assertTrue(dialog.type_hint.text().startswith("Test's Grammar now looks fusional, but its Morphological Type is still agglutinative."))
        page = self.show(self.daughter)
        hint = page.word_order_card.type_hint
        self.assertFalse(hint.isHidden())
        self.assertIn("looks fusional, but it's labelled agglutinative", hint.text.text())
        self.assertIn("-tapi for past and plural", hint.text.text())
        self.assertEqual(hint.use_button.text(), "Use Fusional")
        # The label wasn't changed for you.
        self.assertIs(self.daughter.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)
        box = page.word_order_card.morphological_type
        self.assertIs(box.currentData(), MorphologicalType.AGGLUTINATIVE)

    def test_use_sets_the_type_as_a_kept_edit(self):
        self.descents.add_fusion(self.link, self.ta, self.pi, "Fusion", "two Affixes merge into one")
        self.project.recalculate(self.daughter)
        page = self.show(self.daughter)
        hint = page.word_order_card.type_hint
        hint.use_button.click()
        self.assertIs(self.daughter.grammar.morphological_type, MorphologicalType.FUSIONAL)
        self.assertIs(page.word_order_card.morphological_type.currentData(), MorphologicalType.FUSIONAL)
        self.assertTrue(hint.isHidden())
        # It's the user's pick, so it's kept through Recalculation.
        exception = self.descents.grammar_exception_of(self.daughter, GrammarRecordKind.MORPHOLOGICAL_TYPE)
        assert exception is not None
        self.assertEqual(exception.setting, int(MorphologicalType.FUSIONAL))
        self.window.recalculate(self.daughter)
        self.assertTrue(page.word_order_card.type_hint.isHidden())
        self.assertEqual(type_hint_text(self.daughter), "")

    def test_picking_another_type_by_hand_brings_the_hint(self):
        page = self.show(self.proto)
        box = page.word_order_card.morphological_type
        box.setCurrentIndex(box.findData(MorphologicalType.ISOLATING))
        hint = page.word_order_card.type_hint
        self.assertFalse(hint.isHidden())
        self.assertIn("looks agglutinative, but it's labelled isolating", hint.text.text())
        self.assertEqual(hint.use_button.text(), "Use Agglutinative")

    def test_editing_rules_on_the_page_updates_the_hint(self):
        page = self.show(self.proto)
        hint = page.word_order_card.type_hint
        self.assertTrue(hint.isHidden())
        # Removing every rule through the rules card leaves bare Roots, which look isolating.
        card = page.rules_card
        for rule in list(self.proto.grammar.inflection_rules):
            self.proto.grammar.remove_inflection_rule(rule)
        card.changed.emit()
        self.assertFalse(hint.isHidden())
        self.assertIn("looks isolating", hint.text.text())

    def test_no_report_line_when_it_matches(self):
        dialog = RecalculationReportDialog(self.daughter, self.project.recalculate(self.daughter))
        self.dialogs.append(dialog)
        self.assertTrue(dialog.type_hint.isHidden())

    def test_dark_theme(self):
        # The hint draws on the theme's soft accent, in both themes.
        self.proto.grammar.morphological_type = MorphologicalType.FUSIONAL
        page = self.show(self.proto)
        hint = page.word_order_card.type_hint
        self.assertFalse(hint.isHidden())
        theme.mode = "dark"
        theme.apply(app)
        self.assertFalse(hint.icon.pixmap().isNull())
        theme.mode = "light"
        theme.apply(app)

if __name__ == "__main__":
    unittest.main()
