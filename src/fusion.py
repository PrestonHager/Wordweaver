# fusion.py
#
# Fusion, a Grammatical Change: two Affixes that are used together, like a past -ta and a plural -pi, merge into one portmanteau Affix, -tapi,
# that marks both Values at once (PST.PL). It's how agglutinative grammar becomes fusional.
# The fused Affix is a new Entry in the daughter that the Change makes, like the Morphemes a Reanalysis splits off: its Draft is one of the
# LanguageDraft's made ones, keyed by the Change's ID and 1 (see Draft.made_by and Entry.made_by), and Recalculation finds it again by that.

import itertools
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from grammar import InflectionAction
from grammar_draft import DraftKey, GrammarDraft, InflectionClassDraft, RuleDraft, parent_key
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, LanguageDraft, MorphemeKey, Scope
from lexicon import AffixType, Definition, Entry, Form, MorphemeRole

if TYPE_CHECKING:
    from wordweaver_project import Language

# The Affix types that can fuse: the ones an Inflection rule can attach.
FUSABLE = (AffixType.PREFIX, AffixType.SUFFIX)

def affix_text(form: Form | str, affix_type: AffixType | None) -> str:
    """An Affix's Form the way glosses write it, with a hyphen where the stem goes, like -ta for a suffix and ta- for a prefix."""
    text = "".join(form.phonemes) if isinstance(form, Form) else form
    if affix_type is AffixType.PREFIX:
        return f"{text}-"
    if affix_type is AffixType.SUFFIX:
        return f"-{text}"
    return text

