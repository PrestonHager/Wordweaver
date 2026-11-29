# test/test_category_changes.py
#
# Category Changes (#118): a Descent link can add or remove a Grammatical Category or a Value, and the daughter's Paradigms follow.

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from category_change import CategoryChange, CategoryEdit, GrammarTarget, NewValue, is_category_notation
from grammar import GrammarOrigin, IrregularOrigin
from grammar_exception import GrammarContent
from language_change import ChangeKind
from lexicon import AffixType, MorphemeRole
from sound_change import NotationError
from sound_change_catalog import CATEGORY_KINDS, VALUE, catalog
from texts import WordToken
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

class CategoryChangeTestCase(unittest.TestCase):
    """A Proto-Language whose nouns mark Number with a plural -i, and whose verbs mark Tense with a past -ta, and a daughter."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["f", "k", "t", "d", "o", "a", "e", "i", "u"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("Noun")
        self.verb = grammar.add_part_of_speech("Verb")
        self.number = grammar.add_category("Number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular", "SG")
        self.plural = grammar.add_value(self.number, "plural", "PL")
        self.tense = grammar.add_category("Tense", [self.verb])
        self.present = grammar.add_value(self.tense, "present", "PRS")
        self.past = grammar.add_value(self.tense, "past", "PST")
        self.plural_suffix = self.affix("i", "PL")
        self.past_suffix = self.affix("ta", "PST")
        self.plural_rule = grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [self.plural], self.plural_suffix)
        self.past_rule = grammar.add_inflection_rule(grammar.default_inflection_class(self.verb), [self.past], self.past_suffix)
        self.foot = self.word("fot", "foot", self.noun)
        self.go = self.word("kot", "go", self.verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)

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

    def category(self, name: str):
        return next((c for c in self.daughter.grammar.categories if c.name == name), None)

    def value_names(self, name: str) -> list[str]:
        category = self.category(name)
        return [v.name for v in category.values] if category is not None else []

    def cells(self, earlier) -> dict[str, str]:
        # The daughter Entry's Paradigm, as each cell's Values' names and its Form.
        grammar = self.daughter.grammar
        return {" ".join(v.name for v in cell.values): str(cell.form) for cell in grammar.paradigm(self.inherited(earlier))}

    def add(self, notation: str, **kwargs) -> CategoryChange:
        return self.descents.add_category_change(self.link, notation, **kwargs)

class TestAddingAValue(CategoryChangeTestCase):
    def test_a_new_value_gives_the_paradigms_new_cells(self):
        change = self.add("+Value Number: dual (DU)", name="Dual innovation", description="a dual appears")
        self.assertEqual((change.kind, change.notation), (ChangeKind.VALUE, "+Value Number: dual (DU)"))
        self.assertEqual(self.cells(self.foot), {"singular": "fot", "plural": "foti"})
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.value_names("Number"), ["singular", "plural", "dual"])
        dual = self.category("Number").values[-1]
        self.assertEqual((dual.abbreviation, dual.origin), ("DU", GrammarOrigin(self.link.id, change.id, 0)))
        self.assertIn(dual, report.grammar_added)
        # No rule marks it yet, so its cell is the bare Form until the daughter gets one.
        self.assertEqual(self.cells(self.foot), {"singular": "fot", "plural": "foti", "dual": "fot"})

    def test_ids_stay_the_same_across_recalculations(self):
        self.add("+Value Number: dual (DU)")
        self.project.recalculate(self.daughter)
        dual = self.category("Number").values[-1]
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)
        self.assertIs(self.category("Number").values[-1], dual)

    def test_a_daughter_rule_for_the_new_value_survives(self):
        self.add("+Value Number: dual (DU)")
        self.project.recalculate(self.daughter)
        grammar = self.daughter.grammar
        dual = self.category("Number").values[-1]
        suffix = self.daughter.lexicon.add("u", ["DU"])
        self.daughter.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        noun = grammar.find_part_of_speech("Noun")
        assert noun is not None
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [dual], suffix)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.foot)["dual"], "fotu")

    def test_turning_it_off_takes_the_value_away(self):
        change = self.add("+Value Number: dual (DU)")
        self.project.recalculate(self.daughter)
        dual = self.category("Number").values[-1]
        change.enabled = False
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.grammar_removed, (dual,))
        self.assertEqual(self.cells(self.foot), {"singular": "fot", "plural": "foti"})

    def test_a_renamed_new_value_is_kept_as_a_grammar_exception(self):
        self.add("+Value Number: dual (DU)")
        self.project.recalculate(self.daughter)
        dual = self.category("Number").values[-1]
        before = GrammarContent.of(self.daughter.grammar)
        self.daughter.grammar.rename_value(dual, "paucal")
        self.assertEqual(len(self.descents.keep_grammar_edits(self.daughter, before)), 1)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.value_names("Number"), ["singular", "plural", "paucal"])
        self.assertIs(self.category("Number").values[-1], dual)

class TestRemovingAValue(CategoryChangeTestCase):
    def test_removing_a_value_drops_its_cells_and_rules(self):
        change = self.add("-Value Number: plural")
        self.assertEqual(change.notation, "-Value Number: plural")
        self.assertEqual(change.edit.target, GrammarTarget((self.plural.id, 0), "plural", True, "Number"))
        plural_rule = next(r for r in self.daughter.grammar.inflection_rules if r.origin is not None and r.origin.source_id == self.plural_rule.id)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.value_names("Number"), ["singular"])
        self.assertEqual(self.cells(self.foot), {"singular": "fot"})
        self.assertNotIn(plural_rule, self.daughter.grammar.inflection_rules)
        self.assertIn(plural_rule, report.grammar_removed)
        # The past rule doesn't mark it, so it stays.
        self.assertEqual(self.cells(self.go), {"present": "kot", "past": "kotta"})

    def test_a_fused_rule_that_marks_it_goes_too(self):
        grammar = self.proto.grammar
        grammar.link_category(self.number, self.verb)
        fused = self.affix("tu", "PST.PL")
        grammar.add_inflection_rule(grammar.default_inflection_class(self.verb), [self.past, self.plural], fused, index=0)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.go)["plural past"], "kottuta")
        self.add("-Value Number: plural")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.cells(self.go), {"singular present": "kot", "singular past": "kotta"})
        self.assertEqual(len(self.daughter.grammar.inflection_rules), 1)

    def test_irregular_forms_in_its_cells_go(self):
        self.proto.grammar.set_irregular_form(self.foot, [self.plural], "fet")
        self.project.recalculate(self.daughter)
        feet = self.daughter.grammar.irregular_forms_of(self.inherited(self.foot))
        self.assertEqual([(str(f.form), f.origin) for f in feet], [("fet", IrregularOrigin.RECALCULATION)])
        self.add("-Value Number: plural")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.grammar.irregular_forms_of(self.inherited(self.foot)), [])

    def test_a_change_can_remove_a_value_an_earlier_one_added(self):
        added = self.add("+Value Number: dual (DU)")
        removed = self.add("-Value Number: dual")
        assert removed.edit.target is not None
        self.assertEqual(removed.edit.target.key, (added.id, 0))
        self.assertFalse(removed.edit.target.from_parent)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.value_names("Number"), ["singular", "plural"])
        # The removal reads the Grammar just before it, so it can't go first.
        with self.assertRaises(NotationError):
            self.descents.add_category_change(self.link, "-Value Number: dual", index=0)

    def test_it_stops_counting_when_the_parent_removes_the_value(self):
        change = self.add("-Value Number: plural")
        self.proto.grammar.remove_value(self.plural)
        self.assertNotIn(change, self.descents.changes(self.link))

class TestAddingACategory(CategoryChangeTestCase):
    def test_a_new_category_gives_the_paradigms_its_cells(self):
        change = self.add("+Category Aspect [Verb]: perfective (PFV), imperfective (IPFV)")
        self.assertEqual(change.kind, ChangeKind.CATEGORY)
        self.assertEqual(change.notation, "+Category Aspect [Verb]: perfective (PFV), imperfective (IPFV)")
        self.project.recalculate(self.daughter)
        aspect = self.category("Aspect")
        assert aspect is not None
        self.assertEqual(aspect.origin, GrammarOrigin(self.link.id, change.id, 0))
        self.assertEqual([v.origin for v in aspect.values], [GrammarOrigin(self.link.id, change.id, n) for n in (1, 2)])
        self.assertEqual([p.name for p in self.daughter.grammar.parts_of_speech_of_category(aspect)], ["Verb"])
        self.assertEqual(set(self.cells(self.go)), {"present perfective", "present imperfective", "past perfective", "past imperfective"})
        self.assertEqual(self.cells(self.go)["past imperfective"], "kotta")
        self.assertEqual(self.cells(self.foot), {"singular": "fot", "plural": "foti"})
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

    def test_values_can_be_added_to_it_later_on_the_link(self):
        aspect = self.add("+Category Aspect [Verb]: perfective")
        self.add("+Value Aspect: imperfective (IPFV)")
        self.add("-Value Aspect: perfective")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.value_names("Aspect"), ["imperfective"])
        self.assertEqual(self.category("Aspect").origin, GrammarOrigin(self.link.id, aspect.id, 0))

    def test_a_category_with_no_parts_of_speech_or_values(self):
        self.add("+Category Evidentiality")
        self.project.recalculate(self.daughter)
        evidentiality = self.category("Evidentiality")
        assert evidentiality is not None
        self.assertEqual((evidentiality.values, evidentiality.part_of_speech_ids), ((), ()))

class TestRemovingACategory(CategoryChangeTestCase):
    def test_removing_a_category_drops_its_values_cells_and_rules(self):
        change = self.add("-Category Tense")
        self.assertEqual(change.notation, "-Category Tense")
        self.project.recalculate(self.daughter)
        self.assertIsNone(self.category("Tense"))
        self.assertEqual(self.cells(self.go), {"": "kot"})
        self.assertEqual(len(self.daughter.grammar.inflection_rules), 1)
        self.assertEqual(self.cells(self.foot), {"singular": "fot", "plural": "foti"})

    def test_removing_a_category_an_earlier_change_added(self):
        self.add("+Category Aspect [Verb]: perfective")
        self.add("-Category Aspect")
        self.project.recalculate(self.daughter)
        self.assertIsNone(self.category("Aspect"))

    def test_add_and_remove_on_a_small_language(self):
        # Number is lost and Aspect gained, in one link: nouns stop inflecting and verbs get twice the cells.
        self.add("-Category Number")
        self.add("+Category Aspect [Verb, Noun]: perfective (PFV), imperfective (IPFV)")
        self.project.recalculate(self.daughter)
        self.assertEqual([c.name for c in self.daughter.grammar.categories], ["Tense", "Aspect"])
        self.assertEqual(self.cells(self.foot), {"perfective": "fot", "imperfective": "fot"})
        self.assertEqual(len(self.cells(self.go)), 4)

class TestCarriedTexts(CategoryChangeTestCase):
    """A carried Text's words keep the Values the daughter still has, so a lost distinction falls away (see carried_texts.carry_values)."""

    def carried_values(self, *notations: str) -> tuple[str, ...]:
        story = self.proto.texts.add("Story")
        story.add_sentence([WordToken(self.foot.id, (self.plural.id,))], "The feet.")
        self.proto.texts.set_carried(story)
        for notation in notations:
            self.add(notation)
        self.project.recalculate(self.daughter)
        copy = self.daughter.texts.copy_of(story.id)
        assert copy is not None
        token = copy.sentences[0].tokens[0]
        assert isinstance(token, WordToken)
        grammar = self.daughter.grammar
        return tuple(value.name for id in token.value_ids if (value := grammar.get_value(id)) is not None)

    def test_a_new_value_leaves_the_word_in_its_cell(self):
        self.assertEqual(self.carried_values("+Value Number: dual"), ("plural",))

    def test_losing_the_category_leaves_the_bare_word(self):
        self.assertEqual(self.carried_values("-Category Number"), ())

    def test_losing_the_value_leaves_a_word_that_doesnt_fit(self):
        # Nothing says which Value takes the lost one's place, so the word loses it, and the Text marks it as not fitting the Paradigm.
        self.assertEqual(self.carried_values("-Value Number: plural"), ())
        self.assertNotIn((), [cell.value_ids for cell in self.daughter.grammar.paradigm(self.inherited(self.foot))])

