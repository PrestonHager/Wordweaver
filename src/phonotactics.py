# phonotactics.py

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from enum import Enum, IntEnum
import math
import random

from ipa3.ipachar import IPAConsonant

from lexicon import LENGTH_MARK, Form
from phoneme_classes import PhonemeClass, PhonemeClasses
from phonology import Phoneme, PhonemeInventory, is_non_syllabic
from suprasegmentals import Suprasegmentals

# The IPA primary stress mark, written before the stressed syllable.
STRESS_MARK = "ˈ"

# How often the Word Generator makes a Phoneme long, in a position that allows Length.
LENGTH_CHANCE = 0.25

# How many steps the Word Generator searches for one Form before it draws new Syllable Structures and starts over.
# A step is a Phoneme it tries. Starting over usually helps more than looking for longer,
# so the limit only doubles after it runs out this many times.
FIRST_SEARCH_STEPS = 500
SEARCHES_PER_LIMIT = 8
# How many steps it takes without finding a new Form before it gives up.
MAX_SEARCH_STEPS = 50_000
# Checking a finished Form is much slower than trying a Phoneme, so it counts as this many steps.
CHECK_STEPS = 20

# IPA tone letters, and the combining diacritics that mark tone on a vowel.
TONE_LETTERS = frozenset("˥˦˧˨˩꜒꜓꜔꜕꜖ꜛꜜ")
TONE_DIACRITICS = frozenset("\u0300\u0301\u0302\u0304\u030b\u030c\u030f\u1dc4\u1dc5\u1dc6\u1dc7\u1dc8\u1dc9")

# Superscript forms for writing tone names that aren't IPA, like high or 55.
# There's no superscript q, so it's left as it is.
_SUPERSCRIPTS = dict(zip("0123456789abcdefghijklmnoprstuvwxyz+-",
                         "⁰¹²³⁴⁵⁶⁷⁸⁹ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ⁺⁻"))

def tone_mark(tone: str) -> str:
    """Get the mark that shows a tone after a syllable.

    Tone letters like ˥ or ˧˥ and tone diacritics are used as they are.
    Tone numbers like 55 are written in superscript, like ⁵⁵, and any other name is a superscript tag, like ⁽ʰⁱᵍʰ⁾.
    """
    if all(c in TONE_LETTERS or c in TONE_DIACRITICS for c in tone):
        return tone
    raised = "".join(_SUPERSCRIPTS.get(c, c) for c in tone.lower())
    return raised if tone.isdigit() else f"⁽{raised}⁾"

def _is_diacritic(tone: str | None) -> bool:
    return bool(tone) and all(c in TONE_DIACRITICS for c in tone)

class SyllablePart(Enum):
    """The three parts of a syllable."""
    ONSET = "Onset"
    NUCLEUS = "Nucleus"
    CODA = "Coda"

    def __str__(self) -> str:
        return self.value

class SyllablePosition(IntEnum):
    """Where a syllable occurs in a Form."""
    ANY = 0
    FIRST = 1
    MIDDLE = 2
    LAST = 3
    ONLY = 4
    NON_FIRST = 5
    # A Form's only syllable is its last one, so it doesn't count here.
    NON_LAST = 6

    def includes(self, index: int, count: int) -> bool:
        """Check whether the syllable at `index` is at this position, in a Form with `count` syllables."""
        return {
            SyllablePosition.ANY: True,
            SyllablePosition.FIRST: index == 0,
            SyllablePosition.MIDDLE: 0 < index < count - 1,
            SyllablePosition.LAST: index == count - 1,
            SyllablePosition.ONLY: count == 1,
            SyllablePosition.NON_FIRST: index > 0,
            SyllablePosition.NON_LAST: index < count - 1,
        }[self]

class StressRule(IntEnum):
    """Which syllable of a Form gets Stress. The values match the StressRule enum in the .proto."""
    INITIAL = 0
    FINAL = 1
    PENULTIMATE = 2
    ANTEPENULTIMATE = 3
    FREE = 4

    def place(self, count: int, rng: random.Random | None = None) -> int | None:
        """Get the index of the stressed syllable in a Form with `count` syllables.

        When a Form is too short for the rule, the syllable nearest to where the rule points gets it.
        Free stress picks one with `rng`, so it gives None without one, and so does a Form with no syllables.
        """
        if count < 1:
            return None
        if self is StressRule.FREE:
            return rng.randrange(count) if rng is not None else None
        index = {
            StressRule.INITIAL: 0,
            StressRule.FINAL: count - 1,
            StressRule.PENULTIMATE: count - 2,
            StressRule.ANTEPENULTIMATE: count - 3,
        }[self]
        return max(0, min(index, count - 1))

class ConstraintMode(IntEnum):
    """Whether a Phonotactic Constraint bans or allows its sequence, makes two spots share a feature, or limits its sequence to a list."""
    BAN = 0
    ALLOW = 1
    MATCH = 2
    LIMIT = 3

class IPAFeature(IntEnum):
    """What two Phonemes can be made to share: an IPA feature, like place of articulation, or the whole Phoneme."""
    PLACE = 0
    # They have to be the same Phoneme, like the /tt/ in /tatt/.
    PHONEME = 1

    def __str__(self) -> str:
        return {IPAFeature.PLACE: "place", IPAFeature.PHONEME: "whole Phoneme"}[self]

    def of(self, phoneme: Phoneme | None) -> str | None:
        """Get this feature's value for a Phoneme, or None if it doesn't have one, like a vowel's place.

        Places are compared exactly as IPA names them, so dental and alveolar are different places.
        """
        if phoneme is None:
            return None
        if self is IPAFeature.PHONEME:
            return phoneme.symbol
        ipa = phoneme.ipa
        if self is IPAFeature.PLACE:
            return ipa.place if isinstance(ipa, IPAConsonant) else None
        return None

class ConstraintAtom:
    """One Phoneme or Phoneme Class in a Phonotactic Constraint."""

    def __init__(self, value: str, is_class: bool):
        self.value = value
        self.is_class = is_class

    def matches(self, symbol: str, phonotactics: "Phonotactics") -> bool:
        if self.is_class:
            phoneme_class = phonotactics._classes.with_label(self.value) or phonotactics._classes.get(self.value)
            return phoneme_class is not None and symbol in phoneme_class
        return symbol == self.value

    def symbols(self, phonotactics: "Phonotactics") -> frozenset[str]:
        """Every Phoneme this stands for."""
        if self.is_class:
            phoneme_class = phonotactics._classes.with_label(self.value) or phonotactics._classes.get(self.value)
            return frozenset(phoneme_class.symbols) if phoneme_class is not None else frozenset()
        return frozenset((self.value,))

    def __str__(self) -> str:
        return self.value

