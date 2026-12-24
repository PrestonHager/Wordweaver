# test/test_follow_source.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import EntryContent
from lexicon import EtymonKind, Form, MorphemeRole
from loanwords import adapt
from wordweaver_project import CorruptFileError, Project
from wwformat import ChunkType, FileContents

class TestFollowSource(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Loans")
        self.lender = self.project.add_language("Lender")
        self.lender.inventory.set_symbols(["s", "t", "r", "k", "a", "o", "θ"])
        self.strike = self.lender.lexicon.add("strak", ["strike"])
        self.cat = self.lender.lexicon.add("kat", ["cat"])
        # The borrower has no parents, only open syllables, and no /θ/.
        self.borrower = self.project.add_language("Borrower")
        self.borrower.inventory.set_symbols(["k", "t", "s", "r", "a", "o", "i", "u"])
        self.borrower.phonotactics.add_syllable_structure("CV")
        self.descents = self.project.descents

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_a_followed_borrowing_updates_and_an_unfollowed_one_doesnt(self):
        followed = self.project.borrow(self.strike, self.borrower, follows_source=True)
        kept = self.project.borrow(self.cat, self.borrower)
        self.assertTrue(followed.etymons[0].follows_source)
        self.assertFalse(kept.etymons[0].follows_source)
        self.assertFalse(self.descents.is_out_of_date(self.borrower))
        # Both sources change.
        self.lender.lexicon.edit(self.strike, form=Form.parse("θok", self.lender.inventory.symbols), glosses=["blow"])
        self.lender.lexicon.edit(self.cat, form="kot", glosses=["kitty"])
        report = self.project.recalculate(self.borrower)
        # The followed one is adapted again: /θ/ becomes /s/, and /k/ gets a vowel after it.
        self.assertEqual(followed.form, adapt(self.strike.form, self.borrower.phonotactics).form)
        self.assertEqual(followed.form.phonemes[:2], ("s", "o"))
        self.assertEqual(followed.glosses, ("blow",))
        # The other one keeps its Form and Definitions.
        self.assertEqual(str(kept.form), "kati")
        self.assertEqual(kept.glosses, ("cat",))
        self.assertEqual(report.changed, (followed,))
        self.assertEqual(str(report.old_form(followed)), str(adapt("strak", self.borrower.phonotactics).form))
        self.assertEqual(report.new_form(followed), followed.form)
        # A second Recalculation has nothing left to do.
        self.assertTrue(self.project.recalculate(self.borrower).is_empty)

    def test_a_source_change_marks_the_borrower_out_of_date(self):
        followed = self.project.borrow(self.strike, self.borrower, follows_source=True)
        self.project.borrow(self.cat, self.borrower)
        self.assertEqual(self.descents.out_of_date_borrowings(self.borrower), [])
        # Editing the unfollowed source doesn't count.
        self.lender.lexicon.edit(self.cat, glosses=["kitty"])
        self.assertFalse(self.descents.is_out_of_date(self.borrower))
        # A Gloss edit to the followed source does, and so does a Form edit.
        self.lender.lexicon.edit(self.strike, glosses=["blow"])
        self.assertTrue(self.descents.is_out_of_date(self.borrower))
        self.assertEqual(self.descents.out_of_date_borrowings(self.borrower), [followed])
        self.assertEqual(self.descents.out_of_date_lenders(self.borrower), [self.lender])
        self.assertTrue(self.descents.is_borrowing_out_of_date(followed))
        # Undoing it brings the borrower back up to date, since updating would change nothing.
        self.lender.lexicon.edit(self.strike, glosses=["strike"])
        self.assertFalse(self.descents.is_out_of_date(self.borrower))
        # A Form edit that adapts to the same Form doesn't count either: /θ/ only ever becomes /s/ here.
        self.lender.lexicon.edit(self.strike, form=Form.parse("θtrak", self.lender.inventory.symbols))
        self.assertFalse(self.descents.is_out_of_date(self.borrower))
        self.lender.lexicon.edit(self.strike, form="stork")
        self.assertTrue(self.descents.is_out_of_date(self.borrower))
        self.project.recalculate(self.borrower)
        self.assertFalse(self.descents.is_out_of_date(self.borrower))

    def test_a_borrowers_own_phonotactics_count(self):
        # Updating runs the borrower's adaptation again, so changing what fits there counts too.
        followed = self.project.borrow(self.cat, self.borrower, follows_source=True)
        self.assertEqual(str(followed.form), "kati")
        self.borrower.inventory.set_frequency("u", 5.0)
        self.assertTrue(self.descents.is_out_of_date(self.borrower))
        self.project.recalculate(self.borrower)
        self.assertEqual(str(followed.form), "katu")

    def test_turning_follow_source_on_and_off(self):
        loanword = self.project.borrow(self.cat, self.borrower, "kato")
        etymon = self.descents.set_follows_source(loanword, loanword.etymons[0])
        self.assertTrue(etymon.follows_source)
        self.assertEqual(list(loanword.etymons), [etymon])
        # The Form picked by hand isn't what the adaptation makes, so Recalculating replaces it.
        self.assertTrue(self.descents.is_out_of_date(self.borrower))
        self.project.recalculate(self.borrower)
        self.assertEqual(str(loanword.form), "kati")
        etymon = self.descents.set_follows_source(loanword, etymon, False)
        self.assertFalse(etymon.follows_source)
        self.lender.lexicon.edit(self.cat, form="kot")
        self.assertFalse(self.descents.is_out_of_date(self.borrower))
        self.assertTrue(self.project.recalculate(self.borrower).is_empty)
        self.assertEqual(str(loanword.form), "kati")

    def test_an_entry_follows_one_source_at_most(self):
        loanword = self.project.borrow(self.cat, self.borrower, follows_source=True)
        other = self.project.add_language("Other")
        other.inventory.set_symbols(["k", "a"])
        second = self.descents.add_etymon(loanword, other.lexicon.add("ka", ["cat"]))
        second = self.descents.set_follows_source(loanword, second)
        self.assertEqual([e.follows_source for e in loanword.etymons], [False, True])
        self.project.recalculate(self.borrower)
        self.assertEqual(str(loanword.form), "ka")

    def test_only_a_loanword_can_follow_its_source(self):
        # A Calque is built from the borrower's own Morphemes.
        root = self.borrower.lexicon.add("tora", ["hit"])
        self.borrower.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        calque = self.project.calque(self.strike, self.borrower, [root])
        self.assertIsNotNone(self.descents.follow_problem(calque, calque.etymons[0]))
        with self.assertRaises(ValueError):
            self.descents.set_follows_source(calque, calque.etymons[0])
        # An inherited Entry already comes from its parent.
        daughter = self.project.add_language("Daughter")
        self.descents.link(self.lender, daughter)
        self.project.recalculate(daughter)
        inherited = next(e for e in daughter.lexicon if e.glosses == ("cat",))
        with self.assertRaises(ValueError):
            self.descents.set_follows_source(inherited, inherited.etymons[0])
        loanword = self.descents.borrow(self.strike, daughter)
        self.assertIsNone(self.descents.follow_problem(loanword, loanword.etymons[0]))
        # A source that's gone can't be followed.
        self.lender.lexicon.remove(self.strike)
        with self.assertRaises(ValueError):
            self.descents.set_follows_source(loanword, loanword.etymons[0])
        # Turning it off is always fine.
        self.descents.set_follows_source(loanword, loanword.etymons[0], False)

    def test_a_removed_source_leaves_the_loanword_as_it_is(self):
        followed = self.project.borrow(self.cat, self.borrower, follows_source=True)
        self.lender.lexicon.remove(self.cat)
        self.assertFalse(self.descents.is_out_of_date(self.borrower))
        self.assertTrue(self.project.recalculate(self.borrower).is_empty)
        self.assertEqual(str(followed.form), "kati")
        self.assertTrue(followed.etymons[0].follows_source)

    def test_a_hand_edit_stops_following(self):
        followed = self.project.borrow(self.cat, self.borrower, follows_source=True)
        before = EntryContent.of(followed)
        self.assertFalse(self.descents.keep_borrowing_edits(followed, before))
        self.assertTrue(followed.etymons[0].follows_source)
        self.borrower.lexicon.edit(followed, form="kato")
        self.assertTrue(self.descents.keep_borrowing_edits(followed, before))
        self.assertFalse(followed.etymons[0].follows_source)
        self.lender.lexicon.edit(self.cat, glosses=["kitty"])
        self.project.recalculate(self.borrower)
        self.assertEqual(str(followed.form), "kato")
        self.assertEqual(followed.glosses, ("cat",))

    def test_a_daughter_borrows_from_its_parent_and_follows_it(self):
        daughter = self.project.add_language("Daughter")
        daughter.inventory.set_symbols(["k", "t", "a", "i"])
        daughter.phonotactics.add_syllable_structure("CV")
        self.descents.link(self.lender, daughter)
        self.project.recalculate(daughter)
        followed = self.project.borrow(self.cat, daughter, follows_source=True)
        self.lender.lexicon.edit(self.cat, form="kak")
        report = self.project.recalculate(daughter)
        self.assertIn(followed, report.changed)
        self.assertEqual(str(followed.form), "kaki")
        self.assertEqual([e.kind for e in followed.etymons], [EtymonKind.LOANWORD])

    def test_a_updated_borrowing_marks_its_daughters_out_of_date(self):
        followed = self.project.borrow(self.cat, self.borrower, follows_source=True)
        daughter = self.project.add_language("Daughter")
        self.descents.link(self.borrower, daughter)
        self.project.recalculate(daughter)
        self.lender.lexicon.edit(self.cat, form="kot")
        # The daughter only goes out of date once the borrower is Recalculated, like a granddaughter.
        self.assertFalse(self.descents.is_out_of_date(daughter))
        self.project.recalculate(self.borrower)
        self.assertEqual(str(followed.form), "koti")
        self.assertTrue(self.descents.is_out_of_date(daughter))

    def test_follow_source_round_trips(self):
        followed = self.project.borrow(self.strike, self.borrower, follows_source=True)
        kept = self.project.borrow(self.cat, self.borrower)
        self.project.save(self.file)
        # Turning it on is saved as a patch.
        self.descents.set_follows_source(kept, kept.etymons[0])
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        borrower = loaded.languages[1]
        for entry in (followed, kept):
            loaded_entry = borrower.lexicon.get(entry.id)
            assert loaded_entry is not None
            self.assertEqual(loaded_entry.etymons, entry.etymons)
            self.assertTrue(loaded_entry.etymons[0].follows_source)
        self.assertFalse(loaded.is_dirty)
        # It's followed after loading too.
        lender = loaded.languages[0]
        cat = lender.lexicon.get(self.cat.id)
        assert cat is not None
        lender.lexicon.edit(cat, form="kot")
        self.assertTrue(loaded.descents.is_out_of_date(borrower))
        loaded.recalculate(borrower)
        self.assertEqual(str(borrower.lexicon.get(kept.id).form), "koti")  # pyright: ignore[reportOptionalMemberAccess]

    def test_old_files_dont_follow(self):
        loanword = self.project.borrow(self.cat, self.borrower)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        [record] = contents.records(ChunkType.ETYMONS)
        # A file from before "follow source" has no such field, which reads as off.
        self.assertFalse(record.HasField("follows_source") if record.DESCRIPTOR.fields_by_name["follows_source"].has_presence else record.follows_source)
        loaded = Project.load(self.file)
        self.assertFalse(loaded.languages[1].lexicon.get(loanword.id).etymons[0].follows_source)  # pyright: ignore[reportOptionalMemberAccess]

    def test_a_calque_that_follows_its_source_is_corrupt(self):
        root = self.borrower.lexicon.add("tora", ["hit"])
        self.borrower.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        self.project.calque(self.strike, self.borrower, [root])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        [record] = contents.records(ChunkType.ETYMONS)
        record.follows_source = True
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

if __name__ == "__main__":
    unittest.main()
