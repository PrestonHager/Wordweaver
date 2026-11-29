# test/test_grammaticalization.py
#
# Grammaticalization (#119): a Descent link can turn one of the parent's words into an Affix, with an Inflection rule that attaches it,
# so a daughter grows grammar markers out of real words, like English "going to" becoming the future "gonna".

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import GrammarOrigin
from grammar_exception import GrammarContent
from grammaticalization import GrammaticalizationChange, GrammaticalizationEdit, Mark, is_grammaticalization_notation
from category_change import GrammarTarget
from language_change import ChangeKind
from lexicon import AffixType, EtymonKind, MorphemeRole
from sound_change import NotationError
from sound_change_catalog import FILLED_IN, KIND_NAMES, catalog
from descent_exception import EntryContent
from stages_dialog import stage_grammar_rows
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

class GrammaticalizationTestCase(unittest.TestCase):
    """A Proto-Language whose verbs mark Tense with a past -ta, with a verb kot 'go', a noun fot 'foot', and a daughter."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["f", "k", "t", "d", "s", "n", "o", "a", "e", "i", "u", "ə"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("Noun")
        self.verb = grammar.add_part_of_speech("Verb")
        self.number = grammar.add_category("Number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular", "SG")
        self.plural = grammar.add_value(self.number, "plural", "PL")
        self.tense = grammar.add_category("Tense", [self.verb])
        self.present = grammar.add_value(self.tense, "present", "PRS")
        self.past = grammar.add_value(self.tense, "past", "PST")
        self.past_suffix = self.affix("ta", "PST")
        self.past_rule = grammar.add_inflection_rule(grammar.default_inflection_class(self.verb), [self.past], self.past_suffix)
        self.foot = self.word("fot", "foot", self.noun)
        self.go = self.word("kot", "go", self.verb)
        self.eat = self.word("ed", "eat", self.verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str, side: AffixType=AffixType.SUFFIX):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, side)
        return entry

    def word(self, form: str, gloss: str, part_of_speech):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def inherited(self, earlier, daughter=None):
        daughter = daughter or self.daughter
        return next(e for e in daughter.lexicon if any(t.earlier_entry_id == earlier.id for t in e.etymons))

    def made(self, daughter=None, project=None):
        # The daughter's Affixes a Grammaticalization made: their inherited Etymon names the Change instead of a parent Entry.
        descents = (project or self.project).descents
        return [e for e in (daughter or self.daughter).lexicon if any(isinstance(descents.made_by(t), GrammaticalizationChange) for t in e.etymons)]

    def cells(self, earlier) -> dict[str, str]:
        grammar = self.daughter.grammar
        return {" ".join(v.name for v in cell.values): str(cell.form) for cell in grammar.paradigm(self.inherited(earlier))}

    def add(self, notation: str, **kwargs) -> GrammaticalizationChange:
        return self.descents.add_grammaticalization(self.link, notation, **kwargs)

class TestAVerbBecomesAFutureSuffix(GrammaticalizationTestCase):
    def test_a_verb_becomes_a_suffix_marking_a_new_value(self):
        change = self.add("Grammaticalize kot > suffix = Tense: +future (FUT)", name="Grammaticalization", description="go becomes a future")
        self.assertEqual((change.kind, change.notation), (ChangeKind.GRAMMATICALIZATION, "Grammaticalize kot ‘go’ > suffix = Tense: +future (FUT)"))
        report = self.project.recalculate(self.daughter)
        [affix] = self.made()
        self.assertIn(affix, report.added)
        self.assertEqual((str(affix.form), affix.morpheme_role, affix.affix_type, affix.glosses), ("kot", MorphemeRole.AFFIX, AffixType.SUFFIX, ("future",)))
        [etymon] = affix.etymons
        self.assertEqual((etymon.kind, etymon.earlier_entry_id, etymon.descent_id), (EtymonKind.INHERITED, change.id, self.link.id))
        self.assertIs(self.descents.made_by(etymon), change)
        self.assertIn("kot ‘go’", affix.definitions[0].description)
        # The word stays a word, the way "going" lives on next to "gonna".
        word = self.inherited(self.go)
        self.assertEqual((str(word.form), word.morpheme_role), ("kot", MorphemeRole.WORD))
        tense = next(c for c in self.daughter.grammar.categories if c.name == "Tense")
        future = tense.values[-1]
        self.assertEqual((future.name, future.abbreviation, future.origin), ("future", "FUT", GrammarOrigin(self.link.id, change.id, 1)))
        rule = next(r for r in self.daughter.grammar.inflection_rules if r.affix_id == affix.id)
        self.assertEqual((rule.value_ids, rule.origin), ((future.id,), GrammarOrigin(self.link.id, change.id, 100)))
        self.assertEqual(self.cells(self.go), {"present": "kot", "past": "kotta", "future": "kotkot"})
        self.assertEqual(self.cells(self.eat), {"present": "ed", "past": "edta", "future": "edkot"})
        # Nouns don't mark Tense, so they don't get it.
        self.assertEqual(self.cells(self.foot), {"singular": "fot", "plural": "fot"})
        self.assertEqual(self.descents.grammaticalized(self.daughter), [(change, word, affix)])

    def test_it_can_mark_a_value_the_grammar_already_has(self):
        future = self.proto.grammar.add_value(self.tense, "future", "FUT")
        self.add("Grammaticalize kot > suffix = Tense: future")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.eat), {"present": "ed", "past": "edta", "future": "edkot"})
        [affix] = self.made()
        rule = next(r for r in self.daughter.grammar.inflection_rules if r.affix_id == affix.id)
        daughter_future = next(v for c in self.daughter.grammar.categories for v in c.values if v.name == "future")
        self.assertEqual(daughter_future.origin, GrammarOrigin(self.link.id, future.id))
        self.assertEqual(rule.value_ids, (daughter_future.id,))

    def test_a_new_value_that_the_parent_gained_since_is_the_one_it_marks(self):
        self.add("Grammaticalize kot > suffix = Tense: +future (FUT)")
        self.proto.grammar.add_value(self.tense, "Future", "F")
        self.project.recalculate(self.daughter)
        self.assertEqual([v.name for v in next(c for c in self.daughter.grammar.categories if c.name == "Tense").values],
                         ["present", "past", "Future"])
        self.assertEqual(self.cells(self.eat)["Future"], "edkot")

    def test_a_prefix_with_its_own_shape(self):
        self.add("Grammaticalize kot > prefix /nə/ = Tense: +future")
        self.project.recalculate(self.daughter)
        [affix] = self.made()
        self.assertEqual((str(affix.form), affix.affix_type), ("nə", AffixType.PREFIX))
        self.assertEqual(self.cells(self.eat)["future"], "nəed")

    def test_it_takes_the_place_of_a_rule_for_the_same_value(self):
        # The old future marker -su is renewed by the new one, the way "will" and "gonna" took over from older futures.
        future = self.proto.grammar.add_value(self.tense, "future", "FUT")
        old = self.affix("su", "FUT")
        self.proto.grammar.add_inflection_rule(self.proto.grammar.default_inflection_class(self.verb), [future], old)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.eat)["future"], "edsu")
        self.add("Grammaticalize kot > suffix = Tense: future")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.eat)["future"], "edkot")
        # The old rule stays, behind the new one, so removing the Change brings it back.
        self.assertEqual(len(self.daughter.grammar.default_inflection_class(self.daughter.grammar.parts_of_speech[1]).rules), 3)

    def test_one_affix_can_mark_two_values_together(self):
        person = self.proto.grammar.add_category("Person", [self.verb])
        self.proto.grammar.add_value(person, "first", "1")
        self.proto.grammar.add_value(person, "third", "3")
        self.add("Grammaticalize kot > suffix = Tense: +future (FUT), Person: third")
        self.project.recalculate(self.daughter)
        cells = self.cells(self.eat)
        self.assertEqual((cells["future third"], cells["future first"], cells["past third"]), ("edkot", "ed", "edta"))

    def test_it_goes_in_every_inflection_class(self):
        strong = self.proto.grammar.add_inflection_class(self.verb, "strong")
        self.proto.grammar.set_inflection_class(self.eat, strong)
        self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.eat)["future"], "edkot")
        self.assertEqual(self.cells(self.go)["future"], "kotkot")

class TestRecalculation(GrammaticalizationTestCase):
    def test_ids_stay_the_same_over_two_recalculations(self):
        self.add("Grammaticalize kot > suffix = Tense: +future (FUT)")
        self.project.recalculate(self.daughter)
        [affix] = self.made()
        records = [(r.id, r.origin) for r in self.daughter.grammar.inflection_rules] + [(v.id, v.origin) for c in self.daughter.grammar.categories
                                                                                      for v in c.values]
        report = self.project.recalculate(self.daughter)
        self.assertTrue(report.is_empty)
        self.assertEqual(self.made(), [affix])
        self.assertEqual([(r.id, r.origin) for r in self.daughter.grammar.inflection_rules] + [(v.id, v.origin) for c in self.daughter.grammar.categories
                                                                                                for v in c.values], records)
        self.assertFalse(self.descents.is_link_out_of_date(self.link))

    def test_turning_it_off_or_removing_it_takes_the_affix_away(self):
        change = self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        [affix] = self.made()
        change.enabled = False
        report = self.project.recalculate(self.daughter)
        self.assertIn(affix, report.removed)
        self.assertEqual(self.made(), [])
        self.assertEqual(self.cells(self.eat), {"present": "ed", "past": "edta"})
        change.enabled = True
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.eat)["future"], "edkot")
        self.descents.remove_change(change)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.made(), [])

    def test_the_change_stops_counting_when_the_word_is_gone(self):
        change = self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        self.proto.lexicon.remove(self.go)
        self.assertNotIn(change, self.descents.changes(self.link))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.made(), [])
        self.assertNotIn("future", [v.name for c in self.daughter.grammar.categories for v in c.values])

    def test_the_word_s_new_form_reaches_the_affix(self):
        self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        self.proto.lexicon.edit(self.go, form="kat")
        self.assertTrue(self.descents.is_link_out_of_date(self.link))
        report = self.project.recalculate(self.daughter)
        [affix] = self.made()
        self.assertIn(affix, report.changed)
        self.assertEqual(str(affix.form), "kat")
        self.assertEqual(self.cells(self.eat)["future"], "edkat")

    def test_a_hand_edit_to_the_affix_is_kept_as_an_exception(self):
        self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        [affix] = self.made()
        before = EntryContent.of(affix)
        self.daughter.lexicon.edit(affix, form="su")
        self.assertIsNotNone(self.descents.keep_edits(affix, before))
        self.project.recalculate(self.daughter)
        self.assertEqual(str(affix.form), "su")
        self.assertEqual(self.cells(self.eat)["future"], "edsu")
        # Edited back to what the Change makes, the Exception goes.
        before = EntryContent.of(affix)
        self.daughter.lexicon.edit(affix, form="kot")
        self.assertIsNone(self.descents.keep_edits(affix, before))
        self.project.recalculate(self.daughter)
        self.assertEqual(str(affix.form), "kot")

class TestOrder(GrammaticalizationTestCase):
    def test_sound_changes_before_it_shape_the_word_and_ones_after_shape_the_affix(self):
        # With its own shape, the Affix only goes through the Sound Changes after it.
        self.descents.add_sound_change(self.link, "o > u")
        change = self.add("Grammaticalize kot > suffix /to/ = Tense: +future")
        self.project.recalculate(self.daughter)
        self.assertEqual((str(self.inherited(self.go).form), str(self.made()[0].form)), ("kut", "to"))
        self.assertEqual(self.cells(self.eat)["future"], "edto")
        self.descents.move_change(change, 0)
        self.project.recalculate(self.daughter)
        self.assertEqual((str(self.inherited(self.go).form), str(self.made()[0].form)), ("kut", "tu"))
        self.assertEqual(self.cells(self.eat)["future"], "edtu")

    def test_a_sound_change_after_it_wears_the_affix_down(self):
        self.add("Grammaticalize kot > suffix = Tense: +future")
        self.descents.add_sound_change(self.link, "k > ∅ / #_")
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.made()[0].form), "ot")
        self.assertEqual(self.cells(self.eat)["future"], "edot")

    def test_it_can_mark_a_value_an_earlier_category_change_adds_but_not_a_later_one(self):
        value = self.descents.add_category_change(self.link, "+Value Tense: future (FUT)")
        change = self.add("Grammaticalize kot > suffix = Tense: future")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.eat)["future"], "edkot")
        self.descents.move_change(value, 1)
        with self.assertRaises(NotationError):
            self.descents.set_grammaticalization_notation(change, change.notation)
        # Run where it now is, its Value isn't there yet, so the Affix is made but no rule attaches it.
        self.project.recalculate(self.daughter)
        self.assertEqual(len(self.made()), 1)
        self.assertEqual(self.cells(self.eat)["future"], "ed")

class TestGrammarExceptions(GrammaticalizationTestCase):
    def test_hand_edits_to_the_new_rule_and_value_survive(self):
        self.add("Grammaticalize kot > suffix = Tense: +future (FUT)")
        self.project.recalculate(self.daughter)
        grammar = self.daughter.grammar
        future = next(v for c in grammar.categories for v in c.values if v.name == "future")
        rule = next(r for r in grammar.inflection_rules if r.value_ids == (future.id,))
        before = GrammarContent.of(grammar)
        grammar.rename_value(future, "prospective")
        grammar.remove_inflection_rule(rule)
        self.assertEqual(len(self.descents.keep_grammar_edits(self.daughter, before)), 2)
        self.project.recalculate(self.daughter)
        self.project.recalculate(self.daughter)
        names = [v.name for c in grammar.categories for v in c.values]
        self.assertIn("prospective", names)
        self.assertEqual(self.cells(self.eat)["prospective"], "ed")

    def test_a_kept_rule_edit_survives(self):
        self.add("Grammaticalize kot > suffix = Tense: +future (FUT)")
        self.project.recalculate(self.daughter)
        grammar = self.daughter.grammar
        [affix] = self.made()
        rule = next(r for r in grammar.inflection_rules if r.affix_id == affix.id)
        before = GrammarContent.of(grammar)
        own = self.daughter.lexicon.add("su", ["FUT"])
        self.daughter.lexicon.set_morpheme_role(own, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.edit_inflection_rule(rule, affix=own)
        self.descents.keep_grammar_edits(self.daughter, before)
        self.project.recalculate(self.daughter)
        self.assertEqual(rule.affix_id, own.id)
        self.assertEqual(self.cells(self.eat)["future"], "edsu")

class TestStages(GrammaticalizationTestCase):
    def test_stages_before_and_after(self):
        change = self.add("Grammaticalize kot > suffix = Tense: +future (FUT)")
        self.descents.add_sound_change(self.link, "o > u")
        early = self.descents.add_stage(self.link, "Early", 0)
        middle = self.descents.add_stage(self.link, "Middle", 1)
        late = self.descents.add_stage(self.link, "Late")
        # The Affix's Draft stands in for a parent Entry with the Change's ID.
        self.assertIsNone(self.descents.stage_language(early).entry(change.id))
        self.assertEqual(len(self.descents.stage_grammar(early).rules), 1)
        made = self.descents.stage_language(middle).entry(change.id)
        assert made is not None
        self.assertEqual((made.earlier.is_affix, str(made.form)), (True, "kot"))
        self.assertEqual(str(self.descents.stage_language(late).entry(change.id).form), "kut")  # pyright: ignore[reportOptionalMemberAccess]
        rows = dict(stage_grammar_rows(self.descents.stage_language(late)))
        self.assertTrue(any("future +/kut/" in line for line in rows["Inflection Classes and rules"]))

    def test_preview_grammar(self):
        change = GrammaticalizationChange(-1, self.descents.read_grammaticalization_notation(self.link, "Grammaticalize kot > suffix = Tense: +future"))
        before, after = self.descents.preview_grammar(self.link, change)
        self.assertEqual((before.entry(-1), len(after.entries)), (None, len(before.entries) + 1))
        self.assertEqual(len(after.grammar.rules), len(before.grammar.rules) + 1)

class TestLinks(GrammaticalizationTestCase):
    def test_on_a_link_that_does_not_carry_the_grammar_it_makes_only_the_affix(self):
        other = self.project.add_language("Other", LanguageKind.PROTO_LANGUAGE)
        other.inventory.set_symbols(["s", "a"])
        verb = other.grammar.add_part_of_speech("Verb")
        other.grammar.add_category("Tense", [verb])
        other.lexicon.add("sa", ["hand"])
        second = self.descents.link(other, self.daughter)
        self.descents.add_grammaticalization(second, "Grammaticalize sa > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        [affix] = self.made()
        self.assertEqual(str(affix.form), "sa")
        self.assertFalse(any(r.affix_id == affix.id for r in self.daughter.grammar.inflection_rules))
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

    def test_detaching_keeps_the_affix_as_the_daughter_s_own(self):
        self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        [affix] = self.made()
        self.descents.detach(self.link)
        self.assertIn(affix, self.daughter.lexicon)
        self.assertTrue(all(t.is_detached for t in affix.etymons))
        self.assertEqual(self.cells(self.eat)["future"], "edkot")

class TestNotation(GrammaticalizationTestCase):
    def read(self, notation: str):
        return self.descents.read_grammaticalization_notation(self.link, notation)

    def test_it_is_told_apart(self):
        self.assertTrue(is_grammaticalization_notation("Grammaticalize kot > suffix = Tense: future"))
        self.assertTrue(is_grammaticalization_notation("  grammaticalise kot > suffix = Tense: future"))
        self.assertFalse(is_grammaticalization_notation("k > g / V_V"))
        self.assertFalse(is_grammaticalization_notation("+Value Number: dual"))

    def test_a_full_notation(self):
        edit = self.read("grammaticalize  kot 'go' >  prefix /nə/ = tense: +Future (fut)")
        self.assertIs(edit.source, self.go)
        self.assertEqual((edit.affix_type, str(edit.shape)), (AffixType.PREFIX, "nə"))
        self.assertEqual(edit.notation, "Grammaticalize kot ‘go’ > prefix /nə/ = Tense: +Future (fut)")
        self.assertEqual([c.key for c in edit.classes], [(self.proto.grammar.default_inflection_class(self.verb).id, 0)])
        self.assertEqual(edit.marks[0].target, GrammarTarget((self.tense.id, 0), "Tense", True))

    def test_a_gloss_picks_between_homophones(self):
        other = self.word("kot", "bed", self.noun)
        with self.assertRaises(NotationError):
            self.read("Grammaticalize kot > suffix = Tense: +future")
        self.assertIs(self.read("Grammaticalize kot ‘bed’ > suffix = Tense: +future").source, other)
        self.assertIs(self.read("Grammaticalize kot 'go' > suffix = Tense: +future").source, self.go)

    def test_errors(self):
        for notation in ["Grammaticalize kot = Tense: future",
                         "Grammaticalize kot > suffix",
                         "Grammaticalize > suffix = Tense: +future",
                         "Grammaticalize sit > suffix = Tense: +future",
                         "Grammaticalize kot ‘walk’ > suffix = Tense: +future",
                         "Grammaticalize kot > sideways = Tense: +future",
                         "Grammaticalize kot > infix = Tense: +future",
                         "Grammaticalize kot > suffix nə = Tense: +future",
                         "Grammaticalize kot > suffix // = Tense: +future",
                         "Grammaticalize kot > suffix = Tense",
                         "Grammaticalize kot > suffix = Aspect: perfective",
                         "Grammaticalize kot > suffix = Tense: future",
                         "Grammaticalize kot > suffix = Tense: +",
                         "Grammaticalize kot > suffix = Tense: +fut (F",
                         "Grammaticalize kot > suffix = Tense: past, Tense: +future",
                         "Grammaticalize kot > suffix = Tense: past, Number: plural",
                         "k > g"]:
            with self.subTest(notation=notation), self.assertRaises(NotationError):
                self.read(notation)

    def test_rewriting_keeps_the_change(self):
        change = self.add("Grammaticalize kot > suffix = Tense: +future", name="Grammaticalization")
        self.descents.set_grammaticalization_notation(change, "Grammaticalize ed > prefix = Tense: past")
        self.assertEqual((change.notation, change.name), ("Grammaticalize ed ‘eat’ > prefix = Tense: past", "Grammaticalization"))
        with self.assertRaises(NotationError):
            self.descents.set_grammaticalization_notation(change, "Grammaticalize nothing > prefix = Tense: past")
        self.assertIs(change.source, self.eat)

    def test_an_edit_has_to_make_sense(self):
        mark = Mark(GrammarTarget((self.tense.id, 0), "Tense"))
        with self.assertRaises(ValueError):
            GrammaticalizationEdit(self.go, AffixType.INFIX, (mark,))
        with self.assertRaises(ValueError):
            GrammaticalizationEdit(self.go, AffixType.SUFFIX, ())
        other = self.project.add_language("Other")
        with self.assertRaises(ValueError):
            self.descents.add_grammaticalization(self.link, GrammaticalizationEdit(other.lexicon.add("sa", ["x"]), AffixType.SUFFIX, (mark,)))

    def test_out_of_date(self):
        self.assertFalse(self.descents.is_link_out_of_date(self.link))
        change = self.add("Grammaticalize kot > suffix = Tense: +future")
        self.assertTrue(self.descents.is_link_out_of_date(self.link))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_link_out_of_date(self.link))
        self.descents.set_grammaticalization_notation(change, "Grammaticalize kot > prefix = Tense: +future")
        self.assertTrue(self.descents.is_link_out_of_date(self.link))
        self.project.recalculate(self.daughter)
        self.proto.lexicon.add_definition(self.go, ["walk"])
        self.assertTrue(self.descents.is_link_out_of_date(self.link))

class TestSaving(GrammaticalizationTestCase):
    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_round_trip(self):
        self.proto.grammar.add_value(self.tense, "future", "FUT")
        self.add("Grammaticalize kot > suffix = Tense: future", name="Grammaticalization", description="go becomes a future")
        self.add("Grammaticalize ed ‘eat’ > prefix /nə/ = Tense: +distant (DIST)").enabled = False
        self.descents.add_sound_change(self.link, "o > u")
        self.project.recalculate(self.daughter)
        loaded = self.round_trip()
        daughter = loaded.languages[1]
        link = loaded.descents.links_into(daughter)[0]
        mine, theirs = self.descents.changes(self.link), loaded.descents.changes(link)
        self.assertEqual([(c.id, c.kind, c.notation, c.name, c.description, c.enabled) for c in theirs],
                         [(c.id, c.kind, c.notation, c.name, c.description, c.enabled) for c in mine])
        self.assertEqual([c.fingerprint_inputs() for c in theirs if isinstance(c, GrammaticalizationChange)],
                         [c.fingerprint_inputs() for c in mine if isinstance(c, GrammaticalizationChange)])
        self.assertEqual([(e.id, str(e.form)) for e in self.made(daughter, loaded)], [(e.id, str(e.form)) for e in self.made()])
        self.assertFalse(loaded.descents.is_link_out_of_date(link))
        self.assertTrue(loaded.recalculate(daughter).is_empty)

    def test_a_grammaticalization_of_a_missing_word_is_corrupt(self):
        self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents.records(ChunkType.LANGUAGE_CHANGES)[0]
        record.grammaticalization_source_id = 999999
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_a_grammaticalization_marking_a_missing_value_is_corrupt(self):
        self.add("Grammaticalize kot > suffix = Tense: past")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents.records(ChunkType.LANGUAGE_CHANGES)[0]
        record.grammaticalization_marks[0].target.source_id = 999999
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_an_affix_whose_change_is_gone_goes_at_the_next_recalculation(self):
        change = self.add("Grammaticalize kot > suffix = Tense: +future")
        self.project.recalculate(self.daughter)
        [affix] = self.made()
        self.descents.remove_change(change)
        loaded = self.round_trip()
        daughter = loaded.languages[1]
        self.assertIsNotNone(daughter.lexicon.get(affix.id))
        loaded.recalculate(daughter)
        self.assertIsNone(daughter.lexicon.get(affix.id))

class TestCatalog(GrammaticalizationTestCase):
    def test_the_catalog_has_grammaticalization(self):
        [entry] = catalog(ChangeKind.GRAMMATICALIZATION)
        self.assertEqual((entry.name, KIND_NAMES[entry.kind]), ("Grammaticalization", "grammaticalization"))
        self.assertTrue(entry.description)
        # It names one of the parent's words, so its builder fills it in, and its template only shows what to fill in.
        self.assertIn(entry.kind, FILLED_IN)
        self.assertEqual(entry.template, "word > suffix = Category: Value")
        self.assertEqual(entry.read(self.descents, self.link), [])
        with self.assertRaises(ValueError):
            entry.add_to(self.descents, self.link)
        self.assertEqual(self.descents.changes(self.link), [])

if __name__ == "__main__":
    unittest.main()
