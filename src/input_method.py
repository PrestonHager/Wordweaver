# input_method.py
#
# The input method of a logography: each Logogram has readings, you type one, and pick the Logogram from the candidates,
# the way Chinese is typed with pinyin (#309). This module is the data and the ASCII romanization, with no Qt.
# Orthography holds an InputMethod, so this module doesn't import orthography.py, and the two can't import each other in a loop.
# The readings themselves, the ranking, and the composing keys are in logogram_readings.py.

import unicodedata
from collections.abc import Iterable

# What each IPA symbol is typed as in a reading. Reading keys only use the letters a to z, since the digits pick a candidate
# and every input method we export to accepts plain letters. Plain letters that IPA shares with ASCII stay as they are,
# except j, which is /j/ as in "yes", so it's y. A symbol that isn't here and isn't a letter, like a tone mark, is left out.
# The Keyboard Layouts guide's "Typing a logography" section (docs/source/guides/keyboards.rst) shows this table, so change both together.
ROMANIZATION: dict[str, str] = {
    # Affricates first: they're two symbols, and they're tried before one symbol at a time.
    "t͡ʃ": "ch", "tʃ": "ch", "d͡ʒ": "j", "dʒ": "j", "t͡s": "ts", "d͡z": "dz", "t͡ɕ": "ch", "tɕ": "ch", "d͡ʑ": "j", "dʑ": "j",
    # Plosives.
    "ʈ": "t", "ɖ": "d", "ɟ": "j", "ɡ": "g", "ɢ": "g", "ʔ": "q", "ʡ": "q",
    # Nasals.
    "ɱ": "m", "ɳ": "n", "ɲ": "ny", "ŋ": "ng", "ɴ": "n",
    # Trills, taps and flaps.
    "ʙ": "b", "ʀ": "r", "ⱱ": "v", "ɾ": "r", "ɽ": "r", "ɺ": "l",
    # Fricatives.
    "ɸ": "f", "β": "v", "θ": "th", "ð": "dh", "ʃ": "sh", "ʒ": "zh", "ʂ": "sh", "ʐ": "zh", "ɕ": "sh", "ʑ": "zh", "ç": "hy", "ʝ": "y",
    "ɣ": "gh", "χ": "kh", "ʁ": "r", "ħ": "h", "ʕ": "h", "ɦ": "h", "ʜ": "h", "ʢ": "h", "ɧ": "sh", "ɬ": "hl", "ɮ": "l",
    # Approximants.
    "j": "y", "ʋ": "v", "ɹ": "r", "ɻ": "r", "ɰ": "w", "ɭ": "l", "ʎ": "ly", "ʟ": "l", "ɫ": "l", "ʍ": "wh", "ɥ": "w",
    # Clicks, written the way Zulu does, and implosives.
    "ʘ": "p", "ǀ": "c", "ǃ": "q", "ǂ": "c", "ǁ": "x", "ɓ": "b", "ɗ": "d", "ʄ": "j", "ɠ": "g", "ʛ": "g",
    # Vowels, as the nearest of a, e, i, o, u.
    "y": "u", "ɨ": "i", "ʉ": "u", "ɯ": "u", "ɪ": "i", "ʏ": "u", "ʊ": "u", "ø": "o", "ɘ": "e", "ɵ": "o", "ɤ": "o",
    "ə": "e", "ɛ": "e", "œ": "o", "ɜ": "e", "ɞ": "o", "ʌ": "a", "ɔ": "o", "æ": "a", "ɐ": "a", "ɶ": "o", "ɑ": "a", "ɒ": "o",
    "ɚ": "er", "ɝ": "er",
    # Secondary articulations that are written as a letter. Every other mark, like length, stress and tone, is left out.
    "ʰ": "h", "ʷ": "w", "ʲ": "y", "ⁿ": "n", "ˡ": "l",
}
_LONGEST = max(len(symbol) for symbol in ROMANIZATION)

