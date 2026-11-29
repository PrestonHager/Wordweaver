# test/test_dictionary_export.py

import io
import tempfile
import unittest
from os import path

# Add the parent directory to the path so we can import the module we want to test
import sys
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from pypdf import PdfReader
from pypdf.generic import DictionaryObject

from dictionary_export import dictionary_entries
from exports import export_dictionary_pdf
from lexicon import AffixType, Form, MorphemeRole
from pdf_document import Document, Heading, InterlinearBlock, PageBreak, Paragraph, Run, Table, render_pdf
from wordweaver_project import Project

def page_texts(pdf: bytes) -> list[str]:
    # Read the PDF back the way a PDF viewer would, one page at a time.
    return [page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages]

def fonts(pdf: bytes) -> dict[str, bool]:
    # Every font the PDF's pages use, and whether its font file is embedded.
    found = {}
    for page in PdfReader(io.BytesIO(pdf)).pages:
        resources = page["/Resources"].get_object()
        assert isinstance(resources, DictionaryObject)
        page_fonts = resources["/Font"].get_object()
        assert isinstance(page_fonts, DictionaryObject)
        for font in page_fonts.values():
            font = font.get_object()
            descriptor = font.get("/FontDescriptor")
            # A Type 0 font keeps its descriptor on its descendant font.
            if descriptor is None and "/DescendantFonts" in font:
                descriptor = font["/DescendantFonts"][0].get_object().get("/FontDescriptor")
            descriptor = descriptor.get_object() if descriptor is not None else {}
            found[str(font["/BaseFont"])] = any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3"))
    return found

def positions(text: str, parts: list[str]) -> list[int]:
    # Where each part first shows up after the one before it, or -1 once one is missing.
    found = []
    start = 0
    for part in parts:
        at = text.find(part, start)
        found.append(at)
        if at < 0:
            break
        start = at + len(part)
    return found

