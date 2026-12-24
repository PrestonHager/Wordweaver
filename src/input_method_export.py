# input_method_export.py
#
# Writes a logography's input method out as the plain-text tables that operating systems' input methods load (#309),
# each with install instructions, like the Keyboard Layout exports in keyboard_export.py.
# Every table maps a reading to the Logograms it types, best first, so the system's candidate list starts with the same one as ours.
#
# - Linux, fcitx5: a libime table source, which `libime_tabledict` turns into the .main.dict fcitx5 loads, and its .conf.
# - Linux, IBus: an ibus-table source, which `ibus-table-createdb` turns into a .db.
# - macOS: an .inputplugin, the UTF-16 table macOS's own input menu installs with a double-click, with no app to build.
# - Windows: Microsoft's own input methods can't load a table like this: Microsoft Pinyin and the Japanese IME's user
#   dictionaries only take pinyin or kana readings, and a new Text Services Framework input method is a DLL you'd have to build
#   and sign. So Windows gets a Rime schema and dictionary, the plain-text format of Weasel, a free input method that
#   installs like any app. The same two files work with Rime on macOS (Squirrel) and Linux too.

import json
import uuid
import zlib
from collections.abc import Callable
from dataclasses import dataclass

from keyboard_export import KeyboardExport, file_stem, xkb_layout_name
from logogram_readings import ReadingIndex
from orthography import Orthography
from wordweaver_project import Language

# Reading keys are always these letters, so every table says they're the keys it takes.
READING_LETTERS = "abcdefghijklmnopqrstuvwxyz"

# An exported input method: the main file, the files saved next to it, and how to install it.
InputMethodExport = KeyboardExport

@dataclass(frozen=True)
class InputMethodFormat:
    """A format a logography's input method can be exported in, like fcitx5's table."""
    name: str
    # The main file's extension, with its dot, like ".txt".
    extension: str
    export: Callable[[Language, Orthography], InputMethodExport]

@dataclass(frozen=True)
class TableRow:
    """One line of an input method table: a reading key, a Logogram's text, and its weight, higher first."""
    key: str
    text: str
    weight: int

def table_rows(language: Language, orthography: Orthography) -> list[TableRow]:
    """Every reading of every Logogram, by reading key, then best first, the way the in-app candidates rank them for that reading.

    The weight goes down with each row for the same key, so a table that sorts by weight keeps that order,
    and a Logogram you've picked more gets more, so it stays ahead.
    """
    index = ReadingIndex(language, orthography)
    by_key: dict[str, list[str]] = {}
    for logogram, readings in index.entries:
        for reading in readings:
            by_key.setdefault(reading.key, [])
    rows = []
    for key in sorted(by_key):
        texts: list[str] = []
        for candidate in index.candidates(key):
            if candidate.exact and candidate.logogram.text not in texts:
                texts.append(candidate.logogram.text)
        for place, text in enumerate(texts):
            rows.append(TableRow(key, text, len(texts) - place))
    return rows

def input_method_name(orthography: Orthography) -> str:
    """The name the input method is installed under: the Orthography's name, or its Script's if it has none."""
    return orthography.name.strip() or orthography.script.name

def _identifier(orthography: Orthography) -> str:
    # The input method's file and ID name, like xkb_layout_name: lowercase letters, digits and underscores, starting with a letter.
    return xkb_layout_name(input_method_name(orthography))

def _longest(rows: list[TableRow]) -> int:
    return max((len(row.key) for row in rows), default=1)

def _one_line(text: str) -> str:
    return " ".join(text.split())

def _font_note() -> str:
    return "Your Script's font needs to be installed too, so the Logograms show up. Export it from the Scripts page."

# Linux, fcitx5 (libime table)
#
# The text format libime's table dictionary reads (libime's tablebaseddictionary.cpp, loadText): options like KeyCode= and Length=,
# with lines starting with # as comments, then [Data], then one "key word" line per entry, separated by a space.
# Comments aren't allowed after [Data], so they all go before it. `libime_tabledict` turns it into the binary .main.dict.

