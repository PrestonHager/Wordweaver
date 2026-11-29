# test/test_keyboard_klc_xkb.py
#
# Exporting Keyboard Layouts for Windows (.klc) and Linux (XKB).

import os
import re
import shutil
import subprocess
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from keyboard import KEYS, Layer
from keyboard_export import (KEYBOARD_FORMATS, KLC, XKB, export_keylayout, export_klc, export_xkb, klc_dll_name,
                             xkb_layout_name)
from wordweaver_project import Project

def parse_klc(data: bytes) -> dict:
    """Read a .klc back: its header values, its LAYOUT rows by scan code, and its LIGATURE rows by (virtual key, column).

    Each cell is turned back into text: "-1" is None, "%%" is the ligature's text, and anything else is a UTF-16 code unit.
    """
    assert data.startswith(b"\xff\xfe"), data[:4]
    text = data[2:].decode("utf-16-le")
    assert "\r\n" in text and "\n" not in text.replace("\r\n", ""), "lines end with CRLF"
    lines = [line.split("//")[0].rstrip() for line in text.split("\r\n")]
    sections = ("SHIFTSTATE", "LAYOUT", "LIGATURE", "KEYNAME", "KEYNAME_EXT", "KEYNAME_DEAD", "DESCRIPTIONS", "LANGUAGENAMES", "ENDKBD")
    result: dict = {"header": {}, "SHIFTSTATE": [], "LAYOUT": {}, "LIGATURE": {}, "sections": []}
    section = None
    for line in lines:
        if not line:
            continue
        fields = line.split("\t")
        word = fields[0].split(";")[0].strip()
        if word in sections:
            section = word
            result["sections"].append(word)
        elif section is None:
            result["header"][fields[0]] = [f for f in fields[1:] if f]
        elif section == "SHIFTSTATE":
            result["SHIFTSTATE"].append(int(fields[0]))
        elif section == "LAYOUT":
            scan_code, virtual_key, cap, *cells = [f for f in fields if f]
            result["LAYOUT"][int(scan_code, 16)] = (virtual_key, cap, cells)
        elif section == "LIGATURE":
            virtual_key, column, *units = [f for f in fields if f]
            result["LIGATURE"][(virtual_key, int(column))] = b"".join(int(u, 16).to_bytes(2, "little") for u in units).decode("utf-16-le")

    def cell_text(virtual_key: str, column: int, cell: str) -> str | None:
        if cell == "-1":
            return None
        if cell == "%%":
            return result["LIGATURE"][(virtual_key, column)]
        assert re.fullmatch(r"[0-9a-f]{4}", cell), cell
        return chr(int(cell, 16))
    result["text"] = {scan_code: [cell_text(vk, n, c) for n, c in enumerate(cells)] for scan_code, (vk, _, cells) in result["LAYOUT"].items()}
    return result

def parse_xkb(data: bytes) -> dict[str, list[str]]:
    """Each key's keysyms in an XKB symbols file, by key name."""
    text = data.decode("utf-8")
    result = {}
    for name, symbols in re.findall(r'key <(\w+)> \{ type\[Group1\] = "FOUR_LEVEL", \[ ([^]]*) \] \};', text):
        result[name] = [s.strip() for s in symbols.split(",")]
    return result

