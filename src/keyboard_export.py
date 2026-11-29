# keyboard_export.py
#
# Writes Keyboard Layouts out in the formats operating systems install, each with short install instructions.
# The model in keyboard.py decides what every key types, so each writer only has to put that in its own format.

import re
import zlib
from collections.abc import Callable
from dataclasses import dataclass

from keyboard import KEYS, DeadKey, Key, KeyboardLayout, Layer

@dataclass(frozen=True)
class KeyboardExport:
    """An exported Keyboard Layout: the file's suggested name, its bytes, and how to install it."""
    file_name: str
    data: bytes
    instructions: str
    # Files that go with it, saved next to it: (file name, bytes). Linux's dead keys need their own file.
    extra_files: tuple[tuple[str, bytes], ...] = ()
    # Things the format can't do that the layout asks for, like a dead key it had to leave out, to show the user.
    warnings: tuple[str, ...] = ()

@dataclass(frozen=True)
class KeyboardFormat:
    """A format a Keyboard Layout can be exported in, like macOS's .keylayout."""
    name: str
    # The file extension, with its dot, like ".keylayout".
    extension: str
    export: Callable[[KeyboardLayout], KeyboardExport]

def file_stem(name: str) -> str:
    """A Keyboard Layout's name, made safe to use as a file name on every system."""
    stem = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", name).strip(" .")
    return re.sub(r"\s+", " ", stem) or "Keyboard Layout"

def _spot_name(key: Key, layer: Layer) -> str:
    return f"{key.label} on {layer}"

def _dead_key_results(layout: KeyboardLayout, dead: DeadKey, warnings: list[str]) -> list[tuple[Key, Layer, str, str]]:
    # Each result of a dead key as (following key, layer, what the following key types, what it types after the dead key).
    # A following key that types nothing can't be pressed after it in any format, so it's left out.
    results = []
    for result in dead.results:
        text = layout.output(result.key, result.layer)
        if not text:
            warnings.append(f"{_spot_name(result.key, result.layer)} types nothing, so it can't be pressed after the dead key "
                            f"{_spot_name(dead.key, dead.layer)} and was left out.")
            continue
        results.append((result.key, result.layer, text, result.grapheme.text or ""))
    return results

@dataclass
class _DeadKeyTable:
    # A dead key as formats see it when they go by text instead of by key: Windows and Linux.
    text: str
    # The dead keys typing this text, as "Q on Base", since two dead keys typing the same text share one table.
    spots: list[str]
    names: list[str]
    # What each following text becomes after it.
    results: dict[str, str]

def _dead_key_tables(layout: KeyboardLayout, warnings: list[str], bmp_only: bool = False) -> tuple[list[_DeadKeyTable], set[tuple[Key, Layer]]]:
    """Group the dead keys by the text they type, with their results by the text the following key types.

    Windows and Linux look dead keys up by text, not by key, so two following keys that type the same text can't
    have different results there. The first one, in key then layer order, wins, and the rest are warned about.
    With bmp_only, which is for Windows, dead keys and results outside the Basic Multilingual Plane are left out too.
    Gives the tables and the dead keys that made it into one.
    """
    tables: dict[str, _DeadKeyTable] = {}
    kept: set[tuple[Key, Layer]] = set()
    for dead in layout.dead_keys():
        text = layout.output(dead.key, dead.layer) or ""
        spot = _spot_name(dead.key, dead.layer)
        if bmp_only and _utf16_length(text) != 1:
            warnings.append(f"The dead key {spot} types U+{ord(text[0]):04X}, which is outside the Basic Multilingual Plane, so it's "
                            "a normal key here. Windows dead keys can only type characters up to U+FFFF.")
            continue
        grapheme = layout.grapheme_at(dead.key, dead.layer)
        table = tables.setdefault(text, _DeadKeyTable(text, [], [], {}))
        table.spots.append(spot)
        table.names.append(grapheme.name if grapheme is not None else text)
        kept.add((dead.key, dead.layer))
        for key, layer, follower, result in _dead_key_results(layout, dead, warnings):
            if bmp_only and (_utf16_length(follower) != 1 or _utf16_length(result) != 1):
                warnings.append(f"{_spot_name(key, layer)} after the dead key {spot} was left out, since Windows dead keys can only "
                                "use characters up to U+FFFF.")
            elif follower not in table.results:
                table.results[follower] = result
            elif table.results[follower] != result:
                warnings.append(f"{_spot_name(key, layer)} types the same as an earlier key, so after the dead key {spot} "
                                "it types that key's result instead of its own.")
    return list(tables.values()), kept

