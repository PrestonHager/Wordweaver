# test/test_wwapi_changes.py

import json
import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from wwapi import Invalid, NotFound

def family() -> wwapi.WWProject:
    """Proto-Test *kata "dog" and *pisu "fish", with a daughter Test that has no Changes yet and hasn't been Recalculated."""
    ww = wwapi.new("Family")
    ww.add_language("Proto-Test", "proto-language")
    ww.set_phonemes("Proto-Test", ["p", "t", "k", "g", "d", "s", "a", "i", "u"])
    ww.add_entry("Proto-Test", "kata", ["dog"])
    ww.add_entry("Proto-Test", "pisu", ["fish"])
    ww.add_daughter("Proto-Test", "Test")
    return ww

class TestEditingChanges(unittest.TestCase):
    def setUp(self):
        self.ww = family()

    def test_add_sound_change_puts_it_on_the_link(self):
        result = self.ww.add_sound_change("Proto-Test", "Test", "t > d / V_V", name="Voicing", description="t voices between vowels")
        self.assertEqual(result["index"], 0)
        self.assertEqual(result["kind"], "sound")
        self.assertEqual(result["notation"], "t > d / V_V")
        self.assertEqual(result["name"], "Voicing")
        self.assertTrue(result["on"])
        self.assertEqual(result["out_of_date_languages"], ["Test"])
        json.dumps(result)

    def test_notation_that_cant_be_read_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.add_sound_change("Proto-Test", "Test", "t >")
        self.assertEqual(self.ww.changes("Proto-Test", "Test"), [])

    def test_a_change_can_go_at_an_index(self):
        self.ww.add_sound_change("Proto-Test", "Test", "t > d")
        self.ww.add_sound_change("Proto-Test", "Test", "k > g", index=0)
        self.assertEqual([c["notation"] for c in self.ww.changes("Proto-Test", "Test")], ["k > g", "t > d"])

    def test_set_change_edits_it(self):
        self.ww.add_sound_change("Proto-Test", "Test", "t > d")
        self.ww.set_change("Proto-Test", "Test", 0, notation="t > s", name="Assibilation", description="t hisses", on=False)
        change = self.ww.changes("Proto-Test", "Test")[0]
        self.assertEqual((change["notation"], change["name"], change["description"], change["on"]), ("t > s", "Assibilation", "t hisses", False))

    def test_set_change_with_bad_notation_leaves_it_alone(self):
        self.ww.add_sound_change("Proto-Test", "Test", "t > d", name="Voicing")
        with self.assertRaises(Invalid):
            self.ww.set_change("Proto-Test", "Test", 0, notation="t >", name="Broken")
        change = self.ww.changes("Proto-Test", "Test")[0]
        self.assertEqual((change["notation"], change["name"]), ("t > d", "Voicing"))

    def test_an_index_off_the_end_lists_the_changes(self):
        self.ww.add_sound_change("Proto-Test", "Test", "t > d")
        with self.assertRaises(NotFound) as caught:
            self.ww.set_change("Proto-Test", "Test", 3, on=False)
        self.assertIn("t > d", str(caught.exception))

    def test_move_and_remove_a_change(self):
        for notation in ("t > d", "k > g", "s > t"):
            self.ww.add_sound_change("Proto-Test", "Test", notation)
        self.ww.move_change("Proto-Test", "Test", 2, 0)
        self.assertEqual([c["notation"] for c in self.ww.changes("Proto-Test", "Test")], ["s > t", "t > d", "k > g"])
        self.ww.remove_change("Proto-Test", "Test", 1)
        self.assertEqual([c["notation"] for c in self.ww.changes("Proto-Test", "Test")], ["s > t", "k > g"])

    def test_stages_go_between_changes(self):
        self.ww.add_sound_change("Proto-Test", "Test", "t > d")
        self.ww.add_sound_change("Proto-Test", "Test", "k > g")
        self.ww.add_stage("Proto-Test", "Test", "Middle Test", 1)
        link = self.ww.links("Test")[0]
        self.assertEqual([(s["name"], s["position"]) for s in link["stages"]], [("Middle Test", 1)])
        with self.assertRaises(Invalid):
            self.ww.add_stage("Proto-Test", "Test", " ")

    def test_links_lists_every_link_or_the_ones_into_a_daughter(self):
        self.ww.add_daughter("Proto-Test", "Other")
        self.assertEqual([(l["parent"], l["daughter"]) for l in self.ww.links()], [("Proto-Test", "Test"), ("Proto-Test", "Other")])
        self.assertEqual([l["daughter"] for l in self.ww.links("Other")], ["Other"])

    def test_changes_need_a_link(self):
        with self.assertRaises(NotFound):
            self.ww.changes("Test", "Proto-Test")

