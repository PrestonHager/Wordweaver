# test/test_input_method_export.py
#
# The input method engines aren't installed here, so each export is parsed back the way the engine's own loader reads it:
# libime's TableBasedDictionary::loadText for fcitx5, ibus-table's tabcreatedb.py for IBus, the tags Apple's .inputplugin
# samples use for macOS, and Rime's dictionary layout for Weasel.

import configparser
import re
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from input_method_export import (INPUT_METHOD_FORMATS, READING_LETTERS, export_fcitx5, export_ibus, export_inputplugin, export_rime,
                                 table_rows)
from lexicon import Form
from logography_seed import seed_candidates, seed_logography
from orthography import WritingSystemType
from wordweaver_project import Project

def parse_libime(text: str) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Read a libime table source like loadText: options up to [Data], with # comments, then "key value" lines."""
    options: dict[str, str] = {}
    data: list[tuple[str, str]] = []
    in_data = False
    for raw in text.split("\n"):
        line = raw.strip()
        if not in_data:
            if line.startswith("#") or not line:
                continue
            if line == "[Data]":
                in_data = True
                continue
            key, _, value = line.partition("=")
            options[key] = value
            continue
        # After [Data] there are no comments: every line with a space is an entry, and other lines are skipped.
        parts = line.split(None, 1)
        if len(parts) == 2:
            data.append((parts[0], parts[1]))
    if not in_data:
        raise ValueError("file format is invalid")
    if not options.get("KeyCode"):
        raise ValueError("file format is invalid")
    return options, data

def parse_ibus(text: str) -> tuple[dict[str, str], list[tuple[str, str, int]]]:
    """Read an ibus-table source like tabcreatedb.py's parse_source and attribute_parser."""
    comment = re.compile(r"^###.*")
    blank = re.compile(r"^[ \t]*$")
    conf = re.compile(r"[^\t]*=[^\t]*")
    table = re.compile(r"([^\t]+)\t([^\t]+)\t([0-9]+)(\t.*)?$")
    attributes: dict[str, str] = {}
    rows: list[tuple[str, str, int]] = []
    section = None
    for line in text.split("\n"):
        if comment.match(line) or blank.match(line):
            continue
        stripped = line.strip()
        if section is None:
            if stripped in ("BEGIN_DEFINITION", "BEGIN_TABLE"):
                section = stripped
            continue
        if stripped == section.replace("BEGIN", "END"):
            section = None
            continue
        if section == "BEGIN_DEFINITION" and conf.match(line):
            match = re.fullmatch(r"(.*?)==?(.*)", line)
            assert match is not None
            attributes[match.group(1).strip().lower()] = match.group(2).strip()
        elif section == "BEGIN_TABLE":
            match = table.match(line)
            if match is None:
                raise ValueError(f"not a table line: {line!r}")
            rows.append((match.group(1), match.group(2), int(match.group(3))))
    return attributes, rows

def parse_inputplugin(data: bytes) -> tuple[dict[str, str], list[tuple[str, list[str]]]]:
    """Read a macOS .inputplugin: UTF-16, TAG: value lines, then key, tab, outputs between BEGINCHARACTER and ENDCHARACTER."""
    text = data.decode("utf-16")
    tags: dict[str, str] = {}
    rows: list[tuple[str, list[str]]] = []
    in_table = False
    ended = False
    for line in text.split("\n"):
        if line.startswith("#") or not line.strip():
            continue
        if line == "BEGINCHARACTER":
            in_table = True
        elif line == "ENDCHARACTER":
            in_table, ended = False, True
        elif in_table:
            key, _, outputs = line.partition("\t")
            rows.append((key, outputs.split(tags["DELIMITER"])))
        else:
            tag, _, value = line.partition(": ")
            tags[tag] = value
    if not ended:
        raise ValueError("no ENDCHARACTER")
    return tags, rows