class TestDictionaryExport(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "t", "ʃ", "a", "i", "ŋ"])
        self.language.description = "The language of the river people."
        self.lexicon = self.language.lexicon
        self.grammar = self.language.grammar
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        latin = self.project.scripts.add_from_preset("Latin")
        # The spellings sort differently from the Forms: /ka/ is "xa", /ta/ is "ba", and /ʃa/ is "sha".
        self.orthography = self.language.orthographies.add("Romanization", latin)
        for phonemes, text in (("k", "x"), ("t", "b"), ("ʃ", "sh"), ("a", "a"), ("i", "i"), ("ŋ", "ng")):
            self.orthography.add_rule(phonemes, self.orthography.parse_graphemes(text))

    def tearDown(self):
        self.temp_dir.cleanup()

    def form(self, text: str) -> Form:
        return Form.parse(text, self.language.inventory.symbols)

    def export(self) -> bytes:
        return self.project.export_dictionary_pdf(self.language)

    def body(self) -> str:
        # Every page after the title page, as one text.
        return "\n".join(page_texts(self.export())[1:])

    def test_title_page(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        pages = page_texts(self.export())
        self.assertGreaterEqual(len(pages), 2)
        self.assertIn("Testish", pages[0])
        self.assertIn("Dictionary", pages[0])
        self.assertIn("The language of the river people.", pages[0])
        # The Entries start on the next page.
        self.assertNotIn("dog", pages[0])
        self.assertIn("dog", pages[1])
        info = PdfReader(io.BytesIO(self.export())).metadata
        self.assertEqual(info.title, "Testish Dictionary")

    def test_title_page_without_a_description(self):
        self.language.description = ""
        pages = page_texts(self.export())
        self.assertIn("Testish", pages[0])
        self.assertNotIn("river", pages[0])

    def test_sorted_by_the_primary_orthography(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        self.lexicon.add(self.form("ta"), ["water"])
        self.lexicon.add(self.form("ʃa"), ["fish"])
        self.lexicon.add(self.form("ti"), ["stone"])
        self.assertEqual([item.headword for item in dictionary_entries(self.language)], ["ba", "bi", "sha", "xa"])
        body = self.body()
        self.assertNotIn(-1, positions(body, ["ba", "water", "bi", "stone", "sha", "fish", "xa", "dog"]), body)

    def test_letter_headings(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        self.lexicon.add(self.form("ta"), ["water"])
        self.lexicon.add(self.form("ti"), ["stone"])
        self.assertEqual([item.letter for item in dictionary_entries(self.language)], ["B", "B", "X"])
        lines = self.body().splitlines()
        # The page number is a line of its own too, so only letters count.
        self.assertEqual([line for line in lines if len(line) == 1 and line.isalpha()], ["B", "X"])

    def test_another_primary_orthography(self):
        latin = self.orthography.script
        plain = self.language.orthographies.add("Plain", latin)
        for phonemes, text in (("k", "k"), ("t", "t"), ("ʃ", "s"), ("a", "a")):
            plain.add_rule(phonemes, plain.parse_graphemes(text))
        self.language.orthographies.primary = plain
        self.lexicon.add(self.form("ka"), ["dog"])
        self.lexicon.add(self.form("ta"), ["water"])
        self.lexicon.add(self.form("ʃa"), ["fish"])
        self.assertEqual([item.headword for item in dictionary_entries(self.language)], ["ka", "sa", "ta"])
        self.assertNotIn(-1, positions(self.body(), ["ka", "dog", "sa", "fish", "ta", "water"]))

    def test_an_entry_shows_everything(self):
        water = self.lexicon.add(self.form("taŋ"), ["water", "river water"], terms=["mass noun"], description="Fresh water from a spring")
        self.lexicon.add_definition(water, ["rain"])
        self.grammar.set_part_of_speech(water, self.noun)
        body = self.body()
        # The spelling, the Form in IPA, the Part of Speech, and the numbered Definitions, in that order.
        parts = ["bang", "/taŋ/", "noun", "1.", "water; river water (mass noun). Fresh water from a spring.", "2.", "rain."]
        self.assertNotIn(-1, positions(body, parts), body)

    def test_one_definition_isnt_numbered(self):
        dog = self.lexicon.add(self.form("ka"), ["dog"])
        self.grammar.set_part_of_speech(dog, self.noun)
        body = self.body()
        self.assertIn("xa /ka/ noun dog.", " ".join(body.split()))
        self.assertNotIn("1.", body)

    def test_ipa_when_the_spelling_matches_the_form(self):
        self.lexicon.add(self.form("aŋi"), ["sky"])
        self.lexicon.add(self.form("ai"), ["egg"])
        self.assertIn("ai /ai/ egg.", " ".join(self.body().split()))

    def test_homophones_are_separate_entries(self):
        self.lexicon.add(self.form("ka"), ["bank"])
        self.lexicon.add(self.form("ka"), ["shore"])
        body = self.body()
        self.assertNotIn(-1, positions(body, ["xa", "bank", "xa", "shore"]))

    def test_etymons(self):
        proto = self.project.add_language("Proto-Testish")
        proto.inventory.set_symbols(["k", "a", "t"])
        dog = proto.lexicon.add(Form.parse("kat", proto.inventory.symbols), ["dog"])
        loan = self.project.borrow(dog, self.language, self.form("ka"))
        self.grammar.set_part_of_speech(loan, self.noun)
        daughter = self.project.add_daughter(proto, "Daughter")
        self.project.recalculate(daughter)
        body = " ".join(self.body().split())
        self.assertIn("Loanword from Proto-Testish /kat/ ‘dog’.", body)
        # An inherited Entry says where it came from too, in the daughter's dictionary.
        daughter_text = " ".join(" ".join(page_texts(self.project.export_dictionary_pdf(daughter))[1:]).split())
        self.assertIn("From Proto-Testish /kat/ ‘dog’.", daughter_text)

    def test_affix_without_a_part_of_speech(self):
        plural = self.lexicon.add(self.form("i"), ["PL"])
        self.lexicon.set_morpheme_role(plural, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.assertIn("i /i/ suffix PL.", " ".join(self.body().split()))

    def test_unfinished_entries_are_left_out(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        self.lexicon.add("", ["unspoken"])
        self.assertEqual(len(dictionary_entries(self.language)), 1)
        self.assertNotIn("unspoken", self.body())

    def test_without_an_orthography(self):
        project = Project("Bare")
        language = project.add_language("Bare")
        language.inventory.set_symbols(["ʃ", "a", "k"])
        language.lexicon.add(Form.parse("ʃa", language.inventory.symbols), ["fish"])
        language.lexicon.add(Form.parse("ka", language.inventory.symbols), ["dog"])
        self.assertEqual([item.headword for item in dictionary_entries(language)], ["ka", "ʃa"])
        body = "\n".join(page_texts(project.export_dictionary_pdf(language))[1:])
        self.assertNotIn(-1, positions(body, ["ka", "dog", "ʃa", "fish"]))
        # The headword is the Form, so it isn't repeated in slashes.
        self.assertNotIn("/ka/", body)

    def test_empty_lexicon(self):
        pages = page_texts(self.export())
        self.assertIn("doesn't have any words", pages[-1])

    def test_ipa_font_is_embedded(self):
        self.lexicon.add(self.form("ʃaŋ"), ["fish"])
        found = fonts(self.export())
        self.assertTrue(found)
        # Every font is embedded, and they're all the bundled IPA font, so no font depends on the reader's computer.
        self.assertTrue(all(found.values()), found)
        self.assertTrue(all("CharisSIL" in name for name in found), found)
        self.assertIn("/ʃaŋ/", self.body())

    def test_same_bytes_each_time(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        self.assertEqual(self.export(), self.export())

    def test_exports_module_writes_the_file(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        file = path.join(self.temp_dir.name, "dictionary.pdf")
        contents = export_dictionary_pdf(self.project, self.language, file)
        self.assertTrue(contents.startswith(b"%PDF"))
        with open(file, "rb") as f:
            self.assertEqual(f.read(), contents)

    def test_another_projects_language(self):
        other = Project("Other").add_language("Other")
        with self.assertRaises(ValueError):
            self.project.export_dictionary_pdf(other)

    def test_description_round_trips(self):
        file = path.join(self.temp_dir.name, "test.wwproj")
        self.project.save(file)
        loaded = Project.load(file)
        language = loaded.languages[0]
        self.assertEqual(language.description, "The language of the river people.")
        self.assertFalse(loaded.is_dirty)
        language.description = ""
        self.assertTrue(loaded.is_dirty)

class TestPdfDocument(unittest.TestCase):
    """The shared document model renders every kind of block, with the text in order."""

    def test_every_block(self):
        document = Document("Sketch", author="Me").add(
            Heading("Sketch", 0), PageBreak(),
            Heading("Sounds"), Heading("Consonants", 2), Heading("Stops", 3),
            Paragraph((Run("Bold", bold=True), Run(" and "), Run("italic", italic=True), Run(" with <markup> & ʃ"))),
            Table((("Symbol", "Example"), ("ʃ", "ʃa"), ("ŋ",))),
            InterlinearBlock((("ʃat-i", "cat-PL"), ("mira-nu", "see-PST.PL")), "‘The cats saw.’"))
        pages = page_texts(render_pdf(document))
        self.assertEqual(len(pages), 2)
        parts = ["Sounds", "Consonants", "Stops", "Bold and italic with <markup> & ʃ", "Symbol", "Example", "ʃ", "ʃa", "ŋ",
                 "ʃat-i", "mira-nu", "cat-PL", "see-PST.PL", "‘The cats saw.’"]
        self.assertNotIn(-1, positions(pages[1], parts), pages[1])

    def test_a_long_interlinear_block_wraps(self):
        words = tuple((f"word{n}", f"gloss{n}") for n in range(40))
        text = page_texts(render_pdf(Document("Long").add(InterlinearBlock(words, "Translation"))))[0]
        lines = text.splitlines()
        # The words wrap onto several rows, each with its glosses under it, so no line holds them all.
        self.assertGreater(sum(1 for line in lines if line.startswith("word")), 1)
        self.assertNotIn(-1, positions(text, [f"word{n}" for n in range(40)]))

    def test_bad_heading_level(self):
        with self.assertRaises(ValueError):
            Heading("Too deep", 4)

if __name__ == '__main__':
    unittest.main()
