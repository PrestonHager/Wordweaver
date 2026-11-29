# test/test_keyboard_dead_keys.py
#
# Dead keys in Keyboard Layouts: the model, all three export formats, and saving.

import ctypes
import ctypes.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from typing import cast

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))
sys.path.append(path.abspath(path.dirname(__file__)))

from keyboard import DeadKey, DeadKeyResult, Layer, key
from keyboard_export import export_keylayout, export_klc, export_xcompose, export_xkb, xcompose_file_name
from test_keyboard_layouts import keyboard_outputs, parse_keylayout
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

def dead_snapshot(project: Project) -> list:
    # Every Script's mappings and dead keys, as names and Grapheme IDs.
    return [(s.id, [(m.key.name, m.layer, m.grapheme.id) for m in s.keyboard_layout],
             [(d.key.name, d.layer, [(r.key.name, r.layer, r.grapheme.id) for r in d.results]) for d in s.keyboard_layout.dead_keys()])
            for s in project.scripts]

def type_on_mac(data: bytes, presses: list[tuple[str, Layer]]) -> str:
    """What typing keys in order gives with a .keylayout, following its actions and terminators the way TN2056 says macOS does.

    A key with an output types it. A key with an action uses the action's "when" for the state it's in, or, if the
    action has none for that state, the state's terminator is typed and the "none" when is used.
    """
    root = parse_keylayout(data)
    actions = {a.get("id"): {w.get("state"): w for w in a.findall("when")} for a in root.findall("./actions/action")}
    terminators = {w.get("state"): w.get("output", "") for w in root.findall("./terminators/when")}
    state, typed = "none", ""
    for name, layer in presses:
        code = str(key(name).mac_code)
        element = root.find(f"./keyMapSet/keyMap[@index='{int(layer)}']/key[@code='{code}']")
        assert element is not None, (name, layer)
        if element.get("action") is None:
            when = None
            output = keyboard_outputs(root, int(layer))[int(code)]
        else:
            whens = actions[element.get("action")]
            when = whens.get(state)
            if when is None:
                typed += terminators.get(state, "")
                state = "none"
                when = whens["none"]
            output = when.get("output")
        if when is not None and when.get("next") is not None:
            state = when.get("next", "none")
            continue
        if when is None and state != "none":
            typed += terminators[state]
        state = "none"
        typed += output or ""
    return typed

def parse_klc_dead_keys(data: bytes) -> tuple[dict[str, dict[str, str]], dict[str, str], dict[int, list[str]]]:
    """A .klc's DEADKEY sections as {dead character: {following character: result}}, its KEYNAME_DEAD names,
    and the LAYOUT cells by scan code, so the "@" on dead keys shows."""
    text = data[2:].decode("utf-16-le")
    dead_keys: dict[str, dict[str, str]] = {}
    names: dict[str, str] = {}
    cells: dict[int, list[str]] = {}
    section, current = None, None
    for line in text.split("\r\n"):
        line = line.split("//")[0].rstrip()
        if not line:
            continue
        fields = [f for f in line.split("\t") if f]
        word = fields[0].split(";")[0].strip()
        if word == "DEADKEY":
            section, current = word, chr(int(fields[1], 16))
            dead_keys[current] = {}
        elif re.fullmatch(r"[A-Z_]+", word):
            section = word
        elif section == "LAYOUT":
            cells[int(fields[0], 16)] = fields[3:]
        elif section == "DEADKEY":
            assert current is not None
            assert re.fullmatch(r"[0-9a-f]{4}", fields[0]) and re.fullmatch(r"[0-9a-f]{4}", fields[1]), fields
            dead_keys[current][chr(int(fields[0], 16))] = chr(int(fields[1], 16))
        elif section == "KEYNAME_DEAD":
            names[chr(int(fields[0], 16))] = fields[1].strip('"')
    return dead_keys, names, cells

