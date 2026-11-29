# inherited_grammar.py
#
# How Recalculation builds a daughter's inherited Grammar from the Grammar draft its first Descent link makes (ADR 0005).
# Each inherited record remembers where it came from (grammar.GrammarOrigin), so the daughter keeps the same record, and its ID,
# from one Recalculation to the next, the same way inherited Entries keep theirs. Grammar Exceptions put hand edits back on top.
# The Descent module calls these. Nothing here touches the parent.

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

from grammar import (Grammar, GrammarOrigin, GrammaticalCategory, InflectionClass, InflectionRule, MorphemeAction, MorphologicalType, PartOfSpeech, Value,
                     WordOrder)
from grammar_draft import CategoryDraft, DraftKey, GrammarDraft, InflectionClassDraft, PartOfSpeechDraft, RuleDraft, ValueDraft
from grammar_exception import (KEPT_PARTS, GrammarContent, GrammarException, GrammarRecordKind, RecordContent, RuleContent, SnapshotRecord,
                               record_content)
from lexicon import Entry
from phoneme_classes import PhonemeClass
from phonology import Phoneme
from sound_context import Context, ContextSide

# Any record a daughter can inherit.
GrammarRecord = PartOfSpeech | GrammaticalCategory | Value | InflectionClass | InflectionRule

# The daughter's inherited Entry for one of the parent's Entries, by the parent Entry's ID, or None if it doesn't have one.
# The daughter's Entry for a drafted rule's Affix: the one inherited from the parent's Affix, or the one a Change made (RuleDraft.affix_made_by).
AffixLookup = Callable[[RuleDraft], Entry | None]

# A Grammar Exception's key: the kind, and what the record is computed from.
ExceptionKey = tuple[GrammarRecordKind, int, int]

@dataclass(frozen=True)
class GrammarChanges:
    """What one Recalculation did to a daughter's inherited Grammar.

    `added` has the inherited records that are new, `changed` the ones whose content changed or that started being inherited,
    and `removed` the ones taken out because what they came from is gone, or a Grammar Exception says the daughter doesn't have them.
    `settings_changed` says whether Word Order or Morphological Type changed.
    """
    added: tuple[GrammarRecord, ...] = ()
    changed: tuple[GrammarRecord, ...] = ()
    removed: tuple[GrammarRecord, ...] = ()
    settings_changed: tuple[GrammarRecordKind, ...] = ()

    @property
    def is_empty(self) -> bool:
        return not (self.added or self.changed or self.removed or self.settings_changed)

@dataclass
class CarriedGrammar:
    """Which daughter record each drafted record became, by its draft key, so Entries and Paradigm cells can be matched up across the link."""
    parts_of_speech: dict[DraftKey, PartOfSpeech] = field(default_factory=dict)
    categories: dict[DraftKey, GrammaticalCategory] = field(default_factory=dict)
    values: dict[DraftKey, Value] = field(default_factory=dict)
    inflection_classes: dict[DraftKey, InflectionClass] = field(default_factory=dict)
    rules: dict[DraftKey, InflectionRule] = field(default_factory=dict)

    @classmethod
    def of(cls, grammar: Grammar, descent_id: int) -> "CarriedGrammar":
        """What a daughter's Grammar already inherits down a link, from the origins its records have now."""
        def inherited[T: GrammarRecord](records: Iterable[T]) -> dict[DraftKey, T]:
            return {r.origin.key: r for r in records if r.origin is not None and r.origin.descent_id == descent_id}
        return cls(inherited(grammar.parts_of_speech), inherited(grammar.categories),
                   inherited(v for c in grammar.categories for v in c.values), inherited(grammar.inflection_classes),
                   inherited(grammar.inflection_rules))

    def parent_parts_of_speech(self) -> dict[int, PartOfSpeech]:
        """The daughter's Part of Speech for each of the parent's, by the parent's ID. Records a Change made aren't the parent's, so they're left out."""
        return {key[0]: record for key, record in self.parts_of_speech.items() if key[1] == 0}

    def parent_inflection_classes(self) -> dict[int, InflectionClass]:
        return {key[0]: record for key, record in self.inflection_classes.items() if key[1] == 0}

    def parent_values(self) -> dict[int, Value]:
        return {key[0]: record for key, record in self.values.items() if key[1] == 0}