class FusionChange(LanguageChange):
    """Two Affixes used together merge into one, like a past -ta and a plural -pi becoming -tapi, which marks past plural (PST.PL).

    `first` and `second` are the parent's Affix Entries, in the order they're written in a word, so -ta + -pi for a word kata-ta-pi.
    In each Inflection Class where a rule attaching one and a rule attaching the other can both apply to a cell, the cell with both their Values
    gets one fused rule instead, attaching the fused Affix and marking all their Values. The two rules are narrowed to the cells without
    the other one's Values, so -ta marks past singular and -pi present plural: every Affix then marks a tense and a number together.
    The fused rule takes the place and condition of whichever of the two runs first.
    The fused Affix's Form is the two Affixes' Forms as the Changes before this one left them, joined, unless `form` gives it.
    Its Gloss is the fused Values' abbreviations joined with dots, like PST.PL, unless `gloss` gives it.
    The Changes after this one run on the fused Affix like on any other Entry. The two Affixes still come down for the cells that use them alone.
    The Scope picks the Inflection Classes it fuses in, by its Part of Speech and Inflection Class filters. Picked Entries and Tags don't apply,
    since a Fusion changes the Grammar rather than the Entries.
    The Morphological Type is left alone, since it's the user's label (#126 points out when it no longer fits).
    """

    kind = ChangeKind.FUSION

    def __init__(self, id: int, first: Entry, second: Entry, name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR,
                 form: Form | None=None, gloss: str=""):
        # Fusions are made by Descents.add_fusion, which hands out the ID and checks the Affixes.
        super().__init__(id, name, description, enabled, scope)
        self._first = first
        self._second = second
        self._form = form if form is not None and form.phonemes else None
        self._gloss = gloss.strip()

    @property
    def first(self) -> Entry:
        """The parent's Affix written first in a word."""
        return self._first

    @property
    def second(self) -> Entry:
        """The parent's Affix written second in a word."""
        return self._second

    @property
    def form(self) -> Form | None:
        """The fused Affix's Form, or None to join the two Affixes' Forms as the Changes before this one left them."""
        return self._form

    @property
    def gloss(self) -> str:
        """The fused Affix's Gloss, or blank for its Values' abbreviations joined with dots, like PST.PL."""
        return self._gloss

    @property
    def affix_type(self) -> AffixType | None:
        """The fused Affix's type, the same as the two Affixes'."""
        return self._first.affix_type

    @property
    def notation(self) -> str:
        """Like -ta + -pi > -tapi, with the parent's Forms, or the Form it's given."""
        joined = self._form if self._form is not None else Form((*self._first.form.phonemes, *self._second.form.phonemes))
        return (f"{affix_text(self._first.form, self._first.affix_type)} + {affix_text(self._second.form, self._second.affix_type)} > "
                f"{affix_text(joined, self.affix_type)}")

    def is_live_in(self, parent: "Language") -> bool:
        """Whether both Affixes are still in the parent's Lexicon and are still prefixes, or still suffixes, together."""
        lexicon = parent.lexicon
        return super().is_live_in(parent) and self._first in lexicon and self._second in lexicon and fusion_problem(self._first, self._second) is None

    @property
    def made_by(self) -> tuple[int, int]:
        """The key of the fused Affix it makes (see Entry.made_by): its ID, and 1, since it makes one."""
        return (self.id, 1)

    def affix_entry(self, form: Form, gloss: str) -> Entry:
        """The stand-in the fused Affix's made Draft starts from, with ID 0, like any Entry a Change makes. It's never in any Lexicon."""
        return Entry(0, form, [Definition(0, (gloss,) if gloss else ())], morpheme_role=MorphemeRole.AFFIX, affix_type=self.affix_type)

    def _apply(self, draft: Draft) -> Draft:
        # A Fusion doesn't change any Entry's Form, only the Grammar and its own new Affix.
        return draft

    def run_language(self, draft: LanguageDraft) -> LanguageDraft:
        """Fuse the rules in the Grammar's draft, add the fused Affix's Draft to the made ones, and fuse the two Affixes in word breakdowns.

        A word built from the first Affix right before the second, like kata+ta+pi, is built from the fused one instead, kata+tapi.
        Nothing changes when either Affix's Draft is gone, or no Inflection Class uses the two together.
        """
        first, second = draft.entry(self._first), draft.entry(self._second)
        if first is None or second is None:
            return draft
        grammar, values = self.fuse_rules(draft.grammar)
        if not values:
            return draft
        form = self._form if self._form is not None else Form((*first.form.phonemes, *second.form.phonemes))
        gloss = self._gloss or ".".join(v.abbreviation for key in values if (v := draft.grammar.value(key)) is not None and v.abbreviation)
        affix_entry = self.affix_entry(form, gloss)
        affix = Draft(affix_entry, form, made_by=self.made_by)
        entries = tuple(self._fuse_breakdown(entry) for entry in draft.entries)
        made = tuple(self._fuse_breakdown(entry) for entry in draft.made)
        # The rest of the draft, like the Entries earlier Changes made, goes on as it was.
        return replace(draft, entries=entries, grammar=grammar, made=(*made, affix))

    def _fuse_breakdown(self, draft: Draft) -> Draft:
        # A word's breakdown with each first Affix right before the second one taken together as the fused Affix.
        keys = draft.morphemes if draft.morphemes is not None else tuple(MorphemeKey(earlier_id=id) for id in draft.earlier.morpheme_ids)
        pair = (MorphemeKey(earlier_id=self._first.id), MorphemeKey(earlier_id=self._second.id))
        fused: list[MorphemeKey] = []
        i = 0
        while i < len(keys):
            if tuple(keys[i:i + 2]) == pair:
                fused.append(MorphemeKey(made_by=self.made_by))
                i += 2
            else:
                fused.append(keys[i])
                i += 1
        return draft.with_morphemes(fused) if len(fused) != len(keys) else draft

    def fuse_rules(self, grammar: GrammarDraft) -> tuple[GrammarDraft, tuple[DraftKey, ...]]:
        """The Grammar with the two Affixes' rules fused, and the Values of the first fused rule, or () if nothing fused.

        Every rule this makes is keyed by the Change's ID and a count, in Class and rule order, so they keep their IDs in the daughter.
        """
        counter = itertools.count(1)
        fused_values: tuple[DraftKey, ...] = ()
        for inflection_class in grammar.inflection_classes:
            if not self._fuses_in(inflection_class, grammar):
                continue
            rules, values = self._fuse_class(inflection_class, grammar, counter)
            if values:
                fused_values = fused_values or values
                grammar = grammar.with_inflection_class(replace(inflection_class, rules=rules))
        return grammar, fused_values

    def _fuses_in(self, inflection_class: InflectionClassDraft, grammar: GrammarDraft) -> bool:
        # Whether the Scope's filters take the Class. They name the parent's records, so a Class an earlier Change made never passes one.
        scope = self.scope
        if scope.inflection_classes and inflection_class.key not in {parent_key(c.id) for c in scope.inflection_classes}:
            return False
        return not scope.parts_of_speech or inflection_class.part_of_speech_key in {parent_key(p.id) for p in scope.parts_of_speech}

    def _fuse_class(self, inflection_class: InflectionClassDraft, grammar: GrammarDraft, counter: "itertools.count[int]"
                    ) -> tuple[tuple[RuleDraft, ...], tuple[DraftKey, ...]]:
        # One Class's rules with the pairs fused, and the first pair's Values, or the rules as they were and () if none fuse.
        rules = inflection_class.rules
        firsts = [r for r in rules if r.affix_id == self._first.id and r.action is InflectionAction.AFFIX]
        seconds = [r for r in rules if r.affix_id == self._second.id and r.action is InflectionAction.AFFIX]
        pairs = [(a, b) for a in firsts for b in seconds if a is not b and not _categories(grammar, a) & _categories(grammar, b)]
        if not pairs:
            return rules, ()
        partners: dict[int, list[RuleDraft]] = {}
        for a, b in pairs:
            partners.setdefault(id(a), []).append(b)
            partners.setdefault(id(b), []).append(a)
        # Each fused rule goes where the one of its pair that runs first was.
        fused_at: dict[int, list[tuple[RuleDraft, RuleDraft]]] = {}
        for a, b in pairs:
            fused_at.setdefault(id(a if rules.index(a) < rules.index(b) else b), []).append((a, b))
        result: list[RuleDraft] = []
        for rule in rules:
            for a, b in fused_at.get(id(rule), []):
                result.append(RuleDraft((self.id, next(counter)), (*a.value_keys, *b.value_keys), 0, rule.condition, affix_made_by=self.made_by))
            if id(rule) in partners:
                result += [replace(rule, key=(self.id, next(counter)), value_keys=keys) for keys in _without(rule, partners[id(rule)], grammar)]
            else:
                result.append(rule)
        a, b = pairs[0]
        return tuple(result), (*a.value_keys, *b.value_keys)

