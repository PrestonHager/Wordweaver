import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from main import App
from grammar import InflectionAction
from lexicon import AffixType, MorphemeRole
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestRootChangesUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["s", "ŋ", "d", "i", "a"])
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def test_add_and_edit_a_root_change(self):
        # First, set up verbs with tense, sing, and a -d suffix.
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        verb = grammar.add_part_of_speech("verb")
        tense = grammar.add_category("tense", [verb])
        past = grammar.add_value(tense, "past")
        sing = lexicon.add("siŋ", ["sing"])
        grammar.set_part_of_speech(sing, verb)
        suffix = lexicon.add("d", ["PST"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        card = self.window.grammar_page.rules_card
        card.refresh()
        card.values_list.item(0).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        # The Affix fields show until you pick a sound change.
        self.assertFalse(card.affix_picker.isHidden())
        self.assertTrue(card.change_row.isHidden())
        card.action_picker.setCurrentIndex(card.action_picker.findData(int(InflectionAction.ROOT_CHANGE)))
        self.assertTrue(card.affix_picker.isHidden())
        self.assertFalse(card.change_row.isHidden())
        # Then add i → a / _ ŋ, picked next to the WHEN row.
        card.change_from_picker.setCurrentIndex(card.change_from_picker.findData("i"))
        card.change_to_picker.setCurrentIndex(card.change_to_picker.findData("a"))
        card.after_picker.set_side(self.language.inventory.get("ŋ"))
        card.add_rule()
        verbs = grammar.default_inflection_class(verb)
        (rule,) = verbs.rules
        self.assertTrue(rule.is_root_change)
        self.assertEqual(card.list.item(0).text(), "1. PST    i → a / _ ŋ")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(str(grammar.paradigm(sing).cell([past]).form), "saŋ")
        # Picking the rule again shows its change.
        card.list.setCurrentItem(None)
        card.action_picker.setCurrentIndex(0)
        card.list.setCurrentRow(0)
        self.assertIs(card._picked_action(), InflectionAction.ROOT_CHANGE)
        self.assertEqual(card.change_from_picker.currentData(), "i")
        self.assertEqual(card.change_to_picker.currentData(), "a")
        # Saving with nothing for Y makes it a deletion.
        card.change_to_picker.setCurrentIndex(card.change_to_picker.findData(""))
        card.save_rule()
        self.assertIsNone(rule.change_to)
        self.assertEqual(str(grammar.paradigm(sing).cell([past]).form), "sŋ")
        self.assertEqual(card.list.item(0).text(), "1. PST    i → ∅ / _ ŋ")  # pyright: ignore[reportOptionalMemberAccess]
        # Switching to an Affix turns it into an Affix rule.
        card.action_picker.setCurrentIndex(card.action_picker.findData(int(InflectionAction.AFFIX)))
        card.affix_picker.setCurrentIndex(card.affix_picker.findData(suffix.id))
        card.after_picker.set_side(None)
        card.save_rule()
        self.assertIs(rule.action, InflectionAction.AFFIX)
        self.assertEqual(str(grammar.paradigm(sing).cell([past]).form), "siŋd")

if __name__ == "__main__":
    unittest.main()
