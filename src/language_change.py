# language_change.py
#
# The Language Change framework: what every kind of Change on a Descent link has, whatever it changes.
# Sound Changes (sound_change.py) and Semantic Changes (semantic_change.py) subclass LanguageChange, and Grammatical and Syntactic Changes do the same.
# Ordering, Scope, Stages, and Exceptions only ever go through what's here, so they work for every kind.
# A link's Changes run on a whole Language at once (LanguageDraft): each Entry's Draft and the Grammar's draft (ADR 0005).

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from enum import IntEnum
from typing import TYPE_CHECKING

from descent_exception import DefinitionContent
from grammar_draft import DraftKey, GrammarDraft, RuleDraft
from lexicon import Entry, Form

# The Project module imports this one through the Descent module, so we only import the Language back for type checking.
if TYPE_CHECKING:
    from grammar import InflectionClass, PartOfSpeech
    from leveling import Leveled
    from tags import Tag
    from wordweaver_project import Language

class ChangeKind(IntEnum):
    """Which kind of Language Change it is. The values match the file format's, and 0 is never used."""
    SOUND = 1
    # Semantic Changes (semantic_change.py). Which of the six named kinds it is, like Broadening, is a SemanticKind of its own.
    SEMANTIC = 2
    # A Polysemous Entry splitting into separate Entries, and two Definitions merging into one (polysemy.py).
    SEMANTIC_SPLIT = 3
    SEMANTIC_MERGER = 4
    # 5 to 9 are left for other kinds; Grammatical and Syntactic kinds take 10 on.
    # Grammatical Changes that add or remove a Grammatical Category, or one of its Values (category_change.py).
    CATEGORY = 10
    VALUE = 11
    # Leveling: Irregular Forms from Recalculation become regular (leveling.py, #120).
    LEVELING = 12
    # Grammatical Changes that move Entries between Inflection Classes (analogy.py).
    ANALOGY = 13
    INFLECTION_CLASS_MERGE = 14
    # Reanalysis redraws a word's Morpheme boundaries (reanalysis.py).
    REANALYSIS = 15
    # Fusion merges two Affixes into one (fusion.py).
    FUSION = 16
    # Grammaticalization turns a word into an Affix (grammaticalization.py).
    GRAMMATICALIZATION = 17
    # A Syntactic Change: the basic order of subject, verb, and object changes (word_order_shift.py).
    WORD_ORDER_SHIFT = 18

class ScopeKind(IntEnum):
    """How a Scope picks Entries. The values match the file format's, and 0 is never used."""
    # Every Entry that matches, like a sound law.
    REGULAR = 1
    # Only the Entries the user picked, for one-offs like brid becoming bird.
    SPORADIC = 2