# macOS (.keylayout)
#
# Apple's XML format, described in Technical Note TN2056. Each modifier layer gets its own keyMap, and every
# keyMap also lists the keys that aren't typing keys, like Return and the arrows, since a keyMap that leaves
# them out makes them do nothing.

# The keyMaps, in the order the modifierMap picks them. Caps Lock is ignored, since most Scripts have no case.
# The modifier names are TN2056's, and "?" means the key can be up or down.
_MAC_MAPS = (
    (Layer.BASE, ("caps?",)),
    (Layer.SHIFT, ("anyShift caps?",)),
    (Layer.ALTGR, ("anyOption caps?",)),
    (Layer.SHIFT_ALTGR, ("anyShift anyOption caps?",)),
)
# With Command or Control held down, keys type US QWERTY, so shortcuts like Command-C keep working.
_MAC_COMMAND_INDEX = len(_MAC_MAPS)
_MAC_COMMAND = ("anyShift? anyOption? caps? command",)
_MAC_CONTROL_INDEX = _MAC_COMMAND_INDEX + 1
_MAC_CONTROL = ("anyShift? anyOption? caps? anyControl command?",)

# Keys that don't type text, with what macOS's own layouts give them: virtual key code to output.
_MAC_SPECIAL_KEYS = {
    36: "\r", 48: "\t", 51: "\x08", 53: "\x1b", 76: "\x03", 117: "\x7f",
    # The arrows, then Home, End, Page Up, Page Down, and Help.
    123: "\x1c", 124: "\x1d", 125: "\x1f", 126: "\x1e", 115: "\x01", 119: "\x04", 116: "\x0b", 121: "\x0c", 114: "\x05",
    # F1 to F15.
    **{code: "\x10" for code in (122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111, 105, 107, 113)},
    # The keypad.
    65: ".", 67: "*", 69: "+", 71: "\x1b", 75: "/", 78: "-", 81: "=",
    82: "0", 83: "1", 84: "2", 85: "3", 86: "4", 87: "5", 88: "6", 89: "7", 91: "8", 92: "9",
}

def _xml_text(text: str) -> str:
    # Everything but plain printable ASCII is written as a character reference, so the file shows exactly
    # which code points each key types. Characters outside the Basic Multilingual Plane get one reference,
    # like &#x10000;, which macOS turns into a UTF-16 surrogate pair (TN2056).
    out = []
    for char in text:
        code_point = ord(char)
        if 0x20 <= code_point < 0x7F and char not in '&<>"\'':
            out.append(char)
        else:
            out.append(f"&#x{code_point:04X};")
    return "".join(out)

def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2

def mac_keyboard_id(name: str) -> int:
    """The keyboard ID a .keylayout gets. Unicode layouts need a negative one, and macOS picks a new one if it clashes,
    so it's worked out from the name, which keeps it the same between exports."""
    return -(zlib.crc32(name.encode("utf-8")) % 30000 + 2000)

def _mac_control_output(key: Key) -> str:
    # Control and a letter types the matching control character, like Control-C for U+0003, the way macOS's own do.
    if key.us.isalpha():
        return chr(ord(key.us) - ord("a") + 1)
    return key.us

def _mac_id(key: Key, layer: Layer) -> str:
    # An action's id, and with "dead " in front, a dead key's state. They're XML names, so they can't start with a digit.
    return f"{key.name}_{int(layer)}"

