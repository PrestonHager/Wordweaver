# test/test_wwapi_lexicon.py

import json
import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from wordweaver_project import LanguageKind, Project
from wwapi import Ambiguous, Invalid, NotFound, WWProject

def family() -> WWProject:
    """Proto-Test *kata "dog" and *pisu "fish". West voices t between vowels (kada), East voices k (gata), and both are Recalculated.
    East has a word of its own, mama "mother". The Creole descends from West and East and hasn't been Recalculated yet.
    """
    project = Project("Family")
    proto = project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
    proto.inventory.set_symbols(["p", "t", "k", "g", "d", "s", "m", "a", "i", "u"])
    proto.lexicon.add("kata", ["dog"], description="a four-legged friend")
    proto.lexicon.add("pisu", ["fish"])
    descents = project.descents
    west = project.add_daughter(proto, "West")
    descents.add_sound_change(descents.links_into(west)[0], "t > d / V_V")
    east = project.add_daughter(proto, "East")
    descents.add_sound_change(descents.links_into(east)[0], "k > g")
    project.recalculate(west)
    project.recalculate(east)
    east.lexicon.add("mama", ["mother"])
    creole = project.add_daughter(west, "Creole", LanguageKind.CREOLE)
    descents.link(east, creole)
    return WWProject(project, None)

class TestEntries(unittest.TestCase):
    def setUp(self):
        self.ww = family()

    def test_entries_lists_the_lexicon(self):
        entries = self.ww.entries("Proto-Test")
        self.assertEqual([(e["form"], e["glosses"]) for e in entries], [("kata", ["dog"]), ("pisu", ["fish"])])
        json.dumps(entries)

    def test_entries_can_be_searched_and_filtered_by_gloss(self):
        self.assertEqual([e["form"] for e in self.ww.entries("Proto-Test", search="pis")], ["pisu"])
        self.assertEqual([e["form"] for e in self.ww.entries("Proto-Test", search="four-legged")], ["kata"])
        self.assertEqual([e["form"] for e in self.ww.entries("Proto-Test", gloss="Dog")], ["kata"])
        self.assertEqual(self.ww.entries("Proto-Test", gloss="cat"), [])

    def test_entry_by_gloss_has_its_definitions(self):
        dog = self.ww.entry("Proto-Test", "dog")
        self.assertEqual(dog["language"], "Proto-Test")
        self.assertEqual(dog["form"], "kata")
        self.assertEqual(dog["definitions"], [{"glosses": ["dog"], "terms": [], "description": "a four-legged friend"}])
        self.assertEqual(dog["etymons"], [])
        self.assertFalse(dog["inherited"])
        self.assertEqual(self.ww.entry("Proto-Test", dog["id"])["form"], "kata")

    def test_an_inherited_entry_has_its_etymon(self):
        dog = self.ww.entry("West", "dog")
        self.assertEqual(dog["form"], "kada")
        self.assertTrue(dog["inherited"])
        proto_dog = self.ww.entry("Proto-Test", "dog")
        self.assertEqual(dog["etymons"], [{"kind": "inherited", "language": "Proto-Test", "entry_id": proto_dog["id"], "form": "kata",
                                           "follows_source": False}])

    def test_a_gloss_that_matches_nothing_lists_the_glosses(self):
        with self.assertRaises(NotFound) as caught:
            self.ww.entry("Proto-Test", "cat")
        self.assertIn("dog", str(caught.exception))

    def test_a_gloss_on_several_entries_is_ambiguous(self):
        self.ww.add_entry("Proto-Test", "kita", ["dog"])
        with self.assertRaises(Ambiguous) as caught:
            self.ww.entry("Proto-Test", "dog")
        self.assertIn("kita", str(caught.exception))

