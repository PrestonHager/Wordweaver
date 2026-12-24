import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialogButtonBox

from derive_dialog import DeriveDialog
from grammar import InflectionAction
from lexicon import AffixType, MorphemeRole
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestDerivationActionsUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["s", "ŋ", "k", "t", "n", "i", "a", "o"])
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        self.verb = grammar.add_part_of_speech("verb")
        self.noun = grammar.add_part_of_speech("noun")
        self.sing = lexicon.add("siŋ", ["sing"])
        lexicon.set_morpheme_role(self.sing, MorphemeRole.ROOT)
        grammar.set_part_of_speech(self.sing, self.verb)
        self.suffix = lexicon.add("n", ["NMLZ"])
        lexicon.set_morpheme_role(self.suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.window = App(self.project)
        self.card = self.window.grammar_page.derivation_card
        self.card.refresh()
        self.card.source_picker.setCurrentIndex(self.card.source_picker.findData(self.verb.id))
        self.card.target_picker.setCurrentIndex(self.card.target_picker.findData(self.noun.id))

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def test_card_has_the_same_action_fields_as_the_inflection_card(self):
        # Both cards use the one set of fields, not copies of it.
        fields = self.card.action_fields
        self.assertIs(type(fields), type(self.window.grammar_page.rules_card.action_fields))
        # The Affix fields show until you pick a sound change.
        self.assertFalse(fields.affix_picker.isHidden())
        self.assertTrue(fields.change_row.isHidden())
        fields.action_picker.setCurrentIndex(fields.action_picker.findData(int(InflectionAction.ROOT_CHANGE)))
        self.assertTrue(fields.affix_picker.isHidden())
        self.assertFalse(fields.change_row.isHidden())

    def test_add_and_edit_a_root_change_rule(self):
        grammar = self.language.grammar
        fields = self.card.action_fields
        # First, add i → o / _ ŋ.
        fields.action_picker.setCurrentIndex(fields.action_picker.findData(int(InflectionAction.ROOT_CHANGE)))
        fields.change_from_picker.setCurrentIndex(fields.change_from_picker.findData("i"))
        fields.change_to_picker.setCurrentIndex(fields.change_to_picker.findData("o"))
        fields.after_picker.set_side(self.language.inventory.get("ŋ"))
        self.card.add_rule()
        (rule,) = grammar.derivation_rules
        self.assertTrue(rule.is_root_change)
        self.assertEqual(self.card.list.item(0).text(), "verb → noun    i → o / _ ŋ")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(str(grammar.derived_form(self.sing, rule)), "soŋ")
        # Picking the rule again shows its change.
        self.card.list.setCurrentItem(None)
        fields.action_picker.setCurrentIndex(0)
        self.card.list.setCurrentRow(0)
        self.assertIs(fields.picked_action(), InflectionAction.ROOT_CHANGE)
        self.assertEqual(fields.change_from_picker.currentData(), "i")
        self.assertEqual(fields.change_to_picker.currentData(), "o")
        # Then switch it to the suffix, after a vowel. That doesn't fit sing anymore.
        fields.action_picker.setCurrentIndex(fields.action_picker.findData(int(InflectionAction.AFFIX)))
        fields.affix_picker.setCurrentIndex(fields.affix_picker.findData(self.suffix.id))
        fields.before_picker.set_side(self.language.get_class("Vowel"))
        fields.after_picker.set_side(None)
        self.card.save_rule()
        self.assertFalse(rule.is_root_change)
        self.assertIs(grammar.affix_of(rule), self.suffix)
        self.assertEqual(self.card.list.item(0).text(), "verb → noun    -n  ‘NMLZ’  / Vowel _")  # pyright: ignore[reportOptionalMemberAccess]
        with self.assertRaises(ValueError):
            grammar.derived_form(self.sing, rule)

    def test_x_to_x_is_refused_before_anything_changes(self):
        fields = self.card.action_fields
        fields.action_picker.setCurrentIndex(fields.action_picker.findData(int(InflectionAction.ROOT_CHANGE)))
        fields.change_from_picker.setCurrentIndex(fields.change_from_picker.findData("i"))
        fields.change_to_picker.setCurrentIndex(fields.change_to_picker.findData("i"))
        self.card.add_rule()
        self.assertEqual(self.language.grammar.derivation_rules, [])
        self.assertFalse(self.card.error.isHidden())

    def test_derive_dialog_says_when_the_condition_does_not_fit(self):
        grammar = self.language.grammar
        rule = grammar.add_root_change_derivation_rule(self.verb, self.noun, "a", "o")
        dialog = DeriveDialog(self.language, self.sing, self.window, available=QSize(800, 600))
        self.assertEqual(dialog.rule_picker.currentText(), "verb → noun a → o")
        self.assertIn("nothing to change", dialog.preview.text())
        ok = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert ok is not None
        self.assertFalse(ok.isEnabled())
        self.assertIs(dialog.picked(), rule)

if __name__ == "__main__":
    unittest.main()
