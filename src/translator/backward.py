# translator/backward.py
#
# The backward pipeline: a Sentence in a Language back into native-language text.
# 1. Gloss the Sentence with its Interlinear Gloss (interlinear.py), so each word gets its Root's Gloss and its Values' abbreviations.
# 2. Find each word's role, subject, verb, or object, from the Language's Word Order (word_order_shift.reorder).
# 3. Hand the glossed words to a Realizer, which writes the free translation.
#
# The built-in Realizer for English puts the words in English's SVO order and adds articles, plural -s, past tense, and verb agreement.
# Other Gloss Languages get the gloss line as it is until #281 adds Realizers for them, and #280 can smooth the result with an LLM
# by passing a Realizer of its own.

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from grammar import Value, WordOrder
from interlinear import PRIMARY, InterlinearGloss, OrthographyChoice, abbreviation, first_gloss, interlinear_gloss
from orthography import Orthography
from texts import PunctuationToken, ResolvedToken, Sentence, Text, Token, UnknownWordToken, WordToken
from translator.analyzer import Role
from word_order_shift import NOUN_NAMES, VERB_NAMES, reorder
from wordweaver_project import Language

# The Parts of Speech taken as pronouns and names, which get no article. They're nouns too (see word_order_shift.NOUN_NAMES).
PRONOUN_NAMES = frozenset({"pronoun", "pron", "proper noun", "name"})

class WordKind(Enum):
    """What a glossed word is, as far as a Realizer needs to know, from its Entry's Part of Speech."""
    VERB = "verb"
    NOUN = "noun"
    # A pronoun or a name, which takes no article.
    PRONOUN = "pronoun"
    # Anything else, like an adjective or an adverb, or an Entry with no Part of Speech.
    OTHER = "other"

@dataclass(frozen=True)
class GlossedWord:
    """One word of a Sentence, glossed.

    - `gloss` is its column of the gloss line, like cat-PL, and `lemma` its Root's Gloss in plain words, like cat, or come out for come.out.
      An Unknown Word's lemma is the word as typed.
    - `tags` are the pieces of its Values' abbreviations, like {"PST", "3SG"}, which say how to inflect it.
    - `role` is the subject, verb, or object it belongs to, or OTHER when the Sentence's order couldn't be worked out.
    """
    index: int
    resolved: ResolvedToken
    gloss: str
    lemma: str
    kind: WordKind
    role: Role = Role.OTHER

    @property
    def values(self) -> tuple[Value, ...]:
        return self.resolved.values

    @property
    def tags(self) -> frozenset[str]:
        return frozenset(piece for value in self.values for piece in abbreviation(value).split(".") if piece)

    @property
    def is_unknown(self) -> bool:
        return self.resolved.is_unknown

class Realizer(Protocol):
    """Writes a free translation from a Sentence's glossed words."""

    def realize(self, words: Sequence[GlossedWord], ending: str) -> str:
        """The free translation of `words`, given in the Sentence's own order, where `ending` is its closing punctuation, like "." or ""."""
        ...

class GlossLineRealizer:
    """The fallback Realizer, for Gloss Languages with no Realizer of their own yet: the gloss line as it is."""

    def realize(self, words: Sequence[GlossedWord], ending: str) -> str:
        return " ".join(word.gloss for word in words if word.gloss)

class EnglishRealizer:
    """A small rule-based Realizer for English.

    - The subject, verb, and object go in English's SVO order, and inside each one, the noun goes last, like big dog.
    - A noun phrase gets "the", or "a" or "an" with an indefinite Value (INDF), or none in the plural. Pronouns and names get none.
    - A plural noun (PL, or a dual, DU) takes -s, or its irregular plural, like men.
    - A verb takes the past (PST), "will" (FUT), or the present, which agrees with its subject: -s after a third person singular.
      Its person and number come from its own Values, like 1SG, or else from its subject's. With no subject but a person on the verb,
      the pronoun is put back, like "I see the dog." for dog see-1SG, where a common noun can't be a first or second person subject.
    - The first letter is a capital, and the Sentence's closing punctuation stays, or it gets a full stop.
    A Sentence whose order can't be worked out, like one with no verb, keeps its own order, with each word inflected on its own.
    """

    def realize(self, words: Sequence[GlossedWord], ending: str) -> str:
        if not words:
            return ""
        phrases = {role: [w for w in words if w.role is role] for role in (Role.SUBJECT, Role.VERB, Role.OBJECT)}
        if not phrases[Role.VERB]:
            pieces = [_inflect_alone(word) for word in words]
        else:
            subject, verb, obj = phrases[Role.SUBJECT], phrases[Role.VERB], phrases[Role.OBJECT]
            if not obj and _person(frozenset(t for w in verb for t in w.tags)) in (1, 2) and _common_nouns_only(subject):
                # A first or second person verb can't have a common noun as its subject, so the subject was dropped,
                # and the noun the Word Order took for it is the object, like dog see-1SG in SOV.
                subject, obj = [], subject
            person, plural = _agreement(verb, subject)
            pieces = _noun_phrase(subject, subject=True) if subject else _dropped_pronoun(person, plural)
            pieces += _verb_phrase(verb, person, plural)
            pieces += _noun_phrase(obj, subject=False)
        text = " ".join(piece for piece in pieces if piece)
        if not text:
            return ""
        return text[0].upper() + text[1:] + (ending or ".")

