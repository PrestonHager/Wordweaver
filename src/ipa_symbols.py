# ipa_symbols.py
#
# The IPA symbols the palette shows, with their names and typing shortcuts, and the code that turns shortcuts into symbols.

import unicodedata
from typing import NamedTuple

from phonology_const import NON_PULMONIC_CONSONANTS, PULMONIC_CONSONANTS, VOWELS

class IpaSymbol(NamedTuple):
    """One symbol in the palette.

    :param symbol: What gets inserted. Diacritics are the combining character on its own.
    :param name: Its IPA name, like "voiceless glottal plosive".
    :param escape: The typing shortcut, like ``\\?``, or "" for a symbol that's on the keyboard already, like p.
    """
    symbol: str
    name: str
    escape: str

    @property
    def label(self) -> str:
        """The symbol as a button shows it. A combining diacritic goes on a dotted circle, so it has something to sit on."""
        return f"◌{self.symbol}" if is_combining(self.symbol) else self.symbol

# The typing shortcuts are X-SAMPA (https://en.wikipedia.org/wiki/X-SAMPA) with a backslash in front, so \? is ʔ and \@ is ə.
# X-SAMPA codes that have a backslash of their own, like ?\ for ʕ, drop it and get a second backslash in front instead: \\? is ʕ.
# That way a backslash always starts a shortcut, and \?\@ is ʔə.
# NOTE: X-SAMPA has no codes for the labiodental flap, the tie bar, or the tone letters, so those are our own (marked "ours").
XSAMPA = {
    # Pulmonic consonants that aren't plain letters.
    "ʈ": "t`", "ɖ": "d`", "ɟ": "J\\", "ɡ": "g", "ɢ": "G\\", "ʔ": "?",
    "ɱ": "F", "ɳ": "n`", "ɲ": "J", "ŋ": "N", "ɴ": "N\\",
    "ʙ": "B\\", "ʀ": "R\\",
    "ⱱ": "V\\",  # ours
    "ɾ": "4", "ɽ": "r`",
    "ɸ": "p\\", "β": "B", "θ": "T", "ð": "D", "ʃ": "S", "ʒ": "Z", "ʂ": "s`", "ʐ": "z`", "ç": "C", "ʝ": "j\\",
    "ɣ": "G", "χ": "X", "ʁ": "R", "ħ": "X\\", "ʕ": "?\\", "ɦ": "h\\",
    "ɬ": "K", "ɮ": "K\\",
    "ʋ": "P", "ɹ": "r\\", "ɻ": "r\\`", "ɰ": "M\\",
    "ɭ": "l`", "ʎ": "L", "ʟ": "L\\",
    # Non-pulmonic consonants.
    "ʘ": "O\\", "ǀ": "|\\", "ǃ": "!\\", "ǂ": "=\\", "ǁ": "|\\|\\",
    "ɓ": "b_<", "ɗ": "d_<", "ʄ": "J\\_<", "ɠ": "g_<", "ʛ": "G\\_<",
    "pʼ": "p_>", "tʼ": "t_>", "kʼ": "k_>", "sʼ": "s_>",
    # Other symbols.
    "ʍ": "W", "ɥ": "H", "ʜ": "H\\", "ʢ": "<\\", "ʡ": ">\\", "ɕ": "s\\", "ʑ": "z\\", "ɺ": "l\\", "ɧ": "x\\", "ɫ": "5",
    "ɚ": "@`", "ɝ": "3`",
    "͡": "__",  # ours
    # Vowels.
    "ɨ": "1", "ʉ": "}", "ɯ": "M", "ɪ": "I", "ʏ": "Y", "ʊ": "U", "ø": "2", "ɘ": "@\\", "ɵ": "8", "ɤ": "7",
    "ə": "@", "ɛ": "E", "œ": "9", "ɜ": "3", "ɞ": "3\\", "ʌ": "V", "ɔ": "O", "æ": "{", "ɐ": "6", "ɶ": "&", "ɑ": "A", "ɒ": "Q",
    # Diacritics.
    "̥": "_0", "̬": "_v", "ʰ": "_h", "̹": "_O", "̜": "_c", "̟": "_+", "̠": "_-",
    "̈": "_\"", "̽": "_x", "̩": "=", "̯": "_^", "˞": "`", "̤": "_t", "̰": "_k",
    "̼": "_N", "ʷ": "_w", "ʲ": "'", "ˠ": "_G", "ˤ": "_?\\", "̴": "_e", "̝": "_r", "̞": "_o",
    "̘": "_A", "̙": "_q", "̪": "_d", "̺": "_a", "̻": "_m", "̃": "~", "ⁿ": "_n",
    "ˡ": "_l", "̚": "_}", "ʼ": "_>",
    # Suprasegmentals.
    "ˈ": "\"", "ˌ": "%", "ː": ":", "ˑ": ":\\", "̆": "_X", "‖": "||", "‿": "-\\",
    # Tones.
    "̋": "_T", "́": "_H", "̄": "_M", "̀": "_L", "̏": "_B", "̌": "_R", "̂": "_F",
    "˥": "_5", "˦": "_4", "˧": "_3", "˨": "_2", "˩": "_1",  # ours
    "ꜜ": "!", "ꜛ": "^", "↗": "<R>", "↘": "<F>",
}