def export_fcitx5(language: Language, orthography: Orthography) -> InputMethodExport:
    """Write an input method as a libime table source for fcitx5, with the .conf that adds it as an input method."""
    name = input_method_name(orthography)
    identifier = _identifier(orthography)
    rows = table_rows(language, orthography)
    lines = [
        f"# Made with Wordweaver. The input method of {_one_line(name)}.",
        f"# Turn it into {identifier}.main.dict with: libime_tabledict {identifier}.fcitx5.txt {identifier}.main.dict",
        f"KeyCode={READING_LETTERS}",
        f"Length={_longest(rows)}",
        "[Data]",
    ]
    lines += [f"{row.key} {row.text}" for row in rows]
    conf = [
        "[InputMethod]",
        f"Name={_one_line(name)}",
        "Icon=fcitx-table",
        f"Label={identifier[:2].upper()}",
        "LangCode=",
        "Addon=table",
        "Configurable=True",
        "",
        "[Table]",
        f"File=table/{identifier}.main.dict",
        # The candidates start in the table's order, and the ones you pick move up.
        "OrderPolicy=Freq",
        "PageSize=9",
        # A reading that's the start of a longer one offers those too, like ours.
        "ExactMatch=False",
        "AutoSelect=False",
        "Hint=False",
        "",
    ]
    instructions = (f"To install {name} for fcitx5 on Linux:\n"
                    f"1. Turn the table into fcitx5's format with libime's tool, from the libime package (libime-bin on Debian and Ubuntu):\n"
                    f"   libime_tabledict {identifier}.fcitx5.txt {identifier}.main.dict\n"
                    f"2. Copy {identifier}.main.dict into ~/.local/share/fcitx5/table/ and {identifier}.conf into "
                    "~/.local/share/fcitx5/inputmethod/, making the folders if they aren't there.\n"
                    "3. Restart fcitx5 with fcitx5 -r, then open Fcitx Configuration, untick Only Show Current Language, "
                    f"and add {name}.\n"
                    "4. Type a reading and pick the Logogram with Space or 1 to 9. Enter types the letters you typed.\n"
                    f"{_font_note()}")
    return InputMethodExport(f"{identifier}.fcitx5.txt", "\n".join(lines + [""]).encode("utf-8"), instructions,
                             ((f"{identifier}.conf", "\n".join(conf).encode("utf-8")),), _empty_warning(rows))

# Linux, IBus (ibus-table)
#
# The source format `ibus-table-createdb` reads (ibus-table's tabcreatedb.py): comments start with ###, the attributes go between
# BEGIN_DEFINITION and END_DEFINITION as NAME = value, and the table between BEGIN_TABLE and END_TABLE as key, phrase and
# frequency, separated by tabs.

def export_ibus(language: Language, orthography: Orthography) -> InputMethodExport:
    """Write an input method as an ibus-table source for IBus on Linux."""
    name = input_method_name(orthography)
    identifier = _identifier(orthography)
    rows = table_rows(language, orthography)
    lines = [
        "### Made with Wordweaver.",
        f"### Turn it into a table with: ibus-table-createdb -n {identifier}.db -s {identifier}.txt",
        "SCIM_Generic_Table_Phrase_Library_TEXT",
        "VERSION_1_0",
        "",
        "BEGIN_DEFINITION",
        # Worked out from the name, so it stays the same between exports, and installing it again replaces it.
        f"UUID = {uuid.uuid5(uuid.NAMESPACE_URL, 'wordweaver:' + name)}",
        f"SERIAL_NUMBER = {zlib.crc32('|'.join(f'{r.key}{r.text}{r.weight}' for r in rows).encode('utf-8'))}",
        f"NAME = {_one_line(name)}",
        f"DESCRIPTION = The {_one_line(name)} logography, made with Wordweaver",
        f"SYMBOL = {identifier[:2].upper()}",
        "LANGUAGES = ",
        "LAYOUT = us",
        f"VALID_INPUT_CHARS = {READING_LETTERS}",
        f"MAX_KEY_LENGTH = {_longest(rows)}",
        "SELECT_KEYS = 1,2,3,4,5,6,7,8,9",
        "AUTO_COMMIT = FALSE",
        "AUTO_SELECT = FALSE",
        "DEF_FULL_WIDTH_PUNCT = FALSE",
        "DEF_FULL_WIDTH_LETTER = FALSE",
        "USER_CAN_DEFINE_PHRASE = FALSE",
        "PINYIN_MODE = FALSE",
        "SUGGESTION_MODE = FALSE",
        # The ones you pick move up.
        "DYNAMIC_ADJUST = TRUE",
        "END_DEFINITION",
        "",
        "BEGIN_TABLE",
    ]
    lines += [f"{row.key}\t{row.text}\t{row.weight}" for row in rows]
    lines += ["END_TABLE", ""]
    instructions = (f"To install {name} for IBus on Linux:\n"
                    "1. Turn the table into IBus's format with ibus-table's tool, from the ibus-table package:\n"
                    f"   ibus-table-createdb -n {identifier}.db -s {identifier}.txt\n"
                    f"2. Copy {identifier}.db into ~/.local/share/ibus-table/byo-tables/, making the folder if it isn't there.\n"
                    "3. Restart IBus with ibus restart, then add it in IBus Preferences ▸ Input Method, "
                    "or on GNOME in Settings ▸ Keyboard ▸ Input Sources, where it's under Other.\n"
                    "4. Type a reading and pick the Logogram with Space or 1 to 9. Enter types the letters you typed.\n"
                    f"{_font_note()}")
    return InputMethodExport(f"{identifier}.txt", "\n".join(lines).encode("utf-8"), instructions, warnings=_empty_warning(rows))

