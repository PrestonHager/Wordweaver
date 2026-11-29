# test/test_block_composition.py

import unittest
import tempfile

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from block_composition import CompositionRule, decompose, layouts_in
from orthography import SpellingUnit, WritingSystemType
from wordweaver_project import Project
from writing import Component, ComponentPlacement
from wwformat import ChunkType, CorruptFileError, FileContents

LEFT, RIGHT, ABOVE, BELOW = ComponentPlacement.LEFT, ComponentPlacement.RIGHT, ComponentPlacement.ABOVE, ComponentPlacement.BELOW
# The jamo each Phoneme is written with, and the null initial ㅇ for a syllable with no Onset.
JAMO = {"k": "ㄱ", "n": "ㄴ", "m": "ㅁ", "s": "ㅅ", "a": "ㅏ", "i": "ㅣ", "o": "ㅗ", "u": "ㅜ"}
# The blocks in the Script, with their jamo and where each goes. ㅏ and ㅣ sit right of the initial, ㅗ and ㅜ below it.
BLOCKS = {
    "가": (("ㄱ", LEFT), ("ㅏ", RIGHT)),
    "간": (("ㄱ", LEFT), ("ㅏ", RIGHT), ("ㄴ", BELOW)),
    "나": (("ㄴ", LEFT), ("ㅏ", RIGHT)),
    "니": (("ㄴ", LEFT), ("ㅣ", RIGHT)),
    "마": (("ㅁ", LEFT), ("ㅏ", RIGHT)),
    "아": (("ㅇ", LEFT), ("ㅏ", RIGHT)),
    "안": (("ㅇ", LEFT), ("ㅏ", RIGHT), ("ㄴ", BELOW)),
    "고": (("ㄱ", ABOVE), ("ㅗ", BELOW)),
    "곤": (("ㄱ", ABOVE), ("ㅗ", BELOW), ("ㄴ", BELOW)),
    "누": (("ㄴ", ABOVE), ("ㅜ", BELOW)),
}
LAYOUTS = [(LEFT, RIGHT), (ABOVE, BELOW), (LEFT, RIGHT, BELOW), (ABOVE, BELOW, BELOW)]

def snapshot(project: Project) -> list:
    # Every Composition Rule of every Orthography, which should survive a save.
    return [[(o.id, [(r.id, r.placements) for r in o.composition_rules]) for o in language.orthographies]
            for language in project.languages]

