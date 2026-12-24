# grammar_sketch_grammar.py

"""The Grammar Sketch's Grammar part: its Grammatical Categories, Word Order and Morphological Type, and sample Paradigms.

Each is a section of its own in grammar_sketch's registry, so it can be turned on or off and hold notes. They read the
Grammar through its public interfaces only, the same as the Grammar and Lexicon pages.
"""

import itertools

from grammar import Grammar, GrammaticalCategory, InflectionClass, MorphologicalType, Paradigm, PartOfSpeech, Value, WordOrder
from grammar_sketch import SketchContext, SketchSection, register_section
from lexicon import Entry, Form, Lexicon
from orthography import Orthography
from pdf_document import Block, Cell, Heading, Paragraph, Run, Table

def grammatical_categories(context: SketchContext) -> list[Block]:
    """The Parts of Speech, then each Grammatical Category with its Values and their abbreviations, and what it applies to."""
    language = context.language
    grammar = language.grammar
    blocks: list[Block] = []
    parts = grammar.parts_of_speech
    if parts:
        blocks.append(Paragraph.plain(f"{language.name} has {_count(len(parts), 'Part of Speech', 'Parts of Speech')}: "
                                      + ", ".join(p.name for p in parts) + "."))
    categories = grammar.categories
    if not categories:
        blocks.append(Paragraph.plain(f"{language.name} has no Grammatical Categories yet."))
        return blocks
    rows = tuple((category.name, _values_text(category), ", ".join(p.name for p in grammar.parts_of_speech_of_category(category)) or "nothing yet")
                 for category in categories)
    blocks.append(Table((("Category", "Values", "Applies to"),) + rows))
    return blocks

def _values_text(category: GrammaticalCategory) -> str:
    # Like "singular (SG), plural (PL)", leaving out an abbreviation that's blank.
    if not category.values:
        return "no Values yet"
    return ", ".join(f"{v.name} ({v.abbreviation})" if v.abbreviation else v.name for v in category.values)

_WORD_ORDERS = {
    WordOrder.SOV: "subject, object, verb",
    WordOrder.SVO: "subject, verb, object",
    WordOrder.VSO: "verb, subject, object",
    WordOrder.VOS: "verb, object, subject",
    WordOrder.OVS: "object, verb, subject",
    WordOrder.OSV: "object, subject, verb",
}

_MORPHOLOGICAL_TYPES = {
    MorphologicalType.ISOLATING: "isolating: most words are a single Morpheme",
    MorphologicalType.AGGLUTINATIVE: "agglutinative: Affixes stack on a word, one meaning each",
    MorphologicalType.FUSIONAL: "fusional: one Affix can carry several meanings at once",
    MorphologicalType.POLYSYNTHETIC: "polysynthetic: a single word can hold a whole sentence",
}

def word_order_and_type(context: SketchContext) -> list[Block]:
    """The Word Order and the Morphological Type, each in a sentence, as the user labelled them."""
    language = context.language
    grammar = language.grammar
    order = grammar.word_order
    if order is WordOrder.FREE:
        order_text = f"{language.name}'s Word Order is free, so the subject, verb, and object can go in any order."
    else:
        order_text = f"{language.name}'s basic Word Order is {order.name}: {_WORD_ORDERS[order]}."
    type_text = f"{language.name} is {_MORPHOLOGICAL_TYPES[grammar.morphological_type]}."
    return [Paragraph.plain(order_text), Paragraph.plain(type_text)]

# How many sample Paradigms the Paradigms section shows at most for each Part of Speech, one per Inflection Class.
SAMPLE_PARADIGMS = 4
# What marks an Irregular Form in a sample Paradigm.
IRREGULAR_MARK = "*"

