# test/test_spelling_stack.py
#
# How the spec #22 spelling pieces work together: contexts (#98), syllable rules (#100),
# Entry-level rules (#99), and Texts (#104).

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from entry_spelling import EntrySpellingRule
from lexicon import AffixType, Form, MorphemeRole
from orthography import SpellingUnit, WritingSystemType
from sound_context import WORD_BOUNDARY, Context
from wordweaver_project import Project

SYLLABLE = SpellingUnit.SYLLABLE

class TestSpellingStack(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["ʃ", "a", "t", "i", "m", "r", "k", "n"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        self.lexicon = self.language.lexicon
        # A mixed script, like Japanese: kana for syllables, and logograms for some Entries.
        self.script = self.project.scripts.add("Mixed")
        self.orthography = self.language.orthographies.add("Native", self.script, WritingSystemType.SYLLABARY)
        for syllable, sign in (("ʃa", "シャ"), ("ti", "チ"), ("ka", "カ"), ("na", "ナ"), ("mi", "ミ"), ("ra", "ラ")):
            self.orthography.add_rule(syllable, self.graphemes(sign), unit=SYLLABLE)
        self.orthography.add_rule("t", self.graphemes("ト"))
        self.orthography.add_rule("n", self.graphemes("ン"))

    def tearDown(self):
        self.temp_dir.cleanup()

    def graphemes(self, text: str) -> list:
        # The Graphemes for each character, adding any the Script doesn't have yet.
        return [self.script.grapheme_for(ord(c)) or self.script.add_grapheme(c) for c in text]

    def spelled(self, project: Project) -> list[str]:
        language = project.languages[0]
        orthography = language.orthographies.primary
        assert orthography is not None
        return [orthography.spell(entry).text() for entry in language.lexicon]

    def test_syllable_rules_and_entry_level_rules_together(self):
        cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        kana_only = self.lexicon.add("kana", ["kana"])
        gap = self.lexicon.add("rik", ["gap"])
        logogram = self.orthography.add_entry_rule(cat, self.graphemes("猫"))
        # The Entry-level rule wins over the syllable rules, and a bare Form is still spelled by sound.
        self.assertEqual(self.orthography.spell(cat).text(), "猫")
        self.assertTrue(self.orthography.spell(cat).pieces[0].is_entry_level)
        self.assertEqual(self.orthography.spell(cat.form).text(), "シャト")
        self.assertEqual(self.orthography.spell(kana_only).text(), "カナ")
        # The gap report has the whole-syllable gap, and nothing for the Entry with a logogram.
        gaps = self.orthography.gaps(self.lexicon)
        self.assertEqual([(g.entry, g.missing) for g in gaps], [(gap, ("rik",))])
        # A word built from Morphemes with logograms is written with theirs, and the rest by syllables.
        root = self.lexicon.add("mira", ["see"])
        suffix = self.lexicon.add("na", ["NMLZ"])
        self.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        word = self.lexicon.add("mirana", ["sight"])
        self.lexicon.set_morphemes(word, [root, suffix])
        self.assertEqual(self.orthography.spell(word).text(), "ミラナ")
        self.orthography.add_entry_rule(root, self.graphemes("見"))
        self.orthography.add_entry_rule(suffix, self.graphemes("な"))
        self.assertEqual(self.orthography.spell(word).text(), "見な")
        # A broken Entry-level rule falls back to the syllable rules.
        self.script.remove_grapheme(self.script.grapheme_for(ord("猫")))  # pyright: ignore[reportArgumentType]  It's there.
        self.assertTrue(self.orthography.is_broken(logogram))
        self.assertEqual(self.orthography.spell(cat).text(), "シャト")
        # Both kinds come back from a file the same.
        before = self.spelled(self.project)
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file)
        self.assertEqual(self.spelled(loaded), before)
        native = loaded.languages[0].orthographies.primary
        assert native is not None
        self.assertEqual([r.unit for r in native.rules], [r.unit for r in self.orthography.rules])
        self.assertTrue(all(isinstance(r, EntrySpellingRule) for r in native.entry_rules))

if __name__ == "__main__":
    unittest.main()
