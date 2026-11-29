# test/test_semantic_changes.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import DefinitionContent, EntryContent
from descent_fingerprint import VERSION
from language_change import ChangeKind, Draft, Scope
from lexicon import ConceptReference, ConceptSource, Entry
from semantic_change import SemanticChange, SemanticKind
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

HOUND = ConceptReference(ConceptSource.OPEN_ENGLISH_WORDNET, "oewn-02087122-n")
DOG = ConceptReference(ConceptSource.OPEN_ENGLISH_WORDNET, "oewn-02084071-n")

class SemanticTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["k", "a", "t", "p", "s", "i", "u", "n"])
        lexicon = self.proto.lexicon
        self.old = self.project.tags.add("old")
        # A small fixed Language: a hound, a fool, a blessed one, a foot, a crown, and some food, with a second meaning on the foot.
        self.kata = lexicon.add("kata", ["hound"])
        lexicon.set_concept_reference(self.kata, self.kata.definitions[0], HOUND)
        self.sinu = lexicon.add("sinu", ["foolish"])
        self.pasi = lexicon.add("pasi", ["blessed"])
        self.puta = lexicon.add("puta", ["foot"])
        lexicon.add_definition(self.puta, ["step"])
        self.kunu = lexicon.add("kunu", ["crown"])
        self.tapa = lexicon.add("tapa", ["food"])
        lexicon.tag(self.tapa, self.old)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.project.recalculate(self.daughter)

    def tearDown(self):
        self.temp_dir.cleanup()

    def inherited(self, earlier: Entry) -> Entry:
        # The daughter's Entry inherited from a parent Entry.
        return next(e for e in self.daughter.lexicon if any(etymon.earlier_entry_id == earlier.id for etymon in e.etymons))

    def glosses(self, earlier: Entry) -> list[tuple[str, ...]]:
        return [d.glosses for d in self.inherited(earlier).definitions]

    def semantic(self, kind: SemanticKind, glosses: list[str], entry: Entry | None=None, **kwargs) -> SemanticChange:
        change = self.descents.add_semantic_change(self.link, kind, glosses, **kwargs)
        if entry is not None:
            self.descents.set_scope(change, Scope.sporadic([entry]))
        return change

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def loaded_changes(self, project: Project) -> list:
        daughter = next(language for language in project.languages if language.name == "Test")
        return project.descents.changes(project.descents.links_into(daughter)[0])

