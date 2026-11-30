# translator/nlp_analyzer.py
#
# The real Analyzer (#277): spaCy for tokens, lemmas, Parts of Speech, features, and dependencies,
# then Open English WordNet senses for each content word, ranked by a Sense Ranker.
#
# Three parts can be swapped on their own:
# - the spaCy pipeline, by its package name, which picks the native language (#281 passes another one),
# - the SenseLookup the candidate senses come from (senses.lookup_for, so they're the same Senses and Concept References
#   the Lexicon links to; #281 passes an Open Multilingual Wordnet one),
# - the SenseRanker that orders them (LeskRanker by default; #280's LLM picks from the ranked list afterwards, as a SensePicker).
#
# Nothing is imported or loaded until the first analyze, and then only once. spaCy and its model are an optional
# dependency group, `translator` in pyproject.toml, so the app installs without them. Both work offline once installed.

import re
import threading
from collections.abc import Callable, Sequence
from importlib.util import find_spec
from typing import Any, Protocol

from senses import NotDownloadedError, Sense, SenseLookup, lookup_for
from translator.analyzer import AnalyzedSentence, AnalyzedToken, Role

# The spaCy pipeline for English. The small one is fast and accurate enough for tags and dependencies, and is about 12 MB.
ENGLISH_MODEL = "en_core_web_sm"

# The wordnet parts of speech each Universal Dependencies one can have senses in. Other words, like "the" or "and", get no senses.
# Adjectives are "a" for head adjectives and "s" for satellites. Proper nouns, numbers and auxiliaries are left out,
# since WordNet rarely has the sense meant, and a wrong sense is worse than a Lexical Gap you can see.
SENSE_POS = {
    "NOUN": ("n",),
    "VERB": ("v",),
    "ADJ": ("a", "s"),
    "ADV": ("r",),
}

# Dependency relations that make a token the clause's subject or object, in both the UD names and the ClearNLP ones spaCy's English models use.
SUBJECT_RELATIONS = frozenset({"nsubj", "nsubjpass", "nsubj:pass", "csubj", "csubjpass", "csubj:pass"})
OBJECT_RELATIONS = frozenset({"obj", "dobj"})
VERB_POS = frozenset({"VERB", "AUX"})

class ModelNotInstalledError(Exception):
    """spaCy or its pipeline for the native language isn't installed. See the README's Translator section."""

class SenseRanker(Protocol):
    """Orders a token's candidate senses, most likely first."""

    def rank(self, tokens: Sequence[AnalyzedToken], index: int, candidates: Sequence[Sense]) -> list[Sense]:
        """Rank the senses of `tokens[index]` given the rest of its sentence. `candidates` come in dictionary order."""
        ...

class DictionaryOrderRanker:
    """Keeps the wordnet's own order. Open English WordNet lists a word's senses roughly most common first."""

    def rank(self, tokens: Sequence[AnalyzedToken], index: int, candidates: Sequence[Sense]) -> list[Sense]:
        return list(candidates)

class LeskRanker:
    """A simplified Lesk ranking: senses whose gloss and lemmas share more words with the rest of the sentence come first.

    Ties, including a sentence that shares no words with any sense, keep the dictionary order, so with no clues from the context
    it falls back to the most common sense. Only content words count, so "the" and "of" never decide a sense.
    """

    def rank(self, tokens: Sequence[AnalyzedToken], index: int, candidates: Sequence[Sense]) -> list[Sense]:
        context = set()
        for i, token in enumerate(tokens):
            if i != index and token.pos in SENSE_POS:
                context |= {_fold(token.lemma), _fold(token.text)}
        context -= {_fold(tokens[index].lemma), ""}
        if not context:
            return list(candidates)
        scores = {sense: len(context & _signature(sense)) for sense in candidates}
        # sorted() is stable, so equal scores stay in dictionary order.
        return sorted(candidates, key=lambda sense: -scores[sense])

