# test/test_diacritic_phonemes.py

import sys
import tempfile
import unicodedata
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from ipa3 import UNICODE_TO_IPA
from ipa3.ipachar import IPAConsonant, IPAVowel

import wwapi
from allophones import is_valid_allophone
from lexicon import Form, check_form
from phonology import ipa_char, is_non_syllabic, is_valid_phoneme
from wordweaver_project import LanguageKind, Project
from wwapi import Invalid

ASPIRATED = ["pʰ", "tʰ", "kʰ"]
NASAL_NFC = "\u00e3"
NASAL_NFD = "a\u0303"
# ã ẽ ĩ õ ũ, each composed and then as a letter and a combining tilde.
NASAL_VOWELS = [("\u00e3", "a\u0303"), ("\u1ebd", "e\u0303"), ("\u0129", "i\u0303"), ("\u00f5", "o\u0303"), ("\u0169", "u\u0303")]
NON_SYLLABIC_E = "e\u032f"
NON_SYLLABIC_I = "i\u032f"
NON_SYLLABIC_U = "u\u032f"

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
        # A diacritic with no letter, a letter with a mark ipa3 doesn't know, two letters, a length mark, a tone, a tie bar with nothing after it, and non-IPA text.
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

    def test_both_ways_of_writing_a_letter_have_the_same_features(self):
        # ç and ü are only in ipa3's table composed, and ä only with its mark apart.
        for composed, apart in NASAL_VOWELS + [("\u00e7", "c\u0327"), ("\u00fc", "u\u0308"), ("\u00e4", "a\u0308"), ("\u00fc\u0303", "u\u0308\u0303")]:
            with self.subTest(symbol=composed):
                chars = ipa_char(composed), ipa_char(apart)
                self.assertIsNotNone(chars[0])
                self.assertEqual(*(getattr(char, "name", None) for char in chars))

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

