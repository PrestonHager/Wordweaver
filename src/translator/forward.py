# translator/forward.py
#
# The forward pipeline: native-language sentences in, Sentence tokens in a Language out.
# 1. Pick each token's sense (analyzer.SensePicker).
# 2. Match the sense to a Definition through its Concept Reference (matching.py). A sense with none is a Lexical Gap.
# 3. Pick each word's Paradigm cell. Until #275 maps Universal Dependencies features to Values, that's the Entry's first cell.
# 4. Put the words in the Language's Word Order, using the roles the Analyzer found (ordering.py).
# 5. Build the tokens, which go into a Text as a real Sentence (ForwardSentence.add_to).

from collections.abc import Sequence
from dataclasses import dataclass

from grammar import Grammar
from lexicon import Definition, Entry
from senses import Sense
from texts import PunctuationToken, Sentence, Text, Token, UnknownWordToken, WordToken
from translator.analyzer import AnalyzedSentence, AnalyzedToken, SensePick
from translator.matching import ConceptIndex, Match
from translator.ordering import arrange

@dataclass(frozen=True)
class LexicalGap:
    """A native-language sense with no matching Definition in the Language: the word, as written and as a lemma, and its sense."""
    text: str
    lemma: str
    sense: Sense

    @property
    def placeholder(self) -> str:
        """What stands in for it in the Sentence, as an Unknown Word: the lemma, with no spaces."""
        return "_".join(self.lemma.split()) or "_".join(self.text.split()) or "?"

@dataclass(frozen=True)
class TranslatedWord:
    """One content word of the native sentence and what it became.

    `index` is its token's place in the native sentence. It has either a `match`, the Entry and Definition its sense found,
    or a `gap`. `others` are the other Entries the sense matched, like synonyms, for picking a different one.
    """
    index: int
    source: AnalyzedToken
    pick: SensePick
    match: Match | None
    others: tuple[Match, ...] = ()
    value_ids: tuple[int, ...] = ()

    @property
    def sense(self) -> Sense:
        return self.pick.sense

    @property
    def entry(self) -> Entry | None:
        return self.match.entry if self.match is not None else None

    @property
    def definition(self) -> Definition | None:
        return self.match.definition if self.match is not None else None

    @property
    def gap(self) -> LexicalGap | None:
        if self.match is not None:
            return None
        return LexicalGap(self.source.text, self.source.lemma, self.sense)

    @property
    def token(self) -> WordToken | UnknownWordToken:
        """The word's token in the Sentence: its Entry and Values, or an Unknown Word holding the gap's place."""
        if self.match is not None:
            return WordToken(self.match.entry.id, self.value_ids)
        gap = self.gap
        assert gap is not None
        return UnknownWordToken(gap.placeholder)

@dataclass(frozen=True)
class ForwardSentence:
    """One native-language sentence translated into a Language.

    `tokens` are ready to go into a Sentence, in the Language's Word Order, and `translation` is the native sentence,
    which becomes its free translation. `words` are the content words in native order. `dropped` are the native tokens
    that didn't become anything, like "the", which has no sense, or a comma inside the clause.
    """
    source: AnalyzedSentence
    words: tuple[TranslatedWord, ...]
    tokens: tuple[Token, ...]
    dropped: tuple[AnalyzedToken, ...] = ()

    @property
    def translation(self) -> str:
        return self.source.text.strip()

    @property
    def gaps(self) -> tuple[LexicalGap, ...]:
        """The Lexical Gaps, in native order."""
        return tuple(gap for gap in (word.gap for word in self.words) if gap is not None)

    def add_to(self, text: Text, index: int | None = None) -> Sentence:
        """Add it to a Text of the same Language as a real Sentence, at the end or at `index`.

        :raises ValueError: If a word's Entry isn't in the Text's Language. See Texts.check_tokens.
        """
        return text.add_sentence(self.tokens, self.translation, index)

@dataclass(frozen=True)
class ForwardTranslation:
    """Native-language text translated into a Language, one ForwardSentence per native sentence."""
    sentences: tuple[ForwardSentence, ...]

    @property
    def gaps(self) -> tuple[LexicalGap, ...]:
        """Every Lexical Gap, in order. The same sense can come up more than once."""
        return tuple(gap for sentence in self.sentences for gap in sentence.gaps)

    def add_to(self, text: Text, index: int | None = None) -> list[Sentence]:
        """Add every sentence to a Text as real Sentences, in order, at the end or starting at `index`."""
        added = []
        for sentence in self.sentences:
            added.append(sentence.add_to(text, None if index is None else index + len(added)))
        return added

def translate_sentence(sentence: AnalyzedSentence, picks: Sequence[SensePick | None], index: ConceptIndex, grammar: Grammar) -> ForwardSentence:
    """Translate one analyzed sentence, given its token's picks (see SensePicker.pick), with the Lexicon's Concept References and the Grammar.

    :raises ValueError: If there isn't one pick per token.
    """
    tokens = sentence.tokens
    if len(picks) != len(tokens):
        raise ValueError(f"Got {len(picks)} sense picks for {len(tokens)} tokens")
    start, end = 0, len(tokens)
    while start < end and tokens[start].is_punctuation:
        start += 1
    while end > start and tokens[end - 1].is_punctuation:
        end -= 1
    words: dict[int, TranslatedWord] = {}
    dropped = []
    for i in range(start, end):
        token, pick = tokens[i], picks[i]
        if token.is_punctuation or pick is None:
            dropped.append(token)
            continue
        matches = index.matches(pick.sense.reference)
        match = matches[0] if matches else None
        values = _cell_values(grammar, match.entry) if match is not None else ()
        words[i] = TranslatedWord(i, token, pick, match, tuple(matches[1:]), values)
    order = arrange(tokens, words, grammar.word_order)
    built: list[Token] = [PunctuationToken(t.text) for t in tokens[:start]]
    built += [words[i].token for i in order]
    built += [PunctuationToken(t.text) for t in tokens[end:]]
    return ForwardSentence(sentence, tuple(words[i] for i in sorted(words)), tuple(built), tuple(dropped))

def _cell_values(grammar: Grammar, entry: Entry) -> tuple[int, ...]:
    # The Paradigm cell the word uses. Until #275 maps the token's features to Values, that's the first cell,
    # which is the Entry's own Form when it doesn't inflect, and its first Values otherwise, like singular.
    cells = grammar.paradigm(entry).cells
    return cells[0].value_ids if cells else ()

__all__ = ["ForwardSentence", "ForwardTranslation", "LexicalGap", "TranslatedWord", "translate_sentence"]