class TestEditingEntries(unittest.TestCase):
    def setUp(self):
        self.ww = family()

    def test_add_entry_parses_the_form_against_the_inventory(self):
        result = self.ww.add_entry("Proto-Test", "sima", ["sun", "day"], "the bright one")
        self.assertEqual(result["form"], "sima")
        self.assertEqual(result["glosses"], ["sun", "day"])
        self.assertEqual(result["definitions"][0]["description"], "the bright one")
        # Adding to the parent leaves its daughters out of date.
        self.assertIn("West", result["out_of_date_languages"])

    def test_a_form_with_sounds_the_inventory_lacks_is_invalid(self):
        with self.assertRaises(Invalid) as caught:
            self.ww.add_entry("Proto-Test", "ʃima", ["sun"])
        self.assertIn("ʃ", str(caught.exception))
        self.assertEqual(len(self.ww.entries("Proto-Test")), 2)

    def test_an_entry_needs_a_gloss(self):
        with self.assertRaises(Invalid):
            self.ww.add_entry("Proto-Test", "sima", [])

    def test_set_entry_edits_a_hand_made_entry(self):
        self.ww.set_entry("Proto-Test", "fish", form="pasu", glosses=["fish", "eel"], description="from the river")
        fish = self.ww.entry("Proto-Test", "eel")
        self.assertEqual(fish["form"], "pasu")
        self.assertEqual(fish["definitions"][0], {"glosses": ["fish", "eel"], "terms": [], "description": "from the river"})

    def test_editing_an_inherited_entry_keeps_it_as_an_exception(self):
        self.ww.set_entry("West", "dog", form="kadu")
        self.ww.project.recalculate(self.ww.project.languages[1])
        dog = self.ww.entry("West", "dog")
        self.assertEqual(dog["form"], "kadu")
        self.assertTrue(dog["exception"])

    def test_remove_entry_removes_a_hand_made_entry(self):
        result = self.ww.remove_entry("East", "mother")
        self.assertEqual(result["removed"]["form"], "mama")
        self.assertEqual([e["glosses"] for e in self.ww.entries("East")], [["dog"], ["fish"]])

    def test_an_inherited_entry_cant_be_removed(self):
        with self.assertRaises(Invalid) as caught:
            self.ww.remove_entry("West", "dog")
        self.assertIn("Recalculat", str(caught.exception))

class TestBorrowingAndCompeting(unittest.TestCase):
    def setUp(self):
        self.ww = family()

    def test_borrow_makes_a_loanword(self):
        loan = self.ww.borrow("East", "mother", "West")
        self.assertEqual(loan["language"], "West")
        self.assertEqual(loan["form"], "mama")
        self.assertEqual(loan["etymons"][0]["kind"], "loanword")
        self.assertEqual(loan["etymons"][0]["language"], "East")
        self.assertFalse(loan["etymons"][0]["follows_source"])

    def test_borrow_can_follow_its_source(self):
        loan = self.ww.borrow("East", "mother", "West", follow_source=True)
        self.assertTrue(loan["etymons"][0]["follows_source"])

    def test_borrowing_into_its_own_language_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.borrow("East", "mother", "East")

    def test_pick_competing_settles_competing_forms(self):
        self.ww.project.recalculate(self.ww.project.languages[3])
        dog = self.ww.entry("Creole", "dog")
        self.assertEqual(sorted((c["parent"], c["form"]) for c in dog["competing"]), [("East", "gata"), ("West", "kada")])
        self.assertTrue(dog["unpicked"])
        picked = self.ww.pick_competing("Creole", "dog", "East")
        self.assertEqual(picked["form"], "gata")
        self.assertFalse(picked["unpicked"])

    def test_pick_competing_needs_competing_forms(self):
        self.ww.project.recalculate(self.ww.project.languages[3])
        with self.assertRaises(Invalid):
            self.ww.pick_competing("Creole", "mother", "East")

class TestFamilyOfAnEntry(unittest.TestCase):
    def setUp(self):
        self.ww = family()
        self.ww.borrow("West", "dog", "East")

    def test_descendants_follow_etymons_down_the_family(self):
        found = self.ww.descendants("Proto-Test", "dog")
        self.assertEqual(sorted((d["language"], d["form"], d["kind"]) for d in found),
                         [("East", "gata", "inherited"), ("East", "kada", "loanword"), ("West", "kada", "inherited")])
        loan = next(d for d in found if d["kind"] == "loanword")
        self.assertEqual(loan["from_language"], "West")
        self.assertEqual(loan["depth"], 2)

    def test_ancestry_follows_etymons_back_to_a_root(self):
        loan = next(e for e in self.ww.entries("East", gloss="dog") if e["etymons"][0]["kind"] == "loanword")
        chain = self.ww.ancestry("East", loan["id"])
        self.assertEqual([(step["language"], step["form"]) for step in chain], [("East", "kada"), ("West", "kada"), ("Proto-Test", "kata")])
        self.assertEqual([step["kind"] for step in chain], [None, "loanword", "inherited"])

if __name__ == "__main__":
    unittest.main()
