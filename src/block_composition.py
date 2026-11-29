# block_composition.py
#
# Composition Rules: an Orthography can write each syllable as one block, a Grapheme built from the Graphemes
# that spell the syllable, which is how Hangul writes ㄱ + ㅏ + ㄴ as 간.
#
# - A Composition Rule is a layout: one placement per Grapheme in the block, like Left + Right + Below.
# - Orthography.spell spells each syllable on its own first, with the Spelling Rules. Then, for each syllable
#   written with two or more Graphemes, the first rule with that many placements whose block is in the Script wins.
#   A block is a Grapheme whose Components are the syllable's Graphemes in order, with the rule's placements.
#   Roles don't matter. Every Grapheme has a code point since #200 (an automatic Private Use one), so every block can be used.
# - A syllable no block matches is one gap. The gap keeps the pieces it was spelled with, so the gap report
#   can say which block is missing.
# - A syllable spelled with one Grapheme, or none, is left as it is, so a syllable rule can still write a whole block.
# - A Form the Phonotactics can't split into syllables is composed as one block.
#
# This module doesn't import orthography.py at the top, so orthography.py can import CompositionRule from here.

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING

from writing import ComponentPlacement, Grapheme, Script

if TYPE_CHECKING:
    from orthography import SpelledPiece
    from phonotactics import Syllable

# A layout of placements, one per Grapheme in the block, in order.
Layout = tuple[ComponentPlacement, ...]
# A block's Components as (Grapheme ID, placement) pairs, in order, which is what a syllable is matched on.
BlockKey = tuple[tuple[int, ComponentPlacement], ...]

class CompositionRule:
    """A Composition Rule: the layout of a block, as one placement per Grapheme, like Left + Right + Below.

    A syllable spelled with as many Graphemes as the rule has placements is written as the block
    whose Components are those Graphemes, in order, with these placements.
    """

    def __init__(self, id: int, placements: Layout):
        # Rules are made and changed by their Orthography, which hands out the ID.
        self._id = id
        self._placements = placements

    @property
    def id(self) -> int:
        return self._id

    @property
    def placements(self) -> Layout:
        """Where each of the syllable's Graphemes goes in the block, in order. There are always at least two."""
        return self._placements

    @property
    def notation(self) -> str:
        """The layout written out, like Left + Right + Below."""
        return layout_notation(self._placements)

    def __len__(self) -> int:
        return len(self._placements)

    def __repr__(self) -> str:
        return f"<CompositionRule {self.id} {self.notation}>"

def layout_notation(placements: Iterable[ComponentPlacement]) -> str:
    """A layout written out, like Left + Right + Below."""
    return " + ".join(str(ComponentPlacement(p)) for p in placements)

def check_layout(placements: Iterable[ComponentPlacement | int]) -> Layout:
    """Check a layout and turn plain numbers into placements.

    :raises ValueError: If it has fewer than two placements, since one Grapheme doesn't need composing,
        or a placement isn't one we know.
    """
    layout = tuple(ComponentPlacement(p) for p in placements)
    if len(layout) < 2:
        raise ValueError("A Composition Rule needs a placement for each of at least two Graphemes")
    return layout

def block_key(grapheme: Grapheme) -> BlockKey:
    """A composed Grapheme's Components as (Grapheme ID, placement) pairs, in order."""
    return tuple((c.grapheme_id, c.placement) for c in grapheme.components)

def blocks(script: Script) -> dict[BlockKey, Grapheme]:
    """The Script's blocks that spelling can use: composed Graphemes with a code point, by their Components.

    If two have the same Components, the first one in the Script's order is used.
    """
    found: dict[BlockKey, Grapheme] = {}
    for grapheme in script:
        if grapheme.is_composed and grapheme.code_point is not None:
            found.setdefault(block_key(grapheme), grapheme)
    return found

def layouts_in(script: Script) -> list[Layout]:
    """The layouts of the Script's composed Graphemes that have at least two Components, each once, in the Script's order."""
    found = (tuple(c.placement for c in g.components) for g in script if len(g.components) >= 2)
    return list(dict.fromkeys(found))

def find_block(graphemes: Sequence[Grapheme], rules: Iterable[CompositionRule], by_key: dict[BlockKey, Grapheme]
               ) -> tuple[CompositionRule, Grapheme] | None:
    """The first rule, and its block, that writes these Graphemes as one block, or None if there isn't one."""
    for rule in rules:
        if len(rule) != len(graphemes):
            continue
        block = by_key.get(tuple((g.id, placement) for g, placement in zip(graphemes, rule.placements)))
        if block is not None:
            return rule, block
    return None

def decompose(grapheme: Grapheme, script: Script) -> list[Grapheme]:
    """The Graphemes a block is built from, in order, for reading a block back. A plain Grapheme is just itself."""
    return script.component_graphemes(grapheme) if grapheme.is_composed else [grapheme]

def compose(phonemes: Sequence[str], syllables: "list[Syllable] | None", pieces: "Sequence[SpelledPiece]",
            rules: Sequence[CompositionRule], script: Script) -> "tuple[SpelledPiece, ...]":
    """Write each syllable of an already spelled Form as one block.

    `pieces` must be spelled one syllable at a time, so no piece runs across a syllable break.
    """
    from orthography import SpelledPiece
    from syllable_spelling import syllable_bounds

    bounds = syllable_bounds(phonemes, syllables) or [(0, len(phonemes))]
    by_key = blocks(script)
    composed: list[SpelledPiece] = []
    remaining = list(pieces)
    for start, end in bounds:
        group = []
        while remaining and remaining[0].start < end:
            group.append(remaining.pop(0))
        graphemes = [g for piece in group for g in piece.graphemes]
        # A gap is already a gap, and one Grapheme, or none, has nothing to compose.
        if any(piece.is_gap for piece in group) or len(graphemes) < 2:
            composed.extend(group)
            continue
        found = find_block(graphemes, rules, by_key)
        if found is None:
            composed.append(SpelledPiece(start, tuple(phonemes[start:end]), None, (), tuple(group)))
        else:
            rule, block = found
            composed.append(SpelledPiece(start, tuple(phonemes[start:end]), rule, (block,), tuple(group)))
    composed.extend(remaining)
    return tuple(composed)

__all__ = ["BlockKey", "CompositionRule", "Layout", "block_key", "blocks", "check_layout", "compose", "decompose", "find_block",
           "layout_notation", "layouts_in"]
