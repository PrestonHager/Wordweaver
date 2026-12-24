# keyboard_suggestion.py
#
# Suggested starting Keyboard Layouts. A suggestion puts each of a Script's Graphemes on the US key whose letter it's
# closest to, with the Graphemes an Orthography writes most often getting the easiest spots.
# It's worked out from scratch each time and is deterministic: the same Script, Orthography, and Lexicon always
# give the same layout. It only fills keys that are free, so keys the user mapped are kept unless they're cleared first.
#
# The heuristic, in order:
#   1. Count how often each Grapheme shows up when the Orthography spells the Lexicon. Graphemes are placed most common
#      first, then in the Script's order.
#   2. Work out each Grapheme's hints: the US keys it looks or sounds like. These come from its own character
#      (š is S, ŋ is N), then from the Phonemes the Orthography's Spelling Rules write with it (/θ/ is T), then from its
#      name (Cyrillic "zhe" is Z, an invented "tinco" is T).
#   3. A Grapheme with hints goes on the first free hint key, trying the base layer of every hint before Shift, then
#      AltGr, then Shift+AltGr. Graphemes that are just what a US key types, like a or ', go first, so they always
#      get their own key.
#   4. Graphemes with no free hint key fill what's left, easiest key first: the home row, then the top row, then the
#      bottom row, on the base layer, then Shift, then AltGr and Shift+AltGr, which can use every key but Space.
#   5. A capital whose small letter is in the Script goes on the Shift layer above it, like on a US keyboard. A small
#      letter with a capital only takes a spot whose shifted spot is free too, so they stay together.
# Base and Shift only fill the letter keys, so digits and punctuation keep working, unless a hint asks for one,
# like a glottal stop on the apostrophe key.

import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from keyboard import KEYS, Key, KeyboardLayout, KeyMapping, Layer, key

if TYPE_CHECKING:
    from lexicon import Entry
    from orthography import Orthography
    from writing import Grapheme

# Letters and IPA symbols that don't decompose to an ASCII letter, and the US keys they're closest to.
# Anything that decomposes, like š or é, already gives its base letter.
CLOSEST_KEYS: dict[str, str] = {
    "æ": "ae", "ɐ": "a", "ɑ": "a", "ɒ": "o", "ʌ": "u", "ə": "e", "ɘ": "e", "ɛ": "e", "ɜ": "e", "ɞ": "o", "ɪ": "i",
    "ɨ": "i", "ı": "i", "ʉ": "u", "ʊ": "u", "ɯ": "u", "ɔ": "o", "ø": "o", "œ": "o", "ɶ": "o", "ɵ": "o", "ɤ": "o",
    "ʏ": "y", "β": "bv", "ɓ": "b", "ʙ": "b", "ɕ": "s", "ð": "d", "đ": "d", "ɗ": "d", "ɖ": "d", "ɟ": "j", "ʄ": "j",
    "ȷ": "j", "ʝ": "j", "ɠ": "g", "ɢ": "g", "ɡ": "g", "ɣ": "g", "ɰ": "w", "ɦ": "h", "ħ": "h", "ɧ": "h", "ʜ": "h",
    "ɥ": "y", "ɭ": "l", "ɬ": "l", "ɮ": "l", "ʟ": "l", "ɫ": "l", "ł": "l", "ŀ": "l", "ʎ": "ly", "ɱ": "m", "ŋ": "n",
    "ɲ": "n", "ɳ": "n", "ɴ": "n", "ɸ": "f", "ɹ": "r", "ɺ": "r", "ɻ": "r", "ɽ": "r", "ɾ": "r", "ʀ": "r", "ʁ": "r",
    "ʂ": "s", "ʃ": "s", "ß": "s", "ſ": "s", "ʈ": "t", "θ": "t", "þ": "t", "ŧ": "t", "ʋ": "v", "ⱱ": "v", "ʍ": "w",
    "χ": "x", "ʐ": "z", "ʑ": "z", "ʒ": "z", "ʔ": "'", "ʕ": "'", "ʡ": "'", "ʼ": "'", "ʻ": "'",
}

