# category_change.py
#
# The first Grammatical Changes (#118): adding or removing a Grammatical Category, or one of a Category's Values, on a Descent link,
# so a daughter can gain or lose distinctions like dual number.
# They only change the Grammar (see LanguageChange._apply_grammar), so the daughter's Paradigms grow or shrink to match when it's Recalculated:
# a Paradigm has a cell for every combination of Values (grammar.Grammar.paradigm).
# Each is written in a short notation, like the Sound Changes it sits with:
#   +Category Aspect [Verb]: perfective (PFV), imperfective (IPFV)    adds a Category for verbs, with two Values
#   -Category Case                                                    removes a Category and all its Values
#   +Value Number: dual (DU)                                          adds a Value to a Category, at the end
#   -Value Number: dual                                               removes one Value
# Names are read against the Grammar just before the Change, so a Change can remove a Value an earlier Change on the link added.

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Protocol

from grammar_draft import CategoryDraft, DraftKey, GrammarDraft, ValueDraft
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, Scope
from sound_change import NotationError

if TYPE_CHECKING:
    from grammar import Grammar
    from wordweaver_project import Language

# Characters a new Category's or Value's name can't have, since the notation uses them.
_RESERVED = ":,[]()"
_NOTATION = re.compile(r"^\s*([+\-−])\s*(category|value)\b(.*)$", re.IGNORECASE | re.DOTALL)
_HOW = ("Write it like +Category Aspect [Verb]: perfective (PFV), imperfective (IPFV), -Category Case, "
        "+Value Number: dual (DU), or -Value Number: dual")

@dataclass(frozen=True)
class GrammarTarget:
    """A Category or Value a Change points at, as it is just before the Change runs.

    `key` is its draft key (grammar_draft.DraftKey), so the Change follows the same record even when it's renamed.
    `from_parent` says whether it's the parent's own record, or one an earlier Change on the link made, since a parent's record
    that's gone stops the Change counting, like a Sound Change whose Class is removed (see LanguageChange.is_live_in).
    `name` is what it was called when the Change was written, and `category_name` is a Value's Category's, both only for the notation.
    """
    key: DraftKey
    name: str
    from_parent: bool = True
    category_name: str = ""

@dataclass(frozen=True)
class NewValue:
    """A Value a Change adds, by name and abbreviation, like dual (DU)."""
    name: str
    abbreviation: str = ""

    @property
    def text(self) -> str:
        return f"{self.name} ({self.abbreviation})" if self.abbreviation else self.name

@dataclass(frozen=True)
class CategoryEdit:
    """What a Category Change does. `kind` is ChangeKind.CATEGORY or ChangeKind.VALUE, and `removes` says whether it adds or removes one.

    - Adding a Category: `name`, the Parts of Speech it applies to (the parent's), and its Values in order. `target` is None.
    - Removing a Category: `target` is the Category.
    - Adding a Value: `target` is its Category, and `name` and `abbreviation` are the new Value's.
    - Removing a Value: `target` is the Value.
    """
    kind: ChangeKind
    removes: bool
    target: GrammarTarget | None = None
    name: str = ""
    abbreviation: str = ""
    parts_of_speech: tuple[GrammarTarget, ...] = ()
    values: tuple[NewValue, ...] = ()

    def __post_init__(self):
        if self.kind not in (ChangeKind.CATEGORY, ChangeKind.VALUE):
            raise ValueError("A Category Change either adds or removes a Category or a Value")
        if (self.target is None) != (self.kind is ChangeKind.CATEGORY and not self.removes):
            raise ValueError("Only a Change that adds a Category has no Category or Value to point at")
        if not self.removes and not self.name.strip():
            raise ValueError("A new Category or Value needs a name")

    @property
    def notation(self) -> str:
        sign = "-" if self.removes else "+"
        word = "Category" if self.kind is ChangeKind.CATEGORY else "Value"
        if self.kind is ChangeKind.CATEGORY and self.removes:
            assert self.target is not None
            return f"{sign}{word} {self.target.name}"
        if self.kind is ChangeKind.CATEGORY:
            text = f"{sign}{word} {self.name}"
            if self.parts_of_speech:
                text += f" [{', '.join(p.name for p in self.parts_of_speech)}]"
            if self.values:
                text += f": {', '.join(v.text for v in self.values)}"
            return text
        assert self.target is not None
        if self.removes:
            return f"{sign}{word} {self.target.category_name}: {self.target.name}"
        return f"{sign}{word} {self.target.name}: {NewValue(self.name, self.abbreviation).text}"