@dataclass(frozen=True)
class Scope:
    """Which Entries a Language Change applies to, checked on the parent Entry each inherited Entry comes from.

    A Regular Scope takes every Entry, and a Sporadic one only the parent Entries in `entry_ids`.
    Either kind can also filter by the parent's Parts of Speech, Inflection Classes, and the Project's Tags.
    An Entry passes a filter when it has any of the filter's values, and it has to pass every filter that has values,
    so Parts of Speech {verb} and Tags {old, rare} take verbs tagged old or rare. A filter with no values doesn't filter.
    Changes are made Regular with no filters. Descents.set_scope changes a Change's Scope.
    """
    kind: ScopeKind = ScopeKind.REGULAR
    # The IDs of the parent Entries a Sporadic Scope takes. A Regular Scope has none.
    entry_ids: frozenset[int] = field(default=frozenset())
    parts_of_speech: "frozenset[PartOfSpeech]" = field(default=frozenset())
    inflection_classes: "frozenset[InflectionClass]" = field(default=frozenset())
    tags: "frozenset[Tag]" = field(default=frozenset())

    def __post_init__(self):
        # Take any iterables, so callers can pass lists.
        for name in ("entry_ids", "parts_of_speech", "inflection_classes", "tags"):
            object.__setattr__(self, name, frozenset(getattr(self, name)))
        if self.kind is ScopeKind.REGULAR and self.entry_ids:
            raise ValueError("A Regular Scope takes every Entry, so it can't have picked Entries. Make it Sporadic instead")

    @classmethod
    def regular(cls, parts_of_speech: "Iterable[PartOfSpeech]"=(), inflection_classes: "Iterable[InflectionClass]"=(),
                tags: "Iterable[Tag]"=()) -> "Scope":
        """Every Entry that passes the filters, or every Entry with none."""
        return cls(ScopeKind.REGULAR, frozenset(), frozenset(parts_of_speech), frozenset(inflection_classes), frozenset(tags))

    @classmethod
    def sporadic(cls, entries: "Iterable[Entry | int]", parts_of_speech: "Iterable[PartOfSpeech]"=(),
                 inflection_classes: "Iterable[InflectionClass]"=(), tags: "Iterable[Tag]"=()) -> "Scope":
        """Only the picked parent Entries (or their IDs) that also pass the filters."""
        ids = frozenset(entry if isinstance(entry, int) else entry.id for entry in entries)
        return cls(ScopeKind.SPORADIC, ids, frozenset(parts_of_speech), frozenset(inflection_classes), frozenset(tags))

    @property
    def is_filtered(self) -> bool:
        """Whether any filter has values."""
        return bool(self.parts_of_speech or self.inflection_classes or self.tags)

    def includes(self, entry: Entry) -> bool:
        """Whether the Change gets a turn on an Entry, given as the parent Entry it's inherited from.

        It still has to match, so a Sound Change only does anything where its notation fits the Form.
        """
        if self.kind is ScopeKind.SPORADIC and entry.id not in self.entry_ids:
            return False
        if self.parts_of_speech and entry.part_of_speech_id not in {p.id for p in self.parts_of_speech}:
            return False
        if self.inflection_classes and not any(_in_class(entry, c) for c in self.inflection_classes):
            return False
        if self.tags and not {t.id for t in self.tags} & set(entry.tag_ids):
            return False
        return True

    def is_live_in(self, parent: "Language") -> bool:
        """Whether every filter with values still has one of them in the parent Language.

        A filter whose values were all removed would match nothing, and saving it without them would make it match everything,
        so the Change stops counting instead, like a Sound Change whose Class is removed. A Sporadic Scope whose Entries are gone still counts,
        and just takes nothing.
        """
        filters = [(self.parts_of_speech, self.live_parts_of_speech(parent)), (self.inflection_classes, self.live_inflection_classes(parent)),
                   (self.tags, self.live_tags(parent))]
        return all(live or not values for values, live in filters)

    def live_entry_ids(self, parent: "Language") -> list[int]:
        """The picked Entries still in the parent's Lexicon, lowest ID first."""
        return sorted(id for id in self.entry_ids if parent.lexicon.get(id) is not None)

    def live_parts_of_speech(self, parent: "Language") -> "list[PartOfSpeech]":
        """The filter's Parts of Speech still in the parent's Grammar, in its order."""
        return [p for p in parent.grammar.parts_of_speech if p in self.parts_of_speech]

    def live_inflection_classes(self, parent: "Language") -> "list[InflectionClass]":
        """The filter's Inflection Classes still in the parent's Grammar, in its order."""
        return [c for c in parent.grammar.inflection_classes if c in self.inflection_classes]

    def live_tags(self, parent: "Language") -> "list[Tag]":
        """The filter's Tags still in the Project, lowest ID first."""
        tags = parent.lexicon.tags
        return sorted((t for t in self.tags if tags is None or t in tags), key=lambda t: t.id)

def _in_class(entry: Entry, inflection_class: "InflectionClass") -> bool:
    # Whether an Entry inflects by a Class. An Entry that didn't pick one uses its Part of Speech's default.
    if entry.part_of_speech_id != inflection_class.part_of_speech_id:
        return False
    if entry.inflection_class_id is None:
        return inflection_class.is_default
    return entry.inflection_class_id == inflection_class.id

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
class MorphemeKey:
    """One Morpheme in a Draft's breakdown: a parent Entry, by ID, or an Entry a Change makes, by the Change's ID and which one it is.

    Recalculation turns it into the daughter's Entry: the one inherited from that parent Entry down the same link, or the one the Change made.
    """
    earlier_id: int | None = None
    made_by: tuple[int, int] | None = None

    def __post_init__(self):
        if (self.earlier_id is None) == (self.made_by is None):
            raise ValueError("A Morpheme in a breakdown is either a parent Entry or one a Change makes")

