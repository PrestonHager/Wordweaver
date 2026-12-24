# test/test_grammar_sketch_orthographies.py

import unittest
from os import path

# Add the parent directory to the path so we can import the module we want to test
import sys
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from conventions import Capitalization, WordBreak
from grammar_sketch_orthographies import ENTRY_SPELLINGS
from lexicon import AffixType, MorphemeRole
from orthography import SpellingUnit, WritingSystemType
from sound_context import Context
from wordweaver_project import Project

from test.test_dictionary_export import fonts, page_texts, positions, square, text_by_font  # pyright: ignore[reportMissingImports]  Run from the repo root.

def lines_of(text: str) -> list[str]:
    return [" ".join(line.split()) for line in text.splitlines()]

class TestOrthographySection(unittest.TestCase):
    """The Writing part of the Grammar Sketch: each Orthography's spelling table and conventions (#270)."""

    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "t", "s", "ʃ", "a", "i"])
        self.vowel = next(c for c in self.language.classes if c.name == "Vowel")
        self.settings = self.language.grammar_sketch
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.romanization = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("ʃ", "sh"), ("k", "c"), ("t", "t"), ("s", "s"), ("a", "a"), ("i", "i")):
            self.romanization.add_rule(phonemes, self.romanization.parse_graphemes(text))
        # /s/ is doubled between vowels.
        self.romanization.add_rule("s", self.romanization.parse_graphemes("ss"), Context(self.vowel, self.vowel))

    def body(self) -> str:
        return "\n".join(lines_of("\n".join(page_texts(self.export())[1:])))

    def export(self) -> bytes:
        return self.project.export_grammar_sketch_pdf(self.language)

    def test_spelling_rows(self):
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Writing\nOrthographies\n", "Romanization\n",
                                              "Romanization is an alphabet written in the Latin Script. It's the primary Orthography",
                                              "Sounds Written Where", "/ʃ/ sh everywhere", "/k/ c everywhere", "/t/ t everywhere",
                                              "/s/ s everywhere", "/a/ a everywhere", "/i/ i everywhere", "/s/ ss Vowel _ Vowel"]), body)
        # Every rule spells Phonemes, so there's no Unit column.
        self.assertNotIn("Unit", body)

    def test_primary_comes_first(self):
        other = self.language.orthographies.add("Plain", self.latin, WritingSystemType.ABJAD)
        other.add_rule("k", other.parse_graphemes("k"))
        other.add_rule("a", [])
        self.language.orthographies.primary = other
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Plain\n", "Plain is an abjad written in the Latin Script. It's the primary",
                                              "/k/ k everywhere", "/a/ (not written) everywhere", "Romanization\n", "/ʃ/ sh"]), body)
        self.assertEqual(body.count("It's the primary Orthography"), 1)

    def test_syllable_units(self):
        syllabary = self.language.orthographies.add("Kana", self.latin, WritingSystemType.SYLLABARY)
        syllabary.add_rule(["k", "a"], syllabary.parse_graphemes("K"), unit=SpellingUnit.SYLLABLE)
        syllabary.add_rule(["t"], syllabary.parse_graphemes("T"))
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Kana is a syllabary", "Sounds Written Where Unit", "/ka/ K everywhere Syllable",
                                              "/t/ T everywhere Phonemes"]), body)

    def test_conventions(self):
        body = " ".join(self.body().split())
        self.assertIn("Capitalization: none, so Sentences don't start with a capital.", body)
        self.assertIn("Word breaks: words are separated by a space.", body)
        conventions = self.romanization.conventions
        conventions.capitalization = Capitalization.SENTENCE_START
        conventions.set_word_break(WordBreak.SEPARATOR, self.latin.add_grapheme("·", "interpunct"))
        conventions.set_punctuation("?", [self.latin.add_grapheme(";", "semicolon")])
        body = " ".join(self.body().split())
        self.assertIn("Capitalization: the first word of a Sentence starts with a capital.", body)
        self.assertIn("Word breaks: words are separated by · (interpunct).", body)
        self.assertNotIn(-1, positions(body, ["Punctuation is written like this:", "Mark Written", "? ;"]), body)
        conventions.set_word_break(WordBreak.NONE)
        self.assertIn("words are written together", " ".join(self.body().split()))

    def test_capitalization_without_case(self):
        script = self.project.scripts.add("Runes")
        runes = self.language.orthographies.add("Runic", script)
        runes.add_rule("k", [script.add_grapheme(None, "k")])
        runes.conventions.capitalization = Capitalization.SENTENCE_START
        self.assertIn("the Runes Script has no capitals, so nothing is capitalized.", " ".join(self.body().split()))

    def test_entry_level_rules(self):
        script = self.project.scripts.add("Glyphs")
        logography = self.language.orthographies.add("Logograms", script, WritingSystemType.LOGOGRAPHY)
        lexicon = self.language.lexicon
        for n in range(ENTRY_SPELLINGS + 2):
            entry = lexicon.add("ta" * (n + 1), [f"word{n}"])
            logography.add_entry_rule(entry, [script.add_grapheme(chr(0x0100 + n), f"sign{n}")])
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Logograms is a logography", "Logograms has no Spelling Rules yet.",
                                              "written whole", "Word Meaning Written", "/ta/ word0 Ā", "/tata/ word1 ā"]), body)
        self.assertNotIn(f"word{ENTRY_SPELLINGS}", body)
        self.assertIn("And 2 more.", body)

    def test_no_orthographies(self):
        self.language.orthographies.remove(self.romanization)
        self.assertIn("Testish has no Orthographies yet.", self.body())

    def test_turned_off_with_notes(self):
        self.settings.set_notes("orthographies", "The Romanization is for loanwords.")
        self.assertNotIn(-1, positions(self.body(), ["Orthographies\n", "The Romanization is for loanwords.", "Romanization is an alphabet"]))
        self.settings.set_included("orthographies", False)
        body = self.body()
        self.assertNotIn("Orthographies", body)
        self.assertNotIn("Writing", body)
        self.assertNotIn("loanwords", body)
        self.assertNotIn("/ʃ/ sh", body)

