# test/test_logography_seed.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from glyphs import Contour, Outline, Point, PointKind
from lexicon import Form
from logography_seed import logogram_name, next_undrawn, seed_candidates, seed_logography, undrawn_logograms, unseed
from orthography import WritingSystemType
from wordweaver_project import Project

def square() -> Outline:
    on = PointKind.ON_CURVE
    return Outline((Contour((Point(0, 0, on), Point(0, 500, on), Point(500, 500, on), Point(500, 0, on))),))

class TestLogographySeed(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        for symbol in "solakp":
            self.language.inventory.add(symbol)
        self.sun = self.lexicon.add(Form(["s", "o", "l"]), ["sun", "day"])
        self.water = self.lexicon.add(Form(["a", "k", "a"]), ["water"])
        self.fire = self.lexicon.add(Form(["p", "a"]), ["fire"])
        # One seeded from a concept list, with no Form yet.
        self.stone = self.lexicon.add(Form([]), ["stone"])
        self.glyphs = self.project.scripts.add("Glyphs")
        self.logography = self.language.orthographies.add("Glyphs", self.glyphs, WritingSystemType.LOGOGRAPHY)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_seed_adds_a_grapheme_and_rule_per_unspelled_entry(self):
        # The sun already has a logogram, so only the water and the fire are seeded, and the stone has no Form yet.
        mark = self.glyphs.add_grapheme("U+E100", "sun mark")
        self.logography.add_entry_rule(self.sun, [mark])
        self.assertEqual(seed_candidates(self.language, self.logography), [self.water, self.fire])
        seeded = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        self.assertEqual([s.entry for s in seeded], [self.water, self.fire])
        for logogram in seeded:
            grapheme = logogram.grapheme
            self.assertIs(self.glyphs.get_grapheme(grapheme.id), grapheme)
            self.assertTrue(grapheme.is_private_use)
            self.assertEqual(grapheme.name, logogram.entry.glosses[0])
            rule = self.logography.entry_rule_for(logogram.entry)
            assert rule is not None
            self.assertEqual((rule.id, rule.grapheme_ids), (logogram.rule_id, (grapheme.id,)))
        self.assertEqual(len({s.grapheme.code_point for s in seeded}), 2)
        self.assertEqual(seed_candidates(self.language, self.logography), [])

    def test_seeding_twice_adds_no_duplicates(self):
        first = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        self.assertEqual(len(first), 3)
        count = len(self.glyphs)
        # Even when handed the same Entries again.
        self.assertEqual(seed_logography(self.logography, [self.sun, self.water, self.stone]), [])
        self.assertEqual(len(self.glyphs), count)
        self.assertEqual(len(self.logography.entry_rules), 3)

    def test_filters(self):
        tags = self.lexicon.tags
        assert tags is not None
        nature = tags.add("nature")
        self.lexicon.tag(self.sun, nature)
        self.lexicon.tag(self.stone, nature)
        noun = self.language.grammar.add_part_of_speech("noun")
        self.language.grammar.set_part_of_speech(self.water, noun)
        self.language.grammar.set_part_of_speech(self.fire, noun)
        self.assertEqual(seed_candidates(self.language, self.logography, tag=nature), [self.sun])
        self.assertEqual(seed_candidates(self.language, self.logography, part_of_speech_id=noun.id), [self.water, self.fire])
        self.assertEqual(seed_candidates(self.language, self.logography, nature, noun.id), [])
        seed_logography(self.logography, seed_candidates(self.language, self.logography, part_of_speech_id=noun.id))
        self.assertIsNone(self.logography.entry_rule_for(self.sun))
        self.assertEqual(seed_candidates(self.language, self.logography), [self.sun])

    def test_names_are_the_first_gloss(self):
        self.assertEqual(logogram_name(self.sun), "sun")
        self.assertEqual(seed_logography(self.logography, [self.sun])[0].grapheme.name, "sun")

    def test_seeded_entries_spell_and_read_back(self):
        seed_logography(self.logography, seed_candidates(self.language, self.logography))
        for entry in (self.sun, self.water, self.fire):
            spelling = self.logography.spell(entry)
            rule = self.logography.entry_rule_for(entry)
            assert rule is not None
            self.assertEqual([g.id for g in spelling.graphemes], list(rule.grapheme_ids))
            self.assertTrue(spelling.is_complete)
            word = self.logography.read(spelling.text(), self.lexicon).words[0]
            assert word.best is not None
            self.assertEqual(word.best.entries, (entry,))

    def test_round_trip(self):
        seeded = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        self.project.glyphs.set_outline(seeded[0].grapheme, square())
        self.project.save(self.file)
        loaded = Project.load(self.file)
        language = loaded.languages[0]
        orthography = language.orthographies.primary
        assert orthography is not None
        for logogram in seeded:
            entry = language.lexicon.get(logogram.entry.id)
            assert entry is not None
            grapheme = orthography.script.get_grapheme(logogram.grapheme.id)
            assert grapheme is not None
            self.assertEqual((grapheme.name, grapheme.code_point), (logogram.grapheme.name, logogram.grapheme.code_point))
            self.assertEqual(orthography.spell(entry).graphemes, (grapheme,))
        # The undrawn ones are still listed in order after loading.
        self.assertEqual([u.entry.id for u in undrawn_logograms(language, orthography)], [self.water.id, self.fire.id])

    def test_next_undrawn_order(self):
        seeded = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        sun, water, fire = (s.grapheme for s in seeded)
        self.assertEqual([u.grapheme for u in undrawn_logograms(self.language, self.logography)], [sun, water, fire])
        self.assertEqual(next_undrawn(self.language, self.logography).grapheme, sun)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(next_undrawn(self.language, self.logography, sun).grapheme, water)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Drawing one takes it off the list, and the order goes round to the start.
        self.project.glyphs.set_outline(water, square())
        self.assertEqual(next_undrawn(self.language, self.logography, sun).grapheme, fire)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(next_undrawn(self.language, self.logography, fire).grapheme, sun)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Saving one without drawing it still moves on, and the last one has no next.
        self.project.glyphs.set_outline(sun, square())
        self.assertIsNone(next_undrawn(self.language, self.logography, fire))
        self.project.glyphs.set_outline(fire, square())
        self.assertIsNone(next_undrawn(self.language, self.logography))
        # Logograms in a Unicode script, or written with more than one Grapheme, aren't listed.
        latin = self.project.scripts.add_from_preset("Latin")
        roman = self.language.orthographies.add("Roman", latin, WritingSystemType.LOGOGRAPHY)
        roman.add_entry_rule(self.sun, roman.parse_graphemes("s"))
        self.assertEqual(undrawn_logograms(self.language, roman), [])
        self.logography.set_entry_rule(self.logography.entry_rule_for(self.fire), [fire, sun])  # pyright: ignore[reportArgumentType]  It's there.
        self.project.glyphs.remove(fire)
        self.assertEqual(undrawn_logograms(self.language, self.logography), [])

    def test_unseed_removes_only_what_nothing_uses(self):
        seeded = seed_logography(self.logography, seed_candidates(self.language, self.logography))
        sun, water, fire = seeded
        # The sun has been drawn, the water is a Component of another Grapheme, and the fire is untouched.
        self.project.glyphs.set_outline(sun.grapheme, square())
        river = self.glyphs.add_grapheme(None, "river")
        self.glyphs.add_component(river, water.grapheme)
        removed = unseed(self.project, self.logography, seeded)
        self.assertEqual(removed, [fire])
        self.assertIsNone(self.glyphs.get_grapheme(fire.grapheme.id))
        self.assertIsNone(self.logography.entry_rule_for(self.fire))
        self.assertIsNotNone(self.logography.entry_rule_for(self.sun))
        self.assertIsNotNone(self.logography.entry_rule_for(self.water))
        # The fire can be seeded again, with a new code point.
        again = seed_logography(self.logography, [self.fire])[0]
        self.assertNotEqual(again.grapheme.code_point, fire.grapheme.code_point)

    def test_unseed_keeps_graphemes_other_rules_write(self):
        seeded = seed_logography(self.logography, [self.sun, self.water])
        sun, water = seeded
        other = self.language.orthographies.add("Other", self.glyphs)
        other.add_rule(["s"], [sun.grapheme])
        # A rule that was changed by hand since isn't the seed's any more.
        self.logography.set_entry_rule(self.logography.entry_rule_for(self.water), [water.grapheme, sun.grapheme])  # pyright: ignore[reportArgumentType]  It's there.
        self.assertEqual(unseed(self.project, self.logography, seeded), [])
        self.assertEqual(len(self.logography.entry_rules), 2)

if __name__ == "__main__":
    unittest.main()