# macOS (.inputplugin)
#
# The table input method format macOS installs on its own, described in Apple's "Create and use your own input source" help:
# UTF-16 text, with METHOD, ENCODE, PROMPT, DELIMITER, VERSION, MAXINPUTCODE and VALIDINPUTKEY lines, then the table between
# BEGINCHARACTER and ENDCHARACTER, each line a key, a tab, and its outputs joined by the DELIMITER. # starts a comment.

_MAC_DELIMITER = ","

def export_inputplugin(language: Language, orthography: Orthography) -> InputMethodExport:
    """Write an input method as a macOS .inputplugin, which macOS installs with a double-click."""
    name = input_method_name(orthography)
    rows = table_rows(language, orthography)
    warnings = list(_empty_warning(rows))
    outputs: dict[str, list[str]] = {}
    for row in rows:
        if _MAC_DELIMITER in row.text:
            warnings.append(f"A Logogram for “{row.key}” types a comma, which separates the candidates in this format, so it was left out.")
            continue
        outputs.setdefault(row.key, []).append(row.text)
    lines = [
        "# Made with Wordweaver.",
        "METHOD: TABLE",
        "ENCODE: Unicode",
        f"PROMPT: {_one_line(name)}",
        f"DELIMITER: {_MAC_DELIMITER}",
        "VERSION: 1.0",
        f"MAXINPUTCODE: {_longest(rows)}",
        f"VALIDINPUTKEY: {READING_LETTERS}",
        "BEGINCHARACTER",
    ]
    lines += [f"{key}\t{_MAC_DELIMITER.join(texts)}" for key, texts in outputs.items()]
    lines += ["ENDCHARACTER", ""]
    # UTF-16 with a byte order mark, like Apple's samples.
    data = "﻿".encode("utf-16-be") + "\n".join(lines).encode("utf-16-be")
    stem = file_stem(name)
    instructions = (f"To install {name} on a Mac:\n"
                    f"1. Double-click {stem}.inputplugin. macOS copies it into the Input Methods folder in your Library. "
                    "You can also copy it there yourself: in Finder, pick Go ▸ Go to Folder and type ~/Library/Input Methods.\n"
                    "2. Log out and back in.\n"
                    "3. Open System Settings ▸ Keyboard ▸ Text Input, click Edit, then +, "
                    f"and add {name}. Search for its name if it isn't where you look.\n"
                    "4. Pick it from the input menu in the menu bar, type a reading, and pick the Logogram from the candidates.\n"
                    f"{_font_note()}")
    return InputMethodExport(f"{stem}.inputplugin", data, instructions, warnings=tuple(warnings))

# Windows, and Rime anywhere (.schema.yaml and .dict.yaml)
#
# Rime's two plain-text files: the schema, which says the input method is a table of letter codes, and the dictionary,
# a YAML header between --- and ..., then one line per entry: the text, its code, and its weight, separated by tabs.
# JSON strings are valid YAML, so names are written with json.dumps.

