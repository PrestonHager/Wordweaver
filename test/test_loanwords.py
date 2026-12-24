# test/test_loanwords.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import EtymonKind, Form
from loanwords import adapt, closest_phonemes
from phonotactics import CantSyllabify, ConstraintAtom, ConstraintViolation, SyllablePart, SyllablePosition
from wordweaver_project import CorruptFileError, Project
from wwformat import ChunkType, FileContents, pb

class TestAdaptation(unittest.TestCase):
    def setUp(self):
        # A borrower with only open syllables, a bit like Japanese.
        self.project = Project("Loans")
        self.borrower = self.project.add_language("Borrower")
        self.borrower.inventory.set_symbols(["k", "t", "s", "n", "m", "r", "a", "i", "u", "e", "o"])
        self.phonotactics = self.borrower.phonotactics
        self.phonotactics.add_syllable_structure("CV")
        self.phonotactics.add_syllable_structure("V")

    def test_form_that_breaks_the_syllable_structure_is_repaired(self):
        # /kat/ ends in a Coda, and CV doesn't have one. Adding a vowel is cheaper than dropping the /t/.
        self.assertTrue(self.phonotactics.check("kat"))
        adaptation = adapt(Form.parse("kat"), self.phonotactics)
        self.assertTrue(adaptation.ok)
        self.assertEqual(adaptation.violations, ())
        self.assertEqual(self.phonotactics.check(adaptation.form), [])
        self.assertEqual(adaptation.source, Form.parse("kat"))
        self.assertEqual(adaptation.form, Form.parse("kati"))
        self.assertEqual(adaptation.steps, ("added /i/ after /t/",))

    def test_clusters_get_vowels_between_them(self):
        adaptation = adapt("stak", self.phonotactics)
        self.assertEqual(str(adaptation.form), "sitaki")
        self.assertEqual(len(adaptation.steps), 2)

    def test_most_common_vowel_is_the_one_added(self):
        # Phoneme Frequencies pick the added vowel ahead of the usual order.
        self.borrower.inventory.set_frequency("u", 5.0)
        self.assertEqual(str(adapt("kat", self.phonotactics).form), "katu")

    def test_missing_onset_gets_a_consonant(self):
        self.phonotactics.remove_syllable_structure(self.phonotactics.syllable_structures[1])
        adaptation = adapt("ata", self.phonotactics)
        self.assertTrue(adaptation.ok)
        self.assertEqual(len(adaptation.form.phonemes), 4)
        self.assertEqual(adaptation.form.phonemes[1:], ("a", "t", "a"))

    def test_phonemes_it_doesnt_have_are_swapped_for_close_ones(self):
        adaptation = adapt("θaŋo", self.phonotactics)
        self.assertEqual(str(adaptation.form), "sano")
        self.assertEqual(adaptation.steps, ("/θ/ became /s/", "/ŋ/ became /n/"))
        # Vowels stay vowels, and a glide becomes its vowel when the borrower has no glides.
        self.assertEqual(str(adapt("ky", self.phonotactics).form), "ki")
        self.assertEqual(str(adapt("wa", self.phonotactics).form), "ua")

    def test_closest_phonemes(self):
        symbols = ["p", "t", "d", "s", "a", "i"]
        self.assertEqual(closest_phonemes("θ", symbols)[0], "s")
        self.assertEqual(closest_phonemes("b", symbols)[0], "p")
        self.assertEqual(closest_phonemes("e", symbols), ["i", "a"])
        # A sound it already has needs no stand-in, and text that isn't IPA has none.
        self.assertEqual(closest_phonemes("t", symbols), [])
        self.assertEqual(closest_phonemes("?", symbols), [])

    def test_a_sound_with_nothing_close_is_dropped(self):
        borrower = self.project.add_language("Consonants only")
        borrower.inventory.set_symbols(["t"])
        adaptation = adapt("ta", borrower.phonotactics)
        self.assertEqual(str(adaptation.form), "t")
        self.assertEqual(adaptation.steps, ("dropped /a/, which has no close sound here",))

    def test_long_vowels_are_made_short_when_the_language_has_no_length(self):
        adaptation = adapt("kaː", self.phonotactics)
        self.assertEqual(str(adaptation.form), "ka")
        self.assertEqual(adaptation.steps, ("made /aː/ short",))
        self.assertTrue(adaptation.ok)

    def test_phonotactic_constraints_are_cleared(self):
        # No /t/ at the start of a word, so the closest sound that's allowed takes its place.
        self.phonotactics.add_constraint([ConstraintAtom("t", False)], SyllablePart.ONSET, SyllablePosition.FIRST)
        adaptation = adapt("tama", self.phonotactics)
        self.assertTrue(adaptation.ok)
        self.assertEqual(adaptation.form.phonemes[1:], ("a", "m", "a"))
        self.assertNotEqual(adaptation.form.phonemes[0], "t")

    def test_form_that_cant_be_repaired_says_why(self):
        # Every vowel is banned, so nothing fits.
        self.phonotactics.add_constraint([ConstraintAtom("V", True)], SyllablePart.NUCLEUS)
        adaptation = adapt("kat", self.phonotactics)
        self.assertFalse(adaptation.ok)
        self.assertTrue(adaptation.violations)
        self.assertTrue(all(isinstance(v, ConstraintViolation) for v in adaptation.violations))
        # It still gives back the best it got to, which at least fits the Syllable Structures.
        self.assertIsNotNone(self.phonotactics.syllabify(adaptation.form))

    def test_without_syllable_structures_only_sounds_are_swapped(self):
        for structure in self.phonotactics.syllable_structures:
            self.phonotactics.remove_syllable_structure(structure)
        adaptation = adapt("θak", self.phonotactics)
        self.assertEqual(str(adaptation.form), "sak")
        self.assertFalse(adaptation.ok)
        self.assertIsInstance(adaptation.violations[0], CantSyllabify)

    def test_form_that_already_fits_is_left_alone(self):
        adaptation = adapt("kana", self.phonotactics)
        self.assertEqual(str(adaptation.form), "kana")
        self.assertEqual(adaptation.steps, ())
        self.assertTrue(adapt("", self.phonotactics).ok)

