# test/test_spelling_reader.py

import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from orthography import Orthography, WritingSystemType
from sound_context import WORD_BOUNDARY, Context
from spelling_reader import FailureKind, ReadStep, SpellingReader, sound_rule_steps
from wordweaver_project import Project

def forms(reading) -> list[str]:
    # Every candidate Form of a word, best first, written like a Form.
    return [str(form) for form in reading.forms]

class TestSpellingReader(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("s", "t", "k", "h", "ʃ", "t͡s", "a", "i", "u"):
            self.language.inventory.add(symbol)
        self.vowels = self.language.get_class("Vowel")
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.arabic = self.project.scripts.add("Abjad")
        for name, code_point in (("sin", 0x0633), ("ta", 0x062A), ("kaf", 0x0643), ("alif", 0x0627), ("ya", 0x064A)):
            self.arabic.add_grapheme(code_point, name)

    def form(self, text: str) -> Form:
        return Form.parse(text, self.language.inventory.symbols)

    def roman(self) -> Orthography:
        # An alphabet with two digraphs: /ʃ/ is sh and /t͡s/ is ts.
        orthography = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("s", "s"), ("t", "t"), ("k", "k"), ("h", "h"), ("a", "a"), ("i", "i"), ("u", "u"), ("ʃ", "sh"), ("t͡s", "c")):
            orthography.add_rule([phonemes], orthography.parse_graphemes(text))
        return orthography

    def abjad(self) -> Orthography:
        # Consonants are written, vowels are left out, except /a/ at the start of a word (alif) and /i/ at the end (ya).
        abjad = self.language.orthographies.add("Native", self.arabic, WritingSystemType.ABJAD)
        for phonemes, text in (("s", "س"), ("t", "ت"), ("k", "ك")):
            abjad.add_rule(phonemes, abjad.parse_graphemes(text))
        abjad.leave_out(["a", "i", "u"])
        abjad.add_rule("a", abjad.parse_graphemes("ا"), Context(WORD_BOUNDARY, None))
        abjad.add_rule("i", abjad.parse_graphemes("ي"), Context(None, WORD_BOUNDARY))
        return abjad

    def test_alphabet_reads_back_the_original_forms(self):
        orthography = self.roman()
        for text in ("kata", "ʃika", "t͡sutsu", "sakuta", "hitʃa"):
            spelled = orthography.spell(self.form(text)).text()
            reading = orthography.read(spelled)
            self.assertEqual(reading.words[0].best.form, self.form(text), spelled)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        reading = orthography.read("kata cuti")
        self.assertTrue(reading.is_read)
        self.assertFalse(reading.is_ambiguous)
        self.assertEqual(reading.forms, (self.form("kata"), self.form("t͡suti")))
        self.assertEqual([word.text for word in reading.words], ["kata", "cuti"])
        self.assertEqual([word.start for word in reading.words], [0, 5])
        # The pieces say which rule read which Graphemes.
        pieces = reading.words[1].best.pieces  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual([(p.start, p.end, p.phonemes) for p in pieces], [(0, 1, ("t͡s",)), (1, 2, ("u",)), (2, 3, ("t",)), (3, 4, ("i",))])
        self.assertEqual(pieces[0].rule, orthography.rules[-1])

    def test_digraph_that_could_be_two_letters_is_ambiguous(self):
        orthography = self.roman()
        word = orthography.read("shak").words[0]
        # /ʃ/ is spelled sh, but so is /s/ then /h/, and the digraph is read first.
        self.assertEqual(forms(word), ["ʃak", "shak"])
        self.assertTrue(word.is_ambiguous)
        self.assertEqual(len(word.ambiguities), 1)
        ambiguity = word.ambiguities[0]
        self.assertEqual((ambiguity.start, ambiguity.end, ambiguity.readings), (0, 2, (("ʃ",), ("s", "h"))))
        self.assertFalse(ambiguity.is_left_out)
        self.assertEqual(ambiguity.message, "⟨sh⟩ can be read as /ʃ/ or /sh/")

    def test_rules_writing_the_same_graphemes_give_every_reading(self):
        orthography = self.roman()
        # /k/ and /h/ are both written k at the end of a word here, so a final k could be either.
        orthography.add_rule("h", orthography.parse_graphemes("k"), Context(None, WORD_BOUNDARY))
        word = orthography.read("tak").words[0]
        self.assertEqual(forms(word), ["tah", "tak"])
        self.assertEqual([a.message for a in word.ambiguities], ["⟨k⟩ can be read as /h/ or /k/"])
        # But not where the context doesn't fit: there h is written h.
        self.assertEqual(forms(orthography.read("kat").words[0]), ["kat"])

    def test_lexicon_entries_come_first_and_are_marked(self):
        orthography = self.roman()
        entry = self.language.lexicon.add(self.form("shak"), ["a bird"])
        word = self.language.read_spelling(orthography, "shak").words[0]
        self.assertEqual(forms(word), ["shak", "ʃak"])
        self.assertTrue(word.best.is_entry)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(word.best.entries, (entry,))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertFalse(word.candidates[1].is_entry)
        # Unfinished Entries are left out, since they have no Form to spell.
        self.language.lexicon.add(Form(), ["nothing yet"])
        self.assertEqual(len(self.language.read_spelling(orthography, "shak").words[0].candidates), 2)

    def test_context_rules_read_back(self):
        orthography = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("s", "s"), ("t", "t"), ("a", "a"), ("i", "i")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        # /s/ is written ss between vowels.
        orthography.add_rule("s", orthography.parse_graphemes("ss"), Context(self.vowels, self.vowels))
        for text in ("asa", "sat", "tasis", "isast"):
            spelled = orthography.spell(self.form(text)).text()
            self.assertIn(self.form(text), orthography.read(spelled).words[0].forms, spelled)
        # ss between vowels is /s/, though /ss/ is spelled the same, since neither s is between vowels then.
        word = orthography.read("assa").words[0]
        self.assertEqual(forms(word), ["asa", "assa"])
        self.assertEqual(word.ambiguities[0].message, "⟨ss⟩ can be read as /s/ or /ss/")
        # A single s between vowels can't be read: the rule for /s/ only writes s elsewhere.
        word = orthography.read("asa").words[0]
        self.assertFalse(word.is_read)
        self.assertEqual(word.failure.kind, FailureKind.NO_FIT)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(word.failure.position, 1)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(word.failure.text, "s")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_abjad_gives_every_way_to_put_the_vowels_back(self):
        abjad = self.abjad()
        word = abjad.read("كت").words[0]
        # k and t, with a vowel or nothing before, between, and after them. /a/ can't start the word,
        # since that would be written with alif, and /i/ can't end it, since that would be written with ya.
        self.assertIn(self.form("kata"), word.forms)
        self.assertIn(self.form("kit"), word.forms)
        self.assertIn(self.form("kt"), word.forms)
        self.assertIn(self.form("ikt"), word.forms)
        self.assertNotIn(self.form("akt"), word.forms)
        self.assertNotIn(self.form("kti"), word.forms)
        self.assertEqual(len(word.candidates), 3 * 4 * 3)
        # Fewest Phonemes left out first.
        self.assertEqual(forms(word)[0], "kt")
        self.assertTrue(all(c.spelling.text() == "كت" for c in word.candidates))
        self.assertEqual(word.candidates[-1].left_out, ("u", "u", "u"))
        # The ambiguity is in what isn't written, between and after the consonants.
        self.assertEqual([(a.start, a.end) for a in word.ambiguities], [(0, 0), (1, 1), (2, 2)])
        self.assertTrue(all(a.is_left_out for a in word.ambiguities))
        self.assertEqual(word.ambiguities[0].message, "Phonemes that aren't written can go before ⟨ك⟩: nothing or /i/ or /u/")
        self.assertEqual(word.ambiguities[1].message, "Phonemes that aren't written can go between ⟨ك⟩ and ⟨ت⟩: nothing or /a/ or /i/ or /u/")
        self.assertEqual(word.ambiguities[2].message, "Phonemes that aren't written can go after ⟨ت⟩: nothing or /a/ or /u/")
        # The written vowels read back as themselves.
        self.assertEqual(forms(abjad.read("اسكي").words[0])[0], "aski")

    def test_abjad_puts_lexicon_entries_and_phonotactic_forms_first(self):
        abjad = self.abjad()
        self.language.phonotactics.add_syllable_structure("CV(C)")
        entry = self.language.lexicon.add(self.form("kusat"), ["a cup"])
        word = self.language.read_spelling(abjad, "كست").words[0]
        self.assertEqual(word.best.entries, (entry,))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Then the Forms the Phonotactics allow, like /kasat/, before ones they don't, like /kst/.
        rest = word.candidates[1:]
        allowed = [c for c in rest if not c.breaks_phonotactics]
        self.assertTrue(allowed)
        self.assertEqual(list(rest[:len(allowed)]), allowed)
        self.assertIn(self.form("kasat"), [c.form for c in allowed])
        self.assertTrue(rest[-1].breaks_phonotactics)

    def test_lexicon_entries_are_found_even_when_the_search_is_cut_short(self):
        abjad = self.abjad()
        entry = self.language.lexicon.add(self.form("sakatuku"), ["a long word"])
        reader = SpellingReader(abjad, self.language.lexicon, search_limit=20)
        word = reader.read("سكتك").words[0]
        self.assertTrue(word.truncated)
        self.assertEqual(word.best.entries, (entry,))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Without a Lexicon, it finds the readings that leave the fewest Phonemes out first, up to the limit.
        word = SpellingReader(abjad, limit=10).read("سكتك").words[0]
        self.assertTrue(word.truncated)
        self.assertEqual(len(word.candidates), 10)
        self.assertEqual(forms(word)[0], "sktk")
        self.assertTrue(all(len(c.left_out) <= 1 for c in word.candidates))
        self.assertFalse(abjad.read("كت").words[0].truncated)

    def test_unknown_graphemes_say_where_reading_failed(self):
        orthography = self.roman()
        reading = orthography.read("kata kaжa tiq")
        self.assertTrue(reading.words[0].is_read)
        self.assertFalse(reading.is_read)
        self.assertEqual([(f.position, f.text, f.kind) for f in reading.failures],
                         [(7, "ж", FailureKind.NOT_IN_SCRIPT), (12, "q", FailureKind.NO_RULE)])
        self.assertEqual(reading.forms, (self.form("kata"), None, None))
        self.assertEqual(str(reading.failures[0]), "⟨ж⟩ at character 8 isn't a Grapheme in the Script")
        self.assertEqual(str(reading.failures[1]), "No Spelling Rule writes ⟨q⟩ at character 13")

    def test_punctuation_and_code_points(self):
        orthography = self.roman()
        reading = orthography.read("kata, tika. U+0073U+0061")
        self.assertEqual([word.text for word in reading.words], ["kata", "tika", "U+0073U+0061"])
        self.assertEqual(reading.forms, (self.form("kata"), self.form("tika"), self.form("sa")))
        self.assertEqual([word.start for word in reading.words], [0, 6, 12])
        # A Grapheme the Script has is read even if it's punctuation, and a failure after a code point is placed right.
        failure = orthography.read("U+0073q").failures[0]
        self.assertEqual((failure.position, failure.text), (6, "q"))
        self.assertEqual(orthography.read("  ").words, ())

    def test_broken_rules_dont_read(self):
        orthography = self.roman()
        q = self.latin.grapheme_for(ord("q"))
        assert q is not None
        # A rule higher in the list wins, so k is written q now.
        orthography.move_rule(orthography.add_rule("k", [q]), 0)
        self.assertEqual(forms(orthography.read("qa").words[0]), ["ka"])
        self.latin.remove_grapheme(q)
        self.assertEqual(orthography.read("ka").forms, (self.form("ka"),))

    def test_step_sources_plug_in(self):
        orthography = self.roman()
        # A new kind of rule reads backwards with a step source of its own: here, x stands for /ki/.
        x = self.latin.grapheme_for(ord("x"))
        assert x is not None
        orthography.add_rule("ki", [x])
        steps = sound_rule_steps(orthography)
        self.assertIn(ReadStep(1, ("k", "i")), list(steps((x.id,), 0)))

        def nothing_after_t(ids, position):
            # Says /h/ can go after any t without being written. Spelling it forwards still has to give the text back.
            t = self.latin.grapheme_for(ord("t"))
            return [ReadStep(position, ("h",))] if position and t is not None and ids[position - 1] == t.id else []
        reader = SpellingReader(orthography, sources=[steps, nothing_after_t])
        self.assertEqual(forms(reader.read("xa").words[0]), ["kia"])
        # /th/ would be spelled th, not t, so the guess is thrown out.
        self.assertEqual(forms(reader.read("ta").words[0]), ["ta"])

    def test_read_spelling_needs_the_languages_orthography(self):
        other = self.project.add_language("Otherish")
        orthography = other.orthographies.add("Roman", self.latin)
        with self.assertRaises(KeyError):
            self.language.read_spelling(orthography, "ka")

if __name__ == "__main__":
    unittest.main()
