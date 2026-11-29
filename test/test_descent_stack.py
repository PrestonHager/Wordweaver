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
from grammar_exception import GrammarContent
from language_change import Scope
from lexicon import Form
from phonotactics import StressRule
from recalculation_report_dialog import report_summary
from suprasegmentals import Suprasegmentals
from test.test_competing_forms import CompetingFormsTestCase  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from test.test_inherited_paradigms import InheritedParadigmTestCase  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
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
        # Taking off the inherited rule is kept as a Grammar Exception, or Recalculating would put it back (ADR 0005).
        grammar = self.daughter.grammar
        before = GrammarContent.of(grammar)
        grammar.remove_inflection_rule(grammar.inflection_rules[0])
        self.descents.keep_grammar_edits(self.daughter, before)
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

class TestLookingAlongTheLink(InheritedParadigmTestCase):
    """Preview, Trace, and Stages run the same Changes as Recalculation: Scopes apply, and Changes that are off are skipped."""

    def setUp(self):
        super().setUp()
        # Fronting only hits cat now, which has no o, and the palatal step is off. So nothing fronts, and the forms stay put.
        self.descents.set_scope(self.fronting, Scope.sporadic([self.cat]))
        self.palatal = self.descents.changes(self.link)[0]
        self.palatal.enabled = False
        self.stage = self.descents.add_stage(self.link, "Middle Test", 2)
        self.project.recalculate(self.daughter)

    def daughter_form(self, earlier) -> str:
        return str(self.inherited(earlier).form)

    def test_trace_matches_recalculation(self):
        for earlier in (self.foot, self.cat):
            with self.subTest(entry=earlier.glosses[0]):
                trace = self.descents.trace(self.link, earlier)
                # The Change that's off isn't a step. Fronting is, but does nothing outside its Scope.
                self.assertNotIn(self.palatal, [step.change for step in trace.steps])
                self.assertFalse(next(step for step in trace.steps if step.change is self.fronting).changed)
                self.assertEqual(str(trace.end), self.daughter_form(earlier))

    def test_a_stage_matches_tracing_up_to_it(self):
        drafts = {draft.earlier.id: str(draft.form) for draft in self.descents.stage_lexicon(self.stage)}
        for earlier in (self.foot, self.cat):
            trace = self.descents.trace(self.link, earlier)
            # The Stage is after two Changes, counting the one that's off, so only fronting has run, and it's not in fronting's Scope.
            steps = [step for step in trace.steps if step.change in self.descents.changes_before(self.stage)]
            self.assertEqual(drafts[earlier.id], str(steps[-1].after if steps else trace.start))

    def test_a_stage_at_the_end_matches_recalculation(self):
        self.descents.move_stage(self.stage, len(self.descents.changes(self.link)))
        for draft in self.descents.stage_lexicon(self.stage):
            if draft.earlier in (self.foot, self.cat):
                self.assertEqual(str(draft.form), self.daughter_form(draft.earlier))

    def test_preview_keeps_the_scope(self):
        # Fronting is Sporadic on cat, which has no o, so even an edit to it changes nothing.
        self.assertEqual(self.descents.preview_change(self.fronting, "o > ø"), [])

    def test_preview_matches_recalculation_after_a_scope_change(self):
        i_loss = self.descents.changes(self.link)[3]
        self.descents.set_scope(i_loss, Scope.sporadic([self.cat]))
        self.assertEqual(self.descents.preview_change(i_loss), [])
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter_form(self.plural_suffix), "i")
        self.descents.set_scope(i_loss, Scope.sporadic([self.plural_suffix]))
        rows = self.descents.preview_change(i_loss)
        self.project.recalculate(self.daughter)
        self.assertEqual([(row.entry, str(row.after)) for row in rows], [(self.plural_suffix, "")])
        self.assertEqual(self.daughter_form(self.plural_suffix), "")

