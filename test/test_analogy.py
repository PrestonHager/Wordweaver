# test/test_analogy.py
#
# Analogy moves Entries into another Inflection Class's pattern, and an Inflection Class Merge folds one Class into another (#121, spec #23).

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from analogy import Analogy, InflectionClassMerge
from grammar import IrregularOrigin
from grammar_draft import parent_key
from grammar_exception import GrammarContent
from language_change import ChangeKind, Scope
from leveling import Leveling
from sound_change_catalog import ANALOGY, INFLECTION_CLASS_MERGE, catalog
from lexicon import AffixType, MorphemeRole
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

def text(form) -> str:
    return "".join(form.phonemes)

class AnalogyTestCase(unittest.TestCase):
    """Verbs take a past -ta, and Strong verbs change i to o in the past instead, like drive and drove.

    Nouns take a plural -i, and the Old nouns take a plural -ka. The daughter voices t between vowels.
    """

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["d", "r", "i", "f", "o", "k", "a", "t", "s"])
        grammar = self.proto.grammar
        self.verb = grammar.add_part_of_speech("Verb")
        self.noun = grammar.add_part_of_speech("Noun")
        self.tense = grammar.add_category("Tense", [self.verb])
        self.present = grammar.add_value(self.tense, "present")
        self.past = grammar.add_value(self.tense, "past")
        self.number = grammar.add_category("Number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular")
        self.plural = grammar.add_value(self.number, "plural")
        self.weak = grammar.default_inflection_class(self.verb)
        self.strong = grammar.add_inflection_class(self.verb, "Strong")
        self.mixed = grammar.add_inflection_class(self.verb, "Mixed")
        self.nouns = grammar.default_inflection_class(self.noun)
        self.old = grammar.add_inflection_class(self.noun, "Old")
        self.past_suffix = self.affix("ta", "PST")
        self.mixed_suffix = self.affix("s", "PST2")
        self.plural_suffix = self.affix("i", "PL")
        self.old_plural = self.affix("ka", "PL2")
        grammar.add_inflection_rule(self.weak, [self.past], self.past_suffix)
        grammar.add_root_change_rule(self.strong, [self.past], "i", "o")
        grammar.add_inflection_rule(self.mixed, [self.past], self.mixed_suffix)
        grammar.add_inflection_rule(self.nouns, [self.plural], self.plural_suffix)
        grammar.add_inflection_rule(self.old, [self.plural], self.old_plural)
        self.drive = self.word("drif", "drive", self.verb, self.strong)
        self.dive = self.word("dif", "dive", self.verb)
        self.do = self.word("ka", "do", self.verb)
        self.fit = self.word("fit", "fit", self.verb, self.mixed)
        self.foot = self.word("fot", "foot", self.noun, self.old)
        self.rat = self.word("rat", "rat", self.noun)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "t > d / a_a")

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return entry

    def word(self, form: str, gloss: str, part_of_speech, inflection_class=None):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.grammar.set_part_of_speech(entry, part_of_speech)
        if inflection_class is not None:
            self.proto.grammar.set_inflection_class(entry, inflection_class)
        return entry

    def inherited(self, earlier, language=None):
        language = language or self.daughter
        return next(e for e in language.lexicon if any(t.earlier_entry_id == earlier.id for t in e.etymons))

    def daughter_class(self, earlier_class, language=None):
        grammar = (language or self.daughter).grammar
        return next(c for c in grammar.inflection_classes if c.origin is not None and c.origin.source_id == earlier_class.id)

    def class_of(self, earlier, language=None):
        language = language or self.daughter
        return language.grammar.inflection_class_of(self.inherited(earlier, language))

    def cell(self, earlier, value, language=None):
        language = language or self.daughter
        grammar = language.grammar
        daughter_value = next(v for c in grammar.categories for v in c.values if v.origin is not None and v.origin.source_id == value.id)
        return grammar.paradigm(self.inherited(earlier, language)).cell([daughter_value])

    def recalculated_forms(self, earlier, language=None):
        language = language or self.daughter
        return [f for f in language.grammar.irregular_forms_of(self.inherited(earlier, language)) if f.origin is IrregularOrigin.RECALCULATION]

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestAnalogy(AnalogyTestCase):
    def test_analogy_spreads_an_irregular_pattern_to_a_new_entry(self):
        # dive, dived goes by drive, drove and becomes dive, dove.
        self.project.recalculate(self.daughter)
        self.assertEqual(text(self.cell(self.dive, self.past).form), "difta")
        self.descents.add_analogy(self.link, self.strong, "Analogy", "dive goes by drive", scope=Scope.sporadic([self.dive]))
        report = self.project.recalculate(self.daughter)
        self.assertIs(self.class_of(self.dive), self.daughter_class(self.strong))
        self.assertEqual(text(self.cell(self.dive, self.past).form), "dof")
        self.assertIn(self.inherited(self.dive), report.changed)
        # The Entries it didn't pick stay where they were.
        self.assertTrue(self.class_of(self.do).is_default)
        self.assertEqual(self.recalculated_forms(self.dive), [])

    def test_recalculation_irregular_forms_go_where_the_new_pattern_gives_the_evolved_cell(self):
        # ka-ta becomes kada, which the daughter's -ta doesn't make, so it's irregular until do goes by drive.
        self.project.recalculate(self.daughter)
        self.assertEqual([text(f.form) for f in self.recalculated_forms(self.do)], ["kada"])
        self.descents.add_analogy(self.link, self.strong, scope=Scope.sporadic([self.do]))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.recalculated_forms(self.do), [])
        self.assertEqual(len(report.irregular_removed), 1)
        self.assertEqual(text(self.cell(self.do, self.past).form), "ka")

    def test_the_new_pattern_keeps_irregular_forms_the_changes_make(self):
        # The Changes run on the parent's cells made by the model's rules, so an irregular cell in the new pattern stays irregular.
        # row, rows goes by do, and its new past ra-ta becomes rada, which the daughter's -ta doesn't make.
        row = self.word("ra", "row", self.verb, self.mixed)
        self.descents.add_analogy(self.link, self.weak, scope=Scope.sporadic([row]))
        self.project.recalculate(self.daughter)
        self.assertTrue(self.class_of(row).is_default)
        self.assertEqual([text(f.form) for f in self.recalculated_forms(row)], ["rada"])

    def test_a_regular_analogy_takes_every_entry_of_the_models_part_of_speech(self):
        self.descents.add_analogy(self.link, self.strong)
        self.project.recalculate(self.daughter)
        strong = self.daughter_class(self.strong)
        for verb in (self.drive, self.dive, self.do, self.fit):
            self.assertIs(self.class_of(verb), strong)
        # Nouns can't go by a verb Class.
        self.assertTrue(self.class_of(self.rat).is_default)
        self.assertIs(self.class_of(self.foot), self.daughter_class(self.old))

    def test_scope_filters_pick_the_entries_that_move(self):
        tag = self.project.tags.add("old")
        self.proto.lexicon.tag(self.do, tag)
        self.descents.add_analogy(self.link, self.strong, scope=Scope.regular(tags=[tag]))
        self.descents.add_analogy(self.link, self.weak, scope=Scope.regular(inflection_classes=[self.mixed]))
        self.project.recalculate(self.daughter)
        self.assertIs(self.class_of(self.do), self.daughter_class(self.strong))
        self.assertTrue(self.class_of(self.dive).is_default)
        self.assertTrue(self.class_of(self.fit).is_default)
        self.assertIs(self.class_of(self.drive), self.daughter_class(self.strong))

    def test_turned_off_it_does_nothing(self):
        change = self.descents.add_analogy(self.link, self.strong, scope=Scope.sporadic([self.dive]))
        change.enabled = False
        self.project.recalculate(self.daughter)
        self.assertTrue(self.class_of(self.dive).is_default)

    def test_recalculating_twice_changes_nothing_the_second_time(self):
        self.descents.add_analogy(self.link, self.strong, scope=Scope.sporadic([self.dive, self.do]))
        self.project.recalculate(self.daughter)
        report = self.project.recalculate(self.daughter)
        self.assertTrue(report.is_empty)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_it_makes_the_daughter_out_of_date(self):
        self.project.recalculate(self.daughter)
        change = self.descents.add_analogy(self.link, self.strong)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.descents.set_analogy_model(change, self.mixed)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertIs(self.class_of(self.dive), self.daughter_class(self.mixed))

    def test_it_only_takes_the_parents_classes(self):
        other = self.project.add_language("Other")
        verb = other.grammar.add_part_of_speech("Verb")
        with self.assertRaises(ValueError):
            self.descents.add_analogy(self.link, other.grammar.default_inflection_class(verb))
        with self.assertRaises(ValueError):
            self.descents.add_analogy(self.link, self.strong, scope=Scope.sporadic([self.daughter.lexicon.add("x", ["x"])]))

    def test_it_stops_counting_when_its_class_is_removed(self):
        change = self.descents.add_analogy(self.link, self.mixed)
        self.proto.grammar.remove_inflection_class(self.mixed)
        self.assertNotIn(change, self.descents.changes(self.link))
        self.project.recalculate(self.daughter)
        self.assertTrue(self.class_of(self.dive).is_default)

    def test_preview_and_trace_follow_the_draft(self):
        change = self.descents.add_analogy(self.link, self.strong, scope=Scope.sporadic([self.dive]))
        self.assertEqual(self.descents.evolve(self.link, self.dive).inflection_class_key, parent_key(self.strong.id))
        self.assertIsNone(self.descents.evolve(self.link, self.do).inflection_class_key)
        self.assertEqual(change.notation, "Analogy → Strong")

    def test_an_entry_down_a_second_link_gets_the_class_by_name(self):
        other = self.project.add_language("Proto-Other", LanguageKind.PROTO_LANGUAGE)
        other.inventory.set_symbols(["n", "u"])
        verb = other.grammar.add_part_of_speech("Verb")
        strong = other.grammar.add_inflection_class(verb, "Strong")
        nu = other.lexicon.add("nu", ["swim"])
        other.grammar.set_part_of_speech(nu, verb)
        link = self.descents.link(other, self.daughter)
        self.descents.add_analogy(link, strong)
        self.project.recalculate(self.daughter)
        self.assertIs(self.class_of(nu), self.daughter_class(self.strong))