def sample_paradigms(context: SketchContext) -> list[Block]:
    """A sample Paradigm for each Inflection Class with an Entry in it, as a table like the Lexicon page's.

    The sample is the first finished Entry in the Lexicon in the Class, and Parts of Speech without Categories, whose
    words don't inflect, are left out. Each Part of Speech shows its first SAMPLE_PARADIGMS Classes, in the Grammar's order.
    With a primary Orthography, each cell's Form is spelled in it, set in its Script's font.
    """
    language = context.language
    grammar = language.grammar
    samples = _samples(grammar, language.lexicon)
    if not samples:
        return [Paragraph.plain(f"{language.name} has no words that inflect yet.")]
    orthography = language.orthographies.primary
    font = context.script_font(orthography.script) if orthography is not None else ""
    blocks: list[Block] = []
    for part_of_speech, found in samples:
        for inflection_class, entry in found[:SAMPLE_PARADIGMS]:
            blocks.append(Heading(f"{part_of_speech.name.capitalize()}, {inflection_class.name} class", 3))
            meaning = "; ".join(entry.glosses)
            blocks.append(Paragraph((Run("Like "), *_written(orthography, entry, font), Run(f" ‘{meaning}’." if meaning else "."))))
            paradigm = grammar.paradigm(entry)
            blocks.append(paradigm_table(paradigm, orthography, font))
            if any(cell.is_irregular for cell in paradigm):
                blocks.append(Paragraph.plain(f"{IRREGULAR_MARK} An Irregular Form, which doesn't follow the Inflection rules."))
        hidden = len(found) - SAMPLE_PARADIGMS
        if hidden > 0:
            blocks.append(Paragraph.plain(f"{hidden} more {part_of_speech.name} Inflection {'Class' if hidden == 1 else 'Classes'} "
                                          f"{'isn’t' if hidden == 1 else 'aren’t'} shown."))
    return blocks

def paradigm_table(paradigm: Paradigm, orthography: Orthography | None = None, font: str = "") -> Table:
    """A Paradigm as a Table, laid out like the Lexicon page's: the last Category's Values go across the top, and every
    combination of the others goes down the side. With one Category it's a single row under the header.

    Each cell is the Form, like /taki/, after its spelling in the Orthography, if there is one, set in `font`.
    Irregular Forms get IRREGULAR_MARK after them.
    """
    categories = paradigm.categories
    columns = list(categories[-1].values) if categories else []
    rows = list(itertools.product(*(c.values for c in categories[:-1])))
    has_side = len(categories) > 1

    def cell(values: list[Value]) -> Cell:
        found = paradigm.cell(values)
        # The Entry's own Form is spelled as the Entry, so its Entry-level rule is used.
        what = paradigm.entry if found.form == paradigm.entry.form else found.form
        runs = _written(orthography, what, font)
        return runs + ((Run(IRREGULAR_MARK),) if found.is_irregular else ())

    header: tuple[Cell, ...] = (("",) if has_side else ()) + tuple(v.name for v in columns)
    body = []
    for row in rows:
        side: tuple[Cell, ...] = (" · ".join(v.name for v in row),) if has_side else ()
        body.append(side + tuple(cell(list(row) + [column]) for column in columns))
    return Table((header,) + tuple(body))

def _written(orthography: Orthography | None, what: Entry | Form, font: str) -> tuple[Run, ...]:
    # A Form or Entry as its spelling, in the Script's font, then its Form in slashes, like "taki /taki/".
    # Without an Orthography, or when it writes nothing, it's just the Form.
    form = what.form if isinstance(what, Entry) else what
    runs: tuple[Run, ...] = ()
    if orthography is not None:
        text = orthography.spell(what).text()
        if text:
            runs = (Run(text, font=font), Run(" "))
    return runs + (Run(f"/{form}/"),)

def _samples(grammar: Grammar, lexicon: Lexicon) -> list[tuple[PartOfSpeech, list[tuple[InflectionClass, Entry]]]]:
    # Each Part of Speech with Categories that have Values, with the first finished Entry of each of its Inflection Classes
    # that has one, in the Grammar's order. Affixes aren't words of their own, so they're never samples.
    first: dict[int, Entry] = {}
    for entry in lexicon:
        if entry.is_unfinished or entry.is_affix:
            continue
        inflection_class = grammar.inflection_class_of(entry)
        if inflection_class is not None:
            first.setdefault(inflection_class.id, entry)
    samples = []
    for part_of_speech in grammar.parts_of_speech:
        if not any(c.values for c in grammar.categories_for(part_of_speech)):
            continue
        found = [(c, first[c.id]) for c in grammar.inflection_classes_for(part_of_speech) if c.id in first]
        if found:
            samples.append((part_of_speech, found))
    return samples

def _count(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"

GRAMMAR = "Grammar"
for _section in (
    SketchSection("grammatical_categories", "Grammatical Categories", GRAMMAR, 200, grammatical_categories),
    SketchSection("word_order", "Word Order and Morphological Type", GRAMMAR, 210, word_order_and_type),
    SketchSection("paradigms", "Sample Paradigms", GRAMMAR, 220, sample_paradigms),
):
    register_section(_section)

__all__ = ["GRAMMAR", "IRREGULAR_MARK", "SAMPLE_PARADIGMS", "grammatical_categories", "paradigm_table", "sample_paradigms", "word_order_and_type"]
