# test/test_diacritic_phonemes.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from ipapy.ipachar import IPAConsonant, IPAVowel

from lexicon import Form, check_form
from phonology import ipa_char, is_valid_phoneme
from wordweaver_project import LanguageKind, Project

ASPIRATED = ["pʰ", "tʰ", "kʰ"]
NASAL_NFC = "\u00e3"
NASAL_NFD = "a\u0303"
NON_SYLLABIC_E = "e\u032f"
NON_SYLLABIC_I = "i\u032f"

class TestValidPhonemes(unittest.TestCase):
    def test_a_letter_with_known_diacritics_is_a_phoneme(self):
        for symbol in ASPIRATED + [NASAL_NFC, NASAL_NFD, NON_SYLLABIC_E, "t͡sʰ", "p̪ʰ", "ã̯"]:
            with self.subTest(symbol=symbol):
                self.assertTrue(is_valid_phoneme(symbol))

    def test_single_letters_still_work(self):
        for symbol in ["p", "a", "ç", "m̥", "t͡s", "ǀ"]:
            with self.subTest(symbol=symbol):
                self.assertTrue(is_valid_phoneme(symbol))

    def test_unknown_marks_and_lone_diacritics_are_refused(self):
        # A diacritic with no letter, a letter with a mark ipapy doesn't know, two letters, a length mark, a tone, a tie bar with nothing after it, and non-IPA text.
        for symbol in ["ʰ", "\u0303", "p\u20dd", "pʔ", "aː", "a\u0301", "t\u0361", "ʰp", "x1", "", "p ʰ"]:
            with self.subTest(symbol=symbol):
                self.assertFalse(is_valid_phoneme(symbol))

    def test_features_are_the_base_letters_with_the_diacritics_added(self):
        aspirated = ipa_char("pʰ")
        assert isinstance(aspirated, IPAConsonant)
        self.assertEqual((aspirated.voicing, aspirated.place, aspirated.manner), ("voiceless", "bilabial", "plosive"))
        self.assertTrue(aspirated.has_descriptor("aspirated"))
        self.assertEqual(aspirated.unicode_repr, "pʰ")
        for symbol in (NASAL_NFC, NASAL_NFD):
            nasal = ipa_char(symbol)
            assert isinstance(nasal, IPAVowel)
            self.assertEqual((nasal.height, nasal.backness, nasal.roundness), ("open", "front", "unrounded"))
            self.assertTrue(nasal.has_descriptor("nasalized"))
            self.assertEqual(nasal.unicode_repr, symbol)
        non_syllabic = ipa_char(NON_SYLLABIC_E)
        assert non_syllabic is not None
        self.assertTrue(non_syllabic.has_descriptor("non-syllabic"))
        self.assertIsNone(ipa_char("ʰ"))

    def test_a_voicing_diacritic_replaces_the_letters_voicing(self):
        for symbol, voicing in (("b\u0325", "voiceless"), ("t\u032c", "voiced")):
            char = ipa_char(symbol)
            assert isinstance(char, IPAConsonant)
            self.assertEqual(char.voicing, voicing)

    def test_a_name_says_what_the_diacritics_add(self):
        self.assertEqual(getattr(ipa_char("pʰ"), "name", None), "aspirated voiceless bilabial plosive consonant")

