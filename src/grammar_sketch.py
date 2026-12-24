# grammar_sketch.py

"""Build a Language's Grammar Sketch as a pdf_document.Document: a readable write-up of the Language, made for export.

The Sketch starts with a title page with the Language's name and description, then has a fixed list of sections, grouped
into parts like "Sound System". Each section can be turned on or off, and each holds free-text notes, which go right under
its heading, before what's generated from the domain. Both are kept on the Language, in its GrammarSketchSettings.

The sound-system sections are:

- Phoneme Inventory: the consonants and vowels laid out as IPA charts, and any sounds the charts don't have.
- Phoneme Classes: every Class with Phonemes in it, with its label.
- Allophone Rules: each rule, as the Phoneme, its Allophone, and where it applies.
- Suprasegmentals: Stress and where it falls, Tone, and Length.
- Phonotactics: the Syllable Structures and Phonotactic Constraints, with example words.

The Grammar's sections, in grammar_sketch_grammar.py, are the Grammatical Categories, the Word Order and Morphological Type,
and sample Paradigms. The Writing part, in grammar_sketch_orthographies.py, has each Orthography with its spelling table.
The History part, with the Language's Descent and its Borrowings, is in sketch_history.py.

Adding a section
----------------

Every section is a SketchSection in the SECTIONS registry, which is sorted by ``order``. To add one:

1. Write a builder, a function that takes a SketchContext and returns the section's blocks (headings at level 3 and below,
   paragraphs, and tables). It reads the domain through its public interfaces only. Return a short paragraph when
   there's nothing to show, like "Testish has no Allophone Rules yet.", so the reader knows the section isn't missing.
2. Register it with ``register_section(SketchSection(key, title, part, order, builder))``, in this module or its own.
   The key is saved in the Project file, so pick one for good and never reuse it. The order picks its place:
   the sound system is 100-199, the Grammar 200-299, the Orthographies 300-399, and the history 400-499.
   Sections in the same part go under one level 1 heading, with their own titles at level 2.

That's all: the export dialog lists every registered section, and the Language saves its choice and notes by key, so
there's nothing to change in the file format. Sections a file has settings for but this version doesn't know are kept.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ipa3.ipachar import IPAConsonant, IPAVowel

from pdf_document import Block, Document, Heading, PageBreak, Paragraph, Run, Table, descriptor_paragraphs
from phonology import ipa_char
from phonology_const import BACKNESS, HEIGHTS, MANNERS, PLACES, PULMONIC_CONSONANTS, VOWELS
from phonotactics import PhonotacticConstraint, StressRule, Syllable, write_syllables

if TYPE_CHECKING:
    # The Project imports this module for the Language's settings, so these are only for type checking.
    from wordweaver_project import Language, Project
    from writing import Script

class GrammarSketchSettings:
    """Which Grammar Sketch sections are turned on, and each one's notes, kept on a Language by section key.

    Every section starts on with no notes, which is how a Language from a file saved before the Sketch loads.
    Keys don't have to be registered sections, so the settings of a section from a newer version are kept.
    """

    def __init__(self):
        self._off: set[str] = set()
        self._notes: dict[str, str] = {}

    def is_included(self, key: str) -> bool:
        """Whether the section goes in the Sketch."""
        return key not in self._off

    def set_included(self, key: str, included: bool):
        if included:
            self._off.discard(key)
        else:
            self._off.add(key)

    def notes(self, key: str) -> str:
        """The section's notes, or "" if it has none."""
        return self._notes.get(key, "")

    def set_notes(self, key: str, notes: str):
        """Set the section's notes. Blank lines around them are dropped, and blank notes remove them."""
        notes = notes.strip()
        if notes:
            self._notes[key] = notes
        else:
            self._notes.pop(key, None)

    def changed(self) -> list[tuple[str, bool, str]]:
        """Every section that's turned off or has notes, as (key, included, notes), sorted by key. It's what the file saves."""
        return [(key, self.is_included(key), self.notes(key)) for key in sorted(self._off | self._notes.keys())]

    def __eq__(self, other: object) -> bool:
        return isinstance(other, GrammarSketchSettings) and self.changed() == other.changed()

    def __repr__(self) -> str:
        return f"<GrammarSketchSettings {self.changed()}>"

@dataclass(frozen=True)
class SketchContext:
    """What a section's builder reads: the Project, for things across Languages like Descents, and the Language.

    The Document is the one the Sketch is being built in, so a section can add a Script's font to it with script_font.
    """
    project: "Project"
    language: "Language"
    document: Document | None = None

    def script_font(self, script: "Script") -> str:
        """Add a Script's exported font to the Document, and give back its name for Runs and Table cells.

        It's "" when the Script has no Glyphs, or there's no Document, so its text is set in the IPA font.
        """
        if self.document is None:
            return ""
        return self.document.add_script_font(self.project.glyphs, script)

