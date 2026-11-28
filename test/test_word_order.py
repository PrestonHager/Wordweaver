# test/test_word_order.py

import os
import unittest
import tempfile

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from PyQt6.QtWidgets import QApplication

from grammar import MorphologicalType, WordOrder
from main import App
from theme import theme
from wordweaver_project import Project
from wwformat import ChunkType, FileContents

app = QApplication.instance() or QApplication([])

class TestWordOrderAndMorphologicalType(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.grammar = self.language.grammar

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_new_languages_are_sov_and_agglutinative(self):
        self.assertEqual(self.grammar.word_order, WordOrder.SOV)
        self.assertEqual(self.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)

    def test_both_round_trip(self):
        for order in WordOrder:
            for kind in MorphologicalType:
                with self.subTest(order=order, kind=kind):
                    self.grammar.word_order = order
                    self.grammar.morphological_type = kind
                    self.project.save(self.file)
                    loaded = Project.load(self.file).languages[0]
                    self.assertEqual(loaded.grammar.word_order, order)
                    self.assertEqual(loaded.grammar.morphological_type, kind)
        # A change to either one alone is a change to save.
        self.grammar.word_order = WordOrder.VSO
        self.assertTrue(self.project.is_dirty)

    def test_each_language_has_its_own(self):
        other = self.project.add_language("Other")
        self.grammar.word_order = WordOrder.OSV
        self.grammar.morphological_type = MorphologicalType.ISOLATING
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual(loaded.languages[0].grammar.word_order, WordOrder.OSV)
        self.assertEqual(loaded.languages[1].grammar.word_order, WordOrder.SOV)
        self.assertEqual(loaded.languages[1].grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)
        self.assertEqual(other.grammar.word_order, WordOrder.SOV)

    def test_unknown_values_fall_back_to_the_defaults(self):
        self.grammar.word_order = WordOrder.FREE
        self.grammar.morphological_type = MorphologicalType.FUSIONAL
        self.project.save(self.file)
        # Put values from some newer version into the file by hand.
        contents = FileContents.read(self.file)
        record = contents._records[ChunkType.LANGUAGES][self.language.id]
        record.word_order = 99  # pyright: ignore[reportAttributeAccessIssue]  On purpose, it's not a real value.
        record.morphological_type = 99  # pyright: ignore[reportAttributeAccessIssue]  Same here.
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0]
        self.assertEqual(loaded.grammar.word_order, WordOrder.SOV)
        self.assertEqual(loaded.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)

    def test_grammar_page_sets_both(self):
        theme.mode = "light"
        theme.apply(app)
        window = App(self.project)
        window.nav_buttons["grammar"].click()
        card = window.grammar_page.word_order_card
        # First, the boxes show what the Language has.
        self.assertEqual(card.word_order.currentData(), WordOrder.SOV)
        self.assertEqual(card.morphological_type.currentData(), MorphologicalType.AGGLUTINATIVE)
        # Now pick new ones, and the Grammar gets them.
        card.word_order.setCurrentIndex(card.word_order.findData(WordOrder.VOS))
        card.morphological_type.setCurrentIndex(card.morphological_type.findData(MorphologicalType.POLYSYNTHETIC))
        self.assertEqual(self.grammar.word_order, WordOrder.VOS)
        self.assertEqual(self.grammar.morphological_type, MorphologicalType.POLYSYNTHETIC)
        # Finally, showing another Language shows its settings and doesn't change the first.
        other = self.project.add_language("Other")
        window.grammar_page.set_language(other)
        self.assertEqual(card.word_order.currentData(), WordOrder.SOV)
        self.assertEqual(self.grammar.word_order, WordOrder.VOS)
        window.project = None
        window.deleteLater()

if __name__ == "__main__":
    unittest.main()
