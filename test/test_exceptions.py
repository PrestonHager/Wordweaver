# test/test_exceptions.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import DefinitionContent, EntryContent, EntryException
from lexicon import ConceptReference, ConceptSource, Entry, Form
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents, pb

class ExceptionTestCase(unittest.TestCase):
    """A Proto-Language with two Entries, a daughter with one Sound Change, Recalculated once."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "g", "d", "s", "a", "i", "u"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.fish = self.proto.lexicon.add("pisu", ["fish"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "t > d / V_V")
        self.project.recalculate(self.daughter)

    def tearDown(self):
        self.temp_dir.cleanup()

    def inherited(self, earlier: Entry, language=None) -> Entry:
        # The daughter's Entry that came from `earlier`.
        language = language or self.daughter
        return next(e for e in language.lexicon if any(etymon.earlier_entry_id == earlier.id for etymon in e.etymons))

    def edit(self, entry: Entry, form: str | None=None, glosses: list[str] | None=None) -> EntryException | None:
        # Edit an inherited Entry by hand, the way the Entry editor does, and keep the edit.
        before = EntryContent.of(entry)
        self.daughter.lexicon.edit(entry, form=Form.parse(form, self.daughter.inventory.symbols) if form is not None else None, glosses=glosses)
        return self.descents.keep_edits(entry, before)

    def forms(self) -> list[str]:
        return [str(entry.form) for entry in self.daughter.lexicon]

class TestExceptions(ExceptionTestCase):
    def test_editing_the_form_makes_an_exception(self):
        dog = self.inherited(self.dog)
        self.assertEqual(str(dog.form), "kada")
        exception = self.edit(dog, form="gada")
        assert exception is not None
        self.assertEqual((exception.entry_id, exception.descent_id, str(exception.form), exception.definitions), (dog.id, self.link.id, "gada", None))
        self.assertIs(self.descents.exception_of(dog), exception)
        self.assertIs(self.descents.entry_of(exception), dog)
        self.assertEqual(self.descents.exceptions(self.link), [exception])
        self.assertEqual(self.descents.exceptions_into(self.daughter), [exception])
        # The other Entry has none.
        self.assertIsNone(self.descents.exception_of(self.inherited(self.fish)))

    def test_an_exception_survives_recalculation_after_a_parent_edit(self):
        dog = self.inherited(self.dog)
        self.edit(dog, form="gada")
        # Change the parent Entry's Form and Glosses, then Recalculate.
        self.proto.lexicon.edit(self.dog, form="kati", glosses=["hound"])
        report = self.project.recalculate(self.daughter)
        # The hand-edited Form stays, but the Definitions it didn't touch still follow the parent.
        self.assertEqual(str(dog.form), "gada")
        self.assertEqual(dog.glosses, ("hound",))
        self.assertEqual(report.changed, (dog,))
        # Recalculating again changes nothing.
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

    def test_editing_the_definitions_makes_an_exception(self):
        dog = self.inherited(self.dog)
        exception = self.edit(dog, glosses=["wolf"])
        assert exception is not None
        self.assertIsNone(exception.form)
        self.assertEqual(exception.definitions, (DefinitionContent(("wolf",)),))
        definition_id = dog.definitions[0].id
        # The parent's Form change still comes down through the Changes, but the Glosses are kept.
        self.proto.lexicon.edit(self.dog, form="kata", glosses=["hound"])
        self.proto.lexicon.edit(self.dog, form="pata")
        self.project.recalculate(self.daughter)
        self.assertEqual((str(dog.form), dog.glosses), ("pada", ("wolf",)))
        # Definitions keep their IDs, so saving only patches what changed.
        self.assertEqual(dog.definitions[0].id, definition_id)

    def test_exceptions_are_put_on_after_the_changes(self):
        dog = self.inherited(self.dog)
        self.edit(dog, form="kata")
        # A Change added later doesn't touch the kept Form, since the Exception is at the end of the link.
        self.descents.add_sound_change(self.link, "a > i")
        self.project.recalculate(self.daughter)
        self.assertEqual(str(dog.form), "kata")
        self.assertEqual(str(self.inherited(self.fish).form), "pisu")
        # Without the Exception it would have come out as kidi.
        computed = self.descents.computed(dog)
        assert computed is not None
        self.assertEqual(str(computed.form), "kidi")
        self.assertEqual(computed.definitions, (DefinitionContent(("dog",)),))

    def test_editing_both_and_again_keeps_the_same_exception(self):
        dog = self.inherited(self.dog)
        first = self.edit(dog, form="gada")
        second = self.edit(dog, glosses=["wolf"])
        assert first is not None and second is not None
        self.assertEqual(second.id, first.id)
        self.assertEqual((str(second.form), second.definitions), ("gada", (DefinitionContent(("wolf",)),)))
        self.assertEqual(self.descents.exceptions(self.link), [second])
        # Another Entry's Exception gets its own ID.
        other = self.edit(self.inherited(self.fish), form="pis")
        assert other is not None
        self.assertNotEqual(other.id, first.id)

    def test_editing_back_to_the_computed_entry_drops_the_exception(self):
        dog = self.inherited(self.dog)
        self.edit(dog, form="gada", glosses=["wolf"])
        exception = self.edit(dog, form="kada")
        assert exception is not None
        self.assertIsNone(exception.form)
        self.assertIsNone(self.edit(dog, glosses=["dog"]))
        self.assertEqual(self.descents.exceptions(self.link), [])

    def test_a_stale_part_that_was_not_edited_is_not_kept(self):
        dog = self.inherited(self.dog)
        # The parent changes, but the daughter isn't Recalculated, so the daughter's Form is out of date.
        self.proto.lexicon.edit(self.dog, form="pata")
        exception = self.edit(dog, glosses=["wolf"])
        assert exception is not None
        self.assertIsNone(exception.form)
        self.project.recalculate(self.daughter)
        self.assertEqual((str(dog.form), dog.glosses), ("pada", ("wolf",)))

    def test_removing_an_exception_brings_back_the_computed_entry_on_the_next_recalculation(self):
        dog = self.inherited(self.dog)
        exception = self.edit(dog, form="gada", glosses=["wolf"])
        assert exception is not None
        self.descents.remove_exception(exception)
        self.assertIsNone(self.descents.exception_of(dog))
        # Nothing changes in the daughter until it's Recalculated.
        self.assertEqual(str(dog.form), "gada")
        report = self.project.recalculate(self.daughter)
        self.assertEqual((str(dog.form), dog.glosses), ("kada", ("dog",)))
        self.assertEqual(report.changed, (dog,))
        with self.assertRaises(ValueError):
            self.descents.remove_exception(exception)

    def test_add_exception(self):
        dog = self.inherited(self.dog)
        exception = self.descents.add_exception(dog, form=Form.parse("gata", self.daughter.inventory.symbols))
        # It only says what to keep. The Entry changes when it's Recalculated.
        self.assertEqual(str(dog.form), "kada")
        both = self.descents.add_exception(dog, definitions=[DefinitionContent(("wolf",), ("animal",), "a wild dog")])
        self.assertEqual(both.id, exception.id)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(dog.form), "gata")
        self.assertEqual([(d.glosses, d.terms, d.description) for d in dog.definitions], [(("wolf",), ("animal",), "a wild dog")])
        with self.assertRaises(ValueError):
            self.descents.add_exception(dog)
        with self.assertRaises(ValueError):
            self.descents.add_exception(dog, definitions=[])

    def test_more_definitions_than_the_parent(self):
        dog = self.inherited(self.dog)
        before = EntryContent.of(dog)
        self.daughter.lexicon.add_definition(dog, ["hunting partner"])
        self.descents.keep_edits(dog, before)
        self.project.recalculate(self.daughter)
        self.assertEqual([d.glosses for d in dog.definitions], [("dog",), ("hunting partner",)])

    def test_only_inherited_entries_have_exceptions(self):
        coinage = self.daughter.lexicon.add("sasa", ["sand"])
        before = EntryContent.of(coinage)
        self.daughter.lexicon.edit(coinage, form="susu")
        self.assertIsNone(self.descents.keep_edits(coinage, before))
        self.assertIsNone(self.descents.exception_of(coinage))
        self.assertIsNone(self.descents.computed(coinage))
        with self.assertRaises(ValueError):
            self.descents.add_exception(coinage, form=Form(["s"]))
        # Nor the parent's own Entries.
        with self.assertRaises(ValueError):
            self.descents.add_exception(self.dog, form=Form(["s"]))

    def test_an_exception_goes_with_its_entry(self):
        dog = self.inherited(self.dog)
        exception = self.edit(dog, form="gada")
        assert exception is not None
        # When the parent Entry is removed, Recalculation removes the inherited Entry and its Exception.
        self.proto.lexicon.remove(self.dog)
        self.assertIsNone(self.descents.computed(dog))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.removed, (dog,))
        self.assertEqual(self.descents.exceptions(self.link), [])
        with self.assertRaises(ValueError):
            self.descents.entry_of(exception)

    def test_removing_the_entry_by_hand_drops_its_exception(self):
        fish = self.inherited(self.fish)
        self.edit(fish, form="pis")
        self.daughter.lexicon.remove(fish)
        self.assertEqual(self.descents.exceptions(self.link), [])
        # Recalculation brings the Entry back as computed, with a new ID.
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.fish).form), "pisu")

    def test_removing_the_parent_language_keeps_the_hand_edit(self):
        dog = self.inherited(self.dog)
        self.edit(dog, form="gada")
        self.project.remove_language(self.proto)
        self.assertEqual(str(dog.form), "gada")
        self.assertIsNone(self.descents.exception_of(dog))

    def test_exceptions_on_one_link_of_two(self):
        other = self.project.add_language("Substrate")
        other.inventory.set_symbols(["m", "a"])
        other.lexicon.add("ma", ["mother"])
        second = self.descents.link(other, self.daughter)
        self.project.recalculate(self.daughter)
        mother = next(e for e in self.daughter.lexicon if e.glosses == ("mother",))
        exception = self.edit(mother, form="mama")
        assert exception is not None
        self.assertEqual(exception.descent_id, second.id)
        self.assertEqual(self.descents.exceptions(second), [exception])
        self.assertEqual(self.descents.exceptions(self.link), [])
        self.assertEqual(self.descents.exceptions_into(self.daughter), [exception])
        self.project.recalculate(self.daughter)
        self.assertEqual(str(mother.form), "mama")

class TestSavingExceptions(ExceptionTestCase):
    reference = ConceptReference(ConceptSource.OPEN_ENGLISH_WORDNET, "oewn-02084071-n")

    def build(self) -> list[EntryException]:
        dog, fish = self.inherited(self.dog), self.inherited(self.fish)
        exceptions = [self.descents.add_exception(dog, form=Form.parse("gada", self.daughter.inventory.symbols),
                                                  definitions=[DefinitionContent(("wolf", "hound"), ("animal",), "a wild dog", self.reference),
                                                               DefinitionContent(("friend",))]),
                      # A kept Form can be empty, like an unfinished Entry's.
                      self.descents.add_exception(fish, form=Form([]))]
        self.project.recalculate(self.daughter)
        return exceptions

    def loaded(self, project: Project) -> tuple[Project, list[EntryException]]:
        daughter = next(language for language in project.languages if language.name == "Test")
        return project, project.descents.exceptions_into(daughter)

    def test_round_trip(self):
        exceptions = self.build()
        self.project.save(self.file)
        loaded, loaded_exceptions = self.loaded(Project.load(self.file))
        self.assertEqual(loaded_exceptions, exceptions)
        # They're on the loaded Entries, and Recalculating the loaded Project changes nothing.
        daughter = loaded.languages[1]
        self.assertEqual([str(loaded.descents.entry_of(e).form) for e in loaded_exceptions], ["gada", ""])
        self.assertTrue(loaded.recalculate(daughter).is_empty)
        # New IDs don't collide with the loaded ones.
        entry = loaded.descents.entry_of(loaded_exceptions[0])
        loaded.descents.remove_exception(loaded_exceptions[0])
        self.assertNotIn(loaded.descents.add_exception(entry, form=Form(["a"])).id, [e.id for e in exceptions])

    def test_saves_go_through_patches(self):
        exceptions = self.build()
        self.project.save(self.file)
        size = path.getsize(self.file)
        dog = self.descents.entry_of(exceptions[0])
        self.edit(dog, form="gadi")
        self.project.save(self.file)
        self.assertGreater(path.getsize(self.file), size)
        self.assertLess(path.getsize(self.file) - size, 200)
        _, loaded = self.loaded(Project.load(self.file))
        self.assertEqual([(e.id, str(e.form)) for e in loaded], [(exceptions[0].id, "gadi"), (exceptions[1].id, "")])
        self.descents.remove_exception(exceptions[1])
        self.project.save(self.file)
        _, loaded = self.loaded(Project.load(self.file))
        self.assertEqual([e.id for e in loaded], [exceptions[0].id])
        self.assertFalse(self.project.is_dirty)

    def test_files_without_exceptions_load_with_none(self):
        self.project.save(self.file)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.EXCEPTIONS), [])
        self.assertEqual(self.loaded(Project.load(self.file))[1], [])

    def test_exceptions_for_removed_entries_are_not_saved(self):
        self.build()
        self.daughter.lexicon.remove(self.inherited(self.fish))
        self.project.save(self.file)
        self.assertEqual(len(FileContents.read(self.file).records(ChunkType.EXCEPTIONS)), 1)

    def save_with_record(self, index: int=0, **fields) -> str:
        # Take the saved Exceptions, and change one record by hand.
        contents = FileContents.read(self.file)
        record = contents.records(ChunkType.EXCEPTIONS)[index]
        for key, value in fields.items():
            if isinstance(value, list):
                del getattr(record, key)[:]
                getattr(record, key).extend(value)
            else:
                setattr(record, key, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_corrupt_exceptions(self):
        exceptions = self.build()
        coinage = self.daughter.lexicon.add("sasa", ["sand"])
        self.project.save(self.file)
        cases = [
            {"descent_id": 123_456},
            {"entry_id": 123_456},
            {"entry_id": coinage.id},
            {"entry_id": self.dog.id},
            {"entry_id": exceptions[1].entry_id, "index": 0},
            {"definitions": [pb.ExceptionDefinition(glosses=[0])]},
            {"definitions": [pb.ExceptionDefinition(glosses=[1], concept_source=pb.CONCEPT_SOURCE_OPEN_ENGLISH_WORDNET)]},
        ]
        for fields in cases:
            with self.subTest(fields=fields):
                fields = dict(fields)
                index = fields.pop("index", 0)
                # One case points the first Exception at the second one's Entry, so there are two for it.
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with_record(index, **fields))

    def test_an_exception_that_keeps_nothing_we_know_is_skipped(self):
        self.build()
        self.project.save(self.file)
        _, loaded = self.loaded(Project.load(self.save_with_record(1, keeps_form=False)))
        self.assertEqual(len(loaded), 1)

if __name__ == "__main__":
    unittest.main()
