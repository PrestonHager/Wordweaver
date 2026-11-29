# semantic_change.py
#
# Semantic Changes: Language Changes that alter what an inherited Entry means, not how it sounds (spec #23).
# Each one is one of six named kinds, like Broadening or Pejoration, and holds the new Definition in the user's own words.
# The kind is the label that teaches the term. What the daughter's Definition ends up as is the content, so every kind runs the same way.

from collections.abc import Iterable
from dataclasses import replace
from enum import IntEnum

from descent_exception import DefinitionContent
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, Scope
from lexicon import ConceptReference

class SemanticKind(IntEnum):
    """Which named kind of Semantic Change it is. The values match the file format's, and 0 is never used.

    Each kind's technical name is its `title`, and its plain description comes from the Change catalog (sound_change_catalog.json).
    """
    # A meaning gets wider, like "dog" from a word for one breed of dog.
    BROADENING = 1
    # A meaning gets narrower, like "meat" from a word for any food.
    NARROWING = 2
    # A meaning gets nicer, like "nice" from a word for "foolish".
    AMELIORATION = 3
    # A meaning gets worse, like "silly" from a word for "blessed".
    PEJORATION = 4
    # A word gains a meaning by likeness, like "the foot of a hill".
    METAPHOR = 5
    # A word gains a meaning by association, like "the crown" for the monarch.
    METONYMY = 6

    @property
    def title(self) -> str:
        """The technical name, like "Broadening"."""
        return self.name.capitalize()

    @property
    def description(self) -> str:
        """The plain description, like "a word's meaning gets wider", from the catalog. Blank if the catalog doesn't have the kind."""
        # The catalog imports Sound Changes, so it's only read when it's needed.
        from sound_change_catalog import catalog
        return next((entry.description for entry in catalog(ChangeKind.SEMANTIC) if entry.semantic_kind is self), "")

    @classmethod
    def from_title(cls, title: str) -> "SemanticKind":
        """The kind with a technical name, ignoring case, like "broadening".

        :raises ValueError: If no kind has that name.
        """
        for kind in cls:
            if kind.title.casefold() == title.strip().casefold():
                return kind
        raise ValueError(f"No Semantic Change is called {title!r}")

class SemanticChange(LanguageChange):
    """A Language Change that gives inherited Entries a new meaning: one of their Definitions becomes `definition`.

    `position` picks which Definition, counting from 0, of the Definitions the Entry has when the Change runs.
    An Entry with fewer Definitions than that is skipped, and the skip is reported like a Form a Sound Change couldn't split.
    The new Definition's Concept Reference is `definition.concept_reference`, so it's cleared unless the content links a new one,
    or `keeps_concept_reference` keeps the one the old Definition had. Descents.add_semantic_change makes one and set_semantic changes it.
    """

    kind = ChangeKind.SEMANTIC

    def __init__(self, id: int, semantic_kind: SemanticKind, definition: DefinitionContent, position: int=0, keeps_concept_reference: bool=False,
                 name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        self._semantic_kind = semantic_kind
        self._definition = definition
        self._position = position
        self._keeps_concept_reference = keeps_concept_reference
        check_semantic(semantic_kind, definition, position, keeps_concept_reference)

    @property
    def semantic_kind(self) -> SemanticKind:
        return self._semantic_kind

    @property
    def definition(self) -> DefinitionContent:
        """The new Definition, in the user's words: its Glosses, technical terms, description, and the Concept Reference it links, if any."""
        return self._definition

    @property
    def position(self) -> int:
        """Which of an Entry's Definitions it changes, counting from 0."""
        return self._position

    @property
    def keeps_concept_reference(self) -> bool:
        """Whether the changed Definition keeps the Concept Reference it had. If not, it gets the new content's, which is usually none."""
        return self._keeps_concept_reference

    @property
    def notation(self) -> str:
        """The Change written out short, like Definition 1 → 'animal; beast'."""
        return semantic_notation(self._definition, self._position)

    def _apply(self, draft: Draft) -> Draft:
        definitions = draft.definitions
        if self._position >= len(definitions):
            return draft.with_problem(self, f"It has no Definition {self._position + 1}, so {self.semantic_kind.title} {self.notation} skipped it")
        old = definitions[self._position]
        reference = old.concept_reference if self._keeps_concept_reference else self._definition.concept_reference
        new = replace(self._definition, concept_reference=reference)
        return draft.with_definitions((*definitions[:self._position], new, *definitions[self._position + 1:]))

def semantic_notation(definition: DefinitionContent, position: int=0) -> str:
    """A Semantic Change written out short, like Definition 1 → 'animal; beast'."""
    return f"Definition {position + 1} → '{'; '.join(definition.glosses)}'"

def new_definition(glosses: Iterable[str], terms: Iterable[str]=(), description: str="", concept_reference: ConceptReference | None=None
                   ) -> DefinitionContent:
    """Tidy what the user wrote for a Semantic Change's new Definition: blank Glosses and terms are dropped, and the rest is trimmed.

    :raises ValueError: If there isn't a Gloss left.
    """
    content = DefinitionContent(tuple(g.strip() for g in glosses if g.strip()), tuple(t.strip() for t in terms if t.strip()), description.strip(),
                                concept_reference)
    if not content.glosses:
        raise ValueError("A Semantic Change's new Definition needs at least one Gloss")
    return content

def check_semantic(semantic_kind: SemanticKind, definition: DefinitionContent, position: int, keeps_concept_reference: bool):
    """Check a Semantic Change's parameters.

    :raises ValueError: If the kind isn't a SemanticKind, the Definition has no Gloss, the position is negative,
        or it both keeps the old Concept Reference and links a new one.
    """
    if not isinstance(semantic_kind, SemanticKind):
        raise ValueError(f"{semantic_kind!r} isn't a kind of Semantic Change")
    if not definition.glosses or not all(g.strip() for g in definition.glosses):
        raise ValueError("A Semantic Change's new Definition needs at least one Gloss, and no blank ones")
    if position < 0:
        raise ValueError("A Semantic Change picks a Definition from 1 on")
    if keeps_concept_reference and definition.concept_reference is not None:
        raise ValueError("A Semantic Change can keep the old Concept Reference or link a new one, not both")

__all__ = ["SemanticChange", "SemanticKind", "check_semantic", "new_definition", "semantic_notation"]
