# test/test_input_method.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from input_method import InputMethod, reading_key, romanize
from lexicon import Form
from logogram_readings import (Composition, Reading, ReadingIndex, ReadingSource, default_readings, gloss_reading, has_input_method,
                               is_reading_letter, logograms, readings)
from logography_seed import seed_candidates, seed_logography
from orthography import WritingSystemType
from wordweaver_project import Project
from wwformat import wordweaver_pb2 as pb
from wwformat.registry import ChunkType

class TestRomanization(unittest.TestCase):
    def test_ipa_becomes_letters_a_to_z(self):
        self.assertEqual(romanize("ʔəŋa"), "qenga")
        self.assertEqual(romanize("ʃati"), "shati")
        self.assertEqual(romanize("θɛðɔ"), "thedho")
        # /j/ is the y of "yes", and the front rounded /y/ is a u.
        self.assertEqual(romanize("jy"), "yu")
        # Affricates are one sound, written as one, with or without the tie bar.
        self.assertEqual(romanize("tʃa"), "cha")
        self.assertEqual(romanize("d͡ʒa"), "ja")

    def test_marks_are_left_out(self):
        # Length, stress and tone aren't typed, but a secondary articulation that's a letter is.
        self.assertEqual(romanize("ˈkaː"), "ka")
        self.assertEqual(romanize("má˥"), "ma")
        self.assertEqual(romanize("kʷa"), "kwa")
        self.assertEqual(romanize("tʰa"), "tha")

    def test_reading_key_keeps_plain_letters(self):
        # A Gloss or a Latin spelling isn't IPA, so its y and j stay.
        self.assertEqual(reading_key("Yes-Jam"), "yesjam")
        self.assertEqual(reading_key("Šárka"), "sarka")
        self.assertEqual(reading_key("ʃal"), "shal")
        self.assertEqual(reading_key("12 !?"), "")

    def test_gloss_reading(self):
        self.assertEqual(gloss_reading("to eat (food)"), "eat")
        self.assertEqual(gloss_reading("the sun, day"), "sun")
        self.assertEqual(gloss_reading("big tree"), "bigtree")
        # A Gloss that's only the word "to" is kept.
        self.assertEqual(gloss_reading("to"), "to")

    def test_reading_letters(self):
        self.assertTrue(is_reading_letter("a"))
        self.assertTrue(is_reading_letter("Q"))
        for text in ("", "1", " ", "é", "ab"):
            self.assertFalse(is_reading_letter(text))

class TestCustomReadings(unittest.TestCase):
    def test_kept_as_keys_once(self):
        method = InputMethod()
        method.set_custom_readings(7, ["Sol", " sól ", "", "hel"])
        self.assertEqual(method.custom_readings(7), ("sol", "hel"))
        method.set_custom_readings(7, [])
        self.assertEqual(method.custom_readings(7), ())

    def test_a_reading_needs_letters(self):
        method = InputMethod()
        method.set_custom_readings(7, ["sol"])
        with self.assertRaises(ValueError):
            method.set_custom_readings(7, ["hel", "!!"])
        self.assertEqual(method.custom_readings(7), ("sol",))

    def test_picks(self):
        method = InputMethod()
        self.assertEqual(method.picks(3), 0)
        method.record_pick(3)
        method.record_pick(3)
        self.assertEqual(method.picks(3), 2)