class TestComposedLettersInRules(unittest.TestCase):
    """Sound Changes and Allophone Rules read a letter with a mark the same whether it's one composed character or two."""

    def test_allophones_can_be_written_either_way(self):
        for symbol in [s for pair in NASAL_VOWELS for s in pair] + ["\u00e7", "c\u0327", "\u00e7a\u0303", "\u00e4", "t\u0361s\u00e3"]:
            with self.subTest(symbol=symbol):
                self.assertTrue(is_valid_allophone(symbol))

    def test_unknown_marks_and_lone_diacritics_arent_allophones(self):
        # The hooks under ą and ş aren't IPA, composed or not.
        for symbol in ["\u0303", "\u02b0", "\u032f", "p\u20dd", "\u0105", "a\u0328", "\u015f", "s\u0327", "\u00e3 ", "\u02d0", ""]:
            with self.subTest(symbol=symbol):
                self.assertFalse(is_valid_allophone(symbol))

    def test_allophone_rules_take_composed_letters(self):
        language = Project("Test").add_language("Test")
        language.inventory.set_symbols(["a", "n", "k"])
        rule = language.add_allophone_rule("a", NASAL_NFC, after="n")
        self.assertEqual(rule.allophone, NASAL_NFC)
        self.assertEqual(language.add_allophone_rule("k", "\u00e7").allophone, "\u00e7")
        with self.assertRaises(ValueError):
            language.add_allophone_rule("a", "\u0105")

    def derive(self, phonemes, word, *notations):
        with tempfile.TemporaryDirectory() as folder:
            file = path.join(folder, "test.wwproj")
            project = wwapi.new("Test", file)
            project.add_language("Parent", "proto-language")
            project.set_phonemes("Parent", phonemes)
            project.add_entry("Parent", word, ["word"])
            project.add_daughter("Parent", "Daughter")
            for notation in notations:
                project.add_sound_change("Parent", "Daughter", notation)
            project.save()
            # Read it back from the file, so the way each symbol is written has been saved too.
            project = wwapi.open(file)
            project.recalculate("Daughter")
            return project.entry("Daughter", "word")["form"]

    def test_every_part_of_a_sound_change_takes_either_way(self):
        for pair in NASAL_VOWELS:
            for stored in pair:
                for typed in pair:
                    with self.subTest(stored=stored, typed=typed):
                        phonemes = ["t", "n", "a", stored]
                        self.assertEqual(self.derive(phonemes, f"t{typed}", f"{typed} > an"), "tan")
                        self.assertEqual(self.derive(phonemes, "ta", f"a > {typed}"), f"t{stored}")
                        self.assertEqual(self.derive(phonemes, f"{typed}t", f"t > n / {typed}_"), f"{stored}n")
                        self.assertEqual(self.derive(phonemes, f"t{typed}", f"t > n / _{typed}"), f"n{stored}")

    def test_a_sound_outside_the_inventory_matches_either_way(self):
        # One Change makes the sound and later ones look for it, written every way round.
        for first in (NASAL_NFC, NASAL_NFD):
            for second in (NASAL_NFC, NASAL_NFD):
                with self.subTest(first=first, second=second):
                    self.assertEqual(self.derive(["t", "k", "a", "e"], "ta", f"a > {first}", f"t > k / _{second}", f"{second} > e"), "ke")

    def test_c_cedilla_works_either_way(self):
        for stored in ("\u00e7", "c\u0327"):
            for typed in ("\u00e7", "c\u0327"):
                with self.subTest(stored=stored, typed=typed):
                    self.assertEqual(self.derive([stored, "a"], f"{typed}a", f"{typed} > k"), "ka")
                    self.assertEqual(self.derive(["k", "a"], "ka", f"k > {typed}"), f"{typed}a")

    def test_sound_changes_still_refuse_what_isnt_a_sound(self):
        for bad in ("\u0105", "p\u20dd", "\u0303", "\u02b0"):
            for notation in (f"{bad} > a", f"a > {bad}", f"t > n / {bad}_"):
                with self.subTest(notation=notation), self.assertRaises(Invalid):
                    self.derive(["t", "n", "a"], "ta", notation)

    def test_a_change_between_two_ways_of_writing_a_sound_does_nothing(self):
        with self.assertRaisesRegex(Invalid, "doesn't change anything"):
            self.derive(["t", "a"], "ta", f"{NASAL_NFC} > {NASAL_NFD}")

    def test_a_nasal_vowel_with_a_tone_mark(self):
        for stored in (NASAL_NFC, NASAL_NFD):
            for typed in (NASAL_NFC, NASAL_NFD):
                with self.subTest(stored=stored, typed=typed):
                    project = Project("Family")
                    parent = project.add_language("Parent", LanguageKind.PROTO_LANGUAGE)
                    parent.inventory.set_symbols(["t", "d", "a", "e", stored])
                    # A Class made by hand only has its own Phonemes, so it can't go by the sound's features.
                    parent.add_class("Nasal vowel", "Nv").add(stored)
                    parent.phonotactics.add_syllable_structure("CNv")
                    daughter = project.add_daughter(parent, "Daughter")
                    [link] = project.descents.links_into(daughter)
                    form = Form.parse(f"t{typed}\u0301", parent.inventory.symbols)

                    def result(notation):
                        change = project.descents.add_sound_change(link, notation)
                        return unicodedata.normalize("NFC", str(change.apply_to(form)))

                    # The tone stays on the vowel, unless the Change names it.
                    self.assertEqual(result(f"{typed} > e"), "t\u00e9")
                    self.assertEqual(result("Nv > e"), "t\u00e9")
                    self.assertEqual(result(f"{typed}\u0301 > e"), "te")
                    self.assertEqual(result("Nv > {toneless}"), "t\u00e3")
                    self.assertEqual(result(f"t > d / _{typed}\u0301"), "d\u00e3\u0301")
                    self.assertEqual(result(f"t > d / _{typed} {{Onset}}"), "d\u00e3\u0301")