class TestBorrowing(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Loans")
        self.lender = self.project.add_language("Lender")
        self.lender.inventory.set_symbols(["s", "t", "r", "k", "a", "θ"])
        self.strike = self.lender.lexicon.add("strak", ["strike"], ["noun"], "a refusal to work")
        self.lender.lexicon.add_definition(self.strike, ["hit"])
        self.borrower = self.project.add_language("Borrower")
        self.borrower.inventory.set_symbols(["k", "t", "s", "r", "a", "i", "u"])
        self.borrower.phonotactics.add_syllable_structure("CV")

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_borrow_adds_a_loanword_with_an_etymon(self):
        loanword = self.project.borrow(self.strike, self.borrower)
        self.assertIn(loanword, list(self.borrower.lexicon))
        self.assertEqual(str(loanword.form), "sitiraki")
        self.assertEqual(self.borrower.phonotactics.check(loanword.form), [])
        # It takes the source's Definitions, as new records in the borrower.
        self.assertEqual([d.glosses for d in loanword.definitions], [("strike",), ("hit",)])
        self.assertEqual(loanword.definitions[0].terms, ("noun",))
        self.assertNotEqual(loanword.definitions[0].id, self.strike.definitions[0].id)
        # And one Loanword Etymon pointing back at the source Entry.
        [etymon] = loanword.etymons
        self.assertIs(etymon.kind, EtymonKind.LOANWORD)
        self.assertEqual(etymon.earlier_entry_id, self.strike.id)
        self.assertIsNone(etymon.descent_id)
        self.assertFalse(loanword.is_coinage)
        self.assertFalse(loanword.is_inherited)
        self.assertEqual(self.project.descents.earlier_entry(etymon), (self.lender, self.strike))
        self.assertIs(self.project.descents.language_of(loanword), self.borrower)
        # The source isn't changed.
        self.assertEqual(str(self.strike.form), "strak")
        self.assertTrue(self.strike.is_coinage)

    def test_borrow_with_a_form_picked_by_hand(self):
        loanword = self.project.borrow(self.strike, self.borrower, "suto")
        self.assertEqual(loanword.form, Form.parse("suto"))
        self.assertIs(loanword.etymons[0].kind, EtymonKind.LOANWORD)

    def test_bad_borrowings_are_refused(self):
        outside = Project("Other").add_language("Elsewhere")
        stranger = outside.lexicon.add("ka", ["stranger"])
        with self.assertRaises(ValueError):
            self.project.borrow(self.strike, self.lender)
        with self.assertRaises(ValueError):
            self.project.borrow(stranger, self.borrower)
        with self.assertRaises(ValueError):
            self.project.borrow(self.strike, outside)

    def test_recalculation_leaves_loanwords_alone(self):
        # Even a daughter can borrow from its own parent, and the Loanword isn't rebuilt from it.
        daughter = self.project.add_daughter(self.lender, "Daughter")
        daughter.phonotactics.add_syllable_structure("CV")
        loanword = self.project.borrow(self.strike, daughter, "taka")
        report = self.project.recalculate(daughter)
        self.assertEqual(len(report.added), 1)
        self.assertNotIn(loanword, report.changed)
        self.assertEqual(str(loanword.form), "taka")
        self.assertEqual(len(daughter.lexicon), 2)

    def test_loanwords_round_trip(self):
        loanword = self.project.borrow(self.strike, self.borrower)
        self.project.save(self.file)
        # A second save only patches in the new Loanword.
        second = self.project.borrow(self.strike, self.borrower, "taka")
        self.project.save(self.file)
        loaded = Project.load(self.file)
        borrower = loaded.languages[1]
        loaded_loanword = borrower.lexicon.get(loanword.id)
        assert loaded_loanword is not None
        self.assertEqual(loaded_loanword.form, loanword.form)
        self.assertEqual(loaded_loanword.etymons, loanword.etymons)
        self.assertEqual(loaded.descents.earlier_entry(loaded_loanword.etymons[0])[1].id, self.strike.id)  # pyright: ignore[reportOptionalSubscript]
        loaded_second = borrower.lexicon.get(second.id)
        assert loaded_second is not None
        self.assertEqual(str(loaded_second.form), "taka")
        self.assertFalse(loaded.is_dirty)

    def test_loanword_from_a_removed_entry_is_kept(self):
        loanword = self.project.borrow(self.strike, self.borrower)
        self.lender.lexicon.remove(self.strike)
        loaded = self.round_trip()
        loaded_loanword = loaded.languages[1].lexicon.get(loanword.id)
        assert loaded_loanword is not None
        self.assertIs(loaded_loanword.etymons[0].kind, EtymonKind.LOANWORD)
        self.assertIsNone(loaded.descents.earlier_entry(loaded_loanword.etymons[0]))

    def test_borrowing_from_its_own_language_is_corrupt(self):
        loanword = self.project.borrow(self.strike, self.borrower)
        native = self.borrower.lexicon.add("ka", ["native"])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        [record] = contents.records(ChunkType.ETYMONS)
        self.assertEqual(record.kind, pb.ETYMON_KIND_LOANWORD)
        self.assertEqual(record.entry_id, loanword.id)
        record.earlier_entry_id = native.id
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

if __name__ == "__main__":
    unittest.main()
