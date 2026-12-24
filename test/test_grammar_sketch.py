# test/test_grammar_sketch.py

import io
import tempfile
import unittest
from os import path

# Add the parent directory to the path so we can import the module we want to test
import sys
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from pypdf import PdfReader

from exports import export_grammar_sketch_pdf
from grammar_sketch import SECTIONS, GrammarSketchSettings, SketchSection, notes_paragraphs, register_section, section
from pdf_document import Paragraph
from phonotactics import ConstraintAtom, ConstraintMode, SyllablePart, SyllablePosition, StressRule
from wordweaver_project import Project
from wwformat import ChunkType, FileContents

from test.test_dictionary_export import fonts, page_texts, positions  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.

SOUND_SYSTEM = ["Phoneme Inventory", "Phoneme Classes", "Allophone Rules", "Suprasegmentals", "Phonotactics"]

def lines_of(text: str) -> list[str]:
    return [" ".join(line.split()) for line in text.splitlines()]

class TestGrammarSketch(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.description = "The language of the river people."
        self.language.inventory.set_symbols(["p", "b", "t", "k", "m", "n", "s", "tʃ", "ʘ", "a", "i", "u", "e"])
        self.vowel = next(c for c in self.language.classes if c.name == "Vowel")
        self.settings = self.language.grammar_sketch

    def tearDown(self):
        self.temp_dir.cleanup()

    def export(self) -> bytes:
        return self.project.export_grammar_sketch_pdf(self.language)

    def body(self) -> str:
        # Every page after the title page, as one text.
        return "\n".join(page_texts(self.export())[1:])

    def test_title_page(self):
        pages = page_texts(self.export())
        self.assertGreaterEqual(len(pages), 2)
        self.assertNotIn(-1, positions(pages[0], ["Testish", "A Grammar Sketch", "The language of the river people."]))
        self.assertNotIn("Phoneme Inventory", pages[0])
        self.assertEqual(PdfReader(io.BytesIO(self.export())).metadata.title, "Testish Grammar Sketch")

    def test_title_page_has_the_descriptors(self):
        self.language.descriptors.add("Era", "Bronze Age")
        self.language.descriptors.add("Speakers")
        title = page_texts(self.export())[0]
        self.assertNotIn(-1, positions(title, ["The language of the river people.", "Era: Bronze Age"]))
        # One without a value is left out.
        self.assertNotIn("Speakers", title)

    def test_sections_in_order(self):
        self.assertEqual([s.title for s in SECTIONS][:5], SOUND_SYSTEM)
        lines = lines_of(self.body())
        # Each section is a heading of its own, under the part's heading.
        self.assertNotIn(-1, positions("\n".join(lines), ["Sound System"] + [f"\n{title}\n" for title in SOUND_SYSTEM]))

    def test_consonant_chart(self):
        lines = lines_of(self.body())
        # Only the places and manners the Language has, in the IPA chart's order, voiceless before voiced.
        self.assertIn("Bilabial Alveolar Velar", lines)
        self.assertIn("Plosive p b t k", lines)
        self.assertIn("Nasal m n", lines)
        self.assertIn("Fricative s", lines)
        self.assertNotIn("Retroflex", self.body())
        self.assertNotIn(-1, positions("\n".join(lines), ["Consonants", "Plosive", "Nasal", "Fricative"]))

    def test_vowel_chart(self):
        lines = lines_of(self.body())
        self.assertNotIn(-1, positions("\n".join(lines), ["Vowels", "Front Central Back", "Close i u", "Close-mid e", "Open a"]))
        self.assertNotIn("Near-open", self.body())

    def test_sounds_off_the_charts(self):
        lines = lines_of(self.body())
        self.assertIn("Other sounds", lines)
        self.assertIn("tʃ voiceless palato-alveolar sibilant-affricate", lines)
        self.assertIn("ʘ voiceless bilabial click", lines)
        self.assertIn("Testish has 13 Phonemes: 9 consonants and 4 vowels.", lines)

    def test_empty_inventory(self):
        self.language.inventory.set_symbols([])
        body = self.body()
        self.assertIn("Testish has no Phonemes yet.", body)
        self.assertNotIn("Consonants", body)

    def test_phoneme_classes(self):
        nasal = next(c for c in self.language.classes if c.name == "Nasal")
        nasal.name = "Nasal stop"
        lines = lines_of(self.body())
        self.assertIn("Class Label Phonemes", lines)
        self.assertIn("Nasal stop N m n", lines)
        self.assertIn("Vowel V a i u e", lines)
        # Classes with no Phonemes, like Trill here, are left out.
        self.assertFalse(any(line.startswith("Trill") for line in lines))

    def test_allophone_rules(self):
        self.assertIn("Testish has no Allophone Rules yet", self.body())
        self.language.add_allophone_rule("t", "ɾ", self.vowel, self.vowel)
        self.language.add_allophone_rule("k", "x")
        lines = lines_of(self.body())
        self.assertNotIn(-1, positions("\n".join(lines), ["Phoneme Allophone Where", "/t/ [ɾ] Vowel _ Vowel", "/k/ [x] everywhere"]))

    def test_suprasegmentals(self):
        body = " ".join(self.body().split())
        self.assertIn("Testish doesn't use Stress.", body)
        self.assertIn("Testish doesn't use Tone.", body)
        self.assertIn("Testish doesn't use Length.", body)
        self.language.suprasegmentals.stress = True
        self.language.suprasegmentals.tones = ["high", "low"]
        self.language.suprasegmentals.length = True
        self.language.phonotactics.stress_rule = StressRule.PENULTIMATE
        body = " ".join(self.body().split())
        self.assertIn("Stress falls on the second to last syllable.", body)
        self.assertIn("Testish has 2 tones: high, low.", body)
        self.assertIn("Phonemes can be long", body)

    def test_phonotactics_with_example_words(self):
        rules = self.language.phonotactics
        rules.add_syllable_structure("CV")
        rules.add_syllable_structure("CVC")
        rules.add_constraint([ConstraintAtom("m", False)], SyllablePart.CODA, SyllablePosition.ANY, False, ConstraintMode.BAN)
        self.language.suprasegmentals.stress = True
        lexicon = self.language.lexicon
        lexicon.add("taka", ["dog"])
        lexicon.add("pat", ["stone"])
        # This one breaks the constraint, so it isn't an example.
        lexicon.add("tam", ["bad"])
        lines = lines_of(self.body())
        joined = "\n".join(lines)
        self.assertNotIn(-1, positions(joined, ["Syllable Structures", "Structure Example", "CV ta", "CVC pat",
                                                "Phonotactic Constraints", "Ban m in coda of any syllable.",
                                                "Example words", "Word Syllables Meaning", "/taka/ ˈta.ka dog", "/pat/ ˈpat stone"]), joined)
        self.assertNotIn("/tam/", joined)

    def test_examples_cover_each_structure_first(self):
        rules = self.language.phonotactics
        rules.add_syllable_structure("CV")
        rules.add_syllable_structure("CVC")
        for n in range(10):
            self.language.lexicon.add("ta" * (n + 1), [f"word{n}"])
        self.language.lexicon.add("pat", ["stone"])
        lines = lines_of(self.body())
        # Only so many examples, but the CVC word gets in ahead of the later CV words.
        self.assertIn("/pat/ pat stone", lines)
        self.assertFalse(any("word9" in line for line in lines))

    def test_possible_words_without_lexicon_examples(self):
        self.language.phonotactics.add_syllable_structure("CV")
        body = " ".join(self.body().split())
        self.assertIn("Possible words", body)
        self.assertIn("words the Phonotactics allow", body)
        self.assertEqual(self.export(), self.export())

    def test_no_syllable_structures(self):
        self.assertIn("Testish has no Syllable Structures yet.", self.body())

    def test_notes_go_under_the_heading(self):
        self.settings.set_notes("allophone_rules", "Stops soften between vowels.\n\nThis is a second paragraph.")
        self.language.add_allophone_rule("t", "ɾ", self.vowel, self.vowel)
        lines = lines_of(self.body())
        self.assertNotIn(-1, positions("\n".join(lines), ["\nAllophone Rules\n", "Stops soften between vowels.", "This is a second paragraph.",
                                                          "/t/ [ɾ]", "Suprasegmentals"]))

    def test_notes_paragraphs(self):
        self.assertEqual([p.text for p in notes_paragraphs("One\nline two\n\n\n  Two  \n\n")], ["One\nline two", "Two"])
        self.assertEqual(notes_paragraphs(""), [])
        self.assertTrue(all(isinstance(p, Paragraph) for p in notes_paragraphs("x")))

    def test_turned_off_sections_are_left_out(self):
        self.settings.set_included("phoneme_classes", False)
        self.settings.set_included("suprasegmentals", False)
        self.settings.set_notes("suprasegmentals", "Hidden notes.")
        body = self.body()
        self.assertNotIn("Phoneme Classes", body)
        self.assertNotIn("Suprasegmentals", body)
        self.assertNotIn("doesn't use Stress", body)
        self.assertNotIn("Hidden notes.", body)
        self.assertNotIn(-1, positions(body, ["Phoneme Inventory", "Allophone Rules", "Phonotactics"]))
        self.settings.set_included("suprasegmentals", True)
        self.assertIn("Hidden notes.", self.body())

    def test_every_section_off(self):
        for item in SECTIONS:
            self.settings.set_included(item.key, False)
        body = self.body()
        self.assertIn("Every section of this Grammar Sketch is turned off.", body)
        self.assertNotIn("Sound System", body)

    def test_ipa_font_is_embedded(self):
        found = fonts(self.export())
        self.assertTrue(found)
        self.assertTrue(all(found.values()), found)
        self.assertTrue(all("CharisSIL" in name for name in found), found)

    def test_exports_module_writes_the_file(self):
        file = path.join(self.temp_dir.name, "sketch.pdf")
        contents = export_grammar_sketch_pdf(self.project, self.language, file)
        self.assertTrue(contents.startswith(b"%PDF"))
        with open(file, "rb") as f:
            self.assertEqual(f.read(), contents)
        self.assertEqual(contents, self.export())

    def test_another_projects_language(self):
        other = Project("Other").add_language("Other")
        with self.assertRaises(ValueError):
            self.project.export_grammar_sketch_pdf(other)

class TestGrammarSketchSettings(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["t", "a"])

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_defaults(self):
        settings = GrammarSketchSettings()
        self.assertTrue(all(settings.is_included(s.key) for s in SECTIONS))
        self.assertEqual(settings.notes("phoneme_inventory"), "")
        self.assertEqual(settings.changed(), [])

    def test_blank_notes_are_removed(self):
        settings = GrammarSketchSettings()
        settings.set_notes("phonotactics", "  Words are short.  \n")
        self.assertEqual(settings.notes("phonotactics"), "Words are short.")
        settings.set_notes("phonotactics", "  \n ")
        self.assertEqual(settings.changed(), [])

    def test_round_trip(self):
        settings = self.language.grammar_sketch
        settings.set_included("phoneme_classes", False)
        settings.set_notes("phoneme_inventory", "Only five vowels.\n\nʃ is rare.")
        settings.set_notes("phoneme_classes", "Hidden but kept.")
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertFalse(loaded.is_dirty)
        restored = loaded.languages[0].grammar_sketch
        self.assertEqual(restored, settings)
        self.assertFalse(restored.is_included("phoneme_classes"))
        self.assertTrue(restored.is_included("phonotactics"))
        self.assertEqual(restored.notes("phoneme_inventory"), "Only five vowels.\n\nʃ is rare.")
        self.assertEqual(restored.notes("phoneme_classes"), "Hidden but kept.")
        # It's in the PDF of the loaded Project too.
        body = "\n".join(page_texts(loaded.export_grammar_sketch_pdf(loaded.languages[0]))[1:])
        self.assertIn("Only five vowels.", body)
        self.assertNotIn("Hidden but kept.", body)

    def test_changes_make_the_project_dirty(self):
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.language.grammar_sketch.set_notes("phonotactics", "New")
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.language.grammar_sketch.set_included("phonotactics", False)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertFalse(Project.load(self.file).languages[0].grammar_sketch.is_included("phonotactics"))

    def test_file_from_before_the_sketch(self):
        self.language.grammar_sketch.set_included("phonotactics", False)
        self.language.grammar_sketch.set_notes("phoneme_inventory", "Notes")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        # A file from before the Grammar Sketch has no sections saved.
        for record in contents.records(ChunkType.LANGUAGES):
            record.ClearField("grammar_sketch_sections")
        contents.write(self.file)
        settings = Project.load(self.file).languages[0].grammar_sketch
        self.assertTrue(all(settings.is_included(s.key) for s in SECTIONS))
        self.assertEqual(settings.changed(), [])

    def test_unknown_sections_are_kept(self):
        # A section from a newer version is kept through a load and a save.
        self.language.grammar_sketch.set_included("from_the_future", False)
        self.language.grammar_sketch.set_notes("from_the_future", "Later")
        self.project.save(self.file)
        loaded = Project.load(self.file)
        other = path.join(self.temp_dir.name, "again.wwproj")
        loaded.save(other)
        settings = Project.load(other).languages[0].grammar_sketch
        self.assertEqual(settings.changed(), [("from_the_future", False, "Later")])

class TestSectionRegistry(unittest.TestCase):
    def test_keys_and_orders_are_unique(self):
        self.assertEqual(len({s.key for s in SECTIONS}), len(SECTIONS))
        self.assertEqual([s.order for s in SECTIONS], sorted(s.order for s in SECTIONS))
        self.assertEqual(section("phonotactics").title, "Phonotactics")
        with self.assertRaises(KeyError):
            section("missing")

    def test_registering_a_section(self):
        project = Project("Test Project")
        language = project.add_language("Testish")
        new = SketchSection("test_history", "History", "History", 499, lambda context: [Paragraph.plain(f"{context.language.name} is old.")])
        register_section(new)
        try:
            self.assertIs(SECTIONS[-1], new)
            body = "\n".join(page_texts(project.export_grammar_sketch_pdf(language))[1:])
            self.assertNotIn(-1, positions(body, ["Sound System", "Phonotactics", "History", "History", "Testish is old."]))
            with self.assertRaises(ValueError):
                register_section(SketchSection("test_history", "Again", "History", 498, new.build))
            with self.assertRaises(ValueError):
                register_section(SketchSection("other", "Again", "History", 499, new.build))
        finally:
            SECTIONS.remove(new)

if __name__ == '__main__':
    unittest.main()
