# grammar.py
#
# A Language's Grammar. For now it holds the Parts of Speech, the Grammatical Categories with their Values,
# and the Word Order and Morphological Type.
# NOTE: Inflection Classes and Derivation go here too as they're added,
# so Paradigms and Derivation can be worked out in one place.

from collections.abc import Callable, Iterable
from enum import IntEnum
from typing import Protocol

from leipzig import leipzig_abbreviation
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

class Value:
    """One Value of a Grammatical Category, like past for tense or plural for number."""

    def __init__(self, id: int, category_id: int, name: str, abbreviation: str):
        # Values are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._category_id = category_id
        self._name = name
        self._abbreviation = abbreviation

    @property
    def id(self) -> int:
        return self._id

    @property
    def category_id(self) -> int:
        """The ID of the Grammatical Category this Value belongs to."""
        return self._category_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def abbreviation(self) -> str:
        """The short label glosses use, like PST. It's blank when there's no standard one and the user hasn't picked one."""
        return self._abbreviation

    def __str__(self) -> str:
        return self._name

    def __repr__(self) -> str:
        return f"<Value {self.id} {self.name!r} {self.abbreviation!r}>"

class GrammaticalCategory:
    """A kind of distinction a Language marks, like tense, number, or case, with its Values in order."""

    def __init__(self, id: int, name: str, part_of_speech_ids: Iterable[int]=()):
        # Categories are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._name = name
        # The Parts of Speech it applies to, by ID, in the order they were linked.
        self._part_of_speech_ids = list(dict.fromkeys(part_of_speech_ids))
        self._values: list[Value] = []

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def values(self) -> tuple[Value, ...]:
        """The Category's Values, in the user's order."""
        return tuple(self._values)

    @property
    def part_of_speech_ids(self) -> tuple[int, ...]:
        """The IDs of the Parts of Speech this Category applies to. Look them up in the Grammar to get their names."""
        return tuple(self._part_of_speech_ids)

    def __str__(self) -> str:
        return self._name

    def __repr__(self) -> str:
        return f"<GrammaticalCategory {self.id} {self.name!r}>"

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
        # Categories are kept in the user's order. Values live in their Category, and are indexed here by ID too.
        self._categories: list[GrammaticalCategory] = []
        self._values: dict[int, Value] = {}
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
        """Remove a Part of Speech and clear it from every Entry and Grammatical Category that had it. Its ID is never handed out again.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        """
        self._check(part_of_speech)
        for entry in self._lexicon.with_part_of_speech(part_of_speech):
            self._lexicon._set_part_of_speech(entry, None)
        for category in self._categories:
            if part_of_speech.id in category._part_of_speech_ids:
                category._part_of_speech_ids.remove(part_of_speech.id)
        del self._parts_of_speech[part_of_speech.id]

    def get_part_of_speech(self, id: int) -> PartOfSpeech | None:
        return self._parts_of_speech.get(id)

    def find_part_of_speech(self, name: str) -> PartOfSpeech | None:
        """Find a Part of Speech by name, ignoring case and spaces around it."""
        return _find(self._parts_of_speech.values(), name)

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
        return _unique_name(name, "Part of Speech", self._parts_of_speech.values(), part_of_speech)

    def _restore_part_of_speech(self, part_of_speech: PartOfSpeech):
        # Put back a Part of Speech loaded from a file, keeping its ID.
        self._parts_of_speech[part_of_speech.id] = part_of_speech

    @property
    def categories(self) -> list[GrammaticalCategory]:
        """Every Grammatical Category, in the user's order."""
        return list(self._categories)

    def add_category(self, name: str, parts_of_speech: Iterable[PartOfSpeech]=()) -> GrammaticalCategory:
        """Add a new Grammatical Category called `name` at the end, linked to `parts_of_speech`.

        :raises KeyError: If one of the Parts of Speech isn't in this Grammar.
        :raises ValueError: If the name is blank or another Category already has it.
        """
        parts_of_speech = list(parts_of_speech)
        for part_of_speech in parts_of_speech:
            self._check(part_of_speech)
        category = GrammaticalCategory(self._new_id(), self._check_category_name(name), (p.id for p in parts_of_speech))
        self._categories.append(category)
        return category

    def rename_category(self, category: GrammaticalCategory, name: str):
        """Rename a Grammatical Category.

        :raises KeyError: If the Category isn't in this Grammar.
        :raises ValueError: If the name is blank or another Category already has it.
        """
        self._check_category(category)
        category._name = self._check_category_name(name, category)

    def remove_category(self, category: GrammaticalCategory):
        """Remove a Grammatical Category and all its Values. Their IDs are never handed out again.

        :raises KeyError: If the Category isn't in this Grammar.
        """
        # TODO: once Inflection rules mark Values, removing them has to deal with the rules that use them.
        self._check_category(category)
        for value in category._values:
            del self._values[value.id]
        self._categories.remove(category)

    def move_category(self, category: GrammaticalCategory, index: int):
        """Move a Grammatical Category to `index` in the order. Paradigms list Categories in this order.

        :raises KeyError: If the Category isn't in this Grammar.
        """
        self._check_category(category)
        _move(self._categories, category, index)

    def get_category(self, id: int) -> GrammaticalCategory | None:
        return next((c for c in self._categories if c.id == id), None)

    def find_category(self, name: str) -> GrammaticalCategory | None:
        """Find a Grammatical Category by name, ignoring case and spaces around it."""
        return _find(self._categories, name)

    def link_category(self, category: GrammaticalCategory, part_of_speech: PartOfSpeech):
        """Say a Grammatical Category applies to a Part of Speech, like case to nouns. Linking it twice does nothing.

        :raises KeyError: If the Category or the Part of Speech isn't in this Grammar.
        """
        self._check_category(category)
        self._check(part_of_speech)
        if part_of_speech.id not in category._part_of_speech_ids:
            category._part_of_speech_ids.append(part_of_speech.id)

    def unlink_category(self, category: GrammaticalCategory, part_of_speech: PartOfSpeech):
        """Say a Grammatical Category doesn't apply to a Part of Speech anymore. Unlinking one that isn't linked does nothing.

        :raises KeyError: If the Category or the Part of Speech isn't in this Grammar.
        """
        self._check_category(category)
        self._check(part_of_speech)
        if part_of_speech.id in category._part_of_speech_ids:
            category._part_of_speech_ids.remove(part_of_speech.id)

    def parts_of_speech_of_category(self, category: GrammaticalCategory) -> list[PartOfSpeech]:
        """Get the Parts of Speech a Grammatical Category applies to, in Part of Speech order.

        :raises KeyError: If the Category isn't in this Grammar.
        """
        self._check_category(category)
        return [p for p in self._parts_of_speech.values() if p.id in category._part_of_speech_ids]

    def categories_for(self, part_of_speech: PartOfSpeech | None) -> list[GrammaticalCategory]:
        """Get the Grammatical Categories that apply to a Part of Speech, in the user's order.

        Each Category's `values` are in order too, so a Paradigm is the cross-product of these, in this order.
        No Part of Speech means no Categories.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        """
        if part_of_speech is None:
            return []
        self._check(part_of_speech)
        return [c for c in self._categories if part_of_speech.id in c._part_of_speech_ids]

    def add_value(self, category: GrammaticalCategory, name: str, abbreviation: str | None=None) -> Value:
        """Add a new Value called `name` at the end of a Grammatical Category's Values.

        Without an `abbreviation`, it gets the standard Leipzig one for its name, like PST for "past", or a blank one.

        :raises KeyError: If the Category isn't in this Grammar.
        :raises ValueError: If the name is blank or another Value in the Category already has it.
        """
        self._check_category(category)
        name = self._check_value_name(category, name)
        if abbreviation is None:
            abbreviation = leipzig_abbreviation(name) or ""
        value = Value(self._new_id(), category.id, name, abbreviation.strip())
        category._values.append(value)
        self._values[value.id] = value
        return value

    def rename_value(self, value: Value, name: str):
        """Rename a Value. If its abbreviation was blank or still the Leipzig one for its old name, it gets the new name's.

        :raises KeyError: If the Value isn't in this Grammar.
        :raises ValueError: If the name is blank or another Value in the Category already has it.
        """
        category = self.category_of(value)
        name = self._check_value_name(category, name, value)
        if value._abbreviation in ("", leipzig_abbreviation(value._name)):
            value._abbreviation = leipzig_abbreviation(name) or ""
        value._name = name

    def set_abbreviation(self, value: Value, abbreviation: str):
        """Change a Value's abbreviation. It can be anything, even blank, so the user can pick their own.

        :raises KeyError: If the Value isn't in this Grammar.
        """
        self._check_value(value)
        value._abbreviation = abbreviation.strip()

    def remove_value(self, value: Value):
        """Remove a Value from its Grammatical Category. Its ID is never handed out again.

        :raises KeyError: If the Value isn't in this Grammar.
        """
        self.category_of(value)._values.remove(value)
        del self._values[value.id]

    def move_value(self, value: Value, index: int):
        """Move a Value to `index` among its Grammatical Category's Values. Paradigms list Values in this order.

        :raises KeyError: If the Value isn't in this Grammar.
        """
        _move(self.category_of(value)._values, value, index)

    def get_value(self, id: int) -> Value | None:
        return self._values.get(id)

    def category_of(self, value: Value) -> GrammaticalCategory:
        """Get the Grammatical Category a Value belongs to.

        :raises KeyError: If the Value isn't in this Grammar.
        """
        if self._values.get(value.id) is not value:
            raise KeyError(f"Value {value.id} isn't in this Grammar")
        category = self.get_category(value.category_id)
        assert category is not None
        return category

    def _check_category(self, category: GrammaticalCategory):
        if self.get_category(category.id) is not category:
            raise KeyError(f"Grammatical Category {category.id} isn't in this Grammar")

    def _check_value(self, value: Value):
        self.category_of(value)

    def _check_category_name(self, name: str, category: GrammaticalCategory | None=None) -> str:
        return _unique_name(name, "Grammatical Category", self._categories, category)

    def _check_value_name(self, category: GrammaticalCategory, name: str, value: Value | None=None) -> str:
        # Values only have to be unique in their own Category, so two Categories can both have "none".
        return _unique_name(name, "Value", category._values, value, f" in {category.name}")

    def _restore_category(self, category: GrammaticalCategory):
        # Put back a Category loaded from a file, keeping its ID. The loader adds them in order.
        self._categories.append(category)

    def _restore_value(self, value: Value):
        # Put back a Value loaded from a file, after its Category, in order.
        category = self.get_category(value.category_id)
        assert category is not None
        category._values.append(value)
        self._values[value.id] = value

class _Named(Protocol):
    @property
    def name(self) -> str: ...

def _find[T: _Named](records: Iterable[T], name: str) -> T | None:
    key = name.strip().casefold()
    return next((r for r in records if r.name.casefold() == key), None)

def _unique_name[T: _Named](name: str, kind: str, others: Iterable[T], record: T | None, where: str="") -> str:
    # Names can't be blank, and can't match another one's, ignoring case.
    name = name.strip()
    if not name:
        raise ValueError(f"A {kind} needs a name")
    other = _find(others, name)
    if other is not None and other is not record:
        raise ValueError(f"There's already a {kind}{where} called {other.name!r}")
    return name

def _move[T](items: list[T], item: T, index: int):
    # Take it out, then put it back at the new spot, kept inside the list.
    items.remove(item)
    items.insert(max(0, min(index, len(items))), item)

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

__all__ = ["Grammar", "GrammaticalCategory", "MorphologicalType", "PartOfSpeech", "Value", "WordOrder"]
