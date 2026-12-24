# competing_forms.py
#
# Competing Forms: when a daughter has two parents that both inherited the same word, Recalculation makes one Entry for it,
# with an inherited Etymon down each link. If the links give it different Forms, the app doesn't guess:
# the Entry is flagged until the user picks one, and the pick is kept as an Exception (see descent_exception.py).
# The Descent module calls into this one from Recalculation, and wraps the rest as Descents methods.

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from lexicon import Entry, EtymonKind, Form

if TYPE_CHECKING:
    from descent import Descent, Descents
    from wordweaver_project import Language

@dataclass(frozen=True)
class CompetingForm:
    """The Form one parent gives an inherited Entry: the parent Entry after the link's Changes, before any Exception."""
    descent: "Descent"
    earlier: Entry
    form: Form

def ancestor_ids(descents: "Descents", entry: Entry) -> frozenset[int]:
    """The IDs of the oldest Entries an Entry was inherited from, following inherited Etymons up the family.

    An Entry with no inherited Etymon (a Coinage or a Borrowing) is its own ancestor. Two Entries in different Languages that share
    one are the same inherited word, like a Proto-Language word that came down two lines of descent.
    """
    found: set[int] = set()
    seen: set[int] = set()
    stack = [entry]
    while stack:
        current = stack.pop()
        if current.id in seen:
            continue
        seen.add(current.id)
        earlier = list(_inherited_earlier(descents, current))
        if not earlier and not _is_inherited(current):
            found.add(current.id)
        stack.extend(earlier)
    return frozenset(found)

class SharedAncestors:
    """Finds the daughter's inherited Entry that a parent Entry should join, during one Recalculation.

    A parent Entry joins an Entry that shares an ancestor with it and doesn't have an Etymon down the same link yet.
    """

    def __init__(self, descents: "Descents", daughter: "Language"):
        self._descents = descents
        self._daughter = daughter
        self._by_ancestor: dict[int, list[Entry]] = {}
        for entry in daughter.lexicon:
            # An Entry a Change made, like a split's, isn't one another parent's Entry joins: it's found by its Change.
            if _is_inherited(entry) and entry.made_by is None:
                self.add(entry, ancestor_ids(descents, entry))

    def add(self, entry: Entry, ancestors: Iterable[int]):
        """Note an inherited Entry, under the ancestors it came from."""
        for ancestor in ancestors:
            entries = self._by_ancestor.setdefault(ancestor, [])
            if entry not in entries:
                entries.append(entry)

    def match(self, descent: "Descent", earlier: Entry) -> Entry | None:
        """The daughter's Entry that `earlier`, a parent Entry on `descent`, shares an ancestor with, or None."""
        if len(self._descents.links_into(self._daughter)) < 2:
            return None
        ancestors = ancestor_ids(self._descents, earlier)
        for ancestor in sorted(ancestors):
            for entry in self._by_ancestor.get(ancestor, []):
                if entry in self._daughter.lexicon and not any(e.descent_id == descent.id for e in entry.etymons):
                    return entry
        return None

def competing_forms(descents: "Descents", entry: Entry) -> list[CompetingForm]:
    """The Form each parent gives an inherited Entry, one for each of its inherited Etymons whose parent Entry is still there.

    They're in the Entry's Etymon order, so the first is from the link it takes its Definitions, Grammar, and Paradigm from.
    """
    forms: list[CompetingForm] = []
    for etymon in entry.etymons:
        if etymon.kind is not EtymonKind.INHERITED or etymon.descent_id is None:
            continue
        descent = descents.get(etymon.descent_id)
        if descent is None or entry not in descents.daughter_of(descent).lexicon:
            continue
        earlier = descents.parent_of(descent).lexicon.get(etymon.earlier_entry_id)
        if earlier is not None:
            forms.append(CompetingForm(descent, earlier, descents.evolve(descent, earlier).form))
    return forms

def has_competing_forms(descents: "Descents", entry: Entry) -> bool:
    """Whether the parents give an Entry more than one Form, whether or not one was picked."""
    return len({candidate.form for candidate in competing_forms(descents, entry)}) > 1

def is_unpicked(descents: "Descents", entry: Entry) -> bool:
    """Whether an Entry has competing Forms and no Form picked for it yet. A Form kept as an Exception counts as the pick."""
    if not has_competing_forms(descents, entry):
        return False
    exception = descents.exception_of(entry)
    return exception is None or exception.form is None

def _is_inherited(entry: Entry) -> bool:
    return any(e.kind is EtymonKind.INHERITED and e.descent_id is not None for e in entry.etymons)

def _inherited_earlier(descents: "Descents", entry: Entry) -> Iterable[Entry]:
    # The parent Entries an Entry came from, down each of its inherited Etymons.
    for etymon in entry.etymons:
        if etymon.kind is not EtymonKind.INHERITED or etymon.descent_id is None:
            continue
        descent = descents.get(etymon.descent_id)
        if descent is None:
            continue
        earlier = descents.parent_of(descent).lexicon.get(etymon.earlier_entry_id)
        if earlier is not None:
            yield earlier

__all__ = ["CompetingForm", "SharedAncestors", "ancestor_ids", "competing_forms", "has_competing_forms", "is_unpicked"]
