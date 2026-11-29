# grammar.py
#
# A Language's Grammar. It holds the Parts of Speech, the Grammatical Categories with their Values,
# the Inflection Classes with their rules, each Entry's Irregular Forms, the Derivation rules, and the Word Order and Morphological Type.
# It works out each Entry's Paradigm from them, and derives new Entries.

import dataclasses
import itertools
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from enum import IntEnum
from typing import Protocol

from leipzig import leipzig_abbreviation
from lexicon import AffixType, Entry, Form, InfixEdge, InfixPosition, Lexicon, MorphemeRole
from phoneme_classes import PhonemeClass, PhonemeClasses
from phonology import Phoneme, PhonemeInventory
from phonotactics import Violation
from sound_context import ANYWHERE, Context, check_context, check_phoneme, context_exists, rewrite, side_exists

# The name a Part of Speech's default Inflection Class gets.
DEFAULT_CLASS_NAME = "Default"

@dataclass(frozen=True)
class GrammarOrigin:
    """Where an inherited Grammar record in a daughter comes from: the Descent link that carries it, and what it was before the link.

    `source_id` is the ID of the parent's record it was computed from, like the parent's plural Value.
    A record a Language Change makes on the link, rather than carrying over, has the Change's ID instead, and `part` tells
    a Change's records apart, since one Change can make several. IDs are unique in the Project, so the two can't be mixed up.
    Recalculation keeps the same daughter record for the same origin, so it keeps its ID from one Recalculation to the next (ADR 0005).
    """
    descent_id: int
    source_id: int
    part: int = 0

    @property
    def key(self) -> tuple[int, int]:
        """What it was before the link, without the link: the source ID and part."""
        return (self.source_id, self.part)

class _Inheritable:
    # What every Grammar record a daughter can inherit has: where it came from, or None for the Language's own.
    _origin: "GrammarOrigin | None" = None

    @property
    def origin(self) -> "GrammarOrigin | None":
        """Where Recalculation carried this record from, or None if it's the Language's own (see inherited_grammar.py)."""
        return self._origin

    @property
    def is_inherited(self) -> bool:
        return self._origin is not None

class PartOfSpeech(_Inheritable):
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

class Value(_Inheritable):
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

class GrammaticalCategory(_Inheritable):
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

class InflectionAction(IntEnum):
    """What a Morpheme action does to a Form. Inflection and Derivation rules both use it, and the values match the file format's."""
    # Attach an Affix Entry of any type, like -ta, <um>, or ge-…-t.
    AFFIX = 0
    # Change a sound in the Root, like i → a for sing and sang.
    ROOT_CHANGE = 1

@dataclass(frozen=True)
class MorphemeAction:
    """What a rule does to a Form: attach an Affix Entry, or change a sound in the Root, with an optional condition.

    Inflection rules and Derivation rules both have one, and Grammar._apply_action is the one place that runs it.
    """
    kind: InflectionAction = InflectionAction.AFFIX
    # The Affix Entry an Affix action attaches. A Root change has no Affix, so it's 0.
    affix_id: int = 0
    # For a Root change, X → Y. A change_to of None deletes X, and both are None for an Affix action.
    change_from: Phoneme | None = None
    change_to: Phoneme | None = None
    # For an Affix, what has to be next to it, where the _ is the Affix. For a Root change, the A_B, where the _ is the X.
    condition: Context = ANYWHERE

    @property
    def is_root_change(self) -> bool:
        return self.kind is InflectionAction.ROOT_CHANGE

    @classmethod
    def affix(cls, affix_id: int, condition: Context=ANYWHERE) -> "MorphemeAction":
        return cls(InflectionAction.AFFIX, affix_id, condition=condition)

    @classmethod
    def root_change(cls, change_from: Phoneme, change_to: Phoneme | None, condition: Context=ANYWHERE) -> "MorphemeAction":
        return cls(InflectionAction.ROOT_CHANGE, 0, change_from, change_to, condition)

class _MorphemeRule:
    """The part Inflection and Derivation rules share: a Morpheme action, with shortcuts to its fields."""

    _morpheme_action: MorphemeAction

    @property
    def morpheme_action(self) -> MorphemeAction:
        """What the rule does to a Form. The Grammar swaps in a new one when the rule is edited."""
        return self._morpheme_action

    @property
    def affix_id(self) -> int:
        """The ID of the Affix Entry this rule attaches, or 0 for a Root change. Grammar.affix_of gives the Entry."""
        return self._morpheme_action.affix_id

    @property
    def action(self) -> InflectionAction:
        """Whether the rule attaches an Affix or changes a sound in the Root."""
        return self._morpheme_action.kind

    @property
    def is_root_change(self) -> bool:
        return self._morpheme_action.is_root_change

    @property
    def change_from(self) -> Phoneme | None:
        """For a Root change, the Phoneme it changes, the X in X → Y. None for an Affix rule."""
        return self._morpheme_action.change_from

    @property
    def change_to(self) -> Phoneme | None:
        """For a Root change, the Phoneme it turns into, the Y in X → Y. None deletes it, and it's always None for an Affix rule."""
        return self._morpheme_action.change_to

    @property
    def condition(self) -> Context:
        """What has to be next to the Affix, like Vowel _ for a suffix that only goes after a vowel. The _ is where the Affix goes.

        For a Root change it's the A_B in X → Y / A_B, and the _ is the X.
        It's checked against the Form built so far. An empty Context means the rule always applies.
        """
        return self._morpheme_action.condition

class InflectionRule(_MorphemeRule, _Inheritable):
    """Marks one or more Values by attaching an Affix Entry, like -ta for past plural, or by changing a sound in the Root, like i → a.

    A rule with several Values is a fusional Affix: it only applies to cells that have all of them.
    A rule can have a condition on the sounds next to where its Affix goes, so an Affix can have different shapes after a vowel or a consonant.
    """

    def __init__(self, id: int, inflection_class_id: int, value_ids: Iterable[int], action: MorphemeAction):
        # Rules are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._inflection_class_id = inflection_class_id
        self._value_ids = tuple(dict.fromkeys(value_ids))
        self._morpheme_action = action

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

    def __repr__(self) -> str:
        if self.is_root_change:
            return f"<InflectionRule {self.id} {list(self.value_ids)} {root_change_notation(self)}>"
        return f"<InflectionRule {self.id} {list(self.value_ids)} +{self.affix_id}>"

