# test/test_polysemy.py
#
# Splitting a Polysemous Entry and merging Definitions (#117, spec #23).

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import DefinitionContent, EntryContent
from language_change import ChangeKind, Scope
from lexicon import ConceptReference, ConceptSource, Entry, EtymonKind
from polysemy import SemanticMerger, SemanticSplit, check_groups, merge_definitions
from semantic_change import SemanticKind
from sound_change_catalog import catalog
from texts import WordToken
from carried_texts import inherited_entries
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

SHORE = ConceptReference(ConceptSource.OPEN_ENGLISH_WORDNET, "oewn-09213565-n")
SHADE = ConceptReference(ConceptSource.OPEN_ENGLISH_WORDNET, "oewn-14524849-n")

class PolysemyTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["k", "a", "t", "p", "b", "n", "u", "s", "i"])
        lexicon = self.proto.lexicon
        self.noun = self.proto.grammar.add_part_of_speech("Noun")
        # A small fixed Language: a bank that's a shore, a bench, and a heap, a shade that's a shadow too, and a hound.
        self.banka = lexicon.add("banka", ["shore"])
        self.proto.grammar.set_part_of_speech(self.banka, self.noun)
        lexicon.set_concept_reference(self.banka, self.banka.definitions[0], SHORE)
        lexicon.add_definition(self.banka, ["bench"])
        lexicon.add_definition(self.banka, ["heap"])
        self.sita = lexicon.add("sita", ["shade"])
        lexicon.set_concept_reference(self.sita, self.sita.definitions[0], SHADE)
        lexicon.add_definition(self.sita, ["shadow"], description="the dark shape a thing casts")
        self.kata = lexicon.add("kata", ["hound"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)

    def tearDown(self):
        self.temp_dir.cleanup()

    def from_parent(self, earlier: Entry) -> list[Entry]:
        # The daughter's Entries inherited from a parent Entry, the one that kept its ID first.
        return [e for e in self.daughter.lexicon if any(etymon.earlier_entry_id == earlier.id for etymon in e.etymons)]

    def inherited(self, earlier: Entry) -> Entry:
        return next(e for e in self.from_parent(earlier) if e.made_by is None)

    def glosses(self, entry: Entry) -> list[tuple[str, ...]]:
        return [d.glosses for d in entry.definitions]

    def split_entries(self, change: SemanticSplit) -> list[Entry]:
        return sorted((e for e in self.daughter.lexicon if e.made_by is not None and e.made_by[0] == change.id), key=lambda e: e.made_by or ())

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestSplit(PolysemyTestCase):
    def test_split_entries_and_a_reanalysiss_morphemes_are_each_made_once(self):
        # Splits and Reanalysis both make Entries (Entry.made_by), but a split's are inherited, so only the split step makes them.
        # A Reanalysis on another word on the same link makes its Morphemes as usual.
        lexicon = self.proto.lexicon
        word = lexicon.add("napu", ["apron"])
        split = self.descents.add_split(self.link, self.banka, [[1], [2]])
        reanalysis = self.descents.add_reanalysis(self.link, word, [1])
        for _ in range(2):
            self.project.recalculate(self.daughter)
            made = [e for e in self.daughter.lexicon if e.made_by is not None]
            split_made = [e for e in made if e.made_by[0] == split.id]  # pyright: ignore[reportOptionalSubscript]
            reanalysis_made = [e for e in made if e.made_by[0] == reanalysis.id]  # pyright: ignore[reportOptionalSubscript]
            self.assertEqual(len(made), len(split_made) + len(reanalysis_made))
            self.assertEqual(sorted(e.made_by or (0, 0) for e in split_made), [(split.id, 1), (split.id, 2)])
            # Each split Entry is inherited from the bank, and none is copied again without an Etymon.
            self.assertTrue(all(any(t.kind is EtymonKind.INHERITED for t in e.etymons) for e in split_made))
            self.assertEqual(self.glosses(split_made[0]), [("bench",)])
            self.assertTrue(reanalysis_made)
            self.assertTrue(all(not e.etymons for e in reanalysis_made))

    def test_a_split_gives_each_group_its_own_entry(self):
        bank = self.inherited(self.banka)
        change = self.descents.add_split(self.link, self.banka, [[1], [2]])
        report = self.project.recalculate(self.daughter)
        self.assertIs(change.kind, ChangeKind.SEMANTIC_SPLIT)
        self.assertEqual((change.name, change.description), ("Semantic split", "a word with several meanings becomes separate words"))
        self.assertEqual(change.notation, "Definition 2 | Definition 3 → new Entries")
        # The Entry keeps its ID and the Definitions no group took.
        self.assertIs(self.inherited(self.banka), bank)
        self.assertEqual(self.glosses(bank), [("shore",)])
        bench, heap = self.split_entries(change)
        self.assertEqual((self.glosses(bench), self.glosses(heap)), ([("bench",)], [("heap",)]))
        self.assertEqual((bench.made_by, heap.made_by), ((change.id, 1), (change.id, 2)))
        for entry in (bench, heap):
            # Each has the same Form and an inherited Etymon to the parent Entry, so its history shows, and the Part of Speech carries.
            self.assertEqual(str(entry.form), "banka")
            [etymon] = entry.etymons
            self.assertEqual((etymon.kind, etymon.earlier_entry_id, etymon.descent_id), (EtymonKind.INHERITED, self.banka.id, self.link.id))
            self.assertEqual(self.daughter.grammar.get_part_of_speech(entry.part_of_speech_id).name, "Noun")  # pyright: ignore[reportOptionalMemberAccess, reportArgumentType]
        self.assertEqual(report.added, (bench, heap))
        self.assertIn(bank, report.definitions_changed)
        self.assertEqual(self.descents.exception_link(bench), self.link)

    def test_a_group_can_take_several_definitions(self):
        change = self.descents.add_split(self.link, self.banka, [[2, 1]])
        self.project.recalculate(self.daughter)
        self.assertEqual(change.groups, ((1, 2),))
        [both] = self.split_entries(change)
        self.assertEqual(self.glosses(both), [("bench",), ("heap",)])
        self.assertEqual(change.notation, "Definitions 2 + 3 → new Entry")

    def test_later_changes_run_on_each_split_entry_on_its_own(self):
        change = self.descents.add_split(self.link, self.banka, [[1, 2]])
        self.descents.add_sound_change(self.link, "k > t")
        # The second Definition is only on the new Entry now, so the Semantic Change only gives that one a new meaning.
        semantic = self.descents.add_semantic_change(self.link, SemanticKind.PEJORATION, ["junk"], position=1)
        self.descents.set_scope(semantic, Scope.sporadic([self.banka]))
        merger = self.descents.add_merger(self.link)
        report = self.project.recalculate(self.daughter)
        bank = self.inherited(self.banka)
        [split] = self.split_entries(change)
        self.assertEqual((str(bank.form), str(split.form)), ("banta", "banta"))
        self.assertEqual(self.glosses(bank), [("shore",)])
        # bench | junk, merged into one by the merger after it.
        self.assertEqual(self.glosses(split), [("bench", "junk")])
        self.assertIn("no Definition 2", " ".join(p.message for p in report.problems if p.change is semantic))
        self.assertTrue(any(p.entry is self.banka for p in report.problems))
        # The merger runs on the original Entries too.
        self.assertEqual(self.glosses(self.inherited(self.sita)), [("shade", "shadow")])
        self.assertIs(merger.kind, ChangeKind.SEMANTIC_MERGER)

    def test_ids_are_stable_over_recalculations(self):
        change = self.descents.add_split(self.link, self.banka, [[1], [2]])
        self.project.recalculate(self.daughter)
        ids = [(e.id, [d.id for d in e.definitions]) for e in self.split_entries(change)]
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.assertEqual([(e.id, [d.id for d in e.definitions]) for e in self.split_entries(change)], ids)
        # Editing the groups keeps the IDs of the new Entries still there, by their place.
        self.descents.set_split(change, [[2]])
        report = self.project.recalculate(self.daughter)
        [heap] = self.split_entries(change)
        self.assertEqual((heap.id, self.glosses(heap)), (ids[0][0], [("heap",)]))
        self.assertEqual(len(report.removed), 1)
        self.assertEqual(self.glosses(self.inherited(self.banka)), [("shore",), ("bench",)])

    def test_removing_or_turning_off_the_split_brings_the_entry_back_together(self):
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.project.recalculate(self.daughter)
        [bench] = self.split_entries(change)
        change.enabled = False
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.removed, (bench,))
        self.assertEqual(self.glosses(self.inherited(self.banka)), [("shore",), ("bench",), ("heap",)])
        change.enabled = True
        self.project.recalculate(self.daughter)
        self.assertEqual(len(self.split_entries(change)), 1)
        self.descents.remove_change(change)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.split_entries(change), [])
        self.assertEqual(len(self.from_parent(self.banka)), 1)

    def test_a_split_that_no_longer_fits_is_skipped_and_reported(self):
        change = self.descents.add_split(self.link, self.sita, [[1]])
        self.project.recalculate(self.daughter)
        self.assertEqual(len(self.split_entries(change)), 1)
        # A merger before it leaves the Entry one Definition, so there's nothing to split off.
        self.descents.add_merger(self.link, index=0)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.split_entries(change), [])
        self.assertEqual(len(report.removed), 1)
        [problem] = [p for p in report.problems if p.change is change]
        self.assertIn("no Definition 2", problem.message)

    def test_the_parent_entry_going_removes_the_split_entries(self):
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.project.recalculate(self.daughter)
        self.proto.lexicon.remove(self.banka)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.split_entries(change), [])
        self.assertEqual(self.descents.changes(self.link), [])

    def test_bad_splits_are_refused(self):
        for groups in ([], [[]], [[-1]], [[1], [1, 2]]):
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                check_groups(groups)
        for groups in ([[3]], [[0, 1, 2]], [[0], [1, 2]]):
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                self.descents.add_split(self.link, self.banka, groups)
        with self.assertRaises(ValueError):
            self.descents.add_split(self.link, self.kata, [[0]])
        with self.assertRaises(ValueError):
            self.descents.add_split(self.link, self.inherited(self.banka), [[1]])
        change = self.descents.add_split(self.link, self.banka, [[1]])
        with self.assertRaises(ValueError):
            self.descents.set_split(change, [[5]])
        self.assertEqual(change.groups, ((1,),))
        self.assertEqual(self.descents.changes(self.link), [change])

    def test_split_definitions_are_the_ones_where_it_goes(self):
        self.descents.add_merger(self.link)
        self.assertEqual([d.glosses for d in self.descents.split_definitions(self.link, self.banka)], [("shore", "bench"), ("heap",)])
        self.assertEqual(len(self.descents.split_definitions(self.link, self.banka, 0)), 3)

    def test_the_split_can_move_to_another_entry(self):
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.project.recalculate(self.daughter)
        [split] = self.split_entries(change)
        self.descents.set_split(change, [[1]], self.sita)
        self.project.recalculate(self.daughter)
        [moved] = self.split_entries(change)
        self.assertIs(moved, split)
        self.assertEqual(moved.etymons[0].earlier_entry_id, self.sita.id)
        self.assertEqual(self.glosses(moved), [("shadow",)])

