# grammar.py
#
# A Language's Grammar. For now it holds the Parts of Speech.
# NOTE: Grammatical Categories, Inflection Classes, Derivation, Word Order, and Morphological Type go here too as they're added,
# so Paradigms and Derivation can be worked out in one place.

from collections.abc import Callable
from enum import IntEnum

from lexicon import Entry, Lexicon

class PartOfSpeech:
    """The grammatical role of an Entry, like noun or verb. Each Language has its own."""

    def __init__(self, id: int, name: str):
        # Parts of Speech are made and renamed by the Grammar, which hands out the ID.
        self._id = id
        self._name = name

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    def __str__(self) -> str:
        return self._name

    def __repr__(self) -> str:
        return f"<PartOfSpeech {self.id} {self.name!r}>"

class Grammar:
    """A Language's Grammar, which works on the Entries in its Lexicon.

    Entries only keep the IDs of what the Grammar gives them, like their Part of Speech.
    """

    def __init__(self, lexicon: Lexicon, new_id: Callable[[], int]):
        """
        :param lexicon: Lexicon: The Language's Lexicon, whose Entries this Grammar applies to.
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        """
        self._lexicon = lexicon
        self._new_id = new_id
        self._parts_of_speech: dict[int, PartOfSpeech] = {}
        # These only describe the Language for now, so they can be set to anything.
        self.word_order = WordOrder.SOV
        self.morphological_type = MorphologicalType.AGGLUTINATIVE

    @property
    def parts_of_speech(self) -> list[PartOfSpeech]:
        """Every Part of Speech, in the order they were added."""
        return list(self._parts_of_speech.values())

    def add_part_of_speech(self, name: str) -> PartOfSpeech:
        """Add a new Part of Speech called `name`.

        :raises ValueError: If the name is blank or another Part of Speech already has it.
        """
        part_of_speech = PartOfSpeech(self._new_id(), self._check_name(name))
        self._parts_of_speech[part_of_speech.id] = part_of_speech
        return part_of_speech

    def rename_part_of_speech(self, part_of_speech: PartOfSpeech, name: str):
        """Rename a Part of Speech. Its Entries show the new name, since they only keep its ID.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        :raises ValueError: If the name is blank or another Part of Speech already has it.
        """
        self._check(part_of_speech)
        part_of_speech._name = self._check_name(name, part_of_speech)

    def remove_part_of_speech(self, part_of_speech: PartOfSpeech):
        """Remove a Part of Speech and clear it from every Entry that had it. Its ID is never handed out again.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        """
        self._check(part_of_speech)
        for entry in self._lexicon.with_part_of_speech(part_of_speech):
            self._lexicon._set_part_of_speech(entry, None)
        del self._parts_of_speech[part_of_speech.id]

    def get_part_of_speech(self, id: int) -> PartOfSpeech | None:
        return self._parts_of_speech.get(id)

    def find_part_of_speech(self, name: str) -> PartOfSpeech | None:
        """Find a Part of Speech by name, ignoring case and spaces around it."""
        key = name.strip().casefold()
        return next((p for p in self._parts_of_speech.values() if p.name.casefold() == key), None)

    def part_of_speech_of(self, entry: Entry) -> PartOfSpeech | None:
        """Get an Entry's Part of Speech, or None if it doesn't have one."""
        if entry.part_of_speech_id is None:
            return None
        return self._parts_of_speech.get(entry.part_of_speech_id)

    def set_part_of_speech(self, entry: Entry, part_of_speech: PartOfSpeech | None):
        """Give an Entry a Part of Speech, or clear it with None.

        :raises KeyError: If the Entry isn't in the Lexicon, or the Part of Speech isn't in this Grammar.
        """
        if part_of_speech is not None:
            self._check(part_of_speech)
        self._lexicon._set_part_of_speech(entry, part_of_speech.id if part_of_speech is not None else None)

    def _check(self, part_of_speech: PartOfSpeech):
        if self._parts_of_speech.get(part_of_speech.id) is not part_of_speech:
            raise KeyError(f"Part of Speech {part_of_speech.id} isn't in this Grammar")

    def _check_name(self, name: str, part_of_speech: PartOfSpeech | None=None) -> str:
        # Names have to be unique, or you couldn't tell them apart in the Entry editor.
        name = name.strip()
        if not name:
            raise ValueError("A Part of Speech needs a name")
        other = self.find_part_of_speech(name)
        if other is not None and other is not part_of_speech:
            raise ValueError(f"There's already a Part of Speech called {other.name!r}")
        return name

    def _restore_part_of_speech(self, part_of_speech: PartOfSpeech):
        # Put back a Part of Speech loaded from a file, keeping its ID.
        self._parts_of_speech[part_of_speech.id] = part_of_speech

class WordOrder(IntEnum):
    """The basic order of subject, verb, and object. The values match the WordOrder enum in the .proto."""
    SOV = 0
    SVO = 1
    VSO = 2
    VOS = 3
    OVS = 4
    OSV = 5
    FREE = 6

class MorphologicalType(IntEnum):
    """How a Language builds words. The values match the MorphologicalType enum in the .proto."""
    AGGLUTINATIVE = 0
    ISOLATING = 1
    FUSIONAL = 2
    POLYSYNTHETIC = 3

__all__ = ["Grammar", "MorphologicalType", "PartOfSpeech", "WordOrder"]