class TestBlockComposition(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(list(JAMO))
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        self.script = self.project.scripts.add("Hangul")
        self.jamo = {text: self.script.add_grapheme(text) for text in [*JAMO.values(), "ㅇ"]}
        self.blocks = {}
        for text, parts in BLOCKS.items():
            block = self.script.add_grapheme(text)
            self.script.set_components(block, [Component(self.jamo[part].id, placement=placement) for part, placement in parts])
            self.blocks[text] = block

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        return Project.load(self.file)

    def hangul(self, layouts=LAYOUTS):
        # A small Hangul-style featural Orthography: one jamo per Phoneme, and ㅇ + the vowel for a syllable with no Onset.
        orthography = self.language.orthographies.add("Hangul", self.script, WritingSystemType.FEATURAL)
        for phoneme, jamo in JAMO.items():
            orthography.add_rule(phoneme, [self.jamo[jamo]])
        for vowel in "aiou":
            orthography.add_rule(vowel, [self.jamo["ㅇ"], self.jamo[JAMO[vowel]]], unit=SpellingUnit.SYLLABLE)
        for layout in layouts:
            orthography.add_composition_rule(layout)
        return orthography

    def spell(self, orthography, form: str):
        return orthography.spell(self.language.lexicon.add(form, [form]))

    def test_spell_a_small_hangul_style_orthography(self):
        hangul = self.hangul()
        self.assertTrue(hangul.composes)
        for form, written in (("kan", "간"), ("kana", "가나"), ("kon", "곤"), ("ako", "아고"), ("anko", "안고"), ("nunima", "누니마")):
            self.assertEqual(self.spell(hangul, form).text(), written, form)
        spelling = self.spell(hangul, "kanko")
        self.assertTrue(spelling.is_complete)
        self.assertEqual(spelling.graphemes, (self.blocks["간"], self.blocks["고"]))
        self.assertTrue(all(piece.is_composed for piece in spelling.pieces))
        self.assertEqual([piece.phonemes for piece in spelling.pieces], [("k", "a", "n"), ("k", "o")])
        self.assertEqual([piece.rule.placements for piece in spelling.pieces],  # pyright: ignore[reportOptionalMemberAccess, reportAttributeAccessIssue]  They're composed.
                         [(LEFT, RIGHT, BELOW), (ABOVE, BELOW)])
        # Each block keeps the pieces it was composed from, for reading it back.
        self.assertEqual([g.text for part in spelling.pieces[0].parts for g in part.graphemes], ["ㄱ", "ㅏ", "ㄴ"])
        self.assertEqual(decompose(self.blocks["간"], self.script), [self.jamo["ㄱ"], self.jamo["ㅏ"], self.jamo["ㄴ"]])
        self.assertEqual(decompose(self.jamo["ㄱ"], self.script), [self.jamo["ㄱ"]])

    def test_without_composition_rules_the_jamo_are_written_apart(self):
        hangul = self.hangul(layouts=[])
        self.assertFalse(hangul.composes)
        self.assertEqual(self.spell(hangul, "kanko").text(), "ㄱㅏㄴㄱㅗ")
        rule = hangul.add_composition_rule([LEFT, RIGHT, BELOW])
        self.assertEqual(self.spell(hangul, "kan").text(), "간")
        hangul.remove_composition_rule(rule)
        self.assertEqual(self.spell(hangul, "kan").text(), "ㄱㅏㄴ")

    def test_a_syllable_with_no_block_is_a_gap(self):
        hangul = self.hangul()
        spelling = self.spell(hangul, "sakan")
        self.assertEqual(spelling.text(), "?간")
        self.assertEqual(spelling.missing, ("sa",))
        self.assertEqual(spelling.missing_blocks, ("sa",))
        gap = spelling.gaps[0]
        self.assertTrue(gap.is_missing_block)
        self.assertEqual(gap.phonemes, ("s", "a"))
        self.assertEqual([g.text for part in gap.parts for g in part.graphemes], ["ㅅ", "ㅏ"])
        # The gap report has it, and adding the block fills it.
        gaps = self.language.spelling_gaps(hangul)
        self.assertEqual([(g.entry.form.phonemes, g.missing, g.positions) for g in gaps], [(("s", "a", "k", "a", "n"), ("sa",), (0,))])
        block = self.script.add_grapheme("사")
        self.script.set_components(block, [Component(self.jamo["ㅅ"].id, placement=LEFT), Component(self.jamo["ㅏ"].id, placement=RIGHT)])
        self.assertEqual(self.spell(hangul, "sakan").text(), "사간")
        self.assertEqual(self.language.spelling_gaps(hangul), [])

    def test_a_syllable_the_rules_cant_spell_is_a_whole_syllable_gap(self):
        # /e/ has no Spelling Rule, so /ke/ isn't a missing block, just a syllable with no rule.
        self.language.inventory.set_symbols([*JAMO, "e"])
        hangul = self.hangul()
        spelling = self.spell(hangul, "keka")
        self.assertEqual(spelling.text(), "?가")
        self.assertEqual(spelling.missing, ("ke",))
        self.assertEqual(spelling.missing_blocks, ())
        self.assertFalse(spelling.gaps[0].is_missing_block)

    def test_placements_have_to_match(self):
        # 가 is built Left + Right, so an Above + Below rule doesn't find it, and 고 is Above + Below.
        hangul = self.hangul(layouts=[(ABOVE, BELOW)])
        self.assertEqual(self.spell(hangul, "kako").text(), "?고")
        hangul.add_composition_rule([LEFT, RIGHT])
        self.assertEqual(self.spell(hangul, "kako").text(), "가고")

    def test_the_first_rule_with_a_block_wins(self):
        # Two blocks with the same jamo in different layouts. The rule that comes first picks.
        tall = self.script.add_grapheme("U+E000", "tall ka")
        self.script.set_components(tall, [Component(self.jamo["ㄱ"].id, placement=ABOVE), Component(self.jamo["ㅏ"].id, placement=BELOW)])
        hangul = self.hangul(layouts=[(LEFT, RIGHT), (ABOVE, BELOW)])
        self.assertEqual(self.spell(hangul, "ka").graphemes, (self.blocks["가"],))
        hangul.move_composition_rule(hangul.composition_rules[1], 0)
        self.assertEqual([r.placements for r in hangul.composition_rules], [(ABOVE, BELOW), (LEFT, RIGHT)])
        self.assertEqual(self.spell(hangul, "ka").graphemes, (tall,))

    def test_a_block_without_its_own_code_point_gets_an_automatic_one(self):
        # Since #200 every Grapheme has a code point: taking one off gives it an automatic Private Use one,
        # so the block is still used, and its Glyph or the Script's font draws it.
        hangul = self.hangul()
        self.script.set_code_point(self.blocks["가"], None)
        self.assertTrue(self.blocks["가"].is_private_use)
        spelling = self.spell(hangul, "kana")
        self.assertTrue(spelling.is_complete)
        self.assertEqual(spelling.graphemes, (self.blocks["가"], self.blocks["나"]))
        self.assertEqual(spelling.missing_blocks, ())

    def test_composed_blocks_are_drawn_from_their_components_glyphs(self):
        # With every jamo drawn, a block is drawn from its Components (#132), and the spelling views draw it (#133).
        from glyphs import Contour, Outline, Point
        from script_text import DrawnGlyph, ScriptWriter
        hangul = self.hangul()
        square = Outline((Contour((Point(100, 0), Point(400, 0), Point(400, 300), Point(100, 300))),))
        for jamo in self.jamo.values():
            self.project.glyphs.set_outline(jamo, square)
        block = self.blocks["가"]
        self.assertTrue(block.has_glyph)
        self.assertTrue(self.project.glyphs.get(block).is_composed)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        written = ScriptWriter(self.project.glyphs).write(self.spell(hangul, "kana").text(), self.script)
        self.assertEqual(len(written.runs), 2)
        self.assertTrue(all(isinstance(run, DrawnGlyph) for run in written.runs))
        self.assertEqual(written.runs[0].outline, self.project.glyphs.outline(block))  # pyright: ignore[reportAttributeAccessIssue]  It's a DrawnGlyph.

    def test_roles_dont_matter(self):
        hangul = self.hangul()
        self.script.change_component(self.blocks["가"], 0, role=1)  # pyright: ignore[reportArgumentType]  A Semantic Component, as a number.
        self.assertEqual(self.spell(hangul, "ka").text(), "가")

    def test_a_syllable_written_with_one_grapheme_is_left_alone(self):
        # A syllable rule can write a whole block itself, which isn't composed again.
        hangul = self.hangul()
        hangul.add_rule("mi", [self.script.add_grapheme("미")], unit=SpellingUnit.SYLLABLE)
        self.assertEqual(self.spell(hangul, "mika").text(), "미가")

    def test_a_form_without_syllables_is_one_block(self):
        # With no Syllable Structures the Form can't be split, so all of it is composed into one block.
        self.language.phonotactics.remove_syllable_structure(self.language.phonotactics.syllable_structures[0])
        hangul = self.hangul()
        self.assertEqual(self.spell(hangul, "kan").text(), "간")
        self.assertEqual(self.spell(hangul, "kana").text(), "?")

    def test_entry_level_rules_still_win(self):
        hangul = self.hangul()
        entry = self.language.lexicon.add("kana", ["word"])
        hangul.add_entry_rule(entry, [self.blocks["안"]])
        self.assertEqual(hangul.spell(entry).text(), "안")
        self.assertEqual(hangul.spell(entry.form).text(), "가나")

    def test_read_blocks_back(self):
        # #103's reader splits each block into its jamo and reads them as one syllable, so spelling and reading round-trip.
        hangul = self.hangul()
        forms = ("kan", "kana", "kon", "ako", "anko", "nunima", "kanko")
        for form in forms:
            written = self.spell(hangul, form).text()
            reading = hangul.read(written)
            self.assertTrue(reading.is_read, written)
            self.assertEqual(str(reading.words[0].best.form), form, written)  # pyright: ignore[reportOptionalMemberAccess]  It's read.
            self.assertTrue(all(piece.rule is not None for piece in reading.words[0].best.pieces))  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        # Through the Language, the Entries come first and are marked.
        reading = self.language.read_spelling(hangul, "가나 곤")
        self.assertEqual([[str(e.form) for e in w.best.entries] for w in reading.words], [["kana"], ["kon"]])  # pyright: ignore[reportOptionalMemberAccess]  It's read.
        # Jamo written apart aren't how this Orthography writes /kan/, so they don't read back.
        self.assertFalse(hangul.read("ㄱㅏㄴ").is_read)
        # A block whose layout has no rule isn't split.
        hangul.remove_composition_rule(next(r for r in hangul.composition_rules if r.placements == (ABOVE, BELOW)))
        self.assertFalse(hangul.read("고").is_read)
        self.assertTrue(hangul.read("가").is_read)

    def test_read_back_needs_the_block_to_spell_back(self):
        # A block is only read as what spelling writes as that block: with ㅇ + ㅏ as /a/, 아 isn't /ʔa/ or anything else,
        # and the jamo of one block never read across a syllable break.
        hangul = self.hangul()
        self.assertEqual([str(f) for f in hangul.read("아").words[0].forms], ["a"])
        self.assertEqual([str(f) for f in hangul.read("가나").words[0].forms], ["kana"])

    def test_rule_checks(self):
        hangul = self.hangul(layouts=[])
        with self.assertRaises(ValueError):
            hangul.add_composition_rule([LEFT])
        with self.assertRaises(ValueError):
            hangul.add_composition_rule([LEFT, 42])
        rule = hangul.add_composition_rule([0, 1])
        self.assertEqual(rule.placements, (LEFT, RIGHT))
        self.assertEqual(rule.notation, "Left + Right")
        with self.assertRaises(ValueError):
            hangul.add_composition_rule([LEFT, RIGHT])
        other = hangul.add_composition_rule([ABOVE, BELOW])
        with self.assertRaises(ValueError):
            hangul.set_composition_rule(other, [LEFT, RIGHT])
        self.assertEqual(other.placements, (ABOVE, BELOW))
        # Setting a rule to its own layout is fine.
        hangul.set_composition_rule(other, [ABOVE, BELOW])
        hangul.set_composition_rule(other, [ABOVE, BELOW, BELOW])
        self.assertEqual(other.notation, "Above + Below + Below")
        self.assertIs(hangul.get_composition_rule(other.id), other)
        stranger = CompositionRule(999, (LEFT, RIGHT))
        for change in (lambda: hangul.set_composition_rule(stranger, [LEFT, BELOW]), lambda: hangul.remove_composition_rule(stranger),
                       lambda: hangul.move_composition_rule(stranger, 0)):
            with self.assertRaises(KeyError):
                change()

    def test_add_the_scripts_layouts(self):
        self.assertEqual(layouts_in(self.script), [(LEFT, RIGHT), (LEFT, RIGHT, BELOW), (ABOVE, BELOW), (ABOVE, BELOW, BELOW)])
        hangul = self.hangul(layouts=[(ABOVE, BELOW)])
        added = hangul.add_script_layouts()
        self.assertEqual([r.placements for r in added], [(LEFT, RIGHT), (LEFT, RIGHT, BELOW), (ABOVE, BELOW, BELOW)])
        self.assertEqual(hangul.add_script_layouts(), [])
        self.assertEqual(self.spell(hangul, "anko").text(), "안고")

    def test_round_trip(self):
        hangul = self.hangul()
        plain = self.language.orthographies.add("Jamo", self.script, WritingSystemType.FEATURAL)
        for phoneme, jamo in JAMO.items():
            plain.add_rule(phoneme, [self.jamo[jamo]])
        forms = ["kan", "sakan", "anko", "nunima"]
        for form in forms:
            self.language.lexicon.add(form, [form])
        before = [(o.spell(entry).text(), o.spell(entry).missing) for o in (hangul, plain) for entry in self.language.lexicon]
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        language = loaded.languages[0]
        after = [(o.spell(entry).text(), o.spell(entry).missing) for o in language.orthographies for entry in language.lexicon]
        self.assertEqual(after, before)
        # Loaded rules can still be edited, and their IDs aren't handed out again.
        orthography = language.orthographies.get(hangul.id)
        assert orthography is not None
        with self.assertRaises(ValueError):
            orthography.add_composition_rule([LEFT, RIGHT])
        new = orthography.add_composition_rule([LEFT, BELOW])
        self.assertNotIn(new.id, [r.id for r in hangul.composition_rules])

    def test_edits_save_as_patches(self):
        hangul = self.hangul()
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        hangul.set_composition_rule(hangul.composition_rules[0], [LEFT, BELOW])
        hangul.move_composition_rule(hangul.composition_rules[3], 0)
        hangul.remove_composition_rule(hangul.composition_rules[2])
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        self.assertEqual(snapshot(Project.load(self.file)), snapshot(self.project))

    def test_file_without_composition_rules_loads(self):
        # Files from before Composition Rules don't have the chunk, so nothing is composed.
        hangul = self.hangul()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records.pop(ChunkType.COMPOSITION_RULES, None)
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0]
        orthography = loaded.orthographies.get(hangul.id)
        assert orthography is not None
        self.assertEqual(orthography.composition_rules, [])
        self.assertEqual(orthography.spell(loaded.lexicon.add("kan", ["x"])).text(), "ㄱㅏㄴ")

    def corrupt(self, change):
        hangul = self.hangul()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, hangul.composition_rules)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_unknown_placement_is_corrupt(self):
        def change(contents, rules):
            contents._records[ChunkType.COMPOSITION_RULES][rules[0].id].placements[1] = 42
        self.corrupt(change)

    def test_too_few_placements_is_corrupt(self):
        def change(contents, rules):
            del contents._records[ChunkType.COMPOSITION_RULES][rules[0].id].placements[1]
        self.corrupt(change)

    def test_two_rules_with_one_layout_is_corrupt(self):
        def change(contents, rules):
            record = contents._records[ChunkType.COMPOSITION_RULES][rules[1].id]
            del record.placements[:]
            record.placements.extend([LEFT, RIGHT])
        self.corrupt(change)

    def test_rule_of_a_missing_orthography_is_corrupt(self):
        def change(contents, rules):
            contents._records[ChunkType.COMPOSITION_RULES][rules[0].id].orthography_id = 99999
        self.corrupt(change)

if __name__ == "__main__":
    unittest.main()
