# spelling_context.py
#
# Context-dependent Spelling Rules: a rule can have an A_B context, so one Phoneme can be spelled differently in different places.
# The context is the shared one from sound_context.py, matched against the Form's Phonemes around the sequence the rule spells.

from collections.abc import Sequence
from typing import TYPE_CHECKING

from sound_context import Context

if TYPE_CHECKING:
    from orthography import SpellingRule

def specificity(context: Context) -> int:
    """How many sides of a context say something: 0 for anywhere, 1 for one side, and 2 for both.

    Of two rules for the same Phonemes, the one with the more specific context wins, so /s/ → ss / V _ V beats /s/ → s.
    """
    return (context.before is not None) + (context.after is not None)

def rule_order_key(rule: "SpellingRule") -> tuple[int, int]:
    """What spell sorts rules by, biggest first: the longest sequence, then the most specific context.

    The sort is stable, so rules that tie on both keep the Orthography's order, and the higher one wins.
    """
    return len(rule.phonemes), specificity(rule.context)

def rule_fits(rule: "SpellingRule", phonemes: Sequence[str], position: int) -> bool:
    """Whether a rule can spell the Phonemes starting at `position`: its sequence is there, and its context fits around it."""
    end = position + len(rule.phonemes)
    return tuple(phonemes[position:end]) == rule.phonemes and rule.context.matches(phonemes, position, end)

__all__ = ["rule_fits", "rule_order_key", "specificity"]
