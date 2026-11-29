# dictionary_export.py

"""Build a Language's printable dictionary as a pdf_document.Document, from its Lexicon to the Gloss Language.

The dictionary starts with a title page with the Language's name and description, then lists every Entry with a Form,
sorted by its spelling in the primary Orthography, under a heading for each first letter. Each Entry shows:

- its spelling in the primary Orthography, as the headword, in bold,
- its Form in IPA, between slashes,
- its Part of Speech in italics, or its kind of Affix for an Affix without one,
- its Definitions, numbered when there's more than one, each with its Glosses, technical terms, and description,
- its Etymons, like "From Proto-Test /kata/ 'dog'".

When the primary Orthography's Script has Glyphs, the headwords and letter headings are set in the Script's own font,
which is embedded in the PDF, so they show its Glyphs. Graphemes without a Glyph fall back to the IPA font.

A Language without an Orthography uses each Form as its headword and is sorted by it.
Unfinished Entries, which don't have a Form yet, are left out, since there's no word to print.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from lexicon import AffixType, Definition, Entry, EtymonKind
from pdf_document import Document, Heading, PageBreak, Paragraph, Run

if TYPE_CHECKING:
    # The Project imports this module when it exports, so these are only for type checking.
    from descent import Descents
    from glyphs import Glyphs
    from wordweaver_project import Language

@dataclass(frozen=True)
class DictionaryEntry:
    """One Entry as the dictionary prints it."""
    entry: Entry
    headword: str
    # The heading the Entry goes under, like "Sh" for a digraph Grapheme.
    letter: str
    # Whether the headword is a spelling in the primary Orthography, so it's set in its Script's font, rather than the Form.
    spelled: bool = False

def dictionary_entries(language: "Language") -> list[DictionaryEntry]:
    """Every Entry with a Form, with its headword, in the order the dictionary lists them.

    They're sorted by their spelling in the primary Orthography, ignoring case, then by Form, so Homophones stay together.
    """
    orthography = language.orthographies.primary
    entries = []
    for entry in language.lexicon:
        if entry.is_unfinished:
            continue
        spelled = orthography is not None
        if orthography is None:
            headword = str(entry.form)
            first = entry.form.phonemes[0] if entry.form.phonemes else headword[:1]
        else:
            spelling = orthography.spell(entry)
            headword = spelling.text()
            # The heading is the first Grapheme, so a digraph like "sh" gets its own.
            graphemes = [g.text for g in spelling.graphemes if g.text]
            first = graphemes[0] if graphemes else headword[:1]
            if not headword:
                # Rules that write nothing, like an abjad's vowels on a word of only vowels, still need a headword.
                headword = first = str(entry.form)
                spelled = False
        entries.append(DictionaryEntry(entry, headword, first[:1].upper() + first[1:], spelled))
    entries.sort(key=lambda e: (e.headword.casefold(), str(e.entry.form), e.entry.id))
    return entries

def build_dictionary(language: "Language", descents: "Descents | None" = None, glyphs: "Glyphs | None" = None) -> Document:
    """Build a Language's dictionary as a Document, ready for pdf_document.render_pdf.

    :param descents: "Descents | None": The Project's Descents, to look up each Etymon's earlier Entry. Without them, Etymons are left out.
    :param glyphs: "Glyphs | None": The Project's Glyphs, to set spellings in the primary Orthography's Script's font.
        Without them, or when the Script has no Glyphs, spellings are set in the IPA font.
    """
    document = Document(f"{language.name} Dictionary", author="")
    orthography = language.orthographies.primary
    font = document.add_script_font(glyphs, orthography.script) if glyphs is not None and orthography is not None else ""
    document.add(Heading(language.name, 0), Paragraph.plain("Dictionary", centred=True))
    if language.description:
        document.add(Paragraph.plain(language.description, centred=True))
    document.add(PageBreak())
    entries = dictionary_entries(language)
    if not entries:
        document.add(Paragraph.plain("The Lexicon doesn't have any words with a Form yet."))
        return document
    letter = None
    for item in entries:
        if item.letter.casefold() != (letter or "").casefold():
            letter = item.letter
            document.add(Heading(letter, 1, font=font if item.spelled else ""))
        document.add(entry_paragraph(language, item, descents, font))
    return document

def entry_paragraph(language: "Language", item: DictionaryEntry, descents: "Descents | None" = None, font: str = "") -> Paragraph:
    """One Entry as a dictionary paragraph, with a hanging indent so the headword stands out.

    :param font: str: The Document's font for the primary Orthography's Script, which a spelled headword is set in.
    """
    entry = item.entry
    runs = [Run(item.headword, bold=True, font=font if item.spelled else "")]
    # Without an Orthography the headword is the Form already, so it isn't repeated.
    if language.orthographies.primary is not None:
        runs.append(Run(f" /{entry.form}/"))
    label = _label(language, entry)
    if label:
        runs.append(Run(f" {label}", italic=True))
    definitions = entry.definitions
    for number, definition in enumerate(definitions, start=1):
        text = _definition_text(definition)
        if not text:
            continue
        runs.append(Run(f" {number}." if len(definitions) > 1 else ""))
        runs.append(Run(f" {text}"))
    if descents is not None:
        for etymon in entry.etymons:
            found = descents.earlier_entry(etymon)
            if found is None:
                # The earlier Entry was removed, so there's nothing to say where the word came from.
                continue
            source, earlier = found
            how = "From" if etymon.kind is EtymonKind.INHERITED else f"{etymon.kind} from"
            glosses = "; ".join(earlier.glosses)
            runs.append(Run(f" {how} {source.name} /{earlier.form}/" + (f" ‘{glosses}’" if glosses else "") + "."))
    return Paragraph(tuple(run for run in runs if run.text), hanging_indent=True)

def _label(language: "Language", entry: Entry) -> str:
    part_of_speech = language.grammar.part_of_speech_of(entry)
    if part_of_speech is not None:
        return part_of_speech.name
    affix_type: AffixType | None = entry.affix_type
    return str(affix_type).lower() if affix_type is not None else ""

def _definition_text(definition: Definition) -> str:
    # Like "water; river water (mass noun). Fresh water from a spring."
    text = "; ".join(definition.glosses)
    if definition.terms:
        terms = f"({', '.join(definition.terms)})"
        text = f"{text} {terms}" if text else terms
    if definition.description:
        text = f"{text}. {definition.description}" if text else definition.description
    if text and not text.endswith((".", "!", "?")):
        text += "."
    return text

__all__ = ["DictionaryEntry", "build_dictionary", "dictionary_entries", "entry_paragraph"]
