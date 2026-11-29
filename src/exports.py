# exports.py

"""Export a Language, or a Text, to files other apps can read (spec #25).

There's one function per export type, named ``export_<type>``. Each one:

- takes the Project, then what's exported (a Language or a Text), then its options as keyword arguments,
- reads the domain only through the public interfaces the UI uses, never the file format,
- returns the file's bytes, and also writes them to ``path`` when one is given,
- raises ValueError if what's exported isn't in the Project, and OSError if ``path`` can't be written.

The exports so far:

- ``export_lift``: a Language's Lexicon as LIFT 0.13 XML, the format SIL's tools like FieldWorks read.
- ``export_dictionary_pdf``: a Language's printable dictionary as PDF, in one or both directions and filtered by Tags or Parts of
  Speech, built by dictionary_export.py and rendered by pdf_document.py.
- ``export_grammar_sketch_pdf``: a Language's Grammar Sketch as PDF, with the sections and notes kept on the Language, built by
  grammar_sketch.py and rendered by pdf_document.py.
- ``export_interlinear_pdf``: a Text's Interlinear Glosses as PDF, all its Sentences or the ones picked, built by interlinear_pdf.py.

The Lexicon CSV (lexicon_csv.py) and Script Font (font_export.py) exports came first and live in their own modules.

This module doesn't use Qt, so it can be tested and used without the app.
"""

import re
import unicodedata
import uuid
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from collections.abc import Iterable
from typing import TYPE_CHECKING

from interlinear import PRIMARY, OrthographyChoice
from lexicon import AffixType, Definition, Entry, EtymonKind, MorphemeRole
from orthography import Orthography
from texts import Sentence, Text

if TYPE_CHECKING:
    from grammar import PartOfSpeech
    from tags import Tag
    from wordweaver_project import Language, Project

LIFT_VERSION = "0.13"
# The language subtag BCP 47 keeps for languages that don't have a code, which every conlang is.
UNCODED_LANGUAGE = "qaa"
# The BCP 47 variant for text in IPA, which is how a Form is written.
IPA_VARIANT = "fonipa"

# LIFT's etymology types for each kind of Etymon. "proto" and "borrowed" are the ones the LIFT standard names.
_ETYMOLOGY_TYPES = {
    EtymonKind.INHERITED: "proto",
    EtymonKind.LOANWORD: "borrowed",
    EtymonKind.CALQUE: "calque",
}
# FieldWorks' morph types, which LIFT keeps as a morph-type trait on the entry.
_MORPH_TYPES = {
    AffixType.PREFIX: "prefix",
    AffixType.SUFFIX: "suffix",
    AffixType.INFIX: "infix",
    AffixType.CIRCUMFIX: "circumfix",
}