def carry_grammar_down(descent_id: int, draft: GrammarDraft, grammar: Grammar, exceptions: dict[ExceptionKey, GrammarException],
                       affix_of: AffixLookup, new_id: Callable[[], int], first: bool=False) -> tuple[CarriedGrammar, GrammarChanges]:
    """Build a daughter's inherited Grammar from the draft its Grammar link made, and say what changed.

    Each drafted record updates the daughter's record with the same origin, keeping its ID, or else is added.
    One the daughter doesn't have yet takes over the daughter's own record with the same name, if there is one, and any difference between them
    is kept as a Grammar Exception, so the daughter's record doesn't change. That's how old files' copied outlines become inherited.
    Inherited records whose drafted record is gone are removed, and so is anything the daughter hung on them, like its own rules in a removed Class.
    `exceptions` are the link's Grammar Exceptions, by key, and new ones are added to it. Each one puts back what it keeps,
    or leaves its record out when it's `removed`.
    Inherited records are put in the parent's order. The daughter's own ones stay right after the record they came after.
    Inherited names that clash with one of the daughter's own get a number on the end, like "Noun 2".
    `first` is for a link carrying the Grammar for the first time, like one from an old file: then an Inflection rule for a cell
    the daughter already has its own rule for is kept out with a removed Exception, so the daughter's Paradigms don't change (ADR 0005).
    """
    carrier = _Carrier(descent_id, draft, grammar, exceptions, affix_of, new_id, first)
    return carrier.carry()

def computed_contents(descent_id: int, draft: GrammarDraft, grammar: Grammar, affix_of: AffixLookup) -> dict[ExceptionKey, RecordContent]:
    """What the link makes of each record and setting the daughter inherits now, in the daughter's own terms, without Grammar Exceptions.

    It's how hand edits are told apart from what Recalculation would make. Only records the daughter already has are in it,
    and nothing in the daughter changes.
    """
    carried = CarriedGrammar.of(grammar, descent_id)
    contents: dict[ExceptionKey, RecordContent] = {}
    for part_of_speech in draft.parts_of_speech:
        contents[(GrammarRecordKind.PART_OF_SPEECH, *part_of_speech.key)] = _part_of_speech_content(part_of_speech)
    for category in draft.categories:
        contents[(GrammarRecordKind.CATEGORY, *category.key)] = _category_content(category, carried.parts_of_speech)
        for value in category.values:
            contents[(GrammarRecordKind.VALUE, *value.key)] = _value_content(value)
    for inflection_class in draft.inflection_classes:
        contents[(GrammarRecordKind.INFLECTION_CLASS, *inflection_class.key)] = _class_content(inflection_class)
        for rule in inflection_class.rules:
            content = _rule_content(rule, carried.values, affix_of, grammar)
            if content is not None:
                contents[(GrammarRecordKind.INFLECTION_RULE, *rule.key)] = RecordContent(GrammarRecordKind.INFLECTION_RULE, rule=content)
    contents[(GrammarRecordKind.WORD_ORDER, 0, 0)] = RecordContent(GrammarRecordKind.WORD_ORDER, setting=int(draft.word_order))
    contents[(GrammarRecordKind.MORPHOLOGICAL_TYPE, 0, 0)] = RecordContent(GrammarRecordKind.MORPHOLOGICAL_TYPE, setting=int(draft.morphological_type))
    return contents

def snapshot_key(kind: GrammarRecordKind, record: SnapshotRecord, descent_id: int) -> ExceptionKey | None:
    """The Grammar Exception key for a record in a GrammarContent, or None if it isn't inherited down this link."""
    if kind in (GrammarRecordKind.WORD_ORDER, GrammarRecordKind.MORPHOLOGICAL_TYPE):
        return (kind, 0, 0)
    if record.origin is None or record.origin.descent_id != descent_id:
        return None
    return (kind, *record.origin.key)