class TestStages(CategoryChangeTestCase):
    def test_stages_before_and_after_show_the_grammar_with_and_without_the_value(self):
        self.add("+Value Number: dual (DU)")
        before = self.descents.add_stage(self.link, "Early", 0)
        after = self.descents.add_stage(self.link, "Late")
        self.add("-Value Number: plural")
        last = self.descents.add_stage(self.link, "Later")

        def names(stage):
            return [v.name for v in self.descents.stage_grammar(stage).categories[0].values]
        self.assertEqual(names(before), ["singular", "plural"])
        self.assertEqual(names(after), ["singular", "plural", "dual"])
        self.assertEqual(names(last), ["singular", "dual"])
        self.assertEqual(len(self.descents.stage_grammar(last).rules), 1)

    def test_preview_grammar_shows_before_and_after(self):
        change = self.add("-Category Tense")
        change.enabled = False
        before, after = self.descents.preview_grammar(self.link, change, 0)
        self.assertEqual([c.name for c in before.grammar.categories], ["Number", "Tense"])
        self.assertEqual([c.name for c in after.grammar.categories], ["Number"])

class TestNotation(CategoryChangeTestCase):
    def test_it_tells_category_notation_from_sound_notation(self):
        self.assertTrue(is_category_notation("+Value Number: dual"))
        self.assertTrue(is_category_notation(" −category Case"))
        self.assertFalse(is_category_notation("t > d / V_V"))

    def test_names_ignore_case_and_spaces(self):
        change = self.add("+value  number :  dual ( du )")
        self.assertEqual(change.notation, "+Value Number: dual (du)")

    def test_bad_notation_is_refused(self):
        for notation in ("+Value Case: dual", "-Value Number: dual", "+Value Number: plural", "+Value Number", "+Category Number",
                         "+Category Aspect [Adverb]", "+Category Aspect [Verb", "+Category As(pect)", "+Category", "+Value Number: du(al",
                         "+Category Aspect: perfective, perfective", "+Value Number: dual, trial", "-Category Case", "p > b"):
            with self.subTest(notation=notation), self.assertRaises(NotationError):
                self.add(notation)
        self.assertEqual(self.descents.changes(self.link), [])

    def test_rewriting_keeps_the_id_and_can_change_its_kind(self):
        change = self.add("+Value Number: dual")
        self.descents.set_category_notation(change, "-Category Tense")
        self.assertEqual((change.kind, change.notation), (ChangeKind.CATEGORY, "-Category Tense"))
        self.assertEqual(self.descents.changes(self.link), [change])
        with self.assertRaises(NotationError):
            self.descents.set_category_notation(change, "-Category Case")
        self.assertEqual(change.notation, "-Category Tense")

    def test_it_follows_a_renamed_record(self):
        self.add("-Value Number: plural")
        self.proto.grammar.rename_value(self.plural, "many")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.value_names("Number"), ["singular"])