@dataclass(frozen=True)
class Draft:
    """An inherited Entry partway along a Descent link: what the Changes so far have made of the parent Entry.

    `earlier` is the parent Entry it starts from, which Scopes check. Each Change gives back a new Draft.
    Sound Changes change its Form, and Semantic Changes its Definitions, which start as the parent Entry's, in order.
    Left out, the Definitions are the parent Entry's. The Inflection Class it inflects by can change too (see analogy.py),
    and a Reanalysis can redraw its Morpheme breakdown.
    """
    earlier: Entry
    form: Form
    # What the Changes so far couldn't do to it, in the order they ran.
    problems: tuple[ChangeProblem, ...] = ()
    # The Entry's Paradigm as the last Leveling in its Scope made it regular, which the Paradigm pass starts its cells from (see leveling.py).
    leveled: "Leveled | None" = None
    # The Inflection Class it inflects by, by its key in the Grammar's draft, when a Change like Analogy moved it to another one.
    # None means the parent Entry's own Class.
    inflection_class_key: DraftKey | None = None
    # The word's Morpheme breakdown, once a Change has redrawn it. None keeps the parent Entry's.
    morphemes: tuple[MorphemeKey, ...] | None = None
    # A Draft of an Entry a Change made, like a Morpheme a Reanalysis split off, is keyed by the Change's ID and which one it is.
    # Its `earlier` is a stand-in that's in no Lexicon, with ID 0, holding the Definitions and Morpheme role the Change gave it,
    # except for a Semantic split's (polysemy.py), whose `earlier` is the parent Entry it splits, so Scopes see the same Entry.
    made_by: tuple[int, int] | None = None
    # What each of its Definitions says now, in order. The daughter's Entry keeps its own Definition IDs, matched up by position.
    definitions: tuple[DefinitionContent, ...] = None  # pyright: ignore[reportAssignmentType]  Filled in from `earlier` when it's left out.

    def __post_init__(self):
        if self.definitions is None:
            object.__setattr__(self, "definitions", tuple(DefinitionContent.of(d) for d in self.earlier.definitions))
        else:
            object.__setattr__(self, "definitions", tuple(self.definitions))

    @classmethod
    def of(cls, earlier: Entry, form: Form | None=None) -> "Draft":
        """Start a Draft from the parent Entry, before any Change has run. `form` starts from another Form, like a Paradigm cell."""
        return cls(earlier, earlier.form if form is None else form)

    def with_form(self, form: Form) -> "Draft":
        return replace(self, form=form)

    def with_inflection_class(self, key: DraftKey) -> "Draft":
        """The same Draft, inflecting by the Class with this key in the Grammar's draft."""
        return replace(self, inflection_class_key=key)
    def with_definitions(self, definitions: Iterable[DefinitionContent]) -> "Draft":
        return replace(self, definitions=tuple(definitions))

    def with_problem(self, change: "LanguageChange", message: str) -> "Draft":
        """The same Draft, noting that `change` skipped it and why."""
        return replace(self, problems=(*self.problems, ChangeProblem(self.earlier, change, message)))

    def with_morphemes(self, morphemes: Iterable[MorphemeKey]) -> "Draft":
        return replace(self, morphemes=tuple(morphemes))