def forget_origins(grammar: Grammar, descent_id: int):
    """Make everything a daughter inherited down a link its own, like when the parent is removed. Nothing else changes."""
    for record in _all_records(grammar):
        if record.origin is not None and record.origin.descent_id == descent_id:
            record._origin = None

def map_side(side: ContextSide, grammar: Grammar) -> tuple[bool, ContextSide]:
    """The daughter's side for one side of a parent's condition: the Phoneme with the same symbol, or the Class with the same name.

    Gives (False, None) when the daughter doesn't have one, since the condition can't be carried then.
    """
    if isinstance(side, Phoneme):
        phoneme = grammar._inventory.get(side.symbol)
        return (phoneme is not None, phoneme)
    if isinstance(side, PhonemeClass):
        found = next((c for c in grammar._classes if c.name.casefold() == side.name.casefold()), None)
        return (found is not None, found)
    return (True, side)

def _part_of_speech_content(draft: PartOfSpeechDraft) -> RecordContent:
    return RecordContent(GrammarRecordKind.PART_OF_SPEECH, name=draft.name)

def _category_content(draft: CategoryDraft, parts_of_speech: Mapping[DraftKey, PartOfSpeech]) -> RecordContent:
    ids = tuple(sorted(parts_of_speech[k].id for k in draft.part_of_speech_keys if k in parts_of_speech))
    return RecordContent(GrammarRecordKind.CATEGORY, name=draft.name, part_of_speech_ids=ids)

def _value_content(draft: ValueDraft) -> RecordContent:
    return RecordContent(GrammarRecordKind.VALUE, name=draft.name, abbreviation=draft.abbreviation)

def _class_content(draft: InflectionClassDraft) -> RecordContent:
    return RecordContent(GrammarRecordKind.INFLECTION_CLASS, name=draft.name)

def _rule_content(draft: RuleDraft, values: Mapping[DraftKey, Value], affix_of: AffixLookup, grammar: Grammar) -> RuleContent | None:
    # What a drafted rule is in the daughter's terms, or None if it can't be carried: a Value, its Affix, or a sound it names is missing.
    if any(key not in values for key in draft.value_keys):
        return None
    affix_id = 0
    if draft.has_affix:
        affix = affix_of(draft)
        if affix is None:
            return None
        affix_id = affix.id
    mapped = [map_side(draft.condition.before, grammar), map_side(draft.condition.after, grammar)]
    change_from = change_to = None
    if draft.change_from is not None:
        change_from = grammar._inventory.get(draft.change_from.symbol)
        if change_from is None:
            return None
    if draft.change_to is not None:
        change_to = grammar._inventory.get(draft.change_to.symbol)
        if change_to is None:
            return None
    if not all(found for found, _ in mapped):
        return None
    return RuleContent(tuple(values[key].id for key in draft.value_keys), affix_id, Context(mapped[0][1], mapped[1][1]), draft.action,
                       change_from, change_to)

def _all_records(grammar: Grammar) -> list[GrammarRecord]:
    return [*grammar.parts_of_speech, *grammar.categories, *(v for c in grammar.categories for v in c.values), *grammar.inflection_classes,
            *grammar.inflection_rules]

def _kind_of(record: GrammarRecord) -> GrammarRecordKind:
    if isinstance(record, PartOfSpeech):
        return GrammarRecordKind.PART_OF_SPEECH
    if isinstance(record, GrammaticalCategory):
        return GrammarRecordKind.CATEGORY
    if isinstance(record, Value):
        return GrammarRecordKind.VALUE
    if isinstance(record, InflectionClass):
        return GrammarRecordKind.INFLECTION_CLASS
    return GrammarRecordKind.INFLECTION_RULE

def _free_name(name: str, taken: set[str]) -> str:
    # The name, or the name with the lowest number on the end that isn't taken, ignoring case.
    if name.casefold() not in taken:
        return name
    number = 2
    while f"{name} {number}".casefold() in taken:
        number += 1
    return f"{name} {number}"

