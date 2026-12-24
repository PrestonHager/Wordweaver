# test/test_wwapi_exports.py

import csv
import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from wwapi import Invalid

class TestExports(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ww = wwapi.new("Exports")
        self.ww.add_language("Sea", description="Spoken on the coast")
        self.ww.set_phonemes("Sea", ["k", "t", "a", "i"])
        self.ww.add_entry("Sea", "kata", ["dog"])
        self.ww.add_entry("Sea", "ti", ["water"])

    def tearDown(self):
        self.temp_dir.cleanup()

    def file(self, name: str) -> str:
        return path.join(self.temp_dir.name, name)

    def test_lexicon_csv_has_a_row_per_definition(self):
        result = self.ww.export_lexicon_csv("Sea", self.file("sea.csv"))
        self.assertEqual(result["rows"], 2)
        with open(self.file("sea.csv"), encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        self.assertIn("kata", rows[1])
        self.assertIn("water", [cell for row in rows for cell in row])

    def test_a_file_that_cant_be_written_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.export_lexicon_csv("Sea", self.file("no/such/folder/sea.csv"))

    def test_dictionary_pdf(self):
        result = self.ww.export_dictionary_pdf("Sea", self.file("sea.pdf"))
        with open(self.file("sea.pdf"), "rb") as file:
            self.assertEqual(file.read(5), b"%PDF-")
        self.assertGreater(result["bytes"], 0)

    def test_dictionary_needs_a_direction(self):
        with self.assertRaises(Invalid):
            self.ww.export_dictionary_pdf("Sea", self.file("sea.pdf"), conlang_to_native=False, native_to_conlang=False)

    def test_grammar_sketch_pdf(self):
        self.ww.export_grammar_sketch_pdf("Sea", self.file("sketch.pdf"))
        with open(self.file("sketch.pdf"), "rb") as file:
            self.assertEqual(file.read(5), b"%PDF-")

    def test_font_has_the_drawn_graphemes(self):
        from fontTools.ttLib import TTFont
        self.ww.add_script("Sea Runes")
        self.ww.add_grapheme("Sea Runes", "ta")
        self.ww.add_grapheme("Sea Runes", "ki")
        self.ww.draw_glyph("Sea Runes", "ta", [[[100, 700], [500, 700]], [[300, 700], [300, 0]]])
        result = self.ww.export_font("Sea Runes", self.file("runes.ttf"))
        self.assertEqual(result["left_out"], ["ki"])
        self.assertTrue(path.exists(result["instructions"]))
        cmap = TTFont(result["path"]).getBestCmap() or {}
        self.assertIn(0xE000, cmap)
        self.assertNotIn(0xE001, cmap)

if __name__ == "__main__":
    unittest.main()
