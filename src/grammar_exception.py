# grammar_exception.py
#
# Grammar Exceptions: hand edits to a daughter's inherited Grammar, kept on the Descent link so they survive Recalculation (ADR 0005).
# They're the Grammar's side of Exceptions, next to EntryException in descent_exception.py.
# The Descent module makes, applies, and removes them. This module only holds what they are, and what a Grammar's records hold.
# NOTE: "Exception" here is the glossary term, not a Python error.

from dataclasses import dataclass, fields, replace
from enum import IntEnum

from grammar import Grammar, GrammarOrigin, InflectionAction, InflectionRule
from phonology import Phoneme
from sound_context import Context

class GrammarRecordKind(IntEnum):
    """Which part of a Grammar a Grammar Exception is for. The values match the file format's, and 0 is never used."""
    PART_OF_SPEECH = 1
    CATEGORY = 2
    VALUE = 3
    INFLECTION_CLASS = 4
    INFLECTION_RULE = 5
    # The Language-wide settings. There's one of each, so their Exceptions have no record.
    WORD_ORDER = 6
    MORPHOLOGICAL_TYPE = 7

# The settings, which aren't records.
SETTINGS = (GrammarRecordKind.WORD_ORDER, GrammarRecordKind.MORPHOLOGICAL_TYPE)

@dataclass(frozen=True)
class RuleContent:
    """What an Inflection rule does, in the daughter's own terms: its Values, its Affix Entry (0 for a Root change), condition, and Root change."""
    value_ids: tuple[int, ...]
    affix_id: int
    condition: Context
    action: InflectionAction = InflectionAction.AFFIX
    change_from: Phoneme | None = None
    change_to: Phoneme | None = None

    def __post_init__(self):
        # The Values' order doesn't matter, since a rule marks the cells that have all of them.
        object.__setattr__(self, "value_ids", tuple(sorted(set(self.value_ids))))

    @classmethod
    def of(cls, rule: InflectionRule) -> "RuleContent":
        return cls(rule.value_ids, rule.affix_id, rule.condition, rule.action, rule.change_from, rule.change_to)

@dataclass(frozen=True)
class RecordContent:
    """The parts of one Grammar record, or one setting, that Recalculation makes and a Grammar Exception can keep.

    Only the parts its kind has are set: a name for a Part of Speech, Category, Value, or Inflection Class, an abbreviation for a Value,
    the Parts of Speech for a Category (by ID, lowest first), the rule for an Inflection rule, and the setting for Word Order or Morphological Type.
    """
    kind: GrammarRecordKind
    name: str | None = None
    abbreviation: str | None = None
    part_of_speech_ids: tuple[int, ...] | None = None
    rule: RuleContent | None = None
    setting: int | None = None

# The parts a Grammar Exception can keep, by name. They're the same on RecordContent and GrammarException.
KEPT_PARTS = ("name", "abbreviation", "part_of_speech_ids", "rule", "setting")

@dataclass(frozen=True)
class GrammarException:
    """A Grammar Exception: a hand edit to one inherited Grammar record in a daughter, or to its Word Order or Morphological Type, kept through Recalculation.

    It's kept on the Descent link that carries the Grammar, by what the record is computed from (`source_id` and `part`, see GrammarOrigin),
    so it still holds when the record itself is gone: a `removed` one says the daughter doesn't have that record, so Recalculation leaves it out.
    Otherwise it keeps the parts it holds, and a part it doesn't hold (None) still comes from the parent.
    The settings have no record, so their `source_id` is 0. It keeps its ID when it's edited again.
    """
    id: int
    descent_id: int
    kind: GrammarRecordKind
    source_id: int = 0
    part: int = 0
    removed: bool = False
    name: str | None = None
    abbreviation: str | None = None
    part_of_speech_ids: tuple[int, ...] | None = None
    rule: RuleContent | None = None
    setting: int | None = None

    def __post_init__(self):
        if not self.removed and all(getattr(self, part) is None for part in KEPT_PARTS):
            raise ValueError("A Grammar Exception has to keep something, or say the record is removed")
        if self.removed and self.kind in SETTINGS:
            raise ValueError("Word Order and Morphological Type can't be removed")

    @property
    def key(self) -> tuple[GrammarRecordKind, int, int]:
        """Which computed record it's for, on its link."""
        return (self.kind, self.source_id, self.part)

    @property
    def kept_parts(self) -> list[str]:
        """The names of the parts it keeps, like ["name"]."""
        return [part for part in KEPT_PARTS if getattr(self, part) is not None]

    def apply(self, computed: RecordContent) -> RecordContent:
        """Put the hand edit on what the link's Changes made, keeping the parts it doesn't hold."""
        return replace(computed, **{part: getattr(self, part) for part in self.kept_parts})

    def _with(self, **parts) -> "GrammarException":
        return replace(self, **parts)

