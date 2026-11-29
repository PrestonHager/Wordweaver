# sound_context.py
#
# The A_B context notation, shared by Allophone Rules and Inflection conditions, and later Sound Changes.
# A Context says what has to come right before (A) and right after (B) a spot in a Form, which the _ stands for.

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from phoneme_classes import PhonemeClass
from phonology import Phoneme, PhonemeInventory

class WordBoundary:
    """The edge of a word, written # in rules. There's only one, WORD_BOUNDARY."""

    def __repr__(self) -> str:
        return "WORD_BOUNDARY"

    def __str__(self) -> str:
        return "#"

WORD_BOUNDARY = WordBoundary()

# One side of a context: a Phoneme, a Phoneme Class, a word boundary, or None for nothing in particular.
ContextSide = Phoneme | PhonemeClass | WordBoundary | None

def describe_side(side: ContextSide) -> str:
    if isinstance(side, PhonemeClass):
        return side.name
    return "" if side is None else str(side)

def side_matches(side: ContextSide, sounds: Sequence[str], index: int) -> bool:
    """Check whether the sound at `index` fits one side of a context. An index off either end of the Form is the word edge."""
    if side is None:
        return True
    outside = index < 0 or index >= len(sounds)
    if isinstance(side, WordBoundary):
        return outside
    if outside:
        return False
    if isinstance(side, PhonemeClass):
        return sounds[index] in side
    return sounds[index] == side.symbol

@dataclass(frozen=True)
class Context:
    """What has to come before and after a spot in a Form, written like Vowel _ #. An empty Context matches anywhere."""
    before: ContextSide = None
    after: ContextSide = None

    @property
    def is_empty(self) -> bool:
        return self.before is None and self.after is None

    def matches(self, sounds: Sequence[str], start: int, end: int | None=None) -> bool:
        """Check the sounds around `sounds[start:end]`, the spot this Context is for.

        Leave out `end` for an empty spot at `start`, like where a suffix goes on the end of a Form.
        A sound change on one Phoneme at `i` checks `matches(sounds, i, i + 1)`.
        """
        end = start if end is None else end
        return side_matches(self.before, sounds, start - 1) and side_matches(self.after, sounds, end)

    def __str__(self) -> str:
        # Write it like Vowel _ Vowel, leaving out a side that's nothing in particular.
        return " ".join(s for s in (describe_side(self.before), "_", describe_side(self.after)) if s)

# The Context that matches anywhere.
ANYWHERE = Context()

def check_phoneme(phoneme: Phoneme | str, inventory: PhonemeInventory) -> Phoneme:
    """Get a Phoneme from the inventory, given as itself or its IPA symbol.

    :raises ValueError: If it isn't in the inventory.
    """
    symbol = phoneme.symbol if isinstance(phoneme, Phoneme) else phoneme
    found = inventory.get(symbol)
    if found is None or (isinstance(phoneme, Phoneme) and found != phoneme):
        raise ValueError(f"/{symbol}/ isn't in this Language's Phoneme Inventory")
    return found

def check_side(side: ContextSide | str, inventory: PhonemeInventory, classes: Iterable[PhonemeClass]) -> ContextSide:
    """Check one side of a context belongs to a Language. A Phoneme can be given as its IPA symbol.

    :raises ValueError: If a Phoneme or Class isn't in the Language.
    """
    if side is None or isinstance(side, WordBoundary):
        return side
    if isinstance(side, PhonemeClass):
        if not any(c is side for c in classes):
            raise ValueError(f"The Phoneme Class {side.name} isn't in this Language")
        return side
    return check_phoneme(side, inventory)

def check_context(context: Context | None, inventory: PhonemeInventory, classes: Iterable[PhonemeClass]) -> Context:
    """Check both sides of a Context, giving back one with Phoneme symbols swapped for their Phonemes. None means anywhere.

    :raises ValueError: If a Phoneme or Class isn't in the Language.
    """
    if context is None:
        return ANYWHERE
    classes = list(classes)
    return Context(check_side(context.before, inventory, classes), check_side(context.after, inventory, classes))

def side_exists(side: ContextSide, inventory: PhonemeInventory, classes: Iterable[PhonemeClass]) -> bool:
    """Check a side's Phoneme or Class is still in the Language. Putting a Phoneme back makes a new one, so the old one stays gone."""
    if isinstance(side, Phoneme):
        return inventory.get(side.symbol) == side
    if isinstance(side, PhonemeClass):
        return any(c is side for c in classes)
    return True

def context_exists(context: Context, inventory: PhonemeInventory, classes: Iterable[PhonemeClass]) -> bool:
    """Check everything a Context points at is still in the Language."""
    classes = list(classes)
    return side_exists(context.before, inventory, classes) and side_exists(context.after, inventory, classes)

__all__ = ["ANYWHERE", "WORD_BOUNDARY", "Context", "ContextSide", "WordBoundary", "check_context", "check_phoneme", "check_side",
           "context_exists", "describe_side", "side_exists", "side_matches"]
