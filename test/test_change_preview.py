# test/test_change_preview.py

import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent import PreviewRow, Trace
from lexicon import Entry, Form
from sound_change import NotationError
from wordweaver_project import LanguageKind, Project

class PreviewTestCase(unittest.TestCase):
    def setUp(self):
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "s", "m", "a", "e", "i", "u"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.entries = [self.word(form, f"word {i}") for i, form in enumerate(["lupu", "vita", "amiku", "kuppa", "bukka", "mesa"])]

    def word(self, form: str, gloss: str) -> Entry:
        return self.proto.lexicon.add(Form.parse(form, self.proto.inventory.symbols), [gloss])

    def rows(self, rows: list[PreviewRow]) -> list[tuple[str, str, str]]:
        return [(row.entry.glosses[0], str(row.before), str(row.after)) for row in rows]

    def daughter_forms(self) -> dict[str, str]:
        # Each daughter Entry's Form, by its Gloss.
        return {entry.glosses[0]: str(entry.form) for entry in self.daughter.lexicon}

    def snapshot(self) -> tuple:
        # Everything a preview or trace might touch by mistake.
        return ([(c.id, c.notation, c.enabled) for c in self.descents.changes(self.link)],
                [(e.id, str(e.form)) for e in self.daughter.lexicon], [(e.id, str(e.form)) for e in self.proto.lexicon])

class TestPreview(PreviewTestCase):
    def test_a_new_change_lists_every_entry_it_changes(self):
        self.descents.add_sound_change(self.link, "u > o")
        rows = self.descents.preview_notation(self.link, "p > b / V_V")
        # Forms are what the whole link makes, so lupu is already lopo before the new Change.
        self.assertEqual(self.rows(rows), [("word 0", "lopo", "lobo")])
        self.assertIs(rows[0].entry, self.entries[0])

    def test_preview_saves_nothing(self):
        change = self.descents.add_sound_change(self.link, "t > d / V_V")
        self.project.recalculate(self.daughter)
        before = self.snapshot()
        self.descents.preview_notation(self.link, "k > g / V_V")
        self.descents.preview_notation(self.link, "k > g / V_V", index=0)
        self.descents.preview_change(change)
        self.descents.preview_change(change, "t > s")
        self.descents.trace(self.link, self.entries[1])
        self.assertEqual(self.snapshot(), before)

    def test_preview_matches_what_recalculation_then_does(self):
        self.descents.add_sound_change(self.link, "u > o")
        self.project.recalculate(self.daughter)
        for notation in ["p > b / V_V", "t > d / V_V", "k > g / V_V", "pp > p"]:
            with self.subTest(notation=notation):
                old = self.daughter_forms()
                rows = self.descents.preview_notation(self.link, notation)
                self.descents.add_sound_change(self.link, notation)
                self.project.recalculate(self.daughter)
                new = self.daughter_forms()
                # The before Forms are the daughter's, and the after Forms are what Recalculation gives it.
                expected = [(gloss, old[gloss], new[gloss]) for gloss in new if old[gloss] != new[gloss]]
                self.assertEqual(self.rows(rows), expected)
        self.assertEqual(list(self.daughter_forms().values()), ["lobo", "vida", "amigo", "kopa", "bokka", "mesa"])

    def test_a_new_change_at_an_index_feeds_and_bleeds(self):
        self.descents.add_sound_change(self.link, "p > b / V_V")
        # On the end, degemination comes too late for voicing.
        self.assertEqual(self.rows(self.descents.preview_notation(self.link, "pp > p")), [("word 3", "kuppa", "kupa")])
        # First, it feeds voicing, the same as adding it there.
        rows = self.descents.preview_notation(self.link, "pp > p", index=0)
        self.assertEqual(self.rows(rows), [("word 3", "kuppa", "kuba")])
        self.descents.add_sound_change(self.link, "pp > p", index=0)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter_forms()["word 3"], "kuba")

    def test_an_existing_change_shows_the_link_without_it_and_with_it(self):
        first = self.descents.add_sound_change(self.link, "u > o")
        self.descents.add_sound_change(self.link, "o > u / _#")
        # Every final u turned o comes back, so only the inner u's count.
        self.assertEqual(self.rows(self.descents.preview_change(first)),
                         [("word 0", "lupu", "lopu"), ("word 3", "kuppa", "koppa"), ("word 4", "bukka", "bokka")])

    def test_a_turned_off_change_is_previewed_as_if_it_were_on(self):
        change = self.descents.add_sound_change(self.link, "s > z / V_V")
        change.enabled = False
        self.assertEqual(self.rows(self.descents.preview_change(change)), [("word 5", "mesa", "meza")])
        self.assertFalse(change.enabled)

    def test_an_edit_is_previewed_in_place(self):
        self.descents.add_sound_change(self.link, "a > e")
        change = self.descents.add_sound_change(self.link, "t > d")
        self.descents.add_sound_change(self.link, "e > i / _#")
        rows = self.descents.preview_change(change, "t > s / _e")
        # It runs after a > e and before e > i, and leaves the Change as it was.
        self.assertEqual(self.rows(rows), [("word 1", "viti", "visi")])
        self.assertEqual(change.notation, "t > d")
        self.descents.set_notation(change, "t > s / _e")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter_forms()["word 1"], "visi")

    def test_a_change_that_does_nothing_lists_nothing(self):
        self.assertEqual(self.descents.preview_notation(self.link, "m > n / _#"), [])

    def test_bad_previews_are_refused(self):
        with self.assertRaisesRegex(NotationError, "after the >"):
            self.descents.preview_notation(self.link, "t >")
        change = self.descents.add_sound_change(self.link, "t > d")
        with self.assertRaises(NotationError):
            self.descents.preview_change(change, "t > d / V")
        other = Project("Other")
        a = other.add_language("A")
        b = other.add_daughter(a, "B")
        with self.assertRaises(ValueError):
            self.descents.preview_notation(other.descents.links_into(b)[0], "t > d")
        with self.assertRaises(ValueError):
            self.descents.preview_change(other.descents.add_sound_change(other.descents.links_into(b)[0], "a > e"))

    def test_a_change_whose_class_is_gone_previews_nothing(self):
        front = self.proto.add_class("High front", "Hf")
        front.add("i")
        change = self.descents.add_sound_change(self.link, "t > s / Hf_")
        self.assertEqual(self.rows(self.descents.preview_change(change)), [("word 1", "vita", "visa")])
        self.proto.remove_class(front)
        self.assertEqual(self.descents.preview_change(change), [])