def _mac_actions(layout: KeyboardLayout, warnings: list[str]) -> tuple[dict[tuple[Key, Layer], list[str]], list[str]]:
    """The actions for dead keys (TN2056): each dead key's action moves to its own state, and each following key's action
    types its result in that state. A dead key followed by space types its own text, the way it does on Windows.
    Gives each key and layer's action lines, and the terminators, which are what a dead key types when the next key has no result.
    """
    dead_keys = layout.dead_keys()
    whens: dict[tuple[Key, Layer], list[str]] = {}
    terminators = []
    for dead in dead_keys:
        state = "dead " + _mac_id(dead.key, dead.layer)
        text = layout.output(dead.key, dead.layer) or ""
        terminators.append(f'    <when state="{state}" output="{_xml_text(text)}"/>')
        whens.setdefault((dead.key, dead.layer), [])
        followed = set()
        for key, layer, _, result in _dead_key_results(layout, dead, warnings):
            whens.setdefault((key, layer), []).append(f'      <when state="{state}" output="{_xml_text(result)}"/>')
            followed.add((key, layer))
        for key in KEYS:
            for layer in Layer:
                if (key, layer) not in followed and layout.output(key, layer) == " ":
                    whens.setdefault((key, layer), []).append(f'      <when state="{state}" output="{_xml_text(text)}"/>')
    actions = {}
    for (key, layer), lines in whens.items():
        if layout.is_dead(key, layer):
            first = f'      <when state="none" next="dead {_mac_id(key, layer)}"/>'
        else:
            first = f'      <when state="none" output="{_xml_text(layout.output(key, layer) or "")}"/>'
        actions[(key, layer)] = [first] + lines
    return actions, terminators

def export_keylayout(layout: KeyboardLayout) -> KeyboardExport:
    """Write a Keyboard Layout as a macOS .keylayout file, the XML format Apple describes in TN2056."""
    name = layout.name
    warnings: list[str] = []
    actions, terminators = _mac_actions(layout, warnings)
    key_maps: list[dict[int, str]] = []
    # The keys whose keyMap entry runs an action instead of typing its output: index to virtual key code to action id.
    key_actions: list[dict[int, str]] = []
    for layer, _ in _MAC_MAPS:
        outputs = dict(_MAC_SPECIAL_KEYS)
        layer_actions = {}
        for key in KEYS:
            text = layout.output(key, layer)
            if text:
                outputs[key.mac_code] = text
            if (key, layer) in actions:
                layer_actions[key.mac_code] = _mac_id(key, layer)
        key_maps.append(outputs)
        key_actions.append(layer_actions)
    key_maps.append({**_MAC_SPECIAL_KEYS, **{key.mac_code: key.us for key in KEYS}})
    key_maps.append({**_MAC_SPECIAL_KEYS, **{key.mac_code: _mac_control_output(key) for key in KEYS}})
    key_actions += [{}, {}]
    # Terminators are what dead keys type, which the keyMaps already count, but results aren't on any key.
    results = [r.grapheme.text or "" for dead in layout.dead_keys() for r in dead.results]
    maxout = max([_utf16_length(text) for outputs in key_maps for text in outputs.values()] + [_utf16_length(r) for r in results])

    selects = [modifiers for _, modifiers in _MAC_MAPS] + [_MAC_COMMAND, _MAC_CONTROL]
    lines = [
        # XML 1.1, like macOS's own layouts, because 1.0 doesn't allow references to control characters like Delete's.
        '<?xml version="1.1" encoding="UTF-8"?>',
        '<!DOCTYPE keyboard SYSTEM "file://localhost/System/Library/DTDs/KeyboardLayout.dtd">',
        "<!-- Made with Wordweaver. -->",
        # Group 126 is Unicode.
        f'<keyboard group="126" id="{mac_keyboard_id(name)}" name="{_xml_text(name)}" maxout="{maxout}">',
        "  <layouts>",
        # The first layout is used for every keyboard type that no layout lists, so one covers them all.
        '    <layout first="0" last="254" mapSet="Keys" modifiers="Modifiers"/>',
        "  </layouts>",
        '  <modifierMap id="Modifiers" defaultIndex="0">',
    ]
    for index, modifiers in enumerate(selects):
        lines.append(f'    <keyMapSelect mapIndex="{index}">')
        lines.extend(f'      <modifier keys="{keys}"/>' for keys in modifiers)
        lines.append("    </keyMapSelect>")
    lines += ["  </modifierMap>", '  <keyMapSet id="Keys">']
    for index, outputs in enumerate(key_maps):
        lines.append(f'    <keyMap index="{index}">')
        for code in sorted(set(outputs) | set(key_actions[index])):
            if code in key_actions[index]:
                lines.append(f'      <key code="{code}" action="{key_actions[index][code]}"/>')
            else:
                lines.append(f'      <key code="{code}" output="{_xml_text(outputs[code])}"/>')
        lines.append("    </keyMap>")
    lines.append("  </keyMapSet>")
    if actions:
        lines.append("  <actions>")
        order = {k: n for n, k in enumerate(KEYS)}
        for (key, layer) in sorted(actions, key=lambda spot: (order[spot[0]], spot[1])):
            lines += [f'    <action id="{_mac_id(key, layer)}">'] + actions[(key, layer)] + ["    </action>"]
        lines += ["  </actions>", "  <terminators>"] + terminators + ["  </terminators>"]
    lines += ["</keyboard>", ""]
    stem = file_stem(name)
    return KeyboardExport(f"{stem}.keylayout", "\n".join(lines).encode("utf-8"), _mac_instructions(stem, name), warnings=tuple(warnings))