class TestOutOfDate(CategoryChangeTestCase):
    def test_adding_and_rewriting_makes_the_daughter_out_of_date(self):
        change = self.add("+Value Number: dual")
        self.assertTrue(self.descents.is_link_out_of_date(self.link))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_link_out_of_date(self.link))
        self.descents.set_category_notation(change, "+Value Number: trial")
        self.assertTrue(self.descents.is_link_out_of_date(self.link))

    def test_the_target_counts_not_just_its_name(self):
        # Two Values with the same name in different Categories would read the same, but they're different records.
        change = self.add("-Value Number: plural")
        self.project.recalculate(self.daughter)
        target = GrammarTarget((self.past.id, 0), "plural", True, "Number")
        change.edit = CategoryEdit(ChangeKind.VALUE, True, target)
        self.assertTrue(self.descents.is_link_out_of_date(self.link))

class TestOtherLinks(CategoryChangeTestCase):
    def test_a_link_that_doesnt_carry_the_grammar_does_nothing(self):
        other = self.project.add_language("Other", LanguageKind.PROTO_LANGUAGE)
        other_number = other.grammar.add_category("Number", [])
        other.grammar.add_value(other_number, "plural")
        second = self.descents.link(other, self.daughter)
        self.descents.add_category_change(second, "-Value Number: plural")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.value_names("Number"), ["singular", "plural"])