class XkbCompose:
    """libxkbcommon's compose tables, through ctypes, which is what Wayland and most X11 apps use for ~/.XCompose."""

    def __init__(self):
        name = ctypes.util.find_library("xkbcommon")
        self.lib = ctypes.CDLL(name) if name else None
        if self.lib is None:
            return
        lib = self.lib
        lib.xkb_context_new.restype = ctypes.c_void_p
        lib.xkb_compose_table_new_from_buffer.restype = ctypes.c_void_p
        lib.xkb_compose_table_new_from_buffer.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p,
                                                          ctypes.c_int, ctypes.c_int]
        lib.xkb_compose_state_new.restype = ctypes.c_void_p
        lib.xkb_compose_state_new.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.xkb_compose_state_feed.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        lib.xkb_compose_state_get_status.argtypes = [ctypes.c_void_p]
        lib.xkb_compose_state_get_utf8.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
        lib.xkb_compose_state_reset.argtypes = [ctypes.c_void_p]
        lib.xkb_keysym_from_name.restype = ctypes.c_uint32
        lib.xkb_keysym_from_name.argtypes = [ctypes.c_char_p, ctypes.c_int]
        lib.xkb_compose_table_unref.argtypes = [ctypes.c_void_p]
        lib.xkb_compose_state_unref.argtypes = [ctypes.c_void_p]
        lib.xkb_context_unref.argtypes = [ctypes.c_void_p]

    def type(self, compose: bytes, keysyms: list[str]) -> list[tuple[str, str]]:
        """Feed keysym names one at a time, and give each one's (status, text). Status is nothing, composing, composed, or cancelled."""
        lib = self.lib
        assert lib is not None
        context = lib.xkb_context_new(0)
        # Locale "C" has no system sequences, so the include adds nothing and only the file's own sequences are tested.
        table = lib.xkb_compose_table_new_from_buffer(context, compose, len(compose), b"C", 1, 0)
        assert table, "the compose file didn't parse"
        state = lib.xkb_compose_state_new(table, 0)
        result = []
        for name in keysyms:
            keysym = lib.xkb_keysym_from_name(name.encode(), 0)
            assert keysym, name
            lib.xkb_compose_state_feed(state, keysym)
            status = ("nothing", "composing", "composed", "cancelled")[lib.xkb_compose_state_get_status(state)]
            buffer = ctypes.create_string_buffer(64)
            lib.xkb_compose_state_get_utf8(state, buffer, 64)
            result.append((status, buffer.value.decode("utf-8")))
            if status in ("composed", "cancelled"):
                lib.xkb_compose_state_reset(state)
        lib.xkb_compose_state_unref(state)
        lib.xkb_compose_table_unref(table)
        lib.xkb_context_unref(context)
        return result

XKB_COMPOSE = XkbCompose()