class TestReadings(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("ʔ", "ə", "ŋ", "a", "s", "o", "l", "ʃ", "i", "n"):
            self.language.inventory.add(symbol)
        lexicon = self.language.lexicon
        self.sun = lexicon.add(Form(["ʔ", "ə", "ŋ", "a"]), ["sun", "day"])
        self.sand = lexicon.add(Form(["s", "a", "n"]), ["sand"])
        self.eat = lexicon.add(Form(["ʃ", "i"]), ["to eat"])
        self.sunny = lexicon.add(Form(["s", "o", "l"]), ["sunny"])
        self.glyphs = self.project.scripts.add("Glyphs")
        self.logography = self.language.orthographies.add("Glyphs", self.glyphs, WritingSystemType.LOGOGRAPHY)
        self.seeded = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        self.rules = {s.entry.id: self.logography.entry_rule_for(s.entry) for s in self.seeded}
        self.text = {s.entry.id: s.grapheme.text or "" for s in self.seeded}
        # A Latin romanization, to read the Logograms by.
        self.latin = self.project.scripts.add_from_preset("Latin")
        for code_point, name in ((0x27, "apostrophe"), (0xE1, "a acute")):
            if self.latin.grapheme_for(code_point) is None:
                self.latin.add_grapheme(f"U+{code_point:04X}", name)
        self.roman = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("ʔ", "'"), ("ə", "e"), ("ŋ", "ng"), ("a", "á"), ("s", "s"), ("o", "o"), ("l", "l"), ("ʃ", "sh"), ("i", "i"), ("n", "n")):
            self.roman.add_rule(phonemes, self.roman.parse_graphemes(text))

    def tearDown(self):
        self.temp_dir.cleanup()

    def rule(self, entry):
        rule = self.rules[entry.id]
        assert rule is not None
        return rule

    def test_has_input_method(self):
        self.assertTrue(has_input_method(self.logography))
        self.assertFalse(has_input_method(self.roman))
        self.assertFalse(has_input_method(None))
        empty = self.language.orthographies.add("Empty", self.glyphs, WritingSystemType.LOGOGRAPHY)
        self.assertFalse(has_input_method(empty))

    def test_default_readings_are_the_form_and_the_first_gloss(self):
        self.assertEqual(default_readings(self.language, self.logography, self.sun),
                         [Reading("qenga", ReadingSource.FORM), Reading("sun", ReadingSource.GLOSS)])
        self.assertEqual(default_readings(self.language, self.logography, self.eat),
                         [Reading("shi", ReadingSource.FORM), Reading("eat", ReadingSource.GLOSS)])

    def test_spelling_in_another_orthography(self):
        self.logography.input_method.reading_orthography_id = self.roman.id
        # The apostrophe isn't typed, and the accent comes off. The same reading twice is listed once.
        self.assertEqual(default_readings(self.language, self.logography, self.sun),
                         [Reading("qenga", ReadingSource.FORM), Reading("enga", ReadingSource.ORTHOGRAPHY), Reading("sun", ReadingSource.GLOSS)])
        self.assertEqual([r.source for r in default_readings(self.language, self.logography, self.sand)],
                         [ReadingSource.FORM, ReadingSource.GLOSS])
        # The logography itself, or an Orthography that's gone, isn't a reading.
        self.logography.input_method.reading_orthography_id = self.logography.id
        self.assertEqual(len(default_readings(self.language, self.logography, self.sun)), 2)
        self.logography.input_method.reading_orthography_id = 999999
        self.assertEqual(len(default_readings(self.language, self.logography, self.sun)), 2)

    def test_readings_can_be_turned_off(self):
        method = self.logography.input_method
        method.form_readings = False
        self.assertEqual(default_readings(self.language, self.logography, self.sun), [Reading("sun", ReadingSource.GLOSS)])
        method.gloss_readings = False
        self.assertEqual(default_readings(self.language, self.logography, self.sun), [])

    def test_custom_readings_come_after_the_defaults(self):
        method = self.logography.input_method
        method.set_custom_readings(self.rule(self.sun).id, ["sol", "sun"])
        logogram = next(l for l in logograms(self.language, self.logography) if l.entry is self.sun)
        self.assertEqual(readings(self.language, self.logography, logogram),
                         [Reading("qenga", ReadingSource.FORM), Reading("sun", ReadingSource.GLOSS), Reading("sol", ReadingSource.CUSTOM)])

    def test_logograms_skip_broken_rules(self):
        self.assertEqual([l.entry for l in logograms(self.language, self.logography)], [self.sun, self.sand, self.eat, self.sunny])
        self.glyphs.remove_grapheme(self.seeded[1].grapheme)
        self.assertEqual([l.entry for l in logograms(self.language, self.logography)], [self.sun, self.eat, self.sunny])
        self.assertEqual(logograms(self.language, self.logography)[0].text, self.text[self.sun.id])

    def test_exact_matches_come_before_longer_readings(self):
        index = ReadingIndex(self.language, self.logography)
        # sun is exact, and sunny starts with it.
        self.assertEqual([(c.logogram.entry, c.exact) for c in index.candidates("sun")], [(self.sun, True), (self.sunny, False)])
        # Every reading here is three letters, so they're in the rules' order.
        self.assertEqual([c.logogram.entry for c in index.candidates("s")], [self.sun, self.sand, self.eat, self.sunny])
        # Of two that start with what's typed, the shorter reading comes first, even if it's later in the rules.
        self.logography.input_method.set_custom_readings(self.rule(self.sun).id, ["sandy"])
        index = ReadingIndex(self.language, self.logography)
        self.assertEqual([c.logogram.entry for c in index.candidates("sa")], [self.sand, self.sun])
        self.assertEqual(index.candidates("xyz"), [])
        self.assertEqual(index.candidates(""), [])
        # What's typed is a reading key too, so case doesn't matter.
        self.assertEqual(index.candidates("SUN")[0].logogram.entry, self.sun)

    def test_picks_rank_higher(self):
        index = ReadingIndex(self.language, self.logography)
        self.logography.input_method.record_pick(self.rule(self.sunny).id)
        # A pick moves it up among the ones that start with what's typed, but an exact match still comes first.
        self.assertEqual([c.logogram.entry for c in index.candidates("s")][0], self.sunny)
        self.assertEqual([c.logogram.entry for c in index.candidates("sun")], [self.sun, self.sunny])
        # Two with the same reading are ranked by picks.
        self.logography.input_method.set_custom_readings(self.rule(self.sand).id, ["sun"])
        index = ReadingIndex(self.language, self.logography)
        self.assertEqual([c.logogram.entry for c in index.candidates("sun")][:2], [self.sun, self.sand])
        self.logography.input_method.record_pick(self.rule(self.sand).id)
        self.assertEqual([c.logogram.entry for c in index.candidates("sun")][:2], [self.sand, self.sun])

    def test_composition_keys(self):
        composition = Composition(ReadingIndex(self.language, self.logography))
        self.assertFalse(composition.active)
        for letter in "sun":
            composition.type(letter)
        self.assertTrue(composition.active)
        self.assertEqual([c.logogram.entry for c in composition.candidates], [self.sun, self.sunny])
        # Backspace edits the reading.
        composition.backspace()
        self.assertEqual(composition.typed, "su")
        composition.type("n")
        # The arrows move the highlight, which Space picks.
        composition.move(1)
        self.assertEqual(composition.highlighted, 1)
        composition.move(1)
        self.assertEqual(composition.highlighted, 0)
        composition.move(-1)
        self.assertEqual(composition.pick(), self.text[self.sunny.id])
        self.assertFalse(composition.active)
        self.assertEqual(self.logography.input_method.picks(self.rule(self.sunny).id), 1)
        # A number picks that candidate. There's no third one, so 3 does nothing.
        for letter in "sun":
            composition.type(letter)
        self.assertIsNone(composition.pick(3))
        self.assertTrue(composition.active)
        self.assertEqual(composition.pick(1), self.text[self.sun.id])
        # Enter keeps the letters.
        composition.type("x")
        self.assertEqual(composition.keep(), "x")
        self.assertFalse(composition.active)
        # Backspacing the last letter ends it.
        composition.type("s")
        composition.backspace()
        self.assertFalse(composition.active)
        self.assertEqual(composition.candidates, [])

    def test_saved_and_loaded(self):
        method = self.logography.input_method
        method.reading_orthography_id = self.roman.id
        method.gloss_readings = False
        method.set_custom_readings(self.rule(self.sun).id, ["sol", "hel"])
        method.record_pick(self.rule(self.eat).id)
        method.record_pick(self.rule(self.eat).id)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        language = loaded.languages[0]
        logography = next(o for o in language.orthographies if o.id == self.logography.id)
        loaded_method = logography.input_method
        self.assertEqual(loaded_method.reading_orthography_id, self.roman.id)
        self.assertTrue(loaded_method.form_readings)
        self.assertFalse(loaded_method.gloss_readings)
        self.assertEqual(loaded_method.custom_readings(self.rule(self.sun).id), ("sol", "hel"))
        self.assertEqual(loaded_method.picks(self.rule(self.eat).id), 2)
        self.assertEqual(loaded_method.picks(self.rule(self.sun).id), 0)
        # A pick is a change to save.
        self.assertFalse(loaded.is_dirty)
        loaded_method.record_pick(self.rule(self.sun).id)
        self.assertTrue(loaded.is_dirty)

    def test_older_files_get_the_defaults(self):
        # A file from before the input method has none of its fields, which is how a Project with the defaults saves too.
        self.project.save(self.file)
        contents = self.project._to_contents(self.project._saved.strings.copy())  # pyright: ignore[reportOptionalMemberAccess]  It was saved.
        for record in contents.records(ChunkType.ORTHOGRAPHIES):
            self.assertEqual(record.ListFields(), pb.Orthography(id=record.id, language_id=record.language_id, name=record.name,
                                                                 script_id=record.script_id, writing_system_type=record.writing_system_type,
                                                                 position=record.position, collation_ids=record.collation_ids,
                                                                 capitalization=record.capitalization, word_break=record.word_break,
                                                                 separator_id=record.separator_id, punctuation=record.punctuation).ListFields())
        for record in contents.records(ChunkType.ENTRY_SPELLING_RULES):
            self.assertEqual((list(record.readings), record.picks), ([], 0))
        loaded = Project.load(self.file).languages[0].orthographies
        method = next(o for o in loaded if o.id == self.logography.id).input_method
        self.assertEqual((method.reading_orthography_id, method.form_readings, method.gloss_readings), (None, True, True))

if __name__ == '__main__':
    unittest.main()
