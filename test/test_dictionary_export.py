# test/test_dictionary_export.py

import io
import tempfile
import unittest
from unittest import mock
from os import path

# Add the parent directory to the path so we can import the module we want to test
import sys
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from pypdf import PdfReader
from pypdf.generic import DictionaryObject

from dictionary_export import DictionaryOptions, dictionary_entries, gloss_language_name, index_lines
from exports import export_dictionary_pdf
from glyphs import Contour, Outline, Point
from lexicon import AffixType, Form, MorphemeRole
from orthography import Orthography
from pdf_document import Document, Heading, InterlinearBlock, PageBreak, Paragraph, Run, Table, render_pdf
from wordweaver_project import CorruptFileError, Project
from wwformat import wordweaver_pb2 as pb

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

def text_by_font(pdf: bytes) -> dict[str, str]:
    # The text each font sets, read back the way a PDF viewer would, by the font's name without its subset tag.
    found: dict[str, str] = {}

    def visit(text, cm, tm, font, size):
        if font is not None and text.strip():
            name = str(font["/BaseFont"]).lstrip("/").split("+")[-1]
            found[name] = found.get(name, "") + text

    for page in PdfReader(io.BytesIO(pdf)).pages:
        page.extract_text(visitor_text=visit)
    return found

def square(size: int = 500) -> Outline:
    return Outline((Contour((Point(50, 0), Point(50, size), Point(size, size), Point(size, 0))),))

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

    def test_title_page_has_the_descriptors(self):
        self.language.descriptors.add("Era", "Bronze Age")
        self.language.descriptors.add("Region", "The river valley")
        self.lexicon.add(self.form("ka"), ["dog"])
        title = page_texts(self.export())[0]
        self.assertIn("Era: Bronze Age", title)
        self.assertLess(title.index("Era"), title.index("Region"))
        self.language.descriptors.add("Speakers")
        self.assertNotIn("Speakers", page_texts(self.export())[0])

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
        # The page number is a line of its own too, so only letters count. The index has its own, by Gloss.
        self.assertEqual([line for line in lines if len(line) == 1 and line.isalpha()], ["B", "X", "D", "S", "W"])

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

    def headwords(self, **options) -> list[str]:
        return [item.headword for item in dictionary_entries(self.language, DictionaryOptions(**options))]

    def sections(self, **options) -> tuple[str, str]:
        # The conlang-to-native side and the native-language index, each starting on a page of its own.
        pages = page_texts(self.project.export_dictionary_pdf(self.language, **options))[1:]
        start = next(i for i, page in enumerate(pages) if "English–Testish" in page)
        return "\n".join(pages[:start]), "\n".join(pages[start:])

    def test_both_directions(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        self.lexicon.add(self.form("ta"), ["water"])
        self.lexicon.add(self.form("ʃa"), ["fish"])
        conlang, native = self.sections()
        self.assertIn("Testish–English", conlang)
        self.assertNotIn("English–Testish", conlang)
        self.assertNotIn(-1, positions(conlang, ["ba", "water", "sha", "fish", "xa", "dog"]), conlang)
        # The index is sorted by Gloss, with each Gloss's Entry after it.
        self.assertNotIn(-1, positions(" ".join(native.split()), ["dog xa /ka/", "fish sha /ʃa/", "water ba /ta/"]), native)

    def test_one_direction(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        only_conlang = "\n".join(page_texts(self.project.export_dictionary_pdf(self.language, native_to_conlang=False))[1:])
        self.assertIn("Testish–English", only_conlang)
        self.assertNotIn("English–Testish", only_conlang)
        only_native = "\n".join(page_texts(self.project.export_dictionary_pdf(self.language, conlang_to_native=False))[1:])
        self.assertNotIn("Testish–English", only_native)
        self.assertIn("English–Testish", only_native)
        self.assertIn("dog xa /ka/", " ".join(only_native.split()))
        with self.assertRaises(ValueError):
            self.project.export_dictionary_pdf(self.language, conlang_to_native=False, native_to_conlang=False)

    def test_index_sorted_by_gloss(self):
        dog = self.lexicon.add(self.form("ka"), ["dog", "hound"])
        self.grammar.set_part_of_speech(dog, self.noun)
        self.lexicon.add(self.form("ta"), ["éclair"])
        self.lexicon.add(self.form("ti"), ["apple"])
        # The same Gloss on two Entries is one line, with both in dictionary order. Case doesn't matter.
        hound = self.lexicon.add(self.form("ʃa"), ["dog"])
        self.lexicon.add_definition(hound, ["dog", "hunter"])
        lines = index_lines(dictionary_entries(self.language))
        self.assertEqual([line.gloss for line in lines], ["apple", "dog", "éclair", "hound", "hunter"])
        self.assertEqual([item.headword for item in lines[1].entries], ["sha", "xa"])
        self.assertEqual([line.letter for line in lines], ["A", "D", "E", "H", "H"])
        _, native = self.sections()
        flat = " ".join(native.split())
        self.assertNotIn(-1, positions(flat, ["apple bi /ti/", "dog sha /ʃa/; xa /ka/ noun", "éclair ba /ta/", "hound xa /ka/ noun"]), flat)
        # Accents sort as their plain letter, so éclair goes under E.
        self.assertEqual([line for line in native.splitlines() if len(line) == 1 and line.isalpha()], ["A", "D", "E", "H"])

    def test_gloss_language_names_the_sides(self):
        self.lexicon.add(self.form("ka"), ["chien"])
        self.project.gloss_language = "fr"
        self.assertEqual(gloss_language_name("fr"), "French")
        self.assertEqual(gloss_language_name("tlh"), "tlh")
        text = "\n".join(page_texts(self.export()))
        self.assertIn("Testish–French", text)
        self.assertIn("French–Testish", text)

    def test_collation_order(self):
        for form in ("ka", "ta", "ʃa", "ti"):
            self.lexicon.add(self.form(form), [form])
        x, s_, b = self.orthography.parse_graphemes("xsb")
        self.orthography.set_collation([x, s_, b])
        self.assertEqual(self.orthography.collation, [x, s_, b])
        # The listed Graphemes come first, in order. The rest come after, in the Script's order, so a sorts after b.
        self.assertEqual(self.headwords(), ["xa", "sha", "ba", "bi"])
        conlang, _ = self.sections()
        self.assertNotIn(-1, positions(conlang, ["xa", "sha", "ba", "bi"]), conlang)
        self.assertEqual([line for line in conlang.splitlines() if len(line) == 1 and line.isalpha()], ["X", "S", "B"])
        # The index follows it too, for Entries with the same Gloss.
        for form in ("ka", "ta"):
            self.lexicon.add(self.form(form + "i"), ["same"])
        same = next(line for line in index_lines(dictionary_entries(self.language)) if line.gloss == "same")
        self.assertEqual([item.headword for item in same.entries], ["xai", "bai"])
        # Back to the Script's Grapheme order.
        self.orthography.set_collation([])
        self.assertEqual(self.orthography.collation, [])
        self.assertEqual(self.headwords()[:4], ["ba", "bai", "bi", "sha"])

    def test_collation_falls_back_to_grapheme_order(self):
        # A Script whose Graphemes aren't in Unicode order: z, then a, then m.
        script = self.project.scripts.add("Backwards")
        script.add_graphemes([ord("z"), ord("a"), ord("m"), ord("Z")])
        orthography = self.language.orthographies.add("Backwards", script)
        self.language.orthographies.primary = orthography
        for phonemes, text in (("k", "z"), ("t", "m"), ("a", "a")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        self.lexicon.add(self.form("ta"), ["one"])
        self.lexicon.add(self.form("ak"), ["two"])
        self.lexicon.add(self.form("ka"), ["three"])
        self.assertEqual(self.headwords(), ["za", "az", "ma"])
        # A capital sorts with its small letter, even though it's last in the Script.
        capital = self.lexicon.add(self.form("ki"), ["four"])
        orthography.add_entry_rule(capital, orthography.parse_graphemes("Z"))
        self.assertEqual(self.headwords(), ["Z", "za", "az", "ma"])

    def test_collation_checks(self):
        other = self.project.scripts.add("Other")
        stranger = other.add_grapheme("q")
        a = self.orthography.parse_graphemes("a")[0]
        with self.assertRaises(ValueError):
            self.orthography.set_collation([stranger])
        with self.assertRaises(ValueError):
            self.orthography.set_collation([a, a])
        self.assertEqual(self.orthography.collation, [])
        # A removed Grapheme drops out of the order.
        self.orthography.set_collation(self.orthography.parse_graphemes("xa"))
        self.orthography.script.remove_grapheme(self.orthography.parse_graphemes("x")[0])
        self.assertEqual(self.orthography.collation, [a])

    def test_collation_round_trips(self):
        self.orthography.set_collation(self.orthography.parse_graphemes("xsb"))
        file = path.join(self.temp_dir.name, "collation.wwproj")
        self.project.save(file)
        loaded = Project.load(file)
        orthography = loaded.languages[0].orthographies.primary
        assert orthography is not None
        self.assertEqual("".join(g.text or "" for g in orthography.collation), "xsb")
        self.assertFalse(loaded.is_dirty)
        orthography.set_collation([])
        self.assertTrue(loaded.is_dirty)

    def test_file_without_a_collation_order_uses_grapheme_order(self):
        # A file from before Collation Orders has no collation_ids, which is the same as an empty one.
        self.assertEqual(list(pb.Orthography().collation_ids), [])
        file = path.join(self.temp_dir.name, "plain.wwproj")
        self.project.save(file)
        orthography = Project.load(file).languages[0].orthographies.primary
        assert orthography is not None
        self.assertEqual(orthography.collation, [])

    def test_collation_from_another_script_is_corrupt(self):
        other = self.project.scripts.add("Other")
        stranger = other.add_grapheme("q")
        file = path.join(self.temp_dir.name, "bad.wwproj")
        # The Orthography can't hold one, so it's slipped into the save.
        with mock.patch.object(Orthography, "collation", new=property(lambda orthography: [stranger])):
            self.project.save(file)
        with self.assertRaises(CorruptFileError):
            Project.load(file)

    def test_filters(self):
        animals = self.project.tags.add("animals")
        food = self.project.tags.add("food")
        dog = self.lexicon.add(self.form("ka"), ["dog"])
        fish = self.lexicon.add(self.form("ʃa"), ["fish"])
        run = self.lexicon.add(self.form("ta"), ["run"])
        bread = self.lexicon.add(self.form("ti"), ["bread"])
        self.lexicon.tag(dog, animals)
        self.lexicon.tag(fish, animals)
        self.lexicon.tag(fish, food)
        self.lexicon.tag(bread, food)
        for entry, part_of_speech in ((dog, self.noun), (fish, self.noun), (run, self.verb), (bread, self.noun)):
            self.grammar.set_part_of_speech(entry, part_of_speech)
        self.assertEqual(self.headwords(tag_ids=frozenset({animals.id})), ["sha", "xa"])
        # Any of the Tags lets an Entry in.
        self.assertEqual(self.headwords(tag_ids=frozenset({animals.id, food.id})), ["bi", "sha", "xa"])
        self.assertEqual(self.headwords(part_of_speech_ids=frozenset({self.verb.id})), ["ba"])
        # With both, an Entry needs to pass both.
        self.assertEqual(self.headwords(tag_ids=frozenset({food.id}), part_of_speech_ids=frozenset({self.noun.id})), ["bi", "sha"])
        # They limit both directions of the PDF.
        conlang, native = self.sections(tags=[food], parts_of_speech=[self.noun])
        for side in (conlang, native):
            self.assertIn("bread", side)
            self.assertIn("fish", side)
            self.assertNotIn("dog", side)
            self.assertNotIn("run", side)
        contents = export_dictionary_pdf(self.project, self.language, tags=[animals], native_to_conlang=False)
        body = "\n".join(page_texts(contents)[1:])
        self.assertIn("dog", body)
        self.assertNotIn("bread", body)

    def test_filters_that_match_nothing(self):
        self.lexicon.add(self.form("ka"), ["dog"])
        tag = self.project.tags.add("empty")
        pages = page_texts(self.project.export_dictionary_pdf(self.language, tags=[tag]))
        self.assertIn("No Entries with a Form match the filters.", pages[-1])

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

class TestScriptGlyphs(unittest.TestCase):
    """Spellings in an invented Script are set in its exported font, which is embedded in the PDF (#268)."""

    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Elvish")
        self.language.inventory.set_symbols(["k", "a", "t"])
        self.script = self.project.scripts.add("Tengwar")
        # Two drawn Graphemes on automatic Private Use code points, and an "a" that isn't drawn yet.
        self.ka = self.script.add_grapheme(None, "ka")
        self.ta = self.script.add_grapheme(None, "ta")
        self.a = self.script.add_grapheme("a", "a")
        self.project.glyphs.set_outline(self.ka, square())
        self.project.glyphs.set_outline(self.ta, square(400))
        self.orthography = self.language.orthographies.add("Tengwar", self.script)
        self.orthography.add_rule(["k"], [self.ka])
        self.orthography.add_rule(["t"], [self.ta])
        self.orthography.add_rule(["a"], [self.a])
        self.lexicon = self.language.lexicon

    def form(self, text: str) -> Form:
        return Form.parse(text, self.language.inventory.symbols)

    def export(self) -> bytes:
        return self.project.export_dictionary_pdf(self.language)

    def text(self, grapheme) -> str:
        assert grapheme.text is not None
        return grapheme.text

    def script_font(self, found: dict) -> str:
        # The Script's font is named after its export font name, like "Tengwar-Regular".
        names = [name for name in found if "CharisSIL" not in name]
        self.assertEqual(len(names), 1, found)
        self.assertIn("Tengwar", names[0])
        return names[0]

    def ipa_text(self, found: dict) -> str:
        return "".join(text for name, text in found.items() if "CharisSIL" in name)

    def test_the_scripts_font_is_embedded_with_the_ipa_font(self):
        self.lexicon.add(self.form("kat"), ["sword"])
        found = fonts(self.export())
        self.assertTrue(all(found.values()), found)
        self.script_font(found)
        self.assertTrue(any("CharisSIL" in name for name in found), found)

    def test_spellings_come_out_as_their_code_points(self):
        self.lexicon.add(self.form("kat"), ["sword"])
        self.lexicon.add(self.form("ta"), ["star"])
        self.assertTrue(self.ka.is_private_use and self.ta.is_private_use)
        pdf = self.export()
        body = " ".join(" ".join(page_texts(pdf)[1:]).split())
        ka, ta, a = self.text(self.ka), self.text(self.ta), self.text(self.a)
        self.assertIn(f"{ka}{a}{ta} /kat/ sword.", body)
        self.assertIn(f"{ta}{a} /ta/ star.", body)
        # The drawn Graphemes come from the Script's font, and the IPA and the undrawn "a" from the IPA font.
        found = text_by_font(pdf)
        self.assertEqual(set(found[self.script_font(found)].replace(" ", "")), {ka, ta})
        ipa = self.ipa_text(found)
        self.assertIn(f"{ka}", body)
        self.assertNotIn(ka, ipa)
        self.assertIn(a, ipa)
        self.assertIn("/kat/", ipa)

    def test_letter_headings_are_in_the_scripts_font(self):
        self.lexicon.add(self.form("ka"), ["blade"])
        document_text = page_texts(self.export())[1]
        self.assertIn(self.text(self.ka), [line.strip() for line in document_text.splitlines()])

    def test_a_script_without_glyphs_uses_the_ipa_font(self):
        self.project.glyphs.remove(self.ka)
        self.project.glyphs.remove(self.ta)
        self.lexicon.add(self.form("kat"), ["sword"])
        pdf = self.export()
        found = fonts(pdf)
        self.assertTrue(found)
        self.assertTrue(all("CharisSIL" in name for name in found), found)
        self.assertIn("/kat/ sword.", " ".join(" ".join(page_texts(pdf)[1:]).split()))

    def test_a_latin_script_without_glyphs_still_reads(self):
        latin = self.project.scripts.add_from_preset("Latin")
        plain = self.language.orthographies.add("Latin", latin)
        for phonemes, text in (("k", "k"), ("a", "a"), ("t", "t")):
            plain.add_rule(phonemes, plain.parse_graphemes(text))
        self.language.orthographies.primary = plain
        self.lexicon.add(self.form("kat"), ["sword"])
        pdf = self.export()
        self.assertTrue(all("CharisSIL" in name for name in fonts(pdf)))
        self.assertIn("kat /kat/ sword.", " ".join(" ".join(page_texts(pdf)[1:]).split()))

    def test_a_drawn_latin_letter_uses_the_glyph_only_in_the_spelling(self):
        # A Script can draw its own "a", but the IPA after it still uses the IPA font.
        latin = self.project.scripts.add_from_preset("Latin")
        plain = self.language.orthographies.add("Latin", latin)
        for phonemes, text in (("k", "k"), ("a", "a"), ("t", "t")):
            plain.add_rule(phonemes, plain.parse_graphemes(text))
        self.language.orthographies.primary = plain
        drawn = latin.grapheme_for(ord("a"))
        assert drawn is not None
        self.project.glyphs.set_outline(drawn, square())
        self.lexicon.add(self.form("kat"), ["sword"])
        latin.export_font_name = "Tengwar"
        found = text_by_font(self.export())
        # Once for the headword in each direction: the Entries, and the index under "sword".
        self.assertEqual(found[self.script_font(found)].replace(" ", ""), "aa")
        self.assertIn("/kat/", self.ipa_text(found))

    def test_same_bytes_each_time(self):
        self.lexicon.add(self.form("kat"), ["sword"])
        self.assertEqual(self.export(), self.export())

    def test_changed_glyphs_give_a_new_font(self):
        # Exporting again after the Glyphs change embeds the new font, not the one from before.
        self.lexicon.add(self.form("kat"), ["sword"])
        before = self.script_font(fonts(self.export()))
        self.project.glyphs.set_outline(self.ka, square(300))
        after = self.script_font(fonts(self.export()))
        self.assertNotEqual(after, before)

    def test_two_scripts_with_the_same_font_name(self):
        # Another Project's Script, exported under the same font name, doesn't stand in for this one.
        other = Project("Other")
        language = other.add_language("Other")
        language.inventory.set_symbols(["k"])
        script = other.scripts.add("Tengwar")
        grapheme = script.add_grapheme("k", "k")
        other.glyphs.set_outline(grapheme, square())
        language.orthographies.add("Tengwar", script).add_rule(["k"], [grapheme])
        language.lexicon.add(Form.parse("k", language.inventory.symbols), ["one"])
        other.export_dictionary_pdf(language)
        self.lexicon.add(self.form("kat"), ["sword"])
        found = text_by_font(self.export())
        self.assertEqual(set(found[self.script_font(found)].replace(" ", "")), {self.text(self.ka), self.text(self.ta)})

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

    def test_runs_and_cells_in_an_added_font(self):
        project = Project("Fonts")
        script = project.scripts.add("Runes")
        rune = script.add_grapheme(None, "rune")
        project.glyphs.set_outline(rune, square())
        document = Document("Runes")
        font = document.add_script_font(project.glyphs, script)
        self.assertEqual(font, f"Script {script.id}")
        # Adding it again doesn't build it again.
        self.assertEqual(document.add_script_font(project.glyphs, script), font)
        self.assertEqual(list(document.fonts), [font])
        assert rune.text is not None
        document.add(
            Heading(rune.text, 1, font=font),
            Paragraph((Run(rune.text * 2, bold=True, font=font), Run(" /run/"))),
            Table((("Grapheme", "Name"), (Run(rune.text, font=font), "rune"))),
            InterlinearBlock(((Run(rune.text, font=font), "ʃat-i", "cat-PL"), ((Run(rune.text, font=font), Run("-i")), "mira", "see")), "Free"))
        pdf = render_pdf(document)
        found = fonts(pdf)
        self.assertTrue(all(found.values()), found)
        found = text_by_font(pdf)
        script_fonts = {name: set(text.replace(" ", "")) for name, text in found.items() if "CharisSIL" not in name}
        self.assertEqual(list(script_fonts.values()), [{rune.text}])
        self.assertTrue(next(iter(script_fonts)).startswith("Runes-Regular-"), script_fonts)
        text = page_texts(pdf)[0]
        parts = [rune.text, rune.text * 2, "/run/", "Grapheme", "Name", rune.text, "rune", rune.text, f"{rune.text}-i", "ʃat-i", "mira", "Free"]
        self.assertNotIn(-1, positions(text, parts), text)

    def test_a_script_without_glyphs_adds_no_font(self):
        project = Project("Fonts")
        script = project.scripts.add("Runes")
        script.add_grapheme(None, "rune")
        document = Document("Runes")
        self.assertEqual(document.add_script_font(project.glyphs, script), "")
        self.assertEqual(document.fonts, {})

    def test_a_font_that_isnt_added(self):
        with self.assertRaises(ValueError):
            render_pdf(Document("Missing").add(Paragraph((Run("x", font="Script 1"),))))
        with self.assertRaises(ValueError):
            Document("Unnamed").add_font("", b"")

    def test_bad_heading_level(self):
        with self.assertRaises(ValueError):
            Heading("Too deep", 4)

if __name__ == '__main__':
    unittest.main()
