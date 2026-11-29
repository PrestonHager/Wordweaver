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
# Every format a Keyboard Layout can be exported in, for the editor's Export menu.
# NOTE: Windows's .klc and Linux's XKB (#137) go here.
KEYBOARD_FORMATS: tuple[KeyboardFormat, ...] = (KEYLAYOUT,)

__all__ = ["KEYBOARD_FORMATS", "KEYLAYOUT", "KeyboardExport", "KeyboardFormat", "export_keylayout", "file_stem", "mac_keyboard_id"]
