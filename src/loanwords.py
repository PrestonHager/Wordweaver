# loanwords.py
#
# Adapting a Loanword's Form to the borrower's sounds and Phonotactics.
# Phonemes the borrower doesn't have are swapped for the closest ones it does, by their IPA features,
# and then sounds are dropped or added until the Form passes the borrower's Phonotactics check.

from dataclasses import dataclass

from ipapy import UNICODE_TO_IPA
from ipapy.ipachar import IPAChar, IPAConsonant, IPAVowel

from lexicon import LENGTH_MARK, Form
from phonology import ipa_char
from phonotactics import CantSyllabify, Phonotactics, Violation, parse_notation

# What each repair costs. Adding a sound is cheaper than dropping one, since a borrower usually keeps as much of the word as it can,
# like Japanese adding vowels to English words. A vowel is cheaper to add than a consonant, and making a long sound short is cheapest.
ADD_VOWEL_COST = 1.0
ADD_CONSONANT_COST = 1.2
DROP_COST = 1.5
SHORTEN_COST = 0.5

# The sounds languages most often add to fit a word in, best first.
# A Class's own Phoneme Frequencies come before this, so a Language can pick its own.
EPENTHETIC_VOWELS = ("ə", "ɨ", "i", "ɯ", "u", "e", "a", "o")
EPENTHETIC_CONSONANTS = ("ʔ", "h", "j", "w", "t", "n", "k", "s")

# How far apart places of articulation, vowel heights, and backnesses are, roughly front to back and top to bottom.
_PLACES = {
    "bilabial": 0, "labio-velar": 0.5, "labio-palatal": 0.5, "labio-dental": 1, "linguolabial": 1.5, "dental": 2, "dento-nasal": 2,
    "alveolar": 3, "alveolo-nasal": 3, "labio-alveolar": 3, "palato-alveolar": 4, "alveolo-palatal": 4.5, "retroflex": 4.5,
    "retroflex-nasal": 4.5, "palatal": 5, "palato-nasal": 5, "palato-alveolo-velar": 5.5, "velar": 6, "uvular": 7,
    "uvulo-pharyngeal": 7.5, "pharyngeal": 8, "epiglottal": 8.5, "glottal": 9,
}
_HEIGHTS = {"close": 0, "near-close": 1, "close-mid": 2, "mid": 3, "open-mid": 4, "near-open": 5, "open": 6}
_BACKNESS = {"front": 0, "near-front": 0.5, "central": 1, "near-back": 1.5, "back": 2}

# How each sound came out of fitting a Form to the Syllable Structures, in order:
# ("keep", phoneme, long), ("add", phoneme), ("drop", phoneme), or ("shorten", phoneme).
_Ops = tuple[tuple, ...]

@dataclass(frozen=True)
class Adaptation:
    """A Loanword's Form adapted to the borrower, and how it got there.

    `steps` says what was done in plain words, like "/θ/ became /s/" or "added /ə/ after /s/", in order.
    `violations` is what the adapted Form still breaks in the borrower's Phonotactics.
    When it isn't empty the Form couldn't be repaired, and it's the best the repair got to, for the user to edit.
    """
    source: Form
    form: Form
    steps: tuple[str, ...] = ()
    violations: tuple[Violation, ...] = ()

    @property
    def ok(self) -> bool:
        """Whether the adapted Form passes the borrower's Phonotactics."""
        return not self.violations

