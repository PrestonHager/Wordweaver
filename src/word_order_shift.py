# word_order_shift.py
#
# Syntactic Changes, which change how a Language puts its Sentences together, starting with the Word Order Shift (#124).
# A Word Order Shift sets the daughter's Word Order, like SOV to SVO, and reorders each carried Sentence to match (see carried_texts.py).
#
# Tokens have no syntax yet, so a Sentence's subject, verb, and object are found from its words' Parts of Speech (see reorder):
# the verb is the run of words whose Part of Speech is one of the Shift's verbs, and the subject and object are the words on each side of it,
# split at the words whose Part of Speech is one of the Shift's nouns where both are on the same side.
# A Sentence where that can't be told is left in its old order, and Recalculation reports how many were.

from abc import abstractmethod
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from grammar import Grammar, PartOfSpeech, WordOrder
from grammar_draft import GrammarDraft
from language_change import ChangeKind, Draft, LanguageChange
from lexicon import Lexicon
from texts import PunctuationToken, Token, WordToken

# The Project module imports this one through the Descent module, so we only import these back for type checking.
if TYPE_CHECKING:
    from descent import Descent, Descents
    from wordweaver_project import Language

# The Part of Speech names a new Word Order Shift takes as its verbs and nouns, ignoring case and a trailing full stop.
# You can pick others in the Shift, since a Language can name its Parts of Speech anything.
VERB_NAMES = frozenset({"verb", "v", "vb"})
NOUN_NAMES = frozenset({"noun", "n", "pronoun", "pron", "proper noun", "name"})

class SyntacticChange(LanguageChange):
    """A Change to how Sentences are put together, rather than to Entries' Forms or the Grammar's records.

    Only the Word Order Shift is built so far, and later syntax work adds its own kinds the same way.
    A Syntactic Change has no Scope, since it changes the whole Language, and leaves each Entry's Draft as it is.
    Its Grammar part runs in `_apply_grammar` like any Change's, and `run_sentence` follows it in a carried Sentence.
    """

    has_scope = False

    def _apply(self, draft: Draft) -> Draft:
        return draft

    @abstractmethod
    def run_sentence(self, tokens: Sequence[Token], grammar: GrammarDraft, lexicon: Lexicon) -> tuple[Token, ...] | None:
        """Do the Change to one carried Sentence, given as the parent's tokens, which point at the parent's Entries in `lexicon`.

        `grammar` is the Grammar's draft just before this Change runs. Gives back the new tokens, which can be the same ones
        when the Change doesn't touch the Sentence, or None when it should but can't tell how, so the Sentence is left as it was.
        """

class WordOrderShift(SyntacticChange):
    """A Word Order Shift: the basic order of subject, verb, and object changes, like SOV to SVO.

    It runs where the Word Order is `old_order` by the time it's reached, and makes it `new_order`. Anywhere else it does nothing,
    like a Sound Change whose sound isn't there. Carried Sentences follow it: each one's subject, verb, and object go in the new order
    (see reorder). `verbs` and `nouns` are the parent's Parts of Speech it finds them by: the verb's, and the nouns' (and pronouns')
    that head the subject and object. Descents' add_word_order_shift makes one.
    """

    kind = ChangeKind.WORD_ORDER_SHIFT

    def __init__(self, id: int, old_order: WordOrder, new_order: WordOrder, verbs: Iterable[PartOfSpeech]=(), nouns: Iterable[PartOfSpeech]=(),
                 name: str="", description: str="", enabled: bool=True):
        super().__init__(id, name, description, enabled)
        _check_orders(old_order, new_order)
        self._old_order = old_order
        self._new_order = new_order
        self._verbs = frozenset(verbs)
        self._nouns = frozenset(nouns)

    @property
    def old_order(self) -> WordOrder:
        """The Word Order it shifts from."""
        return self._old_order

    @property
    def new_order(self) -> WordOrder:
        """The Word Order it shifts to."""
        return self._new_order

    @property
    def verbs(self) -> frozenset[PartOfSpeech]:
        """The parent's Parts of Speech whose words are a Sentence's verb."""
        return self._verbs

    @property
    def nouns(self) -> frozenset[PartOfSpeech]:
        """The parent's Parts of Speech whose words head a Sentence's subject and object, like nouns and pronouns."""
        return self._nouns

    def live_verbs(self, parent: "Language") -> list[PartOfSpeech]:
        """The verbs still in the parent's Grammar, in its order."""
        return [p for p in parent.grammar.parts_of_speech if p in self._verbs]

    def live_nouns(self, parent: "Language") -> list[PartOfSpeech]:
        """The nouns still in the parent's Grammar, in its order."""
        return [p for p in parent.grammar.parts_of_speech if p in self._nouns]

    @property
    def notation(self) -> str:
        return f"{order_text(self._old_order)} > {order_text(self._new_order)}"

    def applies_to(self, word_order: WordOrder) -> bool:
        """Whether it runs on a Language with this Word Order."""
        return word_order is self._old_order

    def _apply_grammar(self, grammar: GrammarDraft) -> GrammarDraft:
        if not self.applies_to(grammar.word_order):
            return grammar
        return replace(grammar, word_order=self._new_order)

    def run_sentence(self, tokens: Sequence[Token], grammar: GrammarDraft, lexicon: Lexicon) -> tuple[Token, ...] | None:
        if not self.applies_to(grammar.word_order):
            return tuple(tokens)
        verbs = {p.id for p in self._verbs}
        nouns = {p.id for p in self._nouns}

        def part_of_speech(token: Token) -> int | None:
            entry = lexicon.get(token.entry_id) if isinstance(token, WordToken) else None
            return entry.part_of_speech_id if entry is not None else None

        return reorder(tokens, self._old_order, self._new_order, lambda t: part_of_speech(t) in verbs, lambda t: part_of_speech(t) in nouns)