@dataclass(frozen=True)
class BackTranslation:
    """A Sentence translated back into the native language: its Interlinear Gloss, its glossed words, and a free translation.

    Nothing is changed until `fill` writes the free translation into the Sentence.
    """
    sentence: Sentence
    gloss: InterlinearGloss
    # The Sentence's words, in its own order, with the role each one has.
    words: tuple[GlossedWord, ...]
    free_translation: str

    @property
    def gloss_line(self) -> str:
        """The Glosses, one word after another, like cat-PL see-PST.PL."""
        return self.gloss.gloss_line

    @property
    def is_complete(self) -> bool:
        """Whether every word could be glossed: it's in the Lexicon, spelled, and fits its Paradigm. See InterlinearGloss.is_complete."""
        return self.gloss.is_complete

    @property
    def fills_translation(self) -> bool:
        """Whether `fill` would change the Sentence's free translation."""
        return bool(self.free_translation) and self.free_translation != self.sentence.translation

    def fill(self, text: Text):
        """Write the free translation into the Sentence's own, in `text`, the Text it's in.

        :raises KeyError: If the Sentence isn't in the Text.
        """
        text.set_translation(self.sentence, self.free_translation)

def realizer_for(gloss_language: str) -> Realizer:
    """The built-in Realizer for a Gloss Language code, like "en" or "en-GB": English's, or the gloss line for any other language."""
    if gloss_language.split("-")[0].lower() == "en":
        return EnglishRealizer()
    return GlossLineRealizer()

def translate_sentence_back(language: Language, sentence: Sentence, realizer: Realizer,
                            orthography: Orthography | OrthographyChoice | None = PRIMARY) -> BackTranslation:
    """Translate a Sentence of a Language back, with `realizer` writing its free translation.

    The Interlinear Gloss's first line is spelled in `orthography`, like interlinear_gloss's.
    """
    gloss = interlinear_gloss(language, sentence, orthography)
    grammar = language.grammar
    words = []
    for column in gloss.words:
        spelled = column.word
        if spelled is None:
            continue
        resolved = spelled.resolved
        words.append(GlossedWord(len(words), resolved, column.gloss, _lemma(resolved), _kind(language, resolved)))
    roles = _roles(sentence.tokens, words, grammar.word_order)
    if roles is not None:
        words = [GlossedWord(w.index, w.resolved, w.gloss, w.lemma, w.kind, roles[w.index]) for w in words]
    tokens = sentence.tokens
    end = len(tokens)
    while end > 0 and isinstance(tokens[end - 1], PunctuationToken):
        end -= 1
    ending = "".join(t.text for t in tokens[end:] if isinstance(t, PunctuationToken))
    return BackTranslation(sentence, gloss, tuple(words), realizer.realize(words, ending))

def _lemma(resolved: ResolvedToken) -> str:
    token = resolved.token
    if resolved.entry is None:
        return token.text if isinstance(token, UnknownWordToken) else ""
    return " ".join(first_gloss(resolved.entry).split("."))

def _kind(language: Language, resolved: ResolvedToken) -> WordKind:
    # An Unknown Word, like a Lexical Gap the forward Translator left, is most likely a noun.
    if resolved.entry is None:
        return WordKind.NOUN
    part_of_speech = language.grammar.part_of_speech_of(resolved.entry)
    if part_of_speech is None:
        return WordKind.OTHER
    name = part_of_speech.name.strip().rstrip(".").casefold()
    if name in PRONOUN_NAMES:
        return WordKind.PRONOUN
    if name in NOUN_NAMES:
        return WordKind.NOUN
    if name in VERB_NAMES:
        return WordKind.VERB
    return WordKind.OTHER

