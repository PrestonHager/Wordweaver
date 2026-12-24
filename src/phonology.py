# phonology.py

import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import lru_cache

from ipa3 import UNICODE_TO_IPA
from ipa3.ipachar import IPAChar, IPAConsonant, IPADiacritic, IPAVowel
from ipa3.ipastring import IPAString

@dataclass(frozen=True)
class Phoneme:
    """A single distinctive sound of a Language, written as an IPA symbol, with a stable ID."""
    id: int
    symbol: str

    @property
    def ipa(self) -> IPAConsonant | IPAVowel:
        char = ipa_char(self.symbol)
        assert char is not None, f"{self.symbol!r} isn't a Phoneme"
        return char

    def __str__(self) -> str:
        return self.symbol

# The mark under a vowel that isn't the core of its syllable, like the u̯ in the diphthong /au̯/.
NON_SYLLABIC_MARK = "\u032f"

@lru_cache(maxsize=4096)
def ipa_char(symbol: str) -> IPAConsonant | IPAVowel | None:
    """Read a symbol as one IPA consonant or vowel, or give None if it isn't one.

    The symbol can be a letter ipa3 knows, like p or t͡s, followed by IPA diacritics, like pʰ, ã or e̯.
    Then it has the letter's features with the diacritics' added, so /pʰ/ is still a voiceless bilabial plosive.
    A diacritic for voicing, like the ring in b̥, takes the place of the letter's voicing.
    Composed letters like ã (U+00E3) and ä (U+00E4) are read the same as a letter and its combining mark.
    A vowel letter marked non-syllabic is always a vowel, so u̯ isn't read as /w/ like ipa3 does.
    A length mark isn't part of a Phoneme, since a long Phoneme is a Phoneme followed by ː.
    """
    if NON_SYLLABIC_MARK in symbol[1:]:
        # ipa3 has u̯ as another way to write /w/, and i̯̊ as a voiceless /j/, so read the vowel without the mark and then add it.
        vowel = ipa_char(symbol[0] + symbol[1:].replace(NON_SYLLABIC_MARK, "", 1))
        if isinstance(vowel, IPAVowel):
            return _with_diacritics(vowel, [UNICODE_TO_IPA[NON_SYLLABIC_MARK]], symbol)
    char = UNICODE_TO_IPA.get(symbol)
    if isinstance(char, (IPAConsonant, IPAVowel)):
        return char
    composed = unicodedata.normalize("NFC", symbol)
    spellings = [symbol, composed, unicodedata.normalize("NFD", symbol)]
    # Two IPA letters, ç and ü, are only in ipa3's table composed. Try them that way first, so u and a diaeresis is read as ü, not as a u with a mark.
    if composed[:1] != symbol[:1] and composed[:1] in UNICODE_TO_IPA:
        spellings.insert(0, composed)
    for text in dict.fromkeys(spellings):
        chars = _ipa_chars(text)
        if chars and isinstance(chars[0], (IPAConsonant, IPAVowel)) and all(_is_diacritic(c) for c in chars[1:]):
            return _with_diacritics(chars[0], chars[1:], symbol)
    return None

def same_sound(a: str, b: str) -> bool:
    """Check that two symbols are the same sound, even if one has its marks composed and the other doesn't, like ã as U+00E3 or as a and a tilde."""
    return a == b or unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b)

# Tie bars join two letters into one Phoneme, like the affricate /t͡s/.
# They're diacritics to ipa3, but a letter with one after it isn't a Phoneme until the second letter comes.
TIE_BARS = "͜͡"

def _is_diacritic(char: IPAChar) -> bool:
    return isinstance(char, IPADiacritic) and str(char.unicode_repr) not in TIE_BARS

def is_ipa_diacritic(c: str) -> bool:
    """Check that a character is an IPA diacritic that can go on a letter, like ʰ or the tilde in ã. Tie bars and tones aren't."""
    char = UNICODE_TO_IPA.get(c)
    return char is not None and _is_diacritic(char)

def _ipa_chars(text: str) -> list[IPAChar] | None:
    try:
        return list(IPAString(unicode_string=text))
    except ValueError:
        return None