@dataclass(frozen=True)
class SketchSection:
    """One section of the Grammar Sketch. See the module's docstring for how to add one."""
    # Saved in the Project file with the section's choice and notes, so it never changes.
    key: str
    title: str
    # The part it goes under, like "Sound System".
    part: str
    # Where it goes. Sections are listed by this, lowest first.
    order: int
    build: Callable[[SketchContext], list[Block]]

SECTIONS: list[SketchSection] = []

def register_section(section: SketchSection) -> SketchSection:
    """Add a section to the Grammar Sketch, in its place by `order`.

    :raises ValueError: If another section has its key or its order.
    """
    for other in SECTIONS:
        if other.key == section.key:
            raise ValueError(f"There's already a Grammar Sketch section with the key {section.key!r}")
        if other.order == section.order:
            raise ValueError(f"The Grammar Sketch sections {other.key!r} and {section.key!r} both have the order {section.order}")
    SECTIONS.append(section)
    SECTIONS.sort(key=lambda s: s.order)
    return section

def section(key: str) -> SketchSection:
    """The registered section with a key.

    :raises KeyError: If there isn't one.
    """
    for registered in SECTIONS:
        if registered.key == key:
            return registered
    raise KeyError(key)

def build_grammar_sketch(project: "Project", language: "Language") -> Document:
    """Build a Language's Grammar Sketch as a Document, ready for pdf_document.render_pdf, with the sections it has turned on."""
    settings = language.grammar_sketch
    document = Document(f"{language.name} Grammar Sketch")
    context = SketchContext(project, language, document)
    document.add(Heading(language.name, 0), Paragraph.plain("A Grammar Sketch", centred=True))
    if language.description:
        document.add(Paragraph.plain(language.description, centred=True))
    document.add(*descriptor_paragraphs(language.descriptors))
    document.add(PageBreak())
    included = [s for s in SECTIONS if settings.is_included(s.key)]
    if not included:
        document.add(Paragraph.plain("Every section of this Grammar Sketch is turned off."))
        return document
    part = None
    for item in included:
        if item.part != part:
            part = item.part
            document.add(Heading(part, 1))
        document.add(Heading(item.title, 2))
        document.add(*notes_paragraphs(settings.notes(item.key)))
        document.add(*item.build(context))
    return document

def notes_paragraphs(notes: str) -> list[Paragraph]:
    """A section's notes as paragraphs. A blank line starts a new paragraph, and a single line break stays in it."""
    paragraphs = [part.strip() for part in notes.replace("\r\n", "\n").split("\n\n")]
    return [Paragraph.plain(part) for part in paragraphs if part]

# The sound system.

def _chart_label(name: str) -> str:
    # The charts' labels are broken across lines for the Phonology page, like "Labio-\ndental".
    return name.replace("-\n", "").replace("\n", " ")

def _description(symbol: str) -> str:
    # Like "voiceless palato-alveolar sibilant-affricate", for sounds that aren't on the charts.
    char = ipa_char(symbol)
    if char is None:
        return ""
    return str(char.name).removesuffix(" consonant").removesuffix(" vowel") + (" vowel" if isinstance(char, IPAVowel) else "")

def _consonant_chart(symbols: set[str]) -> tuple[tuple[str, ...], ...]:
    # The rows of the pulmonic consonant chart, with only the rows and columns that have one of the symbols,
    # and voiceless sounds before voiced ones in each cell, like the IPA chart.
    def cell(manner: str, place: str) -> str:
        voicings = PULMONIC_CONSONANTS.get(manner, {}).get(place, {})
        return " ".join(voicings[v] for v in ("voiceless", "voiced") if voicings.get(v) in symbols)
    manners = [m for m in MANNERS if any(cell(m, p) for p in PLACES)]
    places = [p for p in PLACES if any(cell(m, p) for m in MANNERS)]
    if not manners:
        return ()
    rows = [("",) + tuple(_chart_label(PLACES[p]) for p in places)]
    rows += [(_chart_label(MANNERS[m]),) + tuple(cell(m, p) for p in places) for m in manners]
    return tuple(rows)

