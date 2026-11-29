# test/test_spelling_contexts.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from orthography import Orthography, WritingSystemType
from sound_context import ANYWHERE, WORD_BOUNDARY, Context
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

def contexts(project: Project) -> list:
    # Every rule's context in every Orthography, which should survive a save.
    return [(rule.id, str(rule.context)) for language in project.languages for orthography in language.orthographies for rule in orthography.rules]

class TestSpellingContexts(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("s", "t", "k", "a", "i", "u"):
            self.language.inventory.add(symbol)
        self.vowels = self.language.get_class("Vowel")
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.arabic = self.project.scripts.add("Abjad")
        # A small abjad: s, t, k, a mark that holds a vowel at the start of a word, and a mark for long /i/.
        for name, code_point in (("sin", 0x0633), ("ta", 0x062A), ("kaf", 0x0643), ("alif", 0x0627), ("ya", 0x064A)):
            self.arabic.add_grapheme(code_point, name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def roman(self) -> Orthography:
        # /s/ is written ss between vowels and s everywhere else.
        orthography = self.language.orthographies.add("Romanization", self.latin)
        for phonemes, text in (("s", "s"), ("t", "t"), ("k", "k"), ("a", "a"), ("i", "i"), ("u", "u")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        orthography.add_rule("s", orthography.parse_graphemes("ss"), Context(self.vowels, self.vowels))
        return orthography

    def spell(self, orthography: Orthography, form: str) -> str:
        return orthography.spell(Form.parse(form, self.language.inventory.symbols)).text()

    def test_one_phoneme_spelled_two_ways_by_context(self):
        orthography = self.roman()
        self.assertEqual(self.spell(orthography, "asa"), "assa")
        self.assertEqual(self.spell(orthography, "sas"), "sas")
        self.assertEqual(self.spell(orthography, "tasku"), "tasku")
        self.assertEqual(self.spell(orthography, "isusi"), "issussi")
        # The contextual rule wins over the general one even though it's lower in the list.
        spelling = orthography.spell(Form(["a", "s", "a"]))
        self.assertEqual(str(spelling.pieces[1].rule.context), "Vowel _ Vowel")  # pyright: ignore[reportOptionalMemberAccess, reportAttributeAccessIssue]  None would fail the test anyway.

    def test_word_edge_and_phoneme_contexts(self):
        orthography = self.roman()
        # k at the end of a word is written c, and /s/ right before /t/ is written z.
        orthography.add_rule("k", orthography.parse_graphemes("c"), Context(None, WORD_BOUNDARY))
        orthography.add_rule("s", orthography.parse_graphemes("z"), Context(None, "t"))  # pyright: ignore[reportArgumentType]  A Phoneme can be given as its symbol.
        self.assertEqual(self.spell(orthography, "kak"), "kac")
        self.assertEqual(self.spell(orthography, "asta"), "azta")
        self.assertEqual(str(orthography.rules[-1].context), "_ t")
        self.assertIs(orthography.rules[-1].context.after, self.language.inventory.get("t"))

    def test_more_specific_context_wins_then_the_earlier_rule(self):
        orthography = self.language.orthographies.add("Romanization", self.latin)
        orthography.add_rule("s", orthography.parse_graphemes("s"))
        one_side = orthography.add_rule("s", orthography.parse_graphemes("z"), Context(self.vowels, None))
        both = orthography.add_rule("s", orthography.parse_graphemes("x"), Context(self.vowels, self.vowels))
        orthography.add_rule("a", orthography.parse_graphemes("a"))
        self.assertEqual(self.spell(orthography, "asa"), "axa")
        self.assertEqual(self.spell(orthography, "as"), "az")
        self.assertEqual(self.spell(orthography, "sa"), "sa")
        # Two contexts that are just as specific go by the order.
        orthography.add_rule("s", orthography.parse_graphemes("q"), Context(None, self.vowels))
        self.assertEqual(self.spell(orthography, "as"), "az")
        self.assertEqual(self.spell(orthography, "sa"), "qa")
        orthography.move_rule(orthography.rules[-1], 0)
        self.assertEqual(self.spell(orthography, "asa"), "axa")
        orthography.remove_rule(both)
        self.assertEqual(self.spell(orthography, "asa"), "aqa")
        self.assertIsNotNone(one_side)

    def test_longest_match_still_wins_over_context(self):
        orthography = self.roman()
        orthography.add_rule("ts", orthography.parse_graphemes("c"))
        orthography.add_rule("t", orthography.parse_graphemes("d"), Context(None, "s"))  # pyright: ignore[reportArgumentType]  A Phoneme can be given as its symbol.
        self.assertEqual(self.spell(orthography, "atsa"), "aca")
        # A sequence rule can have a context too, which looks around the whole sequence.
        orthography.add_rule("ts", orthography.parse_graphemes("tz"), Context(WORD_BOUNDARY, None))
        self.assertEqual(self.spell(orthography, "tsatsa"), "tzaca")

    def test_contextual_rule_alone_leaves_gaps_where_it_doesnt_fit(self):
        orthography = self.language.orthographies.add("Romanization", self.latin)
        orthography.add_rule("a", orthography.parse_graphemes("a"))
        orthography.add_rule("s", orthography.parse_graphemes("ss"), Context(self.vowels, self.vowels))
        self.assertEqual(self.spell(orthography, "asa"), "assa")
        spelling = orthography.spell(Form(["s", "a", "s", "a"]))
        self.assertEqual(spelling.text(), "?assa")
        self.assertEqual(spelling.missing, ("s",))
        self.language.lexicon.add("sasa", ["a word"])
        self.language.lexicon.add("asa", ["another"])
        gaps = self.language.spelling_gaps(orthography)
        self.assertEqual([gap.positions for gap in gaps], [(0,)])

    def test_abjad_leaves_out_vowels(self):
        abjad = self.language.orthographies.add("Native", self.arabic, WritingSystemType.ABJAD)
        for phonemes, text in (("s", "س"), ("t", "ت"), ("k", "ك")):
            abjad.add_rule(phonemes, abjad.parse_graphemes(text))
        added = abjad.leave_out(p.symbol for p in self.language.inventory if p.ipa.is_vowel)
        self.assertEqual([rule.phonemes for rule in added], [("a",), ("i",), ("u",)])
        self.assertTrue(all(rule.grapheme_ids == () for rule in added))
        self.assertEqual(self.spell(abjad, "kita"), "كت")
        self.assertEqual(self.spell(abjad, "sukut"), "سكت")
        # A vowel at the start of a word is carried by alif, and long-ish /i/ before a word edge by ya.
        abjad.add_rule("a", abjad.parse_graphemes("ا"), Context(WORD_BOUNDARY, None))
        abjad.add_rule("i", abjad.parse_graphemes("ي"), Context(None, WORD_BOUNDARY))
        self.assertEqual(self.spell(abjad, "aski"), "اسكي")
        # Dropped vowels aren't gaps.
        self.language.lexicon.add("tasaki", ["a word"])
        self.assertEqual(self.language.spelling_gaps(abjad), [])
        spelling = abjad.spell(Form(["t", "a", "s", "a", "k", "i"]))
        self.assertTrue(spelling.is_complete)
        self.assertEqual(spelling.text(), "تسكي")
        # Leaving out again skips the vowels that already have a rule.
        self.assertEqual(abjad.leave_out(["a", "i", "u"]), [])

    def test_leave_out_keeps_existing_spellings(self):
        orthography = self.roman()
        added = orthography.leave_out(["a", "ə"])
        self.assertEqual(added, [orthography.rules[-1]])
        self.assertEqual(added[0].phonemes, ("ə",))
        self.assertEqual(self.spell(orthography, "asa"), "assa")

    def test_set_and_clear_a_context(self):
        orthography = self.roman()
        rule = orthography.rules[0]
        orthography.set_rule(rule, context=Context(WORD_BOUNDARY, None))
        self.assertEqual(str(rule.context), "# _")
        # Leaving it out keeps it, and ANYWHERE takes it off.
        orthography.set_rule(rule, graphemes=orthography.parse_graphemes("z"))
        self.assertEqual(str(rule.context), "# _")
        orthography.set_rule(rule, context=ANYWHERE)
        self.assertTrue(rule.context.is_empty)

    def test_context_has_to_be_in_the_language(self):
        orthography = self.roman()
        other = self.project.add_language("Otherish")
        other.inventory.add("p")
        theirs = other.get_class("Vowel")
        with self.assertRaises(ValueError):
            orthography.add_rule("s", [], Context("p", None))  # pyright: ignore[reportArgumentType]  Testing a bad value.
        with self.assertRaises(ValueError):
            orthography.add_rule("s", [], Context(theirs, None))
        rule = orthography.rules[0]
        with self.assertRaises(ValueError):
            orthography.set_rule(rule, graphemes=[], context=Context(theirs, None))
        # Nothing was changed.
        self.assertEqual(len(orthography.graphemes_of(rule)), 1)
        self.assertTrue(rule.context.is_empty)

    def test_removed_context_phoneme_or_class_breaks_the_rule(self):
        orthography = self.roman()
        fronts = self.language.add_class("High front")
        fronts.add("i")
        before_t = orthography.add_rule("s", orthography.parse_graphemes("z"), Context(None, "t"))  # pyright: ignore[reportArgumentType]  A Phoneme can be given as its symbol.
        front = orthography.add_rule("k", orthography.parse_graphemes("c"), Context(None, fronts))
        self.assertEqual(self.spell(orthography, "ki"), "ci")
        self.language.remove_class(fronts)
        self.assertTrue(orthography.is_broken(front))
        self.assertFalse(orthography.context_is_live(front))
        self.assertEqual(self.spell(orthography, "ki"), "ki")
        self.language.inventory.remove("t")
        self.assertTrue(orthography.is_broken(before_t))
        self.assertEqual(orthography.spell(Form(["a", "s", "t"])).text(), "ast")
        # Broken contexts aren't saved, like Allophone Rules.
        loaded = self.round_trip().languages[0].orthographies.get(orthography.id)
        self.assertEqual([rule.id for rule in loaded.rules], [rule.id for rule in orthography.rules if rule not in (before_t, front)])  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Fixing the context before saving keeps the rule.
        orthography.set_rule(front, context=Context(None, self.vowels))
        self.assertFalse(orthography.is_broken(front))
        self.assertIsNotNone(self.round_trip().languages[0].orthographies.get(orthography.id).get_rule(front.id))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_orthography_outside_a_language_takes_only_word_edges(self):
        orthography = Orthography(1, "Loose", self.latin, lambda: 99)
        rule = orthography.add_rule("k", orthography.parse_graphemes("c"), Context(None, WORD_BOUNDARY))
        self.assertEqual(orthography.spell(Form(["k", "k"])).text(), "?c")
        self.assertTrue(orthography.context_is_live(rule))
        with self.assertRaises(ValueError):
            orthography.add_rule("k", [], Context(self.vowels, None))

    def test_round_trip(self):
        orthography = self.roman()
        orthography.add_rule("k", orthography.parse_graphemes("c"), Context(None, WORD_BOUNDARY))
        orthography.add_rule("s", orthography.parse_graphemes("z"), Context("t", None))  # pyright: ignore[reportArgumentType]  A Phoneme can be given as its symbol.
        abjad = self.language.orthographies.add("Native", self.arabic, WritingSystemType.ABJAD)
        abjad.add_rule("s", abjad.parse_graphemes("س"))
        abjad.leave_out(["a"])
        abjad.add_rule("a", abjad.parse_graphemes("ا"), Context(WORD_BOUNDARY, None))
        for form in ("asa", "kak", "tsas", "sak"):
            self.language.lexicon.add(form, [form])
        spellings = [(o.name, o.spell(e).text()) for o in self.language.orthographies for e in self.language.lexicon]
        loaded = self.round_trip()
        self.assertEqual(contexts(loaded), contexts(self.project))
        language = loaded.languages[0]
        self.assertEqual([(o.name, o.spell(e).text()) for o in language.orthographies for e in language.lexicon], spellings)
        # The loaded contexts point at the loaded Language's own Phonemes and Classes.
        rule = language.orthographies.get(orthography.id).rules[6]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIs(rule.context.before, language.get_class("Vowel"))
        self.assertFalse(loaded.is_dirty)

    def test_context_edits_save_as_patches(self):
        orthography = self.roman()
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        orthography.set_rule(orthography.rules[0], context=Context(WORD_BOUNDARY, None))
        orthography.set_rule(orthography.rules[-1], context=ANYWHERE)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(contexts(Project.load(self.file)), contexts(self.project))

    def test_file_without_contexts_loads_rules_for_anywhere(self):
        orthography = self.roman()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for record in contents.records(ChunkType.SPELLING_RULES):
            record.ClearField("context_before")
            record.ClearField("context_after")
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0].orthographies.get(orthography.id)
        self.assertTrue(all(rule.context.is_empty for rule in loaded.rules))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def corrupt(self, change):
        orthography = self.roman()
        other = self.project.add_language("Otherish")
        other.inventory.add("p")
        other.add_class("Labials").add("p")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, contents._records[ChunkType.SPELLING_RULES][orthography.rules[-1].id], other)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_context_phoneme_of_another_language_is_corrupt(self):
        def change(contents, record, other):
            record.context_before.id = other.inventory.get("p").id
        self.corrupt(change)

    def test_context_class_of_another_language_is_corrupt(self):
        def change(contents, record, other):
            record.context_after.id = other.get_class("Labials").id
        self.corrupt(change)

if __name__ == "__main__":
    unittest.main()