class TestSyllableChanges(unittest.TestCase):
    """#77's Changes that split Forms into syllables, with the fingerprint (#80), Trace and Preview (#76), and the report."""

    def setUp(self):
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["p", "t", "k", "x", "s", "a", "i", "u"])
        self.proto.phonotactics.add_syllable_structure("(C)V(C)")
        self.proto.suprasegmentals = Suprasegmentals(stress=True)
        self.good = self.proto.lexicon.add("pak", ["good"])
        # Two consonants can't end a (C)V(C) syllable, so this one can't be split.
        self.bad = self.proto.lexicon.add("kakk", ["bad"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def up_to_date(self):
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_the_parents_phonotactics_count_for_a_syllable_change(self):
        self.descents.add_sound_change(self.link, "k > x / {Coda}")
        self.up_to_date()
        self.proto.phonotactics.stress_rule = StressRule.FINAL
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.up_to_date()
        self.proto.phonotactics.add_syllable_structure("(C)V(C)(C)")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.assertEqual(self.project.recalculate(self.daughter).problems, ())

    def test_they_dont_count_for_plain_changes(self):
        self.descents.add_sound_change(self.link, "k > x / _#")
        self.up_to_date()
        self.proto.phonotactics.stress_rule = StressRule.FINAL
        self.proto.phonotactics.add_syllable_structure("(C)V(C)(C)")
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_trace_preview_and_the_report_keep_skipped_forms(self):
        change = self.descents.add_sound_change(self.link, "k > x / {Coda}")
        report = self.project.recalculate(self.daughter)
        [problem] = report.problems
        self.assertIs(problem.entry, self.bad)
        self.assertIn("Some Changes skipped 1 Form", report_summary(self.daughter, report))
        trace = self.descents.trace(self.link, self.bad)
        self.assertEqual(trace.problems, [problem.message])
        self.assertEqual(trace.steps[0].problem, problem.message)
        self.assertEqual(self.descents.trace(self.link, self.good).problems, [])
        rows = {row.entry: row for row in self.descents.preview_change(change)}
        self.assertEqual(str(rows[self.good].after), "pax")
        self.assertIsNone(rows[self.good].problem)
        self.assertEqual(rows[self.bad].before, rows[self.bad].after)
        self.assertEqual(rows[self.bad].problem, problem.message)

class TestDetachWithStageExceptions(unittest.TestCase):
    """#88 Detach folding a #85 Exception kept at an Intermediate Stage."""

    def setUp(self):
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "t", "d", "a", "e", "i"])
        self.cat = self.proto.lexicon.add("kata", ["cat"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "a > e")
        self.descents.add_sound_change(self.link, "t > d / V_V")
        self.stage = self.descents.add_stage(self.link, "Middle Test", 1)
        self.project.recalculate(self.daughter)
        self.entry = self.daughter.lexicon.search("cat")[0]
        self.assertEqual(str(self.entry.form), "kede")

    def test_a_stage_form_gets_the_later_changes_when_folded(self):
        # kita is kept at Middle Test, after a > e, so t > d still runs on it: kida. It isn't Recalculated first.
        self.descents.add_exception(self.entry, form=Form.parse("kita"), stage=self.stage)
        report = self.descents.detach(self.link)
        self.assertEqual(report.folded, (self.entry,))
        self.assertEqual(str(self.entry.form), "kida")
        self.assertFalse(self.entry.is_inherited)
        self.assertEqual(self.descents.exceptions_into(self.daughter), [])

    def test_it_matches_recalculating_first(self):
        self.descents.add_exception(self.entry, form=Form.parse("kita"), stage=self.stage)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.entry.form), "kida")
        self.descents.detach(self.link)
        self.assertEqual(str(self.entry.form), "kida")