class TestOrthographyInScriptFont(unittest.TestCase):
    """Spellings in an invented Script are set in its exported font, in the spelling table and in sample Paradigms."""

    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Elvish")
        self.language.inventory.set_symbols(["k", "a", "t"])
        self.script = self.project.scripts.add("Tengwar")
        self.ka = self.script.add_grapheme(None, "ka")
        self.ta = self.script.add_grapheme(None, "ta")
        self.project.glyphs.set_outline(self.ka, square())
        self.project.glyphs.set_outline(self.ta, square(400))
        self.orthography = self.language.orthographies.add("Tengwar", self.script)
        self.orthography.add_rule(["k"], [self.ka])
        self.orthography.add_rule(["t"], [self.ta])
        self.orthography.add_rule(["a"], [])
        grammar = self.language.grammar
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        grammar.add_value(number, "singular", "SG")
        plural = grammar.add_value(number, "plural", "PL")
        suffix = self.language.lexicon.add("t", ["PL"])
        self.language.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [plural], suffix)
        word = self.language.lexicon.add("ka", ["sword"])
        grammar.set_part_of_speech(word, noun)

    def test_the_scripts_font_is_embedded_and_used(self):
        pdf = self.project.export_grammar_sketch_pdf(self.language)
        found = fonts(pdf)
        self.assertTrue(all(found.values()), found)
        script_fonts = [name for name in found if "Tengwar" in name]
        self.assertEqual(len(script_fonts), 1, found)
        by_font = text_by_font(pdf)
        set_in_script = "".join(text for name, text in by_font.items() if "Tengwar" in name)
        assert self.ka.text is not None and self.ta.text is not None
        # The spelling table's rows, and the sample Paradigm's cells, /ka/ and /kat/.
        self.assertIn(self.ka.text, set_in_script)
        self.assertIn(self.ta.text, set_in_script)
        self.assertIn(self.ka.text + self.ta.text, set_in_script)
        body = "\n".join(lines_of("\n".join(page_texts(pdf)[1:])))
        self.assertIn(f"/k/ {self.ka.text} everywhere", body)
        self.assertIn("/a/ (not written) everywhere", body)
        self.assertIn(f"singular plural\n{self.ka.text} /ka/ {self.ka.text}{self.ta.text} /kat/", body)

if __name__ == '__main__':
    unittest.main()
