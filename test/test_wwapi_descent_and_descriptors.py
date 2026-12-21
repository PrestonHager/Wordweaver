# test/test_wwapi_descent_and_descriptors.py

import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from wwapi import Invalid, NotFound

T = [[[100, 700], [500, 700]], [[300, 700], [300, 0]]]

class TestDescriptors(unittest.TestCase):
    def setUp(self):
        self.ww = wwapi.new("World")
        self.ww.add_language("Sea", description="Spoken on the coast")

    def test_set_a_languages_descriptors(self):
        result = self.ww.set_language("Sea", descriptors=[{"name": "Era", "value": "Bronze Age"}, {"name": "Region", "value": "The coast"}])
        self.assertEqual(result["descriptors"], [{"name": "Era", "value": "Bronze Age"}, {"name": "Region", "value": "The coast"}])
        # The description is its own thing, and stays.
        self.assertEqual(result["description"], "Spoken on the coast")
        # Giving them again replaces them all, in the new order.
        self.ww.set_language("Sea", descriptors=[{"name": "Region", "value": "Islands"}])
        self.assertEqual(self.ww.language("Sea")["descriptors"], [{"name": "Region", "value": "Islands"}])
        self.assertEqual(self.ww.set_language("Sea", descriptors=[])["descriptors"], [])

    def test_bad_descriptors_are_invalid_and_change_nothing(self):
        self.ww.set_language("Sea", descriptors=[{"name": "Era", "value": "Bronze Age"}])
        for bad in ([{"name": "Era"}, {"name": "era"}], [{"value": "x"}], [{"name": ""}], [{"name": "Era", "colour": "red"}]):
            with self.assertRaises(Invalid, msg=bad):
                self.ww.set_language("Sea", descriptors=bad)
        self.assertEqual(self.ww.language("Sea")["descriptors"], [{"name": "Era", "value": "Bronze Age"}])

    def test_scripts_have_them_too(self):
        script = self.ww.add_script("Runes", descriptors=[{"name": "Era", "value": "Iron Age"}])
        self.assertEqual(script["descriptors"], [{"name": "Era", "value": "Iron Age"}])
        result = self.ww.set_script("Runes", rename="Old Runes", direction="right-to-left", descriptors=[{"name": "Region", "value": "North"}])
        self.assertEqual((result["name"], result["direction"], result["descriptors"]), ("Old Runes", "right-to-left", [{"name": "Region", "value": "North"}]))
        self.ww.add_script("Pictures")
        with self.assertRaises(Invalid):
            self.ww.set_script("Pictures", rename="old runes")
        # A failed call changes nothing.
        with self.assertRaises(Invalid):
            self.ww.set_script("Old Runes", rename="  ", descriptors=[{"name": "Era", "value": "Late"}])
        self.assertEqual(self.ww.script("Old Runes")["descriptors"], [{"name": "Region", "value": "North"}])

class TestScriptDescent(unittest.TestCase):
    def setUp(self):
        self.ww = wwapi.new("World")
        self.ww.add_script("Pictures")
        self.ww.add_script("Runes")
        self.ww.add_grapheme("Pictures", "road")
        self.ww.draw_glyph("Pictures", "road", T)

    def test_a_grapheme_names_its_source_in_any_script(self):
        ka = self.ww.add_grapheme("Runes", "ka", source="road", source_script="Pictures")
        self.assertEqual(ka["name"], "ka")
        self.assertEqual(ka["source"], {"id": ka["source"]["id"], "script": "Pictures", "name": "road"})
        # Without source_script, the source is in the same Script.
        ki = self.ww.add_grapheme("Runes", "ki", source="ka")
        self.assertEqual(ki["source"]["name"], "ka")
        history = self.ww.script_descent("Runes", "ki")
        self.assertEqual([(g["script"], g["name"]) for g in history["chain"]], [("Runes", "ka"), ("Pictures", "road")])
        self.assertEqual([g["name"] for g in self.ww.script_descent("Pictures", "road")["evolved_into"]], ["ka"])

    def test_set_and_clear_a_source(self):
        self.ww.add_grapheme("Runes", "ka")
        self.assertIsNone(self.ww.graphemes("Runes")[0]["source"])
        self.assertEqual(self.ww.set_source("Runes", "ka", "road", "Pictures")["source"]["name"], "road")
        self.assertIsNone(self.ww.set_source("Runes", "ka", None)["source"])
        with self.assertRaises(NotFound):
            self.ww.set_source("Runes", "ka", "river", "Pictures")

    def test_a_loop_is_invalid(self):
        self.ww.add_grapheme("Runes", "ka", source="road", source_script="Pictures")
        with self.assertRaises(Invalid):
            self.ww.set_source("Pictures", "road", "ka", "Runes")

    def test_derive_a_glyph_from_its_source(self):
        self.ww.add_grapheme("Runes", "ka", source="road", source_script="Pictures")
        result = self.ww.derive_glyph("Runes", "ka", ["drop_strokes 1", "rotate 90"])
        self.assertTrue(result["drawn"])
        glyph = self.ww.glyph("Runes", "ka")
        self.assertTrue(glyph["freehand"])
        self.assertEqual(len(glyph["strokes"]), 1)
        # The stem, turned on its side.
        self.assertEqual(sorted(glyph["strokes"][0]["points"]), [[-50, 350], [650, 350]])

    def test_derive_from_another_grapheme_or_with_bad_steps(self):
        self.ww.add_grapheme("Runes", "ka")
        with self.assertRaises(Invalid) as caught:
            self.ww.derive_glyph("Runes", "ka", ["mirror"])
        self.assertIn("source", str(caught.exception))
        self.ww.derive_glyph("Runes", "ka", ["mirror"], source="road", source_script="Pictures")
        self.assertTrue(self.ww.glyph("Runes", "ka")["drawn"])
        with self.assertRaises(Invalid):
            self.ww.derive_glyph("Runes", "ka", ["spin 90"], source="road", source_script="Pictures")

    def test_sources_survive_saving(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            file = path.join(folder, "world.wwproj")
            ww = wwapi.new("World", file)
            ww.add_script("Pictures")
            ww.add_grapheme("Pictures", "road")
            ww.add_grapheme("Pictures", "path", source="road")
            ww.save()
            self.assertEqual(wwapi.open(file).graphemes("Pictures")[1]["source"]["name"], "road")

if __name__ == "__main__":
    unittest.main()
