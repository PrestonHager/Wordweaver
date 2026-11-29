# test/test_keyboard_layouts.py

import re
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from keyboard import KEY_ROWS, KEYS, Layer, key
from keyboard_export import KEYBOARD_FORMATS, export_keylayout, file_stem
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

def snapshot(project: Project) -> list:
    # Every Script's Keyboard Layout, as names and (key, layer, Grapheme ID) triples.
    return [(s.id, s.keyboard_layout.name, [(m.key.name, m.layer, m.grapheme.id) for m in s.keyboard_layout]) for s in project.scripts]

def parse_keylayout(data: bytes) -> ElementTree.Element:
    """Parse a .keylayout with Python's standard XML parser.

    The file is XML 1.1, like macOS's own, since it has references to control characters (like &#x0008; for Delete)
    that XML 1.0 doesn't allow. Python's parser only reads 1.0, so the declaration is read as 1.0 and each of those
    references is swapped for its Control Pictures symbol (U+2400 and up), which keyboard_outputs swaps back.
    Nothing else changes, so a file that's broken any other way still fails to parse.
    """
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.1" encoding="UTF-8"?>'), text[:60]
    text = text.replace('version="1.1"', 'version="1.0"', 1)

    def picture(match: re.Match) -> str:
        code_point = int(match.group(1), 16)
        if code_point < 0x20 and code_point not in (0x09, 0x0A, 0x0D):
            return f"&#x{0x2400 + code_point:04X};"
        return match.group(0)
    return ElementTree.fromstring(re.sub(r"&#x([0-9A-Fa-f]+);", picture, text))

def keyboard_outputs(root: ElementTree.Element, index: int) -> dict[int, str]:
    """What each key code types in one keyMap."""
    key_map = root.find(f"./keyMapSet/keyMap[@index='{index}']")
    assert key_map is not None
    result = {}
    for element in key_map.findall("key"):
        output = element.get("output", "")
        result[int(element.get("code", ""))] = "".join(chr(ord(c) - 0x2400) if 0x2400 <= ord(c) < 0x2420 else c for c in output)
    return result

class TestKeyPositions(unittest.TestCase):
    def test_one_iso_ansi_model(self):
        # The number row, three letter rows, and the space bar, with the ISO key next to left Shift.
        self.assertEqual([len(row) for row in KEY_ROWS], [13, 13, 11, 11, 1])
        self.assertEqual(len(KEYS), 49)
        for attribute in ("name", "mac_code", "scan_code"):
            with self.subTest(attribute=attribute):
                values = [getattr(k, attribute) for k in KEYS]
                self.assertEqual(len(set(values)), len(values))
        self.assertEqual([k.name for k in KEYS if k.iso_only], ["LSGT"])
        q = key("AD01")
        self.assertEqual((q.label, q.us, q.us_shift, q.mac_code, q.scan_code), ("Q", "q", "Q", 12, 0x10))
        self.assertEqual((key("AC01").mac_code, key("AB01").mac_code, key("AE01").mac_code, key("SPCE").mac_code), (0, 6, 18, 49))
        self.assertEqual(key("AE12").label, "=")
        with self.assertRaises(KeyError):
            key("XX99")

