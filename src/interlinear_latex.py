# interlinear_latex.py
#
# Interlinear Glosses as LaTeX, to paste into a paper. Each Sentence is one numbered `expex` example:
#
#     \ex
#     \begingl
#     \gla shati miranu. //
#     \glb ʃat-i mira-nu //
#     \glc cat-\textsc{pl} see-\textsc{pst}.\textsc{pl} //
#     \glft ‘The cats saw.’ //
#     \endgl
#     \xe
#
# The lines come from interlinear.py, so they match what the Interlinear Gloss view shows.
#
# Why `expex` and not `gb4e`: expex takes any number of gloss lines and puts the free translation inside the same block
# with \glft, so it stays on its own line under the words. gb4e makes ^ and _ active characters, which clashes with other
# packages and with IPA typed straight into the file unless you remember \noautomath, and needs a different command for
# each number of lines (\gll, \glll). expex is also still maintained, while gb4e hasn't changed in years.
#
# - Grammatical glosses, the all-capital pieces like PST and the Language's Value abbreviations, are set in small caps with
#   \textsc, lowercased the way the Leipzig rules print them. A person number in front, like the 3 in 3SG, stays as it is.
# - LaTeX's special characters in Forms, Glosses, and the translation are escaped, so the output always compiles.
# - Graphemes at Private Use code points, the usual case for an invented Script, are written as \symbol{"E000}, since
#   they'd be invisible in an editor, and a comment at the top says to load the Script's exported font for the first line.
# - The IPA lines need a Unicode engine, so the comment at the top says to use XeLaTeX or LuaLaTeX.

import re
from typing import TYPE_CHECKING

from interlinear import PRIMARY, InterlinearGloss, OrthographyChoice, abbreviation, interlinear_gloss
from orthography import Orthography
from texts import Sentence, Text
from writing import Script, is_private_use

if TYPE_CHECKING:
    from wordweaver_project import Language

# How LaTeX's special characters are written. Angle brackets get commands too, since some font encodings print < as ¡.
_ESCAPES = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "#": r"\#",
    "$": r"\$",
    "%": r"\%",
    "&": r"\&",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
}
# What splits a Gloss into pieces: hyphens between Morphemes, periods between fused Values, a backslash before a Root change,
# angle brackets around an infix, and = for a clitic.
_GLOSS_SEPARATORS = re.compile(r"([-.=\\<>])")
# A grammatical gloss: capitals and digits, with at least one capital, like PST or 3SG.
_GRAMMATICAL = re.compile(r"(\d*)([A-Z][A-Z0-9]*)")

def escape(text: str) -> str:
    """Write text so LaTeX prints it as it is: special characters escaped, and Private Use code points as \\symbol{"E000}."""
    pieces = []
    for c in text:
        if c in _ESCAPES:
            pieces.append(_ESCAPES[c])
        elif is_private_use(ord(c)):
            pieces.append(f'\\symbol{{"{ord(c):04X}}}')
        else:
            pieces.append(c)
    return "".join(pieces)

def gloss_latex(gloss: str, abbreviations: frozenset[str] = frozenset()) -> str:
    """A Gloss line's word in LaTeX, with its grammatical glosses in small caps, like cat-\\textsc{pl}.

    :param abbreviations: More pieces to set in small caps, like the Language's Value abbreviations that aren't all capitals.
    """
    out = []
    for piece in _GLOSS_SEPARATORS.split(gloss):
        match = _GRAMMATICAL.fullmatch(piece)
        if piece in abbreviations:
            out.append(f"\\textsc{{{escape(piece.lower())}}}")
        elif match is not None:
            out.append(f"{match.group(1)}\\textsc{{{match.group(2).lower()}}}")
        else:
            out.append(escape(piece))
    return "".join(out)

