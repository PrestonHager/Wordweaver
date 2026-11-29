# test/test_reanalysis.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import EntryContent
from language_change import ChangeKind, MorphemeKey
from lexicon import AffixType, Form, MorphemeRole
from reanalysis import ReanalysedPart, ReanalysisChange, breakdown_text, default_parts, read_breakdown
from sound_change_catalog import REANALYSIS, catalog
from wordweaver_project import LanguageKind, Project

class ReanalysisTestCase(unittest.TestCase):
    """A Proto-Language with three words built from Morphemes: a+napron, hamburg+er, and hlaf+weard, and a daughter of it."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["a", "n", "p", "b", "r", "o", "h", "m", "u", "g", "e", "l", "f", "w", "d"])
        self.lexicon = self.proto.lexicon
        self.indefinite = self.affix("a", "INDEF", AffixType.PREFIX)
        self.napron = self.root("napron", "apron")
        self.an_apron = self.word("anapron", "an apron", self.indefinite, self.napron)
        self.hamburg = self.root("hamburg", "Hamburg")
        self.agent = self.affix("er", "AGT", AffixType.SUFFIX)
        self.hamburger = self.word("hamburger", "hamburger", self.hamburg, self.agent)
        self.bread = self.root("hlaf", "bread")
        self.guard = self.root("weard", "guard")
        self.lord = self.word("hlafweard", "lord", self.bread, self.guard)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def root(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        return entry

    def affix(self, form: str, gloss: str, affix_type: AffixType):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def word(self, form: str, gloss: str, *morphemes):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morphemes(entry, morphemes)
        return entry

    def inherited(self, earlier, language=None):
        language = language or self.daughter
        return next(e for e in language.lexicon if any(t.earlier_entry_id == earlier.id for t in e.etymons))

    def breakdown(self, earlier, language=None):
        # A daughter word's Morphemes, as their Forms and first Glosses.
        language = language or self.daughter
        return [(str(m.form), m.glosses[0]) for m in language.lexicon.morphemes_of(self.inherited(earlier, language))]

    def made(self, language=None):
        language = language or self.daughter
        return [e for e in language.lexicon if e.made_by is not None]

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestBreakdowns(ReanalysisTestCase):
    def test_a_word_inherits_its_breakdown(self):
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.breakdown(self.an_apron), [("a", "INDEF"), ("napron", "apron")])
        word = self.inherited(self.an_apron)
        self.assertEqual(self.daughter.lexicon.morphemes_of(word), [self.inherited(self.indefinite), self.inherited(self.napron)])

    def test_a_breakdown_the_daughter_built_stays_when_the_parent_has_none(self):
        plain = self.lexicon.add("pan", ["pan"])
        self.descents.recalculate(self.daughter)
        word = self.inherited(plain)
        self.daughter.lexicon.set_morphemes(word, [self.inherited(self.napron)])
        report = self.descents.recalculate(self.daughter)
        self.assertEqual(word.morpheme_ids, (self.inherited(self.napron).id,))
        self.assertNotIn(word, report.changed)

    def test_a_parent_edit_to_the_breakdown_flows_down(self):
        self.descents.recalculate(self.daughter)
        self.lexicon.set_morphemes(self.an_apron, [self.napron])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.descents.recalculate(self.daughter)
        self.assertEqual(self.breakdown(self.an_apron), [("napron", "apron")])
        self.assertIn(self.inherited(self.an_apron), report.changed)

class TestReanalysis(ReanalysisTestCase):
    def test_a_napron_becomes_an_apron(self):
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2], name="Reanalysis")
        self.assertEqual(change.kind, ChangeKind.REANALYSIS)
        self.assertEqual(change.notation, "anapron → an + apron")
        report = self.descents.recalculate(self.daughter)
        word = self.inherited(self.an_apron)
        # The Form doesn't change, only the breakdown, which is two new Morphemes the Change made.
        self.assertEqual(str(word.form), "anapron")
        self.assertEqual(self.breakdown(self.an_apron), [("an", "INDEF"), ("apron", "apron")])
        an, apron = self.daughter.lexicon.morphemes_of(word)
        self.assertEqual((an.morpheme_role, an.affix_type), (MorphemeRole.AFFIX, AffixType.PREFIX))
        self.assertEqual((apron.morpheme_role, apron.affix_type), (MorphemeRole.ROOT, None))
        self.assertEqual((an.made_by, apron.made_by), ((change.id, 0), (change.id, 1)))
        self.assertEqual({an, apron} & set(report.added), {an, apron})
        self.assertFalse(an.is_inherited)
        # The old Morphemes are still inherited, since they're still the parent's.
        self.assertEqual(str(self.inherited(self.napron).form), "napron")
        self.assertEqual(word.definitions[0].glosses, ("an apron",))

    def test_the_report_says_which_breakdowns_changed(self):
        self.descents.recalculate(self.daughter)
        word = self.inherited(self.an_apron)
        before = word.morpheme_ids
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        report = self.descents.recalculate(self.daughter)
        self.assertEqual(report.breakdowns, (word,))
        self.assertEqual(report.old_breakdown(word), before)
        self.assertNotEqual(word.morpheme_ids, before)
        self.assertIsNone(report.old_breakdown(self.inherited(self.lord)))
        self.assertEqual(self.descents.recalculate(self.daughter).breakdowns, ())

    def test_hamburger_splits_into_ham_and_burger(self):
        self.descents.add_reanalysis(self.link, self.hamburger, [3], [ReanalysedPart.root("ham"), ReanalysedPart.root("burger")])
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.breakdown(self.hamburger), [("ham", "ham"), ("burger", "burger")])

    def test_a_split_into_three_keeps_a_morpheme_that_lines_up(self):
        # hamburg+er as ham + burg + er: the last part is still the old suffix, so the word keeps its inherited Entry.
        self.descents.add_reanalysis(self.link, self.hamburger, [3, 7])
        self.descents.recalculate(self.daughter)
        morphemes = self.daughter.lexicon.morphemes_of(self.inherited(self.hamburger))
        self.assertEqual([str(m.form) for m in morphemes], ["ham", "burg", "er"])
        self.assertIs(morphemes[2], self.inherited(self.agent))
        self.assertEqual([m.glosses[0] for m in morphemes[:2]], ["Hamburg", "Hamburg"])

    def test_two_morphemes_join_into_one(self):
        self.descents.add_reanalysis(self.link, self.lord, [], [ReanalysedPart.root("lord")])
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.breakdown(self.lord), [("hlafweard", "lord")])

    def test_a_part_can_keep_another_of_the_parents_morphemes(self):
        an = self.affix("an", "INDEF", AffixType.PREFIX)
        apron = self.root("apron", "apron")
        self.descents.add_reanalysis(self.link, self.an_apron, [2], [ReanalysedPart.keep(an), ReanalysedPart.keep(apron)])
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.daughter.lexicon.morphemes_of(self.inherited(self.an_apron)), [self.inherited(an), self.inherited(apron)])
        self.assertEqual(self.made(), [])

    def test_default_parts(self):
        form = self.an_apron.form
        self.assertEqual(default_parts(self.lexicon, self.an_apron, form, [2]),
                         [ReanalysedPart.affix(AffixType.PREFIX, "INDEF"), ReanalysedPart.root("apron")])
        self.assertEqual(default_parts(self.lexicon, self.an_apron, form, [1]), [ReanalysedPart.keep(self.indefinite), ReanalysedPart.keep(self.napron)])
        self.assertEqual(default_parts(self.lexicon, self.lord, self.lord.form, []), [ReanalysedPart.root("bread.guard")])
        plain = self.lexicon.add("pan", ["pan"])
        self.assertEqual(default_parts(self.lexicon, plain, plain.form, [1]), [ReanalysedPart.root("pan"), ReanalysedPart.root("pan")])

    def test_ids_stay_the_same_across_recalculations(self):
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        ids = [e.id for e in self.made()]
        breakdown = self.inherited(self.an_apron).morpheme_ids
        report = self.descents.recalculate(self.daughter)
        self.assertTrue(report.is_empty)
        self.assertEqual([e.id for e in self.made()], ids)
        self.assertEqual(self.inherited(self.an_apron).morpheme_ids, breakdown)

    def test_redrawing_keeps_the_ids_of_parts_in_the_same_place(self):
        change = self.descents.add_reanalysis(self.link, self.hamburger, [3])
        self.descents.recalculate(self.daughter)
        ham = self.daughter.lexicon.morphemes_of(self.inherited(self.hamburger))[0]
        self.descents.set_reanalysis(change, [3], [ReanalysedPart.root("ham"), ReanalysedPart.root("burger")])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.descents.recalculate(self.daughter)
        self.assertEqual(self.daughter.lexicon.morphemes_of(self.inherited(self.hamburger))[0].id, ham.id)
        self.assertEqual(self.breakdown(self.hamburger), [("ham", "ham"), ("burger", "burger")])
        self.assertIn(ham, report.changed)

    def test_hand_edits_to_a_new_morphemes_other_fields_stay(self):
        noun = self.daughter.grammar.add_part_of_speech("Noun")
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        apron = self.made()[1]
        self.daughter.grammar.set_part_of_speech(apron, noun)
        self.descents.recalculate(self.daughter)
        self.assertEqual(apron.part_of_speech_id, noun.id)

    def test_later_changes_run_on_the_new_morphemes(self):
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.add_sound_change(self.link, "p > b")
        self.descents.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.an_apron).form), "anabron")
        self.assertEqual(self.breakdown(self.an_apron), [("an", "INDEF"), ("abron", "apron")])

    def test_earlier_changes_set_the_form_the_boundaries_are_drawn_on(self):
        self.descents.add_sound_change(self.link, "p > b")
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.assertEqual(change.form, Form.parse("anabron"))
        self.assertEqual(str(self.descents.reanalysis_form(self.link, self.an_apron, 0)), "anapron")

    def test_boundaries_that_no_longer_fit_skip_the_word(self):
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        # A Change before it now drops a sound, so /anaron/ is shorter than the Form the boundaries were drawn on.
        self.descents.add_sound_change(self.link, "p > ∅", index=0)
        report = self.descents.recalculate(self.daughter)
        self.assertEqual(len(report.problems), 1)
        self.assertIn("Draw them again", report.problems[0].message)
        self.assertEqual(self.breakdown(self.an_apron), [("a", "INDEF"), ("naron", "apron")])
        self.assertEqual(self.made(), [])
        self.assertEqual(len(report.removed), 2)

    def test_removing_or_turning_off_the_change_puts_the_old_breakdown_back(self):
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        change.enabled = False
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.breakdown(self.an_apron), [("a", "INDEF"), ("napron", "apron")])
        self.assertEqual(self.made(), [])
        change.enabled = True
        self.descents.recalculate(self.daughter)
        self.descents.remove_change(change)
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.made(), [])

    def test_removing_the_word_from_the_parent_stops_the_change_counting(self):
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        self.lexicon.remove(self.an_apron)
        self.assertNotIn(change, self.descents.changes(self.link))
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.made(), [])

    def test_the_scope_still_counts(self):
        tag = self.project.tags.add("old")
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.set_scope(change, change.scope.regular(tags=[tag]))
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.breakdown(self.an_apron), [("a", "INDEF"), ("napron", "apron")])
        self.assertEqual(self.made(), [])

    def test_an_exception_on_the_reanalysed_word_survives(self):
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        word = self.inherited(self.an_apron)
        before = EntryContent.of(word)
        self.daughter.lexicon.edit(word, form="anaprun", glosses=["a cloth"])
        exception = self.descents.keep_edits(word, before)
        self.assertIsNotNone(exception)
        self.descents.recalculate(self.daughter)
        self.assertEqual(str(word.form), "anaprun")
        self.assertEqual(word.glosses, ("a cloth",))
        self.assertIs(self.descents.exception_of(word), exception)
        self.assertEqual(self.breakdown(self.an_apron), [("an", "INDEF"), ("apron", "apron")])

    def test_a_stage_shows_the_breakdown_and_new_morphemes_at_that_point(self):
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.add_sound_change(self.link, "p > b")
        before = self.descents.add_stage(self.link, "Before", 0)
        middle = self.descents.add_stage(self.link, "Middle", 1)
        self.assertEqual(self.descents.stage_language(before).made, ())
        state = self.descents.stage_language(middle)
        self.assertEqual([str(d.form) for d in state.made], ["an", "apron"])
        draft = state.entry(self.an_apron)
        assert draft is not None
        self.assertEqual(draft.morphemes, (MorphemeKey(made_by=(change.id, 0)), MorphemeKey(made_by=(change.id, 1))))

    def test_detaching_keeps_the_new_morphemes_as_the_daughters_own(self):
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        made = self.made()
        self.descents.detach(self.link)
        self.assertEqual([e.made_by for e in made], [None, None])
        self.assertEqual(self.breakdown(self.an_apron), [("an", "INDEF"), ("apron", "apron")])

    def test_the_daughter_is_out_of_date_until_recalculated(self):
        self.descents.recalculate(self.daughter)
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.descents.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.descents.set_reanalysis(change, [2], [ReanalysedPart.affix(AffixType.PREFIX, "a"), ReanalysedPart.root("apron")])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))

    def test_bad_reanalyses_are_refused(self):
        with self.assertRaises(ValueError):
            self.descents.add_reanalysis(self.link, self.napron, [2])
        with self.assertRaises(ValueError):
            self.descents.add_reanalysis(self.link, self.an_apron, [0])
        with self.assertRaises(ValueError):
            self.descents.add_reanalysis(self.link, self.an_apron, [3, 2])
        with self.assertRaises(ValueError):
            self.descents.add_reanalysis(self.link, self.an_apron, [2], [ReanalysedPart.root("x")])
        with self.assertRaises(ValueError):
            self.descents.add_reanalysis(self.link, self.an_apron, [2], [ReanalysedPart.keep(self.hamburger), ReanalysedPart.root("x")])
        with self.assertRaises(ValueError):
            self.descents.add_reanalysis(self.link, self.inherited_copy(), [2])
        with self.assertRaises(ValueError):
            ReanalysedPart.root(" ")
        with self.assertRaises(ValueError):
            ReanalysedPart(None, MorphemeRole.AFFIX, None, ("x",))
        self.assertEqual(self.descents.changes(self.link), [])

    def inherited_copy(self):
        self.descents.recalculate(self.daughter)
        return self.inherited(self.an_apron)

    def test_reading_a_breakdown(self):
        form = self.an_apron.form
        self.assertEqual(read_breakdown("an+apron", form), (2,))
        self.assertEqual(read_breakdown(" a + n + apron ", form), (1, 2))
        self.assertEqual(read_breakdown("anapron", form), ())
        self.assertEqual(breakdown_text(form, (2,)), "an+apron")
        for bad in ("an+aprun", "an++apron", "+anapron"):
            with self.assertRaises(ValueError):
                read_breakdown(bad, form)

    def test_its_in_the_catalog(self):
        entry = next(e for e in catalog(None) if e.name == "Reanalysis")
        self.assertEqual(entry.kind, REANALYSIS)
        self.assertIn("napron", entry.description)

class TestSavingReanalysis(ReanalysisTestCase):
    def test_a_reanalysis_round_trips(self):
        tag = self.project.tags.add("old")
        an = self.affix("an", "INDEF", AffixType.PREFIX)
        change = self.descents.add_reanalysis(self.link, self.an_apron, [2], [ReanalysedPart.keep(an), ReanalysedPart.root("apron", "cloth")],
                                              "Reanalysis", "a word's parts get reinterpreted")
        self.descents.set_scope(change, change.scope.regular(tags=[tag]))
        change.enabled = False
        self.descents.add_reanalysis(self.link, self.hamburger, [3], [ReanalysedPart.affix(AffixType.PREFIX, "ham"), ReanalysedPart.root("burger")])
        project = self.round_trip()
        daughter = next(l for l in project.languages if l.name == "Test")
        link = project.descents.links_into(daughter)[0]
        first, second = project.descents.changes(link)
        assert isinstance(first, ReanalysisChange) and isinstance(second, ReanalysisChange)
        self.assertEqual((first.id, first.entry_id, first.form, first.boundaries, first.parts),
                         (change.id, change.entry_id, change.form, change.boundaries, change.parts))
        self.assertEqual((first.name, first.description, first.enabled), ("Reanalysis", "a word's parts get reinterpreted", False))
        self.assertEqual([t.name for t in first.scope.tags], ["old"])
        self.assertEqual(second.parts, (ReanalysedPart.affix(AffixType.PREFIX, "ham"), ReanalysedPart.root("burger")))
        self.assertFalse(project.descents.is_out_of_date(daughter) and not self.descents.is_out_of_date(self.daughter))

    def test_new_morphemes_round_trip_and_keep_their_ids(self):
        self.descents.add_reanalysis(self.link, self.an_apron, [2])
        self.descents.recalculate(self.daughter)
        made = [(e.id, e.made_by) for e in self.made()]
        project = self.round_trip()
        daughter = next(l for l in project.languages if l.name == "Test")
        self.assertEqual([(e.id, e.made_by) for e in self.made(daughter)], made)
        self.assertFalse(project.descents.is_out_of_date(daughter))
        self.assertTrue(project.descents.recalculate(daughter).is_empty)
        self.assertEqual(self.breakdown(self.an_apron, daughter), [("an", "INDEF"), ("apron", "apron")])

if __name__ == "__main__":
    unittest.main()
