# test/test_wwapi_orthography.py

import json
import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from wwapi import Invalid, NotFound

class OrthographyCase(unittest.TestCase):
    """Sea, with /k t a i/ and the Entries kata "dog" and ti "water", and a Script, Sea Runes, with Graphemes ka, ta, a and i."""

    def setUp(self):
        self.ww = wwapi.new("Writing")
        self.ww.add_language("Sea")
        self.ww.set_phonemes("Sea", ["k", "t", "a", "i"])
        self.ww.add_entry("Sea", "kata", ["dog"])
        self.ww.add_entry("Sea", "ti", ["water"])
        self.ww.add_script("Sea Runes")
        for name in ("k", "t", "a", "i"):
            self.ww.add_grapheme("Sea Runes", name)

class TestOrthographies(OrthographyCase):
    def test_add_orthography_and_list_them(self):
        result = self.ww.add_orthography("Sea", "Runic", "Sea Runes", "alphabet")
        self.assertEqual({k: result[k] for k in ("name", "language", "script", "type", "rules", "entry_rules", "primary")},
                         {"name": "Runic", "language": "Sea", "script": "Sea Runes", "type": "alphabet", "rules": 0, "entry_rules": 0, "primary": True})
        self.ww.add_orthography("Sea", "Second", "Sea Runes", primary=True)
        self.assertEqual([(o["name"], o["primary"]) for o in self.ww.orthographies("Sea")], [("Runic", False), ("Second", True)])
        self.assertEqual(self.ww.language("Sea")["orthographies"], ["Runic", "Second"])
        json.dumps(self.ww.orthographies("Sea"))

    def test_an_unknown_type_lists_the_types(self):
        with self.assertRaises(Invalid) as caught:
            self.ww.add_orthography("Sea", "Runic", "Sea Runes", "pictures")
        self.assertIn("logography", str(caught.exception))

    def test_an_unknown_script_lists_the_scripts(self):
        with self.assertRaises(NotFound) as caught:
            self.ww.add_orthography("Sea", "Runic", "Moon Runes")
        self.assertIn("Sea Runes", str(caught.exception))

class TestSpelling(OrthographyCase):
    def setUp(self):
        super().setUp()
        self.ww.add_orthography("Sea", "Runic", "Sea Runes")
        for symbol in ("k", "t", "a"):
            self.ww.add_spelling_rule("Sea", "Runic", symbol, [symbol])

    def test_spell_a_form(self):
        spelling = self.ww.spell("Sea", "Runic", form="kata")
        self.assertTrue(spelling["complete"])
        self.assertEqual(spelling["grapheme_names"], ["k", "a", "t", "a"])
        self.assertEqual(spelling["text"], "\ue000\ue002\ue001\ue002")
        self.assertEqual(spelling["gaps"], [])

    def test_a_phoneme_with_no_rule_is_a_gap(self):
        spelling = self.ww.spell("Sea", "Runic", entry="water")
        self.assertFalse(spelling["complete"])
        self.assertEqual(spelling["gaps"], ["i"])
        self.assertEqual(spelling["text"], "\ue001?")

    def test_spell_needs_a_form_or_an_entry(self):
        with self.assertRaises(Invalid):
            self.ww.spell("Sea", "Runic")

    def test_a_rule_with_a_context(self):
        # Before i, t is written k.
        self.ww.add_spelling_rule("Sea", "Runic", "i", ["i"])
        rule = self.ww.add_spelling_rule("Sea", "Runic", "t", ["k"], after="i")
        self.assertEqual(rule["after"], "i")
        self.assertEqual(self.ww.spell("Sea", "Runic", entry="water")["grapheme_names"], ["k", "i"])

    def test_a_rule_with_graphemes_from_another_script_is_invalid(self):
        self.ww.add_script("Other")
        self.ww.add_grapheme("Other", "o")
        with self.assertRaises(NotFound):
            self.ww.add_spelling_rule("Sea", "Runic", "i", ["o"])

    def test_a_syllable_rule(self):
        rule = self.ww.add_spelling_rule("Sea", "Runic", ["t", "i"], ["t"], unit="syllable")
        self.assertEqual(rule["unit"], "syllable")
        self.assertEqual(self.ww.orthographies("Sea")[0]["rules"], 4)

    def test_an_entry_spelling_is_a_logogram(self):
        self.ww.add_grapheme("Sea Runes", "dog-sign")
        result = self.ww.add_entry_spelling("Sea", "Runic", "dog", ["dog-sign"])
        self.assertEqual(result["entry_rules"], 1)
        self.assertEqual(self.ww.spell("Sea", "Runic", entry="dog")["grapheme_names"], ["dog-sign"])

class TestSeedingAndScriptChange(OrthographyCase):
    def setUp(self):
        super().setUp()
        self.ww.add_script("Glyphs")
        self.ww.add_orthography("Sea", "Pictures", "Glyphs", "logography")

    def test_seed_logography_adds_a_grapheme_and_rule_per_entry(self):
        result = self.ww.seed_logography("Sea", "Pictures")
        self.assertEqual([(s["gloss"], s["grapheme"]) for s in result["seeded"]], [("dog", "dog"), ("water", "water")])
        self.assertEqual([g["name"] for g in self.ww.graphemes("Glyphs")], ["dog", "water"])
        self.assertEqual(self.ww.spell("Sea", "Pictures", entry="water")["grapheme_names"], ["water"])
        # Seeding again adds nothing.
        self.assertEqual(self.ww.seed_logography("Sea", "Pictures")["seeded"], [])

    def test_move_orthography_is_a_script_change(self):
        self.ww.seed_logography("Sea", "Pictures")
        self.ww.add_script("New Glyphs")
        result = self.ww.move_orthography("Sea", "Pictures", "New Glyphs")
        self.assertEqual(result["moved"], ["dog", "water"])
        self.assertEqual(self.ww.orthographies("Sea")[0]["script"], "New Glyphs")
        self.assertEqual([g["name"] for g in self.ww.graphemes("New Glyphs")], ["dog", "water"])
        self.assertEqual(self.ww.graphemes("Glyphs"), [])
        self.assertTrue(self.ww.spell("Sea", "Pictures", entry="dog")["complete"])

if __name__ == "__main__":
    unittest.main()