class TestNonSyllabicSymbols(unittest.TestCase):
    """A vowel letter with the non-syllabic mark is that vowel, even u̯, which ipa3 has as another way to write /w/."""

    def test_u_with_the_mark_is_a_vowel(self):
        char = ipa_char(NON_SYLLABIC_U)
        assert isinstance(char, IPAVowel)
        self.assertEqual(char.name, "non-syllabic close back rounded vowel")
        self.assertEqual(char.unicode_repr, NON_SYLLABIC_U)
        self.assertTrue(is_non_syllabic(NON_SYLLABIC_U))

    def test_every_vowel_letter_can_have_the_mark(self):
        vowels = [symbol for symbol, char in UNICODE_TO_IPA.items() if isinstance(char, IPAVowel)]
        self.assertGreater(len(vowels), 30)
        for vowel in vowels:
            plain = ipa_char(vowel)
            assert isinstance(plain, IPAVowel)
            for symbol in {f(vowel + "\u032f") for f in (str, lambda s: unicodedata.normalize("NFC", s), lambda s: unicodedata.normalize("NFD", s))}:
                with self.subTest(symbol=symbol):
                    char = ipa_char(symbol)
                    assert isinstance(char, IPAVowel)
                    self.assertTrue(is_non_syllabic(symbol))
                    self.assertFalse(is_non_syllabic(vowel))
                    self.assertEqual((char.height, char.backness, char.roundness), (plain.height, plain.backness, plain.roundness))

    def test_other_marks_can_go_with_it(self):
        for symbol in ("\u0169\u032f", "u\u032f\u0303", "u\u0303\u032f", "i\u032f\u030a", "i\u030a\u032f", "u\u032f\u02de"):
            with self.subTest(symbol=symbol):
                self.assertTrue(is_non_syllabic(symbol))

    def test_consonants_are_still_consonants(self):
        for symbol in ("w", "\u028d", "j", "\u0265", "\u0270", "k\u02b7", "w\u0303", "w\u0325", "r\u032f"):
            with self.subTest(symbol=symbol):
                self.assertIsInstance(ipa_char(symbol), IPAConsonant)
                self.assertFalse(is_non_syllabic(symbol))
        # On its own, the mark for labialization is a diacritic, not a sound.
        for symbol in ("\u02b7", "\u032f", "u\u032f\u032f\u20dd", "au\u032f"):
            self.assertIsNone(ipa_char(symbol))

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

    def test_diphthongs_with_u(self):
        self.language.inventory.set_symbols(["t", "n", "w", "a", "u", NON_SYLLABIC_U])
        self.assertEqual(self.split("tau̯ta"), [("t", "a", NON_SYLLABIC_U), ("t", "a")])
        self.assertEqual(self.split("tu̯a"), [("t", NON_SYLLABIC_U, "a")])
        self.assertIsNone(self.split("tu̯"))
        # /w/ is a consonant, so it can't end a (C)V(V) syllable.
        self.assertIsNone(self.split("tawta"))
        self.assertEqual(self.split("tawa"), [("t", "a"), ("w", "a")])

    def test_u_is_in_the_vowel_class(self):
        self.language.inventory.set_symbols(["t", "w", "a", "u", NON_SYLLABIC_U])
        self.assertEqual(self.language.get_class("Vowel").symbols, ["a", "u", NON_SYLLABIC_U])
        self.assertEqual(self.language.get_class("Consonant").symbols, ["t", "w"])

    def test_sound_changes_see_u_as_a_vowel(self):
        with tempfile.TemporaryDirectory() as folder:
            file = path.join(folder, "test.wwproj")
            project = wwapi.new("Test", file)
            project.add_language("Parent", "proto-language")
            project.set_phonemes("Parent", ["p", "t", "n", "w", "a", "u", NON_SYLLABIC_U])
            project.add_entry("Parent", "pau̯ta", ["diphthong"])
            project.add_entry("Parent", "pawta", ["glide"])
            project.add_daughter("Parent", "Daughter")
            project.add_sound_change("Parent", "Daughter", "t > n / V_V")
            project.save()
            project = wwapi.open(file)
            project.recalculate("Daughter")
            self.assertEqual(project.entry("Daughter", "diphthong")["form"], "pau̯na")
            self.assertEqual(project.entry("Daughter", "glide")["form"], "pawta")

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
