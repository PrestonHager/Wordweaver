# test/test_conventions.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from conventions import Capitalization, WordBreak
from lexicon import Form
from texts import PunctuationToken, UnknownWordToken, WordToken
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

def conventions_of(project: Project) -> list:
    # Everything about each Orthography's conventions that should survive a save.
    return [(o.id, o.conventions.capitalization, o.conventions.word_break, o.conventions.separator_id, o.conventions.punctuation)
            for language in project.languages for o in language.orthographies]

class TestConventions(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        self.texts = self.language.texts
        self.cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        self.sees = self.lexicon.add("mira", ["see"])
        # A romanization in Latin, with an interpunct to split words.
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.interpunct = self.latin.add_grapheme("·")
        self.semicolon = self.latin.add_grapheme(";")
        self.romanization = self.alphabet("Romanization", self.latin, (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("m", "m"), ("i", "i"), ("r", "r")))
        # A native script in Hebrew letters, which have no case, and a stop of its own.
        self.hebrew = self.project.scripts.add_from_preset("Hebrew")
        self.sof_pasuq = self.hebrew.add_grapheme("׃")
        self.native = self.alphabet("Native", self.hebrew, (("ʃ", "ש"), ("a", "א"), ("t", "ת"), ("m", "מ"), ("i", "י"), ("r", "ר")))
        self.story = self.texts.add("Story")

    def tearDown(self):
        self.temp_dir.cleanup()

    def alphabet(self, name, script, rules):
        orthography = self.language.orthographies.add(name, script)
        for phonemes, text in rules:
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        return orthography

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def line(self, sentence, orthography=None) -> str:
        return self.texts.spell(sentence, orthography).text()

    def cat_sees(self, *extra):
        # "The cat sees." as a word, a word, and a full stop.
        return self.story.add_sentence([WordToken(self.cat.id), WordToken(self.sees.id), PunctuationToken("."), *extra])

    def test_new_orthographies_write_like_before(self):
        sentence = self.story.add_sentence([PunctuationToken("¿"), WordToken(self.cat.id), PunctuationToken(","),
                                            WordToken(self.sees.id), PunctuationToken("?")])
        self.assertTrue(self.romanization.conventions.is_default)
        self.assertEqual(self.romanization.conventions.capitalization, Capitalization.NONE)
        self.assertEqual(self.romanization.conventions.word_break, WordBreak.SPACE)
        self.assertEqual(self.romanization.conventions.punctuation, {})
        self.assertEqual(self.line(sentence, self.romanization), "¿shat, mira?")

    def test_same_sentence_in_two_orthographies_with_different_conventions(self):
        sentence = self.cat_sees()
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        self.romanization.conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        native = self.native.conventions
        native.capitalization = Capitalization.SENTENCE_START
        native.set_word_break(WordBreak.NONE)
        native.set_punctuation(".", [self.sof_pasuq])
        self.assertEqual(self.line(sentence, self.romanization), "Shat·mira.")
        self.assertEqual(self.line(sentence, self.native), "שאתמירא׃")
        # IPA has no conventions.
        self.assertEqual(self.line(sentence), "ʃat mira.")
        # The Sentence itself didn't change, only how it's written.
        self.assertEqual(sentence.tokens, (WordToken(self.cat.id), WordToken(self.sees.id), PunctuationToken(".")))

    def test_written_gives_each_token_with_the_conventions(self):
        sentence = self.cat_sees(PunctuationToken("?"))
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        self.romanization.conventions.set_punctuation("?", [self.semicolon])
        self.romanization.conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        spelled = self.texts.spell(sentence, self.romanization)
        self.assertEqual(spelled.written(), ("Shat", "mira", ".", ";"))
        # SpelledToken.text stays as spelled, and IPA has no conventions.
        self.assertEqual(tuple(t.text for t in spelled.tokens), ("shat", "mira", ".", "?"))
        self.assertEqual(self.texts.spell(sentence).written(), ("ʃat", "mira", ".", "?"))

    def test_capitalization_only_changes_the_first_word(self):
        sentence = self.story.add_sentence([PunctuationToken("¿"), WordToken(self.sees.id), WordToken(self.cat.id), PunctuationToken("?")])
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        # The first Grapheme of a digraph is the one that's capitalized, and opening punctuation is skipped.
        self.assertEqual(self.line(sentence, self.romanization), "¿Mira shat?")
        self.story.set_tokens(sentence, [WordToken(self.cat.id), WordToken(self.cat.id)])
        self.assertEqual(self.line(sentence, self.romanization), "Shat shat")
        # An unknown word is capitalized too, since it's still the start of the Sentence.
        self.story.set_tokens(sentence, [UnknownWordToken("zorb"), WordToken(self.cat.id)])
        self.assertEqual(self.line(sentence, self.romanization), "Zorb shat")

    def test_capitalization_is_skipped_for_scripts_without_case(self):
        sentence = self.cat_sees()
        self.native.conventions.capitalization = Capitalization.SENTENCE_START
        self.assertFalse(self.native.conventions.has_case)
        self.assertTrue(self.romanization.conventions.has_case)
        self.assertEqual(self.line(sentence, self.native), "שאת מירא.")
        # Private Use Graphemes have no case either.
        invented = self.project.scripts.add("Invented")
        for code_point in (0xE000, 0xE001):
            invented.add_grapheme(code_point)
        orthography = self.alphabet("Invented", invented, (("ʃ", ""), ("a", "")))
        orthography.conventions.capitalization = Capitalization.SENTENCE_START
        self.assertFalse(orthography.conventions.has_case)
        self.assertEqual(orthography.conventions.capitalize(""), "")

    def test_a_letter_whose_capital_isnt_in_the_script_stays_as_it_is(self):
        lower = self.project.scripts.add("Lowercase")
        lower.add_graphemes([ord(c) for c in "shatmir"])
        lower.add_grapheme("M")
        orthography = self.alphabet("Lower", lower, (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("m", "m"), ("i", "i"), ("r", "r")))
        orthography.conventions.capitalization = Capitalization.SENTENCE_START
        self.assertIsNone(orthography.conventions.capital_of(lower.grapheme_for(ord("s"))))  # pyright: ignore[reportArgumentType]  It's there.
        self.assertIs(orthography.conventions.capital_of(lower.grapheme_for(ord("m"))), lower.grapheme_for(ord("M")))  # pyright: ignore[reportArgumentType]  Same.
        self.assertEqual(self.line(self.cat_sees(), orthography), "shat mira.")
        self.assertEqual(self.line(self.story.add_sentence([WordToken(self.sees.id)]), orthography), "Mira")

    def test_punctuation_is_written_with_its_graphemes(self):
        sentence = self.story.add_sentence([PunctuationToken("¿"), WordToken(self.cat.id), PunctuationToken("?"),
                                            WordToken(self.sees.id), PunctuationToken("!")])
        conventions = self.romanization.conventions
        # Greek-style: ? is written ;. Spanish-style ¿ is left out. ! has nothing set, so it's written as typed.
        conventions.set_punctuation("?", [self.semicolon])
        conventions.set_punctuation("¿", [])
        self.assertEqual(self.line(sentence, self.romanization), "shat; mira!")
        self.assertEqual(conventions.marks, ["?", "¿"])
        self.assertEqual(conventions.punctuation_graphemes("?"), [self.semicolon])
        conventions.set_punctuation("?", [self.semicolon, self.semicolon])
        self.assertEqual(conventions.write_mark("?"), ";;")
        conventions.remove_punctuation("?")
        self.assertEqual(conventions.write_mark("?"), "?")
        with self.assertRaises(KeyError):
            conventions.remove_punctuation("?")

    def test_punctuation_needs_a_mark_and_graphemes_of_the_script(self):
        conventions = self.romanization.conventions
        for mark in ("", "  ", "? !"):
            with self.assertRaises(ValueError):
                conventions.set_punctuation(mark, [self.semicolon])
        with self.assertRaises(ValueError):
            conventions.set_punctuation("?", [self.sof_pasuq])
        self.assertEqual(conventions.punctuation, {})

    def test_word_breaks(self):
        sentence = self.story.add_sentence([PunctuationToken("«"), WordToken(self.cat.id), WordToken(self.sees.id), PunctuationToken("»"),
                                            PunctuationToken(","), WordToken(self.cat.id), PunctuationToken(".")])
        conventions = self.romanization.conventions
        self.assertEqual(self.line(sentence, self.romanization), "«shat mira», shat.")
        # A separator goes between two words. Next to punctuation the mark already splits them.
        conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct.id)
        self.assertIs(conventions.separator, self.interpunct)
        self.assertEqual(self.line(sentence, self.romanization), "«shat·mira»,shat.")
        conventions.set_word_break(WordBreak.NONE)
        self.assertIsNone(conventions.separator)
        self.assertEqual(self.line(sentence, self.romanization), "«shatmira»,shat.")
        conventions.set_word_break(WordBreak.SPACE)
        self.assertTrue(conventions.is_default)

    def test_a_separator_needs_a_grapheme_of_the_script(self):
        conventions = self.romanization.conventions
        with self.assertRaises(ValueError):
            conventions.set_word_break(WordBreak.SEPARATOR)
        with self.assertRaises(ValueError):
            conventions.set_word_break(WordBreak.SEPARATOR, self.sof_pasuq)
        self.assertEqual(conventions.word_break, WordBreak.SPACE)

    def test_typing_a_sentence_back_isnt_affected(self):
        # The words box is read by parse, which ignores case and splits on spaces, whatever the conventions are.
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        self.romanization.conventions.set_word_break(WordBreak.NONE)
        self.assertEqual(self.texts.parse("Shat mira.", self.romanization), (WordToken(self.cat.id), WordToken(self.sees.id), PunctuationToken(".")))

    def test_removing_a_grapheme_leaves_conventions_broken_not_changed(self):
        sentence = self.cat_sees(PunctuationToken("?"))
        conventions = self.romanization.conventions
        conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        conventions.set_punctuation("?", [self.semicolon])
        self.latin.remove_grapheme(self.interpunct)
        self.latin.remove_grapheme(self.semicolon)
        # Words are split by spaces and the mark is written as typed until they're fixed.
        self.assertTrue(conventions.separator_is_broken)
        self.assertTrue(conventions.is_broken("?"))
        self.assertEqual(self.line(sentence, self.romanization), "shat mira.?")
        loaded = self.round_trip()
        self.assertEqual(conventions_of(loaded), conventions_of(self.project))
        loaded_orthography = loaded.languages[0].orthographies.find("Romanization")
        self.assertTrue(loaded_orthography.conventions.separator_is_broken)  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertTrue(loaded_orthography.conventions.is_broken("?"))  # pyright: ignore[reportOptionalMemberAccess]  Same.

    def test_round_trip(self):
        sentence = self.cat_sees()
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        self.romanization.conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        self.romanization.conventions.set_punctuation("?", [self.semicolon])
        self.romanization.conventions.set_punctuation("!", [])
        self.native.conventions.set_word_break(WordBreak.NONE)
        self.native.conventions.set_punctuation(".", [self.sof_pasuq])
        loaded = self.round_trip()
        self.assertEqual(conventions_of(loaded), conventions_of(self.project))
        self.assertFalse(loaded.is_dirty)
        language = loaded.languages[0]
        loaded_sentence = language.texts.find("Story").get_sentence(sentence.id)  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        for orthography in self.language.orthographies:
            self.assertEqual(language.texts.spell(loaded_sentence, language.orthographies.get(orthography.id)).text(),  # pyright: ignore[reportArgumentType]  Same.
                             self.line(sentence, orthography))

    def test_edits_save_as_patches(self):
        self.cat_sees()
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        self.assertTrue(self.project.is_dirty)
        self.native.conventions.set_punctuation(".", [self.sof_pasuq])
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(conventions_of(Project.load(self.file)), conventions_of(self.project))
        self.assertFalse(self.project.is_dirty)

    def test_file_without_conventions_loads_with_the_defaults(self):
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        self.romanization.conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        self.romanization.conventions.set_punctuation("?", [self.semicolon])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        # A file from before conventions has none of the fields.
        for record in contents.records(ChunkType.ORTHOGRAPHIES):
            for field in ("capitalization", "word_break", "separator_id", "punctuation"):
                record.ClearField(field)
        contents.write(self.file)
        loaded = Project.load(self.file)
        self.assertTrue(all(o.conventions.is_default for o in loaded.languages[0].orthographies))

    def test_unknown_convention_values_fall_back(self):
        self.romanization.conventions.capitalization = Capitalization.SENTENCE_START
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = contents._records[ChunkType.ORTHOGRAPHIES][self.romanization.id]
        record.capitalization = 7  # pyright: ignore[reportAttributeAccessIssue]  An Orthography record; values a newer version might write.
        record.word_break = 9  # pyright: ignore[reportAttributeAccessIssue]  Same.
        contents.write(self.file)
        conventions = Project.load(self.file).languages[0].orthographies.get(self.romanization.id).conventions  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertEqual(conventions.capitalization, Capitalization.NONE)
        self.assertEqual(conventions.word_break, WordBreak.SPACE)

    def corrupt(self, change):
        # Save conventions with a separator and a mark, break the file with `change`, and check it won't load.
        self.romanization.conventions.set_word_break(WordBreak.SEPARATOR, self.interpunct)
        self.romanization.conventions.set_punctuation("?", [self.semicolon])
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents._records[ChunkType.ORTHOGRAPHIES][self.romanization.id], contents)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_separator_word_break_without_a_separator_is_corrupt(self):
        def change(record, contents):
            record.separator_id = 0
        self.corrupt(change)

    def test_separator_from_another_script_is_corrupt(self):
        def change(record, contents):
            record.separator_id = self.sof_pasuq.id
        self.corrupt(change)

    def test_punctuation_from_another_script_is_corrupt(self):
        def change(record, contents):
            record.punctuation[0].grapheme_ids[0] = self.sof_pasuq.id
        self.corrupt(change)

    def test_punctuation_twice_is_corrupt(self):
        def change(record, contents):
            record.punctuation.add(mark=record.punctuation[0].mark)
        self.corrupt(change)

    def test_blank_punctuation_is_corrupt(self):
        def change(record, contents):
            record.punctuation[0].mark = 0
        self.corrupt(change)

if __name__ == "__main__":
    unittest.main()