def record_content(grammar: Grammar, kind: GrammarRecordKind, record) -> RecordContent:
    """What a Grammar record, or a setting (with record None), holds now."""
    match kind:
        case GrammarRecordKind.PART_OF_SPEECH | GrammarRecordKind.INFLECTION_CLASS:
            return RecordContent(kind, name=record.name)
        case GrammarRecordKind.CATEGORY:
            return RecordContent(kind, name=record.name, part_of_speech_ids=tuple(sorted(record.part_of_speech_ids)))
        case GrammarRecordKind.VALUE:
            return RecordContent(kind, name=record.name, abbreviation=record.abbreviation)
        case GrammarRecordKind.INFLECTION_RULE:
            return RecordContent(kind, rule=RuleContent.of(record))
        case GrammarRecordKind.WORD_ORDER:
            return RecordContent(kind, setting=int(grammar.word_order))
        case GrammarRecordKind.MORPHOLOGICAL_TYPE:
            return RecordContent(kind, setting=int(grammar.morphological_type))
    raise ValueError(f"Unknown Grammar record kind {kind}")

@dataclass(frozen=True)
class SnapshotRecord:
    """One record in a GrammarContent: where it came from, what holds it (a Category for a Value, a Class for a rule), and what it holds."""
    origin: GrammarOrigin | None
    container_id: int | None
    content: RecordContent

@dataclass(frozen=True)
class GrammarContent:
    """What a whole Grammar holds at one moment, record by record. Take one before editing a daughter's Grammar and hand it to Descents.keep_grammar_edits after.

    `records` is by kind and record ID, and the settings have ID 0.
    """
    records: dict[tuple[GrammarRecordKind, int], SnapshotRecord]

    @classmethod
    def of(cls, grammar: Grammar) -> "GrammarContent":
        records: dict[tuple[GrammarRecordKind, int], SnapshotRecord] = {}
        def add(kind: GrammarRecordKind, record, container_id: int | None=None):
            records[(kind, record.id)] = SnapshotRecord(record.origin, container_id, record_content(grammar, kind, record))
        for part_of_speech in grammar.parts_of_speech:
            add(GrammarRecordKind.PART_OF_SPEECH, part_of_speech)
        for category in grammar.categories:
            add(GrammarRecordKind.CATEGORY, category)
            for value in category.values:
                add(GrammarRecordKind.VALUE, value, category.id)
        for inflection_class in grammar.inflection_classes:
            add(GrammarRecordKind.INFLECTION_CLASS, inflection_class, inflection_class.part_of_speech_id)
            for rule in inflection_class.rules:
                add(GrammarRecordKind.INFLECTION_RULE, rule, inflection_class.id)
        for kind in SETTINGS:
            records[(kind, 0)] = SnapshotRecord(None, None, record_content(grammar, kind, None))
        return cls(records)

    def __eq__(self, other) -> bool:
        return isinstance(other, GrammarContent) and self.records == other.records

    __hash__ = None  # pyright: ignore[reportAssignmentType]  It holds a dict, so it can't be hashed.

def content_parts(content: RecordContent) -> dict[str, object]:
    """The parts a RecordContent has for its kind, by name, leaving out the kind."""
    return {f.name: getattr(content, f.name) for f in fields(content) if f.name != "kind" and getattr(content, f.name) is not None}

__all__ = ["KEPT_PARTS", "SETTINGS", "GrammarContent", "GrammarException", "GrammarRecordKind", "RecordContent", "RuleContent", "SnapshotRecord",
           "content_parts", "record_content"]