class TestSplitExceptions(PolysemyTestCase):
    def test_an_exception_on_a_split_entry_survives_recalculation(self):
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.project.recalculate(self.daughter)
        [bench] = self.split_entries(change)
        computed = self.descents.computed(bench)
        assert computed is not None
        self.assertEqual(computed.definitions, (DefinitionContent(("bench",)),))
        before = EntryContent.of(bench)
        self.daughter.lexicon.edit(bench, form="bunka")
        self.daughter.lexicon.edit_definition(bench, bench.definitions[0], glosses=["seat"])
        exception = self.descents.keep_edits(bench, before)
        assert exception is not None
        self.assertEqual(exception.entry_id, bench.id)
        self.descents.add_sound_change(self.link, "a > i")
        self.project.recalculate(self.daughter)
        self.assertEqual((str(bench.form), self.glosses(bench)), ("bunka", [("seat",)]))
        self.assertEqual(str(self.inherited(self.banka).form), "binki")
        recalculated = self.descents.recalculated(bench)
        assert recalculated is not None
        self.assertEqual(recalculated.definitions[0].glosses, ("seat",))
        self.assertIs(self.descents.exception_of(bench), exception)
        # Editing it back to what the Changes make drops it.
        before = EntryContent.of(bench)
        self.daughter.lexicon.edit(bench, form="binki")
        self.daughter.lexicon.edit_definition(bench, bench.definitions[0], glosses=["bench"])
        self.assertIsNone(self.descents.keep_edits(bench, before))

    def test_an_exception_on_the_original_entry_survives_too(self):
        bank = self.inherited(self.banka)
        self.descents.add_exception(bank, definitions=[DefinitionContent(("riverbank",))])
        change = self.descents.add_split(self.link, self.banka, [[1], [2]])
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(bank), [("riverbank",)])
        self.assertEqual([self.glosses(e) for e in self.split_entries(change)], [[("bench",)], [("heap",)]])

    def test_a_split_entrys_exception_goes_at_the_end_of_the_link(self):
        stage = self.descents.add_stage(self.link, "Old Test", 0)
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.project.recalculate(self.daughter)
        [bench] = self.split_entries(change)
        exception = self.descents.add_exception(bench, form=self.inherited(self.kata).form, stage=stage)
        self.assertIsNone(exception.stage_id)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(bench.form), "kata")
        self.assertEqual(str(self.inherited(self.banka).form), "banka")

    def test_the_exception_goes_with_its_split_entry(self):
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.project.recalculate(self.daughter)
        [bench] = self.split_entries(change)
        self.descents.add_exception(bench, definitions=[DefinitionContent(("seat",))])
        self.descents.remove_change(change)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.descents.exceptions(self.link), [])