# What can go in a syllable: the Phonemes that fit each of its positions, and which part each position is in.
Shape = tuple[tuple[frozenset[str], ...], tuple[SyllablePart | None, ...]]

class PhonotacticConstraint:
    """A rule banning a sequence in a part and/or position of a Form.

    A match constraint (mode MATCH) says the Phoneme at one spot must share an IPA feature with the Phoneme at a later spot,
    like a Coda Nasal matching the place of the next Onset.
    The first spot is the one atom in `part`, and the second is `target` (None for any Phoneme) in `target_part`.
    With `across_boundaries` the second spot is in the next syllable, and without it, it's later in the same syllable.
    The second spot's Phoneme is the first one there that fits. A Form with no such pair passes.

    A limit constraint (mode LIMIT) says that wherever `atoms` show up in a row, they have to be one of the sequences in `allowed`,
    like a vowel and a glide only as /ai̯/, /ei̯/, or /oi̯/. A Form without the sequence passes.

    A switched-off constraint stays in the list, but the check and the Word Generator ignore it.
    """

    def __init__(self, id: int, phonotactics: "Phonotactics", atoms: tuple[ConstraintAtom, ...],
                 part: SyllablePart | None, position: SyllablePosition, across_boundaries: bool,
                 mode: ConstraintMode, enabled: bool = True, target: ConstraintAtom | None = None,
                 target_part: SyllablePart | None = None, feature: IPAFeature = IPAFeature.PLACE,
                 allowed: Iterable[tuple[ConstraintAtom, ...]] = ()):
        self._id = id
        self._phonotactics = phonotactics
        self.atoms = atoms
        self.part = part
        self.position = position
        self.across_boundaries = across_boundaries
        self.mode = mode
        self.enabled = enabled
        self.target = target
        self.target_part = target_part
        self.feature = feature
        self.allowed = tuple(tuple(sequence) for sequence in allowed)

    @property
    def id(self) -> int:
        return self._id

    def __str__(self) -> str:
        sequence = " ".join(str(atom) for atom in self.atoms)
        location = str(self.part) if self.part is not None else "anywhere"
        positions = {
            SyllablePosition.ANY: "any syllable",
            SyllablePosition.FIRST: "the first syllable",
            SyllablePosition.MIDDLE: "a middle syllable",
            SyllablePosition.LAST: "the last syllable",
            SyllablePosition.ONLY: "the only syllable",
            SyllablePosition.NON_FIRST: "a non-first syllable",
            SyllablePosition.NON_LAST: "any syllable except the last",
        }
        if self.mode is ConstraintMode.MATCH:
            return self._describe_match(positions[self.position])
        if self.mode is ConstraintMode.LIMIT:
            allowed = ", ".join(" ".join(str(atom) for atom in choice) for choice in self.allowed)
            return f"only allow {sequence} as {allowed} in {location.lower()} of {positions[self.position]}"
        action = "only allow" if self.mode is ConstraintMode.ALLOW else "ban"
        return f"{action} {sequence} in {location.lower()} of {positions[self.position]}"

    def _describe_match(self, position: str) -> str:
        # Write it plainly, like "Coda Nasal matches place of next Onset", with Class names instead of labels.
        first = self._name(self.atoms[0]) if self.part is None else f"{self.part} {self._name(self.atoms[0])}"
        if self.across_boundaries:
            where = f"next {self.target_part or 'syllable'}"
        else:
            where = f"{self.target_part} of the same syllable" if self.target_part is not None else "the rest of the syllable"
        second = where if self.target is None else f"{self._name(self.target)} in {where}"
        if self.feature is IPAFeature.PHONEME:
            text = f"{first} is the same Phoneme as {second}"
        else:
            text = f"{first} matches {self.feature} of {second}"
        if self.position is not SyllablePosition.ANY:
            text += f", in {position}"
        return text

    def _name(self, atom: ConstraintAtom) -> str:
        if atom.is_class:
            classes = self._phonotactics._classes
            phoneme_class = classes.with_label(atom.value) or classes.get(atom.value)
            if phoneme_class is not None:
                return phoneme_class.name
        return str(atom)

    def matches(self, syllables: list["Syllable"]) -> bool:
        return self.where(syllables) is not None

    def where(self, syllables: list["Syllable"], count: int | None = None) -> int | None:
        """Find the index of the first syllable that breaks this constraint, or None if it isn't broken.

        For a sequence that crosses syllable boundaries, it's the syllable the sequence starts in.
        `count` is how many syllables the whole Form will have, when `syllables` are only its start.
        """
        if not syllables or not self.atoms:
            return None
        if count is None:
            count = len(syllables)
        if self.mode is ConstraintMode.MATCH:
            return self._where_match(syllables, [i for i in range(len(syllables)) if self.position.includes(i, count)])
        for index, sequence, owners in self._sequences([(s.phonemes, s.parts) for s in syllables], count):
            if self.mode is ConstraintMode.ALLOW:
                if len(sequence) != len(self.atoms) or not self._fits(self.atoms, sequence):
                    return index
                continue
            for start in self._starts(sequence, owners, count):
                found = sequence[start:start + len(self.atoms)]
                if self._fits(self.atoms, found) and not (
                        self.mode is ConstraintMode.LIMIT and any(self._fits(choice, found) for choice in self.allowed)):
                    return owners[start]
        return None

    def unfillable(self, shapes: "list[Shape]", count: int) -> "dict[tuple[int, int], frozenset[str]]":
        """Find Phonemes that would break this constraint in a position, whichever Phonemes go in the positions before it.

        It gives a set for each position it finds, by the index of its syllable and its index there.
        The Word Generator uses it to skip shapes that could never be filled, since one with a position that nothing can go in is no use.
        It only finds the simple cases, so an empty answer doesn't mean the shapes can be filled.
        """
        if self.mode is ConstraintMode.MATCH:
            return {}
        atoms = [atom.symbols(self._phonotactics) for atom in self.atoms]
        allowed = [[atom.symbols(self._phonotactics) for atom in choice] for choice in self.allowed]
        found: dict[tuple[int, int], frozenset[str]] = {}
        # Keep where each position is next to its Phonemes, since a part leaves some positions out.
        placed = [(tuple(((i, j), symbols) for j, symbols in enumerate(positions)), parts) for i, (positions, parts) in enumerate(shapes)]
        for _index, sequence, owners in self._sequences(placed, count):
            if self.mode is ConstraintMode.ALLOW:
                fits = len(sequence) == len(atoms)
                for i, (place, symbols) in enumerate(sequence):
                    found[place] = found.get(place, frozenset()) | (symbols - atoms[i] if fits else symbols)
                continue
            for start in self._starts(sequence, owners, count):
                *before, (place, symbols) = sequence[start:start + len(atoms)]
                if not all(here <= atom for atom, (_, here) in zip(atoms, before)):
                    continue
                banned = symbols & atoms[-1]
                for choice in allowed:
                    if not any(atom.isdisjoint(here) for atom, (_, here) in zip(choice, before)):
                        banned -= choice[-1]
                found[place] = found.get(place, frozenset()) | banned
        return found

    def _sequences(self, syllables: list[tuple[tuple, tuple]], count: int) -> Iterator[tuple[int, tuple, list[int]]]:
        # Get each run of sounds to look at, with the syllable it starts in and the one each sound is in.
        # `syllables` are (sounds, parts) pairs. An allow constraint is about one syllable at a time, even with nothing in it.
        if self.mode is not ConstraintMode.ALLOW and self.part is None and self.across_boundaries:
            # Run the syllables together, but remember which one each Phoneme came from.
            yield (0, tuple(sound for sounds, _ in syllables for sound in sounds),
                   [index for index, (sounds, _) in enumerate(syllables) for _ in sounds])
            return
        for index, (sounds, parts) in enumerate(syllables):
            if self.position.includes(index, count):
                sequence = tuple(sound for sound, part in zip(sounds, parts) if self.part is None or part is self.part)
                yield index, sequence, [index] * len(sequence)

    def _starts(self, sequence: tuple, owners: list[int], count: int) -> Iterator[int]:
        # Where the atoms could start in a sequence. Only the syllable they start in has to be at this constraint's position.
        for start in range(len(sequence) - len(self.atoms) + 1):
            if self.position.includes(owners[start], count):
                yield start

    def _fits(self, atoms: tuple[ConstraintAtom, ...], sequence: tuple[str, ...]) -> bool:
        return all(atom.matches(symbol, self._phonotactics) for atom, symbol in zip(atoms, sequence))

    def _where_match(self, syllables: list["Syllable"], selected: list[int]) -> int | None:
        # Look at each Phoneme in the first spot, then find its partner and see if they share the feature.
        inventory = self._phonotactics._inventory
        for index in selected:
            syllable = syllables[index]
            for at, (symbol, part) in enumerate(zip(syllable.phonemes, syllable.parts)):
                if self.part is not None and part is not self.part or not self.atoms[0].matches(symbol, self._phonotactics):
                    continue
                partner = self._partner(syllables, index, at)
                if partner is None:
                    continue
                # A Phoneme with no value for the feature, like a vowel's place, never matches.
                value = self.feature.of(inventory.get(symbol))
                if value is None or value != self.feature.of(inventory.get(partner)):
                    return index
        return None

    def _partner(self, syllables: list["Syllable"], index: int, at: int) -> str | None:
        # The partner is the first Phoneme that fits the second spot, in the next syllable or later in this one.
        if self.across_boundaries:
            if index + 1 >= len(syllables):
                return None
            candidates = zip(syllables[index + 1].phonemes, syllables[index + 1].parts)
        else:
            candidates = zip(syllables[index].phonemes[at + 1:], syllables[index].parts[at + 1:])
        for symbol, part in candidates:
            if (self.target_part is None or part is self.target_part) and (
                    self.target is None or self.target.matches(symbol, self._phonotactics)):
                return symbol
        return None

