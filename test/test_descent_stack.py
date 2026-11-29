# test/test_descent_stack.py
#
# How the spec #21 Descent pieces fit together: the out-of-date fingerprint (#80) with Paradigms (#82), Exceptions (#83),
# Stages (#84), and Scopes (#81); Exceptions with Recalculated Irregular Forms; and Preview, Trace, and Stages (#76, #84)
# with Scopes and Changes that are turned off (#81, #75).

import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import DefinitionContent
from descent_fingerprint import scope_inputs
from grammar import IrregularOrigin
from language_change import Scope
from lexicon import Form
from test.test_inherited_paradigms import InheritedParadigmTestCase
from wordweaver_project import Project

class TestFingerprintInputs(InheritedParadigmTestCase):
    def up_to_date(self):
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def assert_marks_it(self, edit):
        self.up_to_date()
        edit()
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.up_to_date()

    def test_the_parents_grammar_counts(self):
        self.give_the_daughter_its_plural_rule()
        grammar = self.proto.grammar
        rule = grammar.inflection_rules[0]
        edits = {
            "Part of Speech": lambda: grammar.set_part_of_speech(self.cat, None),
            "Morpheme role": lambda: self.proto.lexicon.set_morpheme_role(self.foot, self.foot.morpheme_role.WORD),
            "Inflection rule": lambda: grammar.remove_inflection_rule(rule),
            "Value name": lambda: grammar.rename_value(self.plural, "many"),
        }
        for name, edit in edits.items():
            with self.subTest(edit=name):
                self.assert_marks_it(edit)

    def test_the_daughters_grammar_counts(self):
        self.give_the_daughter_its_plural_rule()
        self.up_to_date()
        # The daughter's rules are what the evolved cells are compared with, so a new plural suffix of its own makes cat's plural irregular too.
        grammar = self.daughter.grammar
        grammar.remove_inflection_rule(grammar.inflection_rules[0])
        noun = grammar.find_part_of_speech("Noun")
        assert noun is not None
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [self.daughter_value("plural")], self.affix(self.daughter, "a", "PL"))
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(len(report.irregular_added), 1)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_clearing_a_recalculated_irregular_form_counts(self):
        self.give_the_daughter_its_plural_rule()
        self.up_to_date()
        feet = self.inherited(self.foot)
        self.daughter.grammar.clear_irregular_form(feet, [self.daughter_value("plural")])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        # It comes back, like other hand edits that aren't kept.
        self.assertEqual(len(self.project.recalculate(self.daughter).irregular_added), 1)

    def test_exceptions_count(self):
        self.up_to_date()
        cat = self.inherited(self.cat)
        exception = self.descents.add_exception(cat, form=Form.parse("kot"))
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.up_to_date()
        self.assertEqual(str(cat.form), "kot")
        self.assert_marks_it(lambda: self.descents.remove_exception(exception))
        self.assertEqual(str(cat.form), "kat")

    def test_stages_dont_count(self):
        # Recalculation runs the whole link, so naming a point along it changes nothing.
        self.up_to_date()
        stage = self.descents.add_stage(self.link, "Middle Test", 2)
        self.descents.rename_stage(stage, "Old Test")
        self.descents.move_stage(stage, 1)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.descents.remove_stage(stage)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_scopes_count(self):
        self.assert_marks_it(lambda: self.descents.set_scope(self.fronting, Scope.sporadic([self.cat])))
        self.assert_marks_it(lambda: self.descents.set_scope(self.fronting, Scope.regular(parts_of_speech=[self.noun])))

    def test_tags_only_count_for_a_change_that_filters_by_them(self):
        old = self.project.tags.add("old")
        self.up_to_date()
        self.proto.lexicon.tag(self.cat, old)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.descents.set_scope(self.fronting, Scope.regular(tags=[old]))
        self.assert_marks_it(lambda: self.proto.lexicon.tag(self.foot, old))

    def test_scope_inputs_dont_depend_on_set_order(self):
        verb = self.proto.grammar.add_part_of_speech("Verb")
        tags = [self.project.tags.add(name) for name in ("old", "rare", "loan")]
        scope = Scope.sporadic([self.foot, self.cat], parts_of_speech=[verb, self.noun], tags=tags)
        self.descents.set_scope(self.fronting, scope)
        inputs = scope_inputs(scope, self.proto)
        self.assertEqual(inputs[2], tuple(sorted((self.noun.id, verb.id))))
        self.assertEqual(inputs[4], tuple(sorted(tag.id for tag in tags)))
        # So a loaded Project, with new objects in its sets, is still up to date.
        self.give_the_daughter_its_plural_rule()
        self.up_to_date()
        loaded = self.round_trip()
        daughter = next(language for language in loaded.languages if language.name == "Test")
        self.assertFalse(loaded.descents.is_out_of_date(daughter))

class TestExceptionsAndIrregularForms(InheritedParadigmTestCase):
    """An Exception's Form replaces the Entry's, so Recalculation doesn't keep Irregular Forms for it from the parent's Paradigm."""

    def setUp(self):
        super().setUp()
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        self.feet = self.inherited(self.foot)
        self.plural_cell = [self.daughter_value("plural")]

    def plural_form(self) -> str:
        cell = next(c for c in self.daughter.grammar.paradigm(self.feet) if c.values == tuple(self.plural_cell))
        return str(cell.form)

    def test_without_an_exception_feet_is_irregular(self):
        self.assertEqual(self.plural_form(), "føt")

    def test_a_form_exception_inflects_by_the_daughters_rules(self):
        self.descents.add_exception(self.feet, form=Form.parse("fit"))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(str(self.feet.form), "fit")
        self.assertEqual(len(report.irregular_removed), 1)
        self.assertEqual(self.daughter.grammar.irregular_forms_of(self.feet), [])
        self.assertEqual(self.plural_form(), "fit")
        # Doing it again changes nothing.
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

    def test_a_definitions_exception_keeps_the_irregular_form(self):
        self.descents.add_exception(self.feet, definitions=[DefinitionContent(("leg end",), (), "", None)])
        self.project.recalculate(self.daughter)
        self.assertEqual(self.plural_form(), "føt")

    def test_hand_made_irregular_forms_stay(self):
        self.daughter.grammar.set_irregular_form(self.feet, self.plural_cell, "fiti")
        self.descents.add_exception(self.feet, form=Form.parse("fit"))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.plural_form(), "fiti")
        self.assertEqual([f.origin for f in self.daughter.grammar.irregular_forms_of(self.feet)], [IrregularOrigin.HAND_MADE])

    def test_removing_the_exception_brings_feet_back(self):
        exception = self.descents.add_exception(self.feet, form=Form.parse("fit"))
        self.project.recalculate(self.daughter)
        self.descents.remove_exception(exception)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(str(self.feet.form), "fot")
        self.assertEqual(len(report.irregular_added), 1)
        self.assertEqual(self.plural_form(), "føt")

    def test_it_round_trips(self):
        self.descents.add_exception(self.feet, form=Form.parse("fit"))
        self.project.recalculate(self.daughter)
        loaded: Project = self.round_trip()
        daughter = next(language for language in loaded.languages if language.name == "Test")
        self.assertFalse(loaded.descents.is_out_of_date(daughter))
        self.assertTrue(loaded.recalculate(daughter).is_empty)

if __name__ == "__main__":
    unittest.main()