class TestSplitElsewhere(PolysemyTestCase):
    def test_carried_texts_keep_pointing_at_the_entry_that_kept_its_id(self):
        story = self.proto.texts.add("Story")
        story.add_sentence([WordToken(self.banka.id)], "The bank.")
        self.proto.texts.set_carried(story)
        self.descents.add_split(self.link, self.banka, [[1], [2]])
        self.project.recalculate(self.daughter)
        copy = self.daughter.texts.copy_of(story.id)
        assert copy is not None
        bank = self.inherited(self.banka)
        self.assertEqual(copy.sentences[0].tokens, (WordToken(bank.id),))
        self.assertIs(inherited_entries(self.descents, self.link)[self.banka.id], bank)

    def test_stages_show_the_split_entries_after_the_split(self):
        before = self.descents.add_stage(self.link, "Old Test", 0)
        self.descents.add_split(self.link, self.banka, [[1]])
        after = self.descents.add_stage(self.link, "Middle Test", 1)
        self.assertEqual(self.descents.stage_language(before).made, ())
        [made] = self.descents.stage_language(after).made
        self.assertEqual((made.earlier, made.definitions), (self.banka, (DefinitionContent(("bench",)),)))
        bank = next(d for d in self.descents.stage_lexicon(after) if d.earlier is self.banka)
        self.assertEqual(len(bank.definitions), 2)

    def test_preview_shows_the_entry_losing_its_definitions(self):
        candidate = SemanticSplit(0, self.banka.id, [[1]])
        [row] = self.descents.preview_new_change(self.link, candidate)
        self.assertEqual((row.entry, len(row.before_definitions), len(row.after_definitions)), (self.banka, 3, 2))

    def test_adding_or_editing_a_split_puts_the_daughter_out_of_date(self):
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.descents.set_split(change, [[2]])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        merger = self.descents.add_merger(self.link)
        self.project.recalculate(self.daughter)
        self.descents.set_merger(merger, 0, 2)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))

    def test_detaching_keeps_the_split_entries_as_the_daughters_own(self):
        change = self.descents.add_split(self.link, self.banka, [[1]])
        self.project.recalculate(self.daughter)
        [bench] = self.split_entries(change)
        self.descents.detach(self.link)
        self.assertIsNone(bench.made_by)
        self.assertIn(bench, self.daughter.lexicon)
        self.assertEqual(self.glosses(bench), [("bench",)])
        self.project.recalculate(self.daughter)
        self.assertIn(bench, self.daughter.lexicon)

    def test_two_links_still_join_the_original_entry(self):
        # A second parent's cognate joins the Entry that kept the ID, not one a split made.
        other = self.project.add_daughter(self.proto, "Sister")
        self.project.recalculate(other)
        sister_link = self.descents.links_into(other)[0]
        self.descents.add_split(sister_link, self.banka, [[1]])
        self.project.recalculate(other)
        self.descents.link(other, self.daughter)
        self.project.recalculate(self.daughter)
        bank = self.inherited(self.banka)
        self.assertEqual(len([e for e in bank.etymons if e.kind is EtymonKind.INHERITED]), 2)

