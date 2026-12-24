# logogram_readings.py
#
# The readings of a logography's Logograms, the candidates for a typed reading, and the keys that compose one (#309).
# No Qt here, so it's easy to test. The in-app input method (logogram_input.py) and the exports (input_method_export.py) use it.

from dataclasses import dataclass
from enum import Enum

from input_method import reading_key, romanize
from lexicon import Entry
from orthography import EntrySpellingRule, Orthography, WritingSystemType
from wordweaver_project import Language

# How many candidates the digits 1 to 9 can pick.
PICK_KEYS = 9

class ReadingSource(Enum):
    """Where a reading comes from."""
    FORM = "Form"
    ORTHOGRAPHY = "Spelling"
    GLOSS = "Gloss"
    CUSTOM = "Custom"

@dataclass(frozen=True)
class Reading:
    """One way to type a Logogram: the reading key, and where it comes from."""
    key: str
    source: ReadingSource

@dataclass(frozen=True)
class Logogram:
    """A Logogram as the input method sees it: its Entry-level rule, its Entry, and the text it types, which is its Graphemes."""
    rule: EntrySpellingRule
    entry: Entry
    text: str

@dataclass(frozen=True)
class Candidate:
    """A Logogram offered for a typed reading, with the reading that matched it."""
    logogram: Logogram
    reading: Reading
    exact: bool

def has_input_method(orthography: Orthography | None) -> bool:
    """Whether an Orthography is typed with the input method: a logography with at least one Entry-level rule."""
    return orthography is not None and orthography.writing_system_type is WritingSystemType.LOGOGRAPHY and bool(orthography.entry_rules)

def gloss_reading(gloss: str) -> str:
    """The reading key of a Gloss: its first sense, without what's in brackets or a leading "to" or article, like "to eat (food)" as eat."""
    text = gloss
    while "(" in text and ")" in text[text.index("("):]:
        start = text.index("(")
        text = text[:start] + text[text.index(")", start) + 1:]
    for separator in ",;/":
        text = text.split(separator)[0]
    words = text.split()
    if len(words) > 1 and words[0].casefold() in ("to", "a", "an", "the"):
        words = words[1:]
    return reading_key(" ".join(words))

def reading_orthography(language: Language, orthography: Orthography) -> Orthography | None:
    """The other Orthography whose spellings are readings, if it's still one of the Language's, and not this one."""
    id = orthography.input_method.reading_orthography_id
    other = language.orthographies.get(id) if id else None
    return other if other is not None and other is not orthography else None

def logograms(language: Language, orthography: Orthography) -> list[Logogram]:
    """The Logograms an Orthography can type, in the order of its Entry-level rules.

    That's each working rule whose Entry is in the Lexicon and whose Graphemes all have a code point to type.
    """
    found = []
    for rule in orthography.entry_rules:
        entry = language.lexicon.get(rule.entry_id)
        graphemes = orthography.graphemes_of(rule)
        if entry is None or orthography.is_broken(rule) or any(g is None or g.text is None for g in graphemes):
            continue
        found.append(Logogram(rule, entry, "".join(g.text for g in graphemes if g is not None and g.text is not None)))
    return found

def default_readings(language: Language, orthography: Orthography, entry: Entry) -> list[Reading]:
    """The readings an Entry's Logogram gets on its own: its Form, its spelling in the reading Orthography, and its first Gloss.

    Each one that's on, has letters to type, and isn't the same as an earlier one.
    """
    settings = orthography.input_method
    readings: list[Reading] = []

    def add(key: str, source: ReadingSource):
        if key and all(r.key != key for r in readings):
            readings.append(Reading(key, source))

    if settings.form_readings and not entry.is_unfinished:
        add(romanize(str(entry.form)), ReadingSource.FORM)
    other = reading_orthography(language, orthography)
    if other is not None:
        spelling = other.spell(entry)
        if spelling.is_complete:
            add(reading_key(spelling.text("")), ReadingSource.ORTHOGRAPHY)
    if settings.gloss_readings and entry.glosses:
        add(gloss_reading(entry.glosses[0]), ReadingSource.GLOSS)
    return readings

