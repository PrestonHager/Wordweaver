# test/test_descent.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import ConceptReference, ConceptSource, EtymonKind, Form
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents, pb

class TestDescent(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["k", "t", "a", "i"])
        self.proto.inventory.set_frequency("a", 3.0)
        self.lexicon = self.proto.lexicon
        self.dog = self.lexicon.add(Form.parse("kata"), ["dog"], ["animal"], "a four-legged friend")
        self.lexicon.add_definition(self.dog, ["hound"])
        self.lexicon.set_concept_reference(self.dog, self.dog.definitions[0], ConceptReference(ConceptSource.CONCEPTICON, "2009"))
        self.water = self.lexicon.add(Form.parse("ti"), ["water"])

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_add_daughter_links_it_and_copies_the_inventory(self):
        daughter = self.project.add_daughter(self.proto, "Test", LanguageKind.DIALECT)
        self.assertIn(daughter, self.project.languages)
        self.assertEqual(daughter.kind, LanguageKind.DIALECT)
        self.assertEqual(self.project.descents.parents(daughter), [self.proto])
        self.assertEqual(self.project.descents.daughters(self.proto), [daughter])
        self.assertEqual(daughter.inventory.symbols, self.proto.inventory.symbols)
        self.assertEqual(daughter.inventory.frequency("a"), 3.0)
        # The Lexicon stays empty until you Recalculate.
        self.assertEqual(len(daughter.lexicon), 0)

    def test_a_language_can_have_several_parents_and_daughters(self):
        other = self.project.add_language("Substrate")
        creole = self.project.add_daughter(self.proto, "Creole", LanguageKind.CREOLE)
        self.project.descents.link(other, creole)
        second = self.project.add_daughter(self.proto, "Second")
        self.assertEqual(self.project.descents.parents(creole), [self.proto, other])
        self.assertEqual(self.project.descents.daughters(self.proto), [creole, second])
        self.assertEqual(self.project.descents.possible_parents(creole), [second])

    def test_bad_links_are_refused(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        granddaughter = self.project.add_daughter(daughter, "Later")
        outside = Project("Other").add_language("Elsewhere")
        for parent, child in ((self.proto, self.proto), (self.proto, daughter), (granddaughter, self.proto), (daughter, granddaughter), (outside, daughter)):
            with self.subTest(parent=parent.name, daughter=child.name):
                self.assertFalse(self.project.descents.can_link(parent, child))
                with self.assertRaises(ValueError):
                    self.project.descents.link(parent, child)
        self.assertEqual(len(self.project.descents), 2)
        self.assertEqual(self.project.descents.ancestors(granddaughter), [daughter, self.proto])
        with self.assertRaises(ValueError):
            self.project.add_daughter(outside, "Nope")

    def test_recalculating_inherits_every_entry(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        report = self.project.recalculate(daughter)
        entries = list(daughter.lexicon)
        self.assertEqual(report.added, tuple(entries))
        self.assertEqual((report.changed, report.removed), ((), ()))
        self.assertEqual([str(e.form) for e in entries], ["kata", "ti"])
        dog = entries[0]
        self.assertNotEqual(dog.id, self.dog.id)
        self.assertEqual([d.glosses for d in dog.definitions], [("dog",), ("hound",)])
        self.assertEqual(dog.definitions[0].terms, ("animal",))
        self.assertEqual(dog.definitions[0].description, "a four-legged friend")
        self.assertEqual(dog.definitions[0].concept_reference, ConceptReference(ConceptSource.CONCEPTICON, "2009"))
        # The Definitions are the daughter's own, with their own IDs.
        self.assertTrue({d.id for d in dog.definitions}.isdisjoint(d.id for d in self.dog.definitions))
        # Each one has an inherited Etymon pointing back at its parent Entry.
        self.assertFalse(dog.is_coinage)
        self.assertTrue(dog.is_inherited)
        [etymon] = dog.etymons
        self.assertEqual(etymon.kind, EtymonKind.INHERITED)
        self.assertEqual(etymon.earlier_entry_id, self.dog.id)
        self.assertEqual(etymon.descent_id, self.project.descents.links_into(daughter)[0].id)
        self.assertEqual(self.project.descents.earlier_entry(etymon), (self.proto, self.dog))
        # The parent is left as it was.
        self.assertTrue(self.dog.is_coinage)

    def test_recalculating_twice_keeps_the_ids(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        before = [(e.id, [d.id for d in e.definitions], [t.id for t in e.etymons]) for e in daughter.lexicon]
        report = self.project.recalculate(daughter)
        self.assertTrue(report.is_empty)
        after = [(e.id, [d.id for d in e.definitions], [t.id for t in e.etymons]) for e in daughter.lexicon]
        self.assertEqual(after, before)

    def test_recalculating_follows_parent_edits(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        dog, water = list(daughter.lexicon)
        definition_ids = [d.id for d in dog.definitions]
        # Edits to the parent don't reach the daughter until it's Recalculated (ADR 0001).
        self.lexicon.edit(self.dog, form="kita")
        self.lexicon.remove_definition(self.dog, self.dog.definitions[1])
        self.lexicon.remove(self.water)
        fish = self.lexicon.add("ika", ["fish"])
        self.assertEqual(str(dog.form), "kata")
        report = self.project.recalculate(daughter)
        self.assertEqual(report.changed, (dog,))
        self.assertEqual(report.removed, (water,))
        [new] = report.added
        self.assertEqual(new.etymons[0].earlier_entry_id, fish.id)
        self.assertEqual(str(dog.form), "kita")
        self.assertEqual([d.id for d in dog.definitions], definition_ids[:1])
        self.assertEqual(list(daughter.lexicon), [dog, new])

    def test_hand_edits_to_inherited_entries_are_overwritten(self):
        # Until Exceptions come, an inherited Entry is rebuilt from its parent each time.
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        dog = list(daughter.lexicon)[0]
        daughter.lexicon.edit(dog, form="tata")
        daughter.lexicon.add_definition(dog, ["puppy"])
        report = self.project.recalculate(daughter)
        self.assertEqual(report.changed, (dog,))
        self.assertEqual(str(dog.form), "kata")
        self.assertEqual(len(dog.definitions), 2)

    def test_coinages_in_the_daughter_are_left_alone(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        coinage = daughter.lexicon.add("tak", ["stone"])
        self.project.recalculate(daughter)
        self.assertIn(coinage, daughter.lexicon)
        self.assertTrue(coinage.is_coinage)
        self.assertEqual(len(daughter.lexicon), 3)

    def test_removed_inherited_entries_come_back(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        daughter.lexicon.remove(list(daughter.lexicon)[0])
        report = self.project.recalculate(daughter)
        self.assertEqual([str(e.form) for e in report.added], ["kata"])

    def test_two_parents_each_give_their_entries(self):
        other = self.project.add_language("Substrate")
        stone = other.lexicon.add("tak", ["stone"])
        daughter = self.project.add_daughter(self.proto, "Creole")
        self.project.descents.link(other, daughter)
        self.project.recalculate(daughter)
        self.assertEqual([str(e.form) for e in daughter.lexicon], ["kata", "ti", "tak"])
        third = list(daughter.lexicon)[2]
        self.assertEqual(self.project.descents.earlier_entry(third.etymons[0]), (other, stone))

    def test_granddaughters_inherit_from_their_parent_as_it_is(self):
        # Recalculating doesn't reach up the family, so a granddaughter only sees what its parent has now.
        daughter = self.project.add_daughter(self.proto, "Test")
        granddaughter = self.project.add_daughter(daughter, "Later")
        self.assertTrue(self.project.recalculate(granddaughter).is_empty)
        self.project.recalculate(daughter)
        self.project.recalculate(granddaughter)
        dog = list(granddaughter.lexicon)[0]
        self.assertEqual(self.project.descents.earlier_entry(dog.etymons[0]), (daughter, list(daughter.lexicon)[0]))

    def test_removing_a_parent_makes_inherited_entries_ordinary(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        self.project.remove_language(self.proto)
        self.assertEqual(len(self.project.descents), 0)
        self.assertEqual(len(daughter.lexicon), 2)
        # They keep their inherited Etymons, detached from the link, the same as detaching the daughter (see test_detach).
        self.assertFalse(any(e.is_inherited for e in daughter.lexicon))
        self.assertTrue(all(etymon.is_detached for e in daughter.lexicon for etymon in e.etymons))
        # Removing a daughter just drops its link.
        later = self.project.add_daughter(daughter, "Later")
        self.project.remove_language(later)
        self.assertEqual(len(self.project.descents), 0)
        with self.assertRaises(ValueError):
            self.project.recalculate(later)

    def test_round_trip(self):
        other = self.project.add_language("Substrate")
        other.lexicon.add("tak", ["stone"])
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.descents.link(other, daughter)
        self.project.recalculate(daughter)
        daughter.lexicon.add("ka", ["bird"])
        loaded = self.round_trip()
        proto, loaded_other, loaded_daughter = loaded.languages
        self.assertEqual([d.id for d in loaded.descents], [d.id for d in self.project.descents])
        self.assertEqual(loaded.descents.parents(loaded_daughter), [proto, loaded_other])
        # The computed Entries are saved, so they're there without Recalculating (ADR 0003).
        self.assertEqual([(e.id, str(e.form), e.etymons) for e in loaded_daughter.lexicon],
                         [(e.id, str(e.form), e.etymons) for e in daughter.lexicon])
        dog = list(loaded_daughter.lexicon)[0]
        self.assertEqual(loaded.descents.earlier_entry(dog.etymons[0]), (proto, proto.lexicon.get(self.dog.id)))
        # And Recalculating the loaded Project changes nothing.
        self.assertTrue(loaded.recalculate(loaded_daughter).is_empty)
        self.assertFalse(loaded.is_dirty)

    def test_saves_go_through_patches(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.save(self.file)
        self.project.recalculate(daughter)
        self.project.save(self.file)
        self.lexicon.edit(self.dog, form="kita")
        self.project.recalculate(daughter)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual([str(e.form) for e in loaded.languages[1].lexicon], ["kita", "ti"])
        self.assertEqual(len(FileContents.read(self.file).records(ChunkType.ETYMONS)), 2)

    def test_orphaned_etymon_is_saved_and_removed_on_recalculation(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        self.lexicon.remove(self.water)
        loaded = self.round_trip()
        loaded_daughter = loaded.languages[1]
        water = list(loaded_daughter.lexicon)[1]
        self.assertIsNone(loaded.descents.earlier_entry(water.etymons[0]))
        self.assertEqual(loaded.recalculate(loaded_daughter).removed, (water,))

    def test_files_from_before_descent_load_without_links(self):
        # Older files don't have the tables at all, so every Entry loads as a Coinage.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        self.assertEqual(contents.records(ChunkType.DESCENTS), [])
        loaded = Project.load(self.file)
        self.assertEqual(len(loaded.descents), 0)
        self.assertTrue(all(e.is_coinage for e in loaded.languages[0].lexicon))

    def save_family(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.project.recalculate(daughter)
        self.project.save(self.file)

    def save_with_record(self, table: ChunkType, **fields) -> str:
        # Take the saved family, and change its first Descent or Etymon record by hand.
        contents = FileContents.read(self.file)
        record = contents.records(table)[0]
        for key, value in fields.items():
            setattr(record, key, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_bad_descent_is_corrupt(self):
        self.save_family()
        for fields in ({"parent_language_id": 123_456}, {"daughter_language_id": self.proto.id}):
            with self.subTest(fields=fields):
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with_record(ChunkType.DESCENTS, **fields))

    def test_loop_is_corrupt(self):
        self.save_family()
        contents = FileContents.read(self.file)
        daughter = contents.records(ChunkType.DESCENTS)[0].daughter_language_id
        contents.add_record(ChunkType.DESCENTS, pb.Descent(id=999_999, parent_language_id=daughter, daughter_language_id=self.proto.id))
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_bad_etymon_is_corrupt(self):
        self.save_family()
        # A missing Entry, an inherited Etymon with no link or a missing one, and a Borrowing that names a link.
        for fields in ({"entry_id": 123_456}, {"descent_id": 0}, {"descent_id": 123_456}, {"kind": pb.ETYMON_KIND_LOANWORD}):
            with self.subTest(fields=fields):
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with_record(ChunkType.ETYMONS, **fields))

    def test_etymon_pointing_into_the_wrong_language_is_corrupt(self):
        self.save_family()
        contents = FileContents.read(self.file)
        records = contents.records(ChunkType.ETYMONS)
        # Make the first inherited Entry come from the second inherited Entry, which is in the daughter.
        records[0].earlier_entry_id = records[1].entry_id
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_unknown_etymon_kind_is_dropped(self):
        self.save_family()
        loaded = Project.load(self.save_with_record(ChunkType.ETYMONS, kind=42))
        self.assertTrue(list(loaded.languages[1].lexicon)[0].is_coinage)

if __name__ == "__main__":
    unittest.main()