def _vowel_chart(symbols: set[str]) -> tuple[tuple[str, ...], ...]:
    # The rows of the vowel chart, close to open and front to back, with unrounded vowels before rounded ones.
    def cell(height: str, backness: str) -> str:
        roundings = VOWELS.get(height, {}).get(backness, {})
        return " ".join(roundings[r] for r in ("unrounded", "rounded") if roundings.get(r) in symbols)
    heights = [h for h in HEIGHTS if any(cell(h, b) for b in BACKNESS)]
    if not heights:
        return ()
    rows = [("",) + tuple(b.title() for b in BACKNESS)]
    rows += [(h.capitalize(),) + tuple(cell(h, b) for b in BACKNESS) for h in heights]
    return tuple(rows)

def _on_charts() -> set[str]:
    return ({s for places in PULMONIC_CONSONANTS.values() for voicings in places.values() for s in voicings.values()}
            | {s for columns in VOWELS.values() for roundings in columns.values() for s in roundings.values()})

def _count(number: int, one: str, many: str | None = None) -> str:
    return f"{number} {one if number == 1 else many or one + 's'}"

def phoneme_inventory(context: SketchContext) -> list[Block]:
    """The Phoneme Inventory as IPA charts: the pulmonic consonants by place and manner, the vowels by height and backness,
    and a table of the other sounds, like affricates and clicks, with what each one is."""
    language = context.language
    symbols = language.inventory.symbols
    if not symbols:
        return [Paragraph.plain(f"{language.name} has no Phonemes yet.")]
    consonants = [s for s in symbols if isinstance(ipa_char(s), IPAConsonant)]
    vowels = [s for s in symbols if isinstance(ipa_char(s), IPAVowel)]
    blocks: list[Block] = [Paragraph.plain(
        f"{language.name} has {_count(len(symbols), 'Phoneme')}: {_count(len(consonants), 'consonant')} and {_count(len(vowels), 'vowel')}.")]
    chart = _consonant_chart(set(symbols))
    if chart:
        blocks += [Heading("Consonants", 3), Table(chart)]
    chart = _vowel_chart(set(symbols))
    if chart:
        blocks += [Heading("Vowels", 3), Table(chart)]
    on_charts = _on_charts()
    others = [s for s in symbols if s not in on_charts]
    if others:
        blocks += [Heading("Other sounds", 3), Table((("Phoneme", "Description"),) + tuple((s, _description(s)) for s in others))]
    return blocks

def phoneme_classes(context: SketchContext) -> list[Block]:
    """Every Phoneme Class with a Phoneme in it, with its label and its Phonemes."""
    language = context.language
    classes = [c for c in language.classes if c.symbols]
    if not classes:
        return [Paragraph.plain(f"{language.name} has no Phoneme Classes with Phonemes in them yet.")]
    return [Table((("Class", "Label", "Phonemes"),) + tuple((c.name, c.label, " ".join(c.symbols)) for c in classes))]

def allophone_rules(context: SketchContext) -> list[Block]:
    """Each Allophone Rule as the Phoneme, the Allophone it's pronounced as, and where."""
    language = context.language
    rules = language.allophone_rules
    if not rules:
        return [Paragraph.plain(f"{language.name} has no Allophone Rules yet, so each Phoneme is always pronounced the same way.")]
    rows = tuple((f"/{rule.phoneme}/", f"[{rule.allophone}]", str(rule.context) if not rule.context.is_empty else "everywhere") for rule in rules)
    return [Table((("Phoneme", "Allophone", "Where"),) + rows)]

_STRESS = {
    StressRule.INITIAL: "on the first syllable",
    StressRule.FINAL: "on the last syllable",
    StressRule.PENULTIMATE: "on the second to last syllable",
    StressRule.ANTEPENULTIMATE: "on the third to last syllable",
    StressRule.FREE: "on any one syllable, which differs from word to word",
}

def suprasegmentals(context: SketchContext) -> list[Block]:
    """Whether the Language uses Stress, and where it falls, its tones, and whether it uses Length."""
    language = context.language
    settings = language.suprasegmentals
    name = language.name
    lines = []
    if settings.stress:
        lines.append(f"Stress falls {_STRESS[language.phonotactics.stress_rule]}. It's written ˈ before the stressed syllable.")
    else:
        lines.append(f"{name} doesn't use Stress.")
    tones = settings.tones
    if tones:
        lines.append(f"{name} has {_count(len(tones), 'tone')}: {', '.join(tones)}.")
    else:
        lines.append(f"{name} doesn't use Tone.")
    lines.append("Phonemes can be long, written with ː after them." if settings.length else f"{name} doesn't use Length.")
    return [Paragraph.plain(line) for line in lines]

# How many example words the Phonotactics section shows.
EXAMPLE_WORDS = 8