def _mac_instructions(stem: str, name: str) -> str:
    return (f"To install {name} on a Mac:\n"
            f"1. Copy {stem}.keylayout into the Keyboard Layouts folder in your Library. "
            "In Finder, pick Go ▸ Go to Folder and type ~/Library/Keyboard Layouts. "
            "Use /Library/Keyboard Layouts instead to install it for everyone on the Mac.\n"
            "2. Log out and back in.\n"
            "3. Open System Settings ▸ Keyboard ▸ Text Input, click Edit, then +, "
            f"and add {name}. It's usually under Others.\n"
            "4. Pick it from the input menu in the menu bar to type with it.\n"
            "Your Script's font needs to be installed too, so the characters show up. "
            "Option is the AltGr key on a Mac.")

KEYLAYOUT = KeyboardFormat("macOS (.keylayout)", ".keylayout", export_keylayout)

# Windows (.klc)
#
# Microsoft Keyboard Layout Creator's source format: UTF-16 LE text with a byte order mark and CRLF line ends.
# Each key is a line under LAYOUT with its scan code, its virtual key, its Caps Lock rule, and one column per
# shift state. A cell is a UTF-16 code unit in hex, or -1 for nothing. Text that needs more than one code unit,
# like a character outside the Basic Multilingual Plane, is %% in its cell and a surrogate pair under LIGATURE.

# The shift states, in column order. 0 is no modifiers, 1 is Shift, 2 is Control, and AltGr is Control+Alt (6).
_KLC_SHIFT_STATES = ((0, Layer.BASE, ""), (1, Layer.SHIFT, "Shft"), (2, None, "      Ctrl"),
                     (6, Layer.ALTGR, "      Ctrl Alt"), (7, Layer.SHIFT_ALTGR, "Shft  Ctrl Alt"))

# Each key's virtual key, as US QWERTY has it. They stay the same whatever the keys type, so shortcuts like
# Control-C keep working, the way Command keeps typing US QWERTY in the .keylayout.
_KLC_VIRTUAL_KEYS = {
    "TLDE": "OEM_3", **{f"AE{n:02d}": str(n % 10) for n in range(1, 11)}, "AE11": "OEM_MINUS", "AE12": "OEM_PLUS",
    **{f"AD{n + 1:02d}": c for n, c in enumerate("QWERTYUIOP")}, "AD11": "OEM_4", "AD12": "OEM_6", "BKSL": "OEM_5",
    **{f"AC{n + 1:02d}": c for n, c in enumerate("ASDFGHJKL")}, "AC10": "OEM_1", "AC11": "OEM_7",
    "LSGT": "OEM_102", **{f"AB{n + 1:02d}": c for n, c in enumerate("ZXCVBNM")},
    "AB08": "OEM_COMMA", "AB09": "OEM_PERIOD", "AB10": "OEM_2", "SPCE": "SPACE",
}
# What Control types on its own, like US QWERTY: the control characters for brackets and backslash, and a space.
_KLC_CONTROL = {"AD11": "\x1b", "AD12": "\x1d", "BKSL": "\x1c", "LSGT": "\x1c", "SPCE": " "}