def merge_order[T: GrammarRecord](current: list[T], inherited: list[T]) -> list[T]:
    """Put `inherited` records in the order given, with each of the daughter's own records in `current` right after the record it came after."""
    wanted = set(map(id, inherited))
    leading: list[T] = []
    after: dict[int, list[T]] = {}
    anchor: T | None = None
    for record in current:
        if id(record) in wanted:
            anchor = record
        elif anchor is None:
            leading.append(record)
        else:
            after.setdefault(id(anchor), []).append(record)
    result = list(leading)
    for record in inherited:
        result.append(record)
        result.extend(after.get(id(record), []))
    return result

class _Carrier:
    # One run of carry_grammar_down. It goes record kind by record kind, since each kind points at the ones before it.

    def __init__(self, descent_id: int, draft: GrammarDraft, grammar: Grammar, exceptions: dict[ExceptionKey, GrammarException],
                 affix_of: AffixLookup, new_id: Callable[[], int], first: bool):
        self.descent_id = descent_id
        self.draft = draft
        self.grammar = grammar
        self.exceptions = exceptions
        self.affix_of = affix_of
        self.new_id = new_id
        self.first = first
        self.old = CarriedGrammar.of(grammar, descent_id)
        self.carried = CarriedGrammar()
        self.created: set[int] = set()
        # The name each inherited record should have, set at the end so two renames can't clash halfway through.
        self.names: dict[int, tuple[GrammarRecord, str]] = {}

    def carry(self) -> tuple[CarriedGrammar, GrammarChanges]:
        before = GrammarContent.of(self.grammar)
        records = {(_kind_of(record), record.id): record for record in _all_records(self.grammar)}
        self._parts_of_speech()
        self._categories()
        self._values()
        self._inflection_classes()
        self._rules()
        self._settle_names()
        settings = self._settings()
        after = GrammarContent.of(self.grammar)
        added, changed = [], []
        for record in _all_records(self.grammar):
            if record.origin is None or record.origin.descent_id != self.descent_id:
                continue
            if id(record) in self.created:
                added.append(record)
            elif before.records.get((_kind_of(record), record.id)) != after.records.get((_kind_of(record), record.id)):
                changed.append(record)
        # Removing a record takes what hangs on it too, like the rules marking a removed Value, so what's gone is found by comparing.
        removed = tuple(record for key, record in records.items() if key not in after.records)
        return self.carried, GrammarChanges(tuple(added), tuple(changed), removed, settings)

    def _exception(self, kind: GrammarRecordKind, key: DraftKey) -> GrammarException | None:
        return self.exceptions.get((kind, *key))

    def _content(self, kind: GrammarRecordKind, key: DraftKey, computed: RecordContent) -> RecordContent | None:
        # What the record should hold: what the link made, with its Exception on top, or None when the Exception removes it.
        exception = self._exception(kind, key)
        if exception is None:
            return computed
        if exception.removed:
            return None
        return exception.apply(computed)

    def _origin(self, key: DraftKey) -> GrammarOrigin:
        return GrammarOrigin(self.descent_id, *key)

    def _adopt(self, record: GrammarRecord, kind: GrammarRecordKind, key: DraftKey, computed: RecordContent):
        # Take over one of the daughter's own records. Whatever it holds that the link doesn't make is kept as an Exception, so it doesn't change.
        record._origin = self._origin(key)
        own = record_content(self.grammar, kind, record)
        parts = {part: getattr(own, part) for part in KEPT_PARTS if getattr(own, part) != getattr(computed, part)}
        exception = self._exception(kind, key)
        if parts and exception is None:
            self.exceptions[(kind, *key)] = GrammarException(self.new_id(), self.descent_id, kind, *key, **parts)  # pyright: ignore[reportArgumentType]

    def _keep_out(self, kind: GrammarRecordKind, key: DraftKey):
        # Keep a record out of the daughter with a removed Exception.
        self.exceptions[(kind, *key)] = GrammarException(self.new_id(), self.descent_id, kind, *key, removed=True)

    def _own_named[T: GrammarRecord](self, records: Iterable[T], name: str) -> T | None:
        return next((r for r in records if r.origin is None and r.name.casefold() == name.casefold()), None)  # pyright: ignore[reportAttributeAccessIssue]

    def _parts_of_speech(self):
        grammar = self.grammar
        old = dict(self.old.parts_of_speech)
        inherited = []
        for draft in self.draft.parts_of_speech:
            computed = _part_of_speech_content(draft)
            content = self._content(GrammarRecordKind.PART_OF_SPEECH, draft.key, computed)
            if content is None:
                continue
            record = old.pop(draft.key, None)
            if record is None:
                record = self._own_named(grammar.parts_of_speech, draft.name)
                if record is not None:
                    self._adopt(record, GrammarRecordKind.PART_OF_SPEECH, draft.key, computed)
                    content = self._content(GrammarRecordKind.PART_OF_SPEECH, draft.key, computed)
                    assert content is not None
                else:
                    record = PartOfSpeech(self.new_id(), draft.name)
                    record._origin = self._origin(draft.key)
                    grammar._parts_of_speech[record.id] = record
                    # Every Part of Speech has a default Class. The parent's default one takes it over below.
                    grammar._add_default_class(record.id)
                    self.created.add(id(record))
            assert content.name is not None
            self.names[id(record)] = (record, content.name)
            self.carried.parts_of_speech[draft.key] = record
            inherited.append(record)
        for record in old.values():
            grammar.remove_part_of_speech(record)
        ordered = merge_order(grammar.parts_of_speech, inherited)
        grammar._parts_of_speech = {record.id: record for record in ordered}

    def _categories(self):
        grammar = self.grammar
        old = dict(self.old.categories)
        inherited = []
        for draft in self.draft.categories:
            computed = _category_content(draft, self.carried.parts_of_speech)
            content = self._content(GrammarRecordKind.CATEGORY, draft.key, computed)
            if content is None:
                continue
            record = old.pop(draft.key, None)
            if record is None:
                record = self._own_named(grammar.categories, draft.name)
                if record is not None:
                    self._adopt(record, GrammarRecordKind.CATEGORY, draft.key, computed)
                    content = self._content(GrammarRecordKind.CATEGORY, draft.key, computed)
                    assert content is not None
                else:
                    record = GrammaticalCategory(self.new_id(), draft.name)
                    record._origin = self._origin(draft.key)
                    grammar._categories.append(record)
                    self.created.add(id(record))
            assert content.name is not None and content.part_of_speech_ids is not None
            # A kept list can name a Part of Speech that's gone since, which is just left off.
            ids = [id for id in content.part_of_speech_ids if grammar.get_part_of_speech(id) is not None]
            # Keep the order they were linked in where it's the same set, so an untouched Category doesn't count as changed.
            if set(ids) != set(record._part_of_speech_ids):
                record._part_of_speech_ids = ids
            self.names[id(record)] = (record, content.name)
            self.carried.categories[draft.key] = record
            inherited.append(record)
        for record in old.values():
            if grammar.get_category(record.id) is record:
                grammar.remove_category(record)
        grammar._categories = merge_order(grammar.categories, inherited)

    def _values(self):
        grammar = self.grammar
        old = {key: value for key, value in self.old.values.items() if grammar.get_value(value.id) is value}
        for draft_category in self.draft.categories:
            category = self.carried.categories.get(draft_category.key)
            if category is None:
                continue
            inherited = []
            for draft in draft_category.values:
                computed = _value_content(draft)
                content = self._content(GrammarRecordKind.VALUE, draft.key, computed)
                if content is None:
                    continue
                record = old.get(draft.key)
                if record is not None and record.category_id != category.id:
                    # Its Category is a different record now, so it's made again in the new one.
                    record = None
                else:
                    old.pop(draft.key, None)
                if record is None:
                    record = self._own_named(category._values, draft.name)
                    if record is not None:
                        self._adopt(record, GrammarRecordKind.VALUE, draft.key, computed)
                        content = self._content(GrammarRecordKind.VALUE, draft.key, computed)
                        assert content is not None
                    else:
                        record = Value(self.new_id(), category.id, draft.name, draft.abbreviation)
                        record._origin = self._origin(draft.key)
                        category._values.append(record)
                        grammar._values[record.id] = record
                        self.created.add(id(record))
                assert content.name is not None and content.abbreviation is not None
                record._abbreviation = content.abbreviation
                self.names[id(record)] = (record, content.name)
                self.carried.values[draft.key] = record
                inherited.append(record)
            category._values = merge_order(category._values, inherited)
        for record in old.values():
            if grammar.get_value(record.id) is record:
                grammar.remove_value(record)

    def _inflection_classes(self):
        grammar = self.grammar
        old = dict(self.old.inflection_classes)
        inherited = []
        for draft in self.draft.inflection_classes:
            part_of_speech = self.carried.parts_of_speech.get(draft.part_of_speech_key)
            if part_of_speech is None:
                continue
            computed = _class_content(draft)
            content = self._content(GrammarRecordKind.INFLECTION_CLASS, draft.key, computed)
            if content is None:
                continue
            record = old.pop(draft.key, None)
            if record is not None and (record.part_of_speech_id != part_of_speech.id or record.is_default != draft.is_default):
                # It belongs to another Part of Speech now, so it goes, and the right one is found or made below.
                old[draft.key] = record
                record = None
            if record is None:
                classes = grammar.inflection_classes_for(part_of_speech)
                if draft.is_default:
                    record = next((c for c in classes if c.is_default and c.origin is None), None)
                else:
                    record = self._own_named((c for c in classes if not c.is_default), draft.name)
                if record is not None and id(part_of_speech) in self.created:
                    # The default Class came with a new Part of Speech, so it's new too, and has nothing of its own to keep.
                    record._origin = self._origin(draft.key)
                    self.created.add(id(record))
                elif record is not None:
                    self._adopt(record, GrammarRecordKind.INFLECTION_CLASS, draft.key, computed)
                    content = self._content(GrammarRecordKind.INFLECTION_CLASS, draft.key, computed)
                    assert content is not None
                else:
                    record = InflectionClass(self.new_id(), part_of_speech.id, draft.name, draft.is_default)
                    record._origin = self._origin(draft.key)
                    grammar._inflection_classes[record.id] = record
                    self.created.add(id(record))
            assert content.name is not None
            self.names[id(record)] = (record, content.name)
            self.carried.inflection_classes[draft.key] = record
            inherited.append(record)
        for record in old.values():
            if grammar.get_inflection_class(record.id) is not record:
                continue
            if record.is_default:
                # Every Part of Speech needs its default Class, so it stays, as the daughter's own.
                record._origin = None
                continue
            grammar.remove_inflection_class(record)
        ordered = merge_order(grammar.inflection_classes, inherited)
        grammar._inflection_classes = {record.id: record for record in ordered}

    def _rules(self):
        grammar = self.grammar
        old = {key: rule for key, rule in self.old.rules.items() if any(r is rule for r in grammar.inflection_rules)}
        for draft_class in self.draft.inflection_classes:
            inflection_class = self.carried.inflection_classes.get(draft_class.key)
            if inflection_class is None:
                continue
            inherited = []
            for draft in draft_class.rules:
                key = draft.key
                computed_rule = _rule_content(draft, self.carried.values, self.affix_of, grammar)
                if computed_rule is None:
                    continue
                computed = RecordContent(GrammarRecordKind.INFLECTION_RULE, rule=computed_rule)
                content = self._content(GrammarRecordKind.INFLECTION_RULE, key, computed)
                if content is None:
                    continue
                if content.rule is not None and not self._rule_fits(content.rule):
                    # What the Exception keeps points at something that's gone, so the link's rule is used.
                    content = computed
                rule = old.pop(key, None)
                if rule is None:
                    own = [r for r in inflection_class._rules if r.origin is None]
                    rule = next((r for r in own if RuleContent.of(r) == computed_rule), None) if self.first else None
                    if rule is not None:
                        rule._origin = self._origin(key)
                    elif self.first and any(set(r.value_ids) == set(computed_rule.value_ids) for r in own):
                        # The daughter already fills these cells its own way, so the first carry leaves its Paradigms alone.
                        self._keep_out(GrammarRecordKind.INFLECTION_RULE, key)
                        continue
                    else:
                        rule = InflectionRule(self.new_id(), inflection_class.id, (), MorphemeAction())
                        rule._origin = self._origin(key)
                        inflection_class._rules.append(rule)
                        self.created.add(id(rule))
                elif rule.inflection_class_id != inflection_class.id:
                    # Its Class is a different record now, so it moves over.
                    grammar.class_of_rule(rule)._rules.remove(rule)
                    rule._inflection_class_id = inflection_class.id
                    inflection_class._rules.append(rule)
                assert content.rule is not None
                _set_rule(rule, content.rule)
                self.carried.rules[key] = rule
                inherited.append(rule)
            inflection_class._rules = merge_order(inflection_class._rules, inherited)
        for rule in old.values():
            if any(r is rule for r in grammar.inflection_rules):
                grammar.remove_inflection_rule(rule)

    def _rule_fits(self, content: RuleContent) -> bool:
        # Whether a kept rule's Values and Affix are still in the daughter.
        grammar = self.grammar
        return all(grammar.get_value(id) is not None for id in content.value_ids) and (not content.affix_id or grammar._lexicon.get(content.affix_id) is not None)

    def _settle_names(self):
        # Give each inherited record its name, with a number on the end if one of the daughter's own records, or an earlier inherited one, has it.
        grammar = self.grammar
        groups: dict[tuple[str, int], list[tuple[GrammarRecord, str]]] = {}
        for record, name in self.names.values():
            groups.setdefault(_name_group(record), []).append((record, name))
        for group, wanted in groups.items():
            names = {id(r) for r, _ in wanted}
            taken = {r.name.casefold() for r in _group_records(grammar, group) if id(r) not in names}  # pyright: ignore[reportAttributeAccessIssue]
            for record, name in wanted:
                name = _free_name(name, taken)
                taken.add(name.casefold())
                if record.name != name:  # pyright: ignore[reportAttributeAccessIssue]
                    record._name = name  # pyright: ignore[reportAttributeAccessIssue]

    def _settings(self) -> tuple[GrammarRecordKind, ...]:
        grammar = self.grammar
        changed = []
        for kind, computed in ((GrammarRecordKind.WORD_ORDER, int(self.draft.word_order)),
                               (GrammarRecordKind.MORPHOLOGICAL_TYPE, int(self.draft.morphological_type))):
            content = self._content(kind, (0, 0), RecordContent(kind, setting=computed))
            assert content is not None and content.setting is not None
            if kind is GrammarRecordKind.WORD_ORDER:
                if grammar.word_order != content.setting:
                    grammar.word_order = WordOrder(content.setting)
                    changed.append(kind)
            elif grammar.morphological_type != content.setting:
                grammar.morphological_type = MorphologicalType(content.setting)
                changed.append(kind)
        return tuple(changed)