class TestEachKind(SemanticTestCase):
    def test_each_of_the_six_kinds_gives_its_entries_the_new_definition(self):
        cases = [(SemanticKind.BROADENING, self.kata, ["dog"]), (SemanticKind.NARROWING, self.tapa, ["meat"]),
                 (SemanticKind.AMELIORATION, self.sinu, ["nice"]), (SemanticKind.PEJORATION, self.pasi, ["silly"]),
                 (SemanticKind.METAPHOR, self.puta, ["foot", "foot of a hill"]), (SemanticKind.METONYMY, self.kunu, ["the monarch"])]
        changes = [self.semantic(kind, glosses, entry) for kind, entry, glosses in cases]
        report = self.project.recalculate(self.daughter)
        for (kind, entry, glosses), change in zip(cases, changes):
            with self.subTest(kind=kind.title):
                self.assertIs(change.kind, ChangeKind.SEMANTIC)
                self.assertIs(change.semantic_kind, kind)
                # It's named for its kind, with the kind's plain description, so the list teaches the term.
                self.assertEqual((change.name, change.description), (kind.title, kind.description))
                self.assertTrue(change.description)
                self.assertEqual(self.glosses(entry)[0], tuple(glosses))
                # The Form doesn't change, only the meaning.
                self.assertEqual(self.inherited(entry).form, entry.form)
                self.assertIn(self.inherited(entry), report.changed)
        # The parent keeps its meanings.
        self.assertEqual(self.kata.glosses, ("hound",))
        self.assertEqual(changes[4].notation, "Definition 1 → 'foot; foot of a hill'")
        # The foot's second Definition stays.
        self.assertEqual(self.glosses(self.puta), [("foot", "foot of a hill"), ("step",)])

    def test_the_whole_definition_is_the_users_words(self):
        self.proto.lexicon.edit_definition(self.kata, self.kata.definitions[0], terms=["canid"], description="a hunting dog")
        self.semantic(SemanticKind.BROADENING, [" dog ", "", "canine"], self.kata, terms=["animate ", " "], description=" any dog ")
        self.project.recalculate(self.daughter)
        [definition] = self.inherited(self.kata).definitions
        self.assertEqual((definition.glosses, definition.terms, definition.description), (("dog", "canine"), ("animate",), "any dog"))

    def test_definitions_keep_their_ids(self):
        entry = self.inherited(self.puta)
        ids = [d.id for d in entry.definitions]
        self.semantic(SemanticKind.METAPHOR, ["hill foot"], self.puta, position=1)
        self.project.recalculate(self.daughter)
        self.assertEqual([d.id for d in entry.definitions], ids)
        self.assertEqual(self.glosses(self.puta), [("foot",), ("hill foot",)])
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

    def test_an_entry_without_that_definition_is_skipped_and_reported(self):
        self.semantic(SemanticKind.METAPHOR, ["hill foot"], position=1)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.puta), [("foot",), ("hill foot",)])
        self.assertEqual(self.glosses(self.kata), [("hound",)])
        skipped = {problem.entry for problem in report.problems}
        self.assertEqual(skipped, {self.kata, self.sinu, self.pasi, self.kunu, self.tapa})
        self.assertIn("no Definition 2", report.problems[0].message)

    def test_later_changes_run_on_what_earlier_ones_made(self):
        self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        second = self.semantic(SemanticKind.PEJORATION, ["cur"], self.kata)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.kata), [("cur",)])
        second.enabled = False
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.kata), [("dog",)])
        self.descents.remove_change(second)
        self.descents.move_change(self.descents.add_semantic_change(self.link, SemanticKind.NARROWING, ["mastiff"]), 0)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.kata), [("dog",)])

    def test_sound_and_semantic_changes_mix_in_one_order(self):
        self.descents.add_sound_change(self.link, "k > t")
        self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        self.project.recalculate(self.daughter)
        entry = self.inherited(self.kata)
        self.assertEqual((str(entry.form), entry.glosses), ("tata", ("dog",)))

    def test_removing_the_change_brings_the_old_meaning_back(self):
        change = self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        self.project.recalculate(self.daughter)
        self.descents.remove_change(change)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.kata), [("hound",)])
        self.assertEqual(self.inherited(self.kata).definitions[0].concept_reference, HOUND)

    def test_bad_parameters_are_refused(self):
        with self.assertRaises(ValueError):
            self.descents.add_semantic_change(self.link, SemanticKind.BROADENING, [" ", ""])
        with self.assertRaises(ValueError):
            self.descents.add_semantic_change(self.link, SemanticKind.BROADENING, ["dog"], position=-1)
        with self.assertRaises(ValueError):
            self.descents.add_semantic_change(self.link, SemanticKind.BROADENING, ["dog"], keeps_concept_reference=True, concept_reference=DOG)
        with self.assertRaises(ValueError):
            self.descents.add_semantic_change(self.link, 3, ["dog"])  # pyright: ignore[reportArgumentType]  On purpose.
        self.assertEqual(self.descents.changes(self.link), [])

    def test_kinds_by_name(self):
        self.assertIs(SemanticKind.from_title(" metonymy "), SemanticKind.METONYMY)
        self.assertEqual([k.title for k in SemanticKind], ["Broadening", "Narrowing", "Amelioration", "Pejoration", "Metaphor", "Metonymy"])
        with self.assertRaises(ValueError):
            SemanticKind.from_title("Drift")

    def test_drafts_carry_definitions(self):
        draft = Draft.of(self.puta)
        self.assertEqual(draft, Draft(self.puta, self.puta.form))
        self.assertEqual(draft.definitions, (DefinitionContent(("foot",)), DefinitionContent(("step",))))
        self.assertEqual(draft.with_definitions([DefinitionContent(("leg",))]).definitions, (DefinitionContent(("leg",)),))

class TestEditing(SemanticTestCase):
    def test_set_semantic_changes_only_what_is_given(self):
        change = self.semantic(SemanticKind.BROADENING, ["dog"], self.kata, terms=["animate"])
        self.descents.set_semantic(change, glosses=["canine"])
        self.assertEqual((change.definition.glosses, change.definition.terms), (("canine",), ("animate",)))
        # A name and description that were the old kind's follow the new kind.
        self.descents.set_semantic(change, SemanticKind.NARROWING)
        self.assertEqual((change.name, change.description), ("Narrowing", SemanticKind.NARROWING.description))
        change.name = "My drift"
        self.descents.set_semantic(change, SemanticKind.PEJORATION)
        self.assertEqual((change.name, change.description), ("My drift", SemanticKind.PEJORATION.description))
        self.descents.set_semantic(change, position=0, concept_reference=DOG)
        self.assertEqual(change.definition.concept_reference, DOG)
        # Keeping the old Concept Reference takes the place of the new one.
        self.descents.set_semantic(change, keeps_concept_reference=True)
        self.assertEqual((change.keeps_concept_reference, change.definition.concept_reference), (True, None))
        with self.assertRaises(ValueError):
            self.descents.set_semantic(change, glosses=[])
        with self.assertRaises(ValueError):
            self.descents.set_semantic(change, concept_reference=DOG)
        self.assertEqual(change.definition.glosses, ("canine",))
        self.assertEqual(self.descents.changes(self.link), [change])

    def test_name_and_description_can_be_the_users_own(self):
        change = self.semantic(SemanticKind.METAPHOR, ["mouth of a river"], name="River mouth", about="")
        self.assertEqual((change.name, change.description), ("River mouth", ""))