def _roles(tokens: Sequence[Token], words: Sequence[GlossedWord], word_order: WordOrder) -> dict[int, Role] | None:
    # Which of the subject, verb, or object each word is, using the Word Order Shift's reorder: put the Sentence in SVO,
    # and then everything before the verb is the subject and everything after it the object. Each word stands in as a placeholder
    # holding its index, so the same word twice can't be mixed up. None when reorder can't tell, like with no verb.
    placeholders: list[Token] = []
    kinds: dict[str, WordKind] = {}
    for token in tokens:
        if isinstance(token, PunctuationToken):
            placeholders.append(token)
        elif isinstance(token, (WordToken, UnknownWordToken)):
            key = str(len(kinds))
            kinds[key] = words[len(kinds)].kind if len(kinds) < len(words) else WordKind.OTHER
            placeholders.append(UnknownWordToken(key))

    def kind(token: Token) -> WordKind | None:
        return kinds.get(token.text) if isinstance(token, UnknownWordToken) else None

    svo = reorder(placeholders, word_order, WordOrder.SVO, lambda t: kind(t) is WordKind.VERB,
                  lambda t: kind(t) in (WordKind.NOUN, WordKind.PRONOUN))
    if svo is None or not any(kind(t) is WordKind.VERB for t in svo):
        return None
    roles: dict[int, Role] = {}
    role = Role.SUBJECT
    for token in svo:
        if not isinstance(token, UnknownWordToken):
            continue
        if kind(token) is WordKind.VERB:
            role = Role.VERB
        elif role is Role.VERB:
            role = Role.OBJECT
        roles[int(token.text)] = role
    return roles

# English.

_IRREGULAR_PLURALS = {"man": "men", "woman": "women", "child": "children", "person": "people", "mouse": "mice", "foot": "feet",
                      "tooth": "teeth", "goose": "geese", "ox": "oxen", "sheep": "sheep", "fish": "fish", "deer": "deer"}
_IRREGULAR_PASTS = {"be": "was", "have": "had", "do": "did", "go": "went", "see": "saw", "eat": "ate", "drink": "drank", "come": "came",
                    "make": "made", "take": "took", "give": "gave", "know": "knew", "say": "said", "get": "got", "run": "ran",
                    "swim": "swam", "sing": "sang", "write": "wrote", "find": "found", "think": "thought", "sleep": "slept",
                    "speak": "spoke", "hear": "heard", "fly": "flew", "fall": "fell", "sit": "sat", "stand": "stood", "tell": "told",
                    "bring": "brought", "buy": "bought", "catch": "caught", "teach": "taught", "leave": "left", "feel": "felt",
                    "keep": "kept", "meet": "met", "put": "put", "read": "read", "become": "became", "begin": "began", "break": "broke",
                    "choose": "chose", "grow": "grew", "hold": "held", "lose": "lost", "ride": "rode", "rise": "rose", "throw": "threw",
                    "wear": "wore", "win": "won"}
_THIRD_PERSON = {"be": "is", "have": "has", "do": "does", "go": "goes"}
_OBJECT_PRONOUNS = {"i": "me", "we": "us", "he": "him", "she": "her", "they": "them"}
# A person and number on a pronoun the Gloss names, like they: (person, plural).
_PRONOUNS = {"i": (1, False), "me": (1, False), "we": (1, True), "us": (1, True), "you": (2, False), "he": (3, False), "him": (3, False),
             "she": (3, False), "her": (3, False), "it": (3, False), "they": (3, True), "them": (3, True)}
# The pronoun put back for a dropped subject, by person and number.
_DROPPED = {(1, False): "I", (1, True): "we", (2, False): "you", (2, True): "you", (3, False): "it", (3, True): "they"}
# A person in an abbreviation, like the 3 in 3SG, and the number after it, if any.
_PERSON = re.compile(r"([123])(SG|PL|DU)?")
_VOWELS = "aeiou"

def _is_plural(tags: frozenset[str]) -> bool:
    return bool(tags & {"PL", "DU"}) or any(m is not None and m.group(2) in ("PL", "DU") for m in map(_PERSON.fullmatch, tags))

def _person(tags: frozenset[str]) -> int | None:
    for tag in tags:
        match = _PERSON.fullmatch(tag)
        if match is not None:
            return int(match.group(1))
    return None

def _agreement(verb: Sequence[GlossedWord], subject: Sequence[GlossedWord]) -> tuple[int | None, bool]:
    # The person and number the verb agrees with: its own Values first, and then its subject's.
    tags = frozenset(tag for word in verb for tag in word.tags)
    person, plural = _person(tags), _is_plural(tags)
    if person is None:
        heads = [w for w in subject if w.kind in (WordKind.NOUN, WordKind.PRONOUN)]
        head = heads[-1] if heads else None
        if head is not None and head.kind is WordKind.PRONOUN and head.lemma.casefold() in _PRONOUNS:
            person, plural = _PRONOUNS[head.lemma.casefold()]
        elif head is not None:
            person = _person(head.tags) or 3
            plural = plural or _is_plural(head.tags) or len(heads) > 1
    return person, plural

def _common_nouns_only(words: Sequence[GlossedWord]) -> bool:
    return any(w.kind is WordKind.NOUN for w in words) and not any(w.kind is WordKind.PRONOUN for w in words)

