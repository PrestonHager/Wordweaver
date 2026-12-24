# test/test_orthographies.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from orthography import WritingSystemType
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

def spellings(project: Project) -> list:
    # Every Entry's spelling in every Orthography of every Language, which should survive a save.
    return [(language.name, orthography.name, entry.id, orthography.spell(entry).text())
            for language in project.languages for orthography in language.orthographies for entry in language.lexicon]

def snapshot(project: Project) -> list:
    # Everything about the Orthographies that should survive a save, in order.
    return [(language.id, [(o.id, o.name, o.script.id, o.writing_system_type, o is language.orthographies.primary,
                            [(r.id, r.phonemes, r.grapheme_ids) for r in o.rules]) for o in language.orthographies])
            for language in project.languages]

class TestOrthographies(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.orthographies = self.language.orthographies

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def alphabet(self, name: str = "Romanization", language=None):
        # A small alphabet with the digraph sh for /ʃ/, and c for the /ts/ sequence.
        orthography = (language or self.language).orthographies.add(name, self.latin)
        for phonemes, text in (("ʃ", "sh"), ("s", "s"), ("h", "h"), ("t", "t"), ("a", "a"), ("i", "i"), ("ts", "c")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        return orthography

    def test_add_rename_and_remove_orthographies(self):
        native = self.orthographies.add(" Native ", self.latin)
        roman = self.orthographies.add("Romanization", self.latin, WritingSystemType.ABJAD)
        self.assertEqual([o.name for o in self.orthographies], ["Native", "Romanization"])
        self.assertIs(native.script, self.latin)
        self.assertEqual(roman.writing_system_type, WritingSystemType.ABJAD)
        self.orthographies.rename(roman, "Roman")
        self.assertIs(self.orthographies.find(" roman "), roman)
        self.orthographies.remove(roman)
        self.assertEqual(list(self.orthographies), [native])
        self.assertNotIn(roman, self.orthographies)
        with self.assertRaises(KeyError):
            self.orthographies.remove(roman)
        self.orthographies.move(self.orthographies.add("Other", self.latin), 0)
        self.assertEqual([o.name for o in self.orthographies], ["Other", "Native"])

    def test_names_must_be_unique_in_a_language_and_not_blank(self):
        native = self.orthographies.add("Native", self.latin)
        other = self.orthographies.add("Other", self.latin)
        with self.assertRaises(ValueError):
            self.orthographies.add("  ", self.latin)
        with self.assertRaises(ValueError):
            self.orthographies.add("NATIVE", self.latin)
        with self.assertRaises(ValueError):
            self.orthographies.rename(other, "native")
        self.orthographies.rename(native, "NATIVE")
        # Another Language can use the same name.
        self.project.add_language("Otherish").orthographies.add("Native", self.latin)

    def test_one_orthography_is_primary(self):
        self.assertIsNone(self.orthographies.primary)
        native = self.orthographies.add("Native", self.latin)
        roman = self.orthographies.add("Romanization", self.latin)
        # The first one is primary until another is picked.
        self.assertIs(self.orthographies.primary, native)
        self.orthographies.primary = roman
        self.assertIs(self.orthographies.primary, roman)
        self.assertEqual(self.orthographies.by_primary(), [roman, native])
        # Removing the primary one makes the first one left primary.
        self.orthographies.remove(roman)
        self.assertIs(self.orthographies.primary, native)
        self.orthographies.remove(native)
        self.assertIsNone(self.orthographies.primary)
        stranger = self.project.add_language("Otherish").orthographies.add("Theirs", self.latin)
        with self.assertRaises(KeyError):
            self.orthographies.primary = stranger

    def test_writing_system_type_is_only_a_label(self):
        orthography = self.alphabet()
        entry = self.language.lexicon.add(Form(["ʃ", "a", "t", "s", "i"]), ["hello"])
        before = orthography.spell(entry).text()
        for kind in WritingSystemType:
            orthography.writing_system_type = kind
            self.assertEqual(orthography.spell(entry).text(), before)
        self.assertEqual(str(WritingSystemType.LOGOGRAPHY), "Logography")
        with self.assertRaises(ValueError):
            orthography.writing_system_type = 9  # pyright: ignore[reportAttributeAccessIssue]  Testing a bad value.

    def test_digraphs_spell_longest_match_first(self):
        orthography = self.alphabet()
        # /ʃ/ is written with two Graphemes, and the /ts/ rule beats /t/ and /s/ on their own.
        self.assertEqual(orthography.spell(Form(["ʃ", "a", "t", "s", "a"])).text(), "shaca")
        self.assertEqual(orthography.spell(Form(["t", "a", "s"])).text(), "tas")
        spelling = orthography.spell(Form(["t", "s", "a"]))
        self.assertEqual([piece.phonemes for piece in spelling.pieces], [("t", "s"), ("a",)])
        self.assertEqual([g.text for g in spelling.graphemes], ["c", "a"])
        self.assertTrue(spelling.is_complete)
        # The order doesn't matter between rules of different lengths.
        rule = next(r for r in orthography.rules if r.phonemes == ("t", "s"))
        orthography.move_rule(rule, len(orthography))
        self.assertEqual(orthography.spell(Form(["t", "s", "a"])).text(), "ca")
        # A three-Phoneme rule beats both.
        orthography.add_rule(["t", "s", "a"], orthography.parse_graphemes("z"))
        self.assertEqual(orthography.spell(Form(["t", "s", "a", "t", "s", "i"])).text(), "zci")

    def test_earlier_rule_wins_a_tie(self):
        orthography = self.orthographies.add("Native", self.latin)
        k = orthography.add_rule(["k"], orthography.parse_graphemes("k"))
        c = orthography.add_rule(["k"], orthography.parse_graphemes("c"))
        self.assertEqual(orthography.spell(Form(["k"])).text(), "k")
        orthography.move_rule(c, 0)
        self.assertEqual(orthography.rules, [c, k])
        self.assertEqual(orthography.spell(Form(["k"])).text(), "c")

    def test_edit_and_remove_rules(self):
        orthography = self.orthographies.add("Native", self.latin)
        rule = orthography.add_rule(Form(["ʃ"]), orthography.parse_graphemes("x"))
        orthography.set_rule(rule, graphemes=orthography.parse_graphemes("sh"))
        self.assertEqual((rule.phonemes, rule.notation), (("ʃ",), "ʃ"))
        orthography.set_rule(rule, phonemes=["t", "ʃ"])
        self.assertEqual(orthography.spell(Form(["t", "ʃ"])).text(), "sh")
        # Bad changes leave the rule as it was.
        with self.assertRaises(ValueError):
            orthography.set_rule(rule, phonemes=[])
        with self.assertRaises(ValueError):
            orthography.set_rule(rule, phonemes=["t", " "])
        self.assertEqual(rule.phonemes, ("t", "ʃ"))
        orthography.remove_rule(rule)
        self.assertEqual(len(orthography), 0)
        with self.assertRaises(KeyError):
            orthography.remove_rule(rule)
        with self.assertRaises(KeyError):
            self.orthographies.add("Other", self.latin).set_rule(rule, ["a"])

    def test_graphemes_have_to_be_in_the_script(self):
        orthography = self.orthographies.add("Native", self.latin)
        cyrillic = self.project.scripts.add_from_preset("Cyrillic")
        with self.assertRaises(ValueError):
            orthography.add_rule(["a"], [cyrillic.graphemes[0]])
        with self.assertRaises(ValueError):
            orthography.add_rule(["a"], [cyrillic.graphemes[0].id])
        with self.assertRaises(ValueError):
            orthography.parse_graphemes("aж")
        self.assertEqual(len(orthography), 0)
        # IDs work as well as Graphemes.
        a = self.latin.grapheme_for(ord("a"))
        assert a is not None
        self.assertEqual(orthography.add_rule(["a"], [a.id]).grapheme_ids, (a.id,))

    def test_parse_graphemes(self):
        tengwar = self.project.scripts.add("Tengwar", font="Tengwar Annatar")
        tinco = tengwar.add_grapheme("U+E000", "tinco")
        parma = tengwar.add_grapheme(chr(0xE001), "parma")
        orthography = self.orthographies.add("Tengwar", tengwar)
        # Private Use Graphemes can be typed as code points, or pasted, and spaces don't count.
        self.assertEqual(orthography.parse_graphemes(f"U+E000 {chr(0xE001)}u+e000"), [tinco, parma, tinco])
        self.assertEqual(orthography.parse_graphemes("  "), [])

    def test_rule_can_write_nothing(self):
        orthography = self.alphabet()
        # Like a silent Phoneme. It still counts as spelled, so it isn't a gap.
        orthography.add_rule(["ʔ"], [])
        spelling = orthography.spell(Form(["ʔ", "a", "t"]))
        self.assertEqual(spelling.text(), "at")
        self.assertTrue(spelling.is_complete)

    def test_gap_report(self):
        orthography = self.alphabet()
        lexicon = self.language.lexicon
        fine = lexicon.add(Form(["ʃ", "a"]), ["fine"])
        theta = lexicon.add(Form(["θ", "a", "θ", "i", "k"]), ["broken"])
        lexicon.add_generated(Form())
        spelling = orthography.spell(theta)
        self.assertFalse(spelling.is_complete)
        self.assertEqual(spelling.text(), "?a?i?")
        self.assertEqual(spelling.text(gap="_"), "_a_i_")
        self.assertEqual(spelling.missing, ("θ", "k"))
        # Only the Forms it can't spell are listed, with the Phonemes that had no rule and where they are.
        gaps = self.language.spelling_gaps(orthography)
        self.assertEqual([gap.entry for gap in gaps], [theta])
        self.assertEqual(gaps[0].missing, ("θ", "k"))
        self.assertEqual(gaps[0].positions, (0, 2, 4))
        self.assertTrue(orthography.spell(fine).is_complete)
        # Filling the gaps empties the report.
        orthography.add_rule(["θ"], orthography.parse_graphemes("th"))
        orthography.add_rule(["k"], orthography.parse_graphemes("k"))
        self.assertEqual(self.language.spelling_gaps(orthography), [])
        self.assertEqual(orthography.spell(theta).text(), "thathik")
        with self.assertRaises(KeyError):
            self.project.add_language("Otherish").spelling_gaps(orthography)

    def test_two_languages_share_one_script(self):
        # Both write with the same Latin Script, but spell /ʃ/ differently.
        other = self.project.add_language("Otherish")
        ours = self.orthographies.add("Ours", self.latin)
        theirs = other.orthographies.add("Theirs", self.latin)
        for orthography, sh in ((ours, "sh"), (theirs, "x")):
            orthography.add_rule(["ʃ"], orthography.parse_graphemes(sh))
            orthography.add_rule(["a"], orthography.parse_graphemes("a"))
        form = Form(["ʃ", "a"])
        self.assertEqual(ours.spell(form).text(), "sha")
        self.assertEqual(theirs.spell(form).text(), "xa")
        self.assertIs(ours.spell(form).graphemes[-1], theirs.spell(form).graphemes[-1])
        # Changing the shared Script shows up in both.
        x = self.latin.grapheme_for(ord("x"))
        assert x is not None
        self.latin.set_code_point(x, "U+0161")
        self.assertEqual(theirs.spell(form).text(), "ša")
        self.assertEqual(ours.spell(form).text(), "sha")
        loaded = self.round_trip()
        self.assertEqual(spellings(loaded), spellings(self.project))
        self.assertIs(loaded.languages[0].orthographies.primary.script, loaded.languages[1].orthographies.primary.script)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_spell_an_entry(self):
        orthography = self.alphabet()
        entry = self.language.lexicon.add(Form(["t", "a", "ʃ", "i"]), ["word"])
        self.assertEqual(orthography.spell(entry).text(), "tashi")
        self.assertEqual(str(orthography.spell(entry)), "tashi")

    def test_removing_a_script_removes_its_orthographies(self):
        cyrillic = self.project.scripts.add_from_preset("Cyrillic")
        latin = self.orthographies.add("Latin", self.latin)
        native = self.orthographies.add("Native", cyrillic)
        other = self.project.add_language("Otherish").orthographies.add("Theirs", cyrillic)
        self.orthographies.primary = native
        self.assertEqual(self.orthographies.using(cyrillic), [native])
        self.project.scripts.remove(cyrillic)
        self.assertEqual(list(self.orthographies), [latin])
        self.assertIs(self.orthographies.primary, latin)
        self.assertNotIn(other, self.project.languages[1].orthographies)
        self.assertEqual(self.round_trip().languages[1].orthographies.primary, None)

    def test_removing_a_grapheme_breaks_its_rules(self):
        orthography = self.alphabet()
        sh = next(r for r in orthography.rules if r.phonemes == ("ʃ",))
        h = self.latin.grapheme_for(ord("h"))
        assert h is not None
        self.latin.remove_grapheme(h)
        # The rule is kept, but spells nothing, so its Phonemes show up as gaps until it's fixed.
        self.assertTrue(orthography.is_broken(sh))
        self.assertEqual(orthography.graphemes_of(sh)[1], None)
        spelling = orthography.spell(Form(["ʃ", "a"]))
        self.assertEqual((spelling.text(), spelling.missing), ("?a", ("ʃ",)))
        # It saves and loads as it is.
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        loaded_orthography = loaded.languages[0].orthographies.primary
        assert loaded_orthography is not None
        self.assertTrue(loaded_orthography.is_broken(loaded_orthography.get_rule(sh.id)))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        orthography.set_rule(sh, graphemes=orthography.parse_graphemes("s"))
        self.assertFalse(orthography.is_broken(sh))

    def test_round_trip(self):
        self.alphabet()
        tengwar = self.project.scripts.add("Tengwar", font="Tengwar Annatar")
        tengwar.add_grapheme("U+E000", "tinco")
        native = self.orthographies.add("Native", tengwar, WritingSystemType.ABUGIDA)
        native.add_rule(["t"], native.parse_graphemes("U+E000"))
        native.add_rule(["ʔ"], [])
        self.orthographies.primary = native
        self.orthographies.move(native, 0)
        self.project.add_language("Otherish").orthographies.add("Empty", self.latin, WritingSystemType.FEATURAL)
        lexicon = self.language.lexicon
        for phonemes in (["ʃ", "a", "t", "s", "i"], ["θ", "a"], ["t", "ʔ", "a"]):
            lexicon.add(Form(phonemes), ["word"])
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        self.assertEqual(spellings(loaded), spellings(self.project))
        self.assertEqual([gap.entry.id for gap in loaded.languages[0].spelling_gaps(loaded.languages[0].orthographies.find("Romanization"))],  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
                         [gap.entry.id for gap in self.language.spelling_gaps(self.orthographies.find("Romanization"))])  # pyright: ignore[reportArgumentType]  Same.
        # And it saves the same again.
        self.assertFalse(loaded.is_dirty)

    def test_ids_are_stable_and_never_reused(self):
        orthography = self.alphabet()
        rule = orthography.rules[0]
        orthography.remove_rule(rule)
        self.assertNotEqual(orthography.add_rule(["a"], []).id, rule.id)
        self.orthographies.remove(orthography)
        loaded = self.round_trip()
        new = loaded.languages[0].orthographies.add("New", loaded.scripts.find("Latin"))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        self.assertGreater(new.id, max(orthography.id, rule.id))

    def test_edits_save_as_patches(self):
        orthography = self.alphabet()
        gone = self.orthographies.add("Gone", self.latin)
        gone.add_rule(["a"], gone.parse_graphemes("a"))
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.orthographies.rename(orthography, "Roman")
        orthography.writing_system_type = WritingSystemType.ABJAD
        orthography.set_rule(orthography.rules[0], graphemes=orthography.parse_graphemes("x"))
        orthography.move_rule(orthography.rules[0], 3)
        orthography.remove_rule(orthography.rules[1])
        orthography.add_rule(["k"], orthography.parse_graphemes("k"))
        self.orthographies.primary = gone
        self.orthographies.remove(gone)
        self.orthographies.add("New", self.latin)
        self.orthographies.primary = self.orthographies.find("New")  # pyright: ignore[reportAttributeAccessIssue]  It's there.
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        loaded = Project.load(self.file)
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        self.assertFalse(self.project.is_dirty)

    def test_file_without_orthographies_loads(self):
        # Files from before Orthographies don't have the chunks or the primary Orthography.
        self.language.lexicon.add("ta", ["one"])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        self.assertEqual(contents.records(ChunkType.ORTHOGRAPHIES), [])
        self.assertEqual(contents.records(ChunkType.SPELLING_RULES), [])
        loaded = Project.load(self.file)
        self.assertEqual(len(loaded.languages[0].orthographies), 0)
        self.assertIsNone(loaded.languages[0].orthographies.primary)

    def test_unknown_writing_system_type_loads_as_an_alphabet(self):
        orthography = self.orthographies.add("Native", self.latin, WritingSystemType.SYLLABARY)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.ORTHOGRAPHIES][orthography.id].writing_system_type = 42  # pyright: ignore[reportAttributeAccessIssue]  A type from a newer version.
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0].orthographies.get(orthography.id)
        self.assertEqual(loaded.writing_system_type, WritingSystemType.ALPHABET)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def corrupt(self, change):
        # Save two Orthographies with some rules, break the file with `change`, and check it won't load.
        orthography = self.alphabet()
        self.orthographies.add("Other", self.latin)
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, orthography)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_orthography_of_a_missing_language_is_corrupt(self):
        def change(contents, orthography):
            contents._records[ChunkType.ORTHOGRAPHIES][orthography.id].language_id = 9999
        self.corrupt(change)

    def test_orthography_with_a_missing_script_is_corrupt(self):
        def change(contents, orthography):
            contents._records[ChunkType.ORTHOGRAPHIES][orthography.id].script_id = 9999
        self.corrupt(change)

    def test_orthographies_with_the_same_name_are_corrupt(self):
        def change(contents, orthography):
            other = next(r for r in contents.records(ChunkType.ORTHOGRAPHIES) if r.id != orthography.id)
            other.name = contents._records[ChunkType.ORTHOGRAPHIES][orthography.id].name
        self.corrupt(change)

    def test_nameless_orthography_is_corrupt(self):
        def change(contents, orthography):
            contents._records[ChunkType.ORTHOGRAPHIES][orthography.id].name = 0
        self.corrupt(change)

    def test_primary_orthography_of_another_language_is_corrupt(self):
        def change(contents, orthography):
            contents._records[ChunkType.LANGUAGES][self.language.id].primary_orthography_id = 9999
        self.corrupt(change)

    def test_rule_of_a_missing_orthography_is_corrupt(self):
        def change(contents, orthography):
            contents._records[ChunkType.SPELLING_RULES][orthography.rules[0].id].orthography_id = 9999
        self.corrupt(change)

    def test_rule_without_phonemes_is_corrupt(self):
        def change(contents, orthography):
            del contents._records[ChunkType.SPELLING_RULES][orthography.rules[0].id].phonemes[:]
        self.corrupt(change)

    def test_rule_writing_another_scripts_grapheme_is_corrupt(self):
        def change(contents, orthography):
            greek = next(r for r in contents.records(ChunkType.GRAPHEMES) if r.script_id != self.latin.id)
            contents._records[ChunkType.SPELLING_RULES][orthography.rules[0].id].grapheme_ids.append(greek.id)
        self.corrupt(change)

    def test_chunks_are_critical(self):
        # An older app that doesn't know Orthographies has to refuse the file instead of dropping them.
        self.assertEqual(ChunkType.ORTHOGRAPHIES % 2, 1)
        self.assertEqual(ChunkType.SPELLING_RULES % 2, 1)
        self.assertIsInstance(pb.SpellingRule(), pb.SpellingRule)

if __name__ == "__main__":
    unittest.main()
