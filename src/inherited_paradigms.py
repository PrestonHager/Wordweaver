# inherited_paradigms.py
#
# How Recalculation carries an Entry's Grammar down a Descent link, and turns its evolved Paradigm cells into Irregular Forms (ADR 0002).
# The Descent module calls these. The daughter's Grammar comes down its first link (inherited_grammar.py, ADR 0005), so on that link
# the parent's Parts of Speech, Classes, and Values are matched to the daughter's by where they came from. Down any other link, or without
# that, they're matched by name, ignoring case.

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from grammar import Grammar, InflectionClass, IrregularForm, IrregularOrigin, ParadigmCell, PartOfSpeech, Value
from lexicon import AffixType, Entry, Form, InfixPosition, MorphemeRole

def carry_grammar(parent: Grammar, daughter: Grammar, earlier: Entry, entry: Entry, parts_of_speech: Mapping[int, PartOfSpeech] | None=None,
                  inflection_classes: Mapping[int, InflectionClass] | None=None, moved_to: InflectionClass | None=None) -> bool:
    """Give an inherited Entry the Morpheme role, Part of Speech, and Inflection Class of the parent Entry it came from, and say whether that changed it.

    An infix or circumfix gets its Infix Position or split too (see carry_affix_shape).

    `parts_of_speech` and `inflection_classes` give the daughter's record for each of the parent's, by the parent's ID, when the Entry came down
    the link that carries the Grammar. Without them, they're the daughter Grammar's ones with the same names, ignoring case.
    One the daughter doesn't have is left off: no Part of Speech, or the default Inflection Class.
    An Entry other words in the daughter are built from stays a Morpheme, even if the parent Entry became a word.
    `moved_to` is the parent's Class the link's Changes moved the Entry into, like with Analogy, which it gets the daughter's record for instead.
    """
    lexicon = daughter._lexicon
    before = (entry.morpheme_role, entry.affix_type, entry.part_of_speech_id, entry.inflection_class_id, entry.infix_position, entry.circumfix_split)
    if earlier.morpheme_role is not MorphemeRole.WORD or not lexicon.built_from(entry):
        entry._morpheme_role = earlier.morpheme_role
        entry._affix_type = earlier.affix_type
    carry_affix_shape(parent, daughter, earlier, entry)
    earlier_part = parent.part_of_speech_of(earlier)
    part_of_speech = None
    if earlier_part is not None:
        part_of_speech = parts_of_speech.get(earlier_part.id) if parts_of_speech is not None else daughter.find_part_of_speech(earlier_part.name)
    lexicon._set_part_of_speech(entry, part_of_speech.id if part_of_speech is not None else None)
    inflection_class = None
    earlier_class = parent.inflection_class_of(earlier)
    if moved_to is not None and earlier_class is not None and moved_to.part_of_speech_id == earlier_class.part_of_speech_id:
        earlier_class = moved_to
    if part_of_speech is not None and earlier_class is not None:
        if inflection_classes is not None:
            inflection_class = inflection_classes.get(earlier_class.id)
            if inflection_class is not None and inflection_class.part_of_speech_id != part_of_speech.id:
                inflection_class = None
        else:
            inflection_class = daughter.find_inflection_class(part_of_speech, earlier_class.name)
    lexicon._set_inflection_class(entry, None if inflection_class is None or inflection_class.is_default else inflection_class.id)
    return (entry.morpheme_role, entry.affix_type, entry.part_of_speech_id, entry.inflection_class_id, entry.infix_position,
            entry.circumfix_split) != before

def carry_affix_shape(parent: Grammar, daughter: Grammar, earlier: Entry, entry: Entry):
    """Give an inherited infix the parent's Infix Position, going by the daughter's Phoneme Class with the same name (ignoring case),
    and an inherited circumfix the parent's split, so the daughter's rules put them in the same place.

    A daughter without that Class leaves the infix with no position. A split the evolved Form can't hold any more, like when a
    Sound Change shortened it, leaves the circumfix unsplit. Either way the rule doesn't apply there, the same as in any Language.
    """
    position = earlier.infix_position if entry.affix_type is AffixType.INFIX else None
    earlier_class = parent.infix_class_of(earlier) if position is not None else None
    found = None
    if position is not None and earlier_class is not None:
        found = next((c for c in daughter._classes if c.name.casefold() == earlier_class.name.casefold()), None)
    entry._infix_position = InfixPosition(position.edge, found.id) if position is not None and found is not None else None
    split = earlier.circumfix_split if entry.affix_type is AffixType.CIRCUMFIX else None
    entry._circumfix_split = split if split is not None and 0 < split < len(entry.form.phonemes) else None

