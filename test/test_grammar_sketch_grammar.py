# test/test_grammar_sketch_grammar.py

import unittest
from os import path

# Add the parent directory to the path so we can import the module we want to test
import sys
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import MorphologicalType, WordOrder
from grammar_sketch import SECTIONS
from grammar_sketch_grammar import SAMPLE_PARADIGMS
from lexicon import AffixType, MorphemeRole
from wordweaver_project import Project

from test.test_dictionary_export import page_texts, positions  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.

GRAMMAR = ["Grammatical Categories", "Word Order and Morphological Type", "Sample Paradigms"]

def lines_of(text: str) -> list[str]:
    return [" ".join(line.split()) for line in text.splitlines()]

class TestGrammarSections(unittest.TestCase):
    """The Grammar part of the Grammar Sketch, for a small fixed Language: nouns mark number and case, and verbs tense (#270)."""

    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["p", "t", "k", "m", "n", "s", "a", "i", "u", "e"])
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        self.settings = self.language.grammar_sketch
        grammar = self.grammar
        self.noun = grammar.add_part_of_speech("noun")
        self.verb = grammar.add_part_of_speech("verb")
        self.number = grammar.add_category("number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular", "SG")
        self.plural = grammar.add_value(self.number, "plural", "PL")
        self.case = grammar.add_category("case", [self.noun])
        self.nominative = grammar.add_value(self.case, "nominative", "NOM")
        self.accusative = grammar.add_value(self.case, "accusative", "ACC")
        self.tense = grammar.add_category("tense", [self.verb])
        self.present = grammar.add_value(self.tense, "present", "PRS")
        self.past = grammar.add_value(self.tense, "past", "PST")
        nouns = grammar.default_inflection_class(self.noun)
        grammar.add_inflection_rule(nouns, [self.plural], self.affix("i", "PL"))
        grammar.add_inflection_rule(nouns, [self.accusative], self.affix("m", "ACC"))
        verbs = grammar.default_inflection_class(self.verb)
        grammar.add_inflection_rule(verbs, [self.past], self.affix("se", "PST"))
        self.strong = grammar.add_inflection_class(self.verb, "strong")
        grammar.add_root_change_rule(self.strong, [self.past], "a", "u")
        self.dog = self.word("taka", "dog", self.noun)
        self.word("pata", "stone", self.noun)
        self.word("kan", "walk", self.verb)
        self.sing = self.word("pan", "sing", self.verb, self.strong)

    def affix(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return entry

    def word(self, form: str, gloss: str, part_of_speech, inflection_class=None):
        entry = self.lexicon.add(form, [gloss])
        self.grammar.set_part_of_speech(entry, part_of_speech)
        if inflection_class is not None:
            self.grammar.set_inflection_class(entry, inflection_class)
        return entry

    def body(self) -> str:
        # Every page after the title page, as one text with each line's spacing evened out.
        return "\n".join(lines_of("\n".join(page_texts(self.project.export_grammar_sketch_pdf(self.language))[1:])))

    def test_sections_come_after_the_sound_system(self):
        titles = [s.title for s in SECTIONS]
        self.assertEqual(titles[titles.index("Phonotactics") + 1:][:3], GRAMMAR)
        self.assertNotIn(-1, positions(self.body(), ["Sound System", "Phonotactics", "\nGrammar\n"] + [f"{title}\n" for title in GRAMMAR]))

    def test_grammatical_categories(self):
        # A long cell wraps onto a second line, so the spacing is evened out across lines too.
        body = " ".join(self.body().split())
        self.assertNotIn(-1, positions(body, ["Testish has 2 Parts of Speech: noun, verb.", "Category Values Applies to",
                                              "number singular (SG), plural (PL) noun", "case nominative (NOM), accusative (ACC) noun",
                                              "tense present (PRS), past (PST) verb"]), body)

    def test_no_categories(self):
        project = Project("Empty")
        language = project.add_language("Bare")
        body = "\n".join(page_texts(project.export_grammar_sketch_pdf(language))[1:])
        self.assertIn("Bare has no Grammatical Categories yet.", body)
        self.assertIn("Bare has no words that inflect yet.", body)

    def test_word_order_and_morphological_type(self):
        self.grammar.word_order = WordOrder.VSO
        self.grammar.morphological_type = MorphologicalType.FUSIONAL
        body = " ".join(self.body().split())
        self.assertIn("Testish's basic Word Order is VSO: verb, subject, object.", body)
        self.assertIn("Testish is fusional: one Affix can carry several meanings at once.", body)
        self.grammar.word_order = WordOrder.FREE
        self.assertIn("Word Order is free", " ".join(self.body().split()))

    def test_sample_paradigm_cells(self):
        body = self.body()
        # The nouns' sample is the first noun, with number down the side and case, the last Category, across the top.
        self.assertNotIn(-1, positions(body, ["Noun, Default class", "Like /taka/ ‘dog’.", "nominative accusative",
                                              "singular /taka/ /takam/", "plural /takai/ /takaim/"]), body)
        # Then one verb for each Inflection Class, the strong one changing its Root.
        self.assertNotIn(-1, positions(body, ["Verb, Default class", "Like /kan/ ‘walk’.", "present past", "/kan/ /kanse/",
                                              "Verb, strong class", "Like /pan/ ‘sing’.", "present past", "/pan/ /pun/"]), body)
        # The second noun and the Affixes aren't samples.
        self.assertNotIn("pata", body)
        self.assertNotIn("Like /i/", body)

    def test_cells_are_spelled_in_the_primary_orthography(self):
        latin = self.project.scripts.add_from_preset("Latin")
        orthography = self.language.orthographies.add("Romanization", latin)
        for phoneme in ("p", "t", "m", "n", "s", "a", "i", "u", "e"):
            orthography.add_rule(phoneme, orthography.parse_graphemes(phoneme))
        orthography.add_rule("k", orthography.parse_graphemes("c"))
        body = self.body()
        self.assertNotIn(-1, positions(body, ["Like taca /taka/ ‘dog’.", "singular taca /taka/ tacam /takam/"]), body)

    def test_irregular_forms_are_marked(self):
        self.grammar.set_irregular_form(self.dog, [self.plural, self.nominative], "tiki")
        body = self.body()
        self.assertNotIn(-1, positions(body, ["singular /taka/ /takam/", "plural /tiki/* /takaim/", "* An Irregular Form"]), body)
        self.assertEqual(body.count("An Irregular Form"), 1)

    def test_only_the_first_few_samples(self):
        for n in range(SAMPLE_PARADIGMS + 4):
            inflection_class = self.grammar.add_inflection_class(self.noun, f"class{n}")
            self.word("ta" * (n + 2), f"word{n}", self.noun, inflection_class)
        body = self.body()
        # The Default nouns and the first 3 new Classes fit, and the other 5 don't. The verbs still get theirs.
        self.assertIn("Noun, class2 class", body)
        self.assertNotIn("class3", body)
        self.assertNotIn(-1, positions(" ".join(body.split()), ["5 more noun Inflection Classes aren’t shown.", "Verb, Default class",
                                                                "Verb, strong class"]))

    def test_parts_of_speech_without_categories_have_no_sample(self):
        adjective = self.grammar.add_part_of_speech("adjective")
        self.word("sun", "big", adjective)
        self.assertNotIn("Adjective,", self.body())

    def test_turned_off_with_notes(self):
        self.settings.set_notes("paradigms", "Nouns are regular.")
        self.assertNotIn(-1, positions(self.body(), ["\nSample Paradigms\n", "Nouns are regular.", "Noun, Default class"]))
        self.settings.set_included("paradigms", False)
        self.settings.set_included("grammatical_categories", False)
        body = self.body()
        self.assertNotIn("Sample Paradigms", body)
        self.assertNotIn("Nouns are regular.", body)
        self.assertNotIn("/takai/", body)
        self.assertNotIn("singular (SG)", body)
        self.assertIn("Word Order and Morphological Type", body)
        self.settings.set_included("word_order", False)
        # With every section in the part off, the part's heading goes too.
        self.assertNotIn("\nGrammar\n", self.body())

if __name__ == '__main__':
    unittest.main()
