# leveling.py
#
# Leveling, a Grammatical Change: Irregular Forms become regular again, like "feet" becoming "foots" (#120, spec #23).
# Irregular Forms come out of Recalculation by evolving every Paradigm cell (ADR 0002), so a Leveling works on the cells, at its place
# in the link's order: each cell in its Scope is swapped for what the rules make at that point, and the Changes after it run on that.
# So a Leveling after the Sound Changes that made "feet" takes it away, one before them does nothing, and a Sound Change after it can
# make a new Irregular Form. The Descent module's Paradigm pass reads what a Leveling left on each Entry's Draft (Draft.leveled).

import itertools
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from grammar import Grammar, InflectionAction, IrregularForm, IrregularOrigin, ParadigmCell
from grammar_draft import DraftKey, GrammarDraft, InflectionClassDraft, parent_key
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, LanguageDraft, Scope, ScopeKind
from lexicon import AffixType, Entry, Form
from sound_context import rewrite

if TYPE_CHECKING:
    from descent import Descent, Descents

# What the catalog and the Changes dialog call it.
NAME = "Leveling"
DESCRIPTION = "irregular forms in a Paradigm become regular, like feet becoming foots"
NOTATION = "level"

@dataclass(frozen=True)
class Leveled:
    """What a Leveling made of one Entry's Paradigm: the Form each cell takes at its place along the link, by the cell's Values' draft keys.

    `change_id` is the Leveling, so the Paradigm pass knows which Changes run on the cells after it.
    `hand_made` is set when a Sporadic Scope named the Entry, which takes off its hand-made Irregular Forms and Suppletion too.
    """
    change_id: int
    cells: tuple[tuple[frozenset[DraftKey], Form], ...]
    hand_made: bool = False

    def form(self, cell: ParadigmCell) -> Form | None:
        """The Form a Leveling gave one of the parent's cells, or None if it didn't give it one."""
        key = frozenset(parent_key(value.id) for value in cell.values)
        return next((form for keys, form in self.cells if keys == key), None)

class Leveling(LanguageChange):
    """A Leveling: every Entry in its Scope inflects by the rules again, at its place along the link.

    Recalculation takes off the Irregular Forms it made for those Entries, so the cells go back to what the daughter's own rules make,
    unless a Change after the Leveling makes them irregular again. Hand-made Irregular Forms and Suppletion are left alone,
    unless the Scope is Sporadic and names the Entry, which takes those off too.
    It doesn't change any Entry's Form, so a Preview or Trace shows nothing for it.
    """

    kind = ChangeKind.LEVELING

    def __init__(self, id: int, name: str=NAME, description: str=DESCRIPTION, enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)

    @property
    def notation(self) -> str:
        return NOTATION

    def _apply(self, draft: Draft) -> Draft:
        # One Draft on its own, like a Paradigm cell or a Trace, has no Paradigm to level, so it stays as it is.
        return draft

    def run_language(self, draft: LanguageDraft) -> LanguageDraft:
        """Work out the regular Paradigm of every Entry in the Scope from the Grammar and Forms at this point, and leave it on the Entry's Draft."""
        sporadic = self.scope.kind is ScopeKind.SPORADIC
        entries = []
        for entry in draft.entries:
            if self.scope.includes(entry.earlier):
                cells = tuple(stage_paradigm(draft, entry.earlier).items())
                # A Sporadic Leveling that named the Entry still takes its hand-made ones off, even with a Regular one after it.
                hand_made = sporadic or (entry.leveled is not None and entry.leveled.hand_made)
                entry = replace(entry, leveled=Leveled(self.id, cells, hand_made))
            entries.append(entry)
        return draft.with_entries(entries)