def export_rime(language: Language, orthography: Orthography) -> InputMethodExport:
    """Write an input method as a Rime schema and dictionary, for Weasel on Windows, or Rime on any system."""
    name = input_method_name(orthography)
    identifier = _identifier(orthography)
    rows = table_rows(language, orthography)
    schema = [
        "# Made with Wordweaver.",
        "schema:",
        f"  schema_id: {identifier}",
        f"  name: {json.dumps(_one_line(name), ensure_ascii=False)}",
        '  version: "1.0"',
        f"  description: {json.dumps(f'The {_one_line(name)} logography, made with Wordweaver', ensure_ascii=False)}",
        "",
        "engine:",
        "  processors: [ascii_composer, recognizer, key_binder, speller, punctuator, selector, navigator, express_editor]",
        "  segmentors: [ascii_segmentor, matcher, abc_segmentor, punct_segmentor, fallback_segmentor]",
        "  translators: [punct_translator, table_translator]",
        "",
        "speller:",
        f"  alphabet: {READING_LETTERS}",
        "",
        "translator:",
        f"  dictionary: {identifier}",
        # A reading that's the start of a longer one offers those too, and each Logogram is typed on its own.
        "  enable_completion: true",
        "  enable_sentence: false",
        "  enable_user_dict: true",
        "",
    ]
    dictionary = [
        "# Made with Wordweaver.",
        "---",
        f"name: {identifier}",
        'version: "1.0"',
        "sort: by_weight",
        "...",
        "",
    ]
    dictionary += [f"{row.text}\t{row.key}\t{row.weight}" for row in rows]
    instructions = (f"To install {name} on Windows:\n"
                    "Windows' own input methods can't load a table of readings, so this is for Weasel, the free Rime input method.\n"
                    "1. Install Weasel from rime.im.\n"
                    f"2. Right-click the Weasel icon in the taskbar, pick User Folder, and copy {identifier}.schema.yaml and "
                    f"{identifier}.dict.yaml into it.\n"
                    "3. In that folder, make a file called default.custom.yaml with these lines, or add the last one to its schema_list "
                    "if it has one:\n"
                    "   patch:\n"
                    "     schema_list:\n"
                    f"       - schema: {identifier}\n"
                    "4. Right-click the Weasel icon and pick Deploy. Then switch to Weasel with Windows+Space, and to "
                    f"{name} with Ctrl+`.\n"
                    "5. Type a reading and pick the Logogram with Space or 1 to 9. Enter types the letters you typed.\n"
                    "The same files work with Rime on a Mac (Squirrel) and on Linux (ibus-rime or fcitx5-rime): put them in its user folder.\n"
                    f"{_font_note()}")
    return InputMethodExport(f"{identifier}.schema.yaml", "\n".join(schema).encode("utf-8"), instructions,
                             ((f"{identifier}.dict.yaml", "\n".join(dictionary + [""]).encode("utf-8")),), _empty_warning(rows))

def _empty_warning(rows: list[TableRow]) -> tuple[str, ...]:
    if rows:
        return ()
    return ("No Logogram has a reading yet, so the table is empty. Add Entry Rules, or turn on some readings.",)

FCITX5 = InputMethodFormat("Linux (fcitx5)", ".txt", export_fcitx5)
IBUS = InputMethodFormat("Linux (IBus)", ".txt", export_ibus)
INPUTPLUGIN = InputMethodFormat("macOS (.inputplugin)", ".inputplugin", export_inputplugin)
RIME = InputMethodFormat("Windows (Rime)", ".yaml", export_rime)

# Every format the input method can be exported in, for the Input Method card's buttons.
INPUT_METHOD_FORMATS: tuple[InputMethodFormat, ...] = (RIME, INPUTPLUGIN, FCITX5, IBUS)

__all__ = ["FCITX5", "IBUS", "INPUTPLUGIN", "INPUT_METHOD_FORMATS", "InputMethodExport", "InputMethodFormat", "READING_LETTERS", "RIME",
           "TableRow", "export_fcitx5", "export_ibus", "export_inputplugin", "export_rime", "input_method_name", "table_rows"]
