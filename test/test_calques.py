# test/test_calques.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent import calque_form
from lexicon import AffixType, EtymonKind, Form, MorphemeRole
from wordweaver_project import Project

class CalqueTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Calques")
        # The lender has "skyscraper", and the borrower builds the same meaning from its own "sky" and "scrape" with an agent Suffix.
        self.lender = self.project.add_language("Lender")
        self.skyscraper = self.lender.lexicon.add("skaiskreipa", ["skyscraper"], ["building"], "a very tall building")
        self.lender.lexicon.add_definition(self.skyscraper, ["tall tower"])
        self.borrower = self.project.add_language("Borrower")
        self.borrower.inventory.set_symbols(["k", "t", "s", "r", "l", "m", "a", "i", "u", "e", "o"])
        lexicon = self.borrower.lexicon
        self.sky = lexicon.add("sielo", ["sky"])
        lexicon.set_morpheme_role(self.sky, MorphemeRole.ROOT)
        self.scrape = lexicon.add("rasa", ["scrape"])
        lexicon.set_morpheme_role(self.scrape, MorphemeRole.ROOT)
        self.agent = lexicon.add("tor", ["AGT"])
        lexicon.set_morpheme_role(self.agent, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.word = lexicon.add("kasa", ["house"])

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestCalques(CalqueTestCase):
    def test_calque_is_built_from_the_borrowers_morphemes(self):
        calque = self.project.calque(self.skyscraper, self.borrower, [self.scrape, self.sky])
        self.assertIn(calque, list(self.borrower.lexicon))
        # Its Form starts as the Morphemes' Forms joined in order, and they're its Morpheme breakdown.
        self.assertEqual(str(calque.form), "rasasielo")
        self.assertEqual(self.borrower.lexicon.morphemes_of(calque), [self.scrape, self.sky])
        self.assertTrue(calque.is_word)
        # It takes the source's meaning, so it gets a copy of every Definition.
        self.assertEqual([d.glosses for d in calque.definitions], [("skyscraper",), ("tall tower",)])
        self.assertEqual(calque.definitions[0].terms, ("building",))
        self.assertEqual(calque.definitions[0].description, "a very tall building")
        [etymon] = calque.etymons
        self.assertIs(etymon.kind, EtymonKind.CALQUE)
        self.assertEqual(etymon.earlier_entry_id, self.skyscraper.id)
        self.assertIsNone(etymon.descent_id)
        self.assertFalse(calque.is_coinage)
        self.assertFalse(calque.is_inherited)
        self.assertEqual(self.project.descents.earlier_entry(etymon), (self.lender, self.skyscraper))
        # The source isn't changed.
        self.assertTrue(self.skyscraper.is_coinage)
        self.assertEqual(self.lender.lexicon.morphemes_of(self.skyscraper), [])

    def test_calque_with_an_affix_and_a_form_picked_by_hand(self):
        calque = self.project.calque(self.skyscraper, self.borrower, [self.sky, self.scrape, self.agent], "sielorastor")
        self.assertEqual(calque.form, Form.parse("sielorastor"))
        self.assertEqual(calque.morpheme_ids, (self.sky.id, self.scrape.id, self.agent.id))
        self.assertEqual(str(calque_form([self.sky, self.scrape, self.agent])), "sielorasator")
        # The same Morpheme can show up twice, like in reduplication.
        twice = self.project.calque(self.skyscraper, self.borrower, [self.sky, self.sky])
        self.assertEqual(str(twice.form), "sielosielo")

    def test_bad_calques_are_refused_and_add_nothing(self):
        outside = Project("Other").add_language("Elsewhere")
        stranger = outside.lexicon.add("ka", ["stranger"])
        before = len(self.borrower.lexicon)
        lender_root = self.lender.lexicon.add("skai", ["sky"])
        self.lender.lexicon.set_morpheme_role(lender_root, MorphemeRole.ROOT)
        for entry, borrower, morphemes in (
                (self.skyscraper, self.borrower, []),  # no Morphemes
                (self.skyscraper, self.borrower, [self.sky, self.word]),  # a word isn't a Morpheme
                (self.skyscraper, self.borrower, [lender_root]),  # the Morphemes have to be the borrower's own
                (self.sky, self.borrower, [self.sky]),  # from its own Language
                (stranger, self.borrower, [self.sky]),  # from outside the Project
                (self.skyscraper, outside, [self.sky])):  # into a Language outside the Project
            with self.subTest(entry=entry, morphemes=morphemes), self.assertRaises(ValueError):
                self.project.calque(entry, borrower, morphemes)
        self.assertEqual(len(self.borrower.lexicon), before)

    def test_recalculation_leaves_calques_alone(self):
        # A daughter can make a Calque of its own parent's word, and Recalculation doesn't rebuild it.
        daughter = self.project.add_daughter(self.borrower, "Daughter")
        report = self.project.recalculate(daughter)
        sky = next(entry for entry in report.added if entry.glosses == ("sky",))
        daughter.lexicon.set_morpheme_role(sky, MorphemeRole.ROOT)
        calque = self.project.calque(self.skyscraper, daughter, [sky])
        self.assertTrue(self.project.recalculate(daughter).is_empty)
        self.assertEqual(str(calque.form), "sielo")
        self.assertEqual(calque.etymons[0].kind, EtymonKind.CALQUE)

    def test_calques_round_trip(self):
        calque = self.project.calque(self.skyscraper, self.borrower, [self.scrape, self.sky, self.agent])
        self.project.save(self.file)
        # A second save only patches in the new Calque.
        second = self.project.calque(self.skyscraper, self.borrower, [self.sky], "sie")
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertFalse(loaded.is_dirty)
        borrower = loaded.languages[1]
        for entry in (calque, second):
            loaded_entry = borrower.lexicon.get(entry.id)
            assert loaded_entry is not None
            self.assertEqual(loaded_entry.form, entry.form)
            self.assertEqual(loaded_entry.etymons, entry.etymons)
            self.assertEqual(loaded_entry.morpheme_ids, entry.morpheme_ids)
            self.assertEqual(loaded_entry.glosses, entry.glosses)

class TestSeveralEtymons(CalqueTestCase):
    def setUp(self):
        super().setUp()
        # Two more Languages, each lending half of a hybrid compound like "television".
        self.greekish = self.project.add_language("Greekish")
        self.far = self.greekish.lexicon.add("tele", ["far"])
        self.latinish = self.project.add_language("Latinish")
        self.sight = self.latinish.lexicon.add("visio", ["sight"])

    def test_compound_with_two_etymons_and_a_calque_of_it(self):
        descents = self.project.descents
        # The borrower takes the halves as Roots, and builds the compound from them.
        lexicon = self.borrower.lexicon
        tele = self.project.borrow(self.far, self.borrower, "tele")
        lexicon.set_morpheme_role(tele, MorphemeRole.ROOT)
        visio = self.project.borrow(self.sight, self.borrower, "isio")
        lexicon.set_morpheme_role(visio, MorphemeRole.ROOT)
        compound = lexicon.add("teleisio", ["television"])
        lexicon.set_morphemes(compound, [tele, visio])
        # The compound came from both words at once, so it gets an Etymon for each, in order.
        first = descents.add_etymon(compound, self.far)
        second = descents.add_etymon(compound, self.sight)
        self.assertEqual(compound.etymons, (first, second))
        self.assertEqual([e.kind for e in compound.etymons], [EtymonKind.LOANWORD, EtymonKind.LOANWORD])
        self.assertEqual(descents.earlier_entry(first), (self.greekish, self.far))
        self.assertEqual(descents.earlier_entry(second), (self.latinish, self.sight))
        # Then a third Language makes a Calque of the compound, a "far-seer" from its own Morphemes.
        germanish = self.project.add_language("Germanish")
        fern = germanish.lexicon.add("fern", ["far"])
        germanish.lexicon.set_morpheme_role(fern, MorphemeRole.ROOT)
        seher = germanish.lexicon.add("ze", ["see"])
        germanish.lexicon.set_morpheme_role(seher, MorphemeRole.ROOT)
        er = germanish.lexicon.add("ɐ", ["AGT"])
        germanish.lexicon.set_morpheme_role(er, MorphemeRole.AFFIX, AffixType.SUFFIX)
        calque = self.project.calque(compound, germanish, [fern, seher, er])
        self.assertEqual(str(calque.form), "fernzeɐ")
        self.assertEqual(calque.glosses, ("television",))
        # A Calque can have more Etymons too, like a Loanword it was influenced by.
        influence = descents.add_etymon(calque, self.sight)
        self.assertEqual([e.kind for e in calque.etymons], [EtymonKind.CALQUE, EtymonKind.LOANWORD])
        # Everything comes back after a save and load, in the same order.
        loaded = self.round_trip()
        loaded_compound = loaded.languages[1].lexicon.get(compound.id)
        loaded_calque = loaded.languages[4].lexicon.get(calque.id)
        assert loaded_compound is not None and loaded_calque is not None
        self.assertEqual(loaded_compound.etymons, (first, second))
        self.assertEqual(loaded_compound.morpheme_ids, (tele.id, visio.id))
        self.assertEqual(loaded_calque.etymons, (calque.etymons[0], influence))
        self.assertEqual(loaded_calque.morpheme_ids, (fern.id, seher.id, er.id))
        found = loaded.descents.earlier_entry(loaded_calque.etymons[0])
        assert found is not None
        self.assertEqual((found[0].name, found[1].id), ("Borrower", compound.id))

    def test_removing_etymons(self):
        descents = self.project.descents
        first = descents.add_etymon(self.word, self.far)
        second = descents.add_etymon(self.word, self.sight, EtymonKind.CALQUE)
        self.assertIs(second.kind, EtymonKind.CALQUE)
        descents.remove_etymon(self.word, first)
        self.assertEqual(self.word.etymons, (second,))
        descents.remove_etymon(self.word, second)
        # With none left, it's a Coinage again.
        self.assertTrue(self.word.is_coinage)
        with self.assertRaises(ValueError):
            descents.remove_etymon(self.word, second)

    def test_bad_etymons_are_refused(self):
        descents = self.project.descents
        outside = Project("Other").add_language("Elsewhere")
        stranger = outside.lexicon.add("ka", ["stranger"])
        descents.add_etymon(self.word, self.far)
        for entry, earlier, kind in (
                (self.word, self.far, EtymonKind.LOANWORD),  # already one of its Etymons
                (self.word, self.far, EtymonKind.CALQUE),  # even as another kind
                (self.word, self.sky, EtymonKind.LOANWORD),  # from its own Language
                (self.word, self.sight, EtymonKind.INHERITED),  # only Recalculation inherits
                (self.word, stranger, EtymonKind.LOANWORD),  # from outside the Project
                (stranger, self.far, EtymonKind.LOANWORD)):  # onto an Entry outside the Project
            with self.subTest(entry=entry, earlier=earlier, kind=kind), self.assertRaises(ValueError):
                descents.add_etymon(entry, earlier, kind)
        self.assertEqual(len(self.word.etymons), 1)

    def test_inherited_entries_can_get_borrowings_but_keep_their_inherited_etymon(self):
        descents = self.project.descents
        daughter = self.project.add_daughter(self.borrower, "Daughter")
        house = next(e for e in self.project.recalculate(daughter).added if e.glosses == ("house",))
        [inherited] = house.etymons
        with self.assertRaises(ValueError):
            descents.remove_etymon(house, inherited)
        loan = descents.add_etymon(house, self.far)
        # Recalculation still rebuilds it from its parent, and leaves the Borrowing on it.
        self.borrower.lexicon.edit(self.word, form="kaza")
        report = self.project.recalculate(daughter)
        self.assertEqual(report.changed, (house,))
        self.assertEqual(str(house.form), "kaza")
        self.assertEqual(house.etymons, (inherited, loan))
        # Even when its parent Entry goes, the Borrowing keeps it from being removed.
        self.borrower.lexicon.remove(self.word)
        report = self.project.recalculate(daughter)
        self.assertEqual(report.removed, ())
        self.assertEqual(house.etymons, (loan,))
        self.assertFalse(house.is_inherited)

    def test_etymon_edits_are_saved_as_patches(self):
        descents = self.project.descents
        first = descents.add_etymon(self.word, self.far)
        self.project.save(self.file)
        size = path.getsize(self.file)
        # Adding one, then taking the first off, only appends a patch.
        second = descents.add_etymon(self.word, self.sight)
        descents.remove_etymon(self.word, first)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(path.getsize(self.file), size)
        loaded = Project.load(self.file)
        self.assertFalse(loaded.is_dirty)
        loaded_word = loaded.languages[1].lexicon.get(self.word.id)
        assert loaded_word is not None
        self.assertEqual(loaded_word.etymons, (second,))
        # And taking the last one off makes it a Coinage in the file too.
        descents.remove_etymon(self.word, second)
        loaded_word = self.round_trip().languages[1].lexicon.get(self.word.id)
        assert loaded_word is not None
        self.assertTrue(loaded_word.is_coinage)

if __name__ == "__main__":
    unittest.main()