# The letter keys, easiest first: the home row from the index fingers out, then the top row, then the bottom row.
EASY_LETTER_KEYS: tuple[str, ...] = (
    "AC04", "AC07", "AC03", "AC08", "AC02", "AC09", "AC01", "AC05", "AC06",
    "AD04", "AD07", "AD03", "AD08", "AD02", "AD09", "AD05", "AD06", "AD01", "AD10",
    "AB04", "AB07", "AB03", "AB06", "AB02", "AB05", "AB01",
)
# On the AltGr layers an unmapped key types nothing, so every key but Space can take a Grapheme after the letters.
_OTHER_KEYS = tuple(k.name for k in KEYS if k.name not in EASY_LETTER_KEYS and k.name != "SPCE")
FILL_ORDER: tuple[tuple[str, Layer], ...] = (
    tuple((name, Layer.BASE) for name in EASY_LETTER_KEYS)
    + tuple((name, Layer.SHIFT) for name in EASY_LETTER_KEYS)
    + tuple((name, Layer.ALTGR) for name in EASY_LETTER_KEYS + _OTHER_KEYS)
    + tuple((name, Layer.SHIFT_ALTGR) for name in EASY_LETTER_KEYS + _OTHER_KEYS)
)
_HINT_LAYERS = (Layer.BASE, Layer.SHIFT, Layer.ALTGR, Layer.SHIFT_ALTGR)
_SHIFTED = {Layer.BASE: Layer.SHIFT, Layer.ALTGR: Layer.SHIFT_ALTGR}
# What each US character is typed with, so a hint can be any character a US key types on its own.
_KEYS_BY_US = {k.us: k for k in KEYS if k.name != "SPCE"}

@dataclass(frozen=True)
class KeyboardSuggestion:
    """A suggested set of keys for a Keyboard Layout, and the Graphemes that didn't fit."""
    mappings: tuple[KeyMapping, ...]
    unplaced: tuple["Grapheme", ...]

    def __len__(self) -> int:
        return len(self.mappings)

def closest_keys(text: str) -> list[Key]:
    """The US keys a piece of text looks closest to, in order, each once: š gives S, æ gives A then E, and ʔ the apostrophe."""
    found: list[Key] = []
    for character in text:
        decomposed = unicodedata.normalize("NFD", character)
        base = decomposed[0] if decomposed else character
        letters = base.lower() if base.isascii() and base.isalpha() else CLOSEST_KEYS.get(base.lower(), CLOSEST_KEYS.get(base, ""))
        if not letters and base.isascii() and base in _KEYS_BY_US:
            letters = base
        for letter in letters:
            us_key = _KEYS_BY_US.get(letter)
            if us_key is not None and us_key not in found:
                found.append(us_key)
    return found

# Unicode letter names that don't start with the letter they're closest to. "" means it's closest to no key.
LETTER_NAME_KEYS: dict[str, str] = {
    "ie": "e", "io": "e", "short i": "j", "hard sign": "", "soft sign": "", "final sigma": "s", "phi": "f", "chi": "x",
}

def _name_keys(grapheme: "Grapheme") -> list[Key]:
    # A Unicode letter's name says how it's read, like "cyrillic small letter zhe", so its first letter is a good guess.
    # Letter names like "el" and "es" are named for their consonant, and a few others are in LETTER_NAME_KEYS.
    # A Grapheme the user named, like "tinco", goes by its name's first letter instead.
    name = grapheme.name.lower().strip()
    if " letter " in f" {name} ":
        letter_name = name.split("letter", 1)[1].strip()
        if letter_name in LETTER_NAME_KEYS:
            return closest_keys(LETTER_NAME_KEYS[letter_name])
        if len(letter_name) == 2 and letter_name[0] == "e" and letter_name[1] not in "aeiou":
            return closest_keys(letter_name[1])
        return closest_keys(letter_name[:1])
    if name.startswith("u+"):
        return []
    return closest_keys(name[:1])

