# test/test_wwapi_docs.py

import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi

def family() -> wwapi.WWProject:
    """Proto-Sea *kata "dog" and *pisu "fish". Sea voices t between vowels, and Island, below Sea, voices k. There's a Script with one drawn Grapheme."""
    ww = wwapi.new("Family")
    ww.add_language("Proto-Sea", "proto-language", "Spoken on the coast")
    ww.set_phonemes("Proto-Sea", ["p", "t", "k", "g", "d", "s", "a", "i", "u"])
    ww.set_language("Proto-Sea", stress="penultimate")
    ww.add_syllable_structure("Proto-Sea", "(C)V")
    ww.add_entry("Proto-Sea", "kata", ["dog"])
    ww.add_entry("Proto-Sea", "pisu", ["fish"])
    ww.add_daughter("Proto-Sea", "Sea")
    ww.add_sound_change("Proto-Sea", "Sea", "t > d / V_V", name="Voicing", description="t voices between vowels")
    ww.add_daughter("Sea", "Island")
    ww.add_sound_change("Sea", "Island", "k > g")
    ww.recalculate()
    ww.add_script("Sea Runes")
    ww.add_grapheme("Sea Runes", "ta")
    ww.add_grapheme("Sea Runes", "ki")
    ww.draw_glyph("Sea Runes", "ta", [[[100, 700], [500, 700]], [[300, 700], [300, 0]]])
    return ww

