# analogy.py
#
# Grammatical Changes that move Entries between Inflection Classes (spec #23): Analogy and Inflection Class Merge.
# Both work on which Class an Entry inflects by, which an Entry's Draft carries as `inflection_class_key` (language_change.py).
# Recalculation then gives the daughter Entry the Class it ended up in, and works out its Paradigm by that Class's rules (descent.py).
#
# Analogy and Leveling (#120) are both "irregular forms become regular", but they go opposite ways:
# Leveling keeps each Entry in its own Class and takes off the Irregular Forms Recalculation made, so it inflects by its own Class's rules.
# Analogy moves Entries into another Class, the model, so they inflect by its rules instead, which can spread an irregular pattern
# to new words (dived becoming dove) as well as a regular one (holp becoming helped).

from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from grammar_draft import GrammarDraft, parent_key
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, LanguageDraft, Scope, _in_class

if TYPE_CHECKING:
    from grammar import InflectionClass
    from wordweaver_project import Language

@dataclass(frozen=True)
class ClassChangeEntry:
    """One of these kinds of Change in the catalog, with its technical name, a plain description, and an example."""
    name: str
    description: str
    example: str

    @property
    def title(self) -> str:
        """The name and plain description together, like "Analogy: words take on another Inflection Class's pattern"."""
        return f"{self.name}: {self.description}"

ANALOGY_ENTRY = ClassChangeEntry("Analogy", "words take on the pattern of another Inflection Class",
                                 "dive, dived goes by drive, drove and becomes dive, dove")
CLASS_MERGE_ENTRY = ClassChangeEntry("Inflection Class Merge", "two Inflection Classes fall together into one",
                                     "the weak nouns merge into the strong nouns and take their endings")
# The catalog for these kinds, in the order the app shows them.
CLASS_CHANGE_CATALOG = (ANALOGY_ENTRY, CLASS_MERGE_ENTRY)

class Analogy(LanguageChange):
    """Analogy: the Entries in its Scope move into the model Inflection Class, so they inflect by its rules.

    Only Entries of the model Class's Part of Speech can move, so the others are left as they are, whatever the Scope says.
    The model is one of the parent's Classes. Once Recalculated, a moved Entry's Paradigm is worked out as if the parent Entry had been
    in the model Class all along, so Recalculation Irregular Forms only stay where the Changes make the new pattern irregular.
    The parent Entry's own Irregular Forms still evolve, since they aren't part of either pattern (Leveling takes those off).
    If a Change before it merged the model into another Class, it does nothing.
    """
    kind = ChangeKind.ANALOGY

    def __init__(self, id: int, model: "InflectionClass", name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        self._model = model

    @property
    def model(self) -> "InflectionClass":
        """The parent's Inflection Class whose pattern the Entries take on."""
        return self._model

    @property
    def notation(self) -> str:
        return f"Analogy → {self._model.name}"

    def is_live_in(self, parent: "Language") -> bool:
        return super().is_live_in(parent) and parent.grammar.get_inflection_class(self._model.id) is self._model

    def run_language(self, draft: LanguageDraft) -> LanguageDraft:
        if draft.grammar.inflection_class(parent_key(self._model.id)) is None:
            return draft
        return super().run_language(draft)

    def _apply(self, draft: Draft) -> Draft:
        if draft.earlier.part_of_speech_id is None or draft.earlier.part_of_speech_id != self._model.part_of_speech_id:
            return draft
        return draft.with_inflection_class(parent_key(self._model.id))

class InflectionClassMerge(LanguageChange):
    """Inflection Class Merge: one Inflection Class falls together with another, so the daughter only has the one that survives.

    Every Entry in the merged Class, including ones a Change before it moved there, moves into the surviving Class and inflects by its rules.
    The merged Class and its rules are gone from the daughter. Both are the parent's Classes, of the same Part of Speech,
    and the merged one can't be its Part of Speech's default, since every Part of Speech needs one (an Analogy can still empty it).
    A merge takes the whole Class, so it doesn't use its Scope.
    """
    kind = ChangeKind.INFLECTION_CLASS_MERGE

    def __init__(self, id: int, merged: "InflectionClass", into: "InflectionClass", name: str="", description: str="", enabled: bool=True,
                 scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        check_merge(merged, into)
        self._merged = merged
        self._into = into

    @property
    def merged(self) -> "InflectionClass":
        """The parent's Inflection Class that goes."""
        return self._merged

    @property
    def into(self) -> "InflectionClass":
        """The parent's Inflection Class that survives, which the merged Class's Entries move into."""
        return self._into

    @property
    def notation(self) -> str:
        return f"{self._merged.name} → {self._into.name}"

    def is_live_in(self, parent: "Language") -> bool:
        grammar = parent.grammar
        return (super().is_live_in(parent) and grammar.get_inflection_class(self._merged.id) is self._merged
                and grammar.get_inflection_class(self._into.id) is self._into)

    def run(self, draft: Draft) -> Draft:
        # The whole Class merges, so the Scope isn't checked.
        return self._apply(draft)

    def _apply(self, draft: Draft) -> Draft:
        key = draft.inflection_class_key
        if key == parent_key(self._merged.id) or (key is None and _in_class(draft.earlier, self._merged)):
            return draft.with_inflection_class(parent_key(self._into.id))
        return draft

    def _apply_grammar(self, grammar: GrammarDraft) -> GrammarDraft:
        merged = parent_key(self._merged.id)
        return replace(grammar, inflection_classes=tuple(c for c in grammar.inflection_classes if c.key != merged))

def check_merge(merged: "InflectionClass", into: "InflectionClass"):
    """Check two Classes can merge: different Classes of one Part of Speech, and the merged one not the default.

    :raises ValueError: If they can't, saying why.
    """
    if merged is into:
        raise ValueError("A Class can't merge into itself")
    if merged.part_of_speech_id != into.part_of_speech_id:
        raise ValueError("Only Classes of the same Part of Speech can merge")
    if merged.is_default:
        raise ValueError(f"{merged.name} is its Part of Speech's default Class, so it can't go. Merge the other Class into it instead")

def classes_of(change: LanguageChange) -> "tuple[InflectionClass, ...]":
    """The parent's Inflection Classes a Change of these kinds points at, or none for any other kind."""
    if isinstance(change, Analogy):
        return (change.model,)
    if isinstance(change, InflectionClassMerge):
        return (change.merged, change.into)
    return ()

def fingerprint_inputs(change: LanguageChange, parent: "Language") -> Iterator[object]:
    """What a Change of these kinds adds to its link's fingerprint: the Classes it names, and the cells their rules make for the Entries they get.

    Down a link that doesn't carry the Grammar, the parent's rules aren't in the fingerprint otherwise.
    """
    grammar = parent.grammar
    for inflection_class in classes_of(change):
        yield ("inflection class", inflection_class.id, inflection_class.name, inflection_class.part_of_speech_id)
    target = change.model if isinstance(change, Analogy) else change.into if isinstance(change, InflectionClassMerge) else None
    if target is None:
        return
    for entry in parent.lexicon:
        if entry.part_of_speech_id != target.part_of_speech_id:
            continue
        yield ("moved cells", entry.id, tuple(cell.form.phonemes for cell in grammar.paradigm(entry, as_class=target)))

__all__ = ["ANALOGY_ENTRY", "CLASS_CHANGE_CATALOG", "CLASS_MERGE_ENTRY", "Analogy", "ClassChangeEntry", "InflectionClassMerge", "check_merge",
           "classes_of", "fingerprint_inputs"]