def _rule_keys(grapheme: "Grapheme", orthography: "Orthography | None") -> list[Key]:
    # The Phonemes the Orthography writes with the Grapheme. A rule that writes as many Graphemes as it spells
    # Phonemes lines them up one to one. Otherwise each of its Graphemes gets all of its Phonemes.
    if orthography is None:
        return []
    found: list[Key] = []
    for rule in orthography.rules:
        if grapheme.id not in rule.grapheme_ids:
            continue
        if len(rule.phonemes) == len(rule.grapheme_ids):
            phonemes = [p for p, g in zip(rule.phonemes, rule.grapheme_ids) if g == grapheme.id]
        else:
            phonemes = list(rule.phonemes)
        for phoneme in phonemes:
            found += [k for k in closest_keys(phoneme) if k not in found]
    return found

def grapheme_hints(grapheme: "Grapheme", orthography: "Orthography | None" = None) -> list[Key]:
    """The US keys a Grapheme looks or sounds like, best first: from its character, then from the Phonemes the
    Orthography writes with it, then from its name. Private Use Graphemes have no character to go by."""
    hints: list[Key] = []
    if grapheme.text is not None and not grapheme.is_private_use:
        hints += closest_keys(grapheme.text)
    for found in (_rule_keys(grapheme, orthography), _name_keys(grapheme)):
        hints += [k for k in found if k not in hints]
    return hints

def grapheme_counts(orthography: "Orthography", entries: Iterable["Entry"]) -> Counter[int]:
    """How many times each Grapheme, by ID, shows up when the Orthography spells the Entries. Unfinished ones are skipped."""
    counts: Counter[int] = Counter()
    for entry in entries:
        if entry.is_unfinished:
            continue
        counts.update(g.id for g in orthography.spell(entry).graphemes)
    return counts

def _capital_pairs(graphemes: list["Grapheme"]) -> dict[int, "Grapheme"]:
    # Each small letter's capital, by the small letter's ID, when both are in the Script.
    by_text = {g.text: g for g in graphemes if g.text is not None}
    pairs = {}
    for grapheme in graphemes:
        text = grapheme.text
        if text is None or grapheme.is_private_use or not text.islower():
            continue
        capital = by_text.get(text.upper())
        if capital is not None and capital is not grapheme and capital.id not in pairs.values():
            pairs[grapheme.id] = capital
    return pairs

