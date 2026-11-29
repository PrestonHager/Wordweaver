# grammar_draft.py
#
# A Grammar partway along a Descent link: what the Language Changes so far have made of the parent's Grammar.
# Recalculation starts one from the parent's Grammar, runs the link's Changes on it with the Entries (see language_change.LanguageDraft),
# and then inherited_grammar.py builds the daughter's inherited Grammar from what comes out (ADR 0005).
# Everything here is frozen, so a Change gives back a new draft, the same as with an Entry's Draft.

from dataclasses import dataclass, replace

from grammar import Grammar, InflectionAction, MorphologicalType, WordOrder
from phonology import Phoneme
from sound_context import ANYWHERE, Context

# What a drafted record was before the link, so the daughter can keep the same record for it.
# It's the parent's record ID and 0, or for a record a Change makes, the Change's ID and which of its records it is (see GrammarOrigin).
DraftKey = tuple[int, int]

def parent_key(record_id: int) -> DraftKey:
    """The key of a record carried over from the parent as it is."""
    return (record_id, 0)

@dataclass(frozen=True)
class PartOfSpeechDraft:
    key: DraftKey
    name: str

@dataclass(frozen=True)
class ValueDraft:
    key: DraftKey
    name: str
    abbreviation: str

@dataclass(frozen=True)
class CategoryDraft:
    """A Grammatical Category, with the Parts of Speech it applies to and its Values, in order."""
    key: DraftKey
    name: str
    part_of_speech_keys: tuple[DraftKey, ...]
    values: tuple[ValueDraft, ...]

@dataclass(frozen=True)
class RuleDraft:
    """An Inflection rule. Its Affix is still one of the parent's Entries, by ID, since the daughter's Entry is only known at the end.

    A Root change has no Affix, so its `affix_id` is 0. The condition and Root change still name the parent's Phonemes and Classes,
    and the daughter's ones with the same symbols and names take their place (see inherited_grammar.py).
    A rule that attaches an Affix a Change on the link made, like a Fusion's fused Affix, has `affix_made_by` instead, the made Entry's key
    (see Entry.made_by), and an `affix_id` of 0.
    """
    key: DraftKey
    value_keys: tuple[DraftKey, ...]
    affix_id: int
    condition: Context = ANYWHERE
    action: InflectionAction = InflectionAction.AFFIX
    change_from: Phoneme | None = None
    change_to: Phoneme | None = None
    affix_made_by: tuple[int, int] | None = None

    @property
    def has_affix(self) -> bool:
        """Whether it attaches an Affix, either the parent's or one a Change made."""
        return bool(self.affix_id) or self.affix_made_by is not None

@dataclass(frozen=True)
class InflectionClassDraft:
    """An Inflection Class of a Part of Speech, with its rules in the order they run."""
    key: DraftKey
    part_of_speech_key: DraftKey
    name: str
    is_default: bool
    rules: tuple[RuleDraft, ...] = ()

@dataclass(frozen=True)
class GrammarDraft:
    """A whole Grammar partway along a Descent link, with everything in the parent's order.

    Derivation rules and Irregular Forms aren't in it. Derivation rules stay the daughter's own,
    and Irregular Forms come from evolving each Entry's Paradigm cells (ADR 0002).
    Grammatical and Syntactic Changes give back a new one with `replace`, or the with_ helpers here.
    """
    parts_of_speech: tuple[PartOfSpeechDraft, ...] = ()
    categories: tuple[CategoryDraft, ...] = ()
    inflection_classes: tuple[InflectionClassDraft, ...] = ()
    word_order: WordOrder = WordOrder.SOV
    morphological_type: MorphologicalType = MorphologicalType.AGGLUTINATIVE

    @classmethod
    def of(cls, grammar: Grammar) -> "GrammarDraft":
        """The draft a link starts from: the parent's Grammar as it is. Rules that name a Phoneme or Class that's gone are left out, like when saving."""
        parts = tuple(PartOfSpeechDraft(parent_key(p.id), p.name) for p in grammar.parts_of_speech)
        categories = tuple(CategoryDraft(parent_key(c.id), c.name, tuple(parent_key(p.id) for p in grammar.parts_of_speech_of_category(c)),
                                         tuple(ValueDraft(parent_key(v.id), v.name, v.abbreviation) for v in c.values))
                           for c in grammar.categories)
        classes = []
        for part_of_speech in grammar.parts_of_speech:
            for inflection_class in grammar.inflection_classes_for(part_of_speech):
                rules = tuple(RuleDraft(parent_key(r.id), tuple(parent_key(id) for id in r.value_ids), r.affix_id, r.condition, r.action,
                                        r.change_from, r.change_to)
                              for r in inflection_class.rules if grammar.rule_is_live(r))
                classes.append(InflectionClassDraft(parent_key(inflection_class.id), parent_key(part_of_speech.id), inflection_class.name,
                                                    inflection_class.is_default, rules))
        return cls(parts, categories, tuple(classes), grammar.word_order, grammar.morphological_type)

    def part_of_speech(self, key: DraftKey) -> PartOfSpeechDraft | None:
        return next((p for p in self.parts_of_speech if p.key == key), None)

    def category(self, key: DraftKey) -> CategoryDraft | None:
        return next((c for c in self.categories if c.key == key), None)

    def value(self, key: DraftKey) -> ValueDraft | None:
        return next((v for c in self.categories for v in c.values if v.key == key), None)

    def category_of(self, key: DraftKey) -> CategoryDraft | None:
        """The Category a Value is in, by the Value's key."""
        return next((c for c in self.categories if any(v.key == key for v in c.values)), None)

    def inflection_class(self, key: DraftKey) -> InflectionClassDraft | None:
        return next((c for c in self.inflection_classes if c.key == key), None)

    def inflection_classes_for(self, part_of_speech_key: DraftKey) -> list[InflectionClassDraft]:
        return [c for c in self.inflection_classes if c.part_of_speech_key == part_of_speech_key]

    @property
    def rules(self) -> list[RuleDraft]:
        """Every Inflection rule, Class by Class."""
        return [rule for c in self.inflection_classes for rule in c.rules]

    def with_category(self, category: CategoryDraft) -> "GrammarDraft":
        """The same draft with `category` in place of the one with its key, or on the end if there isn't one."""
        return replace(self, categories=_put(self.categories, category))

    def with_inflection_class(self, inflection_class: InflectionClassDraft) -> "GrammarDraft":
        """The same draft with `inflection_class` in place of the one with its key, or on the end if there isn't one."""
        return replace(self, inflection_classes=_put(self.inflection_classes, inflection_class))

def _put[T: (CategoryDraft, InflectionClassDraft)](records: tuple[T, ...], record: T) -> tuple[T, ...]:
    if any(r.key == record.key for r in records):
        return tuple(record if r.key == record.key else r for r in records)
    return (*records, record)

__all__ = ["CategoryDraft", "DraftKey", "GrammarDraft", "InflectionClassDraft", "PartOfSpeechDraft", "RuleDraft", "ValueDraft", "parent_key"]
