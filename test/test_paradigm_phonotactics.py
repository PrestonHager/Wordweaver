# test/test_paradigm_phonotactics.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, MorphemeRole
from phonotactics import CantSyllabify
from wordweaver_project import Project

class TestParadigmPhonotactics(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        # Syllables are (C)V(C), so a word can't end in two consonants.
        self.language.inventory.set_symbols(["p", "t", "k", "a", "i"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        grammar = self.language.grammar
        self.noun = grammar.add_part_of_speech("noun")
        self.number = grammar.add_category("number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular")
        self.plural = grammar.add_value(self.number, "plural")
        self.house = self.language.lexicon.add("pa", ["house"])
        grammar.set_part_of_speech(self.house, self.noun)

    def tearDown(self):
        self.temp_dir.cleanup()

    def add_plural(self, form: str):
        lexicon = self.language.lexicon
        suffix = lexicon.add(form, ["PL"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar = self.language.grammar
        grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [self.plural], suffix)

    def test_bad_inflected_form_gets_a_warning(self):
        # The plural ending makes /pakt/, which can't be split into (C)V(C) syllables.
        self.add_plural("kt")
        paradigm = self.language.paradigm(self.house)
        singular = paradigm.cell([self.singular])
        plural = paradigm.cell([self.plural])
        self.assertEqual(singular.violations, ())
        self.assertEqual(str(plural.form), "pakt")
        self.assertEqual(len(plural.violations), 1)
        self.assertIsInstance(plural.violations[0], CantSyllabify)
        self.assertIn("/pakt/", plural.violations[0].message)

    def test_good_inflected_forms_have_no_warnings(self):
        self.add_plural("ti")
        paradigm = self.language.paradigm(self.house)
        self.assertEqual(str(paradigm.cell([self.plural]).form), "pati")
        self.assertTrue(all(cell.violations == () for cell in paradigm))

    def test_irregular_forms_get_checked_too(self):
        # The rules make a fine /pati/, but the Irregular Form /pakt/ breaks the syllables.
        self.add_plural("ti")
        self.language.grammar.set_irregular_form(self.house, [self.plural], "pakt")
        plural = self.language.paradigm(self.house).cell([self.plural])
        self.assertTrue(plural.is_irregular)
        self.assertEqual(str(plural.regular_form), "pati")
        self.assertEqual(len(plural.violations), 1)
        self.assertIn("/pakt/", plural.violations[0].message)
        # Then a good Irregular Form clears the warning.
        self.language.grammar.set_irregular_form(self.house, [self.plural], "pik")
        self.assertEqual(self.language.paradigm(self.house).cell([self.plural]).violations, ())

    def test_violations_never_stop_the_paradigm(self):
        # With no Syllable Structures every Form breaks the rules, but the Paradigm is still all there.
        self.language.phonotactics.remove_syllable_structure(self.language.phonotactics.syllable_structures[0])
        self.add_plural("kt")
        paradigm = self.language.paradigm(self.house)
        self.assertEqual({str(cell.form) for cell in paradigm}, {"pa", "pakt"})
        self.assertTrue(all(cell.violations for cell in paradigm))
        # The Grammar on its own builds the same cells, just without checking them.
        bare = self.language.grammar.paradigm(self.house)
        self.assertEqual(bare.forms(), paradigm.forms())
        self.assertTrue(all(cell.violations == () for cell in bare))

    def test_violations_follow_the_current_rules_after_loading(self):
        self.add_plural("kt")
        self.project.save(self.file)
        language = Project.load(self.file).languages[0]
        house = language.lexicon.get(self.house.id)
        assert house is not None
        self.assertTrue(language.paradigm(house).cell([self.plural.id]).violations)
        # Loosen the rules, and the warning goes away without anything being saved.
        language.phonotactics.add_syllable_structure("(C)V(C)(C)")
        self.assertEqual(language.paradigm(house).cell([self.plural.id]).violations, ())

if __name__ == "__main__":
    unittest.main()