class TestDeadKeys(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Tengwar")
        self.tinco = self.script.add_grapheme(name="tinco")  # U+E000
        self.parma = self.script.add_grapheme(name="parma")  # U+E001
        self.calma = self.script.add_grapheme(name="calma")  # U+E002
        self.tehta = self.script.add_grapheme(name="a-tehta")  # U+E003
        self.ta = self.script.add_grapheme(name="ta")  # U+E004
        self.far = self.script.add_grapheme(0xF0000, "far")
        self.layout = self.script.keyboard_layout
        self.layout.map("AD01", Layer.BASE, self.tinco)
        self.layout.map("AD02", Layer.BASE, self.parma)
        self.layout.map("AD03", Layer.SHIFT, self.calma)
        self.layout.map("AC01", Layer.BASE, self.tehta)

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_dead_keys(self):
        # The a-tehta key (A) is dead: then Q gives "ta", Shift+E gives parma, and D, which isn't mapped, gives tinco.
        # The ` key, which isn't mapped, is dead too, and turns Q into calma.
        self.layout.set_dead("AC01", Layer.BASE)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD01", Layer.BASE, self.ta)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD03", Layer.SHIFT, self.parma)
        self.layout.set_dead_result("AC01", Layer.BASE, "AC03", Layer.BASE, self.tinco)
        self.layout.set_dead("TLDE", Layer.BASE)
        self.layout.set_dead_result("TLDE", Layer.BASE, "AD01", Layer.BASE, self.calma)

    # The model

    def test_make_a_dead_key_and_set_its_results(self):
        self.assertEqual(self.layout.dead_keys(), [])
        self.make_dead_keys()
        self.assertTrue(self.layout.is_dead("AC01", Layer.BASE))
        self.assertFalse(self.layout.is_dead("AC01", Layer.SHIFT))
        dead = self.layout.dead_key("AC01", Layer.BASE)
        assert dead is not None
        self.assertEqual(dead, DeadKey(key("AC01"), Layer.BASE, (
            DeadKeyResult(key("AD01"), Layer.BASE, self.ta), DeadKeyResult(key("AD03"), Layer.SHIFT, self.parma),
            DeadKeyResult(key("AC03"), Layer.BASE, self.tinco))))
        self.assertIs(dead.result("AD03", Layer.SHIFT), self.parma)
        self.assertIsNone(dead.result("AD03", Layer.BASE))
        self.assertEqual([(d.key.name, d.layer) for d in self.layout.dead_keys()], [("TLDE", Layer.BASE), ("AC01", Layer.BASE)])
        # It still types its own Grapheme, which is what it types on its own.
        self.assertEqual(self.layout.output("AC01", Layer.BASE), "")
        self.assertEqual(self.layout.output("TLDE", Layer.BASE), "`")
        # A new result replaces the old one, and None takes it away.
        self.layout.set_dead_result("AC01", Layer.BASE, "AD01", Layer.BASE, self.calma)
        self.assertIs(self.layout.dead_key("AC01", Layer.BASE).result("AD01", Layer.BASE), self.calma)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.layout.set_dead_result("AC01", Layer.BASE, "AD01", Layer.BASE, None)
        self.assertIsNone(self.layout.dead_key("AC01", Layer.BASE).result("AD01", Layer.BASE))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Mapping another Grapheme keeps it dead, and making it normal again forgets its results.
        self.layout.map("AC01", Layer.BASE, self.calma)
        self.assertTrue(self.layout.is_dead("AC01", Layer.BASE))
        self.layout.set_dead("AC01", Layer.BASE, False)
        self.assertIsNone(self.layout.dead_key("AC01", Layer.BASE))
        self.layout.set_dead("AC01", Layer.BASE)
        self.assertEqual(self.layout.dead_key("AC01", Layer.BASE).results, ())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_bad_dead_keys_are_refused(self):
        # A key that types nothing has nothing to type on its own.
        with self.assertRaises(ValueError):
            self.layout.set_dead("AD01", Layer.ALTGR)
        with self.assertRaises(ValueError):
            self.layout.set_dead_result("AD01", Layer.BASE, "AD02", Layer.BASE, self.ta)
        with self.assertRaises(KeyError):
            self.layout.set_dead("XX99", Layer.BASE)
        self.layout.set_dead("AD01", Layer.BASE)
        other = self.project.scripts.add("Other").add_grapheme("x")
        with self.assertRaises(KeyError):
            self.layout.set_dead_result("AD01", Layer.BASE, "AD02", Layer.BASE, other)
        with self.assertRaises(KeyError):
            self.layout.set_dead_result("AD01", Layer.BASE, "XX99", Layer.BASE, self.ta)

    def test_unmap_clear_and_removing_graphemes(self):
        self.make_dead_keys()
        self.assertFalse(self.layout.is_empty)
        # Removing a Grapheme takes away its results, and the dead keys it was on stop being dead.
        self.script.remove_grapheme(self.ta)
        self.assertIsNone(self.layout.dead_key("AC01", Layer.BASE).result("AD01", Layer.BASE))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # The a-tehta key goes back to typing "a", so it's still dead, with its own text as "a" now.
        self.script.remove_grapheme(self.tehta)
        self.assertTrue(self.layout.is_dead("AC01", Layer.BASE))
        self.assertEqual(self.layout.output("AC01", Layer.BASE), "a")
        # On AltGr, though, a key without a Grapheme types nothing, so it can't stay dead.
        self.layout.map("AD05", Layer.ALTGR, self.calma)
        self.layout.set_dead("AD05", Layer.ALTGR)
        self.script.remove_grapheme(self.calma)
        self.assertFalse(self.layout.is_dead("AD05", Layer.ALTGR))
        # Unmapping a dead key makes it normal again, and clearing takes every dead key away.
        self.layout.unmap("AC01", Layer.BASE)
        self.assertFalse(self.layout.is_dead("AC01", Layer.BASE))
        self.assertTrue(self.layout.is_dead("TLDE", Layer.BASE))
        self.layout.clear()
        self.assertEqual(self.layout.dead_keys(), [])
        self.assertTrue(self.layout.is_empty)
        # A layout with only a dead key isn't empty, so it's saved.
        self.layout.set_dead("TLDE", Layer.BASE)
        self.assertFalse(self.layout.is_empty)

    # macOS

    def test_keylayout_types_dead_keys(self):
        self.make_dead_keys()
        exported = export_keylayout(self.layout)
        self.assertEqual(exported.warnings, ())
        root = parse_keylayout(exported.data)
        # The dead key's entry runs an action, which moves to its state, and the state's terminator is its own text.
        a = root.find(f"./keyMapSet/keyMap[@index='0']/key[@code='{key('AC01').mac_code}']")
        assert a is not None
        self.assertEqual((a.get("action"), a.get("output")), ("AC01_0", None))
        self.assertEqual([(w.get("state"), w.get("next")) for w in root.findall("./actions/action[@id='AC01_0']/when")], [("none", "dead AC01_0")])
        self.assertEqual({w.get("state"): w.get("output") for w in root.findall("./terminators/when")},
                         {"dead AC01_0": "", "dead TLDE_0": "`"})
        # The order of the elements is the one the DTD needs.
        self.assertEqual([child.tag for child in root], ["layouts", "modifierMap", "keyMapSet", "actions", "terminators"])
        BASE, SHIFT = Layer.BASE, Layer.SHIFT
        cases = [
            ([("AC01", BASE), ("AD01", BASE)], ""),  # A then Q gives ta.
            ([("AC01", BASE), ("AD03", SHIFT)], ""),  # Shift+E gives parma.
            ([("AC01", BASE), ("AC03", BASE)], ""),  # D isn't mapped, and gives tinco.
            ([("AC01", BASE), ("SPCE", BASE)], ""),  # Space gives the dead key's own Grapheme.
            ([("AC01", BASE), ("AD02", BASE)], ""),  # W has no result, so both are typed.
            ([("AC01", BASE), ("AE01", BASE)], "1"),  # A key with no action at all, the same.
            ([("AC01", BASE), ("AD01", SHIFT)], "Q"),  # A result is only on its own layer.
            ([("TLDE", BASE), ("AD01", BASE)], ""),  # The other dead key turns Q into calma.
            ([("TLDE", BASE), ("AC01", BASE), ("AD01", BASE)], "`"),  # A dead key after a dead key starts again.
            ([("AD01", BASE), ("AD02", BASE)], ""),  # Without a dead key, keys type what they always do.
        ]
        for presses, typed in cases:
            with self.subTest(presses=presses):
                self.assertEqual(type_on_mac(exported.data, presses), typed)

    def test_keylayout_maxout_counts_results(self):
        # A result outside the BMP is two UTF-16 code units, even though no key types it on its own.
        self.layout.set_dead("AC01", Layer.BASE)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD01", Layer.BASE, self.far)
        exported = export_keylayout(self.layout)
        self.assertEqual(parse_keylayout(exported.data).get("maxout"), "2")
        self.assertEqual(type_on_mac(exported.data, [("AC01", Layer.BASE), ("AD01", Layer.BASE)]), "\U000F0000")

    def test_keylayout_without_dead_keys_has_no_actions(self):
        root = parse_keylayout(export_keylayout(self.layout).data)
        self.assertIsNone(root.find("actions"))
        self.assertIsNone(root.find("terminators"))

    # Windows

    def test_klc_dead_keys(self):
        self.make_dead_keys()
        exported = export_klc(self.layout)
        self.assertEqual(exported.warnings, ())
        dead_keys, names, cells = parse_klc_dead_keys(exported.data)
        self.assertEqual(dead_keys, {
            "`": {"": "", " ": "`"},
            "": {"": "", "": "", "d": "", " ": ""},
        })
        self.assertEqual(names, {"`": "`", "": "a-tehta"})
        # The dead keys have an "@" after their cell, on their own layer only.
        self.assertEqual(cells[key("AC01").scan_code][:2], ["e003@", "0041"])
        self.assertEqual(cells[key("TLDE").scan_code][:2], ["0060@", "007e"])
        self.assertEqual(cells[key("AD01").scan_code][0], "e000")
        # The sections are in the order Keyboard Layout Creator writes them.
        text = exported.data[2:].decode("utf-16-le")
        positions = [text.index(word) for word in ("\r\nLAYOUT", "\r\nDEADKEY", "\r\nKEYNAME\r\n", "\r\nKEYNAME_EXT", "\r\nKEYNAME_DEAD", "\r\nDESCRIPTIONS")]
        self.assertEqual(positions, sorted(positions))

    def test_klc_without_dead_keys(self):
        data = export_klc(self.layout).data
        text = data[2:].decode("utf-16-le")
        self.assertNotIn("DEADKEY", text)
        self.assertNotIn("KEYNAME_DEAD", text)
        _, _, cells = parse_klc_dead_keys(data)
        self.assertFalse([cell for row in cells.values() for cell in row if cell.endswith("@")])

    def test_klc_leaves_out_what_windows_cant_do_and_says_so(self):
        # A dead key outside the BMP is a normal key on Windows.
        self.layout.map("AC02", Layer.BASE, self.far)
        self.layout.set_dead("AC02", Layer.BASE)
        self.layout.set_dead_result("AC02", Layer.BASE, "AD01", Layer.BASE, self.ta)
        # A result outside the BMP is left out.
        self.layout.set_dead("AC01", Layer.BASE)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD01", Layer.BASE, self.far)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD02", Layer.BASE, self.ta)
        # Two keys that type the same thing can't have different results, since Windows goes by what they type.
        self.layout.map("AD04", Layer.BASE, self.parma)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD04", Layer.BASE, self.calma)
        # A following key that types nothing can't be pressed after it.
        self.layout.map("AD05", Layer.ALTGR, self.calma)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD05", Layer.ALTGR, self.calma)
        self.layout.unmap("AD05", Layer.ALTGR)
        exported = export_klc(self.layout)
        dead_keys, _, cells = parse_klc_dead_keys(exported.data)
        self.assertEqual(dead_keys, {"": {"": "", " ": ""}})
        self.assertEqual(cells[key("AC02").scan_code][0], "%%")
        warnings = "\n".join(exported.warnings)
        self.assertEqual(len(exported.warnings), 4, warnings)
        self.assertIn("The dead key S on Base types U+F0000, which is outside the Basic Multilingual Plane", warnings)
        self.assertIn("Q on Base after the dead key A on Base was left out", warnings)
        self.assertIn("R on Base types the same as an earlier key", warnings)
        self.assertIn("T on AltGr types nothing", warnings)
        # macOS can do all of it but the key that types nothing.
        self.assertEqual(len(export_keylayout(self.layout).warnings), 1)

    # Linux

    def test_xkb_dead_keys_go_in_an_xcompose_file(self):
        self.make_dead_keys()
        exported = export_xkb(self.layout)
        self.assertEqual(exported.warnings, ())
        ((file_name, data),) = exported.extra_files
        self.assertEqual(file_name, "tengwar.XCompose")
        self.assertEqual(file_name, xcompose_file_name(self.layout.name))
        self.assertEqual(data, export_xcompose(self.layout))
        compose = data.decode("utf-8")
        self.assertTrue(compose.startswith("# Made with Wordweaver."))
        self.assertIn('\ninclude "%L"\n', compose)
        self.assertIn('<UE003> <UE000> : ""', compose)
        self.assertIn('<UE003> <U0020> : ""', compose)
        self.assertIn('<UE003> <UE001> : ""', compose)
        self.assertIn('<U0060> <UE000> : ""', compose)
        # In the symbols file, a dead key types its own character, and the compose file does the rest.
        self.assertIn('key <AC01> { type[Group1] = "FOUR_LEVEL", [ UE003, U0041, NoSymbol, NoSymbol ] };', exported.data.decode("utf-8"))
        self.assertIn("tengwar.XCompose", exported.instructions)
        self.assertIn("~/.XCompose", exported.instructions)

    def test_xkb_without_dead_keys_has_no_xcompose(self):
        exported = export_xkb(self.layout)
        self.assertEqual(exported.extra_files, ())
        self.assertNotIn("XCompose", exported.instructions)
        self.assertEqual(export_xcompose(self.layout), b"")

    def test_xcompose_escapes(self):
        self.layout.map("AC02", Layer.BASE, self.script.add_grapheme(ord('"'), "quote"))
        self.layout.set_dead("AC02", Layer.BASE)
        self.layout.set_dead("BKSL", Layer.BASE)
        compose = export_xcompose(self.layout).decode("utf-8")
        self.assertIn('<U0022> <U0020> : "\\""', compose)
        self.assertIn('<U005C> <U0064> : "\\\\d"', compose)

    @unittest.skipUnless(XKB_COMPOSE.lib is not None, "needs libxkbcommon")
    def test_xcompose_types_dead_keys_with_xkbcommon(self):
        self.make_dead_keys()
        self.layout.set_dead_result("AC01", Layer.BASE, "AD02", Layer.BASE, self.far)
        compose = export_xcompose(self.layout)
        cases = [
            (["UE003", "UE000"], [("composing", ""), ("composed", "")]),
            (["UE003", "UE002"], [("composing", ""), ("composed", "")]),
            (["UE003", "d"], [("composing", ""), ("composed", "")]),
            (["UE003", "space"], [("composing", ""), ("composed", "")]),
            (["UE003", "UE001"], [("composing", ""), ("composed", "\U000F0000")]),
            (["UE003", "1"], [("composing", ""), ("composed", "1")]),
            (["UE003", "Q"], [("composing", ""), ("composed", "Q")]),
            (["grave", "UE000"], [("composing", ""), ("composed", "")]),
            (["UE000", "UE001"], [("nothing", ""), ("nothing", "")]),
        ]
        for keysyms, statuses in cases:
            with self.subTest(keysyms=keysyms):
                self.assertEqual(XKB_COMPOSE.type(compose, keysyms), statuses)

    @unittest.skipUnless(shutil.which("xkbcomp") and path.isdir("/usr/share/X11/xkb"), "needs xkbcomp and xkb-data")
    def test_xkb_with_dead_keys_compiles(self):
        self.make_dead_keys()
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
        self.assertIn('key <AC01> { type= "FOUR_LEVEL", symbols[Group1]= [ UE003, A, NoSymbol, NoSymbol ] };', compiled)
        self.assertIn('key <TLDE> { type= "FOUR_LEVEL", symbols[Group1]= [ grave, asciitilde, NoSymbol, NoSymbol ] };', compiled)

    # Saving

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_round_trip(self):
        self.make_dead_keys()
        self.layout.map("AD05", Layer.ALTGR, self.far)
        self.layout.set_dead("AD05", Layer.ALTGR)
        loaded = self.round_trip()
        self.assertEqual(dead_snapshot(loaded), dead_snapshot(self.project))
        self.assertFalse(loaded.is_dirty)
        layout = loaded.scripts.get(self.script.id).keyboard_layout  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # The ` key isn't mapped, so it's saved with no Grapheme and still types "`".
        self.assertIsNone(layout.grapheme_at("TLDE", Layer.BASE))
        self.assertTrue(layout.is_dead("TLDE", Layer.BASE))
        for export in (export_keylayout, export_klc, export_xkb):
            with self.subTest(export=export.__name__):
                self.assertEqual(export(layout), export(self.layout))

    def test_only_dead_key_is_saved(self):
        # A layout whose only setting is a dead key without a Grapheme still has a record.
        self.layout.clear()
        self.layout.set_dead("TLDE", Layer.BASE)
        loaded = self.round_trip()
        self.assertEqual([r.id for r in FileContents.read(self.file).records(ChunkType.KEYBOARD_LAYOUTS)], [self.script.id])
        self.assertTrue(loaded.scripts.get(self.script.id).keyboard_layout.is_dead("TLDE", Layer.BASE))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_edits_save_as_patches(self):
        self.make_dead_keys()
        self.project.save(self.file)
        self.layout.set_dead_result("AC01", Layer.BASE, "AD01", Layer.BASE, None)
        self.layout.set_dead_result("TLDE", Layer.BASE, "AD02", Layer.BASE, self.tehta)
        self.layout.set_dead("AD02", Layer.BASE)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(dead_snapshot(Project.load(self.file)), dead_snapshot(self.project))
        self.layout.set_dead("AC01", Layer.BASE, False)
        self.layout.unmap("TLDE", Layer.BASE)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual(dead_snapshot(loaded), dead_snapshot(self.project))
        self.assertEqual([d.key.name for d in loaded.scripts.get(self.script.id).keyboard_layout.dead_keys()], ["AD02"])  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_file_from_before_dead_keys_loads(self):
        # Layouts saved before dead keys have none of the new fields, so they load with no dead keys.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for mapping in cast(pb.KeyboardLayout, contents._records[ChunkType.KEYBOARD_LAYOUTS][self.script.id]).keys:
            self.assertFalse(mapping.dead)
            self.assertEqual(len(mapping.dead_key_results), 0)
        loaded = Project.load(self.file)
        self.assertEqual(loaded.scripts.get(self.script.id).keyboard_layout.dead_keys(), [])  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(len(loaded.scripts.get(self.script.id).keyboard_layout), 4)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def corrupt(self, change):
        # Save the dead keys, break the file with `change`, and check it won't load.
        self.make_dead_keys()
        other = self.project.scripts.add("Other")
        other.add_grapheme("x")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = cast(pb.KeyboardLayout, contents._records[ChunkType.KEYBOARD_LAYOUTS][self.script.id])
        # The ` key comes first, then the keys in order, so the a-tehta key (A) is the last.
        self.assertEqual([contents.strings[m.key] for m in record.keys], ["TLDE", "AD01", "AD02", "AD03", "AC01"])
        change(contents, record, {contents.strings[m.key]: m for m in record.keys}, other)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_mapping_without_a_grapheme_that_isnt_dead_is_corrupt(self):
        def change(contents, record, keys, other):
            keys["TLDE"].dead = False
            del keys["TLDE"].dead_key_results[:]
        self.corrupt(change)

    def test_results_on_a_key_that_isnt_dead_are_corrupt(self):
        def change(contents, record, keys, other):
            keys["AC01"].dead = False
        self.corrupt(change)

    def test_dead_key_that_types_nothing_is_corrupt(self):
        def change(contents, record, keys, other):
            keys["TLDE"].layer = int(Layer.ALTGR)
        self.corrupt(change)

    def test_result_with_an_unknown_key_is_corrupt(self):
        def change(contents, record, keys, other):
            keys["AC01"].dead_key_results[0].key = contents.strings.index("XX99")
        self.corrupt(change)

    def test_result_with_an_unknown_layer_is_corrupt(self):
        def change(contents, record, keys, other):
            keys["AC01"].dead_key_results[0].layer = 9
        self.corrupt(change)

    def test_result_of_another_scripts_grapheme_is_corrupt(self):
        def change(contents, record, keys, other):
            keys["AC01"].dead_key_results[0].grapheme_id = other.graphemes[0].id
        self.corrupt(change)

    def test_result_without_a_grapheme_is_corrupt(self):
        def change(contents, record, keys, other):
            keys["AC01"].dead_key_results[0].grapheme_id = 0
        self.corrupt(change)

    def test_same_following_key_twice_is_corrupt(self):
        def change(contents, record, keys, other):
            results = keys["AC01"].dead_key_results
            results[1].key, results[1].layer = results[0].key, results[0].layer
        self.corrupt(change)

    def test_dead_key_saved_twice_is_corrupt(self):
        def change(contents, record, keys, other):
            keys["AD01"].key, keys["AD01"].layer = keys["TLDE"].key, keys["TLDE"].layer
        self.corrupt(change)

if __name__ == "__main__":
    unittest.main()
