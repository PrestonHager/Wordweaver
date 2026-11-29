# test/test_inherited_grammar.py
#
# A daughter's inherited Grammar is computed through Recalculation, like its Entries (ADR 0005).

import sys
import tempfile
import unittest
from dataclasses import replace
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import GrammarOrigin, MorphologicalType, WordOrder
from grammar_draft import ValueDraft
from grammar_exception import GrammarContent, GrammarException, GrammarRecordKind, RuleContent
from language_change import ChangeKind, Draft, LanguageChange, LanguageDraft
from lexicon import AffixType, MorphemeRole
from sound_context import Context
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

class AddValue(LanguageChange):
    """A stand-in for a Grammatical Change, like the ones #118 brings: it adds a Value to a Category, without touching any Entry."""
    kind = ChangeKind.SOUND

    def __init__(self, id: int, category: str, name: str, abbreviation: str):
        super().__init__(id)
        self.category, self.value, self.abbreviation = category, name, abbreviation

    @property
    def notation(self) -> str:
        return f"+{self.value}"

    def _apply(self, draft: Draft) -> Draft:
        return draft

    def _apply_grammar(self, grammar):
        category = next(c for c in grammar.categories if c.name == self.category)
        return grammar.with_category(replace(category, values=(*category.values, ValueDraft((self.id, 0), self.value, self.abbreviation))))