class TestInputMethodExports(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("ʔ", "ə", "ŋ", "a", "s", "o", "l", "n"):
            self.language.inventory.add(symbol)
        lexicon = self.language.lexicon
        self.sun = lexicon.add(Form(["ʔ", "ə", "ŋ", "a"]), ["sun"])
        self.sand = lexicon.add(Form(["s", "a", "n"]), ["sand"])
        self.sunny = lexicon.add(Form(["s", "o", "l"]), ["sunny"])
        self.glyphs = self.project.scripts.add("Glyphs")
        self.logography = self.language.orthographies.add("Old Glyphs", self.glyphs, WritingSystemType.LOGOGRAPHY)
        seeded = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        self.text = {s.entry.id: s.grapheme.text or "" for s in seeded}
        rules = {s.entry.id: s.rule_id for s in seeded}
        # Two Logograms read as "sun": sand by a custom reading, and it was picked, so it comes first.
        self.logography.input_method.set_custom_readings(rules[self.sand.id], ["sun"])
        self.logography.input_method.record_pick(rules[self.sand.id])
        self.expected = {
            ("qenga", self.text[self.sun.id]), ("sun", self.text[self.sun.id]), ("san", self.text[self.sand.id]),
            ("sand", self.text[self.sand.id]), ("sun", self.text[self.sand.id]), ("sol", self.text[self.sunny.id]),
            ("sunny", self.text[self.sunny.id]),
        }

    def test_table_rows(self):
        rows = table_rows(self.language, self.logography)
        self.assertEqual({(row.key, row.text) for row in rows}, self.expected)
        # Sorted by key, and best first for each key, with a weight that goes down.
        self.assertEqual([row.key for row in rows], sorted(row.key for row in rows))
        sun = [row for row in rows if row.key == "sun"]
        self.assertEqual([row.text for row in sun], [self.text[self.sand.id], self.text[self.sun.id]])
        self.assertGreater(sun[0].weight, sun[1].weight)

    def test_fcitx5(self):
        exported = export_fcitx5(self.language, self.logography)
        self.assertEqual(exported.file_name, "old_glyphs.fcitx5.txt")
        options, data = parse_libime(exported.data.decode("utf-8"))
        self.assertEqual(options["KeyCode"], READING_LETTERS)
        self.assertEqual(set(data), self.expected)
        # libime refuses keys longer than Length, or with letters that aren't in KeyCode.
        length = int(options["Length"])
        for key, _ in data:
            self.assertLessEqual(len(key), length)
            self.assertTrue(set(key) <= set(options["KeyCode"]))
        # The table's order is the ranking.
        self.assertLess(data.index(("sun", self.text[self.sand.id])), data.index(("sun", self.text[self.sun.id])))
        # The .conf adds it as a table input method, pointing at the converted dictionary.
        (conf_name, conf_data), = exported.extra_files
        self.assertEqual(conf_name, "old_glyphs.conf")
        conf = configparser.ConfigParser(interpolation=None)
        conf.optionxform = str  # pyright: ignore[reportAttributeAccessIssue]  configparser lets you swap it.
        conf.read_string(conf_data.decode("utf-8"))
        self.assertEqual(conf["InputMethod"]["Name"], "Old Glyphs")
        self.assertEqual(conf["InputMethod"]["Addon"], "table")
        self.assertEqual(conf["Table"]["File"], "table/old_glyphs.main.dict")
        self.assertIn("libime_tabledict old_glyphs.fcitx5.txt old_glyphs.main.dict", exported.instructions)
        self.assertIn("~/.local/share/fcitx5/table/", exported.instructions)
        self.assertEqual(exported.warnings, ())

    def test_ibus(self):
        exported = export_ibus(self.language, self.logography)
        self.assertEqual(exported.file_name, "old_glyphs.txt")
        text = exported.data.decode("utf-8")
        self.assertTrue(text.split("\n")[2:4] == ["SCIM_Generic_Table_Phrase_Library_TEXT", "VERSION_1_0"])
        attributes, rows = parse_ibus(text)
        self.assertEqual(attributes["name"], "Old Glyphs")
        self.assertEqual(attributes["valid_input_chars"], READING_LETTERS)
        self.assertEqual(attributes["pinyin_mode"], "FALSE")
        self.assertEqual(attributes["select_keys"], "1,2,3,4,5,6,7,8,9")
        self.assertLess(int(attributes["serial_number"]), 2 ** 32)
        self.assertEqual({(key, phrase) for key, phrase, _ in rows}, self.expected)
        for key, _, _ in rows:
            self.assertLessEqual(len(key), int(attributes["max_key_length"]))
        sun = [(phrase, freq) for key, phrase, freq in rows if key == "sun"]
        self.assertEqual(sun[0][0], self.text[self.sand.id])
        self.assertGreater(sun[0][1], sun[1][1])
        # The same table exports with the same UUID, so installing it again replaces it.
        self.assertEqual(parse_ibus(export_ibus(self.language, self.logography).data.decode("utf-8"))[0]["uuid"], attributes["uuid"])
        self.assertIn("ibus-table-createdb -n old_glyphs.db -s old_glyphs.txt", exported.instructions)

    def test_inputplugin(self):
        exported = export_inputplugin(self.language, self.logography)
        self.assertEqual(exported.file_name, "Old Glyphs.inputplugin")
        # UTF-16 with a byte order mark.
        self.assertTrue(exported.data.startswith(b"\xfe\xff"))
        tags, rows = parse_inputplugin(exported.data)
        self.assertEqual(tags["METHOD"], "TABLE")
        self.assertEqual(tags["ENCODE"], "Unicode")
        self.assertEqual(tags["PROMPT"], "Old Glyphs")
        self.assertEqual(tags["VALIDINPUTKEY"], READING_LETTERS)
        self.assertEqual({(key, text) for key, texts in rows for text in texts}, self.expected)
        self.assertEqual(dict(rows)["sun"], [self.text[self.sand.id], self.text[self.sun.id]])
        for key, _ in rows:
            self.assertLessEqual(len(key), int(tags["MAXINPUTCODE"]))
        self.assertIn("~/Library/Input Methods", exported.instructions)

    def test_rime(self):
        exported = export_rime(self.language, self.logography)
        self.assertEqual(exported.file_name, "old_glyphs.schema.yaml")
        schema = exported.data.decode("utf-8")
        self.assertIn("  schema_id: old_glyphs\n", schema)
        self.assertIn('  name: "Old Glyphs"\n', schema)
        self.assertIn("  dictionary: old_glyphs\n", schema)
        self.assertIn(f"  alphabet: {READING_LETTERS}\n", schema)
        (dict_name, dict_data), = exported.extra_files
        self.assertEqual(dict_name, "old_glyphs.dict.yaml")
        header, _, body = dict_data.decode("utf-8").partition("\n...\n")
        self.assertIn("---\nname: old_glyphs\n", header)
        self.assertIn("sort: by_weight", header)
        rows = [line.split("\t") for line in body.split("\n") if line and not line.startswith("#")]
        for row in rows:
            self.assertEqual(len(row), 3)
            self.assertTrue(row[2].isdigit())
        self.assertEqual({(code, text) for text, code, _ in rows}, self.expected)
        self.assertIn("- schema: old_glyphs", exported.instructions)

    def test_an_empty_table_warns(self):
        method = self.logography.input_method
        method.form_readings = method.gloss_readings = False
        for rule in self.logography.entry_rules:
            method.set_custom_readings(rule.id, [])
        for input_format in INPUT_METHOD_FORMATS:
            exported = input_format.export(self.language, self.logography)
            self.assertEqual(len(exported.warnings), 1, input_format.name)
        # The fcitx5 table is still one libime reads.
        options, data = parse_libime(export_fcitx5(self.language, self.logography).data.decode("utf-8"))
        self.assertEqual((options["Length"], data), ("1", []))

if __name__ == '__main__':
    unittest.main()
