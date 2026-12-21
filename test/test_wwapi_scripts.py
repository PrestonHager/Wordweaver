# test/test_wwapi_scripts.py

import json
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from wwapi import Invalid, NotFound

# Two strokes on the 1000-unit em grid: a T.
TEE = [[[100, 700], [500, 700]], [[300, 700], [300, 0]]]

class ScriptsCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ww = wwapi.new("Writing")
        self.ww.add_script("Sea Runes", "right-to-left")

    def tearDown(self):
        self.temp_dir.cleanup()

class TestScripts(ScriptsCase):
    def test_add_script_and_list_them(self):
        scripts = self.ww.scripts()
        self.assertEqual(len(scripts), 1)
        self.assertEqual({k: scripts[0][k] for k in ("name", "direction", "graphemes", "drawn")},
                         {"name": "Sea Runes", "direction": "right-to-left", "graphemes": 0, "drawn": 0})
        self.assertEqual(self.ww.summary()["scripts"], ["Sea Runes"])
        json.dumps(scripts)

    def test_an_unknown_direction_lists_the_directions(self):
        with self.assertRaises(Invalid) as caught:
            self.ww.add_script("Spiral", "spiral")
        self.assertIn("top-to-bottom", str(caught.exception))

    def test_graphemes_get_a_private_use_code_point_when_none_is_given(self):
        ka = self.ww.add_grapheme("Sea Runes", "ka")
        self.assertEqual(ka["name"], "ka")
        self.assertEqual(ka["code_point"], "U+E000")
        self.assertFalse(ka["drawn"])
        a = self.ww.add_grapheme("Sea Runes", "a", "U+0061")
        self.assertEqual(a["code_point"], "U+0061")
        self.assertEqual([g["name"] for g in self.ww.graphemes("Sea Runes")], ["ka", "a"])

    def test_a_code_point_another_grapheme_has_is_invalid(self):
        self.ww.add_grapheme("Sea Runes", "a", "a")
        with self.assertRaises(Invalid):
            self.ww.add_grapheme("Sea Runes", "alpha", "a")

    def test_a_source_grapheme_goes_in_the_name_for_now(self):
        ka = self.ww.add_grapheme("Sea Runes", "ka", source="road")
        self.assertEqual(ka["name"], "ka ← road")
        self.assertEqual(ka["source"], "road")
        self.assertEqual(self.ww.graphemes("Sea Runes")[0]["source"], "road")

class TestGlyphs(ScriptsCase):
    def setUp(self):
        super().setUp()
        self.ww.add_grapheme("Sea Runes", "ta")

    def test_draw_glyph_fits_pen_strokes(self):
        result = self.ww.draw_glyph("Sea Runes", "ta", TEE, width=80)
        self.assertTrue(result["drawn"])
        glyph = self.ww.glyph("Sea Runes", "ta")
        self.assertEqual(glyph["strokes"], [{"points": [[100, 700], [500, 700]], "width": 80}, {"points": [[300, 700], [300, 0]], "width": 80}])
        self.assertTrue(glyph["contours"])
        self.assertTrue(glyph["svg_path"].startswith("M"))
        self.assertGreater(glyph["advance_width"], 0)
        self.assertEqual(self.ww.scripts()[0]["drawn"], 1)
        json.dumps(glyph)

    def test_a_grapheme_without_a_glyph_has_none(self):
        self.assertEqual(self.ww.glyph("Sea Runes", "ta"), {"script": "Sea Runes", "grapheme": "ta", "drawn": False})

    def test_strokes_off_the_em_grid_are_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.draw_glyph("Sea Runes", "ta", [[[0, 0], [99999, 0]]])

    def test_a_missing_grapheme_lists_the_graphemes(self):
        with self.assertRaises(NotFound) as caught:
            self.ww.glyph("Sea Runes", "zo")
        self.assertIn("ta", str(caught.exception))

    def test_render_svg_draws_the_glyphs(self):
        self.ww.draw_glyph("Sea Runes", "ta", TEE)
        file = path.join(self.temp_dir.name, "ta.svg")
        result = self.ww.render("Sea Runes", ["ta", "ta"], file, size=48)
        self.assertEqual(result["glyphs"], 2)
        self.assertEqual(result["missing"], [])
        root = ET.parse(file).getroot()
        self.assertTrue(root.tag.endswith("svg"))
        self.assertEqual(root.get("height"), "48")
        self.assertEqual(len([e for e in root.iter() if e.tag.endswith("path")]), 2)

    def test_render_text_by_its_code_points_and_list_what_isnt_drawn(self):
        self.ww.draw_glyph("Sea Runes", "ta", TEE)
        self.ww.add_grapheme("Sea Runes", "ki")
        text = "\ue000\ue001"
        result = self.ww.render("Sea Runes", text, path.join(self.temp_dir.name, "text.svg"))
        self.assertEqual(result["glyphs"], 1)
        self.assertEqual(result["missing"], ["ki"])

    def test_render_png(self):
        self.ww.draw_glyph("Sea Runes", "ta", TEE)
        file = path.join(self.temp_dir.name, "ta.png")
        self.ww.render("Sea Runes", ["ta"], file, size=32)
        with open(file, "rb") as png:
            self.assertEqual(png.read(8), b"\x89PNG\r\n\x1a\n")
        self.assertGreater(os.path.getsize(file), 0)

    def test_render_refuses_other_file_types(self):
        with self.assertRaises(Invalid):
            self.ww.render("Sea Runes", ["ta"], path.join(self.temp_dir.name, "ta.gif"))

if __name__ == "__main__":
    unittest.main()