class TestConceptReferences(SemanticTestCase):
    def test_cleared_by_default(self):
        self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        self.project.recalculate(self.daughter)
        self.assertIsNone(self.inherited(self.kata).definitions[0].concept_reference)

    def test_kept_when_the_change_says_so(self):
        self.semantic(SemanticKind.BROADENING, ["dog"], self.kata, keeps_concept_reference=True)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.inherited(self.kata).definitions[0].concept_reference, HOUND)

    def test_moved_to_a_new_one(self):
        self.semantic(SemanticKind.BROADENING, ["dog"], self.kata, concept_reference=DOG)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.inherited(self.kata).definitions[0].concept_reference, DOG)

class TestScopes(SemanticTestCase):
    def test_a_scope_by_tag_only_changes_entries_with_that_tag(self):
        change = self.descents.add_semantic_change(self.link, SemanticKind.NARROWING, ["meat"])
        self.descents.set_scope(change, Scope.regular(tags=[self.old]))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.tapa), [("meat",)])
        self.assertEqual([self.glosses(e)[0] for e in (self.kata, self.sinu, self.pasi, self.puta, self.kunu)],
                         [("hound",), ("foolish",), ("blessed",), ("foot",), ("crown",)])

    def test_a_regular_scope_changes_every_entry(self):
        self.descents.add_semantic_change(self.link, SemanticKind.BROADENING, ["thing"])
        self.project.recalculate(self.daughter)
        self.assertEqual({e.definitions[0].glosses for e in self.daughter.lexicon}, {("thing",)})

class TestStages(SemanticTestCase):
    def test_a_stage_before_shows_the_old_definition_and_one_after_the_new(self):
        self.semantic(SemanticKind.AMELIORATION, ["nice"], self.sinu)
        before = self.descents.add_stage(self.link, "Old Test", 0)
        after = self.descents.add_stage(self.link, "Middle Test", 1)
        def at(stage) -> tuple[str, ...]:
            draft = next(d for d in self.descents.stage_lexicon(stage) if d.earlier is self.sinu)
            return draft.definitions[0].glosses
        self.assertEqual(at(before), ("foolish",))
        self.assertEqual(at(after), ("nice",))
        inherited = self.inherited(self.sinu)
        computed = self.descents.computed(inherited, before)
        assert computed is not None
        self.assertEqual(computed.definitions[0].glosses, ("foolish",))

class TestExceptions(SemanticTestCase):
    def test_a_hand_edited_definition_is_kept_through_recalculation(self):
        self.semantic(SemanticKind.AMELIORATION, ["nice"], self.sinu)
        self.project.recalculate(self.daughter)
        entry = self.inherited(self.sinu)
        before = EntryContent.of(entry)
        self.daughter.lexicon.edit_definition(entry, entry.definitions[0], glosses=["pleasant"])
        exception = self.descents.keep_edits(entry, before)
        assert exception is not None
        self.assertEqual(exception.definitions, (DefinitionContent(("pleasant",)),))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.sinu), [("pleasant",)])
        # The Change can be edited and the hand edit still wins.
        change = self.descents.changes(self.link)[0]
        assert isinstance(change, SemanticChange)
        self.descents.set_semantic(change, glosses=["kind"])
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.sinu), [("pleasant",)])
        recalculated = self.descents.recalculated(entry)
        assert recalculated is not None
        self.assertEqual(recalculated.definitions[0].glosses, ("pleasant",))

    def test_editing_back_to_what_the_change_makes_drops_the_exception(self):
        self.semantic(SemanticKind.AMELIORATION, ["nice"], self.sinu)
        self.project.recalculate(self.daughter)
        entry = self.inherited(self.sinu)
        before = EntryContent.of(entry)
        self.daughter.lexicon.edit_definition(entry, entry.definitions[0], glosses=["pleasant"])
        self.descents.keep_edits(entry, before)
        before = EntryContent.of(entry)
        self.daughter.lexicon.edit_definition(entry, entry.definitions[0], glosses=["nice"])
        self.assertIsNone(self.descents.keep_edits(entry, before))
        self.assertIsNone(self.descents.exception_of(entry))

    def test_definitions_kept_at_a_stage_still_win_at_the_end(self):
        stage = self.descents.add_stage(self.link, "Old Test", 0)
        self.semantic(SemanticKind.AMELIORATION, ["nice"], self.sinu)
        entry = self.inherited(self.sinu)
        self.descents.add_exception(entry, definitions=[DefinitionContent(("daft",))], stage=stage)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.glosses(self.sinu), [("daft",)])

    def test_a_kept_form_still_gets_the_new_meaning(self):
        self.semantic(SemanticKind.AMELIORATION, ["nice"], self.sinu)
        entry = self.inherited(self.sinu)
        self.descents.add_exception(entry, form=self.proto.lexicon.get(self.kata.id).form)
        self.project.recalculate(self.daughter)
        self.assertEqual((str(entry.form), entry.glosses), ("kata", ("nice",)))