# The names Windows shows for keys that don't type text, as Keyboard Layout Creator writes them for US QWERTY.
_KLC_KEY_NAMES = """KEYNAME

01\tEsc
0e\tBackspace
0f\tTab
1c\tEnter
1d\tCtrl
2a\tShift
36\t"Right Shift"
37\t"Num *"
38\tAlt
39\tSpace
3a\t"Caps Lock"
3b\tF1
3c\tF2
3d\tF3
3e\tF4
3f\tF5
40\tF6
41\tF7
42\tF8
43\tF9
44\tF10
45\tPause
46\t"Scroll Lock"
47\t"Num 7"
48\t"Num 8"
49\t"Num 9"
4a\t"Num -"
4b\t"Num 4"
4c\t"Num 5"
4d\t"Num 6"
4e\t"Num +"
4f\t"Num 1"
50\t"Num 2"
51\t"Num 3"
52\t"Num 0"
53\t"Num Del"
54\t"Sys Req"
57\tF11
58\tF12
7c\tF13
7d\tF14
7e\tF15
7f\tF16
80\tF17
81\tF18
82\tF19
83\tF20
84\tF21
85\tF22
86\tF23
87\tF24

KEYNAME_EXT

1c\t"Num Enter"
1d\t"Right Ctrl"
35\t"Num /"
37\t"Prnt Scrn"
38\t"Right Alt"
45\t"Num Lock"
46\tBreak
47\tHome
48\tUp
49\t"Page Up"
4b\tLeft
4d\tRight
4f\tEnd
50\tDown
51\t"Page Down"
52\tInsert
53\tDelete
54\t<00>
56\tHelp
5b\t"Left Windows"
5c\t"Right Windows"
5d\tApplication
"""

def klc_dll_name(name: str) -> str:
    """The short name a .klc gives its keyboard DLL: at most 8 letters and digits, starting with a letter.
    It ends with a hash of the full name, so layouts whose names start the same don't clash, and it stays
    the same between exports."""
    letters = re.sub(r"[^a-z0-9]", "", name.lower())
    start = letters[:5] if letters[:1].isalpha() else "ww" + letters[:3]
    return f"{start}{zlib.crc32(name.encode('utf-8')) & 0xFFF:03x}"

def _klc_string(text: str) -> str:
    # Quoted strings in a .klc can't hold double quotes or line breaks.
    return '"' + re.sub(r'["\r\n\t]', "'", text) + '"'

def _utf16_units(text: str) -> list[str]:
    data = text.encode("utf-16-le")
    return [f"{int.from_bytes(data[n:n + 2], 'little'):04x}" for n in range(0, len(data), 2)]

def export_klc(layout: KeyboardLayout) -> KeyboardExport:
    """Write a Keyboard Layout as a Windows .klc file, the source format of Microsoft Keyboard Layout Creator."""
    name = layout.name
    dll_name = klc_dll_name(name)
    lines = [
        f"KBD\t{dll_name}\t{_klc_string(name)}", "",
        'COPYRIGHT\t"Made with Wordweaver"', "",
        'COMPANY\t"Wordweaver"', "",
        # A Script has no Windows locale, so the layout is installed as an English (United States) one.
        'LOCALENAME\t"en-US"', "",
        'LOCALEID\t"00000409"', "",
        "VERSION\t1.0", "",
        "SHIFTSTATE", "",
    ]
    lines += [f"{state}\t//Column {n + 4} : {label}".rstrip(" :") for n, (state, _, label) in enumerate(_KLC_SHIFT_STATES)]
    lines += ["", "LAYOUT\t\t;an extra '@' at the end is a dead key", "",
              "//SC\tVK_\t\tCap\t" + "\t".join(str(state) for state, _, _ in _KLC_SHIFT_STATES),
              "//--\t----\t\t----\t" + "\t".join("----" for _ in _KLC_SHIFT_STATES), ""]
    warnings: list[str] = []
    dead_tables, dead_spots = _dead_key_tables(layout, warnings, bmp_only=True)
    ligatures = []
    # The keypad's decimal point, which every Windows layout lists, goes in scan code order with the rest.
    rows = [(0x53, "53\tDECIMAL\t\t0\t002e\t002e\t-1\t-1\t-1")]
    for key in KEYS:
        virtual_key = _KLC_VIRTUAL_KEYS[key.name]
        cells = []
        for column, (_, layer, _) in enumerate(_KLC_SHIFT_STATES):
            text = layout.output(key, layer) if layer is not None else _KLC_CONTROL.get(key.name)
            units = _utf16_units(text) if text else []
            if not units:
                cells.append("-1")
            elif len(units) == 1:
                # An "@" after it makes it a dead key, which its DEADKEY section below goes with.
                cells.append(units[0] + ("@" if layer is not None and (key, layer) in dead_spots else ""))
            else:
                # A surrogate pair, which only fits in a ligature.
                cells.append("%%")
                ligatures.append(f"{virtual_key}\t{column}\t" + "\t".join(units))
        # Caps Lock is ignored (0), like the .keylayout, since most Scripts have no case.
        tabs = "\t" if len(virtual_key) > 7 else "\t\t"
        rows.append((key.scan_code, f"{key.scan_code:02x}\t{virtual_key}{tabs}0\t" + "\t".join(cells)))
    lines += [row for _, row in sorted(rows)] + [""]
    if ligatures:
        lines += ["LIGATURE", "", "//VK_\tMod#\tChar0\tChar1", "//----\t\t----\t----\t----", ""] + ligatures + [""]
    # Each dead key's character gets a DEADKEY section: the character a following key types, then what it becomes.
    # Space gives the dead key's own character, like on Windows' own layouts.
    for table in dead_tables:
        lines += [f"DEADKEY\t{_utf16_units(table.text)[0]}", ""]
        results = dict(table.results)
        results.setdefault(" ", table.text)
        for follower, result in results.items():
            lines.append(f"{_utf16_units(follower)[0]}\t{_utf16_units(result)[0]}")
        lines.append("")
    lines += _KLC_KEY_NAMES.split("\n")
    if dead_tables:
        # The names Windows shows for the dead keys, which are their Graphemes' names.
        lines += ["KEYNAME_DEAD", ""] + [f"{_utf16_units(t.text)[0]}\t{_klc_string(' / '.join(t.names))}" for t in dead_tables] + [""]
    lines += ["DESCRIPTIONS", "", f"0409\t{name.replace(chr(10), ' ')}", "",
              "LANGUAGENAMES", "", "0409\tEnglish (United States)", "", "ENDKBD", ""]
    data = b"\xff\xfe" + "\r\n".join(lines).encode("utf-16-le")
    stem = file_stem(name)
    return KeyboardExport(f"{stem}.klc", data, _klc_instructions(stem, name), warnings=tuple(warnings))