def _dropped_pronoun(person: int | None, plural: bool) -> list[str]:
    return [_DROPPED[(person, plural)]] if person is not None else []

def _noun_phrase(words: Sequence[GlossedWord], subject: bool) -> list[str]:
    # English puts modifiers before the noun, so the nouns go last, keeping the Sentence's order otherwise.
    nouns = [w for w in words if w.kind in (WordKind.NOUN, WordKind.PRONOUN)]
    ordered = [w for w in words if w.kind not in (WordKind.NOUN, WordKind.PRONOUN)] + nouns
    pieces = []
    for word in ordered:
        if word.kind is WordKind.PRONOUN:
            lemma = word.lemma
            pieces.append(lemma if subject else _OBJECT_PRONOUNS.get(lemma.casefold(), lemma))
        elif word.kind is WordKind.NOUN:
            pieces.append(_plural(word.lemma) if _is_plural(word.tags) else word.lemma)
        else:
            pieces.append(word.lemma)
    head = nouns[-1] if nouns else None
    if head is not None and head.kind is WordKind.NOUN:
        article = _article(head, pieces[0])
        if article:
            pieces.insert(0, article)
    return pieces

def _article(head: GlossedWord, first: str) -> str:
    tags = head.tags
    if "INDF" in tags:
        if _is_plural(tags):
            return ""
        return "an" if first[:1].lower() in _VOWELS else "a"
    return "the"

def _verb_phrase(words: Sequence[GlossedWord], person: int | None, plural: bool) -> list[str]:
    # The first verb carries the tense and agreement, and anything after it in the run stays as it is.
    tags = frozenset(tag for word in words for tag in word.tags)
    pieces = []
    for i, word in enumerate(words):
        pieces.append(_verb(word.lemma, tags, person, plural) if i == 0 and word.kind is WordKind.VERB else word.lemma)
    return pieces

def _verb(lemma: str, tags: frozenset[str], person: int | None, plural: bool) -> str:
    if not lemma:
        return lemma
    first, *rest = lemma.split(" ")
    if "FUT" in tags:
        return " ".join(["will", first, *rest])
    if "PST" in tags:
        if first == "be":
            first = "were" if plural or person == 2 else "was"
        else:
            first = _past(first)
    elif first == "be":
        first = "am" if person == 1 and not plural else "is" if (person in (3, None) and not plural) else "are"
    elif (person in (3, None)) and not plural:
        first = _third_person(first)
    return " ".join([first, *rest])

def _inflect_alone(word: GlossedWord) -> str:
    # A word in a Sentence whose order couldn't be worked out, inflected with only its own Values.
    if word.kind is WordKind.NOUN and _is_plural(word.tags):
        return _plural(word.lemma)
    if word.kind is WordKind.VERB:
        tags = word.tags
        return _verb(word.lemma, tags, _person(tags), _is_plural(tags))
    return word.lemma

def _plural(lemma: str) -> str:
    # Only the last word of a Gloss like "fire truck" takes the plural.
    *rest, last = lemma.split(" ")
    lower = last.lower()
    if lower in _IRREGULAR_PLURALS:
        plural = _IRREGULAR_PLURALS[lower]
    elif lower.endswith(("s", "x", "z", "ch", "sh")):
        plural = last + "es"
    elif lower.endswith("y") and len(lower) > 1 and lower[-2] not in _VOWELS:
        plural = last[:-1] + "ies"
    else:
        plural = last + "s"
    return " ".join([*rest, plural])

def _third_person(verb: str) -> str:
    lower = verb.lower()
    if lower in _THIRD_PERSON:
        return _THIRD_PERSON[lower]
    if lower.endswith(("s", "x", "z", "ch", "sh", "o")):
        return verb + "es"
    if lower.endswith("y") and len(lower) > 1 and lower[-2] not in _VOWELS:
        return verb[:-1] + "ies"
    return verb + "s"

def _past(verb: str) -> str:
    lower = verb.lower()
    if lower in _IRREGULAR_PASTS:
        return _IRREGULAR_PASTS[lower]
    if lower.endswith("e"):
        return verb + "d"
    if lower.endswith("y") and len(lower) > 1 and lower[-2] not in _VOWELS:
        return verb[:-1] + "ied"
    if re.fullmatch(r"[^aeiou]*[aeiou][bdgmnprt]", lower):
        # One short syllable doubles its last consonant, like stopped.
        return verb + verb[-1] + "ed"
    return verb + "ed"

__all__ = ["BackTranslation", "EnglishRealizer", "GlossLineRealizer", "GlossedWord", "PRONOUN_NAMES", "Realizer", "WordKind", "realizer_for",
           "translate_sentence_back"]
