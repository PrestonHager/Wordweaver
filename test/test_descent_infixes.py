# test/test_descent_infixes.py
#
# A daughter inheriting infix and circumfix rules (#182-#187) through Recalculation (ADR 0005): the rules come down with their
# Morpheme action, and the inherited Affixes keep their Infix Position and circumfix split, in the daughter's own terms.

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import InflectionAction
from lexicon import AffixType, InfixEdge, MorphemeRole
from wordweaver_project import Project

class TestInheritingInfixesAndCircumfixes(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["s", "l", "t", "m", "p", "g", "u", "a", "i", "e"])
        grammar, lexicon = self.proto.grammar, self.proto.lexicon
        self.verb = grammar.add_part_of_speech("verb")
        aspect = grammar.add_category("aspect", [self.verb])
        grammar.add_value(aspect, "plain")
        self.actor = grammar.add_value(aspect, "actor focus", "AV")
        self.participle = grammar.add_value(aspect, "participle", "PTCP")
        for form, gloss in (("sulat", "write"), ("spil", "play")):
            root = lexicon.add(form, [gloss])
            lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
            grammar.set_part_of_speech(root, self.verb)
        # <um> goes in after the first consonant, so sulat gives sumulat, and ge-…-t goes round the Root, so spil gives gespilt.
        self.um = lexicon.add("um", ["AV"])
        lexicon.set_morpheme_role(self.um, MorphemeRole.AFFIX, AffixType.INFIX)
        grammar.set_infix_position(self.um, InfixEdge.AFTER_FIRST, self.proto.get_class("Consonant"))
        self.get = lexicon.add("get", ["PTCP"])
        lexicon.set_morpheme_role(self.get, MorphemeRole.AFFIX, AffixType.CIRCUMFIX)
        lexicon.set_circumfix_split(self.get, 2)
        verbs = grammar.default_inflection_class(self.verb)
        grammar.add_inflection_rule(verbs, [self.actor], self.um)
        grammar.add_inflection_rule(verbs, [self.participle], self.get)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def inherited(self, earlier):
        return next(e for e in self.daughter.lexicon if any(t.earlier_entry_id == earlier.id for t in e.etymons))

    def cell(self, root_form: str, value: str) -> str:
        grammar = self.daughter.grammar
        entry = next(e for e in self.daughter.lexicon if str(e.form) == root_form)
        values = {v.name: v for c in grammar.categories for v in c.values}
        return str(grammar.paradigm(entry)[[values[value]]].form)

    def test_the_daughter_inherits_both_rules_and_their_affixes(self):
        self.project.recalculate(self.daughter)
        grammar = self.daughter.grammar
        um, get = self.inherited(self.um), self.inherited(self.get)
        self.assertEqual((um.affix_type, get.affix_type), (AffixType.INFIX, AffixType.CIRCUMFIX))
        # The Infix Position names the daughter's own Consonant Class, and the split comes down as it is.
        position = um.infix_position
        assert position is not None
        self.assertEqual(position.edge, InfixEdge.AFTER_FIRST)
        self.assertIs(grammar.infix_class_of(um), self.daughter.get_class("Consonant"))
        self.assertEqual(get.circumfix_split, 2)
        rules = {r.affix_id: r for r in grammar.inflection_rules}
        self.assertEqual({rules[um.id].action, rules[get.id].action}, {InflectionAction.AFFIX})
        self.assertTrue(rules[um.id].is_inherited and rules[get.id].is_inherited)
        self.assertEqual(self.cell("sulat", "actor focus"), "sumulat")
        self.assertEqual(self.cell("spil", "participle"), "gespilt")

    def test_sound_changes_run_on_the_infixed_and_circumfixed_cells(self):
        self.descents.add_sound_change(self.link, "u > o")
        self.descents.add_sound_change(self.link, "e > i")
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.um).form), "om")
        self.assertEqual(str(self.inherited(self.get).form), "git")
        self.assertEqual(self.cell("solat", "actor focus"), "somolat")
        self.assertEqual(self.cell("spil", "participle"), "gispilt")
        # Nothing's irregular, since the daughter's own rules make the same Forms.
        self.assertEqual(self.daughter.grammar.irregular_forms, [])

    def test_they_survive_saving(self):
        self.project.recalculate(self.daughter)
        file = path.join(self.temp_dir.name, "family.wwproj")
        self.project.save(file)
        loaded = Project.load(file)
        daughter = loaded.languages[1]
        um = next(e for e in daughter.lexicon if str(e.form) == "um")
        self.assertIs(daughter.grammar.infix_class_of(um), daughter.get_class("Consonant"))
        self.assertFalse(loaded.descents.is_out_of_date(daughter))

    def test_moving_the_parents_infix_puts_the_daughter_out_of_date(self):
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.proto.grammar.set_infix_position(self.um, InfixEdge.BEFORE_LAST, self.proto.get_class("Vowel"))
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        um = self.inherited(self.um)
        assert um.infix_position is not None
        self.assertEqual(um.infix_position.edge, InfixEdge.BEFORE_LAST)
        self.assertIs(self.daughter.grammar.infix_class_of(um), self.daughter.get_class("Vowel"))

if __name__ == '__main__':
    unittest.main()