def stage_paradigm(draft: LanguageDraft, earlier: Entry) -> dict[frozenset[DraftKey], Form]:
    """What the rules make of each cell of a parent Entry's Paradigm partway along a link, by its Values' draft keys.

    It's Grammar.paradigm, but on the Grammar's draft and the Forms the Changes so far made: the Entry's own Form, and each rule's Affix.
    An Entry with no Part of Speech, or one the draft doesn't have any more, has no cells.
    """
    grammar = draft.grammar
    entry = draft.entry(earlier)
    if earlier.part_of_speech_id is None or entry is None:
        return {}
    part_of_speech = parent_key(earlier.part_of_speech_id)
    # NOTE: this follows Grammar.paradigm. A rule fills its slot (its set of Values) the first time it applies, and Root changes take part.
    categories = [c for c in grammar.categories if part_of_speech in c.part_of_speech_keys and c.values]
    # An Analogy or merge before it may have moved the Entry into another Class (analogy.py), whose rules it then levels to.
    moved = grammar.inflection_class(entry.inflection_class_key) if entry.inflection_class_key is not None else None
    inflection_class = moved if moved is not None else _class_of(grammar, earlier, part_of_speech)
    rules = inflection_class.rules if inflection_class is not None else ()
    cells: dict[frozenset[DraftKey], Form] = {}
    for values in itertools.product(*(c.values for c in categories)):
        keys = frozenset(value.key for value in values)
        if not keys:
            continue
        sounds = entry.form.phonemes
        root_start, root_end = 0, len(sounds)
        filled: set[frozenset[DraftKey]] = set()
        for rule in rules:
            slot = frozenset(rule.value_keys)
            if slot in filled or not keys.issuperset(slot):
                continue
            if rule.action is InflectionAction.ROOT_CHANGE:
                if rule.change_from is None:
                    continue
                replacement = () if rule.change_to is None else (rule.change_to.symbol,)
                changed, spots = rewrite(sounds, (rule.change_from,), replacement, rule.condition, root_start, root_end)
                if not spots:
                    continue
                sounds = changed
                root_end -= len(spots) if rule.change_to is None else 0
                filled.add(slot)
                continue
            affix = draft.entry(rule.affix_id)
            if affix is None or not affix.earlier.is_affix or affix.earlier.affix_type not in (AffixType.PREFIX, AffixType.SUFFIX):
                continue
            prefix = affix.earlier.affix_type is AffixType.PREFIX
            if not rule.condition.matches(sounds, 0 if prefix else len(sounds)):
                continue
            if prefix:
                sounds = affix.form.phonemes + sounds
                root_start += len(affix.form.phonemes)
                root_end += len(affix.form.phonemes)
            else:
                sounds = sounds + affix.form.phonemes
            filled.add(slot)
        cells[keys] = Form(sounds)
    return cells

def _class_of(grammar: GrammarDraft, earlier: Entry, part_of_speech: DraftKey) -> InflectionClassDraft | None:
    # The parent Entry's Class in the draft, or its Part of Speech's default one if it didn't pick one, or that one's gone.
    if earlier.inflection_class_id is not None:
        picked = grammar.inflection_class(parent_key(earlier.inflection_class_id))
        if picked is not None and picked.part_of_speech_key == part_of_speech:
            return picked
    return next((c for c in grammar.inflection_classes_for(part_of_speech) if c.is_default), None)

def cell_evolver(descents: "Descents", descent: "Descent", earlier: Entry, leveled: Leveled | None) -> Callable[[ParadigmCell], Form] | None:
    """How the Paradigm pass evolves a parent cell when a Leveling leveled the Entry: from the Form the Leveling gave it, through the Changes after it.

    None when no Leveling did, or it's not on the link any more, so the cells evolve the usual way.
    """
    if leveled is None:
        return None
    changes = descents.changes(descent)
    index = next((i for i, change in enumerate(changes) if change.id == leveled.change_id), None)
    if index is None:
        return None
    after = [change for change in changes[index + 1:] if change.enabled]

    def evolve(cell: ParadigmCell) -> Form:
        form = leveled.form(cell)
        if form is None:
            return descents.evolve(descent, earlier, cell.form).form
        draft = Draft.of(earlier, form)
        for change in after:
            draft = change.run(draft)
        return draft.form
    return evolve

def clear_hand_made(grammar: Grammar, entry: Entry) -> tuple[IrregularForm, ...]:
    """Take off an Entry's hand-made Irregular Forms and Suppletion, for a Sporadic Leveling that names it. Gives the ones taken off."""
    removed = tuple(f for f in grammar.irregular_forms_of(entry) if f.origin is not IrregularOrigin.RECALCULATION)
    for irregular in removed:
        grammar.clear_irregular_form(entry, irregular.value_ids)
    return removed

def leveled_of(state: Mapping[int, LanguageDraft], descent: "Descent", earlier: Entry) -> Leveled | None:
    """What a Leveling left on a parent Entry's Draft, in the evolved Language of a link, by the link's ID."""
    language = state.get(descent.id)
    draft = language.entry(earlier) if language is not None else None
    return draft.leveled if draft is not None else None

__all__ = ["DESCRIPTION", "NAME", "NOTATION", "Leveled", "Leveling", "cell_evolver", "clear_hand_made", "leveled_of", "stage_paradigm"]