def phonotactics(context: SketchContext) -> list[Block]:
    """The Syllable Structures, each with an example syllable, the Phonotactic Constraints that are turned on, and example
    words from the Lexicon split into syllables. Without words that fit, it shows words the Phonotactics would make instead."""
    language = context.language
    rules = language.phonotactics
    structures = rules.syllable_structures
    if not structures:
        return [Paragraph.plain(f"{language.name} has no Syllable Structures yet.")]
    examples = _example_words(context)
    # An example of each Syllable Structure, from the example words.
    found: dict[int, str] = {}
    for syllables, _ in examples:
        for syllable in syllables:
            found.setdefault(syllable.structure.id, "".join(syllable.symbols))
    blocks: list[Block] = [Heading("Syllable Structures", 3),
                           Table((("Structure", "Example"),) + tuple((s.notation, found.get(s.id, "")) for s in structures))]
    constraints = [c for c in rules.constraints if c.enabled]
    if constraints:
        blocks.append(Heading("Phonotactic Constraints", 3))
        blocks += [Paragraph((Run(_constraint_text(c)),)) for c in constraints]
    if examples:
        from_lexicon = any(glosses is not None for _, glosses in examples)
        blocks.append(Heading("Example words" if from_lexicon else "Possible words", 3))
        if from_lexicon:
            blocks.append(Table((("Word", "Syllables", "Meaning"),) + tuple(
                (f"/{''.join(s for syllable in syllables for s in syllable.symbols)}/", write_syllables(syllables), "; ".join(glosses or ()))
                for syllables, glosses in examples)))
        else:
            blocks.append(Paragraph.plain(f"The Lexicon has no words that fit yet, so these are words the Phonotactics allow: "
                                          + ", ".join(write_syllables(syllables) for syllables, _ in examples) + "."))
    return blocks

def _constraint_text(constraint: PhonotacticConstraint) -> str:
    # Like "Ban ŋ in onset of any syllable." or "Coda Nasal matches place of next Onset."
    text = str(constraint)
    return text[:1].upper() + text[1:] + "."

def _example_words(context: SketchContext) -> list[tuple[list[Syllable], tuple[str, ...] | None]]:
    # Lexicon words that fit the Phonotactics, as their syllables with Stress on them and their Glosses, one for each
    # Syllable Structure first so every structure gets an example, then the rest in Lexicon order.
    # With none, Forms the Phonotactics generate, with no Glosses.
    language = context.language
    rules = language.phonotactics
    fitting: list[tuple[list[Syllable], tuple[str, ...] | None]] = []
    for entry in language.lexicon:
        if entry.is_unfinished or rules.check(entry.form):
            continue
        syllables = rules.syllabify(entry.form)
        if syllables:
            fitting.append((rules.apply_suprasegmentals(syllables), entry.glosses))
    chosen: list[tuple[list[Syllable], tuple[str, ...] | None]] = []
    covered: set[int] = set()
    for item in fitting:
        structures = {syllable.structure.id for syllable in item[0]}
        if not structures <= covered:
            chosen.append(item)
            covered |= structures
    chosen += [item for item in fitting if item not in chosen]
    if chosen:
        return chosen[:EXAMPLE_WORDS]
    try:
        # A fixed seed gives the same words each time, so the same Language always gives the same PDF.
        generated = rules.generate_syllables(EXAMPLE_WORDS, seed=0)
    except ValueError:
        return []
    return [(rules.apply_suprasegmentals(syllables), None) for syllables in generated]

def _register(sections: Iterable[SketchSection]):
    for item in sections:
        register_section(item)

SOUND_SYSTEM = "Sound System"
_register((
    SketchSection("phoneme_inventory", "Phoneme Inventory", SOUND_SYSTEM, 100, phoneme_inventory),
    SketchSection("phoneme_classes", "Phoneme Classes", SOUND_SYSTEM, 110, phoneme_classes),
    SketchSection("allophone_rules", "Allophone Rules", SOUND_SYSTEM, 120, allophone_rules),
    SketchSection("suprasegmentals", "Suprasegmentals", SOUND_SYSTEM, 130, suprasegmentals),
    SketchSection("phonotactics", "Phonotactics", SOUND_SYSTEM, 140, phonotactics),
))

# The other parts' sections are in their own modules, which register them when they're imported.
import grammar_sketch_grammar  # noqa: E402, F401
import grammar_sketch_orthographies  # noqa: E402, F401
import sketch_history  # noqa: E402, F401

__all__ = ["EXAMPLE_WORDS", "SECTIONS", "SOUND_SYSTEM", "GrammarSketchSettings", "SketchContext", "SketchSection", "allophone_rules",
           "build_grammar_sketch", "notes_paragraphs", "phoneme_classes", "phoneme_inventory", "phonotactics", "register_section", "section",
           "suprasegmentals"]