class TestInflectionClassMerge(AnalogyTestCase):
    def test_two_classes_merge_into_one(self):
        self.project.recalculate(self.daughter)
        self.assertEqual(text(self.cell(self.foot, self.plural).form), "fotka")
        change = self.descents.add_class_merge(self.link, self.old, self.nouns, "Inflection Class Merge", "the Old nouns go regular")
        report = self.project.recalculate(self.daughter)
        noun = self.daughter.grammar.find_part_of_speech("Noun")
        assert noun is not None
        names = [c.name for c in self.daughter.grammar.inflection_classes_for(noun)]
        self.assertEqual(len(names), 1)
        self.assertTrue(self.class_of(self.foot).is_default)
        self.assertEqual(text(self.cell(self.foot, self.plural).form), "foti")
        self.assertIn(self.inherited(self.foot), report.changed)
        self.assertEqual(len(report.grammar_removed), 2)  # The Old Class and its rule.
        self.assertEqual(change.notation, f"Old → {self.nouns.name}")

    def test_a_class_merges_into_another_that_isnt_the_default(self):
        self.descents.add_class_merge(self.link, self.mixed, self.strong)
        self.project.recalculate(self.daughter)
        self.assertIs(self.class_of(self.fit), self.daughter_class(self.strong))
        self.assertEqual(text(self.cell(self.fit, self.past).form), "fot")
        self.assertNotIn("Mixed", [c.name for c in self.daughter.grammar.inflection_classes])
        # Its Affix is still a word of the daughter's, just not attached by a rule any more.
        self.assertEqual(self.daughter.grammar.rules_attaching(self.inherited(self.mixed_suffix)), [])

    def test_entries_moved_into_the_merged_class_move_on(self):
        self.descents.add_analogy(self.link, self.mixed, scope=Scope.sporadic([self.dive]))
        self.descents.add_class_merge(self.link, self.mixed, self.strong)
        self.project.recalculate(self.daughter)
        self.assertIs(self.class_of(self.dive), self.daughter_class(self.strong))

    def test_an_analogy_after_its_model_merged_does_nothing(self):
        self.descents.add_class_merge(self.link, self.mixed, self.strong)
        self.descents.add_analogy(self.link, self.mixed, scope=Scope.sporadic([self.dive]))
        self.project.recalculate(self.daughter)
        self.assertTrue(self.class_of(self.dive).is_default)

    def test_the_order_of_the_changes_matters(self):
        # Merged first, then the Old nouns' plural -ka is gone before Analogy could spread it.
        self.descents.add_analogy(self.link, self.old, scope=Scope.sporadic([self.rat]))
        self.descents.add_class_merge(self.link, self.old, self.nouns)
        self.project.recalculate(self.daughter)
        self.assertTrue(self.class_of(self.rat).is_default)
        self.assertEqual(text(self.cell(self.rat, self.plural).form), "rati")

    def test_a_merge_takes_the_whole_class_whatever_its_scope(self):
        change = self.descents.add_class_merge(self.link, self.old, self.nouns)
        self.descents.set_scope(change, Scope.sporadic([self.rat]))
        self.project.recalculate(self.daughter)
        self.assertTrue(self.class_of(self.foot).is_default)

    def test_classes_that_cant_merge(self):
        with self.assertRaises(ValueError):
            self.descents.add_class_merge(self.link, self.strong, self.strong)
        with self.assertRaises(ValueError):
            self.descents.add_class_merge(self.link, self.old, self.strong)
        with self.assertRaises(ValueError):
            self.descents.add_class_merge(self.link, self.weak, self.strong)
        change = self.descents.add_class_merge(self.link, self.mixed, self.strong)
        with self.assertRaises(ValueError):
            self.descents.set_class_merge(change, self.weak, self.strong)
        self.descents.set_class_merge(change, self.strong, self.mixed)
        self.assertEqual((change.merged, change.into), (self.strong, self.mixed))

    def test_grammar_exceptions_on_the_surviving_class_are_kept(self):
        self.project.recalculate(self.daughter)
        before = GrammarContent.of(self.daughter.grammar)
        self.daughter.grammar.rename_inflection_class(self.daughter_class(self.strong), "Ablaut")
        self.descents.keep_grammar_edits(self.daughter, before)
        before = GrammarContent.of(self.daughter.grammar)
        self.daughter.grammar.rename_inflection_class(self.daughter_class(self.mixed), "Sigmatic")
        self.descents.keep_grammar_edits(self.daughter, before)
        self.assertEqual(len(self.descents.grammar_exceptions(self.link)), 2)
        self.descents.add_class_merge(self.link, self.mixed, self.strong)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.class_of(self.fit).name, "Ablaut")
        # The merged Class's Exception goes with it.
        self.assertEqual(len(self.descents.grammar_exceptions(self.link)), 1)

    def test_stages_see_the_classes_as_they_were(self):
        self.descents.add_class_merge(self.link, self.mixed, self.strong)
        stage = self.descents.add_stage(self.link, "Middle Test", 2)
        self.descents.add_analogy(self.link, self.strong, scope=Scope.sporadic([self.dive]))
        language = self.descents.stage_language(stage)
        self.assertEqual(language.entry(self.fit).inflection_class_key, parent_key(self.strong.id))
        self.assertIsNone(language.entry(self.dive).inflection_class_key)
        self.assertIsNone(self.descents.stage_grammar(stage).inflection_class(parent_key(self.mixed.id)))
        self.assertEqual(self.descents.evolve_language(self.link).entry(self.dive).inflection_class_key, parent_key(self.strong.id))