def parse_notation(notation: str) -> list[tuple[str, bool]]:
    """Read a Syllable Structure like "(C)V(C)" into its positions, as (label, optional) pairs.

    Each position is a Phoneme Class label, a capital letter that can be followed by small letters or digits.
    Parentheses around one label make that position optional. Spaces are ignored.

    :raises ValueError: If the notation is empty or isn't written right.
    """
    text = "".join(notation.split())
    if not text:
        raise ValueError("A Syllable Structure needs at least one position, like V")
    positions = []
    i = 0
    while i < len(text):
        optional = text[i] == "("
        if optional:
            i += 1
        # First, read one label: a capital letter, then any small letters or digits.
        if i >= len(text) or not (text[i].isalpha() and text[i].isupper()):
            found = text[i] if i < len(text) else "the end"
            raise ValueError(f"Expected a Phoneme Class label like C or V, but found {found!r} in {notation.strip()!r}")
        end = i + 1
        while end < len(text) and ((text[end].isalpha() and text[end].islower()) or text[end].isdigit()):
            end += 1
        label = text[i:end]
        i = end
        # Then the closing parenthesis, if it's optional.
        if optional:
            if i < len(text) and text[i].isalpha() and text[i].isupper():
                raise ValueError(f"Put each optional position in its own parentheses, like (C)(C), in {notation.strip()!r}")
            if i >= len(text) or text[i] != ")":
                raise ValueError(f"A parenthesis isn't closed in {notation.strip()!r}")
            i += 1
        positions.append((label, optional))
    return positions

def write_notation(positions: list[tuple[str, bool]]) -> str:
    """Write positions back as notation, like "(C)V(C)"."""
    return "".join(f"({label})" if optional else label for label, optional in positions)

@dataclass(frozen=True)
class Position:
    """One position in a Syllable Structure, which holds one Phoneme from its Phoneme Class.

    `phoneme_class` is None when no Class has the label anymore, and `part` is None when the structure has no Nucleus.
    `allows_length` says whether it can hold a long Phoneme.
    """
    label: str
    optional: bool
    phoneme_class: PhonemeClass | None
    part: SyllablePart | None
    allows_length: bool = False

