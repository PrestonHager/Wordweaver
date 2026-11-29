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

from conventions import Capitalization, WordBreak
from entry_spelling import EntrySpellingRule
from lexicon import AffixType, Form, MorphemeRole
from orthography import SpellingUnit, WritingSystemType
from sound_context import WORD_BOUNDARY, Context
from texts import PunctuationToken, WordToken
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

    def test_read_back_syllable_rules(self):
        # #103's reader guesses with syllable rules too, and spelling forwards checks each guess.
        self.lexicon.add("kana", ["kana"])
        reading = self.language.read_spelling(self.orthography, "カナ シャト ミラン")
        self.assertTrue(reading.is_read)
        self.assertEqual([str(word.best.form) for word in reading.words], ["kana", "ʃat", "miran"])  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        self.assertTrue(reading.words[0].best.is_entry)  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        self.assertEqual([piece.rule.unit for piece in reading.words[0].best.pieces], [SYLLABLE, SYLLABLE])  # pyright: ignore[reportOptionalMemberAccess, reportAttributeAccessIssue]  Spelled by sound.
        # A syllable sign used where its context doesn't fit can't be read: ち is only for /ti/ at the end of a word.
        self.orthography.add_rule("ti", self.graphemes("ち"), Context(None, WORD_BOUNDARY), unit=SYLLABLE)
        self.assertEqual([str(f) for f in self.orthography.read("シャち").words[0].forms], ["ʃati"])
        self.assertFalse(self.orthography.read("ちカ").is_read)

    def test_read_back_an_abugida_with_an_inherent_vowel(self):
        script = self.project.scripts.add("Devanagari")
        g = {text: script.add_grapheme(text) for text in ("क", "त", "न", "अ", "इ", "ि")}
        native = self.language.orthographies.add("Devanagari", script, WritingSystemType.ABUGIDA)
        for phoneme, letter in (("k", "क"), ("t", "त"), ("n", "न"), ("a", "अ"), ("i", "इ")):
            native.add_rule(phoneme, [g[letter]])
        native.add_rule("a", [], unit=SpellingUnit.VOWEL_MARK)
        native.add_rule("i", [g["ि"]], unit=SpellingUnit.VOWEL_MARK)
        # The mark reads as /i/ after a consonant, and the bare letter carries the inherent /a/.
        # /k/ alone spells क too, but it isn't a syllable, so it ranks after /ka/.
        word = self.language.read_spelling(native, "किन").words[0]
        self.assertEqual(str(word.best.form), "kin")  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        word = self.language.read_spelling(native, "कत").words[0]
        self.assertEqual(str(word.best.form), "kat")  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        self.assertIn("kata", [str(f) for f in word.forms])
        # The independent letter is read at the start of a word.
        self.assertEqual(str(self.language.read_spelling(native, "इक").words[0].best.form), "ik")  # pyright: ignore[reportOptionalMemberAccess]  It's read.

    def test_read_back_entry_level_rules(self):
        # Logograms are found through the Lexicon: the reader spells each Entry with spell(entry).
        cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        root = self.lexicon.add("mira", ["see"])
        suffix = self.lexicon.add("na", ["NMLZ"])
        self.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        word = self.lexicon.add("mirana", ["sight"])
        self.lexicon.set_morphemes(word, [root, suffix])
        rule = self.orthography.add_entry_rule(cat, self.graphemes("猫"))
        self.orthography.add_entry_rule(root, self.graphemes("見"))
        self.orthography.add_entry_rule(suffix, self.graphemes("な"))
        reading = self.language.read_spelling(self.orthography, "猫 見な 見")
        self.assertTrue(reading.is_read)
        self.assertEqual([[e for c in w.candidates for e in c.entries] for w in reading.words], [[cat], [word], [root]])
        self.assertIs(reading.words[0].best.pieces[0].rule, rule)  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        # The sound spelling of an Entry with a logogram is still a Form, but not that Entry.
        sound = self.language.read_spelling(self.orthography, "シャト").words[0]
        self.assertEqual([str(f) for f in sound.forms], ["ʃat"])
        self.assertFalse(sound.best.is_entry)  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        # Without the Lexicon, a logogram can't be read.
        self.assertFalse(self.orthography.read("猫").is_read)

    def test_read_back_text_written_with_conventions(self):
        # #105's separator, punctuation Graphemes and capitals are undone by #103's reader, so a written line reads back.
        latin = self.project.scripts.add_from_preset("Latin")
        roman = self.language.orthographies.add("Romanization", latin)
        for phoneme, text in (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("i", "i"), ("m", "m"), ("r", "r"), ("k", "k"), ("n", "n")):
            roman.add_rule(phoneme, roman.parse_graphemes(text))
        cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        sees = self.lexicon.add("mira", ["see"])
        conventions = roman.conventions
        conventions.capitalization = Capitalization.SENTENCE_START
        conventions.set_word_break(WordBreak.SEPARATOR, latin.add_grapheme(0x00B7))
        conventions.set_punctuation(".", [latin.add_grapheme(0x0589)])
        sentence = self.language.texts.add("Story").add_sentence([WordToken(cat.id), WordToken(sees.id), PunctuationToken(".")])
        line = self.language.texts.spell(sentence, roman).text()
        self.assertEqual(line, "Shat·mira։")
        reading = self.language.read_spelling(roman, line)
        self.assertTrue(reading.is_read)
        self.assertEqual([w.text for w in reading.words], ["Shat", "mira"])
        self.assertEqual([w.best.entries for w in reading.words], [(cat,), (sees,)])  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        # With capitals off, a capital is read as itself, which no rule writes.
        conventions.capitalization = Capitalization.NONE
        self.assertFalse(roman.read("Shat").is_read)
        # A Grapheme a Spelling Rule writes is a letter, even if it's also the separator.
        conventions.capitalization = Capitalization.SENTENCE_START
        roman.add_rule("ti", roman.parse_graphemes("·"))
        self.assertEqual([str(f) for f in roman.read("ka·").words[0].forms], ["kati"])

    def test_spell_a_sentence_with_contexts_syllables_and_entry_level_rules(self):
        grammar = self.language.grammar
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        singular = grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        plural_suffix = self.lexicon.add("i", ["PL"])
        self.lexicon.set_morpheme_role(plural_suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [plural], plural_suffix)
        cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        grammar.set_part_of_speech(cat, noun)
        sees = self.lexicon.add("mira", ["see"])
        # Contexts: /t/ at the end of a word, and the syllable /ti/ at the end of a word, are written differently.
        self.orthography.add_rule("t", self.graphemes("ッ"), Context(None, WORD_BOUNDARY))
        self.orthography.add_rule("ti", self.graphemes("ち"), Context(None, WORD_BOUNDARY), unit=SYLLABLE)
        # Entry-level rules: the verb and the noun have logograms.
        self.orthography.add_entry_rule(sees, self.graphemes("見"))
        self.orthography.add_entry_rule(cat, self.graphemes("猫"))
        text = self.language.texts.add("Story")
        sentence = text.add_sentence([WordToken(cat.id, (singular.id,)), WordToken(cat.id, (plural.id,)), WordToken(sees.id), PunctuationToken(".")])
        spelled = self.language.texts.spell(sentence, self.orthography)
        # The singular has the Entry's own Form, so it's spelled as the Entry, and its logogram is used.
        # The plural is spelled from its cell Form /ʃati/: a syllable rule, then the word-final /ti/ context rule.
        # The verb uses its logogram.
        self.assertEqual([t.text for t in spelled.tokens], ["猫", "シャち", "見", "."])
        self.assertTrue(spelled.is_complete)
        self.assertEqual(spelled.text(), "猫 シャち 見.")
        # Typing the spelled line back finds the same words.
        self.assertEqual(self.language.texts.parse(spelled.text(), self.orthography), sentence.tokens)
        # Without the logogram, the noun's /t/ at the end of the word takes its context rule.
        self.orthography.remove_entry_rule(self.orthography.entry_rule_for(cat))  # pyright: ignore[reportArgumentType]  It's there.
        self.assertEqual(self.language.texts.spell(sentence, self.orthography).tokens[0].text, "シャッ")

if __name__ == "__main__":
    unittest.main()