@dataclass(frozen=True)
class IrregularFormChanges:
    """What Recalculating one Entry's Paradigm did to its Recalculation Irregular Forms."""
    added: tuple[IrregularForm, ...] = ()
    changed: tuple[IrregularForm, ...] = ()
    removed: tuple[IrregularForm, ...] = ()

def recalculate_irregular_forms(parent: Grammar, daughter: Grammar, earlier: Entry, entry: Entry,
                                evolve: Callable[[Form], Form], values: Mapping[int, Value] | None=None,
                                evolve_cell: Callable[[ParadigmCell], Form] | None=None, moved_to: InflectionClass | None=None,
                                renewed: Iterable[frozenset[int]]=()) -> IrregularFormChanges:
    """Evolve every cell of the parent Entry's Paradigm, and keep the ones the daughter's own rules don't make as Irregular Forms.

    `evolve` runs the link's Changes on one cell's Form. `values` gives the daughter's Value for each of the parent's, by the parent's ID,
    when the Entry came down the link that carries the Grammar, and the cells are matched up by those. Without it, they're matched up
    by their Categories' and Values' names, ignoring case.
    A daughter cell gets an Irregular Form with origin Recalculation when the evolved parent cell differs from what its rules make.
    Ones from an earlier Recalculation are changed in place, keeping their IDs, or removed when the cell comes out regular,
    has no parent cell any more, or isn't in the daughter's Paradigm at all.
    Hand-made Irregular Forms and Suppletion are the user's, so a cell with one is left alone.
    A cell that evolves into nothing is left regular, since an Irregular Form needs a Form.
    `evolve_cell`, when given, evolves each parent cell in place of `evolve`, like after a Leveling (see leveling.cell_evolver).
    The one cell of a Paradigm with no Categories is the Entry's own Form, so it's never irregular.
    `moved_to` is the parent's Class the link's Changes moved the Entry into, like with Analogy. The parent's cells are then made by its rules,
    as if the parent Entry had been in it all along, so the new pattern only gives Irregular Forms where the Changes make it irregular.
    `renewed` has sets of the parent's Value IDs whose cells a Change gave a new rule, like a Grammaticalization (#119),
    so the parent's cells with all of one of them aren't the daughter's history any more and are left regular.
    """
    renewed = list(renewed)
    # Cells are keyed by the daughter's Value IDs, or by names without `values`.
    earlier_cells: dict[frozenset[int] | frozenset[tuple[str, str]], ParadigmCell]
    if values is not None:
        # A parent cell with a Value the daughter doesn't have, like one an Exception removed, has no daughter cell.
        earlier_cells = {frozenset(values[v.id].id for v in cell.values): cell for cell in parent.paradigm(earlier, as_class=moved_to)
                         if cell.values and all(v.id in values for v in cell.values)}
    else:
        earlier_cells = {_names(parent, cell): cell for cell in parent.paradigm(earlier, as_class=moved_to) if cell.values}
    old = {frozenset(f.value_ids): f for f in daughter.irregular_forms_of(entry) if f.origin is IrregularOrigin.RECALCULATION}
    added, changed = [], []
    for cell in daughter.paradigm(entry):
        key = frozenset(cell.value_ids)
        if not cell.values or (cell.irregular is not None and cell.irregular.origin is not IrregularOrigin.RECALCULATION):
            continue
        match: frozenset[int] | frozenset[tuple[str, str]] = key if values is not None else _names(daughter, cell)
        earlier_cell = earlier_cells.get(match)
        if earlier_cell is None or any(ids <= {v.id for v in earlier_cell.values} for ids in renewed):
            continue
        regular = cell.regular_form if cell.irregular is not None and cell.regular_form is not None else cell.form
        form = evolve_cell(earlier_cell) if evolve_cell is not None else evolve(earlier_cell.form)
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

__all__ = ["IrregularFormChanges", "carry_affix_shape", "carry_grammar", "recalculate_irregular_forms"]