class TestSaving(CategoryChangeTestCase):
    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_round_trip(self):
        self.add("+Value Number: dual (DU)", name="Dual innovation", description="a dual appears")
        self.add("-Value Number: dual")
        self.add("-Value Number: plural").enabled = False
        self.add("+Category Aspect [Verb, Noun]: perfective (PFV), imperfective")
        self.add("-Category Tense")
        self.descents.add_sound_change(self.link, "t > d / o_i")
        self.project.recalculate(self.daughter)
        loaded = self.round_trip()
        link = loaded.descents.links_into(loaded.languages[1])[0]
        mine, theirs = self.descents.changes(self.link), loaded.descents.changes(link)
        self.assertEqual([(c.id, c.kind, c.notation, c.name, c.description, c.enabled) for c in theirs],
                         [(c.id, c.kind, c.notation, c.name, c.description, c.enabled) for c in mine])
        self.assertEqual([c.edit for c in theirs if isinstance(c, CategoryChange)], [c.edit for c in mine if isinstance(c, CategoryChange)])
        self.assertFalse(loaded.descents.is_link_out_of_date(link))
        self.assertTrue(loaded.recalculate(loaded.languages[1]).is_empty)

    def test_a_category_change_on_a_missing_value_is_corrupt(self):
        self.add("-Value Number: plural")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents.records(ChunkType.LANGUAGE_CHANGES)[0]
        record.grammar_target.source_id = 999999
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_a_new_category_for_a_part_of_speech_the_parent_removed_saves_without_it(self):
        self.add("+Category Aspect [Verb, Noun]: perfective")
        self.proto.grammar.remove_part_of_speech(self.verb)
        loaded = self.round_trip()
        change = loaded.descents.changes(loaded.descents.links_into(loaded.languages[1])[0])[0]
        assert isinstance(change, CategoryChange)
        self.assertEqual(change.notation, "+Category Aspect [Noun]: perfective")

