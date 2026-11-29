# test/test_sound_change_catalog.py

import json
import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from sound_change import NotationError, SoundChange
from sound_change_catalog import SOUND, CatalogEntry, catalog, read_catalog
from suprasegmentals import Suprasegmentals
from wordweaver_project import LanguageKind, Project

# Every kind of change the catalog has to cover, from the ticket.
KINDS = ["Assimilation", "Dissimilation", "Lenition", "Fortition", "Elision", "Apocope", "Syncope", "Aphaeresis", "Epenthesis",
         "Metathesis", "Palatalization", "Merger", "Split", "Chain shift", "Monophthongization", "Diphthongization",
         "Compensatory lengthening", "Tonogenesis"]
# The other kinds of Change in the catalog (spec #23), after the Sound Changes.
OTHER_KINDS = ["Leveling", "Category innovation", "Category loss", "Value innovation", "Value loss", "Fusion", "Reanalysis", "Analogy",
               "Inflection Class Merge"]

def sound_entries() -> list[CatalogEntry]:
    # The other kinds, like Leveling, have no Sound Change template.
    return catalog()

class CatalogTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "s", "m", "n", "a", "e", "i", "u"])
        # Syncope, compensatory lengthening, and tonogenesis split Forms into syllables, and syncope finds Stress (#77).
        self.proto.phonotactics.add_syllable_structure("(C)V(C)")
        self.proto.suprasegmentals = Suprasegmentals(stress=True, tones=["˥", "˩"], length=True)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def entry(self, name: str) -> CatalogEntry:
        return next(entry for entry in catalog(None) if entry.name == name)

    def write(self, data) -> str:
        file = path.join(self.temp_dir.name, "catalog.json")
        with open(file, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return file

class TestCatalog(CatalogTestCase):
    def test_covers_every_kind_with_a_name_and_plain_description(self):
        # catalog() gives the Sound Changes, and catalog(None) every kind.
        entries = catalog(None)
        self.assertEqual([entry.name for entry in entries], KINDS + OTHER_KINDS)
        self.assertEqual([entry.name for entry in sound_entries()], KINDS)
        for entry in entries:
            self.assertTrue(entry.description, entry.name)
            self.assertTrue(entry.template, entry.name)
        self.assertEqual(self.entry("Lenition").title, "Lenition: a sound softens")

    def test_every_template_parses_as_a_sound_change(self):
        # Category Changes are in the catalog too, and test_category_changes checks theirs.
        for entry in sound_entries():
            for notation in entry.changes:
                with self.subTest(entry=entry.name, notation=notation):
                    rule = self.descents.read_notation(self.link, notation)
                    self.assertTrue(rule.target or rule.replacement)

    def test_every_example_comes_out_of_its_template(self):
        # Each example is a Form before and after the template's Changes, so the catalog teaches what it does.
        for entry in sound_entries():
            with self.subTest(entry=entry.name):
                self.assertIsNotNone(entry.example)
                assert entry.example is not None
                before, after = entry.example
                rules = entry.read(self.descents, self.link)
                form = Form.parse(before, self.proto.inventory.symbols)
                for rule in rules:
                    form = rule.apply_to(form)
                self.assertEqual("".join(form.phonemes), after)
                self.assertNotEqual(before, after)

    def test_catalog_is_read_once_and_copied(self):
        entries = catalog()
        entries.clear()
        self.assertEqual(len(sound_entries()), len(KINDS))

class TestAddingFromTheCatalog(CatalogTestCase):
    def test_adds_a_sound_change_with_the_template_name_and_description(self):
        [change] = self.entry("Lenition").add_to(self.descents, self.link)
        self.assertIsInstance(change, SoundChange)
        self.assertEqual((change.notation, change.name, change.description), ("p > b / V_V", "Lenition", "a sound softens"))
        self.assertEqual(self.descents.changes(self.link), [change])
        self.assertTrue(change.enabled)

    def test_added_change_is_ready_to_edit(self):
        [change] = self.entry("Lenition").add_to(self.descents, self.link)
        assert isinstance(change, SoundChange)
        self.descents.set_notation(change, "t > d / V_V")
        self.assertEqual((change.notation, change.name), ("t > d / V_V", "Lenition"))
        self.proto.lexicon.add("ata", ["that"])
        self.project.recalculate(self.daughter)
        self.assertEqual([str(entry.form) for entry in self.daughter.lexicon], ["ada"])

    def test_several_changes_go_in_order(self):
        first = self.descents.add_sound_change(self.link, "u > o")
        shift = self.entry("Chain shift").add_to(self.descents, self.link, index=0)
        self.assertEqual([c.notation for c in self.descents.changes(self.link)], ["e > i", "ɛ > e", "a > ɛ", "u > o"])
        self.assertEqual(self.descents.changes(self.link), [*shift, first])
        self.assertEqual({c.name for c in shift}, {"Chain shift"})
        # Run in that order, the shift doesn't merge anything.
        self.proto.lexicon.add("tea", ["tea"])
        self.project.recalculate(self.daughter)
        self.assertEqual([str(entry.form) for entry in self.daughter.lexicon], ["tiɛ"])

    def test_template_that_cant_be_read_adds_nothing(self):
        # Without a Class labelled V in the parent, the template can't be read.
        next(c for c in self.proto.classes if c.label == "V").label = ""
        self.descents.add_sound_change(self.link, "u > o")
        with self.assertRaises(NotationError):
            self.entry("Lenition").add_to(self.descents, self.link)
        with self.assertRaises(NotationError):
            CatalogEntry("Both", "two changes", ("u > a", "p > b / V_V")).add_to(self.descents, self.link)
        self.assertEqual([c.notation for c in self.descents.changes(self.link)], ["u > o"])

    def test_added_changes_are_saved(self):
        self.entry("Palatalization").add_to(self.descents, self.link)
        file = path.join(self.temp_dir.name, "test.wwproj")
        self.project.save(file)
        loaded = Project.load(file)
        daughter = next(language for language in loaded.languages if language.name == "Test")
        [change] = loaded.descents.changes(loaded.descents.links_into(daughter)[0])
        self.assertEqual((change.notation, change.name, change.description),
                         ("k > t͡ʃ / _i", "Palatalization", "a sound moves toward the roof of the mouth, usually before i or e"))

class TestCatalogData(CatalogTestCase):
    def test_new_entries_need_no_code(self):
        file = self.write({"entries": [
            {"name": "Rhotacism", "description": "a sound becomes r", "changes": ["s > r / V_V"], "example": ["asa", "ara"]},
            {"name": "Umlaut", "description": "a vowel takes on a later vowel's color", "changes": [" a > e / _i "], "note": " A note. "},
        ]})
        rhotacism, umlaut = read_catalog(file)
        self.assertEqual(rhotacism, CatalogEntry("Rhotacism", "a sound becomes r", ("s > r / V_V",), ("asa", "ara")))
        self.assertEqual((umlaut.changes, umlaut.example, umlaut.note), (("a > e / _i",), None, "A note."))
        [change] = rhotacism.add_to(self.descents, self.link)
        self.assertEqual(change.notation, "s > r / V_V")

    def test_bad_catalogs_are_refused(self):
        bad = [
            [],
            {"entries": {}},
            {"entries": ["Lenition"]},
            {"entries": [{"description": "a sound softens", "changes": ["p > b"]}]},
            {"entries": [{"name": "Lenition", "changes": ["p > b"]}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens"}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens", "changes": []}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens", "changes": "p > b"}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens", "changes": [" "]}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens", "changes": ["p > b"], "example": "apa"}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens", "changes": ["p > b"], "example": ["apa"]}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens", "changes": ["p > b"], "note": 3}]},
            {"entries": [{"name": "Lenition", "description": "a sound softens", "changes": ["p > b"], "kind": "telepathy"}]},
        ]
        for data in bad:
            with self.subTest(data=data), self.assertRaises(ValueError):
                read_catalog(self.write(data))

if __name__ == "__main__":
    unittest.main()