class InflectionClass(_Inheritable):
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

class IrregularOrigin(IntEnum):
    """Where an Irregular Form came from. The values match the proto enum."""
    HAND_MADE = 0
    SUPPLETION = 1
    # Made by Recalculating a daughter, when a Paradigm cell evolved into something its own rules don't make (ADR 0002).
    # Recalculation replaces these each time, and leaves the other origins alone.
    RECALCULATION = 2

class IrregularForm:
    """A Paradigm cell's Form that doesn't follow the Inflection rules, stored for one Entry and keyed by the cell's Values.

    A Suppletion one also points at the other Root Entry it comes from, like "went" from the Root of "wend".
    """

    def __init__(self, id: int, entry_id: int, value_ids: Iterable[int], form: Form,
                 origin: IrregularOrigin=IrregularOrigin.HAND_MADE, suppletion_root_id: int | None=None):
        # Irregular Forms are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._entry_id = entry_id
        self._value_ids = tuple(dict.fromkeys(value_ids))
        self._form = form
        self._origin = origin
        self._suppletion_root_id = suppletion_root_id

    @property
    def id(self) -> int:
        return self._id

    @property
    def entry_id(self) -> int:
        return self._entry_id

    @property
    def value_ids(self) -> tuple[int, ...]:
        """The IDs of the cell's Values. Their order doesn't matter, since a cell is found by the set of them."""
        return self._value_ids

    @property
    def form(self) -> Form:
        return self._form

    @property
    def origin(self) -> IrregularOrigin:
        return self._origin

    @property
    def suppletion_root_id(self) -> int | None:
        """The ID of the Root Entry a Suppletion comes from, or None for any other origin."""
        return self._suppletion_root_id

    @property
    def is_suppletion(self) -> bool:
        return self._origin is IrregularOrigin.SUPPLETION

    def __repr__(self) -> str:
        return f"<IrregularForm {self.id} of Entry {self.entry_id} {list(self.value_ids)} /{self.form}/ {self.origin.name}>"