def order_text(word_order: WordOrder) -> str:
    """A Word Order in a few letters, like SOV, or "free"."""
    return "free" if word_order is WordOrder.FREE else word_order.name

def reorder(tokens: Sequence[Token], old_order: WordOrder, new_order: WordOrder, is_verb: Callable[[Token], bool],
            is_noun: Callable[[Token], bool]) -> tuple[Token, ...] | None:
    """Put a Sentence's subject, verb, and object in `new_order`, from `old_order`, or give None when they can't be found.

    - Punctuation at the start and end stays there, so a full stop stays last. Punctuation inside the clause, like a comma,
      means there's more than one clause, so the Sentence can't be reordered.
    - The verb is the one run of words that `is_verb`. With no verb, or two apart, it can't be reordered.
    - Where the old order has the subject and object on opposite sides of the verb, like SVO, each side is one of them, whatever words are in it.
      An empty side means that one's missing, like the object of "the dog sleeps".
    - Where both are on one side, like SOV, that side is split at its nouns (words that `is_noun`). With two, the cut goes between them:
      straight after the first if they're side by side, or where the side's pattern shows. If it starts with a noun, words follow their noun,
      so the cut goes before the second, and if it ends with one, words come before it, so the cut goes after the first.
      With just one noun, the whole side is the subject, as in "the dog sleeps". With none, or three or more, it can't be reordered.
    - Words on a side the old order has neither on, like after the verb in SOV, mean it can't be reordered.
    Going to a free Word Order keeps the old order. Coming from one, nothing says which word is which, so it can't be reordered.
    """
    tokens = tuple(tokens)
    if new_order is old_order or new_order is WordOrder.FREE:
        return tokens
    if old_order is WordOrder.FREE:
        return None
    start, end = 0, len(tokens)
    while start < end and isinstance(tokens[start], PunctuationToken):
        start += 1
    while end > start and isinstance(tokens[end - 1], PunctuationToken):
        end -= 1
    clause = tokens[start:end]
    if any(isinstance(token, PunctuationToken) for token in clause):
        return None
    verbs = [i for i, token in enumerate(clause) if is_verb(token)]
    if not verbs or verbs[-1] - verbs[0] + 1 != len(verbs):
        return None
    first, last = verbs[0], verbs[-1] + 1
    roles = old_order.name
    verb = roles.index("V")
    phrases: dict[str, tuple[Token, ...]] = {"V": clause[first:last]}
    for slots, words in ((roles[:verb], clause[:first]), (roles[verb + 1:], clause[last:])):
        found = _split(slots, words, is_noun)
        if found is None:
            return None
        phrases.update(found)
    return tokens[:start] + tuple(token for role in new_order.name for token in phrases.get(role, ())) + tokens[end:]

def _split(slots: str, words: tuple[Token, ...], is_noun: Callable[[Token], bool]) -> dict[str, tuple[Token, ...]] | None:
    # Which of `slots` (like "SO", "S", or "") each of the words on one side of the verb belongs to, or None if that can't be told.
    if not words:
        return {}
    if not slots:
        return None
    if len(slots) == 1:
        return {slots: words}
    heads = [i for i, word in enumerate(words) if is_noun(word)]
    if len(heads) == 1:
        return {"S": words}
    if len(heads) != 2:
        return None
    first, second = heads
    starts, ends = first == 0, second == len(words) - 1
    if second == first + 1:
        cut = second
    elif starts and not ends:
        cut = second
    elif ends and not starts:
        cut = first + 1
    else:
        return None
    return {slots[0]: words[:cut], slots[1]: words[cut:]}

def default_verbs(grammar: Grammar) -> list[PartOfSpeech]:
    """The Parts of Speech a new Word Order Shift takes as verbs: the ones named like verb or v."""
    return [p for p in grammar.parts_of_speech if _plain(p.name) in VERB_NAMES]

def default_nouns(grammar: Grammar) -> list[PartOfSpeech]:
    """The Parts of Speech a new Word Order Shift takes as nouns: the ones named like noun, n, or pronoun."""
    return [p for p in grammar.parts_of_speech if _plain(p.name) in NOUN_NAMES]

def _plain(name: str) -> str:
    return name.strip().rstrip(".").casefold()

