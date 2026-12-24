# translator/analyzer.py
#
# The Analyzer seam: the one place the Translator talks to an NLP library.
# An Analyzer reads native-language text into sentences of tokens, and a Sense Picker picks each token's sense.
# The real Analyzer (#277) wraps an NLP library and a word-sense-disambiguation step, and an LLM can be a second Sense Picker (#280).
# Tests use FixedAnalyzer, which gives back sentences it was handed, so the pipeline runs without loading any models.

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

from senses import Sense

class Role(Enum):
    """A token's part in its clause, from its Universal Dependencies relation. The values are the letters Word Orders use.

    The real Analyzer maps `nsubj` to SUBJECT, `obj` to OBJECT, and the clause's root verb to VERB.
    Everything else, like a determiner, an adjective, or an oblique, is OTHER and goes with the word it depends on (see ordering.py).
    """
    SUBJECT = "S"
    VERB = "V"
    OBJECT = "O"
    OTHER = ""

# The Universal Dependencies Part of Speech tag for punctuation.
PUNCTUATION_POS = "PUNCT"

@dataclass(frozen=True)
class AnalyzedToken:
    """One word or punctuation mark of a native-language sentence, as the Analyzer read it.

    - `text` is the word as it was written, and `lemma` its dictionary form, like "banks" and "bank".
    - `pos` is its Universal Dependencies Part of Speech tag, like NOUN, VERB, or PUNCT.
    - `features` are its Universal Dependencies features, like {"Number": "Plur"}, which #275 maps to Values.
    - `role` is its part in the clause, and `head` is the index in the sentence of the token it depends on, or None for the root.
    - `senses` are its candidate Open English WordNet senses, most likely first. Function words like "the" have none.
    """
    text: str
    lemma: str
    pos: str
    features: Mapping[str, str] = field(default_factory=dict)
    role: Role = Role.OTHER
    head: int | None = None
    senses: tuple[Sense, ...] = ()

    @property
    def is_punctuation(self) -> bool:
        return self.pos == PUNCTUATION_POS

@dataclass(frozen=True)
class AnalyzedSentence:
    """One native-language sentence, as it was written, and its tokens in order."""
    text: str
    tokens: tuple[AnalyzedToken, ...]

class Analyzer(Protocol):
    """Reads native-language text, in the Gloss Language, into sentences.

    It can be slow to load its models, so an Analyzer should load them lazily, once, and the UI should call it off the main thread.
    """

    def analyze(self, text: str) -> list[AnalyzedSentence]:
        """Split the text into sentences and tokens, and tag each token. A paragraph gives several sentences, and blank text none."""
        ...

@dataclass(frozen=True)
class SensePick:
    """The sense picked for one token, and optionally why, like an LLM's explanation (#280)."""
    sense: Sense
    explanation: str = ""

class SensePicker(Protocol):
    """Picks the sense of each token in a sentence, out of its candidate senses."""

    def pick(self, sentence: AnalyzedSentence) -> Sequence[SensePick | None]:
        """One pick per token, in order, or None for a token with no sense, like punctuation or a function word."""
        ...

class TopSensePicker:
    """The built-in Sense Picker: each token gets the sense the Analyzer ranked most likely."""

    def pick(self, sentence: AnalyzedSentence) -> list[SensePick | None]:
        return [SensePick(token.senses[0]) if token.senses else None for token in sentence.tokens]

class FixedAnalyzer:
    """An Analyzer that gives back the sentences it was handed for each text, for tests and for trying the Translator without NLP models.

    Text it wasn't handed reads as no sentences.
    """

    def __init__(self, analyses: Mapping[str, Iterable[AnalyzedSentence]] | None = None):
        self._analyses = {_key(text): list(sentences) for text, sentences in (analyses or {}).items()}

    def add(self, text: str, *sentences: AnalyzedSentence):
        """Make `text` read as these sentences."""
        self._analyses[_key(text)] = list(sentences)

    def analyze(self, text: str) -> list[AnalyzedSentence]:
        return list(self._analyses.get(_key(text), []))

def _key(text: str) -> str:
    # The same text with different spacing reads the same.
    return " ".join(text.split())

__all__ = ["PUNCTUATION_POS", "AnalyzedSentence", "AnalyzedToken", "Analyzer", "FixedAnalyzer", "Role", "SensePick", "SensePicker", "TopSensePicker"]