def suggest_layout(layout: KeyboardLayout, orthography: "Orthography | None" = None, entries: Iterable["Entry"] = (),
                   keep: bool = True) -> KeyboardSuggestion:
    """Suggest keys for every Grapheme in a Keyboard Layout's Script. Nothing is changed: see apply_suggestion.

    :param orthography: Orthography | None: The Orthography to count Graphemes and read Phonemes from, which must write
        with the layout's Script. Without one, Graphemes go by their characters and names, in the Script's order.
    :param entries: Iterable[Entry]: The Lexicon to spell, to see which Graphemes are most common.
    :param keep: bool: Whether to work around the keys already mapped. Then keys that are mapped or dead stay as they are,
        and Graphemes that already have a key aren't given another one. Otherwise it's suggested as if the layout were empty.
    :raises ValueError: If the Orthography writes with another Script.
    """
    script = layout.script
    if orthography is not None and orthography.script is not script:
        raise ValueError(f"{orthography.name} writes with {orthography.script.name}, not {script.name}")
    graphemes = script.graphemes
    taken: set[tuple[str, Layer]] = set()
    if keep:
        taken |= {(m.key.name, m.layer) for m in layout.mappings()}
        taken |= {(d.key.name, d.layer) for d in layout.dead_keys()}
        already = {m.grapheme.id for m in layout.mappings()}
        graphemes = [g for g in graphemes if g.id not in already]
    counts = grapheme_counts(orthography, entries) if orthography is not None else Counter()
    position = {g.id: n for n, g in enumerate(script.graphemes)}
    pairs = _capital_pairs(graphemes)
    capitals = {g.id for g in pairs.values()}
    # Most common first, then in the Script's order, so ties always come out the same.
    queue = sorted((g for g in graphemes if g.id not in capitals), key=lambda g: (-counts[g.id], position[g.id]))
    placed: dict[tuple[str, Layer], "Grapheme"] = {}

    def free(spot: tuple[str, Layer]) -> bool:
        return spot not in taken and spot not in placed

    def fits(grapheme: "Grapheme", spot: tuple[str, Layer]) -> bool:
        # A small letter with a capital needs the spot above it too.
        if not free(spot):
            return False
        if grapheme.id in pairs:
            shifted = _SHIFTED.get(spot[1])
            return shifted is not None and free((spot[0], shifted))
        return True

    def place(grapheme: "Grapheme", spot: tuple[str, Layer]):
        placed[spot] = grapheme
        capital = pairs.get(grapheme.id)
        if capital is not None:
            placed[(spot[0], _SHIFTED[spot[1]])] = capital

    # First, Graphemes go on the keys they look or sound like. A Grapheme that's just what a US key types, like a,
    # gets its own key before anything that only looks like it, however common that is.
    leftover = []
    for grapheme in sorted(queue, key=lambda g: g.text is None or g.text.lower() not in _KEYS_BY_US):
        hints = grapheme_hints(grapheme, orthography)
        spot = next(((k.name, layer) for layer in _HINT_LAYERS for k in hints if fits(grapheme, (k.name, layer))), None)
        if spot is None:
            leftover.append(grapheme)
        else:
            place(grapheme, spot)
    leftover.sort(key=queue.index)
    # Then the rest fill the easiest keys left, most common first. A small letter whose capital can't stay with it goes on alone.
    unplaced = []
    for grapheme in leftover:
        spot = next((s for s in FILL_ORDER if fits(grapheme, s)), None)
        if spot is None and grapheme.id in pairs:
            pairs.pop(grapheme.id)
            spot = next((s for s in FILL_ORDER if free(s)), None)
        if spot is None:
            unplaced.append(grapheme)
        else:
            place(grapheme, spot)
    # Capitals whose small letter didn't get a pair of spots go wherever's left.
    for grapheme in graphemes:
        if grapheme.id in capitals and grapheme not in placed.values():
            spot = next((s for s in FILL_ORDER if free(s)), None)
            if spot is None:
                unplaced.append(grapheme)
            else:
                placed[spot] = grapheme
    order = {k.name: n for n, k in enumerate(KEYS)}
    mappings = tuple(KeyMapping(key(name), layer, g) for (name, layer), g in sorted(placed.items(), key=lambda item: (order[item[0][0]], item[0][1])))
    unplaced.sort(key=lambda g: position[g.id])
    return KeyboardSuggestion(mappings, tuple(unplaced))

def apply_suggestion(layout: KeyboardLayout, suggestion: KeyboardSuggestion, replace: bool = False):
    """Put a suggestion's keys on a Keyboard Layout.

    :param replace: bool: Whether to clear every key and dead key first, for a suggestion made with keep=False.
        Otherwise only free keys are filled, and a key that's been mapped or made dead since is left alone.
        The layout's name is kept either way.
    """
    if replace:
        layout.clear()
    for mapping in suggestion.mappings:
        if layout.grapheme_at(mapping.key, mapping.layer) is None and not layout.is_dead(mapping.key, mapping.layer):
            layout.map(mapping.key, mapping.layer, mapping.grapheme)

def fill_suggested(layout: KeyboardLayout, orthography: "Orthography | None" = None, entries: Iterable["Entry"] = (),
                   replace: bool = False) -> KeyboardSuggestion:
    """Suggest a layout and put it on, keeping the keys already mapped unless `replace` is set. See suggest_layout."""
    suggestion = suggest_layout(layout, orthography, entries, keep=not replace)
    apply_suggestion(layout, suggestion, replace)
    return suggestion

__all__ = ["CLOSEST_KEYS", "EASY_LETTER_KEYS", "FILL_ORDER", "LETTER_NAME_KEYS", "KeyboardSuggestion", "apply_suggestion", "closest_keys",
           "fill_suggested", "grapheme_counts", "grapheme_hints", "suggest_layout"]
