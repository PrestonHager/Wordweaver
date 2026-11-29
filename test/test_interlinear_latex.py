# test/test_interlinear_latex.py

import shutil
import subprocess
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from interlinear_latex import escape, gloss_latex, sentence_latex, text_latex
from lexicon import AffixType, Form, MorphemeRole
from texts import PunctuationToken, UnknownWordToken, WordToken
from wordweaver_project import Project

# The engine the slow test compiles with, if there's one with expex.
def _tex_engine() -> str | None:
    kpsewhich = shutil.which("kpsewhich")
    if kpsewhich is None or not subprocess.run([kpsewhich, "expex.sty"], capture_output=True, text=True).stdout.strip():
        return None
    return shutil.which("xelatex") or shutil.which("lualatex")

TEX_ENGINE = _tex_engine()

class TestInterlinearLatex(unittest.TestCase):
    def setUp(self):
        # The same small Language as test_interlinear: nouns take the plural suffix -i, and verbs the fused past plural -nu.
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

    def invented_script(self):
        # An invented Script, whose Graphemes get Private Use code points, U+E000 and on.
        script = self.project.scripts.add("Tengwar")
        orthography = self.language.orthographies.add("Tengwar", script)
        for phoneme in ("ʃ", "a", "t", "m", "i", "r", "n", "u"):
            orthography.add_rule(phoneme, [script.add_grapheme(name=f"letter {phoneme}")])
        return script, orthography

    def cats_saw(self):
        return self.text.add_sentence([WordToken(self.cat.id, (self.plural.id,)), WordToken(self.see.id, (self.past.id, self.verb_plural.id)),
                                       PunctuationToken(".")], "The cats saw.")

    def example(self, latex: str) -> str:
        # The example, without the comment at the top.
        return latex[latex.index("\\ex"):]

    def test_inflected_sentence(self):
        self.romanization()
        latex = sentence_latex(self.language, self.cats_saw())
        self.assertEqual(self.example(latex), "\\ex\n"
                                              "\\begingl\n"
                                              "\\gla shati miranu. //\n"
                                              "\\glb ʃat-i mira-nu //\n"
                                              "\\glc cat-\\textsc{pl} see-\\textsc{pst}.\\textsc{pl} //\n"
                                              "\\glft ‘The cats saw.’ //\n"
                                              "\\endgl\n"
                                              "\\xe\n")
        self.assertIn("\\usepackage{expex}", latex)
        self.assertIn("XeLaTeX or LuaLaTeX", latex)
        # A Latin Script has no Private Use code points, so there's no note about a font.
        self.assertNotIn("fontspec", latex)
        # It can be spelled in IPA too.
        self.assertIn("\\gla ʃati miranu. //", sentence_latex(self.language, self.cats_saw(), None))

    def test_values_with_no_affix_root_changes_and_infixes(self):
        self.grammar.add_root_change_rule(self.grammar.default_inflection_class(self.verb), [self.past], "i", "e")
        write = self.lexicon.add("sulat", ["write"])
        self.lexicon.set_morpheme_role(write, MorphemeRole.ROOT)
        wrote = self.lexicon.add("sumulat", ["wrote"])
        self.lexicon.set_morphemes(wrote, [write, self.affix("um", "AV", AffixType.INFIX)])
        sentence = self.text.add_sentence([WordToken(self.cat.id, (self.singular.id,)), WordToken(self.see.id, (self.past.id, self.verb_plural.id)),
                                           WordToken(wrote.id)])
        latex = sentence_latex(self.language, sentence, None)
        self.assertIn("\\glb ʃat mera-nu s\\textless{}um\\textgreater{}ulat //", latex)
        self.assertIn("\\glc cat.\\textsc{sg} see\\textbackslash{}\\textsc{pst}-\\textsc{pst}.\\textsc{pl} "
                      "write\\textless{}\\textsc{av}\\textgreater{} //", latex)
        # No translation, no \glft line.
        self.assertNotIn("\\glft", latex)

    def test_leipzig_abbreviations_are_small_caps(self):
        self.assertEqual(gloss_latex("see-3SG.PST"), "see-3\\textsc{sg}.\\textsc{pst}")
        # A person number on its own, and lowercase Glosses, stay as they are.
        self.assertEqual(gloss_latex("1-come.out"), "1-come.out")
        # Abbreviations that aren't all capitals are small caps when the Language's Values use them.
        self.assertEqual(gloss_latex("cat-Pl"), "cat-Pl")
        self.assertEqual(gloss_latex("cat-Pl", frozenset({"Pl"})), "cat-\\textsc{pl}")
        self.grammar.set_abbreviation(self.plural, "Pl")
        sentence = self.text.add_sentence([WordToken(self.cat.id, (self.plural.id,))])
        self.assertIn("\\glc cat-\\textsc{pl} //", sentence_latex(self.language, sentence, None))

    def test_special_characters_are_escaped(self):
        self.assertEqual(escape("50% & #1 {a_b} $x$ ~^\\"),
                         "50\\% \\& \\#1 \\{a\\_b\\} \\$x\\$ \\textasciitilde{}\\textasciicircum{}\\textbackslash{}")
        thing = self.lexicon.add("tu", ["R&D"])
        sentence = self.text.add_sentence([UnknownWordToken("50%"), WordToken(thing.id)], "Fifty percent of R&D {really}.")
        latex = sentence_latex(self.language, sentence, None)
        self.assertIn("\\gla 50\\% tu //", latex)
        self.assertIn("\\glc ? R\\&D //", latex)
        self.assertIn("\\glft ‘Fifty percent of R\\&D \\{really\\}.’ //", latex)

    def test_invented_script_is_written_as_private_use_code_points(self):
        script, tengwar = self.invented_script()
        latex = sentence_latex(self.language, self.cats_saw(), tengwar)
        self.assertIn('\\gla \\symbol{"E000}\\symbol{"E001}\\symbol{"E002}\\symbol{"E004} '
                      '\\symbol{"E003}\\symbol{"E004}\\symbol{"E005}\\symbol{"E001}\\symbol{"E006}\\symbol{"E007}. //', latex)
        # The IPA lines stay as they are.
        self.assertIn("\\glb ʃat-i mira-nu //", latex)
        # The comment says to load the Script's exported font, by the family name it's exported with.
        self.assertIn("% The first line is in the Tengwar Script", latex)
        self.assertIn("Export Font", latex)
        self.assertIn("%   \\newfontfamily\\tengwarfont{Tengwar}", latex)
        self.assertIn("%   \\lingset{everygla=\\tengwarfont}", latex)
        script.export_font_name = "Quenya Sans"
        self.assertIn("%   \\newfontfamily\\quenyasansfont{Quenya Sans}", sentence_latex(self.language, self.cats_saw(), tengwar))

    def test_text_has_one_example_per_sentence(self):
        self.romanization()
        self.cats_saw()
        self.text.add_sentence([WordToken(self.cat.id, (self.singular.id,)), WordToken(self.see.id, (self.present.id, self.verb_singular.id))])
        self.text.add_sentence([PunctuationToken("…")])
        self.text.add_sentence([], "Nothing.")
        latex = text_latex(self.language, self.text)
        self.assertTrue(latex.startswith("% Interlinear Glosses of Story in Testish, exported from Wordweaver.\n"))
        self.assertEqual(latex.count("\\ex"), 4)
        self.assertEqual(latex.count("\\xe"), 4)
        self.assertEqual(latex.count("\\begingl"), 3)
        examples = latex.split("\\ex")[1:]
        self.assertIn("\\gla shati miranu. //", examples[0])
        self.assertIn("\\glc cat.\\textsc{sg} see.\\textsc{prs}.\\textsc{sg} //", examples[1])
        # A column with only punctuation has blank Morphemes and Glosses, which expex needs in braces.
        self.assertIn("\\gla … //\n\\glb {} //\n\\glc {} //", examples[2])
        self.assertEqual(examples[3], " ‘Nothing.’\n\\xe\n")

    @unittest.skipUnless(TEX_ENGINE, "needs XeLaTeX or LuaLaTeX with expex")
    def test_compiles_with_expex(self):
        # Slow: runs a real TeX engine over a whole Text.
        self.romanization()
        self.cats_saw()
        self.text.add_sentence([PunctuationToken("¿"), UnknownWordToken("50%"), WordToken(self.cat.id, (self.singular.id,)), PunctuationToken("?")],
                               "Half & half?")
        self.text.add_sentence([PunctuationToken("…")])
        self.text.add_sentence([], "Nothing.")
        _, tengwar = self.invented_script()
        body = text_latex(self.language, self.text) + "\n" + text_latex(self.language, self.text, tengwar)
        document = "\\documentclass{article}\n\\usepackage{fontspec}\n\\usepackage{expex}\n\\begin{document}\n" + body + "\\end{document}\n"
        assert TEX_ENGINE is not None
        with tempfile.TemporaryDirectory() as directory:
            with open(path.join(directory, "glosses.tex"), "w", encoding="utf-8") as f:
                f.write(document)
            result = subprocess.run([TEX_ENGINE, "-interaction=nonstopmode", "-halt-on-error", "glosses.tex"], cwd=directory,
                                    capture_output=True, text=True, timeout=300)
            self.assertEqual(result.returncode, 0, result.stdout[-3000:])
            self.assertTrue(path.exists(path.join(directory, "glosses.pdf")))

if __name__ == '__main__':
    unittest.main()
