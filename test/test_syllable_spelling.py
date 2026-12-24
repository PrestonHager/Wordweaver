# test/test_syllable_spelling.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from orthography import SpellingUnit, WritingSystemType
from sound_context import WORD_BOUNDARY, Context
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

SYLLABLE = SpellingUnit.SYLLABLE
MARK = SpellingUnit.VOWEL_MARK

def snapshot(project: Project) -> list:
    # Every rule of every Orthography, with its unit, which should survive a save.
    return [[(o.id, [(r.id, r.phonemes, r.grapheme_ids, r.unit) for r in o.rules]) for o in language.orthographies]
            for language in project.languages]

class TestSyllableSpelling(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "t", "n", "s", "a", "i", "u"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        self.orthographies = self.language.orthographies

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        return Project.load(self.file)

    def spell(self, orthography, form: str) -> str:
        return orthography.spell(self.language.lexicon.add(form, [form]).form).text()

    def syllabary(self):
        # A small kana-like syllabary: a sign for each CV and V syllable, and n on its own for a Coda.
        kana = self.project.scripts.add("Kana")
        orthography = self.orthographies.add("Kana", kana, WritingSystemType.SYLLABARY)
        for syllable, sign in (("ka", "か"), ("ki", "き"), ("ku", "く"), ("ta", "た"), ("na", "な"), ("a", "あ"), ("i", "い")):
            orthography.add_rule(syllable, [kana.add_grapheme(sign)], unit=SYLLABLE)
        orthography.add_rule("n", [kana.add_grapheme("ん")])
        return orthography

    def abugida(self):
        # A small Devanagari-like abugida: consonant letters carry an inherent /a/, other vowels after a consonant are marks,
        # and a vowel anywhere else is written with its own letter.
        script = self.project.scripts.add("Devanagari")
        g = {text: script.add_grapheme(text) for text in ("क", "त", "न", "स", "अ", "इ", "उ", "ि", "ु")}
        orthography = self.orthographies.add("Native", script, WritingSystemType.ABUGIDA)
        for phoneme, letter in (("k", "क"), ("t", "त"), ("n", "न"), ("s", "स"), ("a", "अ"), ("i", "इ"), ("u", "उ")):
            orthography.add_rule(phoneme, [g[letter]])
        orthography.add_rule("a", [], unit=MARK)
        orthography.add_rule("i", [g["ि"]], unit=MARK)
        orthography.add_rule("u", [g["ु"]], unit=MARK)
        return orthography

    def test_spell_a_small_syllabary(self):
        kana = self.syllabary()
        self.assertEqual(self.spell(kana, "kana"), "かな")
        self.assertEqual(self.spell(kana, "aki"), "あき")
        self.assertEqual(self.spell(kana, "kitan"), "きたん")
        spelling = kana.spell(self.language.lexicon.add("kuna", ["x"]))
        self.assertTrue(spelling.is_complete)
        self.assertEqual([piece.rule.unit for piece in spelling.pieces], [SYLLABLE, SYLLABLE])  # pyright: ignore[reportOptionalMemberAccess, reportAttributeAccessIssue]  It's complete, and spelled by sound.
        self.assertEqual([piece.phonemes for piece in spelling.pieces], [("k", "u"), ("n", "a")])

    def test_unspelled_syllables_are_gaps(self):
        kana = self.syllabary()
        spelling = kana.spell(self.language.lexicon.add("tusa", ["x"]))
        self.assertEqual(spelling.text(), "??")
        self.assertEqual(spelling.missing, ("tu", "sa"))
        self.assertEqual([piece.phonemes for piece in spelling.gaps], [("t", "u"), ("s", "a")])
        gaps = self.language.spelling_gaps(kana)
        self.assertEqual([(gap.entry.form.phonemes, gap.missing, gap.positions) for gap in gaps], [(("t", "u", "s", "a"), ("tu", "sa"), (0, 2))])
        # A Coda the syllable rule leaves is spelled with Phoneme rules, and is a gap of its own when there isn't one.
        self.assertEqual(kana.spell(self.language.lexicon.add("kas", ["y"])).missing, ("s",))
        kana.add_rule("tu", [kana.script.add_grapheme("つ")], unit=SYLLABLE)
        self.assertEqual(kana.spell(self.language.lexicon.add("tuna", ["z"])).text(), "つな")

    def test_syllable_rules_beat_phoneme_rules(self):
        kana = self.syllabary()
        # Phoneme rules for /k/ and /a/ would also spell /ka/, but the syllable rule comes first, wherever it sits.
        kana.add_rule("k", [kana.script.add_grapheme("k")])
        kana.add_rule("a", [kana.script.add_grapheme("a")])
        kana.move_rule(kana.rules[-1], 0)
        self.assertEqual(self.spell(kana, "kaka"), "かか")
        # A syllable with no syllable rule falls back to the Phoneme rules.
        self.assertEqual(self.spell(kana, "kuk"), "くk")
        self.assertEqual(self.spell(kana, "sa"), "?")
        kana.add_rule("s", [kana.script.add_grapheme("s")])
        self.assertEqual(self.spell(kana, "sa"), "sa")

    def test_syllable_rules_dont_cross_syllables(self):
        kana = self.syllabary()
        # /ak/ isn't a syllable of a.ka, so this rule never fits there.
        kana.add_rule("ak", [kana.script.add_grapheme("x")], unit=SYLLABLE)
        self.assertEqual(self.spell(kana, "aka"), "あか")
        self.assertEqual(self.spell(kana, "ak"), "x")

    def test_form_that_cant_be_syllabified(self):
        kana = self.syllabary()
        kana.add_rule("k", [kana.script.add_grapheme("k")])
        # /kk/ doesn't fit (C)V(C), so syllable rules don't fit anywhere and the Phoneme rules spell what they can.
        self.assertEqual(self.spell(kana, "kka"), "kk?")

    def test_spell_a_small_abugida(self):
        native = self.abugida()
        # The inherent vowel gets no mark, and other vowels after a consonant are marks.
        self.assertEqual(self.spell(native, "kata"), "कत")
        self.assertEqual(self.spell(native, "kitu"), "कितु")
        self.assertEqual(self.spell(native, "sunik"), "सुनिक")
        # A vowel at the start of a word, or after another vowel, gets its own letter.
        self.assertEqual(self.spell(native, "ika"), "इक")
        self.assertEqual(self.spell(native, "aun"), "अउन")
        self.assertEqual(self.spell(native, "kai"), "कइ")
        spelling = native.spell(self.language.lexicon.add("kia", ["x"]))
        self.assertEqual([(piece.phonemes, piece.rule.unit) for piece in spelling.pieces],  # pyright: ignore[reportOptionalMemberAccess, reportAttributeAccessIssue]  None would fail the test anyway.
                         [(("k",), SpellingUnit.PHONEMES), (("i",), MARK), (("a",), SpellingUnit.PHONEMES)])

    def test_vowel_mark_only_goes_on_a_consonant_in_its_syllable(self):
        # In a Language whose syllables are only VC and V, a consonant is always a Coda.
        self.language.phonotactics.remove_syllable_structure(self.language.phonotactics.syllable_structures[0])
        self.language.phonotactics.add_syllable_structure("VC")
        self.language.phonotactics.add_syllable_structure("V")
        native = self.abugida()
        # a.ki would mark the /i/, but ak.i splits the /i/ off into a syllable of its own, so it gets its own letter.
        self.assertEqual(self.spell(native, "aki"), "अकइ")

    def test_vowel_mark_without_syllables(self):
        # Without any Syllable Structures, a vowel mark goes on any vowel right after a consonant.
        self.language.phonotactics.remove_syllable_structure(self.language.phonotactics.syllable_structures[0])
        native = self.abugida()
        self.assertEqual(self.spell(native, "akita"), "अकित")

    def test_syllable_and_vowel_mark_rules_can_have_a_context(self):
        kana = self.syllabary()
        # A different sign for /ka/ at the end of a word, which beats the plain /ka/ rule there.
        kana.add_rule("ka", [kana.script.add_grapheme("カ")], Context(None, WORD_BOUNDARY), unit=SYLLABLE)
        self.assertEqual(self.spell(kana, "kaka"), "かカ")
        native = self.abugida()
        # A long mark for /i/ at the end of a word.
        native.add_rule("i", [native.script.add_grapheme("ी")], Context(None, WORD_BOUNDARY), unit=MARK)
        self.assertEqual(self.spell(native, "kiki"), "किकी")

    def test_read_syllabary_and_abugida_text_back(self):
        kana = self.syllabary()
        self.assertEqual(kana.read("かな").words[0].best.form.phonemes, ("k", "a", "n", "a"))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        native = self.abugida()
        # The inherent vowel isn't written, and without a virama a bare consonant looks the same, so both are offered.
        read = [candidate.form.phonemes for candidate in native.read("कित").words[0].candidates]
        self.assertIn(("k", "i", "t", "a"), read)
        self.assertIn(("k", "i", "t"), read)
        self.assertIn(("i", "k", "a"), [candidate.form.phonemes for candidate in native.read("इक").words[0].candidates])

    def test_leave_out_only_counts_phoneme_rules(self):
        native = self.abugida()
        # /a/ has a vowel mark rule (the inherent vowel) and a Phoneme rule, so it's skipped. /e/ only gets a vowel mark rule,
        # which doesn't spell it on its own, so leave_out still adds a rule that writes nothing for it.
        native.add_rule("e", [native.script.add_grapheme("े")], unit=MARK)
        added = native.leave_out(["a", "e"])
        self.assertEqual([(rule.phonemes, rule.unit, rule.grapheme_ids) for rule in added], [(("e",), SpellingUnit.PHONEMES, ())])

    def test_alphabets_are_unchanged(self):
        # An Orthography with only Phoneme rules still lets a digraph run across a syllable break.
        latin = self.project.scripts.add_from_preset("Latin")
        roman = self.orthographies.add("Roman", latin)
        for phonemes, text in (("t", "t"), ("s", "s"), ("a", "a"), ("ts", "c")):
            roman.add_rule(phonemes, roman.parse_graphemes(text))
        self.assertEqual(self.spell(roman, "atsa"), "aca")

    def test_change_a_rules_unit(self):
        kana = self.syllabary()
        rule = kana.rules[0]
        kana.set_rule(rule, unit=SpellingUnit.PHONEMES)
        self.assertIs(rule.unit, SpellingUnit.PHONEMES)
        self.assertEqual(rule.phonemes, ("k", "a"))
        kana.set_rule(rule, phonemes="ku")
        self.assertIs(rule.unit, SpellingUnit.PHONEMES)
        self.assertEqual(str(SYLLABLE), "Syllable")
        self.assertEqual(str(MARK), "Vowel mark")

    def test_round_trip(self):
        kana = self.syllabary()
        native = self.abugida()
        forms = ["kana", "kitan", "tusa", "kitu", "ika", "sunik"]
        for form in forms:
            self.language.lexicon.add(form, [form])
        before = [(o.spell(entry).text(), o.spell(entry).missing) for o in (kana, native) for entry in self.language.lexicon]
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        language = loaded.languages[0]
        after = [(o.spell(entry).text(), o.spell(entry).missing) for o in language.orthographies for entry in language.lexicon]
        self.assertEqual(after, before)
        # Edits after loading still syllabify with the loaded Phonotactics.
        new = language.orthographies.add("New", loaded.scripts.find("Kana"))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
        new.add_rule("ka", [loaded.scripts.find("Kana").grapheme_for(ord("か"))], unit=SYLLABLE)  # pyright: ignore[reportOptionalMemberAccess, reportArgumentType]  It's there.
        self.assertEqual(new.spell(language.lexicon.add("kaka", ["k"])).text(), "かか")

    def test_edits_save_as_patches(self):
        kana = self.syllabary()
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        kana.set_rule(kana.rules[0], unit=SpellingUnit.PHONEMES)
        kana.add_rule("a", [], unit=MARK)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(snapshot(Project.load(self.file)), snapshot(self.project))

    def test_old_rules_load_as_phoneme_rules(self):
        # Rules saved before units have no unit field, which reads as 0.
        kana = self.syllabary()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for record in contents.records(ChunkType.SPELLING_RULES):
            record.ClearField("unit")
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0].orthographies.get(kana.id)
        self.assertEqual({rule.unit for rule in loaded.rules}, {SpellingUnit.PHONEMES})  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_unknown_unit_is_corrupt(self):
        kana = self.syllabary()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.SPELLING_RULES][kana.rules[0].id].unit = 42  # pyright: ignore[reportAttributeAccessIssue]  A unit from a newer version.
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_contexts_apply_to_syllable_and_vowel_mark_rules(self):
        # #98's contexts and ordering hold on the syllable path too.
        kana = self.syllabary()
        script = kana.script
        word_start = Context(WORD_BOUNDARY, None)
        # A second sign for /ka/ only at the start of a word. It's lower in the list, but more specific, so it wins there.
        kana.add_rule("ka", [script.add_grapheme("カ")], word_start, unit=SYLLABLE)
        self.assertEqual(self.spell(kana, "kaka"), "カか")
        # A syllable rule whose context doesn't fit isn't used, and the syllable falls back to the general rule or a gap.
        kana.add_rule("su", [script.add_grapheme("す")], Context(None, WORD_BOUNDARY), unit=SYLLABLE)
        self.assertEqual(self.spell(kana, "kasu"), "カす")
        self.assertEqual(self.spell(kana, "suka"), "?か")
        # The context looks across the syllable break, at the whole Form.
        kana.add_rule("na", [script.add_grapheme("ナ")], Context("n", None), unit=SYLLABLE)  # pyright: ignore[reportArgumentType]  A Phoneme can be given as its symbol.
        self.assertEqual(self.spell(kana, "kanna"), "カんナ")
        # Vowel marks too: /u/ is written with a different mark at the end of a word.
        devanagari = self.abugida()
        devanagari.add_rule("u", [devanagari.script.add_grapheme("ू")], Context(None, WORD_BOUNDARY), unit=MARK)
        self.assertEqual(self.spell(devanagari, "kutu"), "कुतू")

    def test_broken_context_on_the_syllable_path(self):
        # A syllable rule whose context names a removed Phoneme or Class is broken, the same as a Phoneme rule.
        kana = self.syllabary()
        before_t = kana.add_rule("ki", [kana.script.add_grapheme("キ")], Context(None, "t"), unit=SYLLABLE)  # pyright: ignore[reportArgumentType]  A Phoneme can be given as its symbol.
        fronts = self.language.add_class("High front")
        fronts.add("i")
        after_i = kana.add_rule("n", [kana.script.add_grapheme("ン")], Context(fronts, None))
        self.assertEqual(self.spell(kana, "kita"), "キた")
        self.assertEqual(self.spell(kana, "kin"), "きン")
        self.language.inventory.remove("t")
        self.language.remove_class(fronts)
        self.assertTrue(kana.is_broken(before_t))
        self.assertTrue(kana.is_broken(after_i))
        self.assertEqual(self.spell(kana, "kin"), "きん")
        self.assertEqual(self.spell(kana, "kika"), "きか")

if __name__ == "__main__":
    unittest.main()