def adapt(form: Form | str, phonotactics: Phonotactics) -> Adaptation:
    """Adapt a Form from another Language to fit a borrower's Phoneme Inventory and Phonotactics.

    First each Phoneme the borrower doesn't have becomes the closest one it does, by IPA features,
    so a consonant stays a consonant and a vowel stays a vowel. One with nothing close, like a vowel in a Language with no vowels, is dropped.
    Then, if the Form breaks the Syllable Structures, the fewest sounds are dropped or added to make it fit,
    and a long sound in a spot that can't be long is made short.
    Finally, sounds are dropped, added, or swapped one at a time while that clears Phonotactic Constraints the Form breaks.
    """
    inventory = phonotactics._inventory
    source = form if isinstance(form, Form) else Form.parse(form)
    phonemes, long = phonotactics._split_length(source.phonemes)
    steps: list[str] = []
    # First, swap the sounds the borrower doesn't have.
    units: list[tuple[str, bool]] = []
    for i, phoneme in enumerate(phonemes):
        is_long = i in long
        if phoneme in inventory:
            units.append((phoneme, is_long))
            continue
        close = closest_phonemes(phoneme, inventory.symbols)
        if close:
            steps.append(f"/{phoneme}/ became /{close[0]}/")
            units.append((close[0], is_long))
        else:
            steps.append(f"dropped /{phoneme}/, which has no close sound here")
    if _violations(phonotactics, units):
        # Then fit it to the Syllable Structures, if any of them can be used.
        fitted = _fit_structures(phonotactics, units)
        if fitted is not None:
            units, fit_steps = fitted
            steps.extend(fit_steps)
        # And then clear what Phonotactic Constraints we can.
        units = _clear_constraints(phonotactics, units, steps)
    return Adaptation(source, _form(units), tuple(steps), tuple(phonotactics.check(_form(units))))

def closest_phonemes(symbol: str, symbols: list[str]) -> list[str]:
    """The Phonemes in `symbols` that could stand in for `symbol`, closest first by their IPA features.

    Only consonants stand in for consonants and vowels for vowels. Ties keep the order of `symbols`.
    A symbol ipapy can't read gives an empty list, and so does one already in `symbols`, since it needs no stand-in.
    """
    target = _ipa(symbol)
    if target is None or symbol in symbols:
        return []
    scored = []
    for i, candidate in enumerate(symbols):
        distance = _distance(target, _ipa(candidate))
        if distance is not None:
            scored.append((distance, i, candidate))
    return [candidate for _, _, candidate in sorted(scored)]

def _ipa(symbol: str) -> IPAChar | None:
    # A Phoneme as ipapy sees it, like tʰ with its aspiration. Any other symbol with extra marks is read as its first consonant or vowel.
    char = ipa_char(symbol)
    if char is not None:
        return char
    chars = (UNICODE_TO_IPA.get(c) for c in symbol)
    return next((c for c in chars if isinstance(c, (IPAConsonant, IPAVowel))), None)

# Glides that can stand in for the vowel they're made like, as /j/ for /i/ in a borrower without /j/.
_GLIDE_VOWELS = {"j": "i", "w": "u", "ɥ": "y", "ɰ": "ɯ"}

def _distance(a: IPAChar, b: IPAChar | None) -> float | None:
    # How different two sounds are, or None when they're too different to swap, like a vowel and most consonants.
    glide = _GLIDE_VOWELS.get(str(a.unicode_repr))
    if glide is not None and isinstance(b, IPAVowel):
        # A glide is a little further from its vowel than from a glide like it, so it only turns into a vowel when the borrower has none.
        vowel_distance = _distance(UNICODE_TO_IPA[glide], b)
        return None if vowel_distance is None else 1.0 + vowel_distance
    if isinstance(a, IPAConsonant) and isinstance(b, IPAConsonant):
        return (abs(_PLACES.get(str(a.place), 5) - _PLACES.get(str(b.place), 5)) * 0.5
                + _manner_distance(str(a.manner), str(b.manner))
                + (0.75 if a.voicing != b.voicing else 0))
    if isinstance(a, IPAVowel) and isinstance(b, IPAVowel):
        return (abs(_HEIGHTS.get(str(a.height), 3) - _HEIGHTS.get(str(b.height), 3)) * 0.5
                + abs(_BACKNESS.get(str(a.backness), 1) - _BACKNESS.get(str(b.backness), 1)) * 0.75
                + (0.75 if a.roundness != b.roundness else 0))
    return None