@dataclass(frozen=True)
class LanguageDraft:
    """A whole Language partway along a Descent link: a Draft for each of the parent's Entries, in Lexicon order, and the Grammar's draft.

    Recalculation runs every Change on one of these in turn (see LanguageChange.run_language), so a Change can see and change the whole
    Language: a Sound Change works Entry by Entry, and a Grammatical Change can change the Grammar and the Entries together.
    An Intermediate Stage is one of these too, after the Changes before it.
    `made` has Drafts of the Entries Changes made along the way, like the Morphemes a Reanalysis splits off or the Entries a split gives
    a Polysemous Entry's Definitions, which the later Changes run on too.
    """
    entries: tuple[Draft, ...]
    grammar: GrammarDraft
    made: tuple[Draft, ...] = ()

    @classmethod
    def of(cls, parent: "Language") -> "LanguageDraft":
        """Start from the parent Language as it is, before any Change has run."""
        return cls(tuple(Draft.of(entry) for entry in parent.lexicon), GrammarDraft.of(parent.grammar))

    def entry(self, earlier: Entry | int) -> Draft | None:
        """The Draft of one parent Entry, or its ID, or None if it isn't in the draft."""
        id = earlier if isinstance(earlier, int) else earlier.id
        return next((draft for draft in self.entries if draft.earlier.id == id), None)

    def made_entry(self, made_by: tuple[int, int]) -> Draft | None:
        """The Draft of an Entry a Change made, by its key (see Draft.made_by), or None if it isn't in the draft."""
        return next((draft for draft in self.made if draft.made_by == made_by), None)

    def affix_of(self, rule: RuleDraft) -> Draft | None:
        """The Draft of the Affix a drafted rule attaches: the parent Entry's, or the one a Change made. None for a Root change."""
        if rule.affix_made_by is not None:
            return self.made_entry(rule.affix_made_by)
        return self.entry(rule.affix_id) if rule.affix_id else None

    def with_entries(self, entries: Iterable[Draft]) -> "LanguageDraft":
        return replace(self, entries=tuple(entries))

    def with_grammar(self, grammar: GrammarDraft) -> "LanguageDraft":
        return replace(self, grammar=grammar)

    def with_made(self, made: Iterable[Draft]) -> "LanguageDraft":
        return replace(self, made=tuple(made))

    @property
    def problems(self) -> tuple[ChangeProblem, ...]:
        """What the Changes so far couldn't do, Entry by Entry, then on the Entries Changes made."""
        return tuple(problem for draft in (*self.entries, *self.made) for problem in draft.problems)

class LanguageChange(ABC):
    """One Change on a Descent link that turns a parent Language's features into a daughter's.

    Every Change has a kind, a Scope, an enabled flag, a technical name like "Lenition", and a plain description like "a sound softens".
    The name and description are the user's own and can be blank. The kind decides what the rest of the Change holds.
    A Descent link runs its enabled Changes in order, each one on what the ones before it made.
    """

    # Each subclass sets its own kind.
    kind: ChangeKind
    # Whether it can have a Scope. A Change to the whole Language, like a Word Order Shift, can't, so Descents.set_scope refuses one.
    has_scope: bool = True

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
        the same as an Allophone Rule whose Phoneme is gone. This checks the Scope (see Scope.is_live_in), so each kind adds its own
        checks on top of this one's.
        """
        return self._scope.is_live_in(parent)

    def run(self, draft: Draft) -> Draft:
        """Run the Change on one Entry's Draft, if its Scope includes the Entry. Being turned off is up to the caller, so this runs it anyway.

        This is what Paradigm cells, Previews, and Traces use, since they follow one Entry. A Change that only changes the Grammar gives the Draft back as it is.
        """
        if not self._scope.includes(draft.earlier):
            return draft
        return self._apply(draft)

    def run_language(self, draft: LanguageDraft) -> LanguageDraft:
        """Run the Change on a whole Language, which is how Recalculation and Stages run it.

        It runs `run` on every Entry's Draft, and on the Entries earlier Changes made, then `_apply_grammar` on the Grammar's draft.
        A kind that has to see the Entries and the Grammar together, like Grammaticalization turning a word into an Affix, overrides this instead.
        Being turned off is up to the caller, so this runs it anyway.
        """
        return replace(draft, entries=tuple(self.run(entry) for entry in draft.entries), made=tuple(self.run(made) for made in draft.made),
                       grammar=self._apply_grammar(draft.grammar))

    @abstractmethod
    def _apply(self, draft: Draft) -> Draft:
        """Do the Change to one Draft that's in its Scope, giving back a new Draft. Each kind does its own thing here."""

    def _apply_grammar(self, grammar: GrammarDraft) -> GrammarDraft:
        """Do the Change to the Grammar's draft, giving back a new one. Changes that don't change the Grammar, like Sound Changes, keep this."""
        return grammar

    @property
    @abstractmethod
    def notation(self) -> str:
        """The Change written out short, like p > b / V_V for a Sound Change."""

    def __str__(self) -> str:
        return self.notation

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.id} {self.notation}>"

__all__ = ["REGULAR", "ChangeKind", "ChangeProblem", "Draft", "LanguageChange", "LanguageDraft", "MorphemeKey", "Scope", "ScopeKind"]