def add_word_order_shift(descents: "Descents", descent: "Descent", old_order: WordOrder, new_order: WordOrder,
                         verbs: Iterable[PartOfSpeech] | None=None, nouns: Iterable[PartOfSpeech] | None=None,
                         name: str="", description: str="", index: int | None=None) -> WordOrderShift:
    """Add a Word Order Shift to a link, on the end or at `index` in the order. The daughter doesn't change until it's Recalculated.

    `verbs` and `nouns` are the parent's Parts of Speech it finds a Sentence's verb, subject, and object by. Left out,
    they're the parent's Parts of Speech named like verb, and like noun or pronoun (see default_verbs and default_nouns).

    :raises ValueError: If the two Word Orders are the same, a Part of Speech isn't the parent's, or the link isn't in the Project.
    """
    descents._check_descent(descent)
    grammar = descents.parent_of(descent).grammar
    verbs = default_verbs(grammar) if verbs is None else list(verbs)
    nouns = default_nouns(grammar) if nouns is None else list(nouns)
    _check_parts_of_speech(grammar, verbs, nouns)
    change = WordOrderShift(descents._new_id(), old_order, new_order, verbs, nouns, name, description)
    descents._insert(descent, change, index)
    return change

def set_word_order_shift(descents: "Descents", change: WordOrderShift, old_order: WordOrder | None=None, new_order: WordOrder | None=None,
                         verbs: Iterable[PartOfSpeech] | None=None, nouns: Iterable[PartOfSpeech] | None=None):
    """Change a Word Order Shift's Word Orders, verbs, or nouns. What's left out stays as it is. It keeps its ID, place, name, and enabled flag.

    :raises ValueError: If the two Word Orders would be the same, a Part of Speech isn't the parent's, or the Change isn't on a link in the Project.
    Nothing changes then.
    """
    grammar = descents.parent_of(descents.descent_of(change)).grammar
    old_order = change.old_order if old_order is None else old_order
    new_order = change.new_order if new_order is None else new_order
    verbs = change.verbs if verbs is None else frozenset(verbs)
    nouns = change.nouns if nouns is None else frozenset(nouns)
    _check_orders(old_order, new_order)
    _check_parts_of_speech(grammar, verbs, nouns)
    change._old_order, change._new_order, change._verbs, change._nouns = old_order, new_order, frozenset(verbs), frozenset(nouns)

def word_order_before(descents: "Descents", descent: "Descent", index: int | None=None) -> WordOrder:
    """The Word Order a link's Changes have made by `index` in its order (or by the end), which is what a Shift there would shift from."""
    return descents.evolve_language(descent, until=index).grammar.word_order

def syntactic_steps(descents: "Descents", descent: "Descent") -> list[tuple[SyntacticChange, GrammarDraft]]:
    """Each enabled Syntactic Change on a link, in order, with the Grammar's draft just before it runs, for following them in carried Texts.

    Only the Grammar is run, Change by Change (see LanguageChange._apply_grammar), since that's all a Sentence needs, so it's cheap.
    """
    grammar = GrammarDraft.of(descents.parent_of(descent).grammar)
    steps: list[tuple[SyntacticChange, GrammarDraft]] = []
    for change in descents.changes(descent):
        if not change.enabled:
            continue
        if isinstance(change, SyntacticChange):
            steps.append((change, grammar))
        grammar = change._apply_grammar(grammar)
    return steps

def follow_syntax(steps: Sequence[tuple[SyntacticChange, GrammarDraft]], tokens: Sequence[Token], lexicon: Lexicon) -> tuple[Token, ...] | None:
    """Run a link's Syntactic Changes (see syntactic_steps) on one parent Sentence's tokens, in order.

    Gives the new tokens, or None if one of them couldn't tell how, so the Sentence keeps the parent's order.
    A Sentence of fewer than two words has no order to change, so it's kept as it is.
    """
    tokens = tuple(tokens)
    if sum(not isinstance(token, PunctuationToken) for token in tokens) < 2:
        return tokens
    for change, grammar in steps:
        result = change.run_sentence(tokens, grammar, lexicon)
        if result is None:
            return None
        tokens = result
    return tokens

def _check_orders(old_order: WordOrder, new_order: WordOrder):
    if old_order is new_order:
        raise ValueError(f"A Word Order Shift has to change the Word Order, but both are {order_text(old_order)}")

def _check_parts_of_speech(grammar: Grammar, verbs: Iterable[PartOfSpeech], nouns: Iterable[PartOfSpeech]):
    if any(grammar.get_part_of_speech(p.id) is not p for p in (*verbs, *nouns)):
        raise ValueError("A Word Order Shift can only find verbs and nouns by its parent Language's Parts of Speech")

__all__ = ["NOUN_NAMES", "VERB_NAMES", "SyntacticChange", "WordOrderShift", "add_word_order_shift", "default_nouns", "default_verbs",
           "follow_syntax", "order_text", "reorder", "set_word_order_shift", "syntactic_steps", "word_order_before"]