def _manner_distance(a: str, b: str) -> float:
    # Manners are compared by how open the sound is, and then whether it's nasal, lateral, or sibilant.
    def openness(manner: str) -> float:
        if "plosive" in manner or "ejective" == manner or "implosive" in manner or "click" in manner:
            return 0
        if "affricate" in manner:
            return 1
        if "fricative" in manner:
            return 2
        if "flap" in manner or "trill" in manner:
            return 3
        if "approximant" in manner:
            return 4
        return 0  # Nasals are stops too, just through the nose.
    distance = abs(openness(a) - openness(b))
    for feature, cost in (("nasal", 2.0), ("lateral", 1.0), ("ejective", 0.5), ("implosive", 0.5), ("click", 2.0)):
        if (feature in a) != (feature in b):
            distance += cost
    if ("sibilant" in a and "non-sibilant" not in a) != ("sibilant" in b and "non-sibilant" not in b):
        distance += 0.5
    return distance

def _form(units: list[tuple[str, bool]]) -> Form:
    return Form(symbol for phoneme, is_long in units for symbol in ((phoneme, LENGTH_MARK) if is_long else (phoneme,)))

def _violations(phonotactics: Phonotactics, units: list[tuple[str, bool]]) -> list[Violation]:
    return phonotactics.check(_form(units))

def _epenthetic(symbols: list[str], phonotactics: Phonotactics, vowel: bool) -> str | None:
    # The sound to add to fill a spot: the most common one that can go there, then the one languages usually add.
    if not symbols:
        return None
    weights = phonotactics._inventory.weights()
    preference = EPENTHETIC_VOWELS if vowel else EPENTHETIC_CONSONANTS
    def rank(item: tuple[int, str]) -> tuple:
        i, symbol = item
        return (-weights.get(symbol, 1.0), preference.index(symbol) if symbol in preference else len(preference), i)
    return min(enumerate(symbols), key=rank)[1]

def _fit_structures(phonotactics: Phonotactics, units: list[tuple[str, bool]]) -> tuple[list[tuple[str, bool]], list[str]] | None:
    # Find the cheapest way to drop and add sounds so the Form splits into syllables that fit the Syllable Structures.
    # Return the new Form and what was done, or None if no structure can be used.
    usable = []
    for structure in phonotactics.syllable_structures:
        positions = structure.positions
        if phonotactics._problem(parse_notation(structure.notation), positions) is not None:
            continue
        slots = []
        for position in positions:
            assert position.phoneme_class is not None
            symbols = position.phoneme_class.symbols
            slots.append((set(symbols), _epenthetic(symbols, phonotactics, position.phoneme_class.holds_vowels),
                          position.optional, position.allows_length and phonotactics.uses_length, position.phoneme_class.holds_vowels))
        usable.append(slots)
    if not usable:
        return None
    count = len(units)
    best: list[tuple[float, _Ops] | None] = [None] * (count + 1)
    best[0] = (0.0, ())
    for start in range(count + 1):
        reached = best[start]
        if reached is None:
            continue
        start_cost, start_ops = reached
        for slots in usable:
            for end, (cost, ops) in _fit_syllable(slots, units, start).items():
                total = start_cost + cost
                current = best[end]
                if current is None or total < current[0] - 1e-9:
                    best[end] = (total, start_ops + ops)
    result = best[count]
    if result is None:
        return None
    # Write out what was done, saying where each added sound went.
    fitted: list[tuple[str, bool]] = []
    steps: list[str] = []
    for op in result[1]:
        kind, phoneme = op[0], op[1]
        if kind == "keep":
            fitted.append((phoneme, op[2]))
        elif kind == "shorten":
            steps.append(f"made /{phoneme}{LENGTH_MARK}/ short")
            fitted.append((phoneme, False))
        elif kind == "add":
            where = f"after /{fitted[-1][0]}/" if fitted else "at the start"
            steps.append(f"added /{phoneme}/ {where}")
            fitted.append((phoneme, False))
        else:
            steps.append(f"dropped /{phoneme}/")
    return fitted, steps

