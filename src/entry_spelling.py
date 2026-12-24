# entry_spelling.py
#
# Entry-level Spelling Rules: a whole Entry written with its own Graphemes, which is what a logography needs.
# They win over the sound-level rules, so an Entry with its own logogram is always spelled with it.
# Orthography holds them and calls entry_rules_spelling from spell(). This module doesn't import orthography.py,
# so the two can't import each other in a loop.

from collections.abc import Callable, Mapping

from lexicon import Entry
from writing import Grapheme

class EntrySpellingRule:
    """An Entry-level Spelling Rule: one Entry, and the Graphemes it's written with, like a logogram.

    It points at its Entry by ID, so it follows the Entry when its Form changes.
    Like a sound-level rule, it's broken while a Grapheme it writes is removed from the Script, and then spells nothing.
    """

    def __init__(self, id: int, entry_id: int, grapheme_ids: tuple[int, ...]):
        # Rules are made and changed by their Orthography, which hands out the ID.
        self._id = id
        self._entry_id = entry_id
        self._grapheme_ids = grapheme_ids

    @property
    def id(self) -> int:
        return self._id

    @property
    def entry_id(self) -> int:
        """The ID of the Entry the rule spells."""
        return self._entry_id

    @property
    def grapheme_ids(self) -> tuple[int, ...]:
        """The IDs of the Graphemes it writes, in order. There's always at least one."""
        return self._grapheme_ids

    def __repr__(self) -> str:
        return f"<EntrySpellingRule {self.id} Entry {self.entry_id} → {list(self._grapheme_ids)}>"

def entry_rules_spelling(entry: Entry, rules: Mapping[int, EntrySpellingRule],
                         graphemes_of: Callable[[EntrySpellingRule], list[Grapheme | None]]
                         ) -> list[tuple[EntrySpellingRule, tuple[Grapheme, ...]]] | None:
    """The Entry-level rules that spell an Entry, with their Graphemes, or None if the sound-level rules should.

    An Entry with its own working rule is spelled with it.
    A word with no rule of its own, built from Morphemes that all have working rules, is spelled with their rules in order,
    so a compound of two logograms is written as both. If any Morpheme has no working rule, it's None,
    because a word's Form doesn't always split cleanly into its Morphemes' Forms to spell the rest by sound.

    :param rules: The Orthography's Entry-level rules, by Entry ID.
    :param graphemes_of: Gives a rule's Graphemes, with None for one that was removed from the Script.
    """
    def working(entry_id: int) -> tuple[EntrySpellingRule, tuple[Grapheme, ...]] | None:
        rule = rules.get(entry_id)
        if rule is None:
            return None
        graphemes = graphemes_of(rule)
        # A broken rule spells nothing, so the Entry falls back to its sound, like a broken sound-level rule leaves a gap.
        if any(grapheme is None for grapheme in graphemes):
            return None
        return rule, tuple(g for g in graphemes if g is not None)

    own = working(entry.id)
    if own is not None:
        return [own]
    if not entry.morpheme_ids:
        return None
    parts = [working(id) for id in entry.morpheme_ids]
    if any(part is None for part in parts):
        return None
    return [part for part in parts if part is not None]

__all__ = ["EntrySpellingRule", "entry_rules_spelling"]