def _categories(grammar: GrammarDraft, rule: RuleDraft) -> set[DraftKey]:
    # The keys of the Categories a rule's Values are in.
    return {category.key for key in rule.value_keys if (category := grammar.category_of(key)) is not None}

def _without(rule: RuleDraft, partners: Iterable[RuleDraft], grammar: GrammarDraft) -> list[tuple[DraftKey, ...]]:
    # The Value sets that narrow a rule to the cells none of its partners' Values all are in: its own Values, plus each combination
    # of Values from the partners' Categories that doesn't have every Value of any partner. Like past -ta with plural -pi: past singular.
    partners = list(partners)
    categories = list(dict.fromkeys(c for p in partners for key in p.value_keys if (c := grammar.category_of(key)) is not None))
    narrowed = []
    for combination in itertools.product(*(tuple(v.key for v in c.values) for c in categories)):
        if not any(set(p.value_keys) <= set(combination) for p in partners):
            narrowed.append((*rule.value_keys, *combination))
    return narrowed

@dataclass(frozen=True)
class FusedAffix:
    """A daughter's fused Affix after Recalculation, and what it stands for, so later work like carried Texts (#125) can swap it in.

    `change` is the Fusion, whose `first` and `second` are the parent's Affixes it merges, in written order.
    `affix` is the daughter's new Affix Entry. `value_ids` has the daughter's Value IDs each of its rules marks, one set per rule,
    like {past, plural}, so a word with both parent Affixes in a cell with those Values takes `affix` in their place.
    """
    change: FusionChange
    affix: Entry
    value_ids: tuple[frozenset[int], ...]

def fusion_problem(first: Entry, second: Entry) -> str | None:
    """Why two Entries can't fuse, or None if they can: they have to be two different prefixes, or two different suffixes."""
    if first.id == second.id:
        return "Pick two different Affixes to fuse"
    for entry in (first, second):
        if not entry.is_affix or entry.affix_type not in FUSABLE:
            return f"/{entry.form}/ isn't a prefix or suffix, so it can't fuse"
    if first.affix_type is not second.affix_type:
        return "Only two prefixes or two suffixes can fuse, since a prefix and a suffix are never next to each other"
    return None

def fusion_candidates(parent: "Language") -> list[tuple[Entry, Entry]]:
    """The pairs of the parent's Affixes that some Inflection Class uses together, in the order they're written in a word, without repeats.

    For suffixes that's the one the earlier rule attaches first, like -ta + -pi for kata-ta-pi, and for prefixes the other way round.
    """
    grammar, lexicon = parent.grammar, parent.lexicon
    pairs: list[tuple[Entry, Entry]] = []
    for inflection_class in grammar.inflection_classes:
        rules = [r for r in inflection_class.rules if r.action is InflectionAction.AFFIX and grammar.rule_is_live(r)]
        for i, inner in enumerate(rules):
            for outer in rules[i + 1:]:
                a, b = lexicon.get(inner.affix_id), lexicon.get(outer.affix_id)
                if a is None or b is None or fusion_problem(a, b) is not None:
                    continue
                if {grammar.category_of(v).id for v in grammar.values_of_rule(inner)} & {grammar.category_of(v).id for v in grammar.values_of_rule(outer)}:
                    continue
                pair = (a, b) if a.affix_type is AffixType.SUFFIX else (b, a)
                if pair not in pairs:
                    pairs.append(pair)
    return pairs

__all__ = ["FUSABLE", "FusedAffix", "FusionChange", "affix_text", "fusion_candidates", "fusion_problem"]
