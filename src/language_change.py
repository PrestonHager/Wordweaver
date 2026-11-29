# language_change.py
#
# The Language Change framework: what every kind of Change on a Descent link has, whatever it changes.
# Only Sound Changes are built so far (sound_change.py). Semantic, Grammatical, and Syntactic Changes subclass LanguageChange the same way.
# Ordering, Scope, Stages, and Exceptions only ever go through what's here, so they work for every kind.

from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from enum import IntEnum
from typing import TYPE_CHECKING

from lexicon import Entry, Form

# The Project module imports this one through the Descent module, so we only import the Language back for type checking.
if TYPE_CHECKING:
    from wordweaver_project import Language

class ChangeKind(IntEnum):
    """Which kind of Language Change it is. The values match the file format's, and 0 is never used."""
    SOUND = 1
    # SEMANTIC, GRAMMATICAL, and SYNTACTIC come with the Changes spec.

class ScopeKind(IntEnum):
    """How a Scope picks Entries. The values match the file format's, and 0 is never used."""
    # Every Entry that matches, like a sound law.
    REGULAR = 1
    # SPORADIC, a chosen list of Entries, comes later.

@dataclass(frozen=True)
class Scope:
    """Which Entries a Language Change applies to. Every Change is Regular for now, so it applies to every Entry it matches.

    Sporadic Scopes and filters by Part of Speech, Inflection Class, or Tag come later, as more fields here.
    """
    kind: ScopeKind = ScopeKind.REGULAR

    def includes(self, entry: Entry) -> bool:
        """Whether the Change gets a turn on an Entry, given as the parent Entry it's inherited from.

        It still has to match, so a Sound Change only does anything where its notation fits the Form.
        """
        return self.kind is ScopeKind.REGULAR

REGULAR = Scope()

@dataclass(frozen=True)
class ChangeProblem:
    """Something a Change couldn't do to one Entry, so it skipped it, like a Form it couldn't split into syllables.

    `entry` is the parent Entry the inherited Entry comes from, and `message` says what went wrong, for the user.
    """
    entry: Entry
    change: "LanguageChange"
    message: str

@dataclass(frozen=True)
class Draft:
    """An inherited Entry partway along a Descent link: what the Changes so far have made of the parent Entry.

    `earlier` is the parent Entry it starts from, which Scopes check. Each Change gives back a new Draft.
    Only the Form changes for now. The Definitions and Paradigm join it when Changes that alter them come.
    """
    earlier: Entry
    form: Form
    # What the Changes so far couldn't do to it, in the order they ran.
    problems: tuple[ChangeProblem, ...] = ()

    @classmethod
    def of(cls, earlier: Entry, form: Form | None=None) -> "Draft":
        """Start a Draft from the parent Entry, before any Change has run. `form` starts from another Form, like a Paradigm cell."""
        return cls(earlier, earlier.form if form is None else form)

    def with_form(self, form: Form) -> "Draft":
        return replace(self, form=form)

    def with_problem(self, change: "LanguageChange", message: str) -> "Draft":
        """The same Draft, noting that `change` skipped it and why."""
        return replace(self, problems=(*self.problems, ChangeProblem(self.earlier, change, message)))

class LanguageChange(ABC):
    """One Change on a Descent link that turns a parent Language's features into a daughter's.

    Every Change has a kind, a Scope, an enabled flag, a technical name like "Lenition", and a plain description like "a sound softens".
    The name and description are the user's own and can be blank. The kind decides what the rest of the Change holds.
    A Descent link runs its enabled Changes in order, each one on what the ones before it made.
    """

    # Each subclass sets its own kind.
    kind: ChangeKind

    def __init__(self, id: int, name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR):
        # Changes are made by Descents, which hands out the ID and keeps their order.
        self._id = id
        self.name = name
        self.description = description
        self.enabled = enabled
        self._scope = scope

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        """The technical name, like "Lenition". Blank means it doesn't have one."""
        return self._name

    @name.setter
    def name(self, name: str):
        self._name = name.strip()

    @property
    def description(self) -> str:
        """The plain description, like "a sound softens between vowels". Blank means it doesn't have one."""
        return self._description

    @description.setter
    def description(self, description: str):
        self._description = description.strip()

    @property
    def enabled(self) -> bool:
        """Whether the Change runs. A turned-off Change stays in its place on the link, but Recalculation skips it."""
        return self._enabled

    @enabled.setter
    def enabled(self, enabled: bool):
        self._enabled = bool(enabled)

    @property
    def scope(self) -> Scope:
        return self._scope

    def is_live_in(self, parent: "Language") -> bool:
        """Whether everything the Change points at in the parent Language is still there.

        A Change that isn't, like a Sound Change whose Phoneme Class was removed, stops counting: Recalculation skips it and it isn't saved,
        the same as an Allophone Rule whose Phoneme is gone.
        """
        return True

    def run(self, draft: Draft) -> Draft:
        """Run the Change on a Draft, if its Scope includes the Entry. Being turned off is up to the caller, so this runs it anyway."""
        if not self._scope.includes(draft.earlier):
            return draft
        return self._apply(draft)

    @abstractmethod
    def _apply(self, draft: Draft) -> Draft:
        """Do the Change to one Draft that's in its Scope, giving back a new Draft. Each kind does its own thing here."""

    @property
    @abstractmethod
    def notation(self) -> str:
        """The Change written out short, like p > b / V_V for a Sound Change."""

    def __str__(self) -> str:
        return self.notation

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.id} {self.notation}>"

__all__ = ["REGULAR", "ChangeKind", "ChangeProblem", "Draft", "LanguageChange", "Scope", "ScopeKind"]