def escape_for(xsampa: str) -> str:
    """Turn an X-SAMPA code into the shortcut you type, so ? is \\? and ?\\ is \\\\?."""
    if "\\" in xsampa:
        return "\\\\" + xsampa.replace("\\", "")
    return "\\" + xsampa

def is_combining(symbol: str) -> bool:
    # Combining diacritics and the tie bar sit on the letter before them.
    return len(symbol) == 1 and unicodedata.combining(symbol) > 0

# Names for the chart's rows and columns, spelled the way the IPA chart does.
_PLACES = {"bi-labial": "bilabial", "labio-dental": "labiodental", "post-alveolar": "postalveolar", "palato-alveolar": "palatoalveolar"}
_MANNERS = {"tap": "tap or flap", "lateral-fricative": "lateral fricative", "lateral-approximant": "lateral approximant",
            "lateral-click": "lateral click", "ejective-fricative": "ejective fricative"}

def _symbol(symbol: str, name: str) -> IpaSymbol:
    return IpaSymbol(symbol, name, escape_for(XSAMPA[symbol]) if symbol in XSAMPA else "")

def _consonant_groups(chart: dict[str, dict[str, dict[str, str]]]) -> list[tuple[str, list[IpaSymbol]]]:
    # One row per manner, in the chart's order, voiceless before voiced.
    groups = []
    for manner, places in chart.items():
        manner_name = _MANNERS.get(manner, manner)
        symbols = []
        for place, voicings in places.items():
            for voicing, symbol in voicings.items():
                symbols.append(_symbol(symbol, f"{voicing} {_PLACES.get(place, place)} {manner_name}"))
        groups.append((manner_name.capitalize(), symbols))
    return groups

def _vowel_groups() -> list[tuple[str, list[IpaSymbol]]]:
    groups = []
    for height, columns in VOWELS.items():
        symbols = [_symbol(symbol, f"{height} {backness} {rounding} vowel")
                   for backness, roundings in columns.items() for rounding, symbol in roundings.items()]
        groups.append((height.capitalize(), symbols))
    return groups

def _group(name: str, symbols: str) -> tuple[str, list[IpaSymbol]]:
    # A group from "symbol=name" lines.
    pairs = [line.split("=", 1) for line in symbols.strip().splitlines()]
    return name, [_symbol(symbol.strip(), label.strip()) for symbol, label in pairs]

# The palette's tabs, each with rows of symbols, in the order the IPA chart has them.
SECTIONS: list[tuple[str, list[tuple[str, list[IpaSymbol]]]]] = [
    ("Consonants", _consonant_groups(PULMONIC_CONSONANTS)),
    ("Non-pulmonic", _consonant_groups(NON_PULMONIC_CONSONANTS)),
    ("Other", [
        _group("Other", """
            ʍ=voiceless labial-velar fricative
            w=voiced labial-velar approximant
            ɥ=voiced labial-palatal approximant
            ʜ=voiceless epiglottal fricative
            ʢ=voiced epiglottal fricative
            ʡ=epiglottal plosive
            ɕ=voiceless alveolo-palatal fricative
            ʑ=voiced alveolo-palatal fricative
            ɺ=voiced alveolar lateral flap
            ɧ=simultaneous ʃ and x
            ɫ=velarized alveolar lateral approximant
        """),
        _group("Rhotic vowels", """
            ɚ=rhotic mid central vowel
            ɝ=rhotic open-mid central vowel
        """),
        _group("Joining", """
            ͡=tie bar, for affricates like t͡s
        """),
    ]),
    ("Vowels", _vowel_groups()),
    ("Diacritics", [
        _group("Phonation", """
            ̥=voiceless
            ̬=voiced
            ʰ=aspirated
            ̤=breathy voiced
            ̰=creaky voiced
        """),
        _group("Secondary", """
            ʷ=labialized
            ʲ=palatalized
            ˠ=velarized
            ˤ=pharyngealized
            ̴=velarized or pharyngealized
            ʼ=ejective
        """),
        _group("Place", """
            ̪=dental
            ̺=apical
            ̻=laminal
            ̼=linguolabial
            ̟=advanced
            ̠=retracted
            ̈=centralized
            ̽=mid-centralized
            ̝=raised
            ̞=lowered
            ̘=advanced tongue root
            ̙=retracted tongue root
        """),
        _group("Vowels", """
            ̹=more rounded
            ̜=less rounded
            ̃=nasalized
            ˞=rhoticity
            ̩=syllabic
            ̯=non-syllabic
        """),
        _group("Release", """
            ⁿ=nasal release
            ˡ=lateral release
            ̚=no audible release
        """),
    ]),
    ("Suprasegmentals", [
        _group("Stress", """
            ˈ=primary stress
            ˌ=secondary stress
        """),
        _group("Length", """
            ː=long
            ˑ=half-long
            ̆=extra-short
        """),
        _group("Breaks", """
            .=syllable break
            |=minor (foot) group
            ‖=major (intonation) group
            ‿=linking (absence of a break)
        """),
    ]),
    ("Tones", [
        _group("Tone letters", """
            ˥=extra high tone
            ˦=high tone
            ˧=mid tone
            ˨=low tone
            ˩=extra low tone
        """),
        _group("Tone marks", """
            ̋=extra high tone
            ́=high tone
            ̄=mid tone
            ̀=low tone
            ̏=extra low tone
            ̌=rising tone
            ̂=falling tone
        """),
        _group("Intonation", """
            ꜜ=downstep
            ꜛ=upstep
            ↗=global rise
            ↘=global fall
        """),
    ]),
]