def romanize(ipa: str) -> str:
    """Write IPA as a reading you can type, with the letters a to z only, like /ʔəˈŋa/ as qenga. See ROMANIZATION."""
    text = unicodedata.normalize("NFC", ipa)
    out = []
    position = 0
    while position < len(text):
        for length in range(min(_LONGEST, len(text) - position), 0, -1):
            piece = text[position:position + length]
            if piece in ROMANIZATION:
                out.append(ROMANIZATION[piece])
                position += length
                break
        else:
            out.append(_plain(text[position]))
            position += 1
    return "".join(out)

def _plain(char: str) -> str:
    # A letter with an accent loses it, like é as e, and anything that isn't then a letter a to z is left out.
    base = unicodedata.normalize("NFD", char.casefold())
    return "".join(c for c in base if "a" <= c <= "z")

def reading_key(text: str) -> str:
    """What a reading is typed as: lowercase letters a to z, without spaces, accents, or marks, so "Water-fall" is waterfall.

    A letter that isn't Latin, like an IPA symbol, goes through ROMANIZATION, so a spelling with ʃ is typed with sh.
    Unlike romanize, the letters a to z stay as they are, since a Gloss or a Latin spelling isn't IPA: "yes" isn't /yes/.
    """
    out = []
    for char in unicodedata.normalize("NFC", text.casefold()):
        if "a" <= char <= "z":
            out.append(char)
        elif char in ROMANIZATION:
            out.append(ROMANIZATION[char])
        else:
            out.append(_plain(char))
    return "".join(out)

class InputMethod:
    """The input method settings of a logography's Orthography, and the readings you added and the picks you made.

    Every Logogram gets readings from its Entry: its Form romanized, its spelling in another Orthography of the Language
    (`reading_orthography_id`), and its first Gloss. These can be turned off, and you can add custom readings of your own.
    Custom readings and picks are kept by the ID of the Logogram's Entry-level Spelling Rule. They stay when the rule is removed,
    so undoing that gets them back, but only the ones of rules that are still there are saved.
    """

    def __init__(self):
        # Another Orthography of the same Language whose spelling of each Entry is a reading, or None.
        self.reading_orthography_id: int | None = None
        self.form_readings = True
        self.gloss_readings = True
        self._custom: dict[int, tuple[str, ...]] = {}
        self._picks: dict[int, int] = {}

    def custom_readings(self, rule_id: int) -> tuple[str, ...]:
        """The readings you added to a Logogram, as reading keys, in the order you added them."""
        return self._custom.get(rule_id, ())

    def set_custom_readings(self, rule_id: int, readings: Iterable[str]):
        """Give a Logogram these custom readings, replacing the ones it had. Each is kept as its reading key, once.

        :raises ValueError: If one has nothing you can type, like only punctuation. Nothing is changed then.
        """
        keys = []
        for reading in readings:
            if not reading.strip():
                continue
            key = reading_key(reading)
            if not key:
                raise ValueError(f"“{reading.strip()}” has no letters to type")
            if key not in keys:
                keys.append(key)
        if keys:
            self._custom[rule_id] = tuple(keys)
        else:
            self._custom.pop(rule_id, None)

    def picks(self, rule_id: int) -> int:
        """How many times you've picked a Logogram, which ranks it higher among candidates for the same reading."""
        return self._picks.get(rule_id, 0)

    def record_pick(self, rule_id: int):
        self._picks[rule_id] = self._picks.get(rule_id, 0) + 1

    def _restore(self, rule_id: int, custom: Iterable[str], picks: int):
        # For loading: the keys were checked when they were saved, but they're made into keys again in case the table changed.
        keys = tuple(dict.fromkeys(key for key in (reading_key(reading) for reading in custom) if key))
        if keys:
            self._custom[rule_id] = keys
        if picks > 0:
            self._picks[rule_id] = picks

__all__ = ["InputMethod", "ROMANIZATION", "reading_key", "romanize"]