class InheritedGrammarTestCase(unittest.TestCase):
    """A Proto-Language with nouns that take a plural -i and verbs that take a past -ta, and a daughter that voices t between vowels."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["f", "k", "t", "d", "o", "a", "i"])
        grammar = self.proto.grammar
        grammar.word_order = WordOrder.SOV
        grammar.morphological_type = MorphologicalType.FUSIONAL
        self.noun = grammar.add_part_of_speech("Noun")
        self.verb = grammar.add_part_of_speech("Verb")
        self.number = grammar.add_category("Number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular")
        self.plural = grammar.add_value(self.number, "plural")
        self.tense = grammar.add_category("Tense", [self.verb])
        self.present = grammar.add_value(self.tense, "present")
        self.past = grammar.add_value(self.tense, "past")
        self.strong = grammar.add_inflection_class(self.verb, "Strong")
        self.plural_suffix = self.affix("i", "PL")
        self.past_suffix = self.affix("ta", "PST")
        self.plural_rule = grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [self.plural], self.plural_suffix)
        self.past_rule = grammar.add_inflection_rule(grammar.default_inflection_class(self.verb), [self.past], self.past_suffix)
        self.ablaut = grammar.add_root_change_rule(self.strong, [self.past], "o", "a")
        self.foot = self.word("fot", "foot", self.noun)
        self.go = self.word("kot", "go", self.verb)
        grammar.set_inflection_class(self.go, self.strong)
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

    def word(self, form: str, gloss: str, part_of_speech):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def inherited(self, earlier):
        return next(e for e in self.daughter.lexicon if any(t.earlier_entry_id == earlier.id for t in e.etymons))

    def daughter_record(self, records, source):
        # The daughter's record carried from one of the parent's.
        return next(r for r in records if r.origin is not None and r.origin.source_id == source.id)

    def daughter_value(self, value):
        return self.daughter_record((v for c in self.daughter.grammar.categories for v in c.values), value)

    def daughter_rule(self, rule):
        return self.daughter_record(self.daughter.grammar.inflection_rules, rule)

    def edit(self, change):
        # Hand-edit the daughter's Grammar the way the Grammar page does, keeping the edit as a Grammar Exception.
        before = GrammarContent.of(self.daughter.grammar)
        change(self.daughter.grammar)
        return self.descents.keep_grammar_edits(self.daughter, before)

    def ids(self):
        grammar = self.daughter.grammar
        return ([p.id for p in grammar.parts_of_speech], [c.id for c in grammar.categories], [v.id for c in grammar.categories for v in c.values],
                [c.id for c in grammar.inflection_classes], [r.id for r in grammar.inflection_rules])

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestComputedGrammar(InheritedGrammarTestCase):
    def test_a_new_daughter_inherits_the_grammar_straight_away(self):
        grammar = self.daughter.grammar
        self.assertEqual([p.name for p in grammar.parts_of_speech], ["Noun", "Verb"])
        self.assertEqual([c.name for c in grammar.categories], ["Number", "Tense"])
        self.assertTrue(all(p.is_inherited for p in grammar.parts_of_speech))
        self.assertEqual(grammar.parts_of_speech[0].origin, GrammarOrigin(self.link.id, self.noun.id))
        # The Affix rules wait for the first Recalculation, since their Affixes aren't inherited yet. The Root change doesn't need one.
        self.assertEqual(len(grammar.inflection_rules), 1)
        self.assertTrue(grammar.inflection_rules[0].is_root_change)
        self.assertEqual(len(self.daughter.lexicon), 0)

    def test_recalculating_gives_the_daughter_the_parents_grammar(self):
        report = self.project.recalculate(self.daughter)
        grammar = self.daughter.grammar
        self.assertEqual([(c.name, [(v.name, v.abbreviation) for v in c.values]) for c in grammar.categories],
                         [("Number", [("singular", "SG"), ("plural", "PL")]), ("Tense", [("present", "PRS"), ("past", "PST")])])
        noun, verb = grammar.parts_of_speech
        self.assertEqual(grammar.parts_of_speech_of_category(grammar.categories[0]), [noun])
        self.assertEqual([c.name for c in grammar.inflection_classes_for(verb)], ["Default", "Strong"])
        self.assertEqual((grammar.word_order, grammar.morphological_type), (WordOrder.SOV, MorphologicalType.FUSIONAL))
        # The rules attach the daughter's own inherited Affixes, so its Paradigms work: the past suffix voiced to -da.
        plural_rule = self.daughter_rule(self.plural_rule)
        self.assertIs(grammar.affix_of(plural_rule), self.inherited(self.plural_suffix))
        self.assertEqual(grammar.values_of_rule(plural_rule), [self.daughter_value(self.plural)])
        self.assertEqual(str(grammar.affix_of(self.daughter_rule(self.past_rule)).form), "ta")  # type: ignore[union-attr]
        go = self.inherited(self.go)
        self.assertEqual(grammar.inflection_class_of(go), self.daughter_record(grammar.inflection_classes, self.strong))
        self.assertEqual(sorted(str(cell.form) for cell in grammar.paradigm(go)), ["kat", "kot"])
        feet = grammar.paradigm(self.inherited(self.foot)).cell([self.daughter_value(self.plural)])
        self.assertEqual(str(feet.form), "foti")
        self.assertFalse(feet.is_irregular)
        # The outline came with the daughter, so only the two Affix rules are new.
        self.assertEqual([type(r).__name__ for r in report.grammar_added], ["InflectionRule", "InflectionRule"])

    def test_ids_stay_the_same_across_recalculations(self):
        self.project.recalculate(self.daughter)
        ids = self.ids()
        report = self.project.recalculate(self.daughter)
        self.assertTrue(report.is_empty)
        self.assertEqual(self.ids(), ids)
        # Even after the parent's Grammar is edited, the records that are still there keep their IDs.
        self.proto.grammar.rename_value(self.plural, "many")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.ids(), ids)

    def test_editing_the_parents_grammar_flows_down(self):
        self.project.recalculate(self.daughter)
        grammar = self.proto.grammar
        grammar.rename_value(self.plural, "many")
        dual = grammar.add_value(self.number, "dual")
        grammar.set_abbreviation(self.singular, "S")
        grammar.remove_category(self.tense)
        grammar.word_order = WordOrder.SVO
        grammar.add_inflection_class(self.noun, "Weak")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        daughter = self.daughter.grammar
        self.assertEqual([c.name for c in daughter.categories], ["Number"])
        # Renaming plural took its Leipzig abbreviation away in the parent, and so in the daughter too.
        self.assertEqual([(v.name, v.abbreviation) for v in daughter.categories[0].values], [("singular", "S"), ("many", ""), ("dual", "DU")])
        self.assertEqual(daughter.word_order, WordOrder.SVO)
        self.assertIn("Weak", [c.name for c in daughter.inflection_classes])
        # Tense went with its Values, and the rules that marked them.
        self.assertEqual(len(daughter.inflection_rules), 1)
        self.assertEqual(report.grammar_settings_changed, (GrammarRecordKind.WORD_ORDER,))
        self.assertEqual({type(r).__name__ for r in report.grammar_removed}, {"GrammaticalCategory", "Value", "InflectionRule"})
        self.assertIn(self.daughter_value(dual), report.grammar_added)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_the_parents_order_comes_down_and_the_daughters_own_records_stay_put(self):
        self.project.recalculate(self.daughter)
        daughter = self.daughter.grammar
        number = daughter.categories[0]
        paucal = daughter.add_value(number, "paucal")
        aspect = daughter.add_category("Aspect")
        self.proto.grammar.move_category(self.tense, 0)
        self.proto.grammar.move_value(self.plural, 0)
        self.project.recalculate(self.daughter)
        # Aspect came after Tense, and paucal after plural, so they still do.
        self.assertEqual([c.name for c in daughter.categories], ["Tense", "Aspect", "Number"])
        self.assertEqual([v.name for v in number.values], ["plural", "paucal", "singular"])
        self.assertFalse(paucal.is_inherited or aspect.is_inherited)

    def test_a_daughters_own_record_with_the_same_name_is_taken_over(self):
        self.project.recalculate(self.daughter)
        own = self.daughter.grammar.add_part_of_speech("adjective")
        adjective = self.proto.grammar.add_part_of_speech("Adjective")
        self.project.recalculate(self.daughter)
        # It keeps its ID, and its own spelling is kept as an Exception, so taking it over doesn't change it.
        self.assertEqual(own.origin, GrammarOrigin(self.link.id, adjective.id))
        self.assertEqual(own.name, "adjective")
        exception = self.descents.grammar_exception_of(self.daughter, GrammarRecordKind.PART_OF_SPEECH, own)
        assert exception is not None
        self.assertEqual(exception.name, "adjective")

    def test_a_clashing_name_gets_a_number(self):
        self.project.recalculate(self.daughter)
        self.daughter.grammar.add_part_of_speech("Adverb")
        self.proto.grammar.rename_part_of_speech(self.verb, "Adverb")
        self.project.recalculate(self.daughter)
        self.assertEqual(sorted(p.name for p in self.daughter.grammar.parts_of_speech), ["Adverb", "Adverb 2", "Noun"])

    def test_only_the_first_link_carries_the_grammar(self):
        other = self.project.add_language("Other")
        other.grammar.add_part_of_speech("Particle")
        second = self.descents.link(other, self.daughter)
        self.assertIs(self.descents.grammar_link(self.daughter), self.link)
        self.project.recalculate(self.daughter)
        self.assertNotIn("Particle", [p.name for p in self.daughter.grammar.parts_of_speech])
        self.assertEqual(self.descents.grammar_exceptions(second), [])

    def test_removing_the_parent_makes_the_grammar_the_daughters_own(self):
        self.project.recalculate(self.daughter)
        ids = self.ids()
        self.project.remove_language(self.proto)
        self.assertEqual(self.ids(), ids)
        self.assertFalse(any(p.is_inherited for p in self.daughter.grammar.parts_of_speech))
        self.assertFalse(any(r.is_inherited for r in self.daughter.grammar.inflection_rules))

    def test_detaching_keeps_the_grammar_as_the_daughters_own(self):
        self.project.recalculate(self.daughter)
        plural = self.daughter_value(self.plural)
        self.edit(lambda g: g.rename_value(plural, "many"))
        self.project.recalculate(self.daughter)
        ids = self.ids()
        self.descents.detach(self.link)
        self.assertEqual(self.ids(), ids)
        self.assertEqual(plural.name, "many")
        self.assertFalse(any(v.is_inherited for c in self.daughter.grammar.categories for v in c.values))
        self.assertIsNone(self.descents.grammar_link(self.daughter))

    def test_after_detaching_the_next_link_carries_the_grammar(self):
        other = self.project.add_language("Other")
        noun = other.grammar.add_part_of_speech("noun")
        self.descents.link(other, self.daughter)
        self.project.recalculate(self.daughter)
        own = self.daughter.grammar.parts_of_speech[0]
        self.descents.detach(self.link)
        self.project.recalculate(self.daughter)
        # The daughter's Noun is taken over by the other parent's, keeping its ID and its own spelling.
        self.assertEqual(own.origin, GrammarOrigin(self.descents.links_into(self.daughter)[0].id, noun.id))
        self.assertEqual(own.name, "Noun")

    def test_sound_changes_still_run_entry_by_entry(self):
        self.descents.add_sound_change(self.link, "o > a")
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.foot).form), "fat")
        state = self.descents.evolve_language(self.link)
        self.assertEqual([str(d.form) for d in state.entries], [str(self.descents.evolve(self.link, e).form) for e in self.proto.lexicon])

class TestGrammaticalChanges(InheritedGrammarTestCase):
    """The Change pass carries the whole Language, so a Change can change the Grammar, the way Grammatical Changes will."""

    def add_value_change(self) -> AddValue:
        change = AddValue(self.project._new_id(), "Number", "dual", "DU")
        self.descents._insert(self.link, change, None)
        return change

    def test_a_change_can_change_the_grammar(self):
        change = self.add_value_change()
        self.project.recalculate(self.daughter)
        dual = self.daughter.grammar.categories[0].values[-1]
        self.assertEqual((dual.name, dual.origin), ("dual", GrammarOrigin(self.link.id, change.id)))
        # It keeps its ID too, and turning the Change off takes it away again.
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)
        self.assertIs(self.daughter.grammar.categories[0].values[-1], dual)
        change.enabled = False
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.grammar_removed, (dual,))

    def test_a_stage_shows_the_grammar_at_that_point(self):
        before = self.descents.add_stage(self.link, "Early", 0)
        self.add_value_change()
        after = self.descents.add_stage(self.link, "Late")
        self.assertEqual([v.name for v in self.descents.stage_grammar(before).categories[0].values], ["singular", "plural"])
        self.assertEqual([v.name for v in self.descents.stage_grammar(after).categories[0].values], ["singular", "plural", "dual"])
        # The Stage's Lexicon is the same as before, worked out in the same pass.
        language = self.descents.stage_language(after)
        self.assertIsInstance(language, LanguageDraft)
        self.assertEqual([d.form for d in language.entries], [d.form for d in self.descents.stage_lexicon(after)])

    def test_a_stage_shows_affixes_as_the_changes_before_it_left_them(self):
        self.descents.add_sound_change(self.link, "t > s", index=0)
        stage = self.descents.add_stage(self.link, "Middle", 1)
        language = self.descents.stage_language(stage)
        past_rule = next(r for r in language.grammar.rules if r.affix_id == self.past_suffix.id)
        affix = language.entry(past_rule.affix_id)
        assert affix is not None
        self.assertEqual(str(affix.form), "sa")

class TestGrammarExceptions(InheritedGrammarTestCase):
    def setUp(self):
        super().setUp()
        self.project.recalculate(self.daughter)

    def test_a_renamed_value_is_kept(self):
        plural = self.daughter_value(self.plural)
        [exception] = self.edit(lambda g: g.rename_value(plural, "many"))
        # Renaming it took its Leipzig abbreviation away too, so that's kept as well.
        self.assertEqual((exception.kind, exception.source_id, exception.name, exception.abbreviation), (GrammarRecordKind.VALUE, self.plural.id, "many", ""))
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertEqual(plural.name, "many")

    def test_only_the_edited_parts_are_kept(self):
        plural = self.daughter_value(self.plural)
        [exception] = self.edit(lambda g: g.set_abbreviation(plural, "P"))
        self.assertEqual(exception.kept_parts, ["abbreviation"])
        # The name wasn't touched, so it still follows the parent.
        self.proto.grammar.rename_value(self.plural, "many")
        self.project.recalculate(self.daughter)
        self.assertEqual((plural.name, plural.abbreviation), ("many", "P"))

    def test_editing_back_drops_the_exception(self):
        plural = self.daughter_value(self.plural)
        self.edit(lambda g: g.rename_value(plural, "many"))
        self.edit(lambda g: g.rename_value(plural, "plural"))
        self.assertEqual(self.descents.grammar_exceptions_into(self.daughter), [])

    def test_a_removed_value_stays_removed(self):
        plural = self.daughter_value(self.plural)
        [exception] = self.edit(lambda g: g.remove_value(plural))
        self.assertTrue(exception.removed)
        report = self.project.recalculate(self.daughter)
        self.assertEqual([v.name for v in self.daughter.grammar.categories[0].values], ["singular"])
        self.assertEqual(report.grammar_added, ())
        # Removing the Exception brings it back, with a new ID, at the next Recalculation.
        self.descents.remove_grammar_exception(exception)
        self.project.recalculate(self.daughter)
        self.assertEqual([v.name for v in self.daughter.grammar.categories[0].values], ["singular", "plural"])

    def test_removing_a_category_only_keeps_the_category(self):
        tense = self.daughter.grammar.categories[1]
        kept = self.edit(lambda g: g.remove_category(tense))
        self.assertEqual([(e.kind, e.removed) for e in kept], [(GrammarRecordKind.CATEGORY, True)])
        self.project.recalculate(self.daughter)
        self.assertEqual([c.name for c in self.daughter.grammar.categories], ["Number"])

    def test_word_order_and_morphological_type_are_kept(self):
        def set_both(grammar):
            grammar.word_order = WordOrder.VSO
            grammar.morphological_type = MorphologicalType.ISOLATING
        self.assertEqual(len(self.edit(set_both)), 2)
        self.proto.grammar.word_order = WordOrder.OSV
        self.project.recalculate(self.daughter)
        self.assertEqual((self.daughter.grammar.word_order, self.daughter.grammar.morphological_type), (WordOrder.VSO, MorphologicalType.ISOLATING))

    def test_an_edited_rule_is_kept(self):
        rule = self.daughter_rule(self.plural_rule)
        new_suffix = self.daughter.lexicon.add("ka", ["PL"])
        self.daughter.lexicon.set_morpheme_role(new_suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        [exception] = self.edit(lambda g: g.edit_inflection_rule(rule, affix=new_suffix))
        assert exception.rule is not None
        self.assertEqual(exception.rule.affix_id, new_suffix.id)
        self.project.recalculate(self.daughter)
        self.assertIs(self.daughter.grammar.affix_of(rule), new_suffix)
        feet = self.daughter.grammar.paradigm(self.inherited(self.foot)).cell([self.daughter_value(self.plural)])
        self.assertEqual(str(feet.regular_form or feet.form), "fotka")

    def test_a_removed_rule_stays_removed(self):
        rule = self.daughter_rule(self.plural_rule)
        self.edit(lambda g: g.remove_inflection_rule(rule))
        self.project.recalculate(self.daughter)
        self.assertNotIn(self.plural_rule.id, [r.origin.source_id for r in self.daughter.grammar.inflection_rules if r.origin is not None])

    def test_a_category_linked_to_another_part_of_speech_is_kept(self):
        number = self.daughter.grammar.categories[0]
        verb = self.daughter.grammar.parts_of_speech[1]
        [exception] = self.edit(lambda g: g.link_category(number, verb))
        self.assertEqual(len(exception.part_of_speech_ids or ()), 2)
        self.project.recalculate(self.daughter)
        self.assertIn(verb.id, number.part_of_speech_ids)

    def test_the_daughters_own_records_are_not_exceptions(self):
        self.assertEqual(self.edit(lambda g: g.add_part_of_speech("Particle")), [])
        self.assertEqual(self.edit(lambda g: g.add_value(g.categories[0], "dual")), [])

    def test_exceptions_for_records_the_parent_removed_go_with_them(self):
        plural = self.daughter_value(self.plural)
        self.edit(lambda g: g.rename_value(plural, "many"))
        self.proto.grammar.remove_value(self.plural)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.descents.grammar_exceptions_into(self.daughter), [])

    def test_a_parent_with_no_parents_keeps_nothing(self):
        self.assertEqual(self.descents.keep_grammar_edits(self.proto, GrammarContent.of(self.proto.grammar)), [])
        before = GrammarContent.of(self.proto.grammar)
        self.proto.grammar.rename_value(self.plural, "many")
        self.assertEqual(self.descents.keep_grammar_edits(self.proto, before), [])

    def test_computed_grammar_leaves_out_exceptions(self):
        plural = self.daughter_value(self.plural)
        self.edit(lambda g: g.rename_value(plural, "many"))
        computed = self.descents.computed_grammar(self.daughter)
        assert computed is not None
        self.assertEqual([v.name for v in computed.categories[0].values], ["singular", "plural"])

class TestSavingInheritedGrammar(InheritedGrammarTestCase):
    def setUp(self):
        super().setUp()
        self.project.recalculate(self.daughter)

    def test_round_trip(self):
        plural = self.daughter_value(self.plural)
        rule = self.daughter_rule(self.plural_rule)
        number = self.daughter.grammar.categories[0]
        vowel = next(c for c in self.daughter.classes if c.name.casefold().startswith("vowel"))
        def edits(grammar):
            grammar.rename_value(plural, "many")
            grammar.set_abbreviation(plural, "")
            grammar.set_inflection_condition(rule, Context(vowel, None))
            grammar.word_order = WordOrder.OVS
            grammar.unlink_category(number, grammar.parts_of_speech[0])
            grammar.remove_value(self.daughter_value(self.present))
        self.edit(edits)
        self.project.recalculate(self.daughter)
        exceptions = self.descents.grammar_exceptions_into(self.daughter)
        ids = self.ids()
        origins = [r.origin for r in self.daughter.grammar.inflection_rules]
        loaded = self.round_trip()
        daughter = loaded.languages[1]
        link = loaded.descents.links_into(daughter)[0]
        self.assertTrue(link._grammar_carried)
        # The kept rule names the loaded Project's Phoneme Class, so it's compared by what it says.
        def plain(e):
            rule = None if e.rule is None else (e.rule.value_ids, e.rule.affix_id, str(e.rule.condition))
            return (e.id, e.key, e.removed, e.name, e.abbreviation, e.part_of_speech_ids, rule, e.setting)
        self.assertEqual([plain(e) for e in loaded.descents.grammar_exceptions_into(daughter)], [plain(e) for e in exceptions])
        grammar = daughter.grammar
        self.assertEqual(([p.id for p in grammar.parts_of_speech], [c.id for c in grammar.categories], [v.id for c in grammar.categories for v in c.values],
                          [c.id for c in grammar.inflection_classes], [r.id for r in grammar.inflection_rules]), ids)
        self.assertEqual([r.origin for r in grammar.inflection_rules], origins)
        # It's still up to date, and Recalculating keeps every hand edit.
        self.assertFalse(loaded.descents.is_out_of_date(daughter))
        loaded.recalculate(daughter)
        values = [(v.name, v.abbreviation) for c in grammar.categories for v in c.values]
        self.assertEqual(values, [("singular", "SG"), ("many", ""), ("past", "PST")])
        self.assertEqual(grammar.word_order, WordOrder.OVS)
        self.assertEqual(grammar.categories[0].part_of_speech_ids, ())
        kept_rule = next(r for r in grammar.inflection_rules if r.id == rule.id)
        self.assertEqual(str(kept_rule.condition), str(Context(vowel, None)))

    def test_saves_go_through_patches(self):
        self.project.save(self.file)
        plural = self.daughter_value(self.plural)
        self.edit(lambda g: g.rename_value(plural, "many"))
        self.project.save(self.file)
        loaded = Project.load(self.file)
        [exception] = loaded.descents.grammar_exceptions_into(loaded.languages[1])
        self.assertEqual(exception.name, "many")
        self.assertFalse(self.project.is_dirty)

    def test_a_grammar_exception_from_a_newer_version_is_skipped(self):
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents.records(ChunkType.GRAMMAR_EXCEPTIONS)
        self.assertEqual(record, [])
        from wwformat import pb
        contents.add_record(ChunkType.GRAMMAR_EXCEPTIONS, pb.GrammarException(id=999999, descent_id=self.link.id, kind=42))  # pyright: ignore[reportAttributeAccessIssue, reportArgumentType]
        contents.add_record(ChunkType.GRAMMAR_EXCEPTIONS, pb.GrammarException(id=999998, descent_id=self.link.id, kind=pb.GRAMMAR_RECORD_KIND_VALUE))  # pyright: ignore[reportAttributeAccessIssue]
        contents.write(self.file)
        loaded = Project.load(self.file)
        self.assertEqual(loaded.descents.grammar_exceptions_into(loaded.languages[1]), [])

    def test_a_grammar_exception_on_a_missing_link_is_corrupt(self):
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        from wwformat import pb
        contents.add_record(ChunkType.GRAMMAR_EXCEPTIONS, pb.GrammarException(id=999999, descent_id=123456, kind=pb.GRAMMAR_RECORD_KIND_VALUE, removed=True))  # pyright: ignore[reportAttributeAccessIssue]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

class TestOldFiles(InheritedGrammarTestCase):
    """Files from before computed Grammar have a daughter with a copy of the parent's outline, and its own hand-made rules (ADR 0005)."""

    def make_old_file(self):
        # A daughter as the old code made it: the outline copied by name, no inherited rules, and its own plural rule with its own suffix.
        self.project.recalculate(self.daughter)
        grammar = self.daughter.grammar
        for rule in [r for r in grammar.inflection_rules]:
            grammar.remove_inflection_rule(rule)
        own_suffix = self.daughter.lexicon.add("ar", ["PL"])
        self.daughter.lexicon.set_morpheme_role(own_suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        noun = grammar.parts_of_speech[0]
        self.own_rule = grammar.add_inflection_rule(grammar.default_inflection_class(noun), [self.daughter_value(self.plural)], own_suffix)
        # The daughter's past is spelt its own way too.
        grammar.set_abbreviation(self.daughter_value(self.past), "PAST")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for table in (ChunkType.PARTS_OF_SPEECH, ChunkType.GRAMMATICAL_CATEGORIES, ChunkType.CATEGORY_VALUES, ChunkType.INFLECTION_CLASSES,
                      ChunkType.INFLECTION_RULES):
            for record in contents.records(table):
                record.ClearField("inherited_descent_id")
                record.ClearField("inherited_source_id")
                record.ClearField("inherited_part")
        for record in contents.records(ChunkType.DESCENTS):
            record.ClearField("grammar_carried")
        contents.write(self.file)
        return Project.load(self.file)

    def test_the_outline_copy_becomes_inherited_without_changing(self):
        loaded = self.make_old_file()
        daughter = loaded.languages[1]
        grammar = daughter.grammar
        self.assertFalse(any(p.is_inherited for p in grammar.parts_of_speech))
        link = loaded.descents.links_into(daughter)[0]
        self.assertFalse(link._grammar_carried)
        self.assertTrue(loaded.descents.is_out_of_date(daughter))
        ids = ([p.id for p in grammar.parts_of_speech], [c.id for c in grammar.categories], [v.id for c in grammar.categories for v in c.values])
        foot = next(e for e in daughter.lexicon if e.glosses == ("foot",))
        def regular(cell):
            return str(cell.regular_form if cell.irregular is not None and cell.regular_form is not None else cell.form)
        before = [regular(cell) for cell in grammar.paradigm(foot)]
        loaded.recalculate(daughter)
        # The same records, kept with their IDs, now inherited.
        self.assertEqual(([p.id for p in grammar.parts_of_speech], [c.id for c in grammar.categories], [v.id for c in grammar.categories for v in c.values]), ids)
        self.assertTrue(all(p.is_inherited for p in grammar.parts_of_speech))
        self.assertTrue(all(v.is_inherited for c in grammar.categories for v in c.values))
        # The daughter's own spelling is kept as an Exception, and its own plural rule still makes its plurals.
        past = next(v for c in grammar.categories for v in c.values if v.name == "past")
        self.assertEqual(past.abbreviation, "PAST")
        # (The evolved plural foti isn't what its rule makes, so it's an Irregular Form, as it always was (ADR 0002).)
        self.assertEqual([regular(cell) for cell in grammar.paradigm(foot)], before)
        self.assertEqual(before, ["fot", "fotar"])
        kinds = sorted((e.kind, e.removed) for e in loaded.descents.grammar_exceptions_into(daughter))
        self.assertEqual(kinds, [(GrammarRecordKind.VALUE, False), (GrammarRecordKind.INFLECTION_RULE, True)])
        # The rules it didn't have its own way come down, like the past -ta.
        self.assertEqual(len(grammar.inflection_rules), 3)
        self.assertTrue(link._grammar_carried)
        self.assertTrue(loaded.recalculate(daughter).is_empty)

class TestFirstParent(InheritedGrammarTestCase):
    def test_a_language_linked_to_its_first_parent_fits_the_grammar_in(self):
        # A Language with a Grammar of its own that gets a parent later is taken over the same way as an old file's daughter.
        other = self.project.add_language("Other")
        grammar = other.grammar
        noun = grammar.add_part_of_speech("Noun")
        number = grammar.add_category("Number", [noun])
        grammar.add_value(number, "plural")
        suffix = other.lexicon.add("en", ["PL"])
        other.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        own_rule = grammar.add_inflection_rule(grammar.default_inflection_class(noun), [number.values[0]], suffix)
        self.descents.link(self.proto, other)
        self.project.recalculate(other)
        self.assertTrue(noun.is_inherited and number.is_inherited)
        self.assertFalse(own_rule.is_inherited)
        self.assertEqual([r.affix_id for r in grammar.default_inflection_class(noun).rules], [suffix.id])
        # The inherited Values follow the parent's order.
        self.assertEqual([v.name for v in number.values], ["singular", "plural"])

class TestRebasing(InheritedGrammarTestCase):
    def test_splitting_a_link_keeps_the_daughters_grammar(self):
        # What promoting a Stage does: a new Language goes in the middle of the link, and the daughter's Grammar comes from it after.
        self.project.recalculate(self.daughter)
        plural = self.daughter_value(self.plural)
        self.edit(lambda g: g.rename_value(plural, "many"))
        self.project.recalculate(self.daughter)
        ids = self.ids()
        middle = self.project.add_language("Middle")
        middle.inventory.set_symbols(self.proto.inventory.symbols)
        via = self.descents.link(self.proto, middle)
        self.descents.recalculate(middle)
        self.link._parent_id = middle.id
        # split_link points the daughter's Etymons at the middle Language's Entries too.
        from dataclasses import replace as copy
        made = {t.earlier_entry_id: e.id for e in middle.lexicon for t in e.etymons}
        for entry in self.daughter.lexicon:
            self.daughter.lexicon._set_etymons(entry, [copy(t, earlier_entry_id=made[t.earlier_entry_id]) if t.descent_id == self.link.id else t
                                                     for t in entry.etymons])
        self.descents.rebase_grammar(self.link, via)
        self.assertIs(self.daughter_value(self.middle_value(middle)), plural)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.ids(), ids)
        self.assertEqual((report.grammar_added, report.grammar_removed), ((), ()))
        self.assertEqual(plural.name, "many")

    def middle_value(self, middle):
        # The middle Language's plural, which the daughter's plural comes from now.
        return next(v for c in middle.grammar.categories for v in c.values if v.origin is not None and v.origin.source_id == self.plural.id)

class TestGrammarExceptionRecords(unittest.TestCase):
    def test_it_has_to_keep_something(self):
        with self.assertRaises(ValueError):
            GrammarException(1, 2, GrammarRecordKind.VALUE, 3)
        with self.assertRaises(ValueError):
            GrammarException(1, 2, GrammarRecordKind.WORD_ORDER, removed=True)

    def test_a_rules_values_are_in_any_order(self):
        self.assertEqual(RuleContent((3, 1), 0, Context()), RuleContent((1, 3), 0, Context()))

if __name__ == "__main__":
    unittest.main()