def example_latex(gloss: InterlinearGloss, abbreviations: frozenset[str] = frozenset()) -> str:
    """One Sentence's Interlinear Gloss as an expex example, from \\ex to \\xe."""
    if not gloss.words:
        return f"\\ex {escape(gloss.translation_line)}\n\\xe\n" if gloss.translation else "\\ex\n\\xe\n"
    lines = ["\\ex", "\\begingl",
             _gloss_line("gla", [escape(w.text) for w in gloss.words]),
             _gloss_line("glb", [escape(w.morphemes) for w in gloss.words]),
             _gloss_line("glc", [gloss_latex(w.gloss, abbreviations) for w in gloss.words])]
    if gloss.translation:
        lines.append(f"\\glft {escape(gloss.translation_line)} //")
    lines += ["\\endgl", "\\xe"]
    return "\n".join(lines) + "\n"

def sentence_latex(language: "Language", sentence: Sentence, orthography: Orthography | OrthographyChoice | None = PRIMARY) -> str:
    """A Sentence's Interlinear Gloss as LaTeX, with the comment that says how to compile it on top.

    :param orthography: What the first line is spelled in, like in interlinear_gloss.
    """
    gloss = interlinear_gloss(language, sentence, orthography)
    return _document(language, [gloss], f"An Interlinear Gloss in {language.name}")

def text_latex(language: "Language", text: Text, orthography: Orthography | OrthographyChoice | None = PRIMARY) -> str:
    """A Text's Interlinear Glosses as LaTeX, one expex example per Sentence, with the comment that says how to compile them on top.

    :param orthography: What the first line is spelled in, like in interlinear_gloss.
    """
    glosses = [interlinear_gloss(language, sentence, orthography) for sentence in text]
    return _document(language, glosses, f"Interlinear Glosses of {text.name} in {language.name}")

def value_abbreviations(language: "Language") -> frozenset[str]:
    """Every Value's abbreviation as a Gloss shows it, so even ones that aren't all capitals are set in small caps."""
    return frozenset(abbreviation(v) for category in language.grammar.categories for v in category.values)

def font_command(script: Script) -> str:
    """The name of the fontspec command the comment suggests for a Script's font, like \\tengwarfont."""
    letters = "".join(c for c in script.export_font_family if c.isascii() and c.isalpha()).lower()
    return f"\\{letters or 'script'}font"

def _gloss_line(command: str, words: list[str]) -> str:
    return f"\\{command} " + " ".join(_word(w) for w in words) + " //"

def _word(word: str) -> str:
    # expex splits lines into words at spaces, so a blank word, or one with a space or something expex might read
    # as the end of the line or an option, goes in braces.
    if not word or " " in word or "/" in word or word.startswith("["):
        return f"{{{word}}}"
    return word

def _document(language: "Language", glosses: list[InterlinearGloss], title: str) -> str:
    header = [f"% {title}, exported from Wordweaver.",
              "% Put \\usepackage{expex} in your preamble. The IPA needs a Unicode engine, so compile with XeLaTeX or LuaLaTeX,",
              "% using a font with IPA, like Charis SIL or Doulos SIL."]
    scripts = []
    for gloss in glosses:
        script = gloss.orthography.script if gloss.orthography is not None else None
        if script is not None and script not in scripts and any(is_private_use(ord(c)) for w in gloss.words for c in w.text):
            scripts.append(script)
    for script in scripts:
        header += [f"% The first line is in the {script.name} Script, whose Graphemes are Private Use code points written like \\symbol{{\"E000}}.",
                   "% Export its font from the Scripts page with Export Font, install it, and load it for the first line:",
                   "%   \\usepackage{fontspec}",
                   f"%   \\newfontfamily{font_command(script)}{{{script.export_font_family}}}",
                   f"%   \\lingset{{everygla={font_command(script)}}}"]
    abbreviations = value_abbreviations(language)
    return "\n".join(header) + "\n\n" + "\n".join(example_latex(g, abbreviations) for g in glosses)

__all__ = ["escape", "example_latex", "font_command", "gloss_latex", "sentence_latex", "text_latex", "value_abbreviations"]
