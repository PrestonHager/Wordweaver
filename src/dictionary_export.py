# dictionary_export.py

"""Build a Language's printable dictionary as a pdf_document.Document, from its Lexicon to the Gloss Language.

The dictionary starts with a title page with the Language's name and description, then has up to two directions,
each starting on a new page:

- **Conlang to native language** lists every Entry with a Form, sorted by its spelling in the primary Orthography,
  under a heading for each first letter. Each Entry shows:

  - its spelling in the primary Orthography, as the headword, in bold,
  - its Form in IPA, between slashes,
  - its Part of Speech in italics, or its kind of Affix for an Affix without one,
  - its Definitions, numbered when there's more than one, each with its Glosses, technical terms, and description,
  - its Etymons, like "From Proto-Test /kata/ 'dog'".

- **Native language to conlang** is the index: every Gloss, sorted alphabetically, under a heading for each first
  letter, with the Entries it glosses after it, like "**dog** xa /ka/ noun; xata /kata/ noun".

Spellings sort in the primary Orthography's Collation Order, or in its Script's Grapheme order when it doesn't set one.

When the primary Orthography's Script has Glyphs, the headwords and letter headings are set in the Script's own font,
which is embedded in the PDF, so they show its Glyphs. Graphemes without a Glyph fall back to the IPA font.

A Language without an Orthography uses each Form as its headword and is sorted by it.
Unfinished Entries, which don't have a Form yet, are left out, since there's no word to print.

Tag and Part of Speech filters limit which Entries go in, in both directions (see DictionaryOptions).
"""

import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING

from lexicon import AffixType, Definition, Entry, EtymonKind
from orthography import Orthography
from pdf_document import Document, Heading, PageBreak, Paragraph, Run, descriptor_paragraphs
from senses import OMW_LANGUAGES

if TYPE_CHECKING:
    # The Project imports this module when it exports, so these are only for type checking.
    from descent import Descents
    from glyphs import Glyphs
    from wordweaver_project import Language

@dataclass(frozen=True)
class DictionaryOptions:
    """What goes in a dictionary: which directions, and which Entries.

    Empty filters let every Entry in. With Tags, an Entry needs at least one of them, and with Parts of Speech, it
    needs to be one of them. With both, it needs to pass both, so "nouns tagged animals" is a themed word list.
    """
    conlang_to_native: bool = True
    native_to_conlang: bool = True
    tag_ids: frozenset[int] = frozenset()
    part_of_speech_ids: frozenset[int] = frozenset()

    def __post_init__(self):
        if not (self.conlang_to_native or self.native_to_conlang):
            raise ValueError("A dictionary needs at least one direction")

    def includes(self, entry: Entry) -> bool:
        """Whether an Entry passes the filters."""
        if self.tag_ids and not self.tag_ids.intersection(entry.tag_ids):
            return False
        return not self.part_of_speech_ids or entry.part_of_speech_id in self.part_of_speech_ids

@dataclass(frozen=True)
class DictionaryEntry:
    """One Entry as the dictionary prints it."""
    entry: Entry
    headword: str
    # The heading the Entry goes under, like "Sh" for a digraph Grapheme.
    letter: str
    # Sorts it among the others: its spelling's Collation Order key, or its Form without an Orthography.
    sort_key: tuple = ()
    # Whether the headword is a spelling in the primary Orthography, so it's set in its Script's font, rather than the Form.
    spelled: bool = False

@dataclass(frozen=True)
class IndexLine:
    """One Gloss in the native-language index, with the Entries it glosses, in dictionary order."""
    gloss: str
    entries: tuple[DictionaryEntry, ...]
    # The heading is a letter of the Gloss Language, so it's never set in the Script's font.
    spelled = False

    @property
    def letter(self) -> str:
        """The heading it goes under, its first letter as a capital, ignoring accents."""
        first = _plain(self.gloss)[:1]
        return first.upper()

def headword_text(orthography: Orthography, entry: Entry) -> tuple[str, str, tuple, bool]:
    """Spell an Entry in an Orthography for the dictionary, as (headword, first Grapheme, sort key, spelled).

    `spelled` is False when the headword falls back to the Form, so it's set in the IPA font rather than the Script's.

    This is the one place dictionary spellings are set, so the headwords can change how they're written in one spot.
    """
    spelling = orthography.spell(entry)
    headword = spelling.text()
    # The heading is the first Grapheme, so a digraph like "sh" gets its own.
    graphemes = [g.text for g in spelling.graphemes if g.text]
    first = graphemes[0] if graphemes else headword[:1]
    if not headword:
        # Rules that write nothing, like an abjad's vowels on a word of only vowels, still need a headword.
        return str(entry.form), str(entry.form), orthography.collation_key(spelling), False
    return headword, first, orthography.collation_key(spelling), True

def dictionary_entries(language: "Language", options: DictionaryOptions = DictionaryOptions()) -> list[DictionaryEntry]:
    """Every Entry with a Form that passes the filters, with its headword, in the order the dictionary lists them.

    They're sorted by their spelling in the primary Orthography's Collation Order, then by the spelling ignoring case,
    then by Form, so Homophones stay together.
    """
    orthography = language.orthographies.primary
    entries = []
    for entry in language.lexicon:
        if entry.is_unfinished or not options.includes(entry):
            continue
        if orthography is None:
            headword = str(entry.form)
            first = entry.form.phonemes[0] if entry.form.phonemes else headword[:1]
            key: tuple = ()
            spelled = False
        else:
            headword, first, key, spelled = headword_text(orthography, entry)
        entries.append(DictionaryEntry(entry, headword, first[:1].upper() + first[1:], key, spelled))
    entries.sort(key=lambda e: (e.sort_key, e.headword.casefold(), str(e.entry.form), e.entry.id))
    return entries