def _with_diacritics(base: IPAConsonant | IPAVowel, diacritics: list[IPAChar], symbol: str) -> IPAConsonant | IPAVowel:
    added = [d for diacritic in diacritics for d in diacritic.descriptors if d != "diacritic"]
    name = " ".join(added + [str(base.name)])
    # ipa3 keeps the last voicing it's given, so a voicing diacritic wins over the letter's own.
    return type(base)(name=name, unicode_repr=symbol, descriptors=list(base.descriptors) + added)

@lru_cache(maxsize=None)
def is_non_syllabic(symbol: str) -> bool:
    """Check that a symbol is a vowel marked non-syllabic, like the e̯ in the diphthong /ae̯/.

    It still fills a vowel position, but it can't be the Nucleus of a syllable on its own.
    """
    char = ipa_char(symbol)
    return isinstance(char, IPAVowel) and char.has_descriptor("non-syllabic")

def is_valid_phoneme(symbol: str) -> bool:
    """Check that a symbol is one IPA consonant or vowel, maybe with IPA diacritics after it, like pʰ."""
    return ipa_char(symbol) is not None

class PhonemeInventory:
    """The set of Phonemes a Language uses, kept in the order they were added."""

    def __init__(self, new_id: Callable[[], int]):
        self._new_id = new_id
        self._phonemes: dict[str, Phoneme] = {}
        self._frequencies: dict[int, float] = {}

    def add(self, symbol: str) -> Phoneme:
        if symbol in self._phonemes:
            return self._phonemes[symbol]
        if not is_valid_phoneme(symbol):
            raise ValueError(f"Not an IPA consonant or vowel: {symbol!r}")
        phoneme = Phoneme(self._new_id(), symbol)
        self._phonemes[symbol] = phoneme
        return phoneme

    def remove(self, symbol: str):
        phoneme = self._phonemes.pop(symbol)
        self._frequencies.pop(phoneme.id, None)

    def set_symbols(self, symbols: list[str]):
        invalid = [s for s in symbols if not is_valid_phoneme(s)]
        if invalid:
            raise ValueError(f"Not IPA consonants or vowels: {', '.join(repr(s) for s in invalid)}")
        for symbol in [s for s in self._phonemes if s not in symbols]:
            self.remove(symbol)
        for symbol in symbols:
            self.add(symbol)

    def get(self, symbol: str) -> Phoneme | None:
        return self._phonemes.get(symbol)

    def spelling_of(self, sound: str) -> str | None:
        """Get how the Inventory writes a sound, like a and a combining tilde for ã (U+00E3), or None if it doesn't have it."""
        if sound in self._phonemes:
            return sound
        composed = unicodedata.normalize("NFC", sound)
        return next((symbol for symbol in self._phonemes if unicodedata.normalize("NFC", symbol) == composed), None)

    def frequency(self, symbol: str) -> float | None:
        return self._frequencies.get(self._phonemes[symbol].id)

    def set_frequency(self, symbol: str, frequency: float | None):
        phoneme = self._phonemes[symbol]
        if frequency is None:
            self._frequencies.pop(phoneme.id, None)
            return
        frequency = float(frequency)
        if not 0 < frequency < float("inf"):
            raise ValueError(f"A Phoneme Frequency has to be a positive number, not {frequency}")
        self._frequencies[phoneme.id] = frequency

    def weights(self) -> dict[str, float]:
        return {p.symbol: self._frequencies.get(p.id, 1.0) for p in self._phonemes.values()}

    @property
    def symbols(self) -> list[str]:
        return list(self._phonemes)

    def _restore(self, phoneme: Phoneme):
        self._phonemes[phoneme.symbol] = phoneme

    def __iter__(self) -> Iterator[Phoneme]:
        return iter(list(self._phonemes.values()))

    def __len__(self) -> int:
        return len(self._phonemes)

    def __contains__(self, symbol: str) -> bool:
        return symbol in self._phonemes

__all__ = ["TIE_BARS", "Phoneme", "PhonemeInventory", "ipa_char", "is_ipa_diacritic", "is_valid_phoneme", "same_sound"]