class SyllableStructure:
    """The allowed shape of a syllable, written like (C)V(C).

    It's stored as its notation, so the labels are looked up again each time it's used.
    It also keeps which positions can hold a long Phoneme, by their index in the notation,
    and an optional frequency, for how often the Word Generator picks it.
    """

    def __init__(self, id: int, phonotactics: "Phonotactics", notation: str, long_positions: Iterable[int] = (),
                 frequency: float | None = None):
        self._id = id
        self._phonotactics = phonotactics
        self._notation = notation
        self._long_positions = frozenset(long_positions)
        self._frequency: float | None = None
        self.frequency = frequency

    @property
    def id(self) -> int:
        return self._id

    @property
    def notation(self) -> str:
        return self._notation

    @notation.setter
    def notation(self, notation: str):
        """Change the structure.

        :raises ValueError: If the notation isn't written right, names a label no Class has, or has no Nucleus.
        """
        old = parse_notation(self._notation)
        self._notation = self._phonotactics._check_notation(notation, self)
        # Keep Length on the positions that are still there with the same label, and drop the rest.
        new = parse_notation(self._notation)
        self._long_positions = frozenset(i for i in self._long_positions
                                         if i < len(new) and i < len(old) and new[i][0] == old[i][0])

    @property
    def long_positions(self) -> frozenset[int]:
        """The indexes of the positions that can hold a long Phoneme, when the Language uses Length."""
        return self._long_positions

    @long_positions.setter
    def long_positions(self, indexes: Iterable[int]):
        """
        :raises ValueError: If an index isn't one of the structure's positions.
        """
        indexes = frozenset(indexes)
        count = len(parse_notation(self._notation))
        if any(i < 0 or i >= count for i in indexes):
            raise ValueError(f"{self._notation} only has {count} positions")
        self._long_positions = indexes

    @property
    def frequency(self) -> float | None:
        """How common the structure is in generated Forms, as a weight, or None if it hasn't been set, which counts as 1.

        Checking a Form ignores it, so a rare structure is still allowed.
        """
        return self._frequency

    @frequency.setter
    def frequency(self, frequency: float | None):
        """
        :raises ValueError: If it isn't a positive number.
        """
        if frequency is not None:
            frequency = float(frequency)
            if not 0 < frequency < float("inf"):
                raise ValueError(f"A Syllable Structure's frequency has to be a positive number, not {frequency:g}")
        self._frequency = frequency

    def allows_length(self, index: int) -> bool:
        return index in self._long_positions

    @property
    def positions(self) -> list[Position]:
        """The positions in order, each with its Phoneme Class and which part of the syllable it's in."""
        parsed = parse_notation(self._notation)
        classes = [self._phonotactics._classes.with_label(position[0]) for position in parsed]
        # The Nucleus is the first run of positions for vowel Classes, everything before it is the Onset, and everything after is the Coda.
        def is_vowel_class(phoneme_class: PhonemeClass | None) -> bool:
            return phoneme_class is not None and phoneme_class.holds_vowels
        start = next((i for i, c in enumerate(classes) if is_vowel_class(c)), None)
        parts: list[SyllablePart | None]
        if start is None:
            parts = [None] * len(classes)
        else:
            end = start
            while end < len(classes) and is_vowel_class(classes[end]):
                end += 1
            parts = [*[SyllablePart.ONSET] * start, *[SyllablePart.NUCLEUS] * (end - start), *[SyllablePart.CODA] * (len(classes) - end)]
        return [Position(label, optional, c, part, i in self._long_positions)
                for i, ((label, optional), c, part) in enumerate(zip(parsed, classes, parts))]

    def part(self, part: SyllablePart) -> list[Position]:
        """Get the positions in the Onset, Nucleus, or Coda."""
        return [p for p in self.positions if p.part is part]

    @property
    def problem(self) -> str | None:
        """Why the structure can't be used right now, or None if it can.

        This happens when a Class it names is removed or relabelled, or its Nucleus Class stops holding vowels.
        Structures with a problem are skipped when splitting Forms into syllables.
        """
        return self._phonotactics._problem(parse_notation(self._notation), self.positions)

    def __str__(self) -> str:
        return self._notation

    def __repr__(self) -> str:
        return f"<SyllableStructure {self.id} {self._notation}>"

@dataclass(frozen=True)
class Syllable:
    """One syllable of a Form, and how it fits its Syllable Structure.

    `positions` says which position of the structure each Phoneme fills, and `parts` which part of the syllable it's in.
    The Suprasegmentals the syllable carries come after that. Stress and Tone are unset on a syllable from `syllabify`,
    and `Phonotactics.apply_suprasegmentals` fills them in from the Language's rules.
    Length is part of the Form, so `long` holds the indexes of the long Phonemes. They're kept without the ː in `phonemes`.
    """
    phonemes: tuple[str, ...]
    structure: SyllableStructure
    positions: tuple[int, ...]
    parts: tuple[SyllablePart, ...]
    stressed: bool = False
    tone: str | None = None
    long: tuple[int, ...] = ()

    @property
    def symbols(self) -> tuple[str, ...]:
        """The syllable as it goes in a Form, with a ː after each long Phoneme."""
        return tuple(s for i, p in enumerate(self.phonemes) for s in ((p, LENGTH_MARK) if i in self.long else (p,)))

    def _in(self, part: SyllablePart) -> tuple[str, ...]:
        return tuple(p for p, q in zip(self.phonemes, self.parts) if q is part)

    @property
    def onset(self) -> tuple[str, ...]:
        return self._in(SyllablePart.ONSET)

    @property
    def nucleus(self) -> tuple[str, ...]:
        return self._in(SyllablePart.NUCLEUS)

    @property
    def coda(self) -> tuple[str, ...]:
        return self._in(SyllablePart.CODA)

    def __str__(self) -> str:
        # First, write each Phoneme, with a ː when it's long.
        pieces = [p + (LENGTH_MARK if i in self.long else "") for i, p in enumerate(self.phonemes)]
        stress = STRESS_MARK if self.stressed else ""
        # A tone diacritic goes on the last vowel of the Nucleus, before any ː, since after the syllable it would sit on the Coda.
        if _is_diacritic(self.tone) and pieces:
            nucleus = [i for i, part in enumerate(self.parts) if part is SyllablePart.NUCLEUS]
            i = nucleus[-1] if nucleus else len(pieces) - 1
            pieces[i] = self.phonemes[i] + str(self.tone) + (LENGTH_MARK if i in self.long else "")
            return stress + "".join(pieces)
        # Otherwise the tone goes after the syllable.
        return stress + "".join(pieces) + (tone_mark(self.tone) if self.tone else "")

def write_syllables(syllables: list[Syllable]) -> str:
    """Write syllables with breaks between them, like ta.sta, or taˈsta when the second one is stressed.

    The stress mark already shows where a syllable starts, so there's no break before it.
    """
    return "".join(("" if i == 0 or s.stressed else ".") + str(s) for i, s in enumerate(syllables))

@dataclass(frozen=True)
class Violation:
    """Something a Form breaks in the Phonotactics.

    `syllable` is the index of the syllable it happened in, or None when it's about the whole Form.
    Each kind of rule has its own subclass, so you can tell them apart with isinstance.
    """
    message: str
    syllable: int | None = None

@dataclass(frozen=True)
class CantSyllabify(Violation):
    """The Form can't be split into syllables that fit any of the Syllable Structures."""

@dataclass(frozen=True)
class LengthNotAllowed(Violation):
    """The Form has a long Phoneme in a position that doesn't allow Length, or the Language doesn't use Length at all."""

