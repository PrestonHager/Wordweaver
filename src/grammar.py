# grammar.py
#
# A Language's Grammar. It holds the Parts of Speech, the Grammatical Categories with their Values,
# the Inflection Classes with their rules, the Derivation rules, and the Word Order and Morphological Type.
# It works out each Entry's Paradigm from them, and derives new Entries.

import itertools
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from enum import IntEnum
from typing import Protocol

from leipzig import leipzig_abbreviation
from lexicon import AffixType, Entry, Form, Lexicon
from phonotactics import Violation

# The name a Part of Speech's default Inflection Class gets.
DEFAULT_CLASS_NAME = "Default"

# The Affix types an Inflection rule can attach for now.
# TODO: infixes and circumfixes need a split point in the Form, which Affixes don't have yet.
_ATTACHABLE = (AffixType.PREFIX, AffixType.SUFFIX)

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

class InflectionRule:
    """Marks one or more Values by attaching an Affix Entry, like -ta for past plural.

    A rule with several Values is a fusional ending: it only applies to cells that have all of them.
    """

    def __init__(self, id: int, inflection_class_id: int, value_ids: Iterable[int], affix_id: int):
        # Rules are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._inflection_class_id = inflection_class_id
        self._value_ids = tuple(dict.fromkeys(value_ids))
        self._affix_id = affix_id

    @property
    def id(self) -> int:
        return self._id

    @property
    def inflection_class_id(self) -> int:
        """The ID of the Inflection Class this rule belongs to."""
        return self._inflection_class_id

    @property
    def value_ids(self) -> tuple[int, ...]:
        """The IDs of the Values this rule marks. Grammar.values_of_rule gives the Values."""
        return self._value_ids

    @property
    def affix_id(self) -> int:
        """The ID of the Affix Entry this rule attaches. Grammar.affix_of gives the Entry."""
        return self._affix_id

    def __repr__(self) -> str:
        return f"<InflectionRule {self.id} {list(self.value_ids)} +{self.affix_id}>"

class InflectionClass:
    """A group of Entries of one Part of Speech that inflect the same way, with its Inflection rules in order.

    Each Part of Speech has a default Class, which its Entries use unless they say otherwise.
    """

    def __init__(self, id: int, part_of_speech_id: int, name: str, is_default: bool=False):
        # Classes are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._part_of_speech_id = part_of_speech_id
        self._name = name
        self._is_default = is_default
        self._rules: list[InflectionRule] = []

    @property
    def id(self) -> int:
        return self._id

    @property
    def part_of_speech_id(self) -> int:
        return self._part_of_speech_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def is_default(self) -> bool:
        """Whether this is its Part of Speech's default Class."""
        return self._is_default

    @property
    def rules(self) -> tuple[InflectionRule, ...]:
        """The Class's Inflection rules, in the order they run."""
        return tuple(self._rules)

    def __str__(self) -> str:
        return self._name

    def __repr__(self) -> str:
        return f"<InflectionClass {self.id} {self.name!r}>"

class DerivationRule:
    """Makes a new Entry of one Part of Speech from an Entry of another by attaching an Affix, like -ness turning an adjective into a noun.

    The source and target can be the same Part of Speech, like a diminutive noun from a noun.
    """

    def __init__(self, id: int, source_part_of_speech_id: int, target_part_of_speech_id: int, affix_id: int):
        # Rules are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._source_part_of_speech_id = source_part_of_speech_id
        self._target_part_of_speech_id = target_part_of_speech_id
        self._affix_id = affix_id

    @property
    def id(self) -> int:
        return self._id

    @property
    def source_part_of_speech_id(self) -> int:
        """The ID of the Part of Speech the rule derives from."""
        return self._source_part_of_speech_id

    @property
    def target_part_of_speech_id(self) -> int:
        """The ID of the Part of Speech the derived Entry gets."""
        return self._target_part_of_speech_id

    @property
    def affix_id(self) -> int:
        """The ID of the Affix Entry this rule attaches. Grammar.affix_of gives the Entry."""
        return self._affix_id

    def __repr__(self) -> str:
        return f"<DerivationRule {self.id} {self.source_part_of_speech_id}->{self.target_part_of_speech_id} +{self.affix_id}>"

