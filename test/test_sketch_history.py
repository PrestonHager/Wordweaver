# test/test_sketch_history.py

import unittest
from os import path

# Add the parent directory to the path so we can import the module we want to test
import sys
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import WordOrder
from grammar_sketch import SECTIONS, section
from semantic_change import SemanticKind
from sketch_history import HISTORY, kind_label
from word_order_shift import add_word_order_shift
from wordweaver_project import Project

from test.test_dictionary_export import page_texts, positions  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.

def flat(text: str) -> str:
    # The text with every run of spaces and line breaks made one space, since table cells wrap onto several lines.
    return " ".join(text.split())

class TestSketchHistory(unittest.TestCase):
    def setUp(self):
        # A small family: Old Test > Proto-Test > Testish, and Otherish on its own, which Testish borrows from.
        self.project = Project("Test Project")
        self.descents = self.project.descents
        self.old = self.project.add_language("Old Test")
        self.old.inventory.set_symbols(["p", "t", "k", "a", "i", "f", "s"])
        self.proto = self.project.add_daughter(self.old, "Proto-Test")
        self.language = self.project.add_daughter(self.proto, "Testish")
        self.link = self.descents.links_into(self.language)[0]
        self.other = self.project.add_language("Otherish")
        self.other.inventory.set_symbols(["p", "t", "k", "a", "i"])
        self.settings = self.language.grammar_sketch

    def body(self, language=None) -> str:
        # Every page after the title page, as one text with its spacing evened out.
        pdf = self.project.export_grammar_sketch_pdf(language or self.language)
        return flat("\n".join(page_texts(pdf)[1:]))

    def add_changes(self):
        # One Change of each kind, in this order, with a Stage after the second and one turned off.
        self.descents.add_sound_change(self.link, "p > f / a_a", "Lenition", "a sound softens between vowels")
        self.descents.add_semantic_change(self.link, SemanticKind.BROADENING, ["animal"])
        off = self.descents.add_sound_change(self.link, "t > s", "Assibilation", "never happened")
        off.enabled = False
        self.descents.add_leveling(self.link)
        add_word_order_shift(self.descents, self.link, WordOrder.SOV, WordOrder.SVO, name="Verb fronting", description="the verb moves to the middle")
        # After the semantic change and the one turned off, before Leveling.
        self.descents.add_stage(self.link, "Middle Test", 3)

    def test_sections_are_registered(self):
        self.assertEqual(section("descent").part, HISTORY)
        self.assertEqual(section("borrowings").part, HISTORY)
        orders = [s.order for s in SECTIONS if s.part == HISTORY]
        self.assertTrue(all(400 <= order <= 499 for order in orders), orders)
        # History comes after the sound system.
        self.assertLess(section("phonotactics").order, section("descent").order)

    def test_parents_and_changes_in_order(self):
        self.add_changes()
        body = self.body()
        self.assertNotIn(-1, positions(body, [
            "Phonotactics", "History", "Descent",
            "Testish descends from Proto-Test. Further back, it comes from Old Test.",
            "From Proto-Test", "Change Kind Description",
            "1. p > f / a_a Sound Lenition: a sound softens between vowels",
            "2. Definition 1 → 'animal' Semantic Broadening: a word's meaning gets wider",
            "Intermediate Stage: Middle Test",
            "3. level Grammatical Leveling:",
            "4. SOV > SVO Syntactic Verb fronting: the verb moves to the middle",
            "Borrowings"]), body)

    def test_turned_off_changes_are_left_out(self):
        self.add_changes()
        body = self.body()
        self.assertNotIn("t > s", body)
        self.assertNotIn("Assibilation", body)
        self.assertNotIn("5.", body)

    def test_stages_at_either_end(self):
        self.descents.add_sound_change(self.link, "p > f", "Spirantization")
        self.descents.add_stage(self.link, "Early Test", 0)
        self.descents.add_stage(self.link, "Late Test")
        body = self.body()
        self.assertNotIn(-1, positions(body, ["From Proto-Test", "Intermediate Stage: Early Test", "1. p > f Sound Spirantization",
                                              "Intermediate Stage: Late Test", "Borrowings"]), body)

    def test_link_without_changes(self):
        self.descents.add_stage(self.link, "Middle Test")
        body = self.body()
        self.assertNotIn(-1, positions(body, ["From Proto-Test", "There are no Changes on this link, so Testish keeps Proto-Test's words as they are.",
                                              "Intermediate Stage: Middle Test"]), body)
        self.assertNotIn("Change Kind Description", body)

    def test_every_parent(self):
        self.descents.link(self.other, self.language)
        second = self.descents.links_into(self.language)[1]
        self.descents.add_sound_change(self.link, "p > f", "Spirantization")
        self.descents.add_sound_change(second, "k > t", "Fronting")
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Testish descends from Proto-Test and Otherish.", "From Proto-Test", "1. p > f Sound Spirantization",
                                              "From Otherish", "1. k > t Sound Fronting"]), body)

    def test_no_parents(self):
        body = self.body(self.other)
        self.assertIn("Otherish has no parents, so it has no recorded history.", body)
        self.assertNotIn("From ", body)

    def test_borrowings(self):
        self.assertIn("Testish has no Loanwords or Calques yet.", self.body())
        dog = self.other.lexicon.add("kata", ["dog"])
        cat = self.other.lexicon.add("pi", ["cat"])
        self.project.borrow(dog, self.language)
        self.project.borrow(cat, self.language, "pi", follows_source=True)
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Borrowings", "Word Meaning Kind From Source word", "/kata/ dog Loanword Otherish /kata/ ‘dog’",
                                              "/pi/ cat Loanword, follows its source Otherish /pi/ ‘cat’"]), body)

    def test_borrowing_whose_source_was_removed(self):
        dog = self.other.lexicon.add("kata", ["dog"])
        self.project.borrow(dog, self.language)
        self.other.lexicon.remove(dog)
        self.assertIn("/kata/ dog Loanword an Entry that's been removed", self.body())

    def test_inherited_entries_are_not_borrowings(self):
        self.proto.lexicon.add("taka", ["stone"])
        self.descents.recalculate(self.language)
        self.assertTrue(list(self.language.lexicon))
        self.assertIn("Testish has no Loanwords or Calques yet.", self.body())

    def test_sections_turn_off_and_take_notes(self):
        self.add_changes()
        self.settings.set_notes("descent", "Testish split off early.")
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Descent", "Testish split off early.", "Testish descends from Proto-Test."]), body)
        self.settings.set_included("descent", False)
        self.settings.set_included("borrowings", False)
        body = self.body()
        self.assertNotIn("History", body)
        self.assertNotIn("Lenition", body)
        self.assertNotIn("Testish split off early.", body)

    def test_kind_labels(self):
        self.add_changes()
        self.assertEqual([kind_label(c) for c in self.descents.changes(self.link)], ["Sound", "Semantic", "Sound", "Grammatical", "Syntactic"])

if __name__ == '__main__':
    unittest.main()
