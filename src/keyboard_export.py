# keyboard_export.py
#
# Writes Keyboard Layouts out in the formats operating systems install, each with short install instructions.
# The model in keyboard.py decides what every key types, so each writer only has to put that in its own format.

import re
import zlib
from collections.abc import Callable
from dataclasses import dataclass

from keyboard import KEYS, Key, KeyboardLayout, Layer

@dataclass(frozen=True)
class KeyboardExport:
    """An exported Keyboard Layout: the file's suggested name, its bytes, and how to install it."""
    file_name: str
    data: bytes
    instructions: str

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

def export_keylayout(layout: KeyboardLayout) -> KeyboardExport:
    """Write a Keyboard Layout as a macOS .keylayout file, the XML format Apple describes in TN2056."""
    name = layout.name
    key_maps: list[dict[int, str]] = []
    for layer, _ in _MAC_MAPS:
        outputs = dict(_MAC_SPECIAL_KEYS)
        for key in KEYS:
            text = layout.output(key, layer)
            if text:
                outputs[key.mac_code] = text
        key_maps.append(outputs)
    key_maps.append({**_MAC_SPECIAL_KEYS, **{key.mac_code: key.us for key in KEYS}})
    key_maps.append({**_MAC_SPECIAL_KEYS, **{key.mac_code: _mac_control_output(key) for key in KEYS}})
    maxout = max(_utf16_length(text) for outputs in key_maps for text in outputs.values())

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
        lines.extend(f'      <key code="{code}" output="{_xml_text(outputs[code])}"/>' for code in sorted(outputs))
        lines.append("    </keyMap>")
    lines += ["  </keyMapSet>", "</keyboard>", ""]
    stem = file_stem(name)
    return KeyboardExport(f"{stem}.keylayout", "\n".join(lines).encode("utf-8"), _mac_instructions(stem, name))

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
                cells.append(units[0])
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
    lines += _KLC_KEY_NAMES.split("\n")
    lines += ["DESCRIPTIONS", "", f"0409\t{name.replace(chr(10), ' ')}", "",
              "LANGUAGENAMES", "", "0409\tEnglish (United States)", "", "ENDKBD", ""]
    data = b"\xff\xfe" + "\r\n".join(lines).encode("utf-16-le")
    stem = file_stem(name)
    return KeyboardExport(f"{stem}.klc", data, _klc_instructions(stem, name))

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
    return KeyboardExport(layout_name, "\n".join(lines).encode("utf-8"), _xkb_instructions(layout_name, name))

def _xkb_instructions(layout_name: str, name: str) -> str:
    return (f"To install {name} on Linux:\n"
            f"1. Copy {layout_name} into the XKB symbols folder: sudo cp {layout_name} /usr/share/X11/xkb/symbols/\n"
            f"   On Wayland you can copy it into ~/.config/xkb/symbols/ instead, which needs no sudo.\n"
            f"2. To type with it now on X11, run setxkbmap {layout_name}. Run setxkbmap us to go back.\n"
            f"3. On GNOME, add it to your input sources with: gsettings set org.gnome.desktop.input-sources sources "
            f"\"[('xkb', 'us'), ('xkb', '{layout_name}')]\", then log out and back in. Switch with Super+Space.\n"
            "Your Script's font needs to be installed too, so the characters show up. "
            "AltGr is the right Alt key.")

XKB = KeyboardFormat("Linux (XKB)", "", export_xkb)

# Every format a Keyboard Layout can be exported in, for the editor's Export menu.
KEYBOARD_FORMATS: tuple[KeyboardFormat, ...] = (KLC, KEYLAYOUT, XKB)

__all__ = ["KEYBOARD_FORMATS", "KEYLAYOUT", "KLC", "XKB", "KeyboardExport", "KeyboardFormat", "export_keylayout", "export_klc",
           "export_xkb", "file_stem", "klc_dll_name", "mac_keyboard_id", "xkb_layout_name"]