class TestMerger(PolysemyTestCase):
    def test_a_merger_makes_two_definitions_one(self):
        sita = self.inherited(self.sita)
        ids = [d.id for d in sita.definitions]
        change = self.descents.add_merger(self.link)
        self.assertEqual((change.name, change.description, change.notation),
                         ("Semantic merger", "two of a word's meanings become one", "Definitions 1 + 2 → one"))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(EntryContent.of(sita).definitions, (DefinitionContent(("shade", "shadow"), (), "the dark shape a thing casts", SHADE),))
        # The merged one keeps the first Definition's ID.
        self.assertEqual([d.id for d in sita.definitions], ids[:1])
        # An Entry with one Definition is left alone, and isn't a problem.
        self.assertEqual(self.glosses(self.inherited(self.kata)), [("hound",)])
        self.assertEqual(report.problems, ())
        self.assertEqual(self.glosses(self.inherited(self.banka)), [("shore", "bench"), ("heap",)])
        self.descents.set_merger(change, 1, 2)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.inherited(self.banka)), [("shore",), ("bench", "heap")])
        self.assertEqual(len(sita.definitions), 2)

    def test_a_merger_follows_its_scope(self):
        change = self.descents.add_merger(self.link)
        self.descents.set_scope(change, Scope.sporadic([self.banka]))
        self.project.recalculate(self.daughter)
        self.assertEqual(len(self.inherited(self.sita).definitions), 2)
        self.assertEqual(len(self.inherited(self.banka).definitions), 2)

    def test_merged_glosses_and_concept_references(self):
        a = DefinitionContent(("shade", "shadow"), ("umbra",), "dark", SHADE)
        b = DefinitionContent(("shadow", "ghost"), ("umbra", "spirit"), "dark", SHORE)
        self.assertEqual(merge_definitions(a, b), DefinitionContent(("shade", "shadow", "ghost"), ("umbra", "spirit"), "dark", None))
        self.assertEqual(merge_definitions(DefinitionContent(("a",)), DefinitionContent(("b",), (), "", SHORE)).concept_reference, SHORE)
        self.assertEqual(merge_definitions(DefinitionContent(("a",), (), "x"), DefinitionContent(("b",), (), "y")).description, "x; y")

    def test_bad_mergers_are_refused(self):
        for first, second in ((0, 0), (1, 0), (-1, 1)):
            with self.subTest(first=first, second=second), self.assertRaises(ValueError):
                self.descents.add_merger(self.link, first, second)
        change = self.descents.add_merger(self.link)
        with self.assertRaises(ValueError):
            self.descents.set_merger(change, 2, 2)
        self.assertEqual((change.first, change.second), (0, 1))

    def test_an_exception_still_wins_over_a_merger(self):
        sita = self.inherited(self.sita)
        self.descents.add_merger(self.link)
        self.project.recalculate(self.daughter)
        before = EntryContent.of(sita)
        self.daughter.lexicon.edit_definition(sita, sita.definitions[0], glosses=["shade"])
        self.descents.keep_edits(sita, before)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(sita), [("shade",)])

