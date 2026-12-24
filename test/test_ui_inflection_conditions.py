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
from lexicon import AffixType, MorphemeRole
from sound_context import Context
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestInflectionConditionsUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["p", "n", "a"])
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def test_condition_field_and_rule_order(self):
        # First, set up nouns with case, two Roots, and two shapes of one suffix.
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        noun = grammar.add_part_of_speech("noun")
        case = grammar.add_category("case", [noun])
        accusative = grammar.add_value(case, "accusative")
        pa = lexicon.add("pa", ["house"])
        pan = lexicon.add("pan", ["bread"])
        for entry in (pa, pan):
            grammar.set_part_of_speech(entry, noun)
        after_vowel = lexicon.add("n", ["ACC"])
        lexicon.set_morpheme_role(after_vowel, MorphemeRole.AFFIX, AffixType.SUFFIX)
        elsewhere = lexicon.add("an", ["ACC"])
        lexicon.set_morpheme_role(elsewhere, MorphemeRole.AFFIX, AffixType.SUFFIX)
        vowel = self.language.get_class("Vowel")
        card = self.window.grammar_page.rules_card
        card.refresh()
        card.values_list.item(0).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        # Then add -an with no condition, and -n after a vowel, picked in the WHEN row.
        card.affix_picker.setCurrentIndex(card.affix_picker.findData(elsewhere.id))
        card.add_rule()
        card.list.setCurrentItem(None)
        card.affix_picker.setCurrentIndex(card.affix_picker.findData(after_vowel.id))
        card.before_picker.set_side(vowel)
        card.add_rule()
        noun_class = grammar.default_inflection_class(noun)
        first, second = noun_class.rules
        self.assertTrue(first.condition.is_empty)
        self.assertEqual(second.condition, Context(vowel, None))
        self.assertEqual(card.list.item(1).text(), "2. ACC    -n  ‘ACC’  / Vowel _")  # pyright: ignore[reportOptionalMemberAccess]
        # The fallback is first, so it wins everywhere.
        self.assertEqual(str(grammar.paradigm(pa).cell([accusative]).form), "paan")
        # Moving the conditioned rule up makes it win after a vowel.
        card.list.setCurrentRow(1)
        card.move_rule(-1)
        self.assertEqual(noun_class.rules, (second, first))
        self.assertTrue(card.list.item(0).text().startswith("1. ACC    -n"))  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(str(grammar.paradigm(pa).cell([accusative]).form), "pan")
        self.assertEqual(str(grammar.paradigm(pan).cell([accusative]).form), "panan")
        # Picking the rule shows its condition, and saving with anything takes it off.
        card.list.setCurrentRow(0)
        self.assertIs(card.before_picker.side(), vowel)
        card.before_picker.set_side(None)
        card.save_rule()
        self.assertTrue(second.condition.is_empty)
        self.assertEqual(str(grammar.paradigm(pan).cell([accusative]).form), "pann")

if __name__ == "__main__":
    unittest.main()
