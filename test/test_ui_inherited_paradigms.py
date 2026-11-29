# test/test_ui_inherited_paradigms.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from lexicon import AffixType, MorphemeRole
from main import App
from paradigm_table import irregular_description
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestInheritedParadigmsUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["f", "t", "o", "i"])
        grammar = self.proto.grammar
        noun = grammar.add_part_of_speech("Noun")
        number = grammar.add_category("Number", [noun])
        grammar.add_value(number, "singular")
        self.plural = grammar.add_value(number, "plural")
        suffix = self.proto.lexicon.add("i", ["PL"])
        self.proto.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [self.plural], suffix)
        self.foot = self.proto.lexicon.add("fot", ["foot"])
        grammar.set_part_of_speech(self.foot, noun)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        link = self.project.descents.links_into(self.daughter)[0]
        # t only changes before the plural -i, so the daughter's inherited rule makes /foti/, but the cell evolves into /fosi/.
        self.project.descents.add_sound_change(link, "t > s / _i")
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def test_recalculating_reports_and_shows_the_irregular_forms(self):
        self.window._update_project_view()
        self.window.recalculate(self.daughter)
        self.assertIn("Irregular Forms: 1 new, 0 changed, 0 removed.", self.window.status_bar.currentMessage())
        self.assertIn("Grammar: 1 new, ", self.window.status_bar.currentMessage())
        foot = next(e for e in self.daughter.lexicon if str(e.form) == "fot")
        grammar = self.daughter.grammar
        # The daughter inherits the plural rule, but the evolved fosi isn't what it makes, so it's kept.
        cell = next(cell for cell in grammar.paradigm(foot) if cell.is_irregular)
        self.assertEqual(str(cell.form), "fosi")
        self.assertEqual(irregular_description(cell, grammar), "Irregular Form, from Recalculating, instead of /foti/")
        # A Recalculation that changes nothing still says so.
        self.window.recalculate(self.daughter)
        self.assertIn("already up to date", self.window.status_bar.currentMessage())

if __name__ == "__main__":
    unittest.main()