class DerivationRule(_MorphemeRule):
    """Makes a new Entry of one Part of Speech from an Entry of another, like -ness turning an adjective into a noun.

    It has the same Morpheme action an Inflection rule has, so it can attach an Affix or change a sound in the Root, with an optional condition.
    The source and target can be the same Part of Speech, like a diminutive noun from a noun.
    """

    def __init__(self, id: int, source_part_of_speech_id: int, target_part_of_speech_id: int, action: MorphemeAction):
        # Rules are made and changed by the Grammar, which hands out the ID.
        self._id = id
        self._source_part_of_speech_id = source_part_of_speech_id
        self._target_part_of_speech_id = target_part_of_speech_id
        self._morpheme_action = action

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

    def __repr__(self) -> str:
        what = root_change_notation(self) if self.is_root_change else f"+{self.affix_id}"
        return f"<DerivationRule {self.id} {self.source_part_of_speech_id}->{self.target_part_of_speech_id} {what}>"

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
    # The Irregular Form the cell shows instead of what the rules make, if it has one.
    irregular: IrregularForm | None = None
    # What the rules would make, kept on an irregular cell so you can see what it replaces.
    regular_form: Form | None = None
    # What the Form breaks in the Language's Phonotactics. Only Language.paradigm checks for these, and they're never saved.
    violations: tuple[Violation, ...] = ()

    @property
    def value_ids(self) -> tuple[int, ...]:
        """The IDs of the cell's Values, in Category order. This is the cell's key in its Paradigm."""
        return tuple(value.id for value in self.values)

    @property
    def is_irregular(self) -> bool:
        return self.irregular is not None

    @property
    def suppletion_root_id(self) -> int | None:
        """The ID of the Root Entry the cell's Suppletion comes from, or None if it isn't one."""
        return self.irregular.suppletion_root_id if self.irregular is not None else None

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

    def __init__(self, lexicon: Lexicon, new_id: Callable[[], int], inventory: PhonemeInventory, classes: PhonemeClasses):
        """
        :param lexicon: Lexicon: The Language's Lexicon, whose Entries this Grammar applies to.
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        :param inventory: PhonemeInventory: The Language's Phonemes, which Inflection conditions can name.
        :param classes: PhonemeClasses: The Language's Phoneme Classes, which Inflection conditions can name too.
        """
        self._lexicon = lexicon
        self._new_id = new_id
        self._inventory = inventory
        self._classes = classes
        self._parts_of_speech: dict[int, PartOfSpeech] = {}
        # Categories are kept in the user's order. Values live in their Category, and are indexed here by ID too.
        self._categories: list[GrammaticalCategory] = []
        self._values: dict[int, Value] = {}
        # Inflection Classes in the order they were added, each holding its rules in order.
        self._inflection_classes: dict[int, InflectionClass] = {}
        # When an Affix Entry is removed from the Lexicon, the rules that attach it go too.
        lexicon._removed_listeners.append(self._on_entry_removed)
        # Irregular Forms by Entry ID and the set of their Value IDs, in the order they were added.
        self._irregular_forms: dict[tuple[int, frozenset[int]], IrregularForm] = {}
        lexicon._removed_listeners.append(self._on_entry_removed_irregular)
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

        The Inflection rules and Irregular Forms that have any of its Values are removed too, like with remove_value.

        :raises KeyError: If the Category isn't in this Grammar.
        """
        self._check_category(category)
        for value in category._values:
            self._remove_rules_marking(value)
            self._remove_irregular_forms_with(value)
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
        Irregular Forms for cells with the Value go as well, since its ID is never used again, so they could never show.

        :raises KeyError: If the Value isn't in this Grammar.
        """
        self.category_of(value)._values.remove(value)
        self._remove_rules_marking(value)
        self._remove_irregular_forms_with(value)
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
        """Get the Inflection Class an Entry inflects by, or None if it has no Part of Speech.

        An Entry that didn't pick a Class gets its Part of Speech's default.
        """
        part_of_speech = self.part_of_speech_of(entry)
        if part_of_speech is None:
            return None
        picked = self._inflection_classes.get(entry.inflection_class_id) if entry.inflection_class_id is not None else None
        if picked is not None and picked.part_of_speech_id == part_of_speech.id:
            return picked
        return self.default_inflection_class(part_of_speech)

    def add_inflection_class(self, part_of_speech: PartOfSpeech, name: str) -> InflectionClass:
        """Add a new Inflection Class called `name` to a Part of Speech, like strong verbs. It starts with no rules.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        :raises ValueError: If the name is blank or another of the Part of Speech's Classes already has it.
        """
        self._check(part_of_speech)
        inflection_class = InflectionClass(self._new_id(), part_of_speech.id, self._check_class_name(part_of_speech, name))
        self._inflection_classes[inflection_class.id] = inflection_class
        return inflection_class

    def rename_inflection_class(self, inflection_class: InflectionClass, name: str):
        """Rename an Inflection Class. The default one can be renamed too, and stays the default.

        :raises KeyError: If the Class isn't in this Grammar.
        :raises ValueError: If the name is blank or another of the Part of Speech's Classes already has it.
        """
        self._check_inflection_class(inflection_class)
        part_of_speech = self._parts_of_speech[inflection_class.part_of_speech_id]
        inflection_class._name = self._check_class_name(part_of_speech, name, inflection_class)

    def remove_inflection_class(self, inflection_class: InflectionClass):
        """Remove an Inflection Class and its rules. Its Entries go back to the default Class. Its ID is never handed out again.

        :raises KeyError: If the Class isn't in this Grammar.
        :raises ValueError: If it's the default Class, which every Part of Speech needs.
        """
        self._check_inflection_class(inflection_class)
        if inflection_class.is_default:
            raise ValueError(f"{inflection_class.name} is the default Inflection Class, so it can't be removed")
        for entry in self._lexicon.with_inflection_class(inflection_class):
            self._lexicon._set_inflection_class(entry, None)
        del self._inflection_classes[inflection_class.id]

    def find_inflection_class(self, part_of_speech: PartOfSpeech, name: str) -> InflectionClass | None:
        """Find one of a Part of Speech's Inflection Classes by name, ignoring case and spaces around it.

        :raises KeyError: If the Part of Speech isn't in this Grammar.
        """
        return _find(self.inflection_classes_for(part_of_speech), name)

    def set_inflection_class(self, entry: Entry, inflection_class: InflectionClass | None):
        """Put an Entry in an Inflection Class of its Part of Speech, or back on the default with None.

        Changing an Entry's Part of Speech puts it back on the new one's default.

        :raises KeyError: If the Entry isn't in the Lexicon, or the Class isn't in this Grammar.
        :raises ValueError: If the Class isn't for the Entry's Part of Speech, or the Entry doesn't have one.
        """
        self._lexicon._check(entry)
        if inflection_class is None:
            self._lexicon._set_inflection_class(entry, None)
            return
        self._check_inflection_class(inflection_class)
        if entry.part_of_speech_id != inflection_class.part_of_speech_id:
            part_of_speech = self._parts_of_speech[inflection_class.part_of_speech_id]
            raise ValueError(f"{inflection_class.name} is an Inflection Class for {part_of_speech.name}, and /{entry.form}/ isn't one")
        # Picking the default is the same as not picking, so we store it as None. That way the Entry follows the default.
        self._lexicon._set_inflection_class(entry, None if inflection_class.is_default else inflection_class.id)

    def _check_class_name(self, part_of_speech: PartOfSpeech, name: str, inflection_class: InflectionClass | None=None) -> str:
        # Class names only have to be unique in their own Part of Speech, so nouns and verbs can both have "irregular".
        return _unique_name(name, "Inflection Class", self.inflection_classes_for(part_of_speech), inflection_class, f" for {part_of_speech.name}")

    @property
    def inflection_rules(self) -> list[InflectionRule]:
        """Every Inflection rule, Class by Class, each Class's in order."""
        return [rule for c in self._inflection_classes.values() for rule in c._rules]

    def add_inflection_rule(self, inflection_class: InflectionClass, values: Iterable[Value], affix: Entry, index: int | None=None,
                            condition: Context | None=None) -> InflectionRule:
        """Add a rule to an Inflection Class that attaches `affix` to cells with all of `values`, at the end or at `index`.

        Rules run in order, so with one suffix rule per Category the suffixes stack up in that order.
        Rules that mark the same Values are alternatives, and the first one whose `condition` matches is used. See paradigm.

        :raises KeyError: If the Class or a Value isn't in this Grammar, or the Affix isn't in the Lexicon.
        :raises ValueError: If there are no Values, two from the same Category, or one whose Category doesn't apply to the Class's Part of Speech,
            if `affix` isn't an Affix, or if the condition names a Phoneme or Class that isn't in this Language.
        """
        self._check_inflection_class(inflection_class)
        value_ids = self._check_rule_values(inflection_class, values)
        action = self._affix_action(affix, condition, "Inflection")
        return self._insert_inflection_rule(inflection_class, value_ids, action, index)

    def edit_inflection_rule(self, rule: InflectionRule, values: Iterable[Value] | None=None, affix: Entry | None=None):
        """Change which Values a rule marks, which Affix it attaches, or both. Its ID and place stay the same.

        Giving a Root change an Affix turns it into an Affix rule.

        :raises KeyError: If the rule, a Value, or the Affix isn't there.
        :raises ValueError: Like add_inflection_rule. The rule isn't changed then.
        """
        inflection_class = self.class_of_rule(rule)
        # First, check everything, so a bad Affix doesn't leave the Values changed.
        value_ids = self._check_rule_values(inflection_class, values) if values is not None else None
        if affix is not None:
            self._check_affix(affix, "Inflection")
        if value_ids is not None:
            rule._value_ids = value_ids
        if affix is not None:
            self.set_affix(rule, affix)

    def set_inflection_condition(self, rule: InflectionRule, condition: Context | None):
        """Set the condition on the sounds next to a rule's Affix. It's set_condition, kept for Inflection rules.

        :raises KeyError: If the rule isn't in this Grammar.
        :raises ValueError: If a Phoneme or Class isn't in this Language. The rule isn't changed then.
        """
        self.class_of_rule(rule)
        self.set_condition(rule, condition)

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

    def rules_marking(self, value: Value) -> list[InflectionRule]:
        """Every Inflection rule that marks a Value, in order."""
        return [r for r in self.inflection_rules if value.id in r.value_ids]

    def rules_attaching(self, affix: Entry) -> list[InflectionRule]:
        """Every Inflection rule that attaches an Affix Entry, in order."""
        return [r for r in self.inflection_rules if not r.is_root_change and r.affix_id == affix.id]

    def paradigm(self, entry: Entry, as_class: InflectionClass | None=None) -> Paradigm:
        """Work out an Entry's Paradigm from the Categories that apply to its Part of Speech and its Inflection Class's rules.

        `as_class` works it out by another of its Part of Speech's Classes instead, as if the Entry were in it, like after an Analogy.

        There's one cell for every combination of Values, in the cross-product order of categories_for.
        An Entry with no Part of Speech, or no Categories that apply, gets one cell with just its Form.
        Each cell runs the rules whose Values it has, in order, so each rule's Affix goes on outside the ones before it.
        Rules that mark the same set of Values fill the same slot, so only the first of them whose condition matches applies.
        Rules marking different Values, like a plural rule and a case rule, or a fused past plural rule and a plural rule, still stack.
        A Root change takes part like any other rule. See _apply_action and _change_root for how each one runs.

        :raises KeyError: If the Entry isn't in this Grammar's Lexicon.
        """
        self._lexicon._check(entry)
        # A Category with no Values yet would make the cross-product empty, so it's left out until it has some.
        categories = [c for c in self.categories_for(self.part_of_speech_of(entry)) if c._values]
        inflection_class = self.inflection_class_of(entry)
        if as_class is not None and inflection_class is not None and as_class.part_of_speech_id == inflection_class.part_of_speech_id:
            inflection_class = as_class
        rules = inflection_class._rules if inflection_class is not None else []
        cells = []
        for values in itertools.product(*(c._values for c in categories)):
            value_ids = {value.id for value in values}
            stem = _Stem.of(entry.form)
            applied = []
            filled: set[frozenset[int]] = set()
            for rule in rules:
                slot = frozenset(rule.value_ids)
                if slot in filled or not value_ids.issuperset(slot):
                    continue
                # A rule that doesn't match leaves the slot open, so a later rule for the same Values gets a turn.
                changed = self._apply_action(rule.morpheme_action, stem)
                if changed is None:
                    continue
                stem = changed
                applied.append(rule)
                filled.add(slot)
            cells.append(ParadigmCell(tuple(values), stem.form, tuple(applied)))
        return Paradigm(entry, categories, self._with_irregular_forms(entry, cells))

    def add_root_change_rule(self, inflection_class: InflectionClass, values: Iterable[Value], change_from: Phoneme | str,
                             change_to: Phoneme | str | None, index: int | None=None, condition: Context | None=None) -> InflectionRule:
        """Add a rule that changes a sound in the Root for cells with all of `values`, like i → a / _ ŋ for sing and sang.

        `change_from` and `change_to` are Phonemes or their IPA symbols, and a `change_to` of None deletes the sound.
        The condition is the A_B, where the _ is the sound that changes. See _change_root for how it applies.

        :raises KeyError: If the Class or a Value isn't in this Grammar.
        :raises ValueError: Like add_inflection_rule for the Values and condition, or if a Phoneme isn't in this Language,
            or the change doesn't change anything.
        """
        self._check_inflection_class(inflection_class)
        value_ids = self._check_rule_values(inflection_class, values)
        action = self._root_change_action(change_from, change_to, condition)
        return self._insert_inflection_rule(inflection_class, value_ids, action, index)

    def _insert_inflection_rule(self, inflection_class: InflectionClass, value_ids: tuple[int, ...], action: MorphemeAction,
                                index: int | None) -> InflectionRule:
        rule = InflectionRule(self._new_id(), inflection_class.id, value_ids, action)
        rules = inflection_class._rules
        rules.insert(len(rules) if index is None else max(0, min(index, len(rules))), rule)
        return rule

    # Morpheme actions, which Inflection and Derivation rules share.
    # How an Affix attaches and how a Root change applies only live here, so new kinds of Affix only change this part.

    def can_attach(self, affix: Entry | None) -> bool:
        """Check a Morpheme action can attach an Entry right now, which is any Affix.

        An infix can be attached even without an Infix Position, and a circumfix without a split, but then they never fit a Form. See _place_affix.
        """
        return affix is not None and affix.is_affix

    def affix_of(self, rule: InflectionRule | DerivationRule) -> Entry | None:
        """Get the Affix Entry a rule attaches, or None if it isn't in the Lexicon or the rule is a Root change."""
        if rule.is_root_change:
            return None
        return self._lexicon.get(rule.affix_id)

    def set_affix(self, rule: InflectionRule | DerivationRule, affix: Entry):
        """Make a rule attach `affix`, keeping its condition. A Root change turns into an Affix rule.

        :raises KeyError: If the rule isn't in this Grammar, or the Affix isn't in the Lexicon.
        :raises ValueError: If `affix` isn't an Affix. The rule isn't changed then.
        """
        kind = self._check_morpheme_rule(rule)
        self._check_affix(affix, kind)
        rule._morpheme_action = MorphemeAction.affix(affix.id, rule.condition)

    def set_root_change(self, rule: InflectionRule | DerivationRule, change_from: Phoneme | str, change_to: Phoneme | str | None):
        """Make a rule change `change_from` into `change_to` in the Root, keeping its condition. An Affix rule turns into a Root change.

        :raises KeyError: If the rule isn't in this Grammar.
        :raises ValueError: Like add_root_change_rule. The rule isn't changed then.
        """
        self._check_morpheme_rule(rule)
        source, target = self._check_root_change(change_from, change_to)
        rule._morpheme_action = MorphemeAction.root_change(source, target, rule.condition)

    def set_condition(self, rule: InflectionRule | DerivationRule, condition: Context | None):
        """Set a rule's condition, like Context(vowel_class, None) for after a vowel. None takes it off.

        Each side can be a Phoneme, a Phoneme Class, WORD_BOUNDARY, or None for anything.
        For an Affix the _ is where it goes, and for a Root change it's the sound that changes.

        :raises KeyError: If the rule isn't in this Grammar.
        :raises ValueError: If a Phoneme or Class isn't in this Language. The rule isn't changed then.
        """
        self._check_morpheme_rule(rule)
        condition = check_context(condition, self._inventory, self._classes)
        rule._morpheme_action = dataclasses.replace(rule.morpheme_action, condition=condition)

    def condition_is_live(self, rule: InflectionRule | DerivationRule) -> bool:
        """Check the Phonemes and Classes a rule's condition names are still in the Language.

        A rule whose condition lost one never applies, the same as an Allophone Rule.
        """
        return context_exists(rule.condition, self._inventory, self._classes)

    def rule_is_live(self, rule: InflectionRule | DerivationRule) -> bool:
        """Check every Phoneme and Class a rule names, in its condition and its Root change, is still in the Language.

        A rule that lost one never applies, and isn't saved.
        """
        return self.action_is_live(rule.morpheme_action)

    def action_is_live(self, action: MorphemeAction) -> bool:
        """Check every Phoneme and Class a Morpheme action names is still in the Language."""
        if not context_exists(action.condition, self._inventory, self._classes):
            return False
        return all(side_exists(p, self._inventory, self._classes) for p in (action.change_from, action.change_to) if p is not None)

    def _affix_action(self, affix: Entry, condition: Context | None, kind: str) -> MorphemeAction:
        # Check an Affix action before a rule gets it. The `kind` of rule goes in the error message.
        self._check_affix(affix, kind)
        return MorphemeAction.affix(affix.id, check_context(condition, self._inventory, self._classes))

    def _root_change_action(self, change_from: Phoneme | str, change_to: Phoneme | str | None, condition: Context | None) -> MorphemeAction:
        source, target = self._check_root_change(change_from, change_to)
        return MorphemeAction.root_change(source, target, check_context(condition, self._inventory, self._classes))

    def _check_morpheme_rule(self, rule: InflectionRule | DerivationRule) -> str:
        # Check the rule is in this Grammar, and say what kind it is for error messages.
        if isinstance(rule, InflectionRule):
            self.class_of_rule(rule)
            return "Inflection"
        self._check_derivation_rule(rule)
        return "Derivation"

    def _apply_action(self, action: MorphemeAction, stem: "_Stem") -> "_Stem | None":
        """Run a Morpheme action on the Form built so far. Gives the new stem, or None if the action doesn't apply to it.

        An Affix doesn't apply when it isn't an Affix we can attach anymore, or it doesn't fit the Form. See _place_affix.
        A Root change doesn't apply when it matches nowhere in the Root. See _change_root.
        Either one doesn't apply if it names a Phoneme or Class that's gone.
        """
        if not self.action_is_live(action):
            return None
        if action.is_root_change:
            return self._change_root(action, stem)
        # NOTE: the Affix can be made a Root or a word in the Entry editor after the rule was made, so we skip it then.
        affix = self._lexicon.get(action.affix_id)
        if affix is None or not self.can_attach(affix):
            return None
        return self._place_affix(affix, action.condition, stem)

    def _place_affix(self, affix: Entry, condition: Context, stem: "_Stem") -> "_Stem | None":
        """Put an Affix into the Form built so far. Gives the new stem, or None if it has nowhere to go or its condition doesn't match there.

        Affix types only differ in where they go, so each one is a case here, and the rest is shared.
        """
        sounds = stem.form.phonemes
        # A circumfix goes on both ends, so it's two Affixes at once. See _place_circumfix.
        if affix.affix_type is AffixType.CIRCUMFIX:
            return self._place_circumfix(affix, condition, stem)
        # First, find the spot the Affix goes, which is the _ of its condition.
        # A prefix goes on the front, a suffix on the end, and an infix inside the Root, by its Infix Position.
        match affix.affix_type:
            case AffixType.PREFIX:
                spot = 0
            case AffixType.SUFFIX:
                spot = len(sounds)
            case AffixType.INFIX:
                spot = self._infix_spot(affix, stem)
            case _:
                spot = None
        # Now check the condition there. We check the Form built so far, since that's what the Affix ends up next to.
        if spot is None or not condition.matches(sounds, spot):
            return None
        # Then put it in, and keep track of where the Root is, so later Root changes still know which sounds are its own.
        # Anything put in front of the Root pushes it along, and an infix inside it makes it longer.
        # TODO: that counts an infix's sounds as the Root's, so a later Root change can change them. A _Stem would need gaps to fix that.
        added = len(affix.form.phonemes)
        form = Form(sounds[:spot] + affix.form.phonemes + sounds[spot:])
        if spot <= stem.root_start:
            return _Stem(form, stem.root_start + added, stem.root_end + added)
        if spot < stem.root_end:
            return _Stem(form, stem.root_start, stem.root_end + added)
        return _Stem(form, stem.root_start, stem.root_end)

    def _place_circumfix(self, affix: Entry, condition: Context, stem: "_Stem") -> "_Stem | None":
        """Wrap the Form built so far in a circumfix's two parts, like ge- and -t around spiel. None if it isn't split or its condition doesn't match.

        The condition is checked at both edges, each side at the part it's next to inside the Form:
        the before side just before the back part, so on the Form's last sounds, and the after side just after the front part, on its first sounds.
        So t _ only wraps Forms that end in /t/, and _ Vowel only ones that start with a vowel.
        The other side of each part is the edge of the word, so checking the condition there would never say anything useful.
        """
        parts = affix.circumfix_parts
        if parts is None:
            return None
        front, back = parts[0].phonemes, parts[1].phonemes
        sounds = stem.form.phonemes
        if not Context(condition.before, None).matches(sounds, len(sounds)) or not Context(None, condition.after).matches(sounds, 0):
            return None
        # The front part pushes the Root along, the same as a prefix, and the back part goes after it, like a suffix.
        return _Stem(Form(front + sounds + back), stem.root_start + len(front), stem.root_end + len(front))

    def _infix_spot(self, affix: Entry, stem: "_Stem") -> int | None:
        # Find where an infix goes in the Root, like after its first Consonant. It's None with no position or no sound to go by.
        position = affix.infix_position
        phoneme_class = self.infix_class_of(affix)
        if position is None or phoneme_class is None:
            return None
        sounds = stem.form.phonemes
        matches = [i for i in range(stem.root_start, stem.root_end) if sounds[i] in phoneme_class]
        if not matches:
            return None
        index = matches[0] if position.edge in (InfixEdge.AFTER_FIRST, InfixEdge.BEFORE_FIRST) else matches[-1]
        return index + 1 if position.edge in (InfixEdge.AFTER_FIRST, InfixEdge.AFTER_LAST) else index

    # Infix positions, which say where an infix Affix Entry goes into the Root.

    def set_infix_position(self, entry: Entry, edge: InfixEdge | None, phoneme_class: PhonemeClass | None=None):
        """Say where an infix goes into the Root, like InfixEdge.AFTER_FIRST and the Consonant Class. An edge of None takes it off.

        A Form with no sound in the Class has nowhere to put the infix, so a rule attaching it doesn't apply there.

        :raises KeyError: If the Entry isn't in the Lexicon.
        :raises ValueError: If the Entry isn't an infix Affix, the Class is missing, or it isn't in this Language.
        """
        self._lexicon._check(entry)
        if edge is None:
            self._lexicon._set_infix_position(entry, None)
            return
        if entry.affix_type is not AffixType.INFIX:
            raise ValueError(f"/{entry.form}/ isn't an infix, so it can't have an Infix Position")
        if phoneme_class is None:
            raise ValueError("An Infix Position needs a Phoneme Class to go by, like Consonant")
        if not any(c is phoneme_class for c in self._classes):
            raise ValueError(f"The Phoneme Class {phoneme_class.name} isn't in this Language")
        self._lexicon._set_infix_position(entry, InfixPosition(InfixEdge(edge), phoneme_class.id))

    def infix_class_of(self, entry: Entry) -> PhonemeClass | None:
        """Get the Phoneme Class an infix's position goes by, or None if it has no position or the Class was removed."""
        position = entry.infix_position
        if position is None:
            return None
        return next((c for c in self._classes if c.id == position.phoneme_class_id), None)

    def infix_position_text(self, entry: Entry) -> str:
        """Write where an infix goes, like "after the first Consonant". It's empty if the Entry has no Infix Position."""
        position = entry.infix_position
        if position is None:
            return ""
        phoneme_class = self.infix_class_of(entry)
        return f"{position.edge} {phoneme_class.name if phoneme_class is not None else '(removed Class)'}"

    def _check_root_change(self, change_from: Phoneme | str, change_to: Phoneme | str | None) -> tuple[Phoneme, Phoneme | None]:
        # TODO: let X and Y be Phoneme Classes that map onto each other, like front vowels to back ones.
        source = check_phoneme(change_from, self._inventory)
        target = check_phoneme(change_to, self._inventory) if change_to is not None else None
        if target == source:
            raise ValueError(f"/{source.symbol}/ → /{source.symbol}/ doesn't change anything")
        return source, target

    def _change_root(self, action: MorphemeAction, stem: "_Stem") -> "_Stem | None":
        """Run a Root change on the Form built so far. Gives the new stem, or None if it didn't match.

        We decided three things here:
        - It changes every match in the Root at once, like a Sound Change, so a Root with two of X gets both changed.
          The matches and their contexts are all found in the Form as it was, so one change can't set up or block another.
        - Only the Root's sounds change, but the context reads the whole Form built so far.
          That way a suffix put on by an earlier rule can trigger it, like umlaut, but the suffix's own sounds never change.
        - It only fills its slot when it matches somewhere. If it doesn't, a later rule for the same Values gets a turn,
          so i → a / _ ŋ and then a plain -d suffix gives sang and walked, the same as two shapes of an Affix.
        """
        if action.change_from is None:
            return None
        # This is the same rewrite step Sound Changes run, held to the Root's sounds.
        replacement = () if action.change_to is None else (action.change_to.symbol,)
        changed, spots = rewrite(stem.form.phonemes, (action.change_from,), replacement, action.condition, stem.root_start, stem.root_end)
        if not spots:
            return None
        # Dropping X makes the Root shorter by one for each match.
        return _Stem(Form(changed), stem.root_start, stem.root_end - (len(spots) if action.change_to is None else 0))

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

    def _check_affix(self, affix: Entry, kind: str):
        # Inflection and Derivation rules attach Affixes the same way, so they share this check, with their own `kind` in the message.
        self._lexicon._check(affix)
        if not affix.is_affix:
            raise ValueError(f"/{affix.form}/ isn't an Affix, so a {kind} rule can't attach it")

    def _remove_rules_marking(self, value: Value):
        for inflection_class in self._inflection_classes.values():
            inflection_class._rules = [r for r in inflection_class._rules if value.id not in r.value_ids]

    def _on_entry_removed(self, entry: Entry):
        for inflection_class in self._inflection_classes.values():
            inflection_class._rules = [r for r in inflection_class._rules if r.is_root_change or r.affix_id != entry.id]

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

    def add_derivation_rule(self, source: PartOfSpeech, target: PartOfSpeech, affix: Entry, condition: Context | None=None) -> DerivationRule:
        """Add a rule that derives a `target` Entry from a `source` one by attaching `affix`.

        With a `condition`, the rule only fits Entries whose Form has those sounds next to where the Affix goes, like Vowel _.

        :raises KeyError: If a Part of Speech isn't in this Grammar, or the Affix isn't in the Lexicon.
        :raises ValueError: If `affix` isn't an Affix, or the condition names a Phoneme or Class that isn't in this Language.
        """
        self._check(source)
        self._check(target)
        return self._append_derivation_rule(source, target, self._affix_action(affix, condition, "Derivation"))

    def add_root_change_derivation_rule(self, source: PartOfSpeech, target: PartOfSpeech, change_from: Phoneme | str,
                                        change_to: Phoneme | str | None, condition: Context | None=None) -> DerivationRule:
        """Add a rule that derives a `target` Entry from a `source` one by changing a sound, like i → o for sing and song.

        It works like add_root_change_rule, with the source Entry's whole Form as the Root. See derive for what the new Entry gets.

        :raises KeyError: If a Part of Speech isn't in this Grammar.
        :raises ValueError: If a Phoneme or Class isn't in this Language, or the change doesn't change anything.
        """
        self._check(source)
        self._check(target)
        return self._append_derivation_rule(source, target, self._root_change_action(change_from, change_to, condition))

    def _append_derivation_rule(self, source: PartOfSpeech, target: PartOfSpeech, action: MorphemeAction) -> DerivationRule:
        rule = DerivationRule(self._new_id(), source.id, target.id, action)
        self._derivation_rules.append(rule)
        return rule

    def edit_derivation_rule(self, rule: DerivationRule, source: PartOfSpeech | None=None, target: PartOfSpeech | None=None, affix: Entry | None=None):
        """Change a Derivation rule's source, target, Affix, or any of them. Its ID stays the same.

        Giving a Root change an Affix turns it into an Affix rule. Use set_root_change and set_condition for the rest of its action.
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
            self.set_affix(rule, affix)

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
        return [r for r in self._derivation_rules if not r.is_root_change and r.affix_id == affix.id]

    def derived_form(self, entry: Entry, rule: DerivationRule) -> Form:
        """Work out the Form `derive` would give, without adding anything.

        :raises KeyError: If the Entry or the rule isn't there.
        :raises ValueError: Like derive.
        """
        return self._check_derivation(entry, rule)

    def derived_morphemes(self, entry: Entry, rule: DerivationRule) -> list[Entry]:
        """Work out the Morphemes `derive` would give, without adding anything. Empty when `entry` is a plain word with none.

        :raises KeyError: If the Entry or the rule isn't there.
        :raises ValueError: Like derive.
        """
        self._check_derivation(entry, rule)
        stem = [entry] if entry.is_morpheme else self._lexicon.morphemes_of(entry)
        affix = self.affix_of(rule)
        # A Root change doesn't add a Morpheme, so the new Entry is built from the same ones as its source.
        if not stem or affix is None:
            return stem
        # An infix goes after the Morphemes it's put into, which is how a Morpheme breakdown lists it, like sulat + <um>.
        # A circumfix goes after the Morphemes it wraps the same way, like spiel + ge-…-t.
        return [affix, *stem] if affix.affix_type is AffixType.PREFIX else [*stem, affix]

    def derive(self, entry: Entry, rule: DerivationRule, glosses: Iterable[str] | None=None) -> Entry:
        """Apply a Derivation rule to an Entry, adding a new Entry to the Lexicon and returning it.

        The new Entry gets the Form the rule's Morpheme action makes, the rule's target Part of Speech, and `glosses` for its first Definition.
        Without `glosses` it gets a blank Definition to fill in later.
        It links back to `entry` and the rule, but it's a normal Entry, so editing it never touches the source.

        For an Affix action, its Morphemes are the source's Morphemes plus the Affix, or the source itself plus the Affix if it's a Root or Affix.
        A Root change adds no Morpheme, so the new Entry gets the changed Form but the same Morphemes as its source,
        or the source itself if it's a Root. That way /soŋ/ from /siŋ/ is still built from the Root sing.
        The change runs over the source's whole Form, since a derived word's Morphemes don't say where its Root is in the Form.
        A plain word with no Morphemes can't be a Morpheme, so then the new Entry has no Morpheme breakdown, only the link.
        Make the source a Root first to get one.

        :raises KeyError: If the Entry or the rule isn't there.
        :raises ValueError: If the Entry doesn't have the rule's source Part of Speech, has no Form yet,
            or the Affix was made a Root or word since, if the rule's condition doesn't fit the Entry's Form, or a Root change
            finds nothing to change, if the rule names a Phoneme or Class that's gone, or if `glosses` is given but has no Gloss in it.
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

    def _check_derivation(self, entry: Entry, rule: DerivationRule) -> Form:
        # Check the Entry can take the rule, and return the Form the rule makes from it.
        self._lexicon._check(entry)
        self._check_derivation_rule(rule)
        source = self.source_of(rule)
        if entry.part_of_speech_id != source.id:
            raise ValueError(f"/{entry.form}/ isn't a {source.name}, so this rule can't derive from it")
        if entry.is_unfinished:
            raise ValueError("The Entry needs a Form before you can derive from it")
        if not self.rule_is_live(rule):
            raise ValueError("This rule names a Phoneme or Phoneme Class that isn't in the Language anymore, so it can't be used")
        affix = self.affix_of(rule)
        if not rule.is_root_change:
            # The Affix can't be missing, since removing it removes the rule, but it can have been made a Root or word since.
            assert affix is not None
            self._check_affix(affix, "Derivation")
        # Now run the action. Unlike Inflection there's no later rule to fall back on, since the user picked this one,
        # so not matching is an error instead of making an Entry the rule doesn't describe.
        changed = self._apply_action(rule.morpheme_action, _Stem.of(entry.form))
        if changed is not None:
            return changed.form
        if rule.is_root_change:
            assert rule.change_from is not None
            where = "" if rule.condition.is_empty else f" in {rule.condition}"
            raise ValueError(f"/{entry.form}/ has no /{rule.change_from.symbol}/{where}, so this rule has nothing to change")
        assert affix is not None
        if affix.affix_type is AffixType.INFIX and self._infix_spot(affix, _Stem.of(entry.form)) is None:
            where = self.infix_position_text(affix)
            why = f"which goes {where}" if where else "since it has no Infix Position yet"
            raise ValueError(f"/{entry.form}/ has nowhere to put the infix <{affix.form}>, {why}")
        if affix.affix_type is AffixType.CIRCUMFIX and affix.circumfix_split is None:
            raise ValueError(f"The circumfix /{affix.form}/ isn't split into a front and back part yet, so it can't be attached")
        raise ValueError(f"/{entry.form}/ doesn't fit this rule's condition, {rule.condition}, so it can't derive from it")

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

    @property
    def irregular_forms(self) -> list[IrregularForm]:
        """Every Irregular Form, for every Entry, in the order they were added."""
        return list(self._irregular_forms.values())

    def irregular_forms_of(self, entry: Entry) -> list[IrregularForm]:
        """Get an Entry's Irregular Forms, in the order they were added.

        This includes ones whose Values don't match a cell of its Paradigm right now, see orphaned_irregular_forms.
        """
        return [f for f in self._irregular_forms.values() if f.entry_id == entry.id]

    def orphaned_irregular_forms(self, entry: Entry) -> list[IrregularForm]:
        """Get an Entry's Irregular Forms whose Values don't match any cell of its Paradigm right now.

        That happens when a Category is linked or unlinked, or gets its first Value, or the Entry's Part of Speech changes.
        They're kept, and show again once their Values make a cell again.

        :raises KeyError: If the Entry isn't in this Grammar's Lexicon.
        """
        keys = {frozenset(cell.value_ids) for cell in self.paradigm(entry)}
        return [f for f in self.irregular_forms_of(entry) if frozenset(f.value_ids) not in keys]

    def get_irregular_form(self, entry: Entry, values: Iterable["Value | int"]) -> IrregularForm | None:
        """Get an Entry's Irregular Form for a set of Values, given as Values or their IDs, in any order."""
        return self._irregular_forms.get((entry.id, _value_key(values)))

    def irregular_forms_from(self, root: Entry) -> list[IrregularForm]:
        """Every Suppletion that comes from a Root Entry, in order."""
        return [f for f in self._irregular_forms.values() if f.suppletion_root_id == root.id]

    def suppletion_root_of(self, irregular: IrregularForm) -> Entry | None:
        """Get the Root Entry a Suppletion comes from, or None if it isn't one."""
        if irregular.suppletion_root_id is None:
            return None
        return self._lexicon.get(irregular.suppletion_root_id)

    def irregular_forms_with(self, value: Value) -> list[IrregularForm]:
        """Every Irregular Form for a cell with a Value, in order."""
        return [f for f in self._irregular_forms.values() if value.id in f.value_ids]

    def suppletion_roots_for(self, entry: Entry) -> list[Entry]:
        """The Root Entries an Entry's Suppletion could come from, which is every Root in the Lexicon but the Entry itself."""
        return [root for root in self._lexicon.with_role(MorphemeRole.ROOT) if root.id != entry.id]

    def set_irregular_form(self, entry: Entry, values: Iterable["Value | int"], form: Form | str, suppletion_root: Entry | None=None) -> IrregularForm:
        """Give one cell of an Entry's Paradigm an Irregular Form, which it shows instead of what the rules make.

        With a `suppletion_root` it's Suppletion from that Root, otherwise it's hand-made.
        Setting a cell that already has one changes it, keeping its ID.
        A Form given as a string is split with Form.parse.

        :raises KeyError: If the Entry or the Root isn't in the Lexicon, or no cell of the Entry's Paradigm has exactly those Values.
        :raises ValueError: If the Form is empty, or `suppletion_root` isn't a Root or is the Entry itself.
        """
        # First, check the cell is really there, so we never store one that's orphaned from the start.
        cell = self.paradigm(entry).cell(values)
        if isinstance(form, str):
            form = Form.parse(form)
        if not form.phonemes:
            raise ValueError("An Irregular Form needs a Form")
        origin = IrregularOrigin.HAND_MADE
        if suppletion_root is not None:
            self._lexicon._check(suppletion_root)
            if suppletion_root.id == entry.id:
                raise ValueError("Suppletion has to come from a different Root than the Entry itself")
            if not suppletion_root.is_root:
                raise ValueError(f"/{suppletion_root.form}/ isn't a Root, so Suppletion can't come from it")
            origin = IrregularOrigin.SUPPLETION
        # Then change the one that's there, or add a new one.
        key = (entry.id, frozenset(cell.value_ids))
        irregular = self._irregular_forms.get(key)
        if irregular is None:
            irregular = IrregularForm(self._new_id(), entry.id, cell.value_ids, form)
            self._irregular_forms[key] = irregular
        irregular._form = form
        irregular._origin = origin
        irregular._suppletion_root_id = suppletion_root.id if suppletion_root is not None else None
        return irregular

    def clear_irregular_form(self, entry: Entry, values: Iterable["Value | int"]):
        """Clear an Entry's Irregular Form for a set of Values, so the cell goes back to what the rules make.

        Clearing a cell that doesn't have one does nothing. The Irregular Form's ID is never handed out again.
        """
        self._irregular_forms.pop((entry.id, _value_key(values)), None)

    def _with_irregular_forms(self, entry: Entry, cells: list[ParadigmCell]) -> list[ParadigmCell]:
        # Swap the Entry's Irregular Forms in over the regular cells. The rules didn't build those Forms, so they're dropped.
        result = []
        for cell in cells:
            irregular = self._irregular_forms.get((entry.id, frozenset(cell.value_ids)))
            if irregular is not None:
                cell = dataclasses.replace(cell, form=irregular.form, rules=(), irregular=irregular, regular_form=cell.form)
            result.append(cell)
        return result

    def _remove_irregular_forms_with(self, value: Value):
        for key, irregular in list(self._irregular_forms.items()):
            if value.id in irregular.value_ids:
                del self._irregular_forms[key]

    def _on_entry_removed_irregular(self, entry: Entry):
        # The Entry's own Irregular Forms go with it.
        # A Suppletion from it keeps its Form, since that's the user's work, but turns hand-made with nothing to point at.
        for key, irregular in list(self._irregular_forms.items()):
            if irregular.entry_id == entry.id:
                del self._irregular_forms[key]
            elif irregular.suppletion_root_id == entry.id:
                irregular._origin = IrregularOrigin.HAND_MADE
                irregular._suppletion_root_id = None

    def _add_recalculated_form(self, entry: Entry, value_ids: Iterable[int], form: Form) -> IrregularForm:
        # Only Recalculation makes these, and it's already checked the cell is in the Paradigm and has no other Irregular Form.
        irregular = IrregularForm(self._new_id(), entry.id, value_ids, form, IrregularOrigin.RECALCULATION)
        self._irregular_forms[(entry.id, frozenset(irregular.value_ids))] = irregular
        return irregular

    def _restore_irregular_form(self, irregular: IrregularForm):
        # Put back an Irregular Form loaded from a file, keeping its ID.
        self._irregular_forms[(irregular.entry_id, frozenset(irregular.value_ids))] = irregular