def _klc_instructions(stem: str, name: str) -> str:
    return (f"To install {name} on Windows:\n"
            "1. Get Microsoft Keyboard Layout Creator (MSKLC) from Microsoft's website and install it.\n"
            f"2. Open {stem}.klc in it with File ▸ Load Source File.\n"
            "3. Pick Project ▸ Build DLL and Setup Package. It makes a folder with setup.exe in it.\n"
            "4. Run setup.exe, then sign out and back in.\n"
            f"5. {name} shows up under English (United States) in Settings ▸ Time & Language ▸ Language & Region. "
            "Switch to it with Windows+Space.\n"
            "Your Script's font needs to be installed too, so the characters show up. "
            "AltGr is the right Alt key, or Ctrl+Alt.")

KLC = KeyboardFormat("Windows (.klc)", ".klc", export_klc)

# Linux (XKB)
#
# An XKB symbols file, which X11 and Wayland both read. Each key lists its four levels: base, Shift, AltGr,
# and Shift+AltGr, with right Alt as AltGr. Every keysym is the character's Unicode keysym, like U0071.
# Keys that don't type text, like Return and the arrows, come from the "pc" symbols every Linux setup includes.

def xkb_layout_name(name: str) -> str:
    """The name an XKB symbols file and its layout get: lowercase letters, digits, and underscores."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not slug[:1].isalpha():
        slug = "wordweaver" + ("_" + slug if slug else "")
    return slug

def _xkb_keysym(text: str | None) -> str:
    if not text:
        return "NoSymbol"
    return f"U{ord(text):04X}"

def _xkb_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'

def export_xkb(layout: KeyboardLayout) -> KeyboardExport:
    """Write a Keyboard Layout as an XKB symbols file, for Linux."""
    name = layout.name
    layout_name = xkb_layout_name(name)
    lines = [
        "// Made with Wordweaver.",
        f"// Install it as symbols/{layout_name}, then pick the layout \"{layout_name}\".",
        "default partial alphanumeric_keys",
        'xkb_symbols "basic" {',
        f"    name[Group1] = {_xkb_string(name)};",
        "",
    ]
    for key in KEYS:
        symbols = ", ".join(_xkb_keysym(layout.output(key, layer)) for layer in Layer)
        # FOUR_LEVEL ignores Caps Lock, like the .keylayout and .klc, since most Scripts have no case.
        lines.append(f'    key <{key.name}> {{ type[Group1] = "FOUR_LEVEL", [ {symbols} ] }};')
    lines += ["", '    include "level3(ralt_switch)"', "};", ""]
    warnings: list[str] = []
    compose = export_xcompose(layout, warnings)
    extra_files = ((xcompose_file_name(name), compose),) if compose else ()
    return KeyboardExport(layout_name, "\n".join(lines).encode("utf-8"), _xkb_instructions(layout_name, name, bool(compose)),
                          extra_files, tuple(warnings))

def xcompose_file_name(name: str) -> str:
    """The name of the XCompose file that holds a layout's dead keys for Linux, like "tengwar.XCompose"."""
    return f"{xkb_layout_name(name)}.XCompose"