class TestDocs(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = path.join(self.temp_dir.name, "docs")
        self.ww = family()
        self.result = self.ww.docs(self.folder)

    def tearDown(self):
        self.temp_dir.cleanup()

    def read(self, name: str) -> str:
        with open(path.join(self.folder, name), encoding="utf-8") as file:
            return file.read()

    def test_it_lists_the_files_it_wrote(self):
        self.assertEqual(sorted(self.result["files"]), sorted([
            "index.md", "family-tree.md",
            "languages/proto-sea.md", "languages/sea.md", "languages/island.md",
            "links/proto-sea--sea.md", "links/sea--island.md",
            "derivations/proto-sea.md",
            "scripts/sea-runes.md", "scripts/sea-runes.svg",
        ]))
        for name in self.result["files"]:
            self.assertTrue(path.exists(path.join(self.folder, name)), name)

    def test_the_index_links_every_page(self):
        index = self.read("index.md")
        self.assertIn("# Family", index)
        for link in ("languages/proto-sea.md", "links/sea--island.md", "family-tree.md", "derivations/proto-sea.md", "scripts/sea-runes.md"):
            self.assertIn(f"({link})", index)

    def test_a_language_page_has_its_sounds_and_lexicon(self):
        page = self.read("languages/proto-sea.md")
        self.assertIn("# Proto-Sea", page)
        self.assertIn("Spoken on the coast", page)
        self.assertIn("penultimate", page)
        self.assertIn("(C)V", page)
        self.assertIn("| kata | dog |", page)
        self.assertIn("[Sea](sea.md)", page)

    def test_a_link_page_has_its_changes_in_order(self):
        page = self.read("links/proto-sea--sea.md")
        self.assertIn("# Proto-Sea > Sea", page)
        self.assertIn("| 1 | Voicing | `t > d / V_V` | t voices between vowels |", page)

    def test_the_family_tree_is_mermaid(self):
        page = self.read("family-tree.md")
        self.assertIn("```mermaid", page)
        self.assertIn("graph TD", page)

    def test_derivation_tables_follow_each_root_entry_down(self):
        page = self.read("derivations/proto-sea.md")
        self.assertIn("| Proto-Sea | Sea | Island |", page)
        self.assertIn("| dog | kata | kada | gada |", page)
        self.assertIn("| fish | pisu | pisu | pisu |", page)

    def test_script_sheets_draw_the_graphemes(self):
        page = self.read("scripts/sea-runes.md")
        self.assertIn("![Sea Runes](sea-runes.svg)", page)
        self.assertIn("| ta | U+E000 | yes |", page)
        self.assertIn("| ki | U+E001 | no |", page)
        sheet = ET.parse(path.join(self.folder, "scripts/sea-runes.svg")).getroot()
        self.assertEqual(len([e for e in sheet.iter() if e.tag.endswith("path")]), 1)

    def test_running_it_again_gives_the_same_files(self):
        before = {name: self.read(name) for name in self.result["files"]}
        again = self.ww.docs(self.folder)
        self.assertEqual({name: self.read(name) for name in again["files"]}, before)

    def test_running_it_again_drops_pages_that_are_gone_but_keeps_other_files(self):
        for name in ("notes.md", "languages/my-notes.md"):
            with open(path.join(self.folder, name), "w", encoding="utf-8") as file:
                file.write("my notes")
        self.ww.set_language("Island", rename="Isle")
        self.ww.docs(self.folder)
        self.assertFalse(path.exists(path.join(self.folder, "languages/island.md")))
        self.assertTrue(path.exists(path.join(self.folder, "languages/isle.md")))
        self.assertTrue(path.exists(path.join(self.folder, "notes.md")))
        self.assertTrue(path.exists(path.join(self.folder, "languages/my-notes.md")))

    def test_names_that_make_the_same_file_name_get_their_ids(self):
        self.ww.add_language("Sea!")
        files = self.ww.docs(self.folder)["files"]
        sea_bang = next(language for language in self.ww.languages() if language["name"] == "Sea!")
        self.assertIn(f"languages/sea-{sea_bang['id']}.md", files)
        self.assertIn("languages/sea.md", files)
        self.assertEqual(len(os.listdir(path.join(self.folder, "languages"))), 4)

    def test_it_never_removes_files_outside_the_folder(self):
        outside = path.join(self.temp_dir.name, "keep.md")
        with open(outside, "w", encoding="utf-8") as file:
            file.write("keep")
        with open(path.join(self.folder, ".wordweaver-docs"), "a", encoding="utf-8") as file:
            file.write("../keep.md\n")
        self.ww.docs(self.folder)
        self.assertTrue(path.exists(outside))

class TestDocsWithDescriptors(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = path.join(self.temp_dir.name, "docs")
        self.ww = family()
        self.ww.set_language("Proto-Sea", descriptors=[{"name": "Era", "value": "Bronze Age"}, {"name": "Region", "value": "The coast"}])
        self.ww.set_language("Sea", descriptors=[{"name": "Era", "value": "Iron Age"}])
        self.ww.set_language("Island", descriptors=[{"name": "Era", "value": "Iron Age"}])
        self.ww.set_script("Sea Runes", descriptors=[{"name": "Era", "value": "Iron Age"}])
        self.ww.add_script("Pictures")
        self.ww.add_grapheme("Pictures", "road")
        self.ww.set_source("Sea Runes", "ta", "road", "Pictures")

    def tearDown(self):
        self.temp_dir.cleanup()

    def read(self, name: str) -> str:
        with open(path.join(self.folder, name), encoding="utf-8") as file:
            return file.read()

    def test_pages_show_the_descriptors(self):
        self.ww.docs(self.folder)
        page = self.read("languages/proto-sea.md")
        self.assertIn("Spoken on the coast", page)
        self.assertIn("| Era | Bronze Age |", page)
        self.assertLess(page.index("| Era |"), page.index("| Region |"))
        self.assertIn("| Era | Iron Age |", self.read("scripts/sea-runes.md"))

    def test_script_sheets_show_each_graphemes_source(self):
        self.ww.docs(self.folder)
        self.assertIn("| ta | U+E000 | yes | road (Pictures) |", self.read("scripts/sea-runes.md"))

    def test_the_index_can_group_languages_by_a_descriptor(self):
        self.ww.add_language("Hills")
        self.ww.docs(self.folder, group_by="era")
        index = self.read("index.md")
        bronze, iron, other = index.index("### Bronze Age"), index.index("### Iron Age"), index.index("### No Era")
        self.assertLess(bronze, index.index("[Proto-Sea]"))
        self.assertLess(iron, index.index("[Sea]"))
        self.assertLess(iron, index.index("[Island]"))
        self.assertLess(other, index.index("[Hills]"))
        # Groups go in the order their first Language comes, with the ones without it last.
        self.assertLess(bronze, iron)
        self.assertLess(iron, other)
        # Scripts are grouped the same way.
        self.assertLess(index.index("### Iron Age", index.index("## Scripts")), index.index("[Sea Runes]"))

if __name__ == "__main__":
    unittest.main()
