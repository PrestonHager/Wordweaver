# inherited_paradigms.py
#
# How Recalculation carries an Entry's Grammar down a Descent link, and turns its evolved Paradigm cells into Irregular Forms (ADR 0002).
# The Descent module calls these. A daughter's Grammar is its own, so everything here matches the parent's Grammar to it by name.

from collections.abc import Callable
from dataclasses import dataclass

from grammar import Grammar, IrregularForm, IrregularOrigin, ParadigmCell
from lexicon import AffixType, Entry, Form, InfixPosition, MorphemeRole

def copy_grammar_outline(parent: Grammar, daughter: Grammar):
    """Give a new daughter the parent's Parts of Speech, Inflection Classes, Grammatical Categories and Values, Word Order, and Morphological Type.

    It's a one-time copy when the daughter is made, like its Phoneme Inventory, so the two Grammars can grow apart after that.
    Inflection rules aren't copied, since they attach the daughter's own Affix Entries, which only Recalculating makes.
    Anything the daughter already has a name for is kept as it is.
    """
    for part_of_speech in parent.parts_of_speech:
        copy = daughter.find_part_of_speech(part_of_speech.name) or daughter.add_part_of_speech(part_of_speech.name)
        for inflection_class in parent.inflection_classes_for(part_of_speech):
            if daughter.find_inflection_class(copy, inflection_class.name) is not None:
                continue
            if inflection_class.is_default:
                daughter.rename_inflection_class(daughter.default_inflection_class(copy), inflection_class.name)
            else:
                daughter.add_inflection_class(copy, inflection_class.name)
    for category in parent.categories:
        parts_of_speech = [daughter.find_part_of_speech(p.name) for p in parent.parts_of_speech_of_category(category)]
        copy = daughter.find_category(category.name) or daughter.add_category(category.name, [p for p in parts_of_speech if p is not None])
        for value in category.values:
            if not any(v.name.casefold() == value.name.casefold() for v in copy.values):
                daughter.add_value(copy, value.name, value.abbreviation)
    daughter.word_order = parent.word_order
    daughter.morphological_type = parent.morphological_type

def carry_grammar(parent: Grammar, daughter: Grammar, earlier: Entry, entry: Entry, evolve: Callable[[Form], Form] | None=None) -> bool:
    """Give an inherited Entry the Morpheme role, Part of Speech, and Inflection Class of the parent Entry it came from, and say whether that changed it.

    The Part of Speech and Inflection Class are the daughter Grammar's ones with the same names, ignoring case.
    One the daughter doesn't have a name for is left off: no Part of Speech, or the default Inflection Class.
    An Entry other words in the daughter are built from stays a Morpheme, even if the parent Entry became a word.

    An infix keeps its Infix Position, with the daughter's Phoneme Class of the same name, or none if it has no Class by that name.
    A circumfix's split is worked out again with `evolve`, which runs the link's Changes on a Form: each part is evolved on its own,
    and if the two together make the Entry's new Form, the split goes between them. Otherwise, or without `evolve`, the split is left off,
    since the Changes moved sounds across it, and the user splits it again by hand.
    """
    lexicon = daughter._lexicon
    before = _grammar_of(entry)
    if earlier.morpheme_role is not MorphemeRole.WORD or not lexicon.built_from(entry):
        entry._morpheme_role = earlier.morpheme_role
        entry._affix_type = earlier.affix_type
    entry._infix_position = _carry_infix_position(parent, daughter, earlier) if entry.affix_type is AffixType.INFIX else None
    entry._circumfix_split = _carry_circumfix_split(earlier, entry, evolve) if entry.affix_type is AffixType.CIRCUMFIX else None
    earlier_part = parent.part_of_speech_of(earlier)
    part_of_speech = daughter.find_part_of_speech(earlier_part.name) if earlier_part is not None else None
    lexicon._set_part_of_speech(entry, part_of_speech.id if part_of_speech is not None else None)
    inflection_class = None
    earlier_class = parent.inflection_class_of(earlier)
    if part_of_speech is not None and earlier_class is not None:
        inflection_class = daughter.find_inflection_class(part_of_speech, earlier_class.name)
    lexicon._set_inflection_class(entry, None if inflection_class is None or inflection_class.is_default else inflection_class.id)
    return _grammar_of(entry) != before

