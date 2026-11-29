# test/test_detach.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import DefinitionContent, EntryContent
from grammar import IrregularOrigin
from lexicon import Entry, EtymonKind, Form
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents
from test.test_inherited_paradigms import InheritedParadigmTestCase  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.

class DetachTestCase(unittest.TestCase):
    """A Proto-Language with two Entries, and a daughter with a Sound Change and a Stage, Recalculated once."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "g", "d", "s", "a", "i", "u", "m"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.fish = self.proto.lexicon.add("pisu", ["fish"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "t > d / V_V")
        self.descents.add_stage(self.link, "Middle Test", 0)
        self.project.recalculate(self.daughter)

    def tearDown(self):
        self.temp_dir.cleanup()

    def inherited(self, earlier: Entry, language=None) -> Entry:
        language = language or self.daughter
        return next(e for e in language.lexicon if any(etymon.earlier_entry_id == earlier.id for etymon in e.etymons))

    def edit(self, entry: Entry, form: str | None=None, glosses: list[str] | None=None):
        # Edit an inherited Entry by hand, the way the Entry editor does, and keep the edit.
        before = EntryContent.of(entry)
        self.daughter.lexicon.edit(entry, form=Form.parse(form, self.daughter.inventory.symbols) if form is not None else None, glosses=glosses)
        return self.descents.keep_edits(entry, before)

    def contents(self, language=None) -> list[tuple[str, tuple[str, ...]]]:
        return [(str(entry.form), entry.glosses) for entry in (language or self.daughter).lexicon]

class TestDetach(DetachTestCase):
    def test_detach_keeps_every_form_and_stops_parent_edits_flowing_down(self):
        before = self.contents()
        self.assertEqual(before, [("kada", ("dog",)), ("pisu", ("fish",))])
        report = self.descents.detach(self.link)
        # The link is gone, with its Change and Stage, and the daughter has no parents now.
        self.assertIsNone(self.descents.get(self.link.id))
        self.assertEqual(self.descents.parents(self.daughter), [])
        self.assertEqual((report.changes, report.stages), (1, 1))
        self.assertEqual(report.ordinary, tuple(self.daughter.lexicon))
        # Every Form is still there, and the Entries are ordinary now.
        self.assertEqual(self.contents(), before)
        self.assertFalse(any(entry.is_inherited for entry in self.daughter.lexicon))
        # Edits to the parent don't flow down any more, and Recalculating changes nothing.
        self.proto.lexicon.edit(self.dog, form="kati", glosses=["hound"])
        self.proto.lexicon.add("sima", ["sun"])
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)
        self.assertEqual(self.contents(), before)

    def test_etymons_stay_detached(self):
        dog = self.inherited(self.dog)
        [etymon] = dog.etymons
        self.descents.detach(self.link)
        [detached] = dog.etymons
        # It's the same Etymon, still inherited from the parent Entry, but it names no link.
        self.assertEqual((detached.id, detached.kind, detached.earlier_entry_id, detached.descent_id), (etymon.id, EtymonKind.INHERITED, self.dog.id, None))
        self.assertTrue(detached.is_detached)
        self.assertFalse(dog.is_coinage)
        self.assertEqual(self.descents.earlier_entry(detached), (self.proto, self.dog))
        # Nothing would bring it back, so it can be removed by hand, and the Entry is a Coinage then.
        self.descents.remove_etymon(dog, detached)
        self.assertTrue(dog.is_coinage)

    def test_relinking_makes_new_entries(self):
        self.descents.detach(self.link)
        link = self.descents.link(self.proto, self.daughter)
        report = self.project.recalculate(self.daughter)
        # The old Entries are ordinary now, so the new link adds its own instead of taking them back.
        self.assertEqual(len(report.added), 2)
        self.assertEqual(len(self.daughter.lexicon), 4)
        self.assertEqual(self.descents.changes(link), [])

    def test_exceptions_are_folded_in(self):
        dog, fish = self.inherited(self.dog), self.inherited(self.fish)
        self.edit(dog, form="gada")
        # An Exception that hasn't been put on yet, since add_exception doesn't touch the Entry.
        self.descents.add_exception(fish, definitions=[DefinitionContent(("trout",))])
        self.assertEqual(fish.glosses, ("fish",))
        # The plan says what's coming without changing anything.
        plan = self.descents.detach_plan(self.link)
        self.assertEqual((plan.ordinary, plan.folded, plan.changes, plan.stages), ((dog, fish), (dog, fish), 1, 1))
        self.assertEqual(self.contents(), [("gada", ("dog",)), ("pisu", ("fish",))])
        self.assertIs(self.descents.get(self.link.id), self.link)
        report = self.descents.detach(self.link)
        self.assertEqual(report, plan)
        self.assertEqual(report.folded, (dog, fish))
        self.assertEqual(self.contents(), [("gada", ("dog",)), ("pisu", ("trout",))])
        self.assertIsNone(self.descents.exception_of(dog))
        self.assertEqual(self.descents.exceptions_into(self.daughter), [])

    def test_unknown_link(self):
        self.descents.detach(self.link)
        with self.assertRaises(ValueError):
            self.descents.detach(self.link)

    def test_coinages_and_borrowings_are_left_alone(self):
        coinage = self.daughter.lexicon.add("mu", ["cow"])
        other = self.project.add_language("Other")
        loanword = self.descents.borrow(self.dog, other)
        self.descents.detach(self.link)
        self.assertTrue(coinage.is_coinage)
        self.assertEqual(loanword.etymons[0].kind, EtymonKind.LOANWORD)
        self.assertFalse(loanword.etymons[0].is_detached)

class TestTwoParents(DetachTestCase):
    def setUp(self):
        super().setUp()
        self.other = self.project.add_language("Substrate")
        self.other.inventory.set_symbols(["m", "a"])
        self.mother = self.other.lexicon.add("ma", ["mother"])
        self.second = self.descents.link(self.other, self.daughter)
        self.descents.add_sound_change(self.second, "a > i")
        self.project.recalculate(self.daughter)

    def test_detaching_one_parent_keeps_the_other(self):
        mother = self.inherited(self.mother)
        self.assertEqual(str(mother.form), "mi")
        report = self.descents.detach(self.link)
        self.assertEqual(self.descents.parents(self.daughter), [self.other])
        self.assertEqual(len(report.ordinary), 2)
        self.assertTrue(mother.is_inherited)
        self.assertFalse(self.inherited(self.dog).is_inherited)
        # The other link still flows down, and the detached Entries stay as they are.
        self.other.lexicon.edit(self.mother, form="mama")
        self.proto.lexicon.edit(self.dog, form="kati")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.changed, (mother,))
        self.assertEqual(self.contents(), [("kada", ("dog",)), ("pisu", ("fish",)), ("mimi", ("mother",))])

    def test_an_entry_down_both_links_stays_inherited_and_keeps_its_exception(self):
        # Only a file can give an Entry two inherited Etymons, so add one by hand the way loading does.
        dog = self.inherited(self.dog)
        mother_etymon = self.inherited(self.mother).etymons[0]
        self.daughter.lexicon._set_etymons(dog, [*dog.etymons, mother_etymon.__class__(999_001, EtymonKind.INHERITED, self.mother.id, self.second.id)])
        exception = self.edit(dog, form="gada", glosses=["hound"])
        assert exception is not None
        report = self.descents.detach(self.link)
        self.assertNotIn(dog, report.ordinary)
        self.assertTrue(dog.is_inherited)
        # The Definitions move to the other link. The Form was a pick between the two links' Competing Forms (#89),
        # which there's no need for with one link left, so it goes.
        moved = self.descents.exception_of(dog)
        assert moved is not None and moved.definitions is not None
        self.assertEqual((moved.id, moved.descent_id, moved.form, moved.definitions[0].glosses), (exception.id, self.second.id, None, ("hound",)))

    def test_an_exception_at_a_stage_moves_to_the_end_of_the_other_link(self):
        # The other link doesn't have the Stage, so it goes at the end there, and the Project still saves and loads (#87).
        dog = self.inherited(self.dog)
        mother_etymon = self.inherited(self.mother).etymons[0]
        self.daughter.lexicon._set_etymons(dog, [*dog.etymons, mother_etymon.__class__(999_001, EtymonKind.INHERITED, self.mother.id, self.second.id)])
        [stage] = self.descents.stages(self.link)
        exception = self.descents.add_exception(dog, form=Form.parse("gada", self.daughter.inventory.symbols), stage=stage)
        self.descents.detach(self.link)
        moved = self.descents.exception_of(dog)
        assert moved is not None
        self.assertEqual((moved.id, moved.descent_id, moved.stage_id), (exception.id, self.second.id, None))
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual([e.stage_id for e in loaded.descents.exceptions_into(next(l for l in loaded.languages if l.id == self.daughter.id))],
                         [None])

class TestRemovingTheParent(DetachTestCase):
    def test_removing_the_parent_detaches_the_same_way(self):
        dog = self.inherited(self.dog)
        self.edit(dog, glosses=["hound"])
        fish = self.inherited(self.fish)
        self.descents.add_exception(fish, form=Form.parse("pasu", self.daughter.inventory.symbols))
        self.project.remove_language(self.proto)
        self.assertEqual(len(self.descents), 0)
        # The Exceptions are folded in, and the Etymons stay, detached, though the Entries they name are gone.
        self.assertEqual(self.contents(), [("kada", ("hound",)), ("pasu", ("fish",))])
        self.assertTrue(all(entry.etymons[0].is_detached for entry in self.daughter.lexicon))
        self.assertIsNone(self.descents.earlier_entry(dog.etymons[0]))
        loaded = self.round_trip()
        self.assertEqual(self.contents(loaded.languages[0]), self.contents())

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestSaving(DetachTestCase):
    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_round_trip(self):
        self.edit(self.inherited(self.dog), form="gada")
        self.descents.detach(self.link)
        loaded = self.round_trip()
        proto, daughter = loaded.languages
        self.assertEqual(len(loaded.descents), 0)
        self.assertEqual(self.contents(daughter), [("gada", ("dog",)), ("pisu", ("fish",))])
        etymons = [entry.etymons for entry in daughter.lexicon]
        self.assertEqual(etymons, [entry.etymons for entry in self.daughter.lexicon])
        self.assertTrue(all(e.is_detached for entries in etymons for e in entries))
        self.assertEqual(loaded.descents.exceptions_into(daughter), [])
        # The parent's edits still don't flow down after loading.
        dog = proto.lexicon.get(self.dog.id)
        assert dog is not None
        proto.lexicon.edit(dog, form="kati")
        self.assertTrue(loaded.recalculate(daughter).is_empty)

    def save_with_etymon(self, **fields) -> str:
        contents = FileContents.read(self.file)
        record = contents.records(ChunkType.ETYMONS)[0]
        for key, value in fields.items():
            setattr(record, key, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_bad_detached_etymon_is_corrupt(self):
        self.descents.detach(self.link)
        self.daughter.lexicon.add("mu", ["cow"])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        cow = next(e for e in contents.records(ChunkType.ENTRIES) if e.id == list(self.daughter.lexicon)[-1].id)
        # A detached one that names a link, one inherited from its own Language, and a Borrowing that says it's detached.
        cases = ({"descent_id": 123_456}, {"earlier_entry_id": cow.id}, {"kind": 2})
        for fields in cases:
            with self.subTest(fields=fields):
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with_etymon(**fields))

    def test_an_inherited_etymon_without_a_link_is_still_corrupt(self):
        self.project.save(self.file)
        # Without the detached flag, as in files from before detaching.
        with self.assertRaises(CorruptFileError):
            Project.load(self.save_with_etymon(descent_id=0))

class TestDetachingParadigms(InheritedParadigmTestCase):
    def test_recalculated_irregular_forms_turn_hand_made(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        foot = self.inherited(self.foot)
        grammar = self.daughter.grammar
        [irregular] = grammar.irregular_forms_of(foot)
        self.assertEqual(irregular.origin, IrregularOrigin.RECALCULATION)
        report = self.descents.detach(self.link)
        self.assertEqual(report.irregular_forms, 1)
        # feet stays, as a hand-made Irregular Form, and Recalculating doesn't take it off.
        self.assertEqual(grammar.irregular_forms_of(foot), [irregular])
        self.assertEqual((irregular.origin, str(irregular.form)), (IrregularOrigin.HAND_MADE, "føt"))
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)
        loaded = self.round_trip()
        [loaded_irregular] = loaded.languages[1].grammar.irregular_forms_of(loaded.languages[1].lexicon.get(foot.id))
        self.assertEqual(loaded_irregular.origin, IrregularOrigin.HAND_MADE)

if __name__ == "__main__":
    unittest.main()