class TestCatalog(PolysemyTestCase):
    def test_both_are_in_the_catalog(self):
        split, = catalog(ChangeKind.SEMANTIC_SPLIT)
        merger, = catalog(ChangeKind.SEMANTIC_MERGER)
        self.assertEqual(split.title, "Semantic split: a word with several meanings becomes separate words")
        self.assertEqual(merger.title, "Semantic merger: two of a word's meanings become one")
        for entry in (split, merger):
            self.assertIsNone(entry.semantic_kind)
            self.assertTrue(entry.example_text.startswith("For example, "))
            self.assertTrue(entry.note)
            self.assertTrue(entry.template)
            with self.assertRaises(ValueError):
                entry.add_to(self.descents, self.link)
        # They aren't among the six named kinds.
        self.assertEqual(len(catalog(ChangeKind.SEMANTIC)), len(SemanticKind))

class TestSaving(PolysemyTestCase):
    def build(self) -> tuple[SemanticSplit, SemanticMerger]:
        self.descents.add_sound_change(self.link, "k > t")
        split = self.descents.add_split(self.link, self.banka, [[1], [2]])
        merger = self.descents.add_merger(self.link, name="Mine", about="mine too")
        merger.enabled = False
        self.descents.set_scope(merger, Scope.sporadic([self.sita]))
        return split, merger

    def loaded(self, project: Project):
        daughter = next(language for language in project.languages if language.name == "Test")
        return daughter, project.descents.changes(project.descents.links_into(daughter)[0])

    def save_with_record(self, index: int, **fields) -> str:
        contents = FileContents.read(self.file)
        record = sorted(contents.records(ChunkType.LANGUAGE_CHANGES), key=lambda r: r.position)[index]
        for key, value in fields.items():
            if isinstance(value, list):
                del getattr(record, key)[:]
                getattr(record, key).extend(value)
            else:
                setattr(record, key, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_splits_and_mergers_round_trip(self):
        split, _ = self.build()
        self.project.recalculate(self.daughter)
        bench, heap = self.split_entries(split)
        self.descents.add_exception(bench, definitions=[DefinitionContent(("seat",))])
        self.project.recalculate(self.daughter)
        loaded = self.round_trip()
        daughter, (sound, loaded_split, loaded_merger) = self.loaded(loaded)
        self.assertIs(sound.kind, ChangeKind.SOUND)
        assert isinstance(loaded_split, SemanticSplit) and isinstance(loaded_merger, SemanticMerger)
        self.assertEqual((loaded_split.id, loaded_split.entry_id, loaded_split.groups, loaded_split.name, loaded_split.description),
                         (split.id, self.banka.id, ((1,), (2,)), split.name, split.description))
        self.assertEqual((loaded_merger.first, loaded_merger.second, loaded_merger.enabled, loaded_merger.name, loaded_merger.description),
                         (0, 1, False, "Mine", "mine too"))
        self.assertEqual(sorted(loaded_merger.scope.entry_ids), [self.sita.id])
        # The split Entries keep their IDs and what made them, so nothing changes after loading.
        loaded_bench = daughter.lexicon.get(bench.id)
        assert loaded_bench is not None
        self.assertEqual((loaded_bench.made_by, [d.glosses for d in loaded_bench.definitions]), (bench.made_by, [("seat",)]))
        self.assertEqual(daughter.lexicon.get(heap.id).made_by, heap.made_by)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertFalse(loaded.descents.is_out_of_date(daughter))
        self.assertTrue(loaded.recalculate(daughter).is_empty)

    def test_a_merger_that_joins_nothing_is_corrupt(self):
        self.build()
        self.project.save(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.save_with_record(2, merger_second=0))

    def test_a_split_that_does_not_fit_is_corrupt(self):
        self.build()
        self.project.save(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.save_with_record(1, split_entry_id=999999))
        contents = FileContents.read(self.file)
        record = sorted(contents.records(ChunkType.LANGUAGE_CHANGES), key=lambda r: r.position)[1]
        record.split_groups[1].positions[:] = [1]
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        with self.assertRaises(CorruptFileError):
            Project.load(bad)

    def test_other_entries_are_not_made_by_a_change(self):
        self.project.save(self.file)
        for record in FileContents.read(self.file).records(ChunkType.ENTRIES):
            self.assertEqual((record.made_by_change_id, record.made_part), (0, 0))

if __name__ == "__main__":
    unittest.main()