def _fit_syllable(slots: list, units: list[tuple[str, bool]], start: int) -> dict[int, tuple[float, tuple]]:
    # Fill one syllable's positions from units[start:], dropping and adding sounds as needed.
    # Return the cheapest way to end the syllable at each place in the Form.
    count = len(units)
    # table[p][k] is the cheapest way to fill the first p positions using units[start:k].
    table: list[list[tuple[float, tuple] | None]] = [[None] * (count + 1) for _ in range(len(slots) + 1)]
    table[0][start] = (0.0, ())

    def offer(p: int, k: int, cost: float, ops: tuple):
        current = table[p][k]
        if current is None or cost < current[0] - 1e-9:
            table[p][k] = (cost, ops)

    for p in range(len(slots) + 1):
        for k in range(start, count + 1):
            here = table[p][k]
            if here is None:
                continue
            cost, ops = here
            # Drop the next sound, wherever we are in the syllable.
            if k < count:
                offer(p, k + 1, cost + DROP_COST, ops + (("drop", units[k][0]),))
            if p == len(slots):
                continue
            symbols, epenthetic, optional, allows_length, holds_vowels = slots[p]
            if optional:
                offer(p + 1, k, cost, ops)
            if k < count and units[k][0] in symbols:
                phoneme, is_long = units[k]
                if is_long and not allows_length:
                    offer(p + 1, k + 1, cost + SHORTEN_COST, ops + (("shorten", phoneme),))
                else:
                    offer(p + 1, k + 1, cost, ops + (("keep", phoneme, is_long),))
            if epenthetic is not None:
                offer(p + 1, k, cost + (ADD_VOWEL_COST if holds_vowels else ADD_CONSONANT_COST), ops + (("add", epenthetic),))
    # The Nucleus can't be optional, so every syllable has a sound in it, even one made only of added sounds.
    return {k: entry for k, entry in enumerate(table[len(slots)]) if entry is not None}

def _clear_constraints(phonotactics: Phonotactics, units: list[tuple[str, bool]], steps: list[str]) -> list[tuple[str, bool]]:
    # Make one small change at a time while it leaves the Form breaking less, until nothing helps.
    symbols = phonotactics._inventory.symbols
    vowels = [s for s in symbols if isinstance(_ipa(s), IPAVowel)]
    consonants = [s for s in symbols if isinstance(_ipa(s), IPAConsonant)]
    additions = [(s, cost) for s, cost in ((_epenthetic(vowels, phonotactics, True), ADD_VOWEL_COST),
                                          (_epenthetic(consonants, phonotactics, False), ADD_CONSONANT_COST)) if s is not None]
    score = _score(_violations(phonotactics, units))
    for _ in range(len(units) + 4):
        if score == 0:
            break
        candidates: list[tuple[float, list[tuple[str, bool]], str]] = []
        for i, (phoneme, is_long) in enumerate(units):
            # An empty Form always passes, but it's no word at all, so the last sound is never dropped.
            if len(units) > 1:
                candidates.append((DROP_COST, units[:i] + units[i + 1:], f"dropped /{phoneme}/"))
            # Swapping a sound for a close one, like /ŋ/ for /n/, is often the gentlest fix.
            for rank, other in enumerate(closest_phonemes(phoneme, [s for s in symbols if s != phoneme])[:3]):
                candidates.append((1.0 + rank * 0.1, units[:i] + [(other, is_long)] + units[i + 1:], f"/{phoneme}/ became /{other}/"))
        for i in range(len(units) + 1):
            for symbol, cost in additions:
                where = f"after /{units[i - 1][0]}/" if i else "at the start"
                candidates.append((cost, units[:i] + [(symbol, False)] + units[i:], f"added /{symbol}/ {where}"))
        best = None
        for cost, candidate, step in candidates:
            candidate_score = _score(_violations(phonotactics, candidate))
            if candidate_score < score and (best is None or (candidate_score, cost) < (best[0], best[1])):
                best = (candidate_score, cost, candidate, step)
        if best is None:
            break
        score, _, units, step = best
        steps.append(step)
    return units

def _score(violations: list[Violation]) -> int:
    # How badly a Form breaks the Phonotactics. Not splitting into syllables at all is much worse than breaking one Constraint.
    return sum(10 if isinstance(v, CantSyllabify) else 1 for v in violations)

__all__ = ["ADD_CONSONANT_COST", "ADD_VOWEL_COST", "Adaptation", "DROP_COST", "EPENTHETIC_CONSONANTS", "EPENTHETIC_VOWELS", "SHORTEN_COST",
           "adapt", "closest_phonemes"]