class TestPreviewAndTrace(unittest.TestCase):
    def setUp(self):
        self.ww = family()
        self.ww.add_sound_change("Proto-Test", "Test", "t > d / V_V")

    def test_preview_a_change_on_the_link(self):
        rows = self.ww.preview("Proto-Test", "Test", 0)
        dog = self.ww.entry("Proto-Test", "dog")
        self.assertEqual(rows, [{"entry_id": dog["id"], "gloss": "dog", "before": "kata", "after": "kada", "problem": None}])
        # From the CLI, an index comes as digits.
        self.assertEqual(self.ww.preview("Proto-Test", "Test", "0"), rows)

    def test_preview_notation_that_isnt_on_the_link_yet(self):
        rows = self.ww.preview("Proto-Test", "Test", "s > t")
        self.assertEqual([(r["before"], r["after"]) for r in rows], [("pisu", "pitu")])
        # Nothing was added.
        self.assertEqual(len(self.ww.changes("Proto-Test", "Test")), 1)

    def test_preview_bad_notation_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.preview("Proto-Test", "Test", "s >")

    def test_trace_steps_an_entry_through_the_link(self):
        self.ww.add_sound_change("Proto-Test", "Test", "k > g")
        self.ww.add_sound_change("Proto-Test", "Test", "s > t")
        trace = self.ww.trace("Proto-Test", "Test", "dog")
        self.assertEqual(trace["start"], "kata")
        self.assertEqual(trace["end"], "gada")
        self.assertEqual([(s["change"], s["form"], s["changed"]) for s in trace["steps"]],
                         [("t > d / V_V", "kada", True), ("k > g", "gada", True), ("s > t", "gada", False)])

class TestRecalculate(unittest.TestCase):
    def setUp(self):
        self.ww = family()
        self.ww.add_sound_change("Proto-Test", "Test", "t > d / V_V")
        self.ww.add_daughter("Test", "Granddaughter")
        self.ww.add_sound_change("Test", "Granddaughter", "k > g")

    def test_recalculate_one_language(self):
        result = self.ww.recalculate("Test")
        report = result["languages"][0]
        self.assertEqual(report["language"], "Test")
        self.assertEqual(sorted((e["form"], e["glosses"][0]) for e in report["added"]), [("kada", "dog"), ("pisu", "fish")])
        self.assertEqual(self.ww.entry("Test", "dog")["form"], "kada")
        # The granddaughter's parent changed, so it's out of date now.
        self.assertEqual(result["out_of_date_languages"], ["Granddaughter"])

    def test_recalculate_everything_goes_in_family_order(self):
        result = self.ww.recalculate()
        self.assertEqual([r["language"] for r in result["languages"]], ["Test", "Granddaughter"])
        self.assertEqual(self.ww.entry("Granddaughter", "dog")["form"], "gada")
        self.assertEqual(result["out_of_date_languages"], [])
        self.assertEqual(self.ww.recalculate()["languages"], [])

    def test_recalculating_a_parent_brings_its_up_to_date_daughters_along(self):
        self.ww.recalculate()
        self.ww.add_entry("Proto-Test", "kisu", ["moon"])
        # Only Test is out of date, but Recalculating it puts the Granddaughter out of date, so it goes too.
        self.assertEqual(self.ww.summary()["out_of_date"], ["Test"])
        self.assertEqual([r["language"] for r in self.ww.recalculate()["languages"]], ["Test", "Granddaughter"])
        self.assertEqual(self.ww.entry("Granddaughter", "moon")["form"], "gisu")

    def test_a_second_recalculation_reports_what_changed(self):
        self.ww.recalculate()
        self.ww.set_change("Proto-Test", "Test", 0, notation="t > s / V_V")
        report = self.ww.recalculate("Test")["languages"][0]
        self.assertEqual([(c["gloss"], c["before"], c["after"]) for c in report["changed"]], [("dog", "kada", "kasa")])

    def test_check_lists_the_forms_that_dont_match(self):
        self.ww.recalculate()
        self.assertEqual(self.ww.check([{"language": "Test", "gloss": "dog", "form": "kada"}])["failures"], [])
        failures = self.ww.check([{"language": "Granddaughter", "gloss": "dog", "form": "kada"},
                                  {"language": "Test", "gloss": "cat", "form": "kata"}])["failures"]
        self.assertEqual(failures[0], {"language": "Granddaughter", "gloss": "dog", "expected": "kada", "actual": ["gada"]})
        self.assertEqual(failures[1]["actual"], [])

    def test_check_needs_language_gloss_and_form(self):
        with self.assertRaises(Invalid):
            self.ww.check([{"language": "Test", "gloss": "dog"}])

if __name__ == "__main__":
    unittest.main()
