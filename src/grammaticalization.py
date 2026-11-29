# grammaticalization.py
#
# Grammaticalization (#119): a full word wears down into a grammar marker, like English "going to" becoming the future "gonna".
# A Grammaticalization Change on a Descent link takes one of the parent's Entries, makes a new Affix Entry from it in the daughter,
# and adds an Inflection rule that attaches the Affix for the Values it marks, so the daughter's Paradigms use it.
# The word itself stays in the daughter too, the way "going" lives on next to "gonna". Losing the word would be a Change of its own.
# It's written in a short notation, like the Sound Changes it sits with:
#   Grammaticalize ɡoɪŋ > suffix = Tense: future                      the word becomes a suffix marking a Value the Grammar has
#   Grammaticalize ɡoɪŋ ‘go’ > suffix /nə/ = Tense: +future (FUT)       with a gloss to pick between homophones, a new shape, and a new Value
#   Grammaticalize ba > prefix = Tense: past, Aspect: perfective       one rule marking two Values together
# The Affix starts with the word's Form as the Changes before it left it, or the shape between slashes, and the Changes after it shape it from there,
# so where it sits among the Sound Changes matters. Names are read against the Grammar just before the Change, like Category Changes'.

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from category_change import GrammarTarget, NewValue
from grammar_draft import CategoryDraft, DraftKey, GrammarDraft, RuleDraft, ValueDraft
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, LanguageDraft, MadeDraft, Scope
from lexicon import AffixType, Definition, Entry, Form, MorphemeRole
from sound_change import NotationError

if TYPE_CHECKING:
    from grammar import Grammar
    from lexicon import Lexicon
    from wordweaver_project import Language

_NOTATION = re.compile(r"^\s*grammaticali[sz]e\b(.*)$", re.IGNORECASE | re.DOTALL)
_GLOSS = re.compile(r"^(.*?)\s*['‘](.*)['’]\s*$", re.DOTALL)
_HOW = "Write it like Grammaticalize ɡoɪŋ > suffix = Tense: future, or Grammaticalize ɡoɪŋ ‘go’ > suffix /nə/ = Tense: +future (FUT)"
# The Affix types an Inflection rule can attach (see grammar.Grammar.add_inflection_rule).
SIDES = (AffixType.PREFIX, AffixType.SUFFIX)
# Which of its records a Grammaticalization makes, by the second half of their keys: its Affix Entry is 0,
# a new Value for the i-th Value it marks is 1 + i, and its rule in the j-th Inflection Class is RULE_PART + j.
RULE_PART = 100

@dataclass(frozen=True)
class Mark:
    """One Value a Grammaticalization's Affix marks: a Value the Grammar has by then (`target` is the Value),
    or a new one it adds (`target` is its Category, and `new` is the Value).
    """
    target: GrammarTarget
    new: NewValue | None = None

    @property
    def text(self) -> str:
        if self.new is None:
            return f"{self.target.category_name}: {self.target.name}"
        return f"{self.target.name}: +{self.new.text}"

@dataclass(frozen=True)
class GrammaticalizationEdit:
    """What a Grammaticalization does: which of the parent's Entries becomes an Affix, how it attaches, its shape, and what it marks.

    `shape` is the Affix's Form when it's made. None means the word's own Form as the Changes before it left it.
    `classes` are the Inflection Classes its rule goes in, as they were when it was written: every Class of each Part of Speech
    that all the marked Values' Categories apply to. Rewriting it picks them again.
    """
    source: Entry
    affix_type: AffixType
    marks: tuple[Mark, ...]
    classes: tuple[GrammarTarget, ...] = ()
    shape: Form | None = None

    def __post_init__(self):
        if self.affix_type not in SIDES:
            raise ValueError("Only a prefix or a suffix can be attached by an Inflection rule for now")
        if not self.marks:
            raise ValueError("A Grammaticalization's Affix has to mark at least one Value")
        if len(self.marks) >= RULE_PART - 1:
            raise ValueError("That's too many Values for one Affix to mark")

    @property
    def notation(self) -> str:
        source = str(self.source.form)
        glosses = self.source.glosses
        if glosses:
            source += f" ‘{glosses[0]}’"
        side = self.affix_type.name.lower()
        shape = f" /{self.shape}/" if self.shape is not None else ""
        return f"Grammaticalize {source} > {side}{shape} = {', '.join(m.text for m in self.marks)}"