class TestDiacriticPhonemesInALanguage(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.language = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.symbols = ASPIRATED + [NASAL_NFC, NON_SYLLABIC_E, "a", "e", "i", "f", "s"]
        self.language.inventory.set_symbols(self.symbols)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_symbols_save_and_load(self):
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0]
        self.assertEqual(loaded.inventory.symbols, self.symbols)
        self.assertTrue(loaded.inventory.get("pʰ").ipa.has_descriptor("aspirated"))

    def test_both_ways_of_writing_a_nasal_vowel_can_be_added(self):
        self.language.inventory.add(NASAL_NFD)
        self.assertIn(NASAL_NFD, self.language.inventory)

    def test_forms_split_into_them(self):
        form = Form.parse("pʰaːe̯", self.language.inventory.symbols)
        self.assertEqual(form.phonemes, ("pʰ", "a", "ː", NON_SYLLABIC_E))
        self.assertTrue(check_form(form, self.language.inventory.symbols).ok)

    def test_forms_match_a_phoneme_however_its_marks_are_written(self):
        # The Inventory has ã composed, but a Form can be typed with a and a combining tilde, and the other way round.
        self.assertEqual(Form.parse(f"pʰ{NASAL_NFD}", self.symbols).phonemes, ("pʰ", NASAL_NFC))
        self.assertEqual(Form.parse(f"t{NASAL_NFC}", ["t", NASAL_NFD]).phonemes, ("t", NASAL_NFD))
        # When the Inventory has both ways, each Form keeps the one it was written with.
        self.assertEqual(Form.parse(f"{NASAL_NFD}{NASAL_NFC}", [NASAL_NFC, NASAL_NFD]).phonemes, (NASAL_NFD, NASAL_NFC))

    def test_forms_keep_a_diacritic_with_its_letter_even_without_the_phoneme(self):
        # So an unknown aspirate is flagged as one Phoneme to add, not a p and a stray ʰ.
        self.assertEqual(Form.parse("bʰa").phonemes, ("bʰ", "a"))
        check = check_form("bʰa", self.language.inventory.symbols)
        self.assertEqual((check.unknown, check.invalid), (("bʰ",), ()))
        self.assertEqual(check_form("ʰa", self.language.inventory.symbols).invalid, ("ʰ",))

    def class_symbols(self, name):
        return self.language.get_class(name).symbols

    def test_default_classes_go_by_the_base_letter(self):
        self.assertEqual(self.class_symbols("Stop"), ASPIRATED)
        self.assertTrue(set(ASPIRATED) <= set(self.class_symbols("Consonant")))
        self.assertEqual(self.class_symbols("Vowel"), [NASAL_NFC, NON_SYLLABIC_E, "a", "e", "i"])
        self.assertTrue(self.language.get_class("Vowel").covers(NON_SYLLABIC_I))
        self.assertTrue(self.language.get_class("Stop").covers("bʰ"))

    def test_sound_changes_work_on_them(self):
        daughter = self.project.add_daughter(self.language, "Test")
        link = self.project.descents.links_into(daughter)[0]
        self.project.descents.add_sound_change(link, "pʰ > f")
        self.project.descents.add_sound_change(link, f"a {NON_SYLLABIC_E} > e {NON_SYLLABIC_I}")
        for i, text in enumerate(["pʰae̯", "tʰã", "kʰi"]):
            self.language.lexicon.add(Form.parse(text, self.language.inventory.symbols), [f"word {i}"])
        self.project.recalculate(daughter)
        self.assertEqual([str(e.form) for e in daughter.lexicon], ["fei̯", "tʰã", "kʰi"])

    def test_sound_changes_can_add_a_diacritic(self):
        daughter = self.project.add_daughter(self.language, "Test")
        link = self.project.descents.links_into(daughter)[0]
        self.project.descents.add_sound_change(link, "s > sʰ")
        self.language.lexicon.add(Form.parse("sa", self.language.inventory.symbols), ["word"])
        self.project.recalculate(daughter)
        [entry] = daughter.lexicon
        self.assertEqual(entry.form.phonemes, ("sʰ", "a"))

class TestNonSyllabicVowels(unittest.TestCase):
    """A non-syllabic vowel like /e̯/ fills a vowel position, but it can't be a syllable's Nucleus on its own."""

    def setUp(self):
        self.project = Project("Family")
        self.language = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.language.inventory.set_symbols(["pʰ", "t", "a", "e", NON_SYLLABIC_E, NON_SYLLABIC_I])
        self.phonotactics = self.language.phonotactics
        self.phonotactics.add_syllable_structure("(C)V(V)")

    def split(self, text):
        syllables = self.phonotactics.syllabify(text)
        return None if syllables is None else [syllable.phonemes for syllable in syllables]

    def test_a_falling_diphthong_is_one_syllable(self):
        [syllable] = self.phonotactics.syllabify("pʰae̯")
        self.assertEqual(syllable.phonemes, ("pʰ", "a", NON_SYLLABIC_E))
        self.assertEqual(syllable.nucleus, ("a", NON_SYLLABIC_E))
        self.assertEqual(self.phonotactics.check("pʰae̯"), [])

    def test_a_rising_diphthong_is_one_syllable(self):
        self.assertEqual(self.split("ti̯a"), [("t", NON_SYLLABIC_I, "a")])

    def test_diphthongs_inside_longer_forms(self):
        self.assertEqual(self.split("pʰae̯ti̯a"), [("pʰ", "a", NON_SYLLABIC_E), ("t", NON_SYLLABIC_I, "a")])
        # Between two syllabic vowels it could go either way, and maximal Onset gives it to the second syllable, like a glide.
        self.assertEqual(self.split("ae̯a"), [("a",), (NON_SYLLABIC_E, "a")])

    def test_two_syllabic_vowels_still_split(self):
        self.assertEqual(self.split("pʰae"), [("pʰ", "a"), ("e",)])

    def test_a_non_syllabic_vowel_alone_cant_be_a_syllable(self):
        self.assertIsNone(self.split("pʰe̯"))
        self.assertIsNone(self.split(f"{NON_SYLLABIC_E}{NON_SYLLABIC_I}"))
        self.assertNotEqual(self.phonotactics.check("pʰe̯"), [])

    def test_sounds_let_in_by_member_follow_the_same_rule(self):
        # Sound Changes syllabify sounds outside the Inventory, like an /o̯/ a change just made.
        member = lambda phoneme_class, sound: phoneme_class.covers(sound)
        self.assertEqual(len(self.phonotactics.syllabify(("t", "a", "o\u032f"), member)), 1)
        self.assertIsNone(self.phonotactics.syllabify(("t", "o\u032f"), member))

    def test_generated_syllables_always_have_a_syllabic_nucleus(self):
        for syllables in self.phonotactics.generate_syllables(60, (1, 3), seed=3):
            for syllable in syllables:
                with self.subTest(syllable=syllable.phonemes):
                    self.assertTrue(any(not ipa_char(p).has_descriptor("non-syllabic") for p in syllable.nucleus))

if __name__ == '__main__':
    unittest.main()
