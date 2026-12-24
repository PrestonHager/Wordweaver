# sound_context.py
#
# The A_B context notation, shared by Allophone Rules, Inflection conditions, and Sound Changes.
# A Context says what has to come right before (A) and right after (B) a spot in a Form, which the _ stands for.
# The X → Y / A_B rewrite step that Root changes and Sound Changes both run is here too.

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from phoneme_classes import PhonemeClass
from phonology import Phoneme, PhonemeInventory, same_sound

class WordBoundary:
    """The edge of a word, written # in rules. There's only one, WORD_BOUNDARY."""

    def __repr__(self) -> str:
        return "WORD_BOUNDARY"

    def __str__(self) -> str:
        return "#"

WORD_BOUNDARY = WordBoundary()

@dataclass(frozen=True)
class Sound:
    """One IPA sound that doesn't have to be a Phoneme of any Language, like a sound partway along a Descent link.

    Sound Changes use these, since what a Change makes or looks for may not be in either Language's Phoneme Inventory.
    It can carry diacritics and length marks, like tʰ or aː.
    """
    symbol: str

    def __str__(self) -> str:
        return self.symbol

# One side of a context: a Phoneme or Sound, a Phoneme Class, a word boundary, or None for nothing in particular.
ContextSide = Phoneme | Sound | PhonemeClass | WordBoundary | None

# Says whether a sound is in a Phoneme Class. The default is the Class's own Phonemes.
# Sound Changes pass PhonemeClass.covers, so a sound an earlier Change made can still be in a default Class like Vowel.
Membership = Callable[[PhonemeClass, str], bool]

def _in_class(phoneme_class: PhonemeClass, sound: str) -> bool:
    return sound in phoneme_class

def describe_side(side: ContextSide) -> str:
    if isinstance(side, PhonemeClass):
        return side.name
    return "" if side is None else str(side)

def side_matches(side: ContextSide, sounds: Sequence[str], index: int, member: Membership=_in_class) -> bool:
    """Check whether the sound at `index` fits one side of a context. An index off either end of the Form is the word edge."""
    if side is None:
        return True
    outside = index < 0 or index >= len(sounds)
    if isinstance(side, WordBoundary):
        return outside
    if outside:
        return False
    if isinstance(side, PhonemeClass):
        return member(side, sounds[index])
    return same_sound(sounds[index], side.symbol)

@dataclass(frozen=True)
class Context:
    """What has to come before and after a spot in a Form, written like Vowel _ #. An empty Context matches anywhere."""
    before: ContextSide = None
    after: ContextSide = None

    @property
    def is_empty(self) -> bool:
        return self.before is None and self.after is None

    def matches(self, sounds: Sequence[str], start: int, end: int | None=None, member: Membership=_in_class) -> bool:
        """Check the sounds around `sounds[start:end]`, the spot this Context is for.

        Leave out `end` for an empty spot at `start`, like where a suffix goes on the end of a Form.
        A sound change on one Phoneme at `i` checks `matches(sounds, i, i + 1)`.
        """
        end = start if end is None else end
        return side_matches(self.before, sounds, start - 1, member) and side_matches(self.after, sounds, end, member)

    def __str__(self) -> str:
        # Write it like Vowel _ Vowel, leaving out a side that's nothing in particular.
        return " ".join(s for s in (describe_side(self.before), "_", describe_side(self.after)) if s)

# The Context that matches anywhere.
ANYWHERE = Context()

# One thing a rewrite looks for: a Phoneme or Sound, or any sound in a Phoneme Class.
Segment = Phoneme | Sound | PhonemeClass

def find_spots(sounds: Sequence[str], target: Sequence[Segment], context: Context, start: int=0, end: int | None=None,
               member: Membership=_in_class) -> list[int]:
    """Find where `target` is in `sounds[start:end]` with `context` around it, as the index each match starts at.

    Matches are found left to right and don't overlap, all in the sounds as they are, so one match can't set up or block another.
    An empty target finds the gaps between sounds instead, from `start` to `end` both included, which is where epenthesis puts a sound.
    """
    end = len(sounds) if end is None else end
    if not target:
        return [i for i in range(start, end + 1) if context.matches(sounds, i, None, member)]
    spots = []
    i = start
    while i + len(target) <= end:
        if all(side_matches(segment, sounds, i + j, member) for j, segment in enumerate(target)) and context.matches(sounds, i, i + len(target), member):
            spots.append(i)
            i += len(target)
        else:
            i += 1
    return spots

def rewrite(sounds: Sequence[str], target: Sequence[Segment], replacement: Sequence[str], context: Context, start: int=0, end: int | None=None,
            member: Membership=_in_class) -> tuple[tuple[str, ...], list[int]]:
    """Run X → Y / A_B on `sounds[start:end]`: swap every match `find_spots` finds for `replacement`, all at once.

    Gives the new sounds and where each match started in the old ones. An empty `replacement` deletes the matches.
    The context still reads the sounds outside `start:end`, so a Root change can see the suffix after the Root.
    """
    spots = find_spots(sounds, target, context, start, end, member)
    if not spots:
        return tuple(sounds), []
    changed: list[str] = []
    i = 0
    for spot in spots:
        changed.extend(sounds[i:spot])
        changed.extend(replacement)
        i = spot + len(target)
    changed.extend(sounds[i:])
    return tuple(changed), spots

def check_phoneme(phoneme: Phoneme | str, inventory: PhonemeInventory) -> Phoneme:
    """Get a Phoneme from the inventory, given as itself or its IPA symbol, with any marks composed or not, like ã.

    :raises ValueError: If it isn't in the inventory.
    """
    symbol = phoneme.symbol if isinstance(phoneme, Phoneme) else inventory.spelling_of(phoneme) or phoneme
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
    # A free Sound has to be one of the Language's Phonemes here, so it's looked up by its symbol.
    return check_phoneme(side.symbol if isinstance(side, Sound) else side, inventory)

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

__all__ = ["ANYWHERE", "WORD_BOUNDARY", "Context", "ContextSide", "Membership", "Segment", "Sound", "WordBoundary", "check_context", "check_phoneme",
           "check_side", "context_exists", "describe_side", "find_spots", "rewrite", "side_exists", "side_matches"]