@dataclass(frozen=True)
class ConstraintViolation(Violation):
    """The Form breaks a Phonotactic Constraint, in the syllable at index `syllable`."""
    constraint: PhonotacticConstraint | None = None

class Phonotactics:
    """A Language's rules for how its Phonemes combine: its Syllable Structures, Phonotactic Constraints, and stress rule.

    You can edit the rules, split a Form into syllables, and check a Form to get back what it breaks.
    `suprasegmentals` are the Language's settings, which say whether syllables carry Stress, Tone, and Length at all.
    """

    def __init__(self, inventory: PhonemeInventory, classes: PhonemeClasses, new_id: Callable[[], int],
                 suprasegmentals: Suprasegmentals | None = None):
        self._inventory = inventory
        self._classes = classes
        self._new_id = new_id
        self._structures: list[SyllableStructure] = []
        self._constraints: list[PhonotacticConstraint] = []
        self.suprasegmentals = suprasegmentals if suprasegmentals is not None else Suprasegmentals()
        # Where Stress goes. It's kept when the Language stops using Stress, so turning it back on brings it back.
        self.stress_rule = StressRule.INITIAL

    @property
    def uses_stress(self) -> bool:
        return self.suprasegmentals.stress

    @property
    def uses_tone(self) -> bool:
        return self.suprasegmentals.uses_tone

    @property
    def uses_length(self) -> bool:
        return self.suprasegmentals.length

    def apply_suprasegmentals(self, syllables: list[Syllable], rng: random.Random | None = None) -> list[Syllable]:
        """Put the Language's Suprasegmentals on a Form's syllables, and get back new syllables that carry them.

        Stress goes where the stress rule puts it, each syllable gets one of the Language's tones,
        and anything the Language doesn't use is cleared.
        Free stress and tones are picked with `rng`, so without one they're left off.
        Length is part of the Form, so it's left as it is.
        """
        stressed = self.stress_rule.place(len(syllables), rng) if self.uses_stress else None
        # Tones are picked after Stress, so a Language without tones uses the RNG the same as before.
        tones = self.suprasegmentals.tones
        return [replace(syllable, stressed=index == stressed,
                        tone=rng.choice(tones) if tones and rng is not None else None)
                for index, syllable in enumerate(syllables)]

    @property
    def syllable_structures(self) -> list[SyllableStructure]:
        return list(self._structures)

    @property
    def usable_syllable_structures(self) -> list[SyllableStructure]:
        """The Syllable Structures without a problem, the ones Forms actually get split by.

        When this is empty, every Form that isn't empty breaks the Phonotactics.
        """
        return [s for s in self._structures if s.problem is None]

    @property
    def constraints(self) -> list[PhonotacticConstraint]:
        return list(self._constraints)

    def add_constraint(self, atoms: list[ConstraintAtom] | tuple[ConstraintAtom, ...],
                       part: SyllablePart | None = None, position: SyllablePosition = SyllablePosition.ANY,
                       across_boundaries: bool = True, mode: ConstraintMode = ConstraintMode.BAN) -> PhonotacticConstraint:
        if not atoms:
            raise ValueError("A Phonotactic Constraint needs at least one Phoneme or Phoneme Class")
        if mode is ConstraintMode.MATCH:
            raise ValueError("Use add_match_constraint for a constraint that matches an IPA feature")
        if mode is ConstraintMode.LIMIT:
            raise ValueError("Use add_limit_constraint for a constraint that limits a sequence to a list")
        for atom in atoms:
            self._check_atom(atom)
        constraint = PhonotacticConstraint(self._new_id(), self, tuple(atoms), part, position, across_boundaries, mode)
        self._constraints.append(constraint)
        return constraint

    def add_match_constraint(self, atom: ConstraintAtom, part: SyllablePart | None,
                             target: ConstraintAtom | None = None, target_part: SyllablePart | None = None,
                             feature: IPAFeature = IPAFeature.PLACE, position: SyllablePosition = SyllablePosition.ANY,
                             across_boundaries: bool = True) -> PhonotacticConstraint:
        """Add a rule that the Phoneme at one spot shares an IPA feature with the one at a later spot.

        A Coda Nasal matching the place of the next Onset is
        `add_match_constraint(ConstraintAtom("N", True), SyllablePart.CODA, target_part=SyllablePart.ONSET)`.

        :raises ValueError: If a Phoneme or Phoneme Class isn't in this Language.
        """
        self._check_atom(atom)
        if target is not None:
            self._check_atom(target)
        constraint = PhonotacticConstraint(self._new_id(), self, (atom,), part, position, across_boundaries,
                                           ConstraintMode.MATCH, True, target, target_part, feature)
        self._constraints.append(constraint)
        return constraint

    def add_limit_constraint(self, atoms: Iterable[ConstraintAtom], allowed: Iterable[Iterable[ConstraintAtom]],
                             part: SyllablePart | None = None, position: SyllablePosition = SyllablePosition.ANY,
                             across_boundaries: bool = True) -> PhonotacticConstraint:
        """Add a rule that a sequence can only be one of a list, like a vowel and a glide only as /ai̯/, /ei̯/, or /oi̯/.

        :raises ValueError: If there's no sequence or nothing allowed, a Phoneme or Phoneme Class isn't in this Language,
            or something allowed doesn't fit the sequence.
        """
        atoms = tuple(atoms)
        choices = tuple(tuple(choice) for choice in allowed)
        if not atoms:
            raise ValueError("A Phonotactic Constraint needs at least one Phoneme or Phoneme Class")
        if not choices:
            raise ValueError("List at least one sequence to allow, or ban the sequence instead")
        for atom in (*atoms, *(atom for choice in choices for atom in choice)):
            self._check_atom(atom)
        sequence = " ".join(str(atom) for atom in atoms)
        for choice in choices:
            text = " ".join(str(atom) for atom in choice)
            if len(choice) != len(atoms):
                raise ValueError(f"{text} has {len(choice)} sounds, but {sequence} has {len(atoms)}")
            if any(atom.symbols(self).isdisjoint(allowed_atom.symbols(self)) for atom, allowed_atom in zip(atoms, choice)):
                raise ValueError(f"{text} isn't a kind of {sequence}")
        constraint = PhonotacticConstraint(self._new_id(), self, atoms, part, position, across_boundaries,
                                           ConstraintMode.LIMIT, allowed=choices)
        self._constraints.append(constraint)
        return constraint

    def _check_atom(self, atom: ConstraintAtom):
        if not atom.value:
            raise ValueError("A Phonotactic Constraint can't contain an empty Phoneme or Phoneme Class")
        if atom.is_class:
            if self._classes.with_label(atom.value) is None and self._classes.get(atom.value) is None:
                raise ValueError(f"{atom.value} isn't a Phoneme Class in this Language")
        elif self._inventory.get(atom.value) is None:
            raise ValueError(f"{atom.value} isn't a Phoneme in this Language")

    def remove_constraint(self, constraint: PhonotacticConstraint):
        self._constraints.remove(constraint)

    def add_syllable_structure(self, notation: str) -> SyllableStructure:
        """Add a Syllable Structure written like (C)V(C).

        :raises ValueError: If the notation isn't written right, names a label no Class has, has no Nucleus, or is already there.
        """
        notation = self._check_notation(notation, None)
        return self._restore(self._new_id(), notation)

    def remove_syllable_structure(self, structure: SyllableStructure):
        """
        :raises ValueError: If the structure isn't in this Language.
        """
        self._structures.remove(structure)

    def syllabify(self, form: Form | str | tuple[str, ...], member: Callable[[PhonemeClass, str], bool] | None = None) -> list[Syllable] | None:
        """Split a Form into syllables by maximal Onset, or return None if it can't be split.

        Each syllable has to fit one of the Syllable Structures. When there's more than one way to split it,
        consonants between two Nuclei go to the Onset of the second syllable whenever the structures allow it.
        An empty Form splits into no syllables.
        A long Phoneme, written with ː after it, stays one Phoneme and is listed in its syllable's `long`.
        `member` can let in sounds outside a position's Class, like PhonemeClass.covers does for Sound Changes. By default only its Phonemes fit.
        """
        phonemes, long = self._split_length(self._phonemes(form))
        sounds = set(phonemes)
        count = len(phonemes)
        # First, gather the structures we can use, with each position's Phonemes as a set so matching is quick.
        usable = []
        for structure in self._structures:
            positions = structure.positions
            if self._problem(parse_notation(structure.notation), positions) is None:
                phoneme_sets = []
                for position in positions:
                    phoneme_class = position.phoneme_class
                    if phoneme_class is None:
                        break
                    fits = set(phoneme_class.symbols)
                    if member is not None:
                        fits |= {sound for sound in sounds if member(phoneme_class, sound)}
                    phoneme_sets.append(fits)
                else:
                    usable.append((structure, positions, phoneme_sets))
        if not usable:
            return [] if count == 0 else None
        longest = max(len(item[1]) for item in usable)
        matches: dict[tuple[int, int], Syllable | None] = {}

        def match(start: int, end: int) -> Syllable | None:
            # Find the first structure that phonemes[start:end] fits, remembering the answer.
            if (start, end) not in matches:
                long_here = tuple(i - start for i in sorted(long) if start <= i < end)
                matches[start, end] = self._match(phonemes[start:end], usable, long_here)
            return matches[start, end]

        # Now work backwards to find where a split can finish from.
        can_finish = [False] * (count + 1)
        can_finish[count] = True
        for start in reversed(range(count)):
            can_finish[start] = any(can_finish[end] and match(start, end) is not None for end in range(start + 1, min(count, start + longest) + 1))
        if not can_finish[0]:
            return None
        # Finally, take the shortest syllable that still lets the rest split.
        # That leaves as many Phonemes as possible for the next Onset, which is what maximal Onset means.
        syllables = []
        start = 0
        while start < count:
            end = next(end for end in range(start + 1, min(count, start + longest) + 1) if can_finish[end] and match(start, end) is not None)
            syllables.append(match(start, end))
            start = end
        return syllables

    def check(self, form: Form | str) -> list[Violation]:
        """Check a Form against the Phonotactics and get back everything it breaks. An empty list means it passes.

        An empty Form always passes, since unfinished Entries have one.
        """
        phonemes = self._phonemes(form)
        syllables = self.syllabify(phonemes)
        text = "".join(phonemes)
        if syllables is None:
            if not self.usable_syllable_structures:
                return [CantSyllabify(f"/{text}/ can't be split into syllables, since there aren't any Syllable Structures that can be used")]
            return [CantSyllabify(f"/{text}/ can't be split into syllables that fit the Syllable Structures")]
        violations: list[Violation] = []
        # First, make sure each long Phoneme sits in a position that allows Length.
        for index, syllable in enumerate(syllables):
            for i in syllable.long:
                long = syllable.phonemes[i] + LENGTH_MARK
                if not self.uses_length:
                    violations.append(LengthNotAllowed(f"/{text}/ has a long /{long}/, but this Language doesn't use Length", index))
                    continue
                position = syllable.structure.positions[syllable.positions[i]]
                if not position.allows_length:
                    label = f"({position.label})" if position.optional else position.label
                    violations.append(LengthNotAllowed(
                        f"/{text}/ has a long /{long}/ in the {label} position of {syllable.structure}, which doesn't allow Length", index))
        # Then the Phonotactic Constraints.
        for constraint in self._constraints:
            if not constraint.enabled:
                continue
            index = constraint.where(syllables)
            if index is not None:
                # Say which syllable it happened in too, counting from 1 like people do.
                where = f"in syllable {index + 1}, /{''.join(syllables[index].symbols)}/"
                violations.append(ConstraintViolation(f"/{text}/ breaks Phonotactic Constraint: {constraint}, {where}",
                                                      index, constraint))
        return violations

    def generate_forms(self, count: int, syllable_range: tuple[int, int] = (1, 3),
                       seed: int | None = None, attempt_limit: int | None = None,
                       existing: Iterable[Form] = ()) -> list[Form]:
        """Generate distinct Forms that pass this Language's Phonotactics.

        This is `generate_syllables` without the syllables, for when you only need the Forms.
        """
        return [_form_of(syllables) for syllables in self.generate_syllables(count, syllable_range, seed, attempt_limit, existing)]

    def generate_syllables(self, count: int, syllable_range: tuple[int, int] = (1, 3),
                           seed: int | None = None, attempt_limit: int | None = None,
                           existing: Iterable[Form] = ()) -> list[list[Syllable]]:
        """Generate distinct Forms that pass this Language's Phonotactics, each one as its syllables.

        The syllables carry the Language's Suprasegmentals, so write them with `write_syllables` to show the marks.
        ``syllable_range`` is an inclusive minimum and maximum. Forms in ``existing`` are
        skipped, and ``seed`` makes the batch repeatable, free stress included. A Syllable Structure's frequency says
        how often it's picked. A ValueError is raised when the requested batch cannot be produced before the attempt limit,
        or when the search goes on too long without finding a new Form.
        """
        if count < 0:
            raise ValueError("The number of Forms can't be negative")
        minimum, maximum = syllable_range
        if minimum < 1 or maximum < minimum:
            raise ValueError("The syllable range must start at 1 and end at or after it")
        if count == 0:
            return []
        if attempt_limit is None:
            attempt_limit = max(100, count * 100)
        if attempt_limit < 1:
            raise ValueError("The attempt limit must be positive")
        usable = self.usable_syllable_structures
        if not usable:
            raise ValueError("Can't generate Forms: this Language has no usable Syllable Structures")
        weights = self._inventory.weights()
        if not weights or any(not position.phoneme_class.symbols
                              for structure in usable for position in structure.positions
                              if not position.optional and position.phoneme_class is not None):
            raise ValueError("Can't generate Forms: a required position has no Phonemes")
        found = set(existing or ())
        result: list[list[Syllable]] = []
        rng = random.Random(seed)
        # Only weigh the structures when one has a frequency, so other Languages get the same Forms as before.
        frequencies = None
        if any(structure.frequency is not None for structure in usable):
            frequencies = [1.0 if structure.frequency is None else structure.frequency for structure in usable]
        gave_up = wasted = 0
        for _ in range(attempt_limit):
            if len(result) == count:
                return result
            length = rng.randint(minimum, maximum)
            chosen = [rng.choice(usable) for _ in range(length)] if frequencies is None else rng.choices(usable, frequencies, k=length)
            variants = [self._generation_variants(structure, rng) for structure in chosen]
            search = _Search(FIRST_SEARCH_STEPS * 2 ** (gave_up // SEARCHES_PER_LIMIT))
            try:
                generated_syllables = self._fill_syllables(chosen, variants, weights, rng, found, search)
            except _OutOfSteps:
                generated_syllables = None
                gave_up += 1
            if generated_syllables is None:
                wasted += search.steps
                if wasted >= MAX_SEARCH_STEPS:
                    raise ValueError(f"Couldn't generate {count} Forms: the search found {len(result)}, then went on too long "
                                     "without a new one. The Phonotactics may allow too few Forms")
                continue
            gave_up = wasted = 0
            form = _form_of(generated_syllables)
            if form not in found:
                found.add(form)
                # Suprasegmentals go on last, since the Phonotactic Constraints don't look at them.
                result.append(self.apply_suprasegmentals(generated_syllables, rng))
                if len(result) == count:
                    return result
        raise ValueError(f"Couldn't generate {count} Forms in {attempt_limit} attempts; "
                         "the Phonotactics may allow too few Forms")

    def _generation_variants(self, structure: SyllableStructure, rng: random.Random) -> list[list[int]]:
        """Return every optional-position choice for a structure in random order."""
        optional = [i for i, position in enumerate(structure.positions) if position.optional]
        variants: list[list[int]] = []
        for mask in range(1 << len(optional)):
            skipped = {position for bit, position in enumerate(optional) if mask & (1 << bit)}
            variants.append([i for i in range(len(structure.positions)) if i not in skipped])
        rng.shuffle(variants)
        return variants

    def _fill_syllables(self, structures: list[SyllableStructure], variants: list[list[list[int]]],
                        weights: dict[str, float], rng: random.Random,
                        excluded: set[Form], search: "_Search") -> list[Syllable] | None:
        """Find one valid set of syllables for selected structures by backtracking.

        :raises _OutOfSteps: If `search` runs out first.
        """
        selected: list[tuple[SyllableStructure, list[int]]] = []
        shapes: list[Shape] = []
        constraints = [constraint for constraint in self._constraints if constraint.enabled]
        all_positions = [structure.positions for structure in structures]

        def unfillable() -> bool:
            # Put together what every constraint rules out, since several can leave a position empty between them.
            banned: dict[tuple[int, int], frozenset[str]] = {}
            for constraint in constraints:
                for place, symbols in constraint.unfillable(shapes, len(structures)).items():
                    banned[place] = banned.get(place, frozenset()) | symbols
            return any(shapes[i][0][j] <= symbols for (i, j), symbols in banned.items())

        def choose_variants(index: int) -> list[Syllable] | None:
            if index == len(variants):
                return fill_phonemes(0, [])
            structure = structures[index]
            for positions in variants[index]:
                search.step()
                here = [all_positions[index][i] for i in positions]
                shapes.append((tuple(frozenset(p.phoneme_class.symbols if p.phoneme_class is not None else ()) for p in here),
                               tuple(p.part for p in here)))
                # Skip shapes that can't be filled, so we don't try every Phoneme in them to find that out.
                if unfillable():
                    shapes.pop()
                    continue
                selected.append((structure, positions))
                answer = choose_variants(index + 1)
                selected.pop()
                shapes.pop()
                if answer is not None:
                    return answer
            return None

        def fill_phonemes(index: int, syllables: list[Syllable]) -> list[Syllable] | None:
            if index == len(selected):
                form = _form_of(syllables)
                if form in excluded:
                    return None
                search.step(CHECK_STEPS)
                return syllables if not self.check(form) else None
            structure, position_indexes = selected[index]
            positions = all_positions[index]
            classes = [positions[i].phoneme_class for i in position_indexes]
            if any(phoneme_class is None for phoneme_class in classes):
                return None
            symbols = [phoneme_class.symbols for phoneme_class in classes if phoneme_class is not None]
            if any(not choices for choices in symbols):
                return None
            chosen: list[str] = []

            def fill_position(position: int) -> list[Syllable] | None:
                if position == len(symbols):
                    parts = [positions[i].part for i in position_indexes]
                    if any(part is None for part in parts):
                        return None
                    # Make some Phonemes long, but only in positions that allow it.
                    # This only uses the RNG when Length can happen, so other Languages get the same Forms as before.
                    long: tuple[int, ...] = ()
                    if self.uses_length and structure.long_positions:
                        long = tuple(k for k, i in enumerate(position_indexes)
                                     if structure.allows_length(i) and rng.random() < LENGTH_CHANCE)
                    if not has_syllabic_nucleus(chosen, parts):
                        return None
                    syllable = Syllable(tuple(chosen), structure, tuple(position_indexes),
                                        tuple(part for part in parts if part is not None), long=long)
                    # Check the constraints on what's here so far. A match pair only counts once both its syllables are here.
                    so_far = syllables + [syllable]
                    if any(constraint.where(so_far, len(selected)) is not None for constraint in constraints):
                        return None
                    return fill_phonemes(index + 1, so_far)
                options = list(symbols[position])
                options.sort(key=lambda symbol: -math.log(max(rng.random(), 1e-12)) / weights[symbol])
                for symbol in options:
                    search.step()
                    chosen.append(symbol)
                    answer = fill_position(position + 1)
                    chosen.pop()
                    if answer is not None:
                        return answer
                return None

            return fill_position(0)

        return choose_variants(0)

    def _phonemes(self, form: Form | str | tuple[str, ...]) -> tuple[str, ...]:
        if isinstance(form, Form):
            return form.phonemes
        if isinstance(form, str):
            return Form.parse(form, self._inventory.symbols).phonemes
        return tuple(form)

    def _split_length(self, phonemes: tuple[str, ...]) -> tuple[tuple[str, ...], frozenset[int]]:
        # Take the ː off long Phonemes, and get back which ones were long.
        # A Phoneme in the inventory that ends in ː, like aː, is its own Phoneme, so we leave it alone.
        symbols = set(self._inventory.symbols)
        base: list[str] = []
        long: set[int] = set()
        for phoneme in phonemes:
            if phoneme == LENGTH_MARK and base and len(base) - 1 not in long and phoneme not in symbols:
                long.add(len(base) - 1)
            elif len(phoneme) > 1 and phoneme.endswith(LENGTH_MARK) and phoneme not in symbols:
                base.append(phoneme[:-len(LENGTH_MARK)])
                long.add(len(base) - 1)
            else:
                base.append(phoneme)
        return tuple(base), frozenset(long)

    def _match(self, phonemes: tuple[str, ...], usable, long: tuple[int, ...] = ()) -> Syllable | None:
        # Take the first structure that fits, but prefer one that allows Length on the long Phonemes.
        fallback = None
        for structure, positions, sets in usable:
            filled = _fill(phonemes, positions, sets)
            if filled is None or not has_syllabic_nucleus(phonemes, [positions[i].part for i in filled]):
                continue
            syllable = Syllable(phonemes, structure, filled, tuple(positions[i].part for i in filled), long=long)
            if all(positions[filled[i]].allows_length for i in long):
                return syllable
            if fallback is None:
                fallback = syllable
        return fallback

    def _problem(self, parsed: list[tuple[str, bool]], positions: list[Position]) -> str | None:
        unknown = [position[0] for position, parsed_position in zip(parsed, positions) if parsed_position.phoneme_class is None]
        if unknown:
            return f"No Phoneme Class is labelled {', '.join(dict.fromkeys(unknown))}"
        nucleus = [p for p in positions if p.part is SyllablePart.NUCLEUS]
        if not nucleus:
            return "It needs a Nucleus, a position for a Class of vowels like V"
        if all(p.optional for p in nucleus):
            return "Its Nucleus can't be optional"
        return None

    def _check_notation(self, notation: str, structure: SyllableStructure | None) -> str:
        # Write it out tidily, then make sure it can be used right away.
        parsed = parse_notation(notation)
        notation = write_notation(parsed)
        probe = SyllableStructure(0, self, notation)
        problem = probe.problem
        if problem is not None:
            raise ValueError(f"{notation} can't be used. {problem}")
        if any(s.notation == notation and s is not structure for s in self._structures):
            raise ValueError(f"There's already a Syllable Structure {notation}")
        return notation

    def _restore(self, id: int, notation: str, long_positions: Iterable[int] = (), frequency: float | None = None) -> SyllableStructure:
        # Put back a structure, keeping its ID. Loaded ones aren't checked, since a Class might have been relabelled since.
        structure = SyllableStructure(id, self, notation, long_positions, frequency)
        self._structures.append(structure)
        return structure

    def _restore_constraint(self, id: int, atoms: tuple[ConstraintAtom, ...], part: SyllablePart | None,
                            position: SyllablePosition, across_boundaries: bool,
                            mode: ConstraintMode, enabled: bool = True, target: ConstraintAtom | None = None,
                            target_part: SyllablePart | None = None,
                            feature: IPAFeature = IPAFeature.PLACE,
                            allowed: Iterable[tuple[ConstraintAtom, ...]] = ()) -> PhonotacticConstraint:
        constraint = PhonotacticConstraint(id, self, atoms, part, position, across_boundaries, mode, enabled,
                                           target, target_part, feature, allowed)
        self._constraints.append(constraint)
        return constraint

    def __iter__(self) -> Iterator[SyllableStructure]:
        return iter(list(self._structures))

class _OutOfSteps(Exception):
    """The Word Generator's search for one Form used up its steps."""

class _Search:
    """Counts the steps of one search in the Word Generator, and stops it when it goes on too long."""

    def __init__(self, limit: int):
        self.limit = limit
        self.steps = 0

    def step(self, count: int = 1):
        self.steps += count
        if self.steps > self.limit:
            raise _OutOfSteps

def _form_of(syllables: list[Syllable]) -> Form:
    # Join syllables back into a Form, with the ː on long Phonemes.
    return Form(symbol for syllable in syllables for symbol in syllable.symbols)

def has_syllabic_nucleus(phonemes: Iterable[str], parts: Iterable[SyllablePart | None]) -> bool:
    """Check that a syllable's Nucleus has a sound that can carry it.

    A non-syllabic vowel like /e̯/ fills a vowel position, but only next to a syllabic one, as in the diphthong /ae̯/.
    """
    return any(part is SyllablePart.NUCLEUS and not is_non_syllabic(phoneme) for phoneme, part in zip(phonemes, parts))

def _fill(phonemes: tuple[str, ...], positions: list[Position], sets: list[set[str]]) -> tuple[int, ...] | None:
    # Put each Phoneme in a position, left to right, skipping optional positions when we have to.
    # Return which position each Phoneme went in, or None if they don't fit.
    def walk(p: int, s: int) -> tuple[int, ...] | None:
        if s == len(phonemes):
            return () if all(position.optional for position in positions[p:]) else None
        if p == len(positions):
            return None
        if phonemes[s] in sets[p]:
            rest = walk(p + 1, s + 1)
            if rest is not None:
                return (p,) + rest
        if positions[p].optional:
            return walk(p + 1, s)
        return None
    return walk(0, 0)

__all__ = ["CantSyllabify", "has_syllabic_nucleus", "ConstraintAtom", "ConstraintViolation", "IPAFeature", "LENGTH_MARK", "LengthNotAllowed", "PhonotacticConstraint", "Phonotactics", "Position",
           "STRESS_MARK", "StressRule", "tone_mark", "Syllable", "SyllablePart", "SyllablePosition", "SyllableStructure", "ConstraintMode", "Violation",
           "parse_notation", "write_notation", "write_syllables"]