def _name_group(record: GrammarRecord) -> tuple[str, int]:
    # Which records a name has to be unique among: all of a kind, a Category's Values, or a Part of Speech's Classes.
    if isinstance(record, Value):
        return ("value", record.category_id)
    if isinstance(record, InflectionClass):
        return ("class", record.part_of_speech_id)
    return (type(record).__name__, 0)

def _group_records(grammar: Grammar, group: tuple[str, int]) -> list[GrammarRecord]:
    kind, owner = group
    if kind == "value":
        category = grammar.get_category(owner)
        return list(category.values) if category is not None else []
    if kind == "class":
        return [c for c in grammar.inflection_classes if c.part_of_speech_id == owner]
    if kind == PartOfSpeech.__name__:
        return list(grammar.parts_of_speech)
    return list(grammar.categories)

def _set_rule(rule: InflectionRule, content: RuleContent):
    # Keep the Values in the order they were before when it's the same set, so an untouched rule doesn't count as changed.
    if set(rule._value_ids) != set(content.value_ids):
        rule._value_ids = content.value_ids
    rule._morpheme_action = MorphemeAction(content.action, content.affix_id, content.change_from, content.change_to, content.condition)

__all__ = ["AffixLookup", "CarriedGrammar", "ExceptionKey", "GrammarChanges", "GrammarRecord", "carry_grammar_down", "computed_contents",
           "forget_origins", "map_side", "merge_order", "snapshot_key"]
