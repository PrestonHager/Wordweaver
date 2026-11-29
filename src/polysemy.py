# polysemy.py
#
# The two Semantic Changes for Polysemy (spec #23, #117): a split, which gives some of a Polysemous Entry's Definitions Entries of their own
# in the daughter, so its meanings can go their own ways, and a merger, which makes two of an Entry's Definitions one.
# A split's new Entries are Entries a Change makes (Entry.made_by, the same as #122's Reanalysis), but unlike a Reanalysis's Morphemes
# they're inherited: each has an inherited Etymon to the parent Entry, so the word's history shows, and Exceptions work on them.
# The Descent module adds them (Descents.add_split, add_merger) and calls recalculate_split_entries while Recalculating.

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from descent_exception import DefinitionContent
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, LanguageDraft, Scope
from lexicon import Definition, Entry, Etymon, EtymonKind, Form

if TYPE_CHECKING:
    from descent import Descent, Descents
    from wordweaver_project import Language

# What the catalog and the Changes dialog call them, so you learn the term next to what it means. The catalog has the plain descriptions too.
SPLIT_NAME = "Semantic split"
MERGER_NAME = "Semantic merger"

class SemanticSplit(LanguageChange):
    """A split: one of the parent's Polysemous Entries becomes several Entries in the daughter, so its meanings can go their own ways.

    `groups` are the Definitions each new Entry takes, by position from 0, among the Definitions the Entry has where the Change runs.
    The Entry it splits keeps its ID and the Definitions no group takes, so it has to keep at least one.
    Each new Entry has the same Form and an inherited Etymon to the parent Entry, and the Changes after the split run on each one on its own.
    When the Entry doesn't have a Definition a group takes there, or no group would leave it one, the Change skips it and says so.
    Descents.add_split makes one and set_split changes it.
    """
    kind = ChangeKind.SEMANTIC_SPLIT

    def __init__(self, id: int, entry_id: int, groups: Iterable[Iterable[int]], name: str="", description: str="", enabled: bool=True,
                 scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        self._entry_id = entry_id
        self._groups = check_groups(groups)

    @property
    def entry_id(self) -> int:
        """The ID of the parent Entry it splits."""
        return self._entry_id

    @property
    def groups(self) -> tuple[tuple[int, ...], ...]:
        """The Definitions each new Entry takes, by position from 0. The first group is the daughter Entry made_by (ID, 1), and so on."""
        return self._groups

    def is_live_in(self, parent: "Language") -> bool:
        """Whether the Entry it splits is still in the parent, on top of the Scope. One that isn't stops counting, like a Reanalysis whose word is gone."""
        return super().is_live_in(parent) and parent.lexicon.get(self._entry_id) is not None

    def problem(self, draft: Draft) -> str | None:
        """Why the Change can't split this Draft, or None when it can."""
        count = len(draft.definitions)
        missing = sorted(p + 1 for group in self._groups for p in group if p >= count)
        if missing:
            return (f"It has {count} Definition{'s' if count != 1 else ''} here, so there's no Definition "
                    f"{', '.join(str(m) for m in missing)} to split off")
        if count <= sum(len(group) for group in self._groups):
            return "A split leaves the Entry at least one of its Definitions, so take fewer of them into the new Entries"
        return None

    def _applies(self, draft: Draft) -> bool:
        return draft.made_by is None and draft.earlier.id == self._entry_id

    def _apply(self, draft: Draft) -> Draft:
        if not self._applies(draft):
            return draft
        problem = self.problem(draft)
        if problem is not None:
            return draft.with_problem(self, problem)
        taken = {p for group in self._groups for p in group}
        return draft.with_definitions(d for p, d in enumerate(draft.definitions) if p not in taken)

    def part(self, draft: Draft, number: int) -> Draft:
        """The Draft of the new Entry `number` (from 1) from the Draft of the Entry it splits, just before the split: its Form and its group's Definitions.

        Its `earlier` is still the parent Entry, so the later Changes' Scopes see the same Entry. It starts with no problems of its own.
        """
        return Draft(draft.earlier, draft.form, definitions=tuple(draft.definitions[p] for p in self._groups[number - 1]), made_by=(self.id, number))

    def run_language(self, draft: LanguageDraft) -> LanguageDraft:
        """Split the Entry, and add a Draft for each new Entry, for the later Changes to run on."""
        result = super().run_language(draft)
        before = draft.entry(self._entry_id)
        if before is None or not self._scope.includes(before.earlier) or self.problem(before) is not None:
            return result
        return result.with_made((*result.made, *(self.part(before, n) for n in range(1, len(self._groups) + 1))))

    @property
    def notation(self) -> str:
        """Like "Definition 2 | Definitions 3 + 4 → new Entries": which Definitions split off, one new Entry each, from 1."""
        return f"{' | '.join(_positions_text(group) for group in self._groups)} → new Entr{'ies' if len(self._groups) > 1 else 'y'}"

class SemanticMerger(LanguageChange):
    """A merger: two of an Entry's Definitions become one in the daughter, so meanings collapse together.

    `first` and `second` are positions from 0, among the Definitions an Entry has where the Change runs. The merged Definition goes where
    the first one was, and takes both of their Glosses and terms, in order and without repeats (see merge_definitions).
    An Entry with fewer Definitions than that isn't Polysemous enough to merge, so it's left alone without a problem,
    which lets a Regular or Tag Scope merge across many Entries. Descents.add_merger makes one and set_merger changes it.
    """
    kind = ChangeKind.SEMANTIC_MERGER

    def __init__(self, id: int, first: int=0, second: int=1, name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        check_merger(first, second)
        self._first = first
        self._second = second

    @property
    def first(self) -> int:
        return self._first

    @property
    def second(self) -> int:
        return self._second

    def _apply(self, draft: Draft) -> Draft:
        definitions = draft.definitions
        if self._second >= len(definitions):
            return draft
        merged = merge_definitions(definitions[self._first], definitions[self._second])
        return draft.with_definitions(merged if p == self._first else d for p, d in enumerate(definitions) if p != self._second)

    @property
    def notation(self) -> str:
        """Like "Definitions 1 + 2 → one"."""
        return f"Definitions {self._first + 1} + {self._second + 1} → one"

def kind_description(kind: ChangeKind) -> str:
    """The plain description of a split or merger, like "two of a word's meanings become one", from the catalog. Blank if it isn't there."""
    # The catalog imports Sound Changes, so it's only read when it's needed.
    from sound_change_catalog import catalog
    return next((entry.description for entry in catalog(kind)), "")

def merge_definitions(first: DefinitionContent, second: DefinitionContent) -> DefinitionContent:
    """Two Definitions made one: the first's Glosses and terms, then the second's that aren't there yet, and both descriptions.

    The Concept Reference stays when they agree, or only one has one. Two different ones are cleared, since the merged meaning matches neither.
    """
    if first.concept_reference is None or second.concept_reference is None:
        reference = first.concept_reference or second.concept_reference
    else:
        reference = first.concept_reference if first.concept_reference == second.concept_reference else None
    descriptions = [d for d in dict.fromkeys((first.description, second.description)) if d]
    return DefinitionContent(_joined(first.glosses, second.glosses), _joined(first.terms, second.terms), "; ".join(descriptions), reference)

def check_groups(groups: Iterable[Iterable[int]]) -> tuple[tuple[int, ...], ...]:
    """Check and tidy a split's groups: each one sorted.

    :raises ValueError: If there are none, one is empty, a position is negative, or two groups take the same Definition.
    """
    tidy = tuple(tuple(sorted(group)) for group in groups)
    if not tidy:
        raise ValueError("A split needs at least one new Entry, with the Definitions it takes")
    if any(not group for group in tidy):
        raise ValueError("Each new Entry from a split takes at least one Definition")
    positions = [p for group in tidy for p in group]
    if any(p < 0 for p in positions):
        raise ValueError("A split picks Definitions from 1 on")
    if len(set(positions)) != len(positions):
        raise ValueError("Each Definition can only go to one new Entry")
    return tidy

def check_merger(first: int, second: int):
    """Check a merger's positions.

    :raises ValueError: If one is negative, or the second doesn't come after the first.
    """
    if first < 0 or second < 0:
        raise ValueError("A merger picks Definitions from 1 on")
    if second <= first:
        raise ValueError("A merger joins two different Definitions, the second one after the first")

def evolve_part(descents: "Descents", descent: "Descent", earlier: Entry, made_by: tuple[int, int], until: int | None=None) -> Draft | None:
    """What a link's enabled Changes make of one new Entry a split made from `earlier`, keyed `made_by`, like Descents.evolve does for an Entry.

    None when the split doesn't make it, like when it's turned off, can't split the Entry, or comes after `until`.
    """
    draft = Draft.of(earlier)
    part: Draft | None = None
    for change in descents.changes(descent)[:until]:
        if not change.enabled:
            continue
        if part is None and change.id == made_by[0]:
            if not isinstance(change, SemanticSplit) or not change.scope.includes(earlier) or change.problem(draft) is not None:
                return None
            if not 1 <= made_by[1] <= len(change.groups):
                return None
            part = change.part(draft, made_by[1])
            continue
        if part is None:
            draft = change.run(draft)
        else:
            part = change.run(part)
    return part

def is_split_entry(entry: Entry) -> bool:
    """Whether a daughter Entry is one a split made, which has an inherited Etymon, unlike the Morphemes a Reanalysis makes."""
    return entry.made_by is not None and any(e.kind is EtymonKind.INHERITED for e in entry.etymons)

@dataclass(frozen=True)
class SplitEntries:
    """What Recalculation did to the Entries splits make in a daughter: each one with its link and parent Entry, and which were added, changed, or removed."""
    inherited: "tuple[tuple[Descent, Entry, Entry], ...]" = ()
    added: tuple[Entry, ...] = ()
    changed: tuple[Entry, ...] = ()
    removed: tuple[Entry, ...] = ()
    by_key: Mapping[tuple[int, int], Entry] = field(default_factory=dict)

def recalculate_split_entries(descents: "Descents", daughter: "Language", states: "Mapping[int, LanguageDraft]") -> SplitEntries:
    """Make, update, or remove the daughter's Entries that splits make, from each link's run (`states`, by link ID).

    Each one is found again by its key, so it keeps its ID from one Recalculation to the next, and it's rebuilt like any inherited Entry:
    its Form and Definitions from what the Changes made, then its Exception on top (see Descents._rebuild). Anything else on it, like its
    Tags, is left alone. One whose split no longer makes it, because the split was removed, turned off, or can't split the Entry any more,
    is removed, and its Exception goes with it.
    """
    lexicon = daughter.lexicon
    existing = {entry.made_by: entry for entry in lexicon if is_split_entry(entry)}
    inherited: list[tuple["Descent", Entry, Entry]] = []
    added: list[Entry] = []
    changed: list[Entry] = []
    by_key: dict[tuple[int, int], Entry] = {}
    for descent in descents.links_into(daughter):
        splits = {change.id for change in descents.changes(descent) if isinstance(change, SemanticSplit)}
        for draft in states[descent.id].made:
            key = draft.made_by
            if key is None or key[0] not in splits or key in by_key:
                continue
            earlier = draft.earlier
            entry = existing.pop(key, None)
            if entry is None:
                etymon = Etymon(descents._new_id(), EtymonKind.INHERITED, earlier.id, descent.id)
                entry = lexicon._add_copy(_stand_in(earlier, draft.form, draft.definitions), [etymon], draft.form)
                lexicon._set_made_by(entry, key)
                added.append(entry)
            else:
                first = next((e for e in entry.etymons if e.kind is EtymonKind.INHERITED), None)
                if first is None or (first.descent_id, first.earlier_entry_id) != (descent.id, earlier.id):
                    # Its split now splits another Entry, so it comes from that one.
                    lexicon._set_etymons(entry, [Etymon(descents._new_id(), EtymonKind.INHERITED, earlier.id, descent.id)])
                    changed.append(entry)
                if descents._rebuild(descent, entry, earlier, draft.form, draft.definitions) and entry not in changed:
                    changed.append(entry)
            by_key[key] = entry
            inherited.append((descent, earlier, entry))
    removed = list(existing.values())
    for entry in removed:
        lexicon.remove(entry, unlink=True)
    return SplitEntries(tuple(inherited), tuple(added), tuple(changed), tuple(removed), by_key)

def forget_splits(daughter: "Language", change_ids: Iterable[int]):
    """Make the Entries these splits made into the daughter's own Entries, for when their link goes, so Recalculation leaves them alone."""
    ids = set(change_ids)
    for entry in daughter.lexicon:
        if entry.made_by is not None and entry.made_by[0] in ids:
            daughter.lexicon._set_made_by(entry, None)

def split_text(descents: "Descents", entry: Entry) -> str | None:
    """Which split made an Entry, like "split off by Semantic split from Proto-Test", or None for one no split made."""
    if not is_split_entry(entry):
        return None
    assert entry.made_by is not None
    for descent in descents:
        for change in descents.changes(descent):
            if change.id == entry.made_by[0] and isinstance(change, SemanticSplit):
                return f"split off by {change.name or SPLIT_NAME} from {descents.parent_of(descent).name}"
    return None

def definitions_text(definitions: Sequence[DefinitionContent]) -> str:
    """The Glosses of some Definitions, one Definition after another, like "bank; shore | moneylender's bench"."""
    return " | ".join("; ".join(d.glosses) or "(no Gloss)" for d in definitions)

def _positions_text(group: Sequence[int]) -> str:
    return f"Definition{'s' if len(group) > 1 else ''} {' + '.join(str(p + 1) for p in group)}"

def _joined(first: Sequence[str], second: Sequence[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys((*first, *second)))

def _stand_in(earlier: Entry, form: Form, definitions: Iterable[DefinitionContent]) -> Entry:
    # The Lexicon copies an Entry from an Entry, so the new Entry's Form and Definitions go in a stand-in that's never added anywhere.
    return Entry(earlier.id, form, [Definition(0, d.glosses, d.terms, d.description, d.concept_reference) for d in definitions])

__all__ = ["MERGER_NAME", "SPLIT_NAME", "SemanticMerger", "SemanticSplit", "SplitEntries", "check_groups", "check_merger", "definitions_text",
           "evolve_part", "forget_splits", "is_split_entry", "kind_description", "merge_definitions", "recalculate_split_entries", "split_text"]