class TestDetachWithCompetingForms(CompetingFormsTestCase):
    """#88 Detach on a #89 Creole whose dog has Competing Forms, /kada/ from West and /gata/ from East."""

    def setUp(self):
        super().setUp()
        self.project.recalculate(self.creole)
        self.dog_entry = self.entry("dog")
        self.assertEqual(len([e for e in self.dog_entry.etymons if e.descent_id is not None]), 2)

    def test_detaching_the_picks_link_drops_the_pick(self):
        self.descents.pick_form(self.dog_entry, self.form("gata"))
        self.assertEqual(self.descents.exception_of(self.dog_entry).descent_id, self.west_link.id)
        self.descents.detach(self.west_link)
        # The Entry still comes down East, so it stays inherited, and the pick goes, since nothing competes any more.
        self.assertTrue(self.dog_entry.is_inherited)
        self.assertIsNone(self.descents.exception_of(self.dog_entry))
        self.project.recalculate(self.creole)
        self.assertEqual(str(self.dog_entry.form), "gata")
        self.assertFalse(self.descents.has_competing_forms(self.dog_entry))

    def test_a_stage_exception_never_moves_to_the_other_link(self):
        stage = self.descents.add_stage(self.west_link, "Early Creole", 0)
        self.descents.add_exception(self.dog_entry, form=self.form("kida"), definitions=[DefinitionContent(("hound",), (), "", None)], stage=stage)
        self.descents.detach(self.west_link)
        moved = self.descents.exception_of(self.dog_entry)
        assert moved is not None and moved.definitions is not None
        # It's folded and goes to East's end: kida at Early Creole, then West's t > d / V_V, gives kida, which East keeps as it is.
        self.assertEqual((moved.descent_id, moved.stage_id, str(moved.form), moved.definitions[0].glosses),
                         (self.east_link.id, None, "kida", ("hound",)))
        self.assertEqual(self.descents.exceptions_into(self.creole), [moved])
        self.project.recalculate(self.creole)
        self.assertEqual(str(self.dog_entry.form), "kida")

    def test_detaching_the_other_link_keeps_the_pick_as_a_form_exception(self):
        self.descents.pick_form(self.dog_entry, self.form("gata"))
        self.descents.detach(self.east_link)
        exception = self.descents.exception_of(self.dog_entry)
        assert exception is not None
        self.assertEqual(str(exception.form), "gata")
        self.project.recalculate(self.creole)
        self.assertEqual(str(self.dog_entry.form), "gata")

class TestPickingWithAStageException(CompetingFormsTestCase):
    def test_a_pick_wins_over_a_stage_exception(self):
        self.project.recalculate(self.creole)
        dog = self.entry("dog")
        stage = self.descents.add_stage(self.west_link, "Early Creole", 0)
        self.descents.add_exception(dog, form=self.form("kati"), stage=stage)
        exception = self.descents.pick_form(dog, self.form("gata"))
        # The pick goes at the end of the link, so no later Change runs on it, and it's the Form the Entry keeps.
        self.assertIsNone(exception.stage_id)
        self.project.recalculate(self.creole)
        self.assertEqual(str(dog.form), "gata")
        self.assertFalse(self.descents.is_unpicked(dog))

class TestDetachAndFollowSource(unittest.TestCase):
    """#88 Detach with #92's Loanwords that follow their source."""

    def setUp(self):
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "t", "s", "p", "a", "o"])
        self.cat = self.proto.lexicon.add("kata", ["cat"])
        self.lender = self.project.add_language("Lender")
        self.lender.inventory.set_symbols(["s", "p", "a", "o"])
        self.frog = self.lender.lexicon.add("sapo", ["frog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)
        self.entry = self.daughter.lexicon.search("cat")[0]
        self.loan = self.descents.add_etymon(self.entry, self.frog)

    def test_a_detached_entrys_loanword_can_follow_its_source(self):
        # While it's inherited, Recalculation rebuilds it from the parent, so it can't follow.
        self.assertIsNotNone(self.descents.follow_problem(self.entry, self.loan))
        self.descents.detach(self.link)
        self.assertIsNone(self.descents.follow_problem(self.entry, self.loan))
        self.descents.set_follows_source(self.entry, self.loan)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.entry.form), "sapo")
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        # The detached link doesn't count any more, but the source does.
        self.proto.lexicon.edit(self.cat, form="kato")
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.lender.lexicon.edit(self.frog, form="sopo")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.entry.form), "sopo")

if __name__ == "__main__":
    unittest.main()