class TestReport(SemanticTestCase):
    def test_the_report_lists_the_changed_definitions(self):
        self.semantic(SemanticKind.PEJORATION, ["silly"], self.pasi)
        self.descents.add_sound_change(self.link, "k > t")
        report = self.project.recalculate(self.daughter)
        entry = self.inherited(self.pasi)
        self.assertEqual(report.definitions_changed, (entry,))
        self.assertEqual(report.old_definitions[entry.id], (DefinitionContent(("blessed",)),))
        self.assertFalse(report.is_empty)
        # Entries whose Form changed but not their meaning aren't in it.
        self.assertIn(self.inherited(self.kata), report.changed)
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

class TestPreviewAndTrace(SemanticTestCase):
    def test_preview_shows_the_definitions_it_would_change(self):
        change = self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        [row] = self.descents.preview_change(change)
        self.assertEqual((row.entry, row.form_changed, row.definitions_changed), (self.kata, False, True))
        self.assertEqual((row.before_definitions[0].glosses, row.after_definitions[0].glosses), (("hound",), ("dog",)))
        # A Change with another Definition can be previewed in its place, and a new one before it's added. Neither is saved.
        candidate = SemanticChange(change.id, SemanticKind.BROADENING, DefinitionContent(("canine",)), scope=change.scope)
        [row] = self.descents.preview_change(change, candidate=candidate)
        self.assertEqual(row.after_definitions[0].glosses, ("canine",))
        new = SemanticChange(0, SemanticKind.PEJORATION, DefinitionContent(("cur",)), scope=Scope.sporadic([self.kata]))
        [row] = self.descents.preview_new_change(self.link, new)
        self.assertEqual((row.before_definitions[0].glosses, row.after_definitions[0].glosses), (("dog",), ("cur",)))
        self.assertEqual(change.definition.glosses, ("dog",))
        self.assertEqual(self.descents.changes(self.link), [change])

    def test_trace_shows_the_meaning_after_each_change(self):
        self.descents.add_sound_change(self.link, "k > t")
        self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        trace = self.descents.trace(self.link, self.kata)
        sound, meaning = trace.steps
        self.assertTrue(sound.changed)
        self.assertFalse(sound.definitions_changed)
        self.assertTrue(meaning.changed)
        self.assertTrue(meaning.definitions_changed)
        self.assertEqual((meaning.before, meaning.after), (sound.after, sound.after))
        self.assertEqual(trace.start_definitions[0].glosses, ("hound",))
        self.assertEqual(trace.end_definitions[0].glosses, ("dog",))

class TestOutOfDate(SemanticTestCase):
    def test_adding_and_editing_a_semantic_change_puts_the_daughter_out_of_date(self):
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        change = self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        # Every parameter counts, even the ones the notation doesn't show.
        edits: list[dict] = [{"description": "any dog"}, {"terms": ["animate"]}, {"concept_reference": DOG}, {"keeps_concept_reference": True},
                             {"kind": SemanticKind.METAPHOR}, {"position": 1}]
        for edit in edits:
            with self.subTest(edit=edit):
                self.descents.set_semantic(change, **edit)
                self.assertTrue(self.descents.is_out_of_date(self.daughter))
                self.project.recalculate(self.daughter)
                self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_the_fingerprint_version_is_unchanged(self):
        # Links with only Sound Changes read the same as before, so they don't all go out of date.
        self.assertEqual(VERSION, "descent-fingerprint/3")

