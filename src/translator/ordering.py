# translator/ordering.py
#
# Putting a translated sentence's words in the Language's Word Order, using the roles the Analyzer found.
# Unlike word_order_shift.reorder, which has to guess the subject and object of a Sentence from its Parts of Speech,
# the Analyzer tells us each word's role and what it depends on, so the order can always be worked out.

from collections.abc import Iterable, Sequence

from grammar import WordOrder
from translator.analyzer import AnalyzedToken, Role

def phrase_of(tokens: Sequence[AnalyzedToken], index: int) -> Role:
    """Which of the subject, verb, or object a token belongs to: its own role, or else the role of the nearest word it depends on that has one.

    A word that depends on none of them, like an adverb of a verbless clause, goes with the verb, the way the clause's root does.
    """
    seen = set()
    current: int | None = index
    while current is not None and current not in seen and 0 <= current < len(tokens):
        role = tokens[current].role
        if role is not Role.OTHER:
            return role
        seen.add(current)
        current = tokens[current].head
    return Role.VERB

def arrange(tokens: Sequence[AnalyzedToken], indexes: Iterable[int], word_order: WordOrder) -> list[int]:
    """Put the words at `indexes` in `word_order`: each one goes in its phrase (see phrase_of), and the phrases go in the Word Order's order.

    Words in one phrase keep the order they had in the native sentence, so "the big dog" stays together and in order.
    A free Word Order, or a sentence with no verb, keeps the native order.
    """
    indexes = sorted(indexes)
    if word_order is WordOrder.FREE or not any(tokens[i].role is Role.VERB for i in indexes):
        return indexes
    phrases: dict[Role, list[int]] = {role: [] for role in (Role.SUBJECT, Role.VERB, Role.OBJECT)}
    for i in indexes:
        phrases[phrase_of(tokens, i)].append(i)
    return [i for letter in word_order.name for i in phrases[Role(letter)]]

__all__ = ["arrange", "phrase_of"]