def readings(language: Language, orthography: Orthography, logogram: Logogram) -> list[Reading]:
    """Every reading of a Logogram: the default ones, then the custom ones you added that aren't already there."""
    found = default_readings(language, orthography, logogram.entry)
    for key in orthography.input_method.custom_readings(logogram.rule.id):
        if all(r.key != key for r in found):
            found.append(Reading(key, ReadingSource.CUSTOM))
    return found

class ReadingIndex:
    """Every Logogram of an Orthography with its readings, to find the candidates for what's typed.

    Make a new one when the Lexicon, the rules, or the readings change. Picks are read from the Orthography each time, so they don't.
    """

    def __init__(self, language: Language, orthography: Orthography):
        self.language = language
        self.orthography = orthography
        self.entries: list[tuple[Logogram, list[Reading]]] = [(logogram, readings(language, orthography, logogram))
                                                              for logogram in logograms(language, orthography)]

    def candidates(self, typed: str) -> list[Candidate]:
        """The Logograms a typed reading could be, best first.

        Ones with a reading that's exactly what's typed come first, then ones with a reading that starts with it.
        Within those, the ones you've picked most often come first, then the ones with the shorter reading, then the rules' order.
        """
        key = reading_key(typed)
        if not key:
            return []
        method = self.orthography.input_method
        ranked = []
        for order, (logogram, found) in enumerate(self.entries):
            matches = [r for r in found if r.key.startswith(key)]
            if not matches:
                continue
            best = min(matches, key=lambda r: (r.key != key, len(r.key)))
            exact = best.key == key
            ranked.append(((not exact, -method.picks(logogram.rule.id), len(best.key), order), Candidate(logogram, best, exact)))
        ranked.sort(key=lambda pair: pair[0])
        return [candidate for _, candidate in ranked]

class Composition:
    """What's being typed in the input method: the reading so far, and its candidates.

    The keys work like a pinyin input method's: letters add to the reading, Backspace takes one off, Space or 1 to 9 picks a
    candidate, Enter keeps the typed letters, and Escape drops them. Each method gives what to put in place of the reading,
    or None while it's still being typed.
    """

    def __init__(self, index: ReadingIndex):
        self.index = index
        self.typed = ""
        self.candidates: list[Candidate] = []
        # The candidate Space picks, which the arrow keys move.
        self.highlighted = 0

    @property
    def active(self) -> bool:
        return bool(self.typed)

    def type(self, letter: str):
        """Add a letter to the reading."""
        self.typed += letter
        self._update()

    def backspace(self):
        """Take the last letter off the reading. Once it's empty, nothing is being composed."""
        self.typed = self.typed[:-1]
        self._update()

    def move(self, step: int):
        """Move the highlight to another candidate, like with the arrow keys."""
        if self.candidates:
            self.highlighted = (self.highlighted + step) % len(self.candidates)

    def pick(self, number: int | None = None) -> str | None:
        """Pick the candidate numbered `number`, from 1, or the highlighted one, and count the pick for the ranking.

        Gives the Logogram's text, or None if there's no such candidate, and then the reading is still being typed.
        """
        place = self.highlighted if number is None else number - 1
        if not 0 <= place < len(self.candidates):
            return None
        logogram = self.candidates[place].logogram
        self.index.orthography.input_method.record_pick(logogram.rule.id)
        self.reset()
        return logogram.text

    def keep(self) -> str:
        """Stop composing and keep the typed letters as they are."""
        typed = self.typed
        self.reset()
        return typed

    def reset(self):
        self.typed = ""
        self._update()

    def _update(self):
        self.candidates = self.index.candidates(self.typed) if self.typed else []
        self.highlighted = 0

def is_reading_letter(text: str) -> bool:
    """Whether a typed key starts or adds to a reading: a single letter a to z, either case."""
    return len(text) == 1 and text.isascii() and text.isalpha()

__all__ = ["Candidate", "Composition", "Logogram", "PICK_KEYS", "Reading", "ReadingIndex", "ReadingSource", "default_readings", "gloss_reading",
           "has_input_method", "is_reading_letter", "logograms", "reading_orthography", "readings"]