def _xcompose_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'

def export_xcompose(layout: KeyboardLayout, warnings: list[str] | None = None) -> bytes:
    """Write a Keyboard Layout's dead keys as an XCompose file, or b"" if it has none.

    XKB can only make a key dead with the few dead keysyms it has, like dead_acute, not with any character.
    Compose sequences can start with any keysym though, and an input method that reads ~/.XCompose then waits
    after it, the way a dead key does. So the dead key types its own character in the symbols file, and here every
    key after it gets a sequence: its result, or the dead key's character then its own, like on Windows and macOS.
    """
    warnings = warnings if warnings is not None else []
    tables, _ = _dead_key_tables(layout, warnings)
    if not tables:
        return b""
    # Everything the layout types, for the keys without a result.
    typed = []
    for key in KEYS:
        for layer in Layer:
            text = layout.output(key, layer)
            if text and text not in typed:
                typed.append(text)
    lines = [
        f"# Made with Wordweaver. The dead keys of {layout.name.replace(chr(10), ' ')}.",
        "# Copy it to ~/.XCompose, or add these lines to yours, then log out and back in.",
        "# The include keeps the usual compose sequences of your language working.",
        'include "%L"',
    ]
    for table in tables:
        lines += ["", f"# The dead key {' and '.join(table.spots)}: {' / '.join(table.names)}"]
        results = dict(table.results)
        results.setdefault(" ", table.text)
        for text in typed:
            results.setdefault(text, table.text + text)
        for follower, result in results.items():
            lines.append(f"<{_xkb_keysym(table.text)}> <{_xkb_keysym(follower)}> : {_xcompose_string(result)}")
    lines.append("")
    return "\n".join(lines).encode("utf-8")

def _xkb_instructions(layout_name: str, name: str, has_dead_keys: bool = False) -> str:
    dead_keys = (f"4. Its dead keys are in {layout_name}.XCompose. Copy it to ~/.XCompose, or add its lines to the end of the one "
                 "you have, then log out and back in. Apps that don't read ~/.XCompose type a dead key's own character straight away.\n"
                 if has_dead_keys else "")
    return (f"To install {name} on Linux:\n"
            f"1. Copy {layout_name} into the XKB symbols folder: sudo cp {layout_name} /usr/share/X11/xkb/symbols/\n"
            f"   On Wayland you can copy it into ~/.config/xkb/symbols/ instead, which needs no sudo.\n"
            f"2. To type with it now on X11, run setxkbmap {layout_name}. Run setxkbmap us to go back.\n"
            f"3. On GNOME, add it to your input sources with: gsettings set org.gnome.desktop.input-sources sources "
            f"\"[('xkb', 'us'), ('xkb', '{layout_name}')]\", then log out and back in. Switch with Super+Space.\n"
            f"{dead_keys}"
            "Your Script's font needs to be installed too, so the characters show up. "
            "AltGr is the right Alt key.")

XKB = KeyboardFormat("Linux (XKB)", "", export_xkb)

# Every format a Keyboard Layout can be exported in, for the editor's Export menu.
KEYBOARD_FORMATS: tuple[KeyboardFormat, ...] = (KLC, KEYLAYOUT, XKB)

__all__ = ["KEYBOARD_FORMATS", "KEYLAYOUT", "KLC", "XKB", "KeyboardExport", "KeyboardFormat", "export_keylayout", "export_klc",
           "export_xcompose", "export_xkb", "file_stem", "klc_dll_name", "mac_keyboard_id", "xcompose_file_name",
           "xkb_layout_name"]