class TestTrace(PreviewTestCase):
    def test_trace_shows_the_form_after_each_enabled_change(self):
        a = self.descents.add_sound_change(self.link, "u > o")
        off = self.descents.add_sound_change(self.link, "o > a")
        off.enabled = False
        b = self.descents.add_sound_change(self.link, "pp > p")
        c = self.descents.add_sound_change(self.link, "p > b / V_V")
        trace = self.descents.trace(self.link, self.entries[3])
        self.assertIsInstance(trace, Trace)
        self.assertIs(trace.entry, self.entries[3])
        self.assertEqual(str(trace.start), "kuppa")
        self.assertEqual([(step.change, str(step.before), str(step.after)) for step in trace.steps],
                         [(a, "kuppa", "koppa"), (b, "koppa", "kopa"), (c, "kopa", "koba")])
        self.assertTrue(all(step.changed for step in trace.steps))
        self.assertEqual(str(trace.end), "koba")

    def test_the_last_step_matches_the_daughter(self):
        for notation in ["u > o", "pp > p", "kk > k", "p > b / V_V", "t > d / V_V", "k > g / V_V", "a > ∅ / _#"]:
            self.descents.add_sound_change(self.link, notation)
        self.project.recalculate(self.daughter)
        for entry in self.daughter.lexicon:
            [etymon] = entry.etymons
            earlier = self.proto.lexicon.get(etymon.earlier_entry_id)
            assert earlier is not None
            with self.subTest(form=str(earlier.form)):
                trace = self.descents.trace(self.link, earlier)
                self.assertEqual(trace.end, entry.form)
                self.assertEqual(trace.end, self.descents.evolve(self.link, earlier).form)

    def test_steps_that_do_nothing_are_kept(self):
        self.descents.add_sound_change(self.link, "k > g")
        trace = self.descents.trace(self.link, self.entries[1])
        self.assertEqual([step.changed for step in trace.steps], [False])
        self.assertEqual(str(trace.end), "vita")

    def test_no_changes_means_no_steps(self):
        trace = self.descents.trace(self.link, self.entries[0])
        self.assertEqual(trace.steps, ())
        self.assertEqual(trace.end, self.entries[0].form)

    def test_trace_can_start_from_another_form(self):
        self.descents.add_sound_change(self.link, "t > d / V_V")
        trace = self.descents.trace(self.link, self.entries[1], Form(["v", "i", "t", "a", "s"]))
        self.assertEqual(str(trace.end), "vidas")

if __name__ == "__main__":
    unittest.main()