class TestSaving(AnalogyTestCase):
    def test_round_trip(self):
        analogy = self.descents.add_analogy(self.link, self.strong, "Analogy", "dive goes by drive", scope=Scope.sporadic([self.dive]))
        merge = self.descents.add_class_merge(self.link, self.old, self.nouns, "Merge", "the Old nouns go regular")
        merge.enabled = False
        self.project.recalculate(self.daughter)
        project = self.round_trip()
        proto = next(l for l in project.languages if l.name == "Proto-Test")
        daughter = next(l for l in project.languages if l.name == "Test")
        link = project.descents.links_into(daughter)[0]
        sound, loaded_analogy, loaded_merge = project.descents.changes(link)
        assert isinstance(loaded_analogy, Analogy)
        self.assertEqual((loaded_analogy.id, loaded_analogy.name, loaded_analogy.description), (analogy.id, "Analogy", "dive goes by drive"))
        self.assertIs(loaded_analogy.model, proto.grammar.get_inflection_class(self.strong.id))
        self.assertEqual(loaded_analogy.scope.entry_ids, {self.dive.id})
        assert isinstance(loaded_merge, InflectionClassMerge)
        self.assertFalse(loaded_merge.enabled)
        self.assertEqual((loaded_merge.merged.id, loaded_merge.into.id), (self.old.id, self.nouns.id))
        self.assertFalse(project.descents.is_out_of_date(daughter))
        self.assertTrue(project.recalculate(daughter).is_empty)

    def test_a_change_whose_class_is_gone_isnt_saved(self):
        self.descents.add_class_merge(self.link, self.mixed, self.strong)
        self.proto.grammar.remove_inflection_class(self.mixed)
        project = self.round_trip()
        daughter = next(l for l in project.languages if l.name == "Test")
        self.assertEqual(len(project.descents.changes(project.descents.links_into(daughter)[0])), 1)

    def corrupt(self, field: str, value: int):
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for record in contents.records(ChunkType.LANGUAGE_CHANGES):
            if record.kind != ChangeKind.SOUND:
                setattr(record, field, value)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_a_model_class_not_in_the_parent_is_corrupt(self):
        self.descents.add_analogy(self.link, self.strong)
        self.corrupt("analogy_model_class_id", 999999)

    def test_a_merge_that_cant_be_made_is_corrupt(self):
        self.descents.add_class_merge(self.link, self.mixed, self.strong)
        self.corrupt("merged_into_class_id", self.old.id)