def index_lines(entries: list[DictionaryEntry]) -> list[IndexLine]:
    """The native-language index for some dictionary Entries: each Gloss once, sorted alphabetically.

    Glosses that only differ by case are the same line. Glosses sort ignoring case and accents, so "éclair" sits
    with the e's. An Entry glossed the same way in two Definitions is listed once.
    """
    found: dict[str, tuple[str, list[DictionaryEntry]]] = {}
    for item in entries:
        for definition in item.entry.definitions:
            for gloss in definition.glosses:
                gloss = gloss.strip()
                if not gloss:
                    continue
                _, listed = found.setdefault(gloss.casefold(), (gloss, []))
                # An Entry with the same Gloss on two Definitions is listed once.
                if not any(other.entry is item.entry for other in listed):
                    listed.append(item)
    lines = [IndexLine(gloss, tuple(listed)) for gloss, listed in found.values()]
    lines.sort(key=lambda line: (_plain(line.gloss), line.gloss.casefold(), line.gloss))
    return lines

def gloss_language_name(code: str) -> str:
    """A Gloss Language's name, like English for en, or the code itself when there's no name for it."""
    if code.split("-")[0].casefold() == "en":
        return "English"
    found = OMW_LANGUAGES.get(code) or OMW_LANGUAGES.get(code.split("-")[0])
    return found[0] if found is not None else code

def build_dictionary(language: "Language", descents: "Descents | None" = None, glyphs: "Glyphs | None" = None,
                     options: DictionaryOptions = DictionaryOptions(), gloss_language: str = "en") -> Document:
    """Build a Language's dictionary as a Document, ready for pdf_document.render_pdf.

    :param descents: "Descents | None": The Project's Descents, to look up each Etymon's earlier Entry. Without them, Etymons are left out.
    :param glyphs: "Glyphs | None": The Project's Glyphs, to set spellings in the primary Orthography's Script's font.
        Without them, or when the Script has no Glyphs, spellings are set in the IPA font.
    :param options: DictionaryOptions: Which directions go in, and which Entries.
    :param gloss_language: str: The Project's Gloss Language, which names the native-language side, like "Testish–English".
    """
    document = Document(f"{language.name} Dictionary", author="")
    orthography = language.orthographies.primary
    font = document.add_script_font(glyphs, orthography.script) if glyphs is not None and orthography is not None else ""
    document.add(Heading(language.name, 0), Paragraph.plain("Dictionary", centred=True))
    if language.description:
        document.add(Paragraph.plain(language.description, centred=True))
    document.add(*descriptor_paragraphs(language.descriptors))
    document.add(PageBreak())
    entries = dictionary_entries(language, options)
    if not entries:
        filtered = options.tag_ids or options.part_of_speech_ids
        document.add(Paragraph.plain("No Entries with a Form match the filters." if filtered
                                     else "The Lexicon doesn't have any words with a Form yet."))
        return document
    native = gloss_language_name(gloss_language)
    if options.conlang_to_native:
        document.add(Heading(f"{language.name}–{native}", 1))
        _add_lettered(document, entries, lambda item: entry_paragraph(language, item, descents, font), font)
    if options.native_to_conlang:
        if options.conlang_to_native:
            document.add(PageBreak())
        document.add(Heading(f"{native}–{language.name}", 1))
        _add_lettered(document, index_lines(entries), lambda line: index_paragraph(language, line, font), font)
    return document

def _add_lettered(document: Document, items, paragraph, font: str = ""):
    # Each item's paragraph, with a heading whenever the first letter changes.
    letter = None
    for item in items:
        if item.letter.casefold() != (letter or "").casefold():
            letter = item.letter
            # Only spelled headwords' letters are in the Script's font. The index's letters are the Gloss Language's.
            document.add(Heading(letter, 2, font=font if item.spelled else ""))
        document.add(paragraph(item))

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

def index_paragraph(language: "Language", line: IndexLine, font: str = "") -> Paragraph:
    """One Gloss of the native-language index, like "dog xa /ka/ noun; xata /kata/ noun".

    :param font: str: The Document's font for the primary Orthography's Script, which spelled headwords are set in.
    """
    runs = [Run(line.gloss, bold=True)]
    spelled = language.orthographies.primary is not None
    for number, item in enumerate(line.entries):
        runs.append(Run(";" if number else ""))
        runs.append(Run(" "))
        runs.append(Run(item.headword, font=font if item.spelled else ""))
        if spelled:
            runs.append(Run(f" /{item.entry.form}/"))
        label = _label(language, item.entry)
        if label:
            runs.append(Run(f" {label}", italic=True))
    return Paragraph(tuple(run for run in runs if run.text), hanging_indent=True)

def _plain(text: str) -> str:
    # Text without case or accents, for sorting Glosses, so "Éa" sorts like "ea".
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))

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

__all__ = ["DictionaryEntry", "DictionaryOptions", "IndexLine", "build_dictionary", "dictionary_entries", "entry_paragraph",
           "gloss_language_name", "headword_text", "index_lines", "index_paragraph"]