@dataclass(frozen=True)
class ParadigmCell:
    """One cell of a Paradigm: a combination of Values and the Form the Entry takes for them.

    Regular cells are worked out from the rules every time and never saved.
    """
    # The cell's Values, one per Category, in the Paradigm's Category order. Empty for a one-cell Paradigm.
    values: tuple["Value", ...]
    form: Form
    # The Inflection rules that built the Form, in the order they ran.
    rules: tuple[InflectionRule, ...] = ()
    # What the Form breaks in the Language's Phonotactics. Only Language.paradigm checks for these, and they're never saved.
    violations: tuple[Violation, ...] = ()

    @property
    def value_ids(self) -> tuple[int, ...]:
        """The IDs of the cell's Values, in Category order. This is the cell's key in its Paradigm."""
        return tuple(value.id for value in self.values)

class Paradigm:
    """Every inflected Form of an Entry, one cell per combination of the Values that apply to it.

    The cells are in cross-product order: the first Category changes slowest, and each Category's Values go in the user's order.
    Look a cell up by its Values, or their IDs, in any order.
    """

    def __init__(self, entry: Entry, categories: Iterable[GrammaticalCategory], cells: Iterable[ParadigmCell]):
        self._entry = entry
        self._categories = tuple(categories)
        self._cells = tuple(cells)
        self._by_key = {frozenset(cell.value_ids): cell for cell in self._cells}

    @property
    def entry(self) -> Entry:
        return self._entry

    @property
    def categories(self) -> tuple[GrammaticalCategory, ...]:
        """The Categories the Paradigm is built from, in order. Categories with no Values yet are left out."""
        return self._categories

    @property
    def cells(self) -> tuple[ParadigmCell, ...]:
        return self._cells

    def cell(self, values: Iterable["Value | int"]) -> ParadigmCell:
        """Get the cell for a set of Values, given as Values or their IDs, in any order. No Values gets a one-cell Paradigm's cell.

        :raises KeyError: If no cell has exactly those Values.
        """
        key = frozenset(v if isinstance(v, int) else v.id for v in values)
        return self._by_key[key]

    def forms(self) -> dict[tuple[int, ...], Form]:
        """Each cell's Form, keyed by its Value IDs, in cell order."""
        return {cell.value_ids: cell.form for cell in self._cells}

    def __getitem__(self, values: Iterable["Value | int"]) -> ParadigmCell:
        return self.cell(values)

    def __iter__(self) -> Iterator[ParadigmCell]:
        return iter(self._cells)

    def __len__(self) -> int:
        return len(self._cells)

    def __repr__(self) -> str:
        return f"<Paradigm of Entry {self.entry.id}: {len(self)} cells>"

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
        # Inflection Classes in the order they were added, each holding its rules in order.
        self._inflection_classes: dict[int, InflectionClass] = {}
        # When an Affix Entry is removed from the Lexicon, the rules that attach it go too.
        lexicon._removed_listeners.append(self._on_entry_removed)
        # Derivation rules in the order they were added. Removing an Entry also clears the links that point at it.
        self._derivation_rules: list[DerivationRule] = []
        lexicon._removed_listeners.append(self._on_derivation_entry_removed)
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
        # Every Part of Speech starts with a default Inflection Class, so its Entries just work.
        self._add_default_class(part_of_speech.id)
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

        Its Inflection Classes and their rules go with it.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        """
        self._check(part_of_speech)
        for entry in self._lexicon.with_part_of_speech(part_of_speech):
            self._lexicon._set_part_of_speech(entry, None)
        for category in self._categories:
            if part_of_speech.id in category._part_of_speech_ids:
                category._part_of_speech_ids.remove(part_of_speech.id)
        for inflection_class in self.inflection_classes_for(part_of_speech):
            del self._inflection_classes[inflection_class.id]
        self._remove_derivation_rules_for(part_of_speech)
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

        The Inflection rules that mark any of its Values are removed too, like with remove_value.

        :raises KeyError: If the Category isn't in this Grammar.
        """
        self._check_category(category)
        for value in category._values:
            self._remove_rules_marking(value)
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

        The Inflection rules that mark it are removed too.
        Dropping just the Value from a fusional rule would make it mark more cells than before, so the whole rule goes.

        :raises KeyError: If the Value isn't in this Grammar.
        """
        self.category_of(value)._values.remove(value)
        self._remove_rules_marking(value)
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

    @property
    def inflection_classes(self) -> list[InflectionClass]:
        """Every Inflection Class, in the order they were added."""
        return list(self._inflection_classes.values())

    def inflection_classes_for(self, part_of_speech: PartOfSpeech) -> list[InflectionClass]:
        """Get a Part of Speech's Inflection Classes, default first.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        """
        self._check(part_of_speech)
        classes = [c for c in self._inflection_classes.values() if c.part_of_speech_id == part_of_speech.id]
        return sorted(classes, key=lambda c: not c.is_default)

    def default_inflection_class(self, part_of_speech: PartOfSpeech) -> InflectionClass:
        """Get the Inflection Class a Part of Speech's Entries use unless they say otherwise.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        """
        return self.inflection_classes_for(part_of_speech)[0]

    def get_inflection_class(self, id: int) -> InflectionClass | None:
        return self._inflection_classes.get(id)

    def inflection_class_of(self, entry: Entry) -> InflectionClass | None:
        """Get the Inflection Class an Entry inflects by, or None if it has no Part of Speech."""
        # TODO: Entries can't pick their own Class yet, so they all use their Part of Speech's default.
        part_of_speech = self.part_of_speech_of(entry)
        if part_of_speech is None:
            return None
        return self.default_inflection_class(part_of_speech)

    @property
    def inflection_rules(self) -> list[InflectionRule]:
        """Every Inflection rule, Class by Class, each Class's in order."""
        return [rule for c in self._inflection_classes.values() for rule in c._rules]

    def add_inflection_rule(self, inflection_class: InflectionClass, values: Iterable[Value], affix: Entry, index: int | None=None) -> InflectionRule:
        """Add a rule to an Inflection Class that attaches `affix` to cells with all of `values`, at the end or at `index`.

        Rules run in order, so with one suffix rule per Category the suffixes stack up in that order.

        :raises KeyError: If the Class or a Value isn't in this Grammar, or the Affix isn't in the Lexicon.
        :raises ValueError: If there are no Values, two from the same Category, or one whose Category doesn't apply to the Class's Part of Speech,
            or if `affix` isn't a prefix or suffix Affix.
        """
        self._check_inflection_class(inflection_class)
        value_ids = self._check_rule_values(inflection_class, values)
        self._check_affix(affix)
        rule = InflectionRule(self._new_id(), inflection_class.id, value_ids, affix.id)
        rules = inflection_class._rules
        rules.insert(len(rules) if index is None else max(0, min(index, len(rules))), rule)
        return rule

    def edit_inflection_rule(self, rule: InflectionRule, values: Iterable[Value] | None=None, affix: Entry | None=None):
        """Change which Values a rule marks, which Affix it attaches, or both. Its ID and place stay the same.

        :raises KeyError: If the rule, a Value, or the Affix isn't there.
        :raises ValueError: Like add_inflection_rule. The rule isn't changed then.
        """
        inflection_class = self.class_of_rule(rule)
        # First, check everything, so a bad Affix doesn't leave the Values changed.
        value_ids = self._check_rule_values(inflection_class, values) if values is not None else None
        if affix is not None:
            self._check_affix(affix)
        if value_ids is not None:
            rule._value_ids = value_ids
        if affix is not None:
            rule._affix_id = affix.id

    def remove_inflection_rule(self, rule: InflectionRule):
        """Remove an Inflection rule. Its ID is never handed out again.

        :raises KeyError: If the rule isn't in this Grammar.
        """
        self.class_of_rule(rule)._rules.remove(rule)

    def move_inflection_rule(self, rule: InflectionRule, index: int):
        """Move a rule to `index` in its Class's order, which is the order rules run in.

        :raises KeyError: If the rule isn't in this Grammar.
        """
        _move(self.class_of_rule(rule)._rules, rule, index)

    def get_inflection_rule(self, id: int) -> InflectionRule | None:
        return next((r for r in self.inflection_rules if r.id == id), None)

    def class_of_rule(self, rule: InflectionRule) -> InflectionClass:
        """Get the Inflection Class a rule belongs to.

        :raises KeyError: If the rule isn't in this Grammar.
        """
        inflection_class = self._inflection_classes.get(rule.inflection_class_id)
        if inflection_class is None or all(r is not rule for r in inflection_class._rules):
            raise KeyError(f"Inflection rule {rule.id} isn't in this Grammar")
        return inflection_class

    def values_of_rule(self, rule: InflectionRule) -> list[Value]:
        """Get the Values a rule marks, in Category order."""
        values = [v for id in rule.value_ids if (v := self._values.get(id)) is not None]
        order = {c.id: i for i, c in enumerate(self._categories)}
        return sorted(values, key=lambda v: order[v.category_id])

    def affix_of(self, rule: InflectionRule | DerivationRule) -> Entry | None:
        """Get the Affix Entry a rule attaches, or None if it isn't in the Lexicon."""
        return self._lexicon.get(rule.affix_id)

    def rules_marking(self, value: Value) -> list[InflectionRule]:
        """Every Inflection rule that marks a Value, in order."""
        return [r for r in self.inflection_rules if value.id in r.value_ids]

    def rules_attaching(self, affix: Entry) -> list[InflectionRule]:
        """Every Inflection rule that attaches an Affix Entry, in order."""
        return [r for r in self.inflection_rules if r.affix_id == affix.id]

    def paradigm(self, entry: Entry) -> Paradigm:
        """Work out an Entry's Paradigm from the Categories that apply to its Part of Speech and its Inflection Class's rules.

        There's one cell for every combination of Values, in the cross-product order of categories_for.
        An Entry with no Part of Speech, or no Categories that apply, gets one cell with just its Form.
        Each cell runs every rule whose Values it has, in order, so each rule's Affix goes on outside the ones before it.

        :raises KeyError: If the Entry isn't in this Grammar's Lexicon.
        """
        self._lexicon._check(entry)
        # A Category with no Values yet would make the cross-product empty, so it's left out until it has some.
        categories = [c for c in self.categories_for(self.part_of_speech_of(entry)) if c._values]
        inflection_class = self.inflection_class_of(entry)
        rules = inflection_class._rules if inflection_class is not None else []
        cells = []
        for values in itertools.product(*(c._values for c in categories)):
            value_ids = {value.id for value in values}
            form = entry.form
            applied = []
            for rule in rules:
                if not value_ids.issuperset(rule.value_ids):
                    continue
                # NOTE: the Affix can be made a Root or an infix in the Entry editor after the rule was made, so we skip it then.
                affix = self._lexicon.get(rule.affix_id)
                if affix is None or not affix.is_affix or affix.affix_type not in _ATTACHABLE:
                    continue
                form = _attach(form, affix)
                applied.append(rule)
            cells.append(ParadigmCell(tuple(values), form, tuple(applied)))
        return Paradigm(entry, categories, cells)

    def _add_default_class(self, part_of_speech_id: int) -> InflectionClass:
        inflection_class = InflectionClass(self._new_id(), part_of_speech_id, DEFAULT_CLASS_NAME, is_default=True)
        self._inflection_classes[inflection_class.id] = inflection_class
        return inflection_class

    def _check_inflection_class(self, inflection_class: InflectionClass):
        if self._inflection_classes.get(inflection_class.id) is not inflection_class:
            raise KeyError(f"Inflection Class {inflection_class.id} isn't in this Grammar")

    def _check_rule_values(self, inflection_class: InflectionClass, values: Iterable[Value]) -> tuple[int, ...]:
        # A rule needs at least one Value, and a cell has only one Value per Category, so a rule can't mark two from one.
        values = list(dict.fromkeys(values))
        if not values:
            raise ValueError("An Inflection rule needs at least one Value to mark")
        part_of_speech = self._parts_of_speech[inflection_class.part_of_speech_id]
        seen: set[int] = set()
        for value in values:
            category = self.category_of(value)
            if category.id in seen:
                raise ValueError(f"An Inflection rule can only mark one Value of {category.name}")
            if part_of_speech.id not in category._part_of_speech_ids:
                raise ValueError(f"{category.name} doesn't apply to {part_of_speech.name}")
            seen.add(category.id)
        return tuple(value.id for value in values)

    def _check_affix(self, affix: Entry, kind: str="Inflection"):
        # Derivation rules attach Affixes the same way, so they share this check, with their own `kind` in the message.
        self._lexicon._check(affix)
        if not affix.is_affix:
            raise ValueError(f"/{affix.form}/ isn't an Affix, so a {kind} rule can't attach it")
        # Infixes and circumfixes are refused, since we don't know where in the Form they'd go yet.
        if affix.affix_type not in _ATTACHABLE:
            raise ValueError(f"{kind} rules can only attach prefixes and suffixes for now, and /{affix.form}/ is a {str(affix.affix_type).lower()}")

    def _remove_rules_marking(self, value: Value):
        for inflection_class in self._inflection_classes.values():
            inflection_class._rules = [r for r in inflection_class._rules if value.id not in r.value_ids]

    def _on_entry_removed(self, entry: Entry):
        for inflection_class in self._inflection_classes.values():
            inflection_class._rules = [r for r in inflection_class._rules if r.affix_id != entry.id]

    def _restore_inflection_class(self, inflection_class: InflectionClass):
        # Put back a Class loaded from a file, keeping its ID.
        self._inflection_classes[inflection_class.id] = inflection_class

    def _restore_inflection_rule(self, rule: InflectionRule):
        # Put back a rule loaded from a file, after its Class, in order.
        self._inflection_classes[rule.inflection_class_id]._rules.append(rule)

    def _fill_default_classes(self):
        # Files from before Inflection Classes don't have default ones, so we make them now.
        for part_of_speech in self._parts_of_speech.values():
            if not any(c.part_of_speech_id == part_of_speech.id and c.is_default for c in self._inflection_classes.values()):
                self._add_default_class(part_of_speech.id)

    @property
    def derivation_rules(self) -> list[DerivationRule]:
        """Every Derivation rule, in the order they were added."""
        return list(self._derivation_rules)

    def add_derivation_rule(self, source: PartOfSpeech, target: PartOfSpeech, affix: Entry) -> DerivationRule:
        """Add a rule that derives a `target` Entry from a `source` one by attaching `affix`.

        :raises KeyError: If a Part of Speech isn't in this Grammar, or the Affix isn't in the Lexicon.
        :raises ValueError: If `affix` isn't a prefix or suffix Affix.
        """
        self._check(source)
        self._check(target)
        self._check_affix(affix, "Derivation")
        rule = DerivationRule(self._new_id(), source.id, target.id, affix.id)
        self._derivation_rules.append(rule)
        return rule

    def edit_derivation_rule(self, rule: DerivationRule, source: PartOfSpeech | None=None, target: PartOfSpeech | None=None, affix: Entry | None=None):
        """Change a Derivation rule's source, target, Affix, or any of them. Its ID stays the same.

        Entries it already made stay as they are, and keep their link to it.

        :raises KeyError: If the rule, a Part of Speech, or the Affix isn't there.
        :raises ValueError: Like add_derivation_rule. The rule isn't changed then.
        """
        self._check_derivation_rule(rule)
        # First, check everything, so a bad Affix doesn't leave the rule half changed.
        if source is not None:
            self._check(source)
        if target is not None:
            self._check(target)
        if affix is not None:
            self._check_affix(affix, "Derivation")
        if source is not None:
            rule._source_part_of_speech_id = source.id
        if target is not None:
            rule._target_part_of_speech_id = target.id
        if affix is not None:
            rule._affix_id = affix.id

    def remove_derivation_rule(self, rule: DerivationRule):
        """Remove a Derivation rule. Its ID is never handed out again.

        The Entries it made stay, and keep their link to their source Entry, but lose their link to the rule.

        :raises KeyError: If the rule isn't in this Grammar.
        """
        self._check_derivation_rule(rule)
        self._derivation_rules.remove(rule)
        for entry in self.derived_with(rule):
            self._lexicon._set_derivation(entry, entry.derived_from_id, None)

    def get_derivation_rule(self, id: int) -> DerivationRule | None:
        return next((r for r in self._derivation_rules if r.id == id), None)

    def derivation_rules_for(self, part_of_speech: PartOfSpeech | None) -> list[DerivationRule]:
        """Every Derivation rule that derives from a Part of Speech, in order. No Part of Speech means none."""
        if part_of_speech is None:
            return []
        return [r for r in self._derivation_rules if r.source_part_of_speech_id == part_of_speech.id]

    def source_of(self, rule: DerivationRule) -> PartOfSpeech:
        """Get the Part of Speech a Derivation rule derives from."""
        return self._parts_of_speech[rule.source_part_of_speech_id]

    def target_of(self, rule: DerivationRule) -> PartOfSpeech:
        """Get the Part of Speech a Derivation rule's new Entries get."""
        return self._parts_of_speech[rule.target_part_of_speech_id]

    def derivation_rules_attaching(self, affix: Entry) -> list[DerivationRule]:
        """Every Derivation rule that attaches an Affix Entry, in order."""
        return [r for r in self._derivation_rules if r.affix_id == affix.id]

    def derived_form(self, entry: Entry, rule: DerivationRule) -> Form:
        """Work out the Form `derive` would give, without adding anything.

        :raises KeyError: If the Entry or the rule isn't there.
        :raises ValueError: Like derive.
        """
        return _attach(entry.form, self._check_derivation(entry, rule))

    def derived_morphemes(self, entry: Entry, rule: DerivationRule) -> list[Entry]:
        """Work out the Morphemes `derive` would give, without adding anything. Empty when `entry` is a plain word with none.

        :raises KeyError: If the Entry or the rule isn't there.
        :raises ValueError: Like derive.
        """
        affix = self._check_derivation(entry, rule)
        stem = [entry] if entry.is_morpheme else self._lexicon.morphemes_of(entry)
        if not stem:
            return []
        return [affix, *stem] if affix.affix_type is AffixType.PREFIX else [*stem, affix]

    def derive(self, entry: Entry, rule: DerivationRule, glosses: Iterable[str] | None=None) -> Entry:
        """Apply a Derivation rule to an Entry, adding a new Entry to the Lexicon and returning it.

        The new Entry gets the Form with the rule's Affix attached, the rule's target Part of Speech, and `glosses` for its first Definition.
        Without `glosses` it gets a blank Definition to fill in later.
        It links back to `entry` and the rule, but it's a normal Entry, so editing it never touches the source.

        Its Morphemes are the source's Morphemes plus the Affix, or the source itself plus the Affix if it's a Root or Affix.
        A plain word with no Morphemes can't be a Morpheme, so then the new Entry has no Morpheme breakdown, only the link.
        Make the source a Root first to get one.

        :raises KeyError: If the Entry or the rule isn't there.
        :raises ValueError: If the Entry doesn't have the rule's source Part of Speech, has no Form yet,
            or the Affix isn't a prefix or suffix anymore, or if `glosses` is given but has no Gloss in it.
        """
        # First, work out the Form and Morphemes, which checks everything before anything is added.
        form = self.derived_form(entry, rule)
        morphemes = self.derived_morphemes(entry, rule)
        # Now make the new Entry. The Lexicon checks the Glosses before it hands out any IDs.
        derived = self._lexicon.add(form, glosses) if glosses is not None else self._lexicon.add_generated(form)
        # Then give it its Part of Speech, Morphemes, and links.
        self._lexicon._set_part_of_speech(derived, rule.target_part_of_speech_id)
        self._lexicon.set_morphemes(derived, morphemes)
        self._lexicon._set_derivation(derived, entry.id, rule.id)
        return derived

    def derived_from(self, entry: Entry) -> Entry | None:
        """Get the Entry an Entry was derived from, or None if it wasn't, or its source was removed."""
        if entry.derived_from_id is None:
            return None
        return self._lexicon.get(entry.derived_from_id)

    def derivation_rule_of(self, entry: Entry) -> DerivationRule | None:
        """Get the Derivation rule an Entry was made with, or None if it wasn't, or the rule was removed."""
        if entry.derivation_rule_id is None:
            return None
        return self.get_derivation_rule(entry.derivation_rule_id)

    def derivatives_of(self, entry: Entry) -> list[Entry]:
        """Every Entry derived straight from `entry`, in Lexicon order."""
        return [e for e in self._lexicon if e.derived_from_id == entry.id]

    def derived_with(self, rule: DerivationRule) -> list[Entry]:
        """Every Entry a Derivation rule made, in Lexicon order."""
        return [e for e in self._lexicon if e.derivation_rule_id == rule.id]

    def _check_derivation_rule(self, rule: DerivationRule):
        if all(r is not rule for r in self._derivation_rules):
            raise KeyError(f"Derivation rule {rule.id} isn't in this Grammar")

    def _check_derivation(self, entry: Entry, rule: DerivationRule) -> Entry:
        # Check the Entry can take the rule, and return the rule's Affix.
        self._lexicon._check(entry)
        self._check_derivation_rule(rule)
        source = self.source_of(rule)
        if entry.part_of_speech_id != source.id:
            raise ValueError(f"/{entry.form}/ isn't a {source.name}, so this rule can't derive from it")
        if entry.is_unfinished:
            raise ValueError("The Entry needs a Form before you can derive from it")
        affix = self.affix_of(rule)
        # The Affix can't be missing, since removing it removes the rule, but it can have been made a Root or infix since.
        assert affix is not None
        self._check_affix(affix, "Derivation")
        return affix

    def _remove_derivation_rules_for(self, part_of_speech: PartOfSpeech):
        # A rule needs both its Parts of Speech, so removing either one removes it.
        for rule in list(self._derivation_rules):
            if part_of_speech.id in (rule.source_part_of_speech_id, rule.target_part_of_speech_id):
                self.remove_derivation_rule(rule)

    def _on_derivation_entry_removed(self, entry: Entry):
        # The rules that attach a removed Affix go, and Entries derived from a removed Entry stay but lose the link to it.
        for rule in self.derivation_rules_attaching(entry):
            self.remove_derivation_rule(rule)
        for derived in self.derivatives_of(entry):
            self._lexicon._set_derivation(derived, None, derived.derivation_rule_id)

    def _restore_derivation_rule(self, rule: DerivationRule):
        # Put back a rule loaded from a file, keeping its ID.
        self._derivation_rules.append(rule)

def _attach(form: Form, affix: Entry) -> Form:
    # A prefix goes on the front and a suffix on the back.
    if affix.affix_type is AffixType.PREFIX:
        return Form(affix.form.phonemes + form.phonemes)
    return Form(form.phonemes + affix.form.phonemes)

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

__all__ = ["DEFAULT_CLASS_NAME", "DerivationRule", "Grammar", "GrammaticalCategory", "InflectionClass", "InflectionRule", "MorphologicalType", "Paradigm", "ParadigmCell", "PartOfSpeech", "Value", "WordOrder"]