class SpacyAnalyzer:
    """The real Analyzer: a spaCy pipeline, then ranked wordnet senses for each content word.

    It loads the pipeline on the first analyze, once, even across threads, and that can take a second or two, so the UI should
    call it off the main thread. After that one sentence takes a few milliseconds to parse, plus a lookup per content word.
    """

    def __init__(self, model: str = ENGLISH_MODEL, lookup: SenseLookup | None = None, ranker: SenseRanker | None = None,
                 load: Callable[[str], Any] | None = None):
        """
        :param model: str: The spaCy pipeline's package name, which decides the native language.
        :param lookup: SenseLookup | None: Where candidate senses come from. None uses the Gloss Language English's, Open English WordNet.
        :param ranker: SenseRanker | None: Orders each token's senses. None uses LeskRanker.
        :param load: Callable | None: Loads the pipeline by name. None uses spacy.load. Only tests pass this.
        """
        self.model = model
        self._lookup = lookup
        self.ranker: SenseRanker = ranker if ranker is not None else LeskRanker()
        self._load = load
        self._nlp: Any = None
        self._lock = threading.Lock()

    @property
    def lookup(self) -> SenseLookup:
        if self._lookup is None:
            lookup = lookup_for("en")
            assert lookup is not None
            self._lookup = lookup
        return self._lookup

    def is_installed(self) -> bool:
        """Whether spaCy and the pipeline are installed, without loading them. The wordnet is checked by `lookup.is_downloaded`."""
        return self._load is not None or self._nlp is not None or (find_spec("spacy") is not None and find_spec(self.model) is not None)

    def analyze(self, text: str) -> list[AnalyzedSentence]:
        """Split the text into sentences and tag each token, with its senses ranked.

        :raises ModelNotInstalledError: If spaCy or the pipeline isn't installed.
        :raises NotDownloadedError: If the wordnet hasn't been downloaded, since every word would otherwise look like it has no sense.
        """
        if not text.strip():
            return []
        if not self.lookup.is_downloaded():
            raise NotDownloadedError(f"{self.lookup.name} hasn't been downloaded yet")
        doc = self._pipeline()(text)
        return [self._sentence(span) for span in doc.sents]

    def _pipeline(self):
        with self._lock:
            if self._nlp is None:
                self._nlp = (self._load or _spacy_load)(self.model)
            return self._nlp

    def _sentence(self, span) -> AnalyzedSentence:
        # spaCy keeps runs of extra whitespace as tokens, so drop them and number the heads by the tokens kept.
        kept = [token for token in span if not token.is_space]
        index = {token.i: i for i, token in enumerate(kept)}
        # spaCy's root is its own head.
        tokens = [AnalyzedToken(token.text, token.lemma_ or token.text, token.pos_, dict(token.morph.to_dict()), _role(token),
                                None if token.head.i == token.i else index.get(token.head.i))
                  for token in kept]
        return AnalyzedSentence(span.text.strip(), tuple(_with_senses(tokens, i, self.lookup, self.ranker) for i in range(len(tokens))))

def candidate_senses(lookup: SenseLookup, lemma: str, pos: str, text: str = "") -> list[Sense]:
    """A word's senses in `lookup` for its Universal Dependencies Part of Speech, in dictionary order.

    It looks up the lemma, then the word as written if the lemma has none, since a tagger's lemma can be off for rarer words.
    """
    wordnet_pos = SENSE_POS.get(pos)
    if not wordnet_pos:
        return []
    for key in dict.fromkeys(k for k in (lemma, lemma.lower(), text.lower()) if k.strip()):
        found = [sense for sense in lookup.search(key) if sense.pos in wordnet_pos]
        if found:
            return found
    return []

def _with_senses(tokens: Sequence[AnalyzedToken], index: int, lookup: SenseLookup, ranker: SenseRanker) -> AnalyzedToken:
    token = tokens[index]
    candidates = candidate_senses(lookup, token.lemma, token.pos, token.text)
    if not candidates:
        return token
    return AnalyzedToken(token.text, token.lemma, token.pos, token.features, token.role, token.head,
                         tuple(ranker.rank(tokens, index, candidates)))

def _role(token) -> Role:
    # Only the main clause's subject, verb, and object get a role, since ordering.py orders one clause.
    # Everything in a subordinate clause goes with the word its clause depends on.
    if token.dep_ == "ROOT":
        return Role.VERB if token.pos_ in VERB_POS else Role.OTHER
    if token.head.dep_ != "ROOT" or token.head.pos_ not in VERB_POS:
        return Role.OTHER
    if token.dep_ in SUBJECT_RELATIONS:
        return Role.SUBJECT
    if token.dep_ in OBJECT_RELATIONS:
        return Role.OBJECT
    return Role.OTHER

def _spacy_load(model: str):
    try:
        import spacy  # pyright: ignore[reportMissingImports]  It's an optional dependency.
    except ImportError as e:
        raise ModelNotInstalledError("spaCy isn't installed. Install the translator dependencies, see the README.") from e
    try:
        # The parser gives sentences and dependencies, so nothing else is needed. NER only slows it down.
        return spacy.load(model, exclude=["ner"])
    except OSError as e:
        raise ModelNotInstalledError(f"The spaCy pipeline {model} isn't installed. See the README.") from e

_WORD = re.compile(r"[^\W\d_]+")
# Words too common to tell senses apart in a gloss.
_STOP_WORDS = frozenset("""a an the of to in on at by for from with without into onto as or and but not no nor that which who whom whose
this these those it its is are was were be been being has have had do does did so such than then there their they them he she his her
him we us our you your i me my one ones some any all each every other especially usually something someone""".split())

def _fold(word: str) -> str:
    return word.casefold().strip()

def _signature(sense: Sense) -> set[str]:
    # The words that describe a sense: its gloss and its lemmas, minus common words, with a crude plural folded in.
    words = {_fold(w) for w in _WORD.findall(sense.gloss)} | {_fold(w) for lemma in sense.lemmas for w in _WORD.findall(lemma)}
    words -= _STOP_WORDS
    return words | {w[:-1] for w in words if len(w) > 3 and w.endswith("s")}

__all__ = ["ENGLISH_MODEL", "DictionaryOrderRanker", "LeskRanker", "ModelNotInstalledError", "SENSE_POS", "SenseRanker", "SpacyAnalyzer",
           "candidate_senses"]