class CategoryChange(LanguageChange):
    """A Grammatical Change that adds or removes a Grammatical Category or a Value (see CategoryEdit), like gaining a dual.

    Adding a Value gives the daughter's Paradigms new cells for it, which its rules fill like any other cell.
    Removing a Value drops its cells and every Inflection rule that marks it, the same as removing a Value by hand (grammar.Grammar.remove_value):
    dropping only the Value from a fused rule would make the rule mark more cells than before.
    Removing a Category removes all its Values that way. The daughter's records come from the Change, so they keep their IDs across
    Recalculations, and hand edits to them are kept as Grammar Exceptions, like any inherited record.
    It doesn't touch any Entry, so its Scope doesn't matter, and Previews and Traces of Entries don't show it. See grammar_preview for how to see it.
    """

    def __init__(self, id: int, edit: CategoryEdit, name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        self.edit = edit

    @property
    def edit(self) -> CategoryEdit:
        return self._edit

    @edit.setter
    def edit(self, edit: CategoryEdit):
        # Descents.set_category_notation rewrites it, which can change it from a Category Change to a Value one.
        self._edit = edit
        self.kind = edit.kind

    @property
    def notation(self) -> str:
        return self._edit.notation

    @property
    def removes(self) -> bool:
        return self._edit.removes

    def is_live_in(self, parent: "Language") -> bool:
        """Whether the parent still has the Category or Value it points at, if it's the parent's. One an earlier Change makes always counts."""
        target = self._edit.target
        if target is not None and target.from_parent and not _parent_has(parent.grammar, target, self._points_at_value):
            return False
        return super().is_live_in(parent)

    @property
    def _points_at_value(self) -> bool:
        return self._edit.kind is ChangeKind.VALUE and self._edit.removes

    def made_keys(self) -> list[DraftKey]:
        """The keys of the records it makes: a new Category's and then its Values', or a new Value's. Each is the Change's ID and a number."""
        edit = self._edit
        if edit.removes:
            return []
        if edit.kind is ChangeKind.VALUE:
            return [(self.id, 0)]
        return [(self.id, n) for n in range(len(edit.values) + 1)]

    def fingerprint_inputs(self) -> tuple[object, ...]:
        """What it changes that the notation doesn't say: the records it points at, by key, since the names in the notation can go stale."""
        edit = self._edit
        target = None if edit.target is None else (edit.target.key, edit.target.from_parent)
        return (target, tuple(p.key for p in edit.parts_of_speech))

    def _apply(self, draft: Draft) -> Draft:
        return draft

    def _apply_grammar(self, grammar: GrammarDraft) -> GrammarDraft:
        # A record it points at that isn't there any more, or a new name that's taken by then, does nothing, so the rest still runs.
        edit = self._edit
        if edit.kind is ChangeKind.CATEGORY and not edit.removes:
            if _find(grammar.categories, edit.name) is not None:
                return grammar
            parts = {p.key for p in grammar.parts_of_speech}
            keys = self.made_keys()
            values = tuple(ValueDraft(key, v.name, v.abbreviation) for key, v in zip(keys[1:], _unique(edit.values)))
            category = CategoryDraft(keys[0], edit.name, tuple(p.key for p in edit.parts_of_speech if p.key in parts), values)
            return grammar.with_category(category)
        assert edit.target is not None
        if edit.kind is ChangeKind.CATEGORY:
            category = grammar.category(edit.target.key)
            if category is None:
                return grammar
            return without_values(replace(grammar, categories=tuple(c for c in grammar.categories if c.key != category.key)),
                                  [v.key for v in category.values])
        if not edit.removes:
            category = grammar.category(edit.target.key)
            if category is None or _find(category.values, edit.name) is not None:
                return grammar
            return grammar.with_category(replace(category, values=(*category.values, ValueDraft(self.made_keys()[0], edit.name, edit.abbreviation))))
        category = grammar.category_of(edit.target.key)
        if category is None:
            return grammar
        kept = tuple(v for v in category.values if v.key != edit.target.key)
        return without_values(grammar.with_category(replace(category, values=kept)), [edit.target.key])

def without_values(grammar: GrammarDraft, keys: Iterable[DraftKey]) -> GrammarDraft:
    """The draft with every Inflection rule that marks any of these Values dropped, once the Values themselves are gone."""
    gone = set(keys)
    classes = tuple(replace(c, rules=tuple(r for r in c.rules if not gone & set(r.value_keys))) for c in grammar.inflection_classes)
    return replace(grammar, inflection_classes=classes)

def is_category_notation(text: str) -> bool:
    """Whether some notation is a Category Change's, like +Value Number: dual, rather than a Sound Change's."""
    return _NOTATION.match(text) is not None

def read_category_notation(text: str, before: GrammarDraft, parent: "Grammar") -> CategoryEdit:
    """Read Category Change notation (see the top of this module) against the Grammar just before the Change, and the parent's Grammar.

    Names are matched ignoring case and spaces around them.

    :raises NotationError: If it can't be read, or names a Category, Value, or Part of Speech that isn't there, or adds one whose name is taken.
    """
    match = _NOTATION.match(text)
    if match is None:
        raise NotationError(f"That isn't a Category Change. {_HOW}")
    removes = match.group(1) != "+"
    kind = ChangeKind.CATEGORY if match.group(2).casefold() == "category" else ChangeKind.VALUE
    rest = match.group(3).strip()
    if kind is ChangeKind.CATEGORY and removes:
        return CategoryEdit(kind, True, _target(before, parent, _category(before, rest)))
    if kind is ChangeKind.CATEGORY:
        head, _, values_text = rest.partition(":")
        name, parts = head, ""
        if "[" in head:
            name, _, parts = head.partition("[")
            if not parts.rstrip().endswith("]"):
                raise NotationError(f"Close the Parts of Speech with ], like +Category Aspect [Verb]. {_HOW}")
            parts = parts.rstrip()[:-1]
        name = _new_name(name, "Category")
        if _find(before.categories, name) is not None:
            raise NotationError(f"There's already a Category called {name} by then")
        part_targets = []
        for part_name in (p.strip() for p in parts.split(",")):
            if not part_name:
                continue
            part = _find(before.parts_of_speech, part_name)
            if part is None:
                raise NotationError(f"There's no Part of Speech called {part_name}")
            part_targets.append(GrammarTarget(part.key, part.name))
        values = _read_values(values_text) if values_text.strip() else []
        names = [v.name.casefold() for v in values]
        if len(set(names)) != len(names):
            raise NotationError("Each of a Category's Values needs a name of its own")
        return CategoryEdit(kind, False, None, name, "", tuple(dict.fromkeys(part_targets)), tuple(values))
    category_name, colon, value_text = rest.partition(":")
    if not colon or not value_text.strip():
        raise NotationError(f"Name the Category and then the Value, like {'-' if removes else '+'}Value Number: dual. {_HOW}")
    category = _category(before, category_name)
    if removes:
        value = _find(category.values, value_text)
        if value is None:
            raise NotationError(f"{category.name} has no Value called {value_text.strip()} by then")
        return CategoryEdit(kind, True, _target(before, parent, value, category))
    new = _read_values(value_text)
    if len(new) != 1:
        raise NotationError("Add one Value at a time, like +Value Number: dual (DU)")
    if _find(category.values, new[0].name) is not None:
        raise NotationError(f"{category.name} already has a Value called {new[0].name} by then")
    return CategoryEdit(kind, False, _target(before, parent, category), new[0].name, new[0].abbreviation)

def grammar_preview(change: CategoryChange, before: GrammarDraft) -> GrammarDraft:
    """What a Category Change makes of the Grammar just before it, even when it's turned off. Descents.grammar_before gives `before`."""
    return change._apply_grammar(before)

def _read_values(text: str) -> list[NewValue]:
    values = []
    for item in text.split(","):
        item = item.strip()
        abbreviation = ""
        if "(" in item:
            item, _, abbreviation = item.partition("(")
            if not abbreviation.rstrip().endswith(")"):
                raise NotationError(f"Close a Value's abbreviation with ), like dual (DU). {_HOW}")
            abbreviation = abbreviation.rstrip()[:-1].strip()
            if any(c in abbreviation for c in _RESERVED):
                raise NotationError(f"An abbreviation can't have any of {' '.join(_RESERVED)} in it")
        values.append(NewValue(_new_name(item, "Value"), abbreviation))
    return values

def _new_name(name: str, what: str) -> str:
    name = name.strip()
    if not name:
        raise NotationError(f"The new {what} needs a name. {_HOW}")
    if any(c in name for c in _RESERVED):
        raise NotationError(f"A {what}'s name can't have any of {' '.join(_RESERVED)} in it, since the notation uses them")
    return name

def _category(draft: GrammarDraft, name: str) -> CategoryDraft:
    category = _find(draft.categories, name)
    if category is None:
        raise NotationError(f"There's no Category called {name.strip()} by then" if name.strip() else f"Name the Category. {_HOW}")
    return category

def _target(before: GrammarDraft, parent: "Grammar", record: CategoryDraft | ValueDraft, category: CategoryDraft | None=None) -> GrammarTarget:
    # Parent records keep their own ID as the key's source and 0 as its part. IDs are unique across the Project, so no Change has the same one.
    source, part = record.key
    from_parent = part == 0 and (parent.get_value(source) if isinstance(record, ValueDraft) else parent.get_category(source)) is not None
    return GrammarTarget(record.key, record.name, from_parent, category.name if category is not None else "")

def _parent_has(grammar: "Grammar", target: GrammarTarget, is_value: bool) -> bool:
    source, part = target.key
    if part != 0:
        return False
    return (grammar.get_value(source) if is_value else grammar.get_category(source)) is not None

class _Named(Protocol):
    @property
    def name(self) -> str: ...

def _find[T: _Named](records: Iterable[T], name: str) -> T | None:
    wanted = name.strip().casefold()
    return next((r for r in records if r.name.strip().casefold() == wanted), None)

def _unique(values: Iterable[NewValue]) -> list[NewValue]:
    seen: set[str] = set()
    kept = []
    for value in values:
        if value.name.casefold() not in seen:
            seen.add(value.name.casefold())
            kept.append(value)
    return kept

__all__ = ["CategoryChange", "CategoryEdit", "GrammarTarget", "NewValue", "grammar_preview", "is_category_notation", "read_category_notation",
           "without_values"]
