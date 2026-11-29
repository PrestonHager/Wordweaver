# test/test_interlinear_pdf.py

import io
import tempfile
import unittest
from os import path

# Add the parent directory to the path so we can import the module we want to test
import sys
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from pypdf import PdfReader

from exports import export_interlinear_pdf
from interlinear import gloss_pieces, interlinear_gloss
from interlinear_pdf import build_interlinear, example_block, gloss_runs
from lexicon import AffixType, Form, MorphemeRole
from pdf_document import SMALL_CAPS_SCALE, Document, InterlinearBlock, Paragraph, Run, render_pdf
from test.test_dictionary_export import fonts, page_texts, positions, square, text_by_font  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from texts import PunctuationToken, UnknownWordToken, WordToken
from wordweaver_project import Project

def text_sizes(pdf: bytes) -> list[tuple[str, float]]:
    # Each piece of text the first page draws, with the font size it's drawn at.
    found = []

    def visit(text, cm, tm, font, size):
        if text.strip():
            found.append((text.strip(), round(size * tm[0], 2)))

    PdfReader(io.BytesIO(pdf)).pages[0].extract_text(visitor_text=visit)
    return found

class TestInterlinearPdf(unittest.TestCase):
    def setUp(self):
        # The same small Language as test_interlinear: nouns take the plural suffix -i, and verbs the fused past plural -nu.
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        self.grammar = self.language.grammar
        self.text = self.language.texts.add("Story")
        for symbol in ("ʃ", "a", "t", "m", "i", "r", "n", "u", "e", "s", "l"):
            self.language.inventory.add(symbol)
        self.noun = self.grammar.add_part_of_speech("noun")
        number = self.grammar.add_category("number", [self.noun])
        self.singular = self.grammar.add_value(number, "singular")
        self.plural = self.grammar.add_value(number, "plural")
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.noun), [self.plural], self.affix("i", "PL", AffixType.SUFFIX))
        self.cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        self.grammar.set_part_of_speech(self.cat, self.noun)
        self.verb = self.grammar.add_part_of_speech("verb")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        verb_number = self.grammar.add_category("verb number", [self.verb])
        self.verb_singular = self.grammar.add_value(verb_number, "singular")
        self.verb_plural = self.grammar.add_value(verb_number, "plural")
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [self.past, self.verb_plural],
                                         self.affix("nu", "PST.PL", AffixType.SUFFIX))
        self.see = self.lexicon.add("mira", ["see"])
        self.grammar.set_part_of_speech(self.see, self.verb)

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form, gloss, affix_type):
        affix = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(affix, MorphemeRole.AFFIX, affix_type)
        return affix

    def romanization(self):
        latin = self.project.scripts.add_from_preset("Latin")
        orthography = self.language.orthographies.add("Romanization", latin)
        for phoneme in ("a", "t", "m", "i", "r", "n", "u", "e", "s", "l"):
            orthography.add_rule(phoneme, orthography.parse_graphemes(phoneme))
        orthography.add_rule("ʃ", orthography.parse_graphemes("sh"))
        return orthography

    def cats_saw(self):
        return self.text.add_sentence([WordToken(self.cat.id, (self.plural.id,)), WordToken(self.see.id, (self.past.id, self.verb_plural.id)),
                                       PunctuationToken(".")], "The cats saw.")

    def cat_sees(self):
        return self.text.add_sentence([WordToken(self.cat.id, (self.singular.id,)), WordToken(self.see.id, (self.present.id, self.verb_singular.id))],
                                      "The cat sees.")

    def export_text(self, **options) -> str:
        return "\n".join(page_texts(export_interlinear_pdf(self.project, self.language, self.text, **options)))

    def test_inflected_sentence_lines_in_order(self):
        # Spelled in an Orthography, a Sentence has its spelling, Form, Morphemes, and Glosses lined up word by word,
        # then its free translation.
        self.romanization()
        self.cats_saw()
        text = self.export_text()
        lines = ["Story", "Interlinear Glosses in Testish, spelled in Romanization",
                 "(1) shati miranu.", "/ʃati/ /miranu/", "ʃat-i mira-nu", "cat-PL see-PST.PL", "‘The cats saw.’"]
        self.assertEqual(text.splitlines(), lines)

    def test_ipa_leaves_out_the_form_line(self):
        # With no Orthography, the first line is already the Form in IPA, so it isn't repeated.
        self.cats_saw()
        text = self.export_text()
        self.assertIn("Interlinear Glosses in Testish, in IPA", text)
        self.assertNotIn("/ʃati/", text)
        self.assertNotEqual(positions(text, ["(1) ʃati miranu.", "ʃat-i mira-nu", "cat-PL see-PST.PL", "‘The cats saw.’"])[-1], -1)

    def test_orthography_can_be_picked(self):
        self.romanization()
        self.cats_saw()
        text = self.export_text(orthography=None)
        self.assertIn("(1) ʃati miranu.", text)
        self.assertNotIn("shati", text)

    def test_words_and_morphemes_line_up(self):
        # Each word is one column, and each Morpheme's Gloss sits under it: the columns start at the same place on every line.
        self.romanization()
        self.cats_saw()
        starts: dict[str, float] = {}

        def visit(text, cm, tm, font, size):
            if text.strip():
                starts[text.strip()] = round(tm[4] + cm[4], 1)

        PdfReader(io.BytesIO(export_interlinear_pdf(self.project, self.language, self.text))).pages[0].extract_text(visitor_text=visit)
        self.assertEqual(starts["shati"], starts["/ʃati/"])
        self.assertEqual(starts["shati"], starts["ʃat-i"])
        self.assertEqual(starts["miranu."], starts["/miranu/"])
        self.assertEqual(starts["miranu."], starts["mira-nu"])
        self.assertGreater(starts["miranu."], starts["shati"])
        block = build_interlinear(self.language, self.text).blocks[-1]
        assert isinstance(block, InterlinearBlock)
        self.assertEqual(block.words[1][:3], ("shati", "/ʃati/", "ʃat-i"))
        self.assertEqual(block.words[2][:3], ("miranu.", "/miranu/", "mira-nu"))
        self.assertEqual(block.translation, "‘The cats saw.’")

    def test_leipzig_abbreviations_in_small_caps(self):
        self.cats_saw()
        block = build_interlinear(self.language, self.text).blocks[-1]
        assert isinstance(block, InterlinearBlock)
        self.assertEqual(block.words[2][-1], (Run("see-"), Run("PST", small_caps=True), Run("."), Run("PL", small_caps=True)))
        # In the PDF, they're capitals a size smaller than the rest of the line.
        sizes = dict(text_sizes(export_interlinear_pdf(self.project, self.language, self.text)))
        self.assertEqual(sizes["cat-"], 10.5)
        self.assertEqual(sizes["PL"], round(10.5 * SMALL_CAPS_SCALE, 2))
        self.assertEqual(sizes["PST"], round(10.5 * SMALL_CAPS_SCALE, 2))

    def test_small_caps_rule_matches_latex(self):
        # A person number stays as it is, a Gloss with no capitals has none, and the Language's own abbreviations count too.
        self.assertEqual(gloss_pieces("see-3SG.PST"), [("see-3", False), ("SG", True), (".", False), ("PST", True)])
        self.assertEqual(gloss_pieces("1-come.out"), [("1-come.out", False)])
        self.assertEqual(gloss_pieces("cat-Pl"), [("cat-Pl", False)])
        self.assertEqual(gloss_runs("cat-Pl", frozenset({"Pl"})), (Run("cat-"), Run("Pl", small_caps=True)))
        self.assertEqual(gloss_runs(""), ())

    def test_value_abbreviations_in_small_caps(self):
        self.grammar.set_abbreviation(self.plural, "Pl")
        self.text.add_sentence([WordToken(self.cat.id, (self.plural.id,))])
        block = build_interlinear(self.language, self.text).blocks[-1]
        assert isinstance(block, InterlinearBlock)
        self.assertEqual(block.words[1][-1], (Run("cat-"), Run("Pl", small_caps=True)))
        self.assertIn("cat-PL", self.export_text())

    def test_every_sentence_by_default(self):
        self.romanization()
        self.cats_saw()
        self.cat_sees()
        text = self.export_text()
        self.assertNotEqual(positions(text, ["(1) shati miranu.", "‘The cats saw.’", "(2) shat mira", "cat.SG see.PRS.SG", "‘The cat sees.’"])[-1], -1)

    def test_picked_sentences_keep_text_order_and_numbers(self):
        self.romanization()
        first = self.cats_saw()
        second = self.cat_sees()
        third = self.text.add_sentence([WordToken(self.cat.id, (self.plural.id,))], "Cats.")
        text = self.export_text(sentences=[third, first])
        self.assertNotIn("The cat sees.", text)
        self.assertNotEqual(positions(text, ["(1) shati miranu.", "‘The cats saw.’", "(3) shati", "‘Cats.’"])[-1], -1)
        text = self.export_text(sentences=[second])
        self.assertIn("(2) shat mira", text)
        self.assertNotIn("(1)", text)
        # Picking none gives just the title.
        self.assertEqual(self.export_text(sentences=[]).splitlines(), ["Story", "Interlinear Glosses in Testish, spelled in Romanization"])

    def test_unknown_words_and_empty_sentences(self):
        self.romanization()
        self.text.add_sentence([UnknownWordToken("blorp"), WordToken(self.see.id, (self.present.id, self.verb_singular.id))], "It sees.")
        self.text.add_sentence([], "Nothing yet.")
        document = build_interlinear(self.language, self.text)
        unknown, empty = document.blocks[-2], document.blocks[-1]
        assert isinstance(unknown, InterlinearBlock) and isinstance(empty, InterlinearBlock)
        # A word not in the Lexicon has no Form, and ? for its Gloss.
        self.assertEqual(unknown.words[1][1:3], ("", "blorp"))
        self.assertEqual(unknown.words[1][3], (Run("?"),))
        # A Sentence with no words still gets its number and its translation.
        self.assertEqual(empty.words, (("(2)", "", "", ""),))
        text = self.export_text()
        self.assertNotEqual(positions(text, ["blorp", "‘It sees.’", "(2)", "‘Nothing yet.’"])[-1], -1)

    def test_example_block_of_a_gloss(self):
        sentence = self.cats_saw()
        block = example_block(interlinear_gloss(self.language, sentence), 7)
        self.assertEqual(block.words[0], ("(7)", "", ""))
        self.assertEqual(block.words[1][:2], ("ʃati", "ʃat-i"))

    def test_fonts_are_embedded(self):
        self.romanization()
        self.cats_saw()
        found = fonts(export_interlinear_pdf(self.project, self.language, self.text))
        self.assertTrue(found)
        self.assertTrue(all(found.values()), found)
        self.assertTrue(any("CharisSIL" in name for name in found))

    def test_writes_the_file(self):
        self.cats_saw()
        file = path.join(self.temp_dir.name, "story.pdf")
        contents = export_interlinear_pdf(self.project, self.language, self.text, path=file)
        with open(file, "rb") as f:
            self.assertEqual(f.read(), contents)
        self.assertTrue(contents.startswith(b"%PDF"))

    def test_wrong_language_text_or_sentence(self):
        sentence = self.cats_saw()
        other = Project("Other").add_language("Otherish")
        with self.assertRaises(ValueError):
            export_interlinear_pdf(self.project, other, self.text)
        sibling = self.project.add_language("Siblingish")
        with self.assertRaises(ValueError):
            export_interlinear_pdf(self.project, sibling, self.text)
        other_text = self.language.texts.add("Other Story")
        stray = other_text.add_sentence([WordToken(self.cat.id, (self.plural.id,))])
        with self.assertRaises(ValueError):
            export_interlinear_pdf(self.project, self.language, self.text, sentences=[sentence, stray])

    def test_invented_script_spelling_is_in_its_font(self):
        # The first line in an invented Script is set in the Script's font, embedded in the PDF, and the other lines in the IPA font.
        script = self.project.scripts.add("Tengwar")
        orthography = self.language.orthographies.add("Tengwar", script)
        graphemes = {}
        for phoneme in ("ʃ", "a", "t", "m", "i", "r", "n", "u"):
            graphemes[phoneme] = script.add_grapheme(name=f"letter {phoneme}")
            orthography.add_rule(phoneme, [graphemes[phoneme]])
            self.project.glyphs.set_outline(graphemes[phoneme], square())
        self.cats_saw()
        pdf = export_interlinear_pdf(self.project, self.language, self.text)
        found = fonts(pdf)
        self.assertTrue(all(found.values()), found)
        script_fonts = [name for name in found if "CharisSIL" not in name]
        self.assertEqual(len(script_fonts), 1, found)
        by_font = text_by_font(pdf)
        shati = "".join(g.text for g in (graphemes[p] for p in ("ʃ", "a", "t", "i")))  # pyright: ignore[reportCallIssue, reportArgumentType]  They have code points.
        # by_font names fonts without their subset tag, like Tengwar-Regular-0123456789abcdef.
        self.assertIn(shati, by_font[script_fonts[0].lstrip("/").split("+")[-1]].replace(" ", ""))
        ipa = "".join(text for name, text in by_font.items() if "CharisSIL" in name)
        self.assertIn("ʃat-i", ipa)
        self.assertIn("PST", ipa)
        self.assertNotIn(shati, ipa)

class TestPdfSmallCaps(unittest.TestCase):
    def test_paragraph_small_caps(self):
        pdf = render_pdf(Document("Test").add(Paragraph((Run("Past tense is "), Run("pst", small_caps=True), Run(".")))))
        # The text is set in capitals, a size smaller.
        self.assertIn("Past tense is PST.", page_texts(pdf)[0])
        self.assertIn(("PST", round(10.5 * SMALL_CAPS_SCALE, 2)), text_sizes(pdf))

    def test_styled_interlinear_lines_wrap(self):
        # Columns with Runs are measured like plain ones, so a long gloss still wraps onto more rows instead of running off the page.
        words = tuple((f"word{i}", (Run(f"stem{i}-"), Run("PST.PL", small_caps=True))) for i in range(40))
        pdf = render_pdf(Document("Test").add(InterlinearBlock(words, "‘A long one.’")))
        text = page_texts(pdf)[0]
        self.assertNotEqual(positions(text, ["word0", "stem0-PST.PL", "word39", "stem39-PST.PL", "‘A long one.’"])[-1], -1)
        rows = [line for line in text.splitlines() if line.startswith("word")]
        self.assertGreater(len(rows), 1)

if __name__ == '__main__':
    unittest.main()
