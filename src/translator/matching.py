# translator/matching.py
#
# Matching senses to Definitions through their Concept References.
# A sense matches a Definition when the Definition's Concept Reference points at it, so two senses of one word,
# like "bank" the river side and "bank" the business, find different Entries.

from dataclasses import dataclass

from lexicon import ConceptReference, Definition, Entry, Lexicon

@dataclass(frozen=True)
class Match:
    """An Entry with a Definition whose Concept Reference is the sense."""
    entry: Entry
    definition: Definition

class ConceptIndex:
    """Every Definition in a Lexicon that has a Concept Reference, by its reference.

    Affixes are left out, since they can't be words on their own. Unfinished Entries are kept: a sense that matches one
    isn't a Lexical Gap, the Entry just doesn't have a Form yet. Build a new index after the Lexicon changes.
    """

    def __init__(self, lexicon: Lexicon):
        self._matches: dict[ConceptReference, list[Match]] = {}
        for entry in lexicon:
            if entry.is_affix:
                continue
            for definition in entry.definitions:
                if definition.concept_reference is not None:
                    self._matches.setdefault(definition.concept_reference, []).append(Match(entry, definition))

    def matches(self, reference: ConceptReference) -> list[Match]:
        """Every Entry and Definition the sense matches, in Lexicon order, so synonyms come back in the order they were added."""
        return list(self._matches.get(reference, []))

__all__ = ["ConceptIndex", "Match"]