class TestCatalog(AnalogyTestCase):
    def entry(self, kind):
        return next(e for e in catalog(None) if e.kind == kind)

    def test_each_kind_has_a_technical_name_and_plain_description(self):
        analogy, merge = self.entry(ANALOGY), self.entry(INFLECTION_CLASS_MERGE)
        self.assertEqual((analogy.name, merge.name), ("Analogy", "Inflection Class Merge"))
        for entry in (analogy, merge):
            self.assertTrue(entry.description and entry.note and entry.needs_classes)
        self.assertFalse(next(e for e in catalog() if e.name == "Lenition").needs_classes)

    def test_adding_from_the_catalog_needs_the_classes(self):
        analogy, merge = self.entry(ANALOGY), self.entry(INFLECTION_CLASS_MERGE)
        with self.assertRaises(ValueError):
            analogy.add_to(self.descents, self.link)
        with self.assertRaises(ValueError):
            merge.add_to(self.descents, self.link, classes=[self.mixed])
        [added] = analogy.add_to(self.descents, self.link, classes=[self.strong])
        assert isinstance(added, Analogy)
        self.assertEqual((added.model, added.name, added.description), (self.strong, analogy.name, analogy.description))
        [merged] = merge.add_to(self.descents, self.link, index=0, classes=[self.mixed, self.strong])
        assert isinstance(merged, InflectionClassMerge)
        self.assertEqual(self.descents.changes(self.link)[0], merged)

class TestWithLeveling(AnalogyTestCase):
    def test_leveling_after_an_analogy_levels_to_the_new_class(self):
        # row goes by do, and ra-ta becomes rada. A Leveling after that makes it regular by the Class it's in now.
        row = self.word("ra", "row", self.verb, self.mixed)
        self.descents.add_analogy(self.link, self.weak, scope=Scope.sporadic([row]), index=0)
        self.project.recalculate(self.daughter)
        self.assertEqual([text(f.form) for f in self.recalculated_forms(row)], ["rada"])
        self.descents.add_leveling(self.link)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.recalculated_forms(row), [])
        self.assertTrue(self.class_of(row).is_default)
        self.assertEqual(text(self.cell(row, self.past).form), "rata")

    def test_leveling_keeps_the_class_and_analogy_changes_it(self):
        self.descents.add_leveling(self.link, scope=Scope.sporadic([self.do]))
        self.project.recalculate(self.daughter)
        self.assertTrue(self.class_of(self.do).is_default)
        self.assertEqual(self.recalculated_forms(self.do), [])
        self.assertIsInstance(self.descents.changes(self.link)[-1], Leveling)

if __name__ == "__main__":
    unittest.main()