class TestEdits(unittest.TestCase):
    def test_an_edit_has_to_make_sense(self):
        with self.assertRaises(ValueError):
            CategoryEdit(ChangeKind.SOUND, False, None, "x")
        with self.assertRaises(ValueError):
            CategoryEdit(ChangeKind.VALUE, False, None, "dual")
        with self.assertRaises(ValueError):
            CategoryEdit(ChangeKind.CATEGORY, False, None, " ")
        self.assertEqual(CategoryEdit(ChangeKind.CATEGORY, False, None, "Aspect", values=(NewValue("perfective", "PFV"),)).notation,
                         "+Category Aspect: perfective (PFV)")

class TestCatalog(CategoryChangeTestCase):
    def test_the_catalog_has_category_and_value_changes(self):
        entries = {entry.name: entry for entry in catalog(None) if entry.kind in CATEGORY_KINDS}
        self.assertTrue(entries)
        for entry in entries.values():
            self.assertTrue(entry.description, entry.name)
            for notation in entry.changes:
                self.assertTrue(is_category_notation(notation), notation)
        # One for each of adding and removing a Category and a Value.
        self.assertEqual({n.split()[0] for e in entries.values() for n in e.changes}, {"+Category", "-Category", "+Value", "-Value"})

    def test_adding_from_the_catalog(self):
        entry = next(e for e in catalog(None) if e.kind == VALUE and e.changes[0].startswith("+Value"))
        added = entry.add_to(self.descents, self.link)
        self.assertEqual(len(added), 1)
        change = added[0]
        assert isinstance(change, CategoryChange)
        self.assertEqual((change.name, change.description), (entry.name, entry.description))
