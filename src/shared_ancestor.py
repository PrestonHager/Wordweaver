# shared_ancestor.py
#
# Suggesting a shared ancestor: when two or more daughters of one parent start with the same Changes, those Changes could happen once,
# in a Language between the parent and the daughters. Accepting a suggestion makes that Language the way Promotion does (see promote.py):
# the first daughter's link is split after the shared Changes, and the others are moved to start at the new Language, without them.
# Nothing changes until a suggestion is accepted, and the daughters' Forms come out the same when they're Recalculated (ADR 0001).

from dataclasses import dataclass
from typing import TYPE_CHECKING

from language_change import LanguageChange
from promote import _split

if TYPE_CHECKING:
    from descent import Descent, Descents
    from wordweaver_project import Language, LanguageKind, Project

@dataclass(frozen=True)
class SharedAncestor:
    """A suggested shared ancestor: daughters of `parent` whose links all start with the same Changes.

    `links` are the links from the parent to those daughters, oldest first, and `changes` the shared Changes, as they are on the first link.
    """
    parent: "Language"
    links: "tuple[Descent, ...]"
    changes: tuple[LanguageChange, ...]

    @property
    def count(self) -> int:
        """How many Changes are shared."""
        return len(self.changes)

def same_change(one: LanguageChange, other: LanguageChange) -> bool:
    """Whether two Changes on links from the same parent do the same thing to every Entry.

    They have to be the same kind with the same notation, the same Scope (the same picked Entries and filters), and both on or both off.
    A Change that's off has to match one that's off, so the ancestor's link has the same list as each daughter's.
    The technical name and plain description don't count, since they don't change any Form. The ancestor keeps the first link's.
    """
    return (type(one) is type(other) and one.kind == other.kind and one.notation == other.notation and one.enabled == other.enabled
            and one.scope == other.scope)

def shareable(descents: "Descents", descent: "Descent") -> int:
    """How many of a link's first Changes could go into a shared ancestor.

    That's all of them, unless an Exception is attached at one of its Intermediate Stages: it's a hand edit for this daughter only,
    and it would move into the ancestor and so into every daughter, so the shared Changes stop at the first such Stage.
    """
    limit = len(descents.changes(descent))
    for stage in descents.stages(descent):
        if descents.exceptions_at(stage):
            limit = min(limit, stage.position)
    return limit

def shared_count(descents: "Descents", one: "Descent", other: "Descent") -> int:
    """How many Changes two links start with that are the same (see same_change), up to what each can share (see shareable)."""
    limit = min(shareable(descents, one), shareable(descents, other))
    count = 0
    for a, b in zip(descents.changes(one)[:limit], descents.changes(other)[:limit]):
        if not same_change(a, b):
            break
        count += 1
    return count

def shared_ancestors(descents: "Descents", parent: "Language | None"=None) -> list[SharedAncestor]:
    """Every shared ancestor worth suggesting, for one parent or every Language with daughters, parents in Project order.

    For each pair of links from a parent that start with the same Changes, there's a suggestion for that many Changes,
    taking in every daughter of the parent whose link starts with them too. So with daughters A and B sharing two Changes,
    and C sharing only the first, there's one for A and B with two Changes and one for A, B, and C with one.
    For each parent, the ones with the most shared Changes come first, then the ones with more daughters.
    """
    parents = [parent] if parent is not None else [language for language in descents._languages() if descents.links_from(language)]
    found: list[SharedAncestor] = []
    for language in parents:
        links = descents.links_from(language)
        seen: set[tuple[int, tuple[int, ...]]] = set()
        suggestions = []
        for i, one in enumerate(links):
            for other in links[i + 1:]:
                count = shared_count(descents, one, other)
                if count == 0:
                    continue
                group = tuple(link for link in links if link is one or shared_count(descents, one, link) >= count)
                key = (count, tuple(link.id for link in group))
                if key in seen:
                    continue
                seen.add(key)
                suggestions.append(SharedAncestor(language, group, tuple(descents.changes(group[0])[:count])))
        suggestions.sort(key=lambda s: (-s.count, -len(s.links)))
        found.extend(suggestions)
    return found

def suggested_name(descents: "Descents", suggestion: SharedAncestor) -> str:
    """A name for the new Language, like "Proto-Alpha-Beta", made from the daughters' names."""
    return "Proto-" + "-".join(descents.daughter_of(link).name for link in suggestion.links)

def add_shared_ancestor(project: "Project", suggestion: SharedAncestor, name: str, kind: "LanguageKind | None"=None) -> "Language":
    """Accept a suggested shared ancestor, and give back the new Language.

    The new Language goes between the parent and every daughter in the suggestion. It's made the way Promotion makes one
    (see promote.split_link): it gets a copy of the parent's sounds, it has the parent's Language Kind unless `kind` is given,
    and it's Recalculated straight away, so its Lexicon and Grammar come down the link into it.
    - **The link into it** gets the shared Changes, from the first daughter's link, and the Stages before them from every daughter's link.
      A Stage with the same name at the same place as one already there is left out.
    - **Each daughter's link** keeps its ID and now starts at the new Language. It keeps its Changes after the shared ones,
      read against the new Language, and its Stages after them, moved back. The other daughters' copies of the shared Changes are removed.
    - **Exceptions** stay with their daughters: the shared Changes stop before any Stage with Exceptions (see shareable).
    - **The daughters' inherited Etymons** down those links point at the new Language's Entries,
      and their Inherited Grammar at its Grammar records (see Descents.rebase_grammar).

    The daughters' Forms aren't touched. Each shows out of date, and Recalculating it gives the same Forms.

    :raises ValueError: If the suggestion doesn't hold any more: a link is gone or moved, its Changes aren't the same now,
        or a Change after them can't be read against the new Language. Nothing changes then.
    """
    descents = project.descents
    first, *others = suggestion.links
    if not others or suggestion.count == 0:
        raise ValueError("A shared ancestor needs two daughters that start with the same Changes")
    for link in suggestion.links:
        if descents.get(link.id) is not link or descents.parent_of(link) is not suggestion.parent:
            raise ValueError(f"Descent {link.id} isn't a link from {suggestion.parent.name} any more")
    current = descents.changes(first)[:suggestion.count]
    if len(current) < suggestion.count or any(a is not b for a, b in zip(current, suggestion.changes)):
        raise ValueError("The shared Changes changed since the suggestion was made")
    for link in others:
        if shared_count(descents, first, link) < suggestion.count:
            raise ValueError(f"{descents.daughter_of(link).name} doesn't start with the same Changes any more")
    if shareable(descents, first) < suggestion.count:
        raise ValueError(f"{descents.daughter_of(first).name} has an Exception at a Stage among the shared Changes")
    return _split(project, first, suggestion.count, name, kind, siblings=others)

def suggestion_text(descents: "Descents", suggestion: SharedAncestor) -> str:
    """A suggestion in a few words, like "Alpha and Beta start with the same 2 Changes"."""
    names = [descents.daughter_of(link).name for link in suggestion.links]
    daughters = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    changes = "Change" if suggestion.count == 1 else f"{suggestion.count} Changes"
    return f"{daughters} start with the same {changes}"

__all__ = ["SharedAncestor", "add_shared_ancestor", "same_change", "shareable", "shared_ancestors", "shared_count", "suggested_name",
           "suggestion_text"]
