# grammar_sketch_orthographies.py

"""The Grammar Sketch's Writing part: each of a Language's Orthographies, with a spelling table and its conventions.

It's one section in grammar_sketch's registry, so it can be turned on or off and hold notes like the others.
Spellings are set in each Script's own font, so an invented Script shows its Glyphs.
"""

from conventions import Capitalization, Conventions, WordBreak
from grammar_sketch import SketchContext, SketchSection, register_section
from orthography import Orthography, SpellingUnit, WritingSystemType
from pdf_document import Block, Cell, Heading, Paragraph, Run, Table

_KINDS = {
    WritingSystemType.ALPHABET: "an alphabet",
    WritingSystemType.ABJAD: "an abjad",
    WritingSystemType.ABUGIDA: "an abugida",
    WritingSystemType.SYLLABARY: "a syllabary",
    WritingSystemType.LOGOGRAPHY: "a logography",
    WritingSystemType.FEATURAL: "a featural writing system",
}

# How many words written with an Entry-level Spelling Rule, like Logograms, each Orthography lists at most.
ENTRY_SPELLINGS = 20

def orthographies(context: SketchContext) -> list[Block]:
    """Each Orthography, the primary one first: what kind it is and its Script, a spelling table of its Spelling Rules,
    the words it writes with Entry-level rules, and its capitalization, word break, and punctuation conventions."""
    language = context.language
    found = language.orthographies.by_primary()
    if not found:
        return [Paragraph.plain(f"{language.name} has no Orthographies yet.")]
    blocks: list[Block] = []
    for orthography in found:
        blocks += _orthography(context, orthography, orthography is language.orthographies.primary)
    return blocks

def _orthography(context: SketchContext, orthography: Orthography, primary: bool) -> list[Block]:
    font = context.script_font(orthography.script)
    kind = _KINDS[orthography.writing_system_type]
    about = f"{orthography.name} is {kind} written in the {orthography.script.name} Script."
    if primary:
        about += " It's the primary Orthography, which the rest of this Grammar Sketch spells words in."
    blocks: list[Block] = [Heading(orthography.name, 3), Paragraph.plain(about)]
    blocks.append(spelling_table(orthography, font) or Paragraph.plain(f"{orthography.name} has no Spelling Rules yet."))
    blocks += _entry_spellings(context, orthography, font)
    blocks += conventions_blocks(orthography.conventions, font)
    return blocks

def spelling_table(orthography: Orthography, font: str = "") -> Table | None:
    """The Orthography's Spelling Rules in order as a Table of the sounds, how they're written, and where, or None if it has none.

    Spellings are set in `font`. A Unit column is added when any rule spells a Syllable or a Vowel Mark, and broken rules,
    which spell nothing, are left out.
    """
    rules = [rule for rule in orthography.rules if not orthography.is_broken(rule)]
    if not rules:
        return None
    units = any(rule.unit is not SpellingUnit.PHONEMES for rule in rules)
    header: tuple[Cell, ...] = ("Sounds", "Written", "Where") + (("Unit",) if units else ())
    rows = []
    for rule in rules:
        text = "".join(g.text or "" for g in orthography.graphemes_of(rule) if g is not None)
        if text:
            written: Cell = Run(text, font=font)
        else:
            written = "(inherent vowel)" if rule.unit is SpellingUnit.VOWEL_MARK else "(not written)"
        where = str(rule.context) if not rule.context.is_empty else "everywhere"
        rows.append((f"/{rule.notation}/", written, where) + ((str(rule.unit),) if units else ()))
    return Table((header,) + tuple(rows))

def _entry_spellings(context: SketchContext, orthography: Orthography, font: str) -> list[Block]:
    # The words an Entry-level rule writes, like Logograms, as their Form, meaning, and spelling.
    lexicon = context.language.lexicon
    rows = []
    for rule in orthography.entry_rules:
        entry = lexicon.get(rule.entry_id)
        if entry is None or orthography.is_broken(rule):
            continue
        text = "".join(g.text or "" for g in orthography.graphemes_of(rule) if g is not None)
        rows.append((f"/{entry.form}/", "; ".join(entry.glosses), Run(text, font=font)))
    if not rows:
        return []
    blocks: list[Block] = [Paragraph.plain("These words are written whole, with Graphemes of their own:"),
                           Table((("Word", "Meaning", "Written"),) + tuple(rows[:ENTRY_SPELLINGS]))]
    if len(rows) > ENTRY_SPELLINGS:
        blocks.append(Paragraph.plain(f"And {len(rows) - ENTRY_SPELLINGS} more."))
    return blocks

def conventions_blocks(conventions: Conventions, font: str = "") -> list[Block]:
    """An Orthography's capitalization and word break conventions as sentences, and its punctuation as a Table if it has any.
    Graphemes are set in `font`."""
    paragraphs: list[Block] = []
    if conventions.capitalization is Capitalization.SENTENCE_START:
        if conventions.has_case:
            paragraphs.append(Paragraph.plain("Capitalization: the first word of a Sentence starts with a capital."))
        else:
            paragraphs.append(Paragraph.plain(f"Capitalization: the {conventions.script.name} Script has no capitals, so nothing is capitalized."))
    else:
        paragraphs.append(Paragraph.plain("Capitalization: none, so Sentences don't start with a capital."))
    separator = conventions.separator
    if conventions.word_break is WordBreak.NONE:
        paragraphs.append(Paragraph.plain("Word breaks: words are written together, with nothing between them."))
    elif conventions.word_break is WordBreak.SEPARATOR and separator is not None and separator.text:
        paragraphs.append(Paragraph((Run("Word breaks: words are separated by "), Run(separator.text, font=font), Run(f" ({separator.name})."))))
    else:
        paragraphs.append(Paragraph.plain("Word breaks: words are separated by a space."))
    marks = []
    for mark in conventions.marks:
        graphemes = conventions.punctuation_graphemes(mark)
        if any(g is None for g in graphemes):
            continue
        text = "".join(g.text or "" for g in graphemes if g is not None)
        marks.append((mark, Run(text, font=font) if text else "(left out)"))
    if marks:
        paragraphs += [Paragraph.plain("Punctuation is written like this:"), Table((("Mark", "Written"),) + tuple(marks))]
    return paragraphs

WRITING = "Writing"
register_section(SketchSection("orthographies", "Orthographies", WRITING, 300, orthographies))

__all__ = ["ENTRY_SPELLINGS", "WRITING", "conventions_blocks", "orthographies", "spelling_table"]