# Every symbol by what it inserts, for tooltips on the Language's own Phonemes.
SYMBOLS: dict[str, IpaSymbol] = {}
for _, _groups in SECTIONS:
    for _, _symbols in _groups:
        for _item in _symbols:
            SYMBOLS.setdefault(_item.symbol, _item)
# The shortcut for each symbol.
ESCAPES: dict[str, str] = {item.escape: item.symbol for item in SYMBOLS.values() if item.escape}
_PREFIXES = {escape[:i] for escape in ESCAPES for i in range(1, len(escape))}
_LONGEST = max(len(escape) for escape in ESCAPES)

def describe(symbol: str) -> str:
    """A tooltip for a symbol: its name and the shortcut to type it, if it has one."""
    item = SYMBOLS.get(symbol)
    if item is None:
        return f"/{symbol}/"
    shortcut = f"\nShortcut: {item.escape}" if item.escape else ""
    return f"{item.label}  {item.name}{shortcut}"

class EscapeTyper:
    """Turns typing shortcuts into IPA symbols as you type.

    Call `typed` after each character typed into a field. A shortcut turns into its symbol as soon as it's complete,
    and if the next character makes it a longer shortcut, like the ` in \\@` (ɚ) after \\@ (ə), the symbol is swapped.
    """

    def __init__(self):
        # The last shortcut we turned into a symbol: where the symbol starts, the shortcut, and the text right after.
        self._last: tuple[int, str, str] | None = None

    def reset(self):
        self._last = None

    def typed(self, text: str, cursor: int) -> tuple[int, int, str] | None:
        """Look at the text after one character was typed just before `cursor`.

        :returns: The span to replace and what to replace it with, as (start, end, replacement), or None to leave it.
        """
        last, self._last = self._last, None
        if last is not None:
            start, escape, before = last
            end = start + len(ESCAPES[escape])
            # Only if the character went right after the symbol and nothing else changed.
            if cursor == end + 1 and text[:end] == before[:end] and text[cursor:] == before[end:]:
                longer = escape + text[end]
                if longer in ESCAPES:
                    return self._replace(text, start, cursor, longer)
                if longer in _PREFIXES:
                    # It's the start of a longer shortcut, so put the shortcut back to finish typing it.
                    return start, cursor, longer
        # Otherwise look for a whole shortcut just before the cursor, taking the longest, so \\? (ʕ) wins over \? (ʔ).
        for length in range(min(_LONGEST, cursor), 1, -1):
            escape = text[cursor - length:cursor]
            if escape in ESCAPES:
                return self._replace(text, cursor - length, cursor, escape)
        return None

    def _replace(self, text: str, start: int, end: int, escape: str) -> tuple[int, int, str]:
        symbol = ESCAPES[escape]
        self._last = (start, escape, text[:start] + symbol + text[end:])
        return start, end, symbol

def convert(text: str, typer: EscapeTyper | None = None) -> str:
    """Type `text` one character at a time with shortcuts on, and return what ends up in the field."""
    typer = typer or EscapeTyper()
    result, cursor = "", 0
    for char in text:
        result = result[:cursor] + char + result[cursor:]
        cursor += 1
        change = typer.typed(result, cursor)
        if change is not None:
            start, end, replacement = change
            result = result[:start] + replacement + result[end:]
            cursor = start + len(replacement)
    return result

__all__ = ["IpaSymbol", "SECTIONS", "SYMBOLS", "ESCAPES", "XSAMPA", "EscapeTyper", "convert", "describe", "escape_for", "is_combining"]