def export_lift(project: "Project", language: "Language", path: str | Path | None=None) -> bytes:
    """Return a Language's Lexicon as LIFT 0.13 XML, encoded as UTF-8.

    - Each Entry is an ``entry``, in the Lexicon's order. Homophones stay separate entries.
    - Its Form is a ``pronunciation`` in IPA.
    - Its spelling in the primary Orthography is the ``lexical-unit``. Without a primary Orthography, or when the
      Orthography can't spell the whole Form, the lexical unit is the Form in IPA instead. An unfinished Entry has neither.
    - Each Definition is a ``sense``, so Polysemy gives several senses on one entry. Its Glosses are ``gloss``es in the
      Gloss Language, and its description is the sense's ``definition``.
    - The Entry's Part of Speech is the ``grammatical-info`` of each sense, since LIFT keeps it on senses.
    - Each Etymon is an ``etymology``: ``proto`` for inherited, ``borrowed`` for a Loanword, and ``calque`` for a Calque,
      with the source Language's name, the earlier Entry's Form, and its first Definition's Glosses.
      An Etymon whose earlier Entry was removed is left out, since there's nothing to say about it.
    - Roots and Affixes get FieldWorks' ``morph-type`` trait, and words are ``stem``s.

    Each entry's ``guid`` and each sense's ``id`` are made from the Language's UUID and the record's ID, so exporting
    again gives the same ones and other tools update the same entries. The entry's ``id`` is its record ID and guid.

    Text in the Language is tagged ``qaa-x-<name>`` for spellings and ``qaa-fonipa-x-<name>`` for Forms (see
    lift_writing_system). Spellings in a Script of your own are written as its Private Use code points, so they need
    the Script Font to show.

    :param path: str | Path | None: Where to also write the file, if anywhere.
    :raises ValueError: If the Language isn't in the Project.
    :raises OSError: If the file can't be written.
    """
    if language not in project.languages:
        raise ValueError(f"Language {language.id} isn't in this Project")
    gloss_language = project.gloss_language
    root = ET.Element("lift", version=LIFT_VERSION, producer=_producer())
    header = ET.SubElement(root, "header")
    _multitext(ET.SubElement(header, "description"), gloss_language, f"The Lexicon of {language.name}, exported from Wordweaver.")
    entries = list(language.lexicon)
    units = {entry.id: _lexical_unit(project, language, entry) for entry in entries}
    # LIFT numbers homographs, entries with the same lexical unit, with the order attribute, like FieldWorks does.
    homographs = Counter(unit for unit in units.values() if unit is not None)
    numbers: Counter[tuple[str, str]] = Counter()
    for entry in entries:
        unit = units[entry.id]
        attributes = {"id": f"{entry.id}_{_guid(language, 'entry', entry.id)}", "guid": str(_guid(language, "entry", entry.id))}
        if unit is not None and homographs[unit] > 1:
            numbers[unit] += 1
            attributes["order"] = str(numbers[unit])
        element = ET.SubElement(root, "entry", attributes)
        if unit is not None:
            _multitext(ET.SubElement(element, "lexical-unit"), *unit)
        if entry.form:
            _multitext(ET.SubElement(element, "pronunciation"), lift_writing_system(project, language, ipa=True), str(entry.form))
        ET.SubElement(element, "trait", name="morph-type", value=_morph_type(entry))
        part_of_speech = language.grammar.get_part_of_speech(entry.part_of_speech_id) if entry.part_of_speech_id is not None else None
        for definition in entry.definitions:
            _sense(element, language, definition, gloss_language, part_of_speech.name if part_of_speech is not None else None)
        for etymon in entry.etymons:
            found = project.descents.earlier_entry(etymon)
            if found is None:
                continue
            source_language, earlier = found
            etymology = ET.SubElement(element, "etymology", type=_ETYMOLOGY_TYPES[etymon.kind], source=source_language.name)
            if earlier.form:
                _form(etymology, "form", lift_writing_system(project, source_language, ipa=True), str(earlier.form))
            for gloss in earlier.definitions[0].glosses if earlier.definitions else ():
                _form(etymology, "gloss", gloss_language, gloss)
    ET.indent(root)
    data = ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    if path is not None:
        Path(path).write_bytes(data)
    return data

def export_dictionary_pdf(project: "Project", language: "Language", path: str | Path | None=None, *, conlang_to_native: bool=True,
                          native_to_conlang: bool=True, tags: "Iterable[Tag]"=(), parts_of_speech: "Iterable[PartOfSpeech]"=()) -> bytes:
    """Return a Language's printable dictionary as a PDF, and write it to `path` too when one is given. See dictionary_export.

    :param conlang_to_native: bool: Whether the Entries go in, sorted by their spelling in the primary Orthography's Collation Order.
    :param native_to_conlang: bool: Whether the native-language index goes in, sorted by Gloss.
    :param tags: Only Entries with at least one of these Tags go in, in both directions. Empty lets every Entry in.
    :param parts_of_speech: Only Entries with one of these Parts of Speech go in, in both directions. Empty lets every Entry in.
    :raises ValueError: If the Language isn't in the Project, or both directions are left out.
    :raises OSError: If the file can't be written.
    """
    contents = project.export_dictionary_pdf(language, conlang_to_native=conlang_to_native, native_to_conlang=native_to_conlang,
                                             tags=tags, parts_of_speech=parts_of_speech)
    if path is not None:
        Path(path).write_bytes(contents)
    return contents

def export_grammar_sketch_pdf(project: "Project", language: "Language", path: str | Path | None=None) -> bytes:
    """Return a Language's Grammar Sketch as a PDF, and write it to `path` too when one is given. See grammar_sketch.

    Which sections it has, and their notes, are the Language's ``grammar_sketch`` settings.

    :raises ValueError: If the Language isn't in the Project.
    :raises OSError: If the file can't be written.
    """
    contents = project.export_grammar_sketch_pdf(language)
    if path is not None:
        Path(path).write_bytes(contents)
    return contents