def _value_key(values: Iterable["Value | int"]) -> frozenset[int]:
    return frozenset(v if isinstance(v, int) else v.id for v in values)

def root_change_notation(rule: InflectionRule | DerivationRule) -> str:
    """Write a Root change like i → a / _ ŋ, with ∅ for a deletion. The context is left off when it matches anywhere."""
    source = rule.change_from.symbol if rule.change_from is not None else "?"
    target = rule.change_to.symbol if rule.change_to is not None else "∅"
    text = f"{source} → {target}"
    if rule.condition.is_empty:
        return text
    return f"{text} / {rule.condition}"

@dataclass(frozen=True)
class _Stem:
    """The Form built so far, and where its Root is in it, as form[root_start:root_end]."""
    form: Form
    root_start: int
    root_end: int

    @classmethod
    def of(cls, form: Form) -> "_Stem":
        # Before anything's attached, the whole Form is the Root.
        return cls(form, 0, len(form.phonemes))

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

__all__ = ["DEFAULT_CLASS_NAME", "DerivationRule", "Grammar", "GrammarOrigin", "GrammaticalCategory", "InflectionAction",
           "InflectionClass", "InflectionRule", "IrregularForm", "IrregularOrigin", "MorphemeAction", "MorphologicalType", "Paradigm",
           "ParadigmCell", "PartOfSpeech", "Value", "WordOrder", "root_change_notation"]
