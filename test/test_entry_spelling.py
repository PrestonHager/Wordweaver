# test/test_entry_spelling.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form, MorphemeRole
from orthography import WritingSystemType
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

def snapshot(project: Project) -> list:
    # Every Entry-level rule, which should survive a save.
    return [(language.id, [(o.id, [(r.id, r.entry_id, r.grapheme_ids) for r in o.entry_rules]) for o in language.orthographies])
            for language in project.languages]

def spellings(project: Project) -> list:
    return [(orthography.name, entry.id, orthography.spell(entry).text())
            for language in project.languages for orthography in language.orthographies for entry in language.lexicon]

class TestEntrySpelling(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        # A small logography in a Private Use script: one logogram each for "sun", "water", and "fire".
        self.glyphs = self.project.scripts.add("Glyphs", font="Glyph Sans")
        self.sun_glyph = self.glyphs.add_grapheme("U+E000", "sun")
        self.water_glyph = self.glyphs.add_grapheme("U+E001", "water")
        self.fire_glyph = self.glyphs.add_grapheme("U+E002", "fire")
        self.mark = self.glyphs.add_grapheme("U+E003", "plural mark")
        self.sun = self.lexicon.add(Form(["s", "o", "l"]), ["sun"])
        self.water = self.lexicon.add(Form(["a", "k", "a"]), ["water"])
        self.fire = self.lexicon.add(Form(["p", "a"]), ["fire"])
        self.logography = self.language.orthographies.add("Glyphs", self.glyphs, WritingSystemType.LOGOGRAPHY)

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_spell_a_small_logography(self):
        self.logography.add_entry_rule(self.sun, [self.sun_glyph])
        self.logography.add_entry_rule(self.water, [self.water_glyph, self.mark])
        self.assertEqual(self.logography.spell(self.sun).text(), "")
        spelling = self.logography.spell(self.water)
        self.assertEqual(spelling.graphemes, (self.water_glyph, self.mark))
        self.assertTrue(spelling.is_complete)
        self.assertTrue(all(piece.is_entry_level for piece in spelling.pieces))
        # The piece covers the whole Form.
        self.assertEqual(spelling.pieces[0].phonemes, ("a", "k", "a"))
        # With no sound-level rules, an Entry without a logogram is a gap, one ? per Phoneme.
        self.assertEqual(self.logography.spell(self.fire).text(), "??")
        self.assertEqual([gap.entry for gap in self.language.spelling_gaps(self.logography)], [self.fire])
        self.assertEqual(self.language.spelling_gaps(self.logography)[0].missing, ("p", "a"))

    def test_entry_level_rules_win_over_sound_level_ones(self):
        latin = self.project.scripts.add_from_preset("Latin")
        mixed = self.language.orthographies.add("Mixed", self.glyphs)
        for phoneme, glyph in (("s", self.sun_glyph), ("o", self.water_glyph), ("l", self.fire_glyph)):
            mixed.add_rule([phoneme], [glyph])
        self.assertEqual(mixed.spell(self.sun).text(), "")
        mixed.add_entry_rule(self.sun, [self.mark])
        self.assertEqual(mixed.spell(self.sun).text(), "")
        # A bare Form isn't an Entry, so it's spelled by sound.
        self.assertEqual(mixed.spell(self.sun.form).text(), "")
        # It also follows the Entry when its Form changes.
        self.lexicon.edit(self.sun, form=Form(["s", "u"]))
        self.assertEqual(mixed.spell(self.sun).text(), "")
        # And the Writing System Type is still only a label: an alphabet can have Entry-level rules too, like for "&".
        roman = self.language.orthographies.add("Roman", latin)
        roman.add_entry_rule(self.fire, roman.parse_graphemes("x"))
        self.assertEqual(roman.spell(self.fire).text(), "x")

    def test_add_change_and_remove_entry_rules(self):
        rule = self.logography.add_entry_rule(self.sun, [self.sun_glyph.id])
        self.assertIs(self.logography.entry_rule_for(self.sun), rule)
        self.assertIs(self.logography.entry_rule_for(self.sun.id), rule)
        self.assertIs(self.logography.get_entry_rule(rule.id), rule)
        self.assertEqual(rule.entry_id, self.sun.id)
        # Each Entry has at most one, and it has to write something.
        with self.assertRaises(ValueError):
            self.logography.add_entry_rule(self.sun, [self.water_glyph])
        with self.assertRaises(ValueError):
            self.logography.add_entry_rule(self.water, [])
        self.logography.set_entry_rule(rule, [self.fire_glyph, self.mark])
        self.assertEqual(rule.grapheme_ids, (self.fire_glyph.id, self.mark.id))
        with self.assertRaises(ValueError):
            self.logography.set_entry_rule(rule, [])
        self.assertEqual(rule.grapheme_ids, (self.fire_glyph.id, self.mark.id))
        water = self.logography.add_entry_rule(self.water, [self.water_glyph])
        self.assertEqual(self.logography.entry_rules, [rule, water])
        self.logography.remove_entry_rule(rule)
        self.assertEqual(self.logography.entry_rules, [water])
        self.assertIsNone(self.logography.entry_rule_for(self.sun))
        with self.assertRaises(KeyError):
            self.logography.remove_entry_rule(rule)
        with self.assertRaises(KeyError):
            self.logography.set_entry_rule(rule, [self.sun_glyph])
        # The sound-level rules are a separate list.
        self.assertEqual(self.logography.rules, [])
        self.assertNotEqual(self.logography.add_entry_rule(self.sun, [self.sun_glyph]).id, rule.id)

    def test_graphemes_have_to_be_in_the_script(self):
        latin = self.project.scripts.add_from_preset("Latin")
        a = latin.grapheme_for(ord("a"))
        with self.assertRaises(ValueError):
            self.logography.add_entry_rule(self.sun, [a])  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        with self.assertRaises(ValueError):
            self.logography.add_entry_rule(self.sun, [9999])
        self.assertEqual(self.logography.entry_rules, [])

    def test_words_built_from_morphemes_spell_as_their_logograms(self):
        for entry in (self.sun, self.water, self.fire):
            self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        # "steam" is built from fire and water, and its Form has changed from just putting them together.
        steam = self.lexicon.add(Form(["p", "a", "k", "a"]), ["steam"])
        self.lexicon.set_morphemes(steam, [self.fire, self.water])
        self.logography.add_entry_rule(self.fire, [self.fire_glyph])
        # One Morpheme without a logogram, so the whole word is spelled by sound, which here is all gaps.
        self.assertEqual(self.logography.spell(steam).text(), "????")
        self.logography.add_entry_rule(self.water, [self.water_glyph])
        spelling = self.logography.spell(steam)
        self.assertEqual(spelling.text(), "")
        self.assertEqual([piece.rule.entry_id for piece in spelling.pieces], [self.fire.id, self.water.id])  # pyright: ignore[reportOptionalMemberAccess, reportAttributeAccessIssue]  They're all Entry-level.
        self.assertEqual(spelling.pieces[0].phonemes, ("p", "a", "k", "a"))
        self.assertNotIn(steam, [gap.entry for gap in self.language.spelling_gaps(self.logography)])
        # Its own logogram wins over its Morphemes'.
        self.logography.add_entry_rule(steam, [self.mark])
        self.assertEqual(self.logography.spell(steam).text(), "")

    def test_removing_a_grapheme_breaks_its_entry_rules(self):
        latin = self.project.scripts.add_from_preset("Latin")
        mixed = self.language.orthographies.add("Mixed", latin)
        for phoneme in "pa":
            mixed.add_rule([phoneme], mixed.parse_graphemes(phoneme))
        rule = mixed.add_entry_rule(self.fire, mixed.parse_graphemes("f"))
        self.assertEqual(mixed.spell(self.fire).text(), "f")
        f = latin.grapheme_for(ord("f"))
        assert f is not None
        latin.remove_grapheme(f)
        # The rule is kept but spells nothing, so the Entry falls back to its sound.
        self.assertTrue(mixed.is_broken(rule))
        self.assertEqual(mixed.spell(self.fire).text(), "pa")
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        loaded_mixed = loaded.languages[0].orthographies.find("Mixed")
        assert loaded_mixed is not None
        self.assertTrue(loaded_mixed.is_broken(loaded_mixed.get_entry_rule(rule.id)))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.

    def test_removing_an_entry_removes_its_entry_rules(self):
        self.logography.add_entry_rule(self.sun, [self.sun_glyph])
        water = self.logography.add_entry_rule(self.water, [self.water_glyph])
        self.lexicon.remove(self.sun)
        self.assertEqual(self.logography.entry_rules, [water])
        # And the file still loads.
        self.assertEqual(snapshot(self.round_trip()), snapshot(self.project))

    def test_round_trip(self):
        self.logography.add_entry_rule(self.sun, [self.sun_glyph])
        self.logography.add_entry_rule(self.water, [self.water_glyph, self.mark])
        self.logography.add_rule(["p"], [self.fire_glyph])
        other = self.project.add_language("Otherish")
        other_fire = other.lexicon.add("fo", ["fire"])
        other.orthographies.add("Glyphs", self.glyphs).add_entry_rule(other_fire, [self.fire_glyph])
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        self.assertEqual(spellings(loaded), spellings(self.project))
        # The rules point at their Entries by ID.
        loaded_orthography = loaded.languages[0].orthographies.primary
        assert loaded_orthography is not None
        self.assertEqual(loaded_orthography.spell(loaded.languages[0].lexicon.get(self.water.id)).text(), "")  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        self.assertFalse(loaded.is_dirty)

    def test_edits_save_as_patches(self):
        sun = self.logography.add_entry_rule(self.sun, [self.sun_glyph])
        water = self.logography.add_entry_rule(self.water, [self.water_glyph])
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        self.logography.set_entry_rule(sun, [self.mark])
        self.logography.remove_entry_rule(water)
        self.logography.add_entry_rule(self.fire, [self.fire_glyph])
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(snapshot(Project.load(self.file)), snapshot(self.project))
        self.assertFalse(self.project.is_dirty)

    def test_file_without_entry_rules_loads(self):
        self.project.save(self.file)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.ENTRY_SPELLING_RULES), [])
        self.assertEqual(Project.load(self.file).languages[0].orthographies.primary.entry_rules, [])  # pyright: ignore[reportOptionalMemberAccess]  It's there.

    def corrupt(self, change):
        # Save some Entry-level rules, break the file with `change`, and check it won't load.
        self.logography.add_entry_rule(self.sun, [self.sun_glyph])
        self.logography.add_entry_rule(self.water, [self.water_glyph])
        self.project.scripts.add_from_preset("Greek")
        self.other = self.project.add_language("Otherish")
        self.other_entry = self.other.lexicon.add("ta", ["one"])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, self.logography.entry_rules)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_rule_of_a_missing_orthography_is_corrupt(self):
        def change(contents, rules):
            contents._records[ChunkType.ENTRY_SPELLING_RULES][rules[0].id].orthography_id = 9999
        self.corrupt(change)

    def test_rule_for_a_missing_entry_is_corrupt(self):
        def change(contents, rules):
            contents._records[ChunkType.ENTRY_SPELLING_RULES][rules[0].id].entry_id = 9999
        self.corrupt(change)

    def test_rule_for_another_languages_entry_is_corrupt(self):
        def change(contents, rules):
            contents._records[ChunkType.ENTRY_SPELLING_RULES][rules[0].id].entry_id = self.other_entry.id
        self.corrupt(change)

    def test_two_rules_for_one_entry_are_corrupt(self):
        def change(contents, rules):
            contents._records[ChunkType.ENTRY_SPELLING_RULES][rules[1].id].entry_id = self.sun.id
        self.corrupt(change)

    def test_rule_without_graphemes_is_corrupt(self):
        def change(contents, rules):
            del contents._records[ChunkType.ENTRY_SPELLING_RULES][rules[0].id].grapheme_ids[:]
        self.corrupt(change)

    def test_rule_writing_another_scripts_grapheme_is_corrupt(self):
        def change(contents, rules):
            greek = next(r for r in contents.records(ChunkType.GRAPHEMES) if r.script_id != self.glyphs.id)
            contents._records[ChunkType.ENTRY_SPELLING_RULES][rules[0].id].grapheme_ids.append(greek.id)
        self.corrupt(change)

    def test_chunk_is_critical(self):
        # An older app that doesn't know Entry-level rules has to refuse the file instead of dropping the logograms.
        self.assertEqual(ChunkType.ENTRY_SPELLING_RULES % 2, 1)
        self.assertIsInstance(pb.EntrySpellingRule(), pb.EntrySpellingRule)

if __name__ == "__main__":
    unittest.main()