class TestDetach(SemanticTestCase):
    def test_detaching_keeps_the_new_meaning(self):
        self.semantic(SemanticKind.BROADENING, ["dog"], self.kata)
        self.project.recalculate(self.daughter)
        entry = self.inherited(self.kata)
        self.descents.detach(self.link)
        self.assertEqual(entry.glosses, ("dog",))

class TestSaving(SemanticTestCase):
    def build(self) -> SemanticChange:
        self.descents.add_sound_change(self.link, "k > t")
        change = self.semantic(SemanticKind.METAPHOR, ["hill foot"], self.puta, terms=["landform"], description="the bottom of a hill",
                               position=1, concept_reference=DOG)
        kept = self.semantic(SemanticKind.BROADENING, ["dog"], self.kata, keeps_concept_reference=True)
        kept.enabled = False
        kept.name = "Mine"
        self.descents.set_scope(kept, Scope.regular(tags=[self.old]))
        return change

    def save_with_record(self, index: int, **fields) -> str:
        contents = FileContents.read(self.file)
        record = sorted(contents.records(ChunkType.LANGUAGE_CHANGES), key=lambda r: r.position)[index]
        for key, value in fields.items():
            target = record
            *path_parts, last = key.split(".")
            for part in path_parts:
                target = getattr(target, part)
            if isinstance(value, list):
                del getattr(target, last)[:]
                getattr(target, last).extend(value)
            else:
                setattr(target, last, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_semantic_changes_round_trip(self):
        self.build()
        self.project.recalculate(self.daughter)
        loaded = self.round_trip()
        sound, change, kept = self.loaded_changes(loaded)
        self.assertIs(sound.kind, ChangeKind.SOUND)
        self.assertIsInstance(change, SemanticChange)
        self.assertEqual((change.semantic_kind, change.position, change.keeps_concept_reference, change.enabled),
                         (SemanticKind.METAPHOR, 1, False, True))
        self.assertEqual(change.definition, DefinitionContent(("hill foot",), ("landform",), "the bottom of a hill", DOG))
        self.assertEqual((change.name, change.description), ("Metaphor", SemanticKind.METAPHOR.description))
        self.assertEqual(sorted(change.scope.entry_ids), [self.puta.id])
        self.assertEqual((kept.semantic_kind, kept.keeps_concept_reference, kept.enabled, kept.name), (SemanticKind.BROADENING, True, False, "Mine"))
        self.assertEqual([t.name for t in kept.scope.tags], ["old"])
        daughter = next(language for language in loaded.languages if language.name == "Test")
        # What it read is the same, so the daughter is still up to date, and Recalculating changes nothing.
        self.assertFalse(loaded.descents.is_out_of_date(daughter))
        self.assertTrue(loaded.recalculate(daughter).is_empty)

    def test_a_semantic_kind_from_a_newer_version_is_dropped(self):
        self.build()
        self.descents.add_stage(self.link, "Late Test", 3)
        self.project.save(self.file)
        loaded = Project.load(self.save_with_record(1, semantic_kind=42))
        changes = self.loaded_changes(loaded)
        self.assertEqual([type(c).__name__ for c in changes], ["SoundChange", "SemanticChange"])
        daughter = next(language for language in loaded.languages if language.name == "Test")
        [stage] = loaded.descents.stages(loaded.descents.links_into(daughter)[0])
        self.assertEqual(stage.position, 2)

    def test_corrupt_semantic_changes(self):
        self.build()
        self.project.save(self.file)
        strings = FileContents.read(self.file).strings
        blank = strings.index("")
        for fields in ({"semantic_definition.glosses": []}, {"semantic_definition.glosses": [blank]},
                       {"keeps_concept_reference": True}, {"semantic_definition.concept_id": blank}):
            with self.subTest(fields=fields), self.assertRaises(CorruptFileError):
                Project.load(self.save_with_record(1, **fields))

    def test_patch_saves_keep_edits_to_the_change(self):
        change = self.build()
        self.project.save(self.file)
        self.descents.set_semantic(change, glosses=["hillside"])
        self.project.save(self.file)
        [_, loaded, _] = self.loaded_changes(Project.load(self.file))
        self.assertEqual(loaded.definition.glosses, ("hillside",))

    def test_old_files_have_no_semantic_changes(self):
        self.descents.add_sound_change(self.link, "k > t")
        self.project.save(self.file)
        record = FileContents.read(self.file).records(ChunkType.LANGUAGE_CHANGES)[0]
        self.assertEqual((record.semantic_kind, record.HasField("semantic_definition")), (0, False))
        [change] = self.loaded_changes(Project.load(self.file))
        self.assertIs(change.kind, ChangeKind.SOUND)

if __name__ == "__main__":
    unittest.main()