class TestKlcAndXkbExport(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Tengwar")
        self.tinco = self.script.add_grapheme(name="tinco")  # U+E000
        self.parma = self.script.add_grapheme(name="parma")  # U+E001
        self.calma = self.script.add_grapheme(name="calma")  # U+E002
        self.far = self.script.add_grapheme(0xF0000, "far")
        self.layout = self.script.keyboard_layout
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map("AD01", Layer.SHIFT, self.parma)
        self.layout.map("AD01", Layer.ALTGR, self.calma)
        self.layout.map("AC01", Layer.SHIFT_ALTGR, self.far)
        self.layout.map("LSGT", Layer.BASE, self.parma)

    def test_formats_are_listed(self):
        self.assertEqual([f.export for f in KEYBOARD_FORMATS], [export_klc, export_keylayout, export_xkb])
        self.assertEqual((KLC.extension, XKB.extension), (".klc", ""))

    # Windows

    def test_klc_is_utf16_with_the_right_code_points_on_every_layer(self):
        exported = export_klc(self.layout)
        klc = parse_klc(exported.data)
        # Columns: base, Shift, Control, AltGr (Control+Alt), and Shift+AltGr.
        self.assertEqual(klc["SHIFTSTATE"], [0, 1, 2, 6, 7])
        self.assertEqual(klc["LAYOUT"][0x10][:2], ("Q", "0"))
        self.assertEqual(klc["text"][0x10], ["", "", None, "", None])
        # Unmapped keys type US QWERTY on base and Shift, and nothing on AltGr.
        self.assertEqual(klc["text"][0x1E], ["a", "A", None, None, "\U000F0000"])
        self.assertEqual(klc["text"][0x02], ["1", "!", None, None, None])
        self.assertEqual(klc["text"][0x39], [" ", " ", " ", None, None])
        self.assertEqual(klc["text"][0x1A], ["[", "{", "\x1b", None, None])
        # The ISO key is OEM_102.
        self.assertEqual(klc["LAYOUT"][0x56][0], "OEM_102")
        self.assertEqual(klc["text"][0x56][0], "")
        # Characters outside the Basic Multilingual Plane are a surrogate pair in a ligature.
        self.assertEqual(klc["LAYOUT"][0x1E][2][4], "%%")
        self.assertIn("A\t4\tdb80\tdc00", exported.data.decode("utf-16"))
        # Every key in the shared model has its scan code, in order, plus the keypad's decimal point.
        self.assertEqual(sorted(klc["LAYOUT"]), sorted([k.scan_code for k in KEYS] + [0x53]))
        self.assertEqual(list(klc["LAYOUT"]), sorted(klc["LAYOUT"]))
        self.assertEqual(klc["sections"], ["SHIFTSTATE", "LAYOUT", "LIGATURE", "KEYNAME", "KEYNAME_EXT", "DESCRIPTIONS", "LANGUAGENAMES", "ENDKBD"])

    def test_klc_lines_match_the_layout_output(self):
        klc = parse_klc(export_klc(self.layout).data)
        columns = {0: Layer.BASE, 1: Layer.SHIFT, 3: Layer.ALTGR, 4: Layer.SHIFT_ALTGR}
        for k in KEYS:
            for column, layer in columns.items():
                with self.subTest(key=k.name, layer=layer):
                    self.assertEqual(klc["text"][k.scan_code][column], self.layout.output(k, layer))

    def test_klc_without_ligatures(self):
        self.script.remove_grapheme(self.far)
        klc = parse_klc(export_klc(self.layout).data)
        self.assertNotIn("LIGATURE", klc["sections"])

    def test_klc_header_name_and_instructions(self):
        self.layout.name = 'Tengwar "Mode"'
        exported = export_klc(self.layout)
        klc = parse_klc(exported.data)
        dll_name = klc["header"]["KBD"][0]
        self.assertEqual(klc["header"]["KBD"][1], "\"Tengwar 'Mode'\"")
        self.assertRegex(dll_name, r"^[a-z][a-z0-9]{0,7}$")
        self.assertEqual(dll_name, klc_dll_name('Tengwar "Mode"'))
        self.assertEqual(klc["header"]["LOCALEID"], ['"00000409"'])
        # Names that start the same still get different DLL names, and odd names still get a valid one.
        self.assertNotEqual(klc_dll_name("Tengwar A"), klc_dll_name("Tengwar B"))
        for name in ("", "123", "Ελληνικά"):
            with self.subTest(name=name):
                self.assertRegex(klc_dll_name(name), r"^[a-z][a-z0-9]{0,7}$")
        self.assertEqual(exported.file_name, "Tengwar Mode.klc")
        self.assertIn("Keyboard Layout Creator", exported.instructions)
        self.assertIn("Tengwar Mode.klc", exported.instructions)
        self.assertEqual(export_klc(self.layout), exported)

    # Linux

    def test_xkb_has_the_right_keysyms_on_every_layer(self):
        exported = export_xkb(self.layout)
        symbols = parse_xkb(exported.data)
        self.assertEqual(len(symbols), len(KEYS))
        self.assertEqual(symbols["AD01"], ["UE000", "UE001", "UE002", "NoSymbol"])
        self.assertEqual(symbols["AC01"], ["U0061", "U0041", "NoSymbol", "UF0000"])
        self.assertEqual(symbols["LSGT"], ["UE001", "U003E", "NoSymbol", "NoSymbol"])
        self.assertEqual(symbols["SPCE"], ["U0020", "U0020", "NoSymbol", "NoSymbol"])
        text = exported.data.decode("utf-8")
        self.assertIn('xkb_symbols "basic" {', text)
        self.assertIn('name[Group1] = "Tengwar";', text)
        self.assertIn('include "level3(ralt_switch)"', text)
        for k in KEYS:
            for layer in Layer:
                with self.subTest(key=k.name, layer=layer):
                    output = self.layout.output(k, layer)
                    self.assertEqual(symbols[k.name][layer], f"U{ord(output):04X}" if output else "NoSymbol")

    def test_xkb_name_file_and_instructions(self):
        self.layout.name = 'Tengwar "Mode" \\ 2'
        exported = export_xkb(self.layout)
        self.assertIn(r'name[Group1] = "Tengwar \"Mode\" \\ 2";', exported.data.decode("utf-8"))
        self.assertEqual(exported.file_name, "tengwar_mode_2")
        self.assertEqual((xkb_layout_name("123"), xkb_layout_name("Ελληνικά")), ("wordweaver_123", "wordweaver"))
        self.assertIn("/usr/share/X11/xkb/symbols/", exported.instructions)
        self.assertIn("setxkbmap tengwar_mode_2", exported.instructions)

    @unittest.skipUnless(shutil.which("xkbcomp") and path.isdir("/usr/share/X11/xkb"), "needs xkbcomp and xkb-data")
    def test_xkb_compiles(self):
        # Compile a whole keymap with the exported symbols on top of "pc", like setxkbmap would.
        exported = export_xkb(self.layout)
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(path.join(folder, "symbols"))
            with open(path.join(folder, "symbols", exported.file_name), "wb") as f:
                f.write(exported.data)
            keymap = path.join(folder, "keymap.xkb")
            with open(keymap, "w") as f:
                f.write('xkb_keymap {\n'
                        '  xkb_keycodes { include "evdev+aliases(qwerty)" };\n'
                        '  xkb_types { include "complete" };\n'
                        '  xkb_compat { include "complete" };\n'
                        f'  xkb_symbols {{ include "pc+{exported.file_name}+inet(evdev)" }};\n'
                        '};\n')
            out = path.join(folder, "out.xkb")
            result = subprocess.run(["xkbcomp", "-w0", f"-I{folder}", "-I/usr/share/X11/xkb", "-xkb", keymap, out],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(out) as f:
                compiled = re.sub(r"\s+", " ", f.read())
        self.assertIn('key <AD01> { type= "FOUR_LEVEL", symbols[Group1]= [ UE000, UE001, UE002, NoSymbol ] };', compiled)
        self.assertIn('key <AC01> { type= "FOUR_LEVEL", symbols[Group1]= [ a, A, NoSymbol, U000F0000 ] };', compiled)
        self.assertIn("ISO_Level3_Shift", compiled)

if __name__ == "__main__":
    unittest.main()