class GrammaticalizationChange(LanguageChange):
    """A Grammatical Change that turns one of the parent's words into an Affix in the daughter (see GrammaticalizationEdit).

    The daughter gets a new Affix Entry made from the word, and the word stays too. Its Form is the word's as the Changes before it left it,
    or the edit's shape, and the Changes after it run on it like any other Entry. It counts as the word for their Scopes, since it shares its history.
    On the link that carries the Grammar, it also adds an Inflection rule to each of its Classes that attaches the Affix for the Values it marks,
    adding a new Value first if it says so. The rule goes just before any rule that marks the same Values, so it takes their place in the Paradigm,
    and otherwise on the end, outside the Affixes before it. The Entry, the Value, and the rules come from the Change, so they keep their IDs
    across Recalculations, and hand edits to the Value and rules are kept as Grammar Exceptions.
    The Affix Entry is rebuilt each time, like the rest of what Recalculation makes, so change its shape here rather than in the Lexicon.
    Previews and Traces of Entries don't show it. Preview it with Descents.preview_grammar, or look at a Stage after it.
    """

    kind = ChangeKind.GRAMMATICALIZATION

    def __init__(self, id: int, edit: GrammaticalizationEdit, name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        self.edit = edit

    @property
    def notation(self) -> str:
        return self.edit.notation

    @property
    def source(self) -> Entry:
        """The parent's Entry that becomes an Affix."""
        return self.edit.source

    @property
    def affix_key(self) -> tuple[int, int]:
        """The key of the Affix Entry it makes (see lexicon.Entry.made_by)."""
        return (self.id, 0)

    def is_live_in(self, parent: "Language") -> bool:
        """Whether the parent still has the word, and the Values and Categories it points at that are the parent's."""
        if self.edit.source not in parent.lexicon:
            return False
        grammar = parent.grammar
        for mark in self.edit.marks:
            source, part = mark.target.key
            if mark.target.from_parent and (part != 0 or (grammar.get_category(source) if mark.new is not None else grammar.get_value(source)) is None):
                return False
        return super().is_live_in(parent)

    def made_keys(self) -> list[DraftKey]:
        """The keys of the Grammar records it makes: each new Value's, then its rules', one for each Class."""
        new = [(self.id, 1 + i) for i, mark in enumerate(self.edit.marks) if mark.new is not None]
        return [*new, *((self.id, RULE_PART + j) for j in range(len(self.edit.classes)))]

    def fingerprint_inputs(self) -> tuple[object, ...]:
        """What it does that the notation doesn't say: the word and records it points at, by ID and key, since the names can go stale."""
        edit = self.edit
        return (edit.source.id, tuple((m.target.key, m.target.from_parent, m.new) for m in edit.marks), tuple(c.key for c in edit.classes))

    def _apply(self, draft: Draft) -> Draft:
        # The word itself doesn't change. The Affix is a new Entry, made in run_language.
        return draft

    def run_language(self, draft: LanguageDraft) -> LanguageDraft:
        source = draft.entry(self.edit.source)
        if source is None:
            return draft
        made = MadeDraft(self.affix_key, Draft(source.earlier, self.edit.shape if self.edit.shape is not None else source.form),
                         self.edit.affix_type, *_definition(self.edit))
        # The word itself doesn't change, and the Affix is only made now, so the Changes before it don't run on it again.
        return replace(draft, grammar=self._apply_grammar(draft.grammar), made=(*draft.made, made))

    def _apply_grammar(self, grammar: GrammarDraft) -> GrammarDraft:
        # Add any new Values, then the rule in each Class. A Value or Class that's gone by then leaves the rules out, but the Affix is still made.
        value_keys: list[DraftKey] = []
        for i, mark in enumerate(self.edit.marks):
            if mark.new is None:
                if grammar.value(mark.target.key) is None:
                    return grammar
                value_keys.append(mark.target.key)
                continue
            category = grammar.category(mark.target.key)
            if category is None:
                return grammar
            # A Value with that name by then, like one the parent gained since, is the one it marks.
            taken = next((v for v in category.values if v.name.strip().casefold() == mark.new.name.casefold()), None)
            if taken is None:
                taken = ValueDraft((self.id, 1 + i), mark.new.name, mark.new.abbreviation)
                grammar = grammar.with_category(replace(category, values=(*category.values, taken)))
            value_keys.append(taken.key)
        categories = [grammar.category_of(key) for key in value_keys]
        for j, target in enumerate(self.edit.classes):
            inflection_class = grammar.inflection_class(target.key)
            if inflection_class is None or not all(c is not None and inflection_class.part_of_speech_key in c.part_of_speech_keys for c in categories):
                continue
            rule = RuleDraft((self.id, RULE_PART + j), tuple(value_keys), self.id)
            slot = frozenset(value_keys)
            rules = list(inflection_class.rules)
            at = next((n for n, r in enumerate(rules) if frozenset(r.value_keys) == slot), len(rules))
            rules.insert(at, rule)
            grammar = grammar.with_inflection_class(replace(inflection_class, rules=tuple(rules)))
        return grammar

def _definition(edit: GrammaticalizationEdit) -> tuple[tuple[str, ...], str]:
    # The Affix's Gloss is what it marks, like "future", and its description says which word it came from.
    gloss = ".".join(mark.new.name if mark.new is not None else mark.target.name for mark in edit.marks)
    word = f"{edit.source.form}" + (f" ‘{edit.source.glosses[0]}’" if edit.source.glosses else "")
    return (gloss,), f"Grammaticalized from the word {word}."

def is_grammaticalization_notation(text: str) -> bool:
    """Whether some notation is a Grammaticalization's, like Grammaticalize ɡoɪŋ > suffix = Tense: future, rather than a Sound Change's."""
    return _NOTATION.match(text) is not None

def read_grammaticalization_notation(text: str, before: GrammarDraft, parent: "Language") -> GrammaticalizationEdit:
    """Read Grammaticalization notation (see the top of this module) against the Grammar just before the Change, and the parent Language.

    The word is one of the parent's Entries, by its Form, and by its Gloss too when it's given. Names are matched ignoring case.

    :raises NotationError: If it can't be read, the word isn't there or could be more than one Entry, or it names a Category or Value
        that isn't there by then, or no Part of Speech has all the Categories it marks.
    """
    match = _NOTATION.match(text)
    if match is None:
        raise NotationError(f"That isn't a Grammaticalization. {_HOW}")
    head, equals, marks_text = match.group(1).partition("=")
    word_text, arrow, how = head.partition(">")
    if not equals or not arrow:
        raise NotationError(f"Write the word, then > and how it attaches, then = and the Values it marks. {_HOW}")
    source = _source(word_text, parent)
    side_text, _, shape_text = how.strip().partition(" ")
    side = next((s for s in AffixType if s.name.casefold() == side_text.strip().casefold()), None)
    if side is None:
        raise NotationError(f"Say how the Affix attaches after >: prefix or suffix. {_HOW}")
    if side not in SIDES:
        raise NotationError("Only a prefix or a suffix can be attached by an Inflection rule for now")
    shape = None
    if shape_text.strip():
        shape_text = shape_text.strip()
        if not (len(shape_text) >= 2 and shape_text[0] == "/" and shape_text[-1] == "/"):
            raise NotationError(f"Write the Affix's shape between slashes, like suffix /nə/. {_HOW}")
        shape = Form.parse(shape_text[1:-1], parent.inventory.symbols)
        if not shape.phonemes:
            raise NotationError("The Affix's shape needs at least one sound. Leave it out to keep the word's Form")
    marks = [_mark(item, before, parent.grammar) for item in marks_text.split(",")]
    categories = [m.target.key if m.new is not None else _category_key(before, m.target.key) for m in marks]
    if len(set(categories)) != len(categories):
        raise NotationError("An Affix can only mark one Value from each Category")
    keys = set(categories)
    parts = [p for p in before.parts_of_speech
             if all(p.key in c.part_of_speech_keys for c in before.categories if c.key in keys)]
    classes = tuple(GrammarTarget(c.key, c.name) for p in parts for c in before.inflection_classes_for(p.key))
    if not classes:
        names = ", ".join(c.name for c in before.categories if c.key in keys)
        raise NotationError(f"No Part of Speech with an Inflection Class has all of {names} by then, so nothing could take the Affix")
    return GrammaticalizationEdit(source, side, tuple(marks), classes, shape)

def grammaticalization_preview(change: GrammaticalizationChange, before: LanguageDraft) -> LanguageDraft:
    """What a Grammaticalization makes of the Language just before it, even when it's turned off."""
    return change.run_language(before)

def _source(text: str, parent: "Language") -> Entry:
    text = text.strip()
    gloss = None
    found = _GLOSS.match(text)
    if found is not None:
        text, gloss = found.group(1).strip(), found.group(2).strip()
    if not text:
        raise NotationError(f"Name the word that becomes an Affix by its Form. {_HOW}")
    form = Form.parse(text, parent.inventory.symbols)
    entries = [e for e in parent.lexicon if e.form == form]
    if gloss is not None:
        entries = [e for e in entries if any(g.casefold() == gloss.casefold() for g in e.glosses)]
    if not entries:
        said = f"{text} ‘{gloss}’" if gloss is not None else text
        raise NotationError(f"{parent.name} has no Entry {said}")
    if len(entries) > 1:
        raise NotationError(f"{parent.name} has {len(entries)} Entries said {text}. Add a Gloss to pick one, like {text} ‘{entries[0].glosses[0] if entries[0].glosses else 'go'}’")
    return entries[0]

def _mark(item: str, before: GrammarDraft, parent: "Grammar") -> Mark:
    category_name, colon, value_text = item.partition(":")
    if not colon or not value_text.strip():
        raise NotationError(f"Name each Value with its Category, like Tense: future. {_HOW}")
    category = _named(before.categories, category_name)
    if category is None:
        raise NotationError(f"There's no Category called {category_name.strip()} by then" if category_name.strip() else f"Name the Category. {_HOW}")
    value_text = value_text.strip()
    if value_text.startswith("+"):
        new = _new_value(value_text[1:])
        from_parent = category.key[1] == 0 and parent.get_category(category.key[0]) is not None
        return Mark(GrammarTarget(category.key, category.name, from_parent), new)
    value = _named(category.values, value_text)
    if value is None:
        raise NotationError(f"{category.name} has no Value called {value_text} by then. Write +{value_text} to add it")
    from_parent = value.key[1] == 0 and parent.get_value(value.key[0]) is not None
    return Mark(GrammarTarget(value.key, value.name, from_parent, category.name))

def _new_value(text: str) -> NewValue:
    text = text.strip()
    abbreviation = ""
    if "(" in text:
        text, _, abbreviation = text.partition("(")
        if not abbreviation.rstrip().endswith(")"):
            raise NotationError(f"Close a Value's abbreviation with ), like +future (FUT). {_HOW}")
        abbreviation = abbreviation.rstrip()[:-1].strip()
    text = text.strip()
    if not text:
        raise NotationError(f"The new Value needs a name. {_HOW}")
    if any(c in text + abbreviation for c in ":,[]()=>/"):
        raise NotationError("A new Value's name and abbreviation can't have any of : , [ ] ( ) = > / in them, since the notation uses them")
    return NewValue(text, abbreviation)

def _category_key(draft: GrammarDraft, value_key: DraftKey) -> DraftKey:
    category = draft.category_of(value_key)
    assert category is not None
    return category.key

def _named[T: (CategoryDraft, ValueDraft)](records: Iterable[T], name: str) -> T | None:
    wanted = name.strip().casefold()
    return next((r for r in records if r.name.strip().casefold() == wanted), None)

def renewed_cells(grammar: GrammarDraft, changes: Iterable[LanguageChange], parent: "Grammar") -> list[frozenset[int]]:
    """The sets of the parent's Value IDs whose Paradigm cells a Grammaticalization gave a new rule, in the Grammar a link's Changes made.

    Those cells start afresh from the new rule, so the parent's cells for them aren't the daughter's history any more, and aren't kept
    as Irregular Forms (see inherited_paradigms.recalculate_irregular_forms). A rule that marks a new Value has no parent cells, so it's left out.
    """
    ids = {change.id for change in changes if isinstance(change, GrammaticalizationChange)}
    renewed = []
    for rule in grammar.rules:
        source, part = rule.key
        if source in ids and part >= RULE_PART and all(k[1] == 0 and parent.get_value(k[0]) is not None for k in rule.value_keys):
            renewed.append(frozenset(k[0] for k in rule.value_keys))
    return renewed

@dataclass(frozen=True)
class MadeEntries:
    """What one Recalculation did to the Entries Changes make in a daughter (see carry_made_entries)."""
    added: tuple[Entry, ...] = ()
    changed: tuple[Entry, ...] = ()
    removed: tuple[Entry, ...] = ()
    # The daughter's Entry for each Change's Affix, by the Change's ID, which is what the drafted rules name as their Affix.
    by_change: dict[int, Entry] | None = None

def carry_made_entries(lexicon: "Lexicon", made: Iterable[MadeDraft], new_id) -> MadeEntries:
    """Make, rebuild, or remove the daughter's Entries that Changes make, like Grammaticalization's Affixes, from what its links' Changes made.

    Each one keeps its Entry, and its ID, from one Recalculation to the next by its key (lexicon.Entry.made_by).
    One whose Change doesn't make it any more, because the Change was removed or turned off, or its word is gone, is removed.
    """
    existing = {entry.made_by: entry for entry in lexicon if entry.made_by is not None}
    added: list[Entry] = []
    changed: list[Entry] = []
    by_change: dict[int, Entry] = {}
    for draft in made:
        entry = existing.pop(draft.key, None)
        if entry is None:
            entry = Entry(new_id(), draft.draft.form, [Definition(new_id(), draft.glosses, (), draft.description)],
                          morpheme_role=MorphemeRole.AFFIX, affix_type=draft.affix_type)
            entry._made_by = draft.key
            lexicon._restore(entry)
            added.append(entry)
        elif _rebuild(entry, draft):
            changed.append(entry)
        by_change[draft.key[0]] = entry
    removed = []
    for entry in existing.values():
        lexicon.remove(entry, unlink=True)
        removed.append(entry)
    return MadeEntries(tuple(added), tuple(changed), tuple(removed), by_change)

def _rebuild(entry: Entry, draft: MadeDraft) -> bool:
    # Put the Form, role, and Definition back to what the Change makes, keeping the Definition's ID. Say whether anything changed.
    before = (entry.form, entry.morpheme_role, entry.affix_type, entry.part_of_speech_id, entry.morpheme_ids,
              [(d.glosses, d.terms, d.description, d.concept_reference) for d in entry.definitions])
    entry._form = draft.draft.form
    entry._morpheme_role = MorphemeRole.AFFIX
    entry._affix_type = draft.affix_type
    entry._part_of_speech_id = None
    entry._inflection_class_id = None
    entry._morpheme_ids = []
    definition = entry._definitions[0] if entry._definitions else Definition(0, ())
    definition._glosses = draft.glosses
    definition._terms = ()
    definition._description = draft.description
    definition._concept_reference = None
    entry._definitions = [definition]
    after = (entry.form, entry.morpheme_role, entry.affix_type, entry.part_of_speech_id, entry.morpheme_ids,
             [(d.glosses, d.terms, d.description, d.concept_reference) for d in entry.definitions])
    return after != before

__all__ = ["RULE_PART", "SIDES", "GrammaticalizationChange", "GrammaticalizationEdit", "MadeEntries", "Mark", "carry_made_entries",
           "grammaticalization_preview", "is_grammaticalization_notation", "read_grammaticalization_notation", "renewed_cells"]
