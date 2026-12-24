# syllable_spelling.py
#
# Spelling with syllable-level rules, for syllabaries, and vowel mark rules, for abugidas.
# Orthography.spell hands a Form here when it has either kind of rule, after splitting it into syllables
# with the Language's Phonotactics.
#
# - A syllable rule writes the start of a syllable, usually the whole syllable, like /ka/ → か.
#   It's tried before the Phoneme rules at the start of each syllable, and the longest one that fits wins.
#   The rest of the syllable, like a Coda, is spelled with Phoneme rules. With syllable rules, each syllable is
#   spelled on its own, so a Phoneme rule never runs across a syllable break.
#   A syllable no syllable rule fits, which the Phoneme rules can't fully spell either, is one gap.
# - A vowel mark rule writes a vowel that comes right after a consonant in the same syllable, like /i/ → ि.
#   "A consonant" is a piece a Phoneme rule wrote. Anywhere else, like at the start of a word,
#   the vowel's own Phoneme rule writes it, which is the independent vowel letter.
#   A vowel mark rule that writes nothing is the inherent vowel, like /a/ in Devanagari.
#
# Contexts (spelling_context.py) apply here the same way as in Orthography.spell: rules come in longest first,
# then most specific context, then in order, and a rule only fits where its context does. The context looks at
# the whole Form's Phonemes, so # is the word edge, not a syllable edge, and a context can see across a syllable break.
#
# A Form the Phonotactics can't split is spelled without syllables: syllable rules don't fit anywhere,
# and a vowel mark goes on any vowel right after a consonant.

from collections.abc import Iterable, Sequence

from orthography import SpelledPiece, SpellingRule, SpellingUnit
from phonotactics import Syllable
from spelling_context import rule_fits
from writing import Grapheme

# A rule that isn't broken, with the Graphemes it writes.
LiveRule = tuple[SpellingRule, tuple[Grapheme, ...]]

def uses_syllables(rules: Iterable[SpellingRule]) -> bool:
    """Whether any of the rules are syllable or vowel mark rules, which is when spelling needs syllables."""
    return any(rule.unit is not SpellingUnit.PHONEMES for rule in rules)

def syllable_bounds(phonemes: Sequence[str], syllables: list[Syllable] | None) -> list[tuple[int, int]] | None:
    """Where each syllable starts and ends in the Form's Phonemes, or None if the syllables don't line up with them.

    A long Phoneme written as a ː of its own is one Phoneme in its syllable, so we line them up by their text.
    """
    if syllables is None:
        return None
    bounds = []
    position = 0
    for syllable in syllables:
        target = "".join(syllable.symbols)
        start = position
        text = ""
        while len(text) < len(target) and position < len(phonemes):
            text += phonemes[position]
            position += 1
        if text != target or position == start:
            return None
        bounds.append((start, position))
    return bounds if position == len(phonemes) else None

def spell(phonemes: tuple[str, ...], syllables: list[Syllable] | None, live: list[LiveRule],
          each_syllable: bool = False) -> tuple[SpelledPiece, ...]:
    """Spell a Form's Phonemes with Phoneme, syllable, and vowel mark rules.

    `live` is the Orthography's unbroken rules, sorted by spelling_context.rule_order_key: longest first,
    then the most specific context, with rules that tie in their order.
    `each_syllable` spells each syllable on its own even without syllable rules, as blocks need (block_composition.py).
    """
    bounds = syllable_bounds(phonemes, syllables)
    syllable_rules = [pair for pair in live if pair[0].unit is SpellingUnit.SYLLABLE]
    mark_rules = [pair for pair in live if pair[0].unit is SpellingUnit.VOWEL_MARK]
    phoneme_rules = [pair for pair in live if pair[0].unit is SpellingUnit.PHONEMES]
    # Which syllable each Phoneme is in, so a vowel mark only goes on a consonant in its own syllable.
    syllable_of = {}
    for index, (start, end) in enumerate(bounds or []):
        for position in range(start, end):
            syllable_of[position] = index
    # With syllable rules, or blocks to compose, each syllable is spelled on its own. Otherwise the whole Form is one stretch.
    by_syllable = bounds is not None and (bool(syllable_rules) or each_syllable)
    stretches = bounds if by_syllable and bounds is not None else [(0, len(phonemes))]

    pieces: list[SpelledPiece] = []

    def fits(rule: SpellingRule, position: int, end: int) -> bool:
        # The rule has to stay inside the stretch, and its context has to fit around it in the whole Form.
        return position + len(rule.phonemes) <= end and rule_fits(rule, phonemes, position)

    def after_consonant(position: int) -> bool:
        # The piece right before was written by a Phoneme rule, and it's in the same syllable when we know the syllables.
        if not pieces:
            return False
        before = pieces[-1]
        if not isinstance(before.rule, SpellingRule) or before.rule.unit is not SpellingUnit.PHONEMES:
            return False
        return bounds is None or syllable_of.get(before.start) == syllable_of.get(position)

    for start, end in stretches:
        first = len(pieces)
        position = start
        matched_syllable = False
        if by_syllable:
            match = next((pair for pair in syllable_rules if fits(pair[0], start, end)), None)
            if match is not None:
                rule, graphemes = match
                pieces.append(SpelledPiece(start, rule.phonemes, rule, graphemes))
                position += len(rule.phonemes)
                matched_syllable = True
        while position < end:
            # A vowel mark beats the vowel's own letter, but only right after a consonant.
            candidates = (mark_rules + phoneme_rules) if after_consonant(position) else phoneme_rules
            match = next((pair for pair in candidates if fits(pair[0], position, end)), None)
            if match is None:
                pieces.append(SpelledPiece(position, phonemes[position:position + 1], None, ()))
                position += 1
                continue
            rule, graphemes = match
            pieces.append(SpelledPiece(position, rule.phonemes, rule, graphemes))
            position += len(rule.phonemes)
        # A syllable nothing could fully spell is one gap, so the gap report asks for a rule for the whole syllable.
        if by_syllable and not matched_syllable and any(piece.is_gap for piece in pieces[first:]):
            del pieces[first:]
            pieces.append(SpelledPiece(start, phonemes[start:end], None, ()))
    return tuple(pieces)

__all__ = ["spell", "syllable_bounds", "uses_syllables"]