class TestKeyboardLayouts(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Tengwar")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.parma = self.script.add_grapheme(name="parma")
        self.calma = self.script.add_grapheme(name="calma")
        self.far = self.script.add_grapheme(0xF0000, "far")
        self.layout = self.script.keyboard_layout

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_every_script_has_an_empty_layout(self):
        self.assertIs(self.layout.script, self.script)
        self.assertTrue(self.layout.is_empty)
        self.assertEqual(len(self.layout), 0)
        self.assertIsNone(self.layout.grapheme_at("AD01", Layer.BASE))

    def test_map_keys_on_every_layer(self):
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map(key("AD01"), Layer.SHIFT, self.parma)
        self.layout.map("AD01", Layer.ALTGR, self.calma)
        self.layout.map("AC01", Layer.SHIFT_ALTGR, self.far)
        self.assertIs(self.layout.grapheme_at("AD01", Layer.BASE), self.tinco)
        self.assertIs(self.layout.grapheme_at("AD01", Layer.SHIFT), self.parma)
        self.assertIs(self.layout.grapheme_at("AD01", Layer.ALTGR), self.calma)
        self.assertIs(self.layout.grapheme_at("AC01", Layer.SHIFT_ALTGR), self.far)
        self.assertIsNone(self.layout.grapheme_at("AC01", Layer.BASE))
        # Mapping a key again replaces what it typed.
        self.layout.map("AD01", Layer.BASE, self.calma)
        self.assertIs(self.layout.grapheme_at("AD01", Layer.BASE), self.calma)
        self.assertEqual(len(self.layout), 4)
        self.assertEqual([(m.key.name, m.layer) for m in self.layout.mappings()],
                         [("AD01", Layer.BASE), ("AD01", Layer.SHIFT), ("AD01", Layer.ALTGR), ("AC01", Layer.SHIFT_ALTGR)])
        self.assertEqual([m.key.name for m in self.layout.mappings(Layer.SHIFT_ALTGR)], ["AC01"])
        self.assertEqual([(m.key.name, m.layer) for m in self.layout.keys_for(self.calma)], [("AD01", Layer.BASE), ("AD01", Layer.ALTGR)])
        self.layout.unmap("AD01", Layer.ALTGR)
        self.layout.unmap("AD01", Layer.ALTGR)
        self.assertIsNone(self.layout.grapheme_at("AD01", Layer.ALTGR))
        self.layout.clear()
        self.assertTrue(self.layout.is_empty)
        self.assertEqual([str(layer) for layer in Layer], ["Base", "Shift", "AltGr", "Shift+AltGr"])

    def test_bad_keys_and_other_scripts_graphemes_are_refused(self):
        with self.assertRaises(KeyError):
            self.layout.map("XX99", Layer.BASE, self.tinco)
        stranger = self.project.scripts.add("Other").add_grapheme("a")
        with self.assertRaises(KeyError):
            self.layout.map("AD01", Layer.BASE, stranger)
        with self.assertRaises(ValueError):
            self.layout.map("AD01", 7, self.tinco)  # pyright: ignore[reportArgumentType]  Testing a bad layer.
        self.assertTrue(self.layout.is_empty)

    def test_unmapped_keys_type_us_qwerty(self):
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.assertEqual(self.layout.output("AD01", Layer.BASE), self.tinco.text)
        self.assertEqual(self.layout.output("AD01", Layer.SHIFT), "Q")
        self.assertEqual(self.layout.output("AE01", Layer.SHIFT), "!")
        self.assertEqual(self.layout.output("SPCE", Layer.BASE), " ")
        # The AltGr layers type nothing unless they're mapped.
        self.assertIsNone(self.layout.output("AD01", Layer.ALTGR))
        self.assertIsNone(self.layout.output("AE01", Layer.SHIFT_ALTGR))

    def test_removing_a_grapheme_unmaps_its_keys(self):
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map("AD02", Layer.SHIFT, self.tinco)
        self.layout.map("AD03", Layer.BASE, self.parma)
        self.script.remove_grapheme(self.tinco)
        self.assertEqual([m.grapheme for m in self.layout], [self.parma])
        # A changed code point follows the Grapheme.
        self.script.set_code_point(self.parma, 0xE100)
        self.assertEqual(self.layout.output("AD03", Layer.BASE), "")

    def test_name_follows_the_script_unless_given_one(self):
        self.assertEqual(self.layout.name, "Tengwar")
        self.project.scripts.rename(self.script, "Feanorian")
        self.assertEqual(self.layout.name, "Feanorian")
        self.layout.name = " Tengwar Mode "
        self.assertEqual((self.layout.name, self.layout.custom_name), ("Tengwar Mode", "Tengwar Mode"))
        self.assertFalse(self.layout.is_empty)
        self.layout.name = "Feanorian"
        self.assertEqual(self.layout.custom_name, "")
        self.layout.name = ""
        self.assertEqual(self.layout.name, "Feanorian")

    # Exporting for macOS

    def export(self):
        exported = export_keylayout(self.layout)
        return exported, parse_keylayout(exported.data)

    def test_keylayout_maps_the_right_keys_to_the_right_code_points(self):
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map("AD01", Layer.SHIFT, self.parma)
        self.layout.map("AD01", Layer.ALTGR, self.calma)
        self.layout.map("AC01", Layer.SHIFT_ALTGR, self.far)
        self.layout.map("LSGT", Layer.BASE, self.parma)
        exported, root = self.export()
        self.assertEqual(root.tag, "keyboard")
        self.assertEqual((root.get("group"), root.get("name")), ("126", "Tengwar"))
        self.assertLess(int(root.get("id", "")), 0)
        layout = root.find("./layouts/layout")
        assert layout is not None
        self.assertEqual((layout.get("mapSet"), layout.get("modifiers")), ("Keys", "Modifiers"))
        base, shift, altgr, shift_altgr = (keyboard_outputs(root, index) for index in range(4))
        # Q is key code 12 and A is 0, and the ISO key is 10.
        self.assertEqual((base[12], shift[12], altgr[12]), ("", "", ""))
        self.assertEqual(shift_altgr[0], "\U000F0000")
        self.assertEqual(base[10], "")
        # Unmapped keys type US QWERTY, but nothing on the AltGr layers.
        self.assertEqual((base[0], shift[0], base[18], shift[18], base[49]), ("a", "A", "1", "!", " "))
        self.assertNotIn(0, altgr)
        self.assertNotIn(12, shift_altgr)
        # Every keyMap keeps Return, Delete, Escape, and the arrows working.
        for index in range(6):
            with self.subTest(index=index):
                outputs = keyboard_outputs(root, index)
                self.assertEqual((outputs[36], outputs[51], outputs[53], outputs[123]), ("\r", "\x08", "\x1b", "\x1c"))
        # With Command, keys type US QWERTY so shortcuts work, and Control types control characters.
        self.assertEqual((keyboard_outputs(root, 4)[12], keyboard_outputs(root, 4)[8]), ("q", "c"))
        self.assertEqual(keyboard_outputs(root, 5)[8], "\x03")
        # Characters outside the Basic Multilingual Plane are one reference, which macOS makes a surrogate pair,
        # so a key can type up to two UTF-16 code units.
        text = exported.data.decode("utf-8")
        self.assertIn('output="&#xF0000;"', text)
        self.assertNotRegex(text, r"&#x[dD][89a-fA-F][0-9a-fA-F]{2};")
        self.assertEqual(root.get("maxout"), "2")

    def test_keylayout_modifier_map(self):
        _, root = self.export()
        modifier_map = root.find("modifierMap")
        assert modifier_map is not None
        self.assertEqual(modifier_map.get("defaultIndex"), "0")
        selects = {int(s.get("mapIndex", "")): [m.get("keys") for m in s.findall("modifier")] for s in modifier_map.findall("keyMapSelect")}
        self.assertEqual(selects[0], ["caps?"])
        self.assertEqual(selects[1], ["anyShift caps?"])
        self.assertEqual(selects[2], ["anyOption caps?"])
        self.assertEqual(selects[3], ["anyShift anyOption caps?"])
        self.assertIn("command", selects[4][0].split())
        self.assertIn("anyControl", selects[5][0].split())
        # Every keyMapSelect has its keyMap.
        self.assertEqual(sorted(selects), sorted(int(m.get("index", "")) for m in root.iterfind("./keyMapSet/keyMap")))
        # Only BMP characters here, so one UTF-16 code unit is enough.
        self.script.remove_grapheme(self.far)
        self.assertEqual(self.export()[1].get("maxout"), "1")

    def test_keylayout_name_file_and_instructions(self):
        self.layout.name = 'Tengwar & "Runes" <1>'
        exported, root = self.export()
        self.assertEqual(root.get("name"), 'Tengwar & "Runes" <1>')
        self.assertEqual(exported.file_name, "Tengwar & Runes 1.keylayout")
        self.assertIn("~/Library/Keyboard Layouts", exported.instructions)
        self.assertIn("Log out", exported.instructions)
        # The ID stays the same between exports, so reinstalling replaces the old one.
        self.assertEqual(self.export()[1].get("id"), root.get("id"))
        self.assertEqual(file_stem("../a/b:c"), "a b c")
        self.assertEqual(file_stem(" .. "), "Keyboard Layout")
        self.assertEqual([f.extension for f in KEYBOARD_FORMATS], [".keylayout"])
        self.assertIs(KEYBOARD_FORMATS[0].export, export_keylayout)

    # Saving

    def test_round_trip(self):
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map("AD01", Layer.SHIFT, self.parma)
        self.layout.map("AE05", Layer.ALTGR, self.calma)
        self.layout.map("LSGT", Layer.SHIFT_ALTGR, self.far)
        self.layout.map("SPCE", Layer.BASE, self.tinco)
        named = self.project.scripts.add("Runes")
        named.keyboard_layout.name = "Futhark Keys"
        self.project.scripts.add("Unused").add_grapheme("a")
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        tengwar = loaded.scripts.get(self.script.id)
        assert tengwar is not None
        self.assertEqual(tengwar.keyboard_layout.grapheme_at("LSGT", Layer.SHIFT_ALTGR).name, "far")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(loaded.scripts.find("Runes").keyboard_layout.custom_name, "Futhark Keys")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertFalse(loaded.is_dirty)
        # Only the layouts with something in them are saved.
        self.assertEqual(sorted(r.id for r in FileContents.read(self.file).records(ChunkType.KEYBOARD_LAYOUTS)), [self.script.id, named.id])
        # The export comes out the same from the loaded Project.
        self.assertEqual(export_keylayout(tengwar.keyboard_layout), export_keylayout(self.layout))

    def test_edits_save_as_patches(self):
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map("AD02", Layer.BASE, self.parma)
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.save(self.file)
        self.layout.map("AD03", Layer.SHIFT, self.calma)
        self.layout.unmap("AD02", Layer.BASE)
        self.script.remove_grapheme(self.tinco)
        self.layout.name = "Mode"
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(snapshot(Project.load(self.file)), snapshot(self.project))
        # Clearing it takes its record out.
        self.layout.clear()
        self.layout.name = ""
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        self.assertTrue(loaded.scripts.get(self.script.id).keyboard_layout.is_empty)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_file_without_keyboard_layouts_loads(self):
        # Files from before Keyboard Layouts don't have the chunk.
        self.project.save(self.file)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.KEYBOARD_LAYOUTS), [])
        loaded = Project.load(self.file)
        self.assertTrue(loaded.scripts.get(self.script.id).keyboard_layout.is_empty)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertFalse(loaded.is_dirty)

    def corrupt(self, change):
        # Save a layout with two keys, break the file with `change`, and check it won't load.
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map("AD02", Layer.SHIFT, self.parma)
        other = self.project.scripts.add("Other")
        other.add_grapheme("x")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, contents._records[ChunkType.KEYBOARD_LAYOUTS][self.script.id], other)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_layout_of_a_missing_script_is_corrupt(self):
        def change(contents, record, other):
            record.id = 9999
            contents._records[ChunkType.KEYBOARD_LAYOUTS] = {9999: record}
        self.corrupt(change)

    def test_unknown_key_is_corrupt(self):
        def change(contents, record, other):
            record.keys[0].key = contents.strings.index("XX99")
        self.corrupt(change)

    def test_unknown_layer_is_corrupt(self):
        def change(contents, record, other):
            record.keys[0].layer = 9
        self.corrupt(change)

    def test_grapheme_of_another_script_is_corrupt(self):
        def change(contents, record, other):
            record.keys[0].grapheme_id = other.graphemes[0].id
        self.corrupt(change)

    def test_key_mapped_twice_is_corrupt(self):
        def change(contents, record, other):
            record.keys[1].key = record.keys[0].key
            record.keys[1].layer = record.keys[0].layer
        self.corrupt(change)

    def test_chunk_is_critical(self):
        # An older app that doesn't know Keyboard Layouts has to refuse the file instead of dropping them.
        self.assertEqual(ChunkType.KEYBOARD_LAYOUTS % 2, 1)
        self.assertIsInstance(pb.KeyboardLayout(), pb.KeyboardLayout)

if __name__ == "__main__":
    unittest.main()