def _grammar_of(entry: Entry) -> tuple:
    # The parts of an Entry that carry_grammar sets, to tell whether it changed.
    return (entry.morpheme_role, entry.affix_type, entry.infix_position, entry.circumfix_split, entry.part_of_speech_id, entry.inflection_class_id)

def _carry_infix_position(parent: Grammar, daughter: Grammar, earlier: Entry) -> InfixPosition | None:
    phoneme_class = parent.infix_class_of(earlier)
    if earlier.infix_position is None or phoneme_class is None:
        return None
    same = daughter._classes.get(phoneme_class.name)
    return InfixPosition(earlier.infix_position.edge, same.id) if same is not None else None

def _carry_circumfix_split(earlier: Entry, entry: Entry, evolve: Callable[[Form], Form] | None) -> int | None:
    parts = earlier.circumfix_parts
    if parts is None or evolve is None:
        return None
    front, back = (evolve(part) for part in parts)
    if front.phonemes + back.phonemes != entry.form.phonemes or not front.phonemes or not back.phonemes:
        return None
    return len(front.phonemes)

@dataclass(frozen=True)
class IrregularFormChanges:
    """What Recalculating one Entry's Paradigm did to its Recalculation Irregular Forms."""
    added: tuple[IrregularForm, ...] = ()
    changed: tuple[IrregularForm, ...] = ()
    removed: tuple[IrregularForm, ...] = ()

def recalculate_irregular_forms(parent: Grammar, daughter: Grammar, earlier: Entry, entry: Entry,
                                evolve: Callable[[Form], Form]) -> IrregularFormChanges:
    """Evolve every cell of the parent Entry's Paradigm, and keep the ones the daughter's own rules don't make as Irregular Forms.

    `evolve` runs the link's Changes on one cell's Form. The cells are matched up by their Categories' and Values' names, ignoring case.
    A daughter cell gets an Irregular Form with origin Recalculation when the evolved parent cell differs from what its rules make.
    Ones from an earlier Recalculation are changed in place, keeping their IDs, or removed when the cell comes out regular,
    has no parent cell any more, or isn't in the daughter's Paradigm at all.
    Hand-made Irregular Forms and Suppletion are the user's, so a cell with one is left alone.
    A cell that evolves into nothing is left regular, since an Irregular Form needs a Form.
    The one cell of a Paradigm with no Categories is the Entry's own Form, so it's never irregular.
    """
    earlier_cells = {_names(parent, cell): cell for cell in parent.paradigm(earlier) if cell.values}
    old = {frozenset(f.value_ids): f for f in daughter.irregular_forms_of(entry) if f.origin is IrregularOrigin.RECALCULATION}
    added, changed = [], []
    for cell in daughter.paradigm(entry):
        key = frozenset(cell.value_ids)
        if not cell.values or (cell.irregular is not None and cell.irregular.origin is not IrregularOrigin.RECALCULATION):
            continue
        earlier_cell = earlier_cells.get(_names(daughter, cell))
        if earlier_cell is None:
            continue
        regular = cell.regular_form if cell.irregular is not None and cell.regular_form is not None else cell.form
        form = evolve(earlier_cell.form)
        if form == regular or not form.phonemes:
            continue
        irregular = old.pop(key, None)
        if irregular is None:
            added.append(daughter._add_recalculated_form(entry, cell.value_ids, form))
        elif irregular.form != form:
            irregular._form = form
            changed.append(irregular)
    # Whatever's left is from an earlier Recalculation, and isn't wanted now.
    for irregular in old.values():
        daughter.clear_irregular_form(entry, irregular.value_ids)
    return IrregularFormChanges(tuple(added), tuple(changed), tuple(old.values()))

def _names(grammar: Grammar, cell: ParadigmCell) -> frozenset[tuple[str, str]]:
    # A cell's key across Grammars: each Value's Category name and its own name, ignoring case.
    return frozenset((grammar.category_of(value).name.casefold(), value.name.casefold()) for value in cell.values)

__all__ = ["IrregularFormChanges", "carry_grammar", "copy_grammar_outline", "recalculate_irregular_forms"]