def export_interlinear_pdf(project: "Project", language: "Language", text: Text, sentences: Iterable[Sentence] | None=None,
                           orthography: Orthography | OrthographyChoice | None=PRIMARY, path: str | Path | None=None) -> bytes:
    """Return a Text's Interlinear Glosses as a PDF, and write it to `path` too when one is given. See interlinear_pdf.

    Each Sentence is a numbered example with its spelling, Form, Morphemes, and Glosses lined up word by word, then its
    free translation. The bundled IPA font is embedded in it, and so is the Script's font when the first line is spelled in one with Glyphs.

    :param sentences: The Sentences to put in, or None for the whole Text. They're always in the Text's order.
    :param orthography: What the first line is spelled in: the primary Orthography by default, or IPA for None.
    :raises ValueError: If the Language isn't in the Project, the Text isn't the Language's, or a Sentence isn't in the Text.
    :raises OSError: If the file can't be written.
    """
    if language not in project.languages:
        raise ValueError(f"Language {language.id} isn't in this Project")
    # ReportLab is only loaded once a PDF is exported.
    from interlinear_pdf import build_interlinear
    from pdf_document import render_pdf
    contents = render_pdf(build_interlinear(language, text, sentences, orthography, project.glyphs))
    if path is not None:
        Path(path).write_bytes(contents)
    return contents

def lift_writing_system(project: "Project", language: "Language", ipa: bool=False) -> str:
    """The BCP 47 tag LIFT marks a Language's text with, like ``qaa-x-proto`` for spellings or ``qaa-fonipa-x-proto`` for Forms.

    ``qaa`` is BCP 47's code for a language without one, and the private use part is the Language's name in plain
    letters and digits, cut to 8. If another Language in the Project would get the same tag, both add their record ID,
    like ``qaa-x-proto-1f``, so an etymology never mixes up two Languages.
    """
    name = _name_subtag(language)
    if any(other is not language and _name_subtag(other) == name for other in project.languages):
        name = f"{name}-{_base36(language.id)}"
    return f"{UNCODED_LANGUAGE}-{IPA_VARIANT}-x-{name}" if ipa else f"{UNCODED_LANGUAGE}-x-{name}"

def _lexical_unit(project: "Project", language: "Language", entry: Entry) -> tuple[str, str] | None:
    # The writing system and text of the entry's headword: the primary spelling when it's whole, or else the Form.
    if entry.is_unfinished:
        return None
    orthography = language.orthographies.primary
    if orthography is not None:
        spelling = orthography.spell(entry)
        text = spelling.text()
        if spelling.is_complete and text:
            return lift_writing_system(project, language), text
    return lift_writing_system(project, language, ipa=True), str(entry.form)

def _sense(entry_element: ET.Element, language: "Language", definition: Definition, gloss_language: str, part_of_speech: str | None):
    sense = ET.SubElement(entry_element, "sense", id=str(_guid(language, "definition", definition.id)))
    if part_of_speech is not None:
        ET.SubElement(sense, "grammatical-info", value=part_of_speech)
    for gloss in definition.glosses:
        _form(sense, "gloss", gloss_language, gloss)
    if definition.description:
        _multitext(ET.SubElement(sense, "definition"), gloss_language, definition.description)

def _morph_type(entry: Entry) -> str:
    if entry.morpheme_role is MorphemeRole.ROOT:
        return "root"
    if entry.morpheme_role is MorphemeRole.AFFIX and entry.affix_type is not None:
        return _MORPH_TYPES[entry.affix_type]
    return "stem"

def _guid(language: "Language", kind: str, record_id: int) -> uuid.UUID:
    # Record IDs are only unique in one Project, so they're named under the Language's own random UUID.
    return uuid.uuid5(language.uuid, f"{kind}/{record_id}")

def _multitext(parent: ET.Element, lang: str, text: str):
    # A multitext element with one form, like a lexical unit or a definition.
    _form(parent, "form", lang, text)

def _form(parent: ET.Element, tag: str, lang: str, text: str):
    element = ET.SubElement(parent, tag, lang=lang)
    ET.SubElement(element, "text").text = text

def _name_subtag(language: "Language") -> str:
    # Accents come off, so "Ŋárë" gives "are", and a name with no plain letters falls back to "lang" and its ID.
    plain = unicodedata.normalize("NFKD", language.name).lower()
    name = re.sub(r"[^a-z0-9]", "", plain)[:8]
    return name or f"lang{_base36(language.id)}"[:8]

def _base36(number: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        number, digit = divmod(number, 36)
        out = digits[digit] + out
        if not number:
            return out

def _producer() -> str:
    try:
        version = (Path(__file__).parent / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "Wordweaver"
    return f"Wordweaver {version}"

__all__ = ["IPA_VARIANT", "LIFT_VERSION", "UNCODED_LANGUAGE", "export_dictionary_pdf", "export_grammar_sketch_pdf", "export_interlinear_pdf", "export_lift",
           "lift_writing_system"]
