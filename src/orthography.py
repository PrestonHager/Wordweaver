# orthography.py
#
# Orthographies: a Language's conventions for writing its Forms in one of the Project's Scripts.
# An Orthography holds an ordered list of Spelling Rules, and its interface is "spell this Form", "read this text back", and "list the gaps".
# Spelling Rules point at Phonemes by IPA symbol, like Forms do, and at Graphemes by their stable ID.

import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING

from block_composition import CompositionRule, check_layout, layouts_in
from conventions import Conventions, capital_pairs
from entry_spelling import EntrySpellingRule, entry_rules_spelling
from input_method import InputMethod
from lexicon import Entry, Form
from phoneme_classes import PhonemeClasses
from phonology import PhonemeInventory
from sound_context import ANYWHERE, WORD_BOUNDARY, Context, check_context, context_exists
from spelling_context import rule_fits, rule_order_key
from writing import ComponentPlacement, Grapheme, Script, parse_code_point

if TYPE_CHECKING:
    from phonotactics import Syllable
    from spelling_reader import TextReading

class WritingSystemType(IntEnum):
    """A label saying how an Orthography uses its Script. It's only a description and doesn't change spelling."""
    # The values match the WritingSystemType enum in the .proto, so they can be saved as is.
    ALPHABET = 0
    ABJAD = 1
    ABUGIDA = 2
    SYLLABARY = 3
    LOGOGRAPHY = 4
    FEATURAL = 5

    def __str__(self) -> str:
        return self.name.capitalize()

class SpellingUnit(IntEnum):
    """What a Spelling Rule matches: a run of Phonemes, a syllable, or the vowel mark an abugida puts on a consonant."""
    # The values match the SpellingUnit enum in the .proto, so they can be saved as is.
    PHONEMES = 0
    SYLLABLE = 1
    VOWEL_MARK = 2

    def __str__(self) -> str:
        return {SpellingUnit.PHONEMES: "Phonemes", SpellingUnit.SYLLABLE: "Syllable", SpellingUnit.VOWEL_MARK: "Vowel mark"}[self]

# What Spelling.text shows for a Phoneme no Spelling Rule could spell.
GAP_MARK = "?"

class SpellingRule:
    """One Spelling Rule: a Phoneme sequence, the Graphemes it's written with, and where it applies.

    The Graphemes can be empty, for a sequence that isn't written at all, like the vowels of an abjad.
    The context is in the shared A_B notation, like Vowel _ Vowel, and the rule only applies where it fits.
    A rule whose Grapheme was removed from the Script, or whose context names a Phoneme or Class that was removed
    from the Language, is broken, and spells nothing until it's fixed.
    Its unit says how it matches: see SpellingUnit, and syllable_spelling.py for the syllable and vowel mark rules.
    """
    # NOTE: Entry-level rules are kept apart, as EntrySpellingRule in entry_spelling.py.

    def __init__(self, id: int, phonemes: tuple[str, ...], grapheme_ids: tuple[int, ...], context: Context = ANYWHERE,
                 unit: "SpellingUnit" = SpellingUnit.PHONEMES):
        # Rules are made and changed by their Orthography, which hands out the ID.
        self._id = id
        self._phonemes = phonemes
        self._grapheme_ids = grapheme_ids
        self._context = context
        self._unit = SpellingUnit(unit)

    @property
    def id(self) -> int:
        return self._id

    @property
    def phonemes(self) -> tuple[str, ...]:
        """The Phoneme sequence the rule spells, as IPA symbols."""
        return self._phonemes

    @property
    def grapheme_ids(self) -> tuple[int, ...]:
        """The IDs of the Graphemes it writes, in order."""
        return self._grapheme_ids

    @property
    def context(self) -> Context:
        """Where the rule applies, like Vowel _ Vowel. ANYWHERE, the default, means everywhere."""
        return self._context

    @property
    def unit(self) -> SpellingUnit:
        """What the rule matches: Phonemes anywhere, the start of a syllable, or a vowel right after a consonant."""
        return self._unit

    @property
    def notation(self) -> str:
        """The Phoneme sequence written like a Form, like ʃ or ts."""
        return "".join(self._phonemes)

    def __repr__(self) -> str:
        where = f" / {self._context}" if not self._context.is_empty else ""
        unit = "" if self._unit is SpellingUnit.PHONEMES else f" ({self._unit})"
        return f"<SpellingRule {self.id} /{self.notation}/{unit} → {list(self._grapheme_ids)}{where}>"

@dataclass(frozen=True)
class SpelledPiece:
    """One run of a Form's Phonemes and what spelled it.

    `rule` is None for a gap: a Phoneme no Spelling Rule could spell, which then has no Graphemes.
    In an Orthography with syllable rules, a syllable that couldn't be spelled is one gap with all its Phonemes.
    It's an EntrySpellingRule when the whole Entry was spelled by Entry-level rules.
    It's a CompositionRule for a syllable written as one block, and then `parts` holds the pieces the block was composed from.
    A syllable whose block isn't in the Script is a gap that keeps its `parts` too.
    """
    start: int
    phonemes: tuple[str, ...]
    rule: SpellingRule | EntrySpellingRule | CompositionRule | None
    graphemes: tuple[Grapheme, ...]
    parts: tuple["SpelledPiece", ...] = ()

    @property
    def is_gap(self) -> bool:
        return self.rule is None

    @property
    def is_entry_level(self) -> bool:
        """Whether an Entry-level rule spelled this piece, rather than a sound-level one."""
        return isinstance(self.rule, EntrySpellingRule)

    @property
    def is_composed(self) -> bool:
        """Whether this piece is a syllable written as one block by a Composition Rule."""
        return isinstance(self.rule, CompositionRule)

    @property
    def is_missing_block(self) -> bool:
        """Whether this is a syllable the Spelling Rules spelled, but that no block in the Script matches."""
        return self.rule is None and bool(self.parts)

@dataclass(frozen=True)
class Spelling:
    """A Form spelled in an Orthography, as the pieces it was split into."""
    form: Form
    pieces: tuple[SpelledPiece, ...]

    @property
    def graphemes(self) -> tuple[Grapheme, ...]:
        """Every Grapheme in the spelling, in order. Gaps have none."""
        return tuple(g for piece in self.pieces for g in piece.graphemes)

    @property
    def gaps(self) -> tuple[SpelledPiece, ...]:
        """The pieces no Spelling Rule could spell, in order. Each is one Phoneme, or one syllable with syllable rules."""
        return tuple(piece for piece in self.pieces if piece.is_gap)

    @property
    def missing(self) -> tuple[str, ...]:
        """The Phonemes, or syllables, that had no rule, each once, in the order they first show up. A syllable is written like ka."""
        return tuple(dict.fromkeys("".join(piece.phonemes) for piece in self.gaps))

    @property
    def missing_blocks(self) -> tuple[str, ...]:
        """The syllables that were spelled but had no block, each once, like kan. They're in `missing` too."""
        return tuple(dict.fromkeys("".join(piece.phonemes) for piece in self.gaps if piece.is_missing_block))

    @property
    def is_complete(self) -> bool:
        """Whether every Phoneme of the Form was spelled."""
        return not self.gaps

    def text(self, gap: str = GAP_MARK) -> str:
        """The spelling as a string to show, with `gap` for each Phoneme that couldn't be spelled.

        Graphemes without a code point are left out, like Script.text, since they can't be shown yet.
        """
        return "".join(gap if piece.is_gap else "".join(g.text for g in piece.graphemes if g.text is not None)
                       for piece in self.pieces)

    def __str__(self) -> str:
        return self.text()

@dataclass(frozen=True)
class SpellingGap:
    """An Entry whose Form an Orthography can't fully spell, and where it fails."""
    entry: Entry
    spelling: Spelling

    @property
    def missing(self) -> tuple[str, ...]:
        """The Phonemes that had no rule, each once."""
        return self.spelling.missing

    @property
    def positions(self) -> tuple[int, ...]:
        """Where in the Form each unspelled Phoneme is, counting Phonemes from 0."""
        return tuple(piece.start for piece in self.spelling.gaps)

# A code point written out in the Graphemes box, like U+E000, so a Private Use Grapheme can be typed without its font.
_CODE_POINT_TOKEN = re.compile(r"[Uu]\+[0-9A-Fa-f]{4,6}")

class Orthography:
    """A Language's conventions for writing its Forms in one Script.

    It has a name, the Script it writes with, a Writing System Type label, and an ordered list of Spelling Rules.
    Rules are tried longest match first, so a digraph rule like /ʃ/ → "sh" beats single-Phoneme rules.
    A rule with a context only applies where it fits, and of two rules for the same Phonemes that both fit,
    the one with the more specific context wins, then the earlier one.
    Syllable and vowel mark rules need the Form split into syllables, which `syllabify` does (the Language's Phonotactics).
    With Composition Rules, each syllable is written as one block, like Hangul. See block_composition.py.
    """

    def __init__(self, id: int, name: str, script: Script, new_id: Callable[[], int],
                 writing_system_type: WritingSystemType = WritingSystemType.ALPHABET,
                 syllabify: "Callable[[Form], list[Syllable] | None] | None" = None):
        # Orthographies are made by their Language's Orthographies, which hands out the IDs.
        self._id = id
        self._name = name
        self._script = script
        self._new_id = new_id
        self.writing_system_type = writing_system_type
        self._rules: list[SpellingRule] = []
        # The Language's Phonemes and Classes, which rule contexts can name. Its Orthographies set them.
        self._inventory: PhonemeInventory | None = None
        self._classes: PhonemeClasses | None = None
        self._syllabify = syllabify
        # Entry-level rules, by Entry ID, in the order they were added. An Entry has at most one.
        self._entry_rules: dict[int, EntrySpellingRule] = {}
        self._conventions = Conventions(script)
        # Composition Rules, in order. With any, each syllable is written as one block.
        self._composition_rules: list[CompositionRule] = []
        # The Collation Order, as Grapheme IDs. Empty means the Script's Grapheme order.
        self._collation: tuple[int, ...] = ()
        # How a logography is typed: the readings of its Logograms. See input_method.py.
        self._input_method = InputMethod()

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def script(self) -> Script:
        """The Script the Orthography writes with."""
        return self._script

    @property
    def writing_system_type(self) -> WritingSystemType:
        """How the Orthography uses its Script. It's only a label and doesn't change spelling."""
        return self._writing_system_type

    @writing_system_type.setter
    def writing_system_type(self, writing_system_type: WritingSystemType):
        self._writing_system_type = WritingSystemType(writing_system_type)

    @property
    def conventions(self) -> Conventions:
        """Its capitalization, punctuation, and word-break conventions, used when a Sentence is written out in it."""
        return self._conventions

    @property
    def rules(self) -> list[SpellingRule]:
        """The Spelling Rules, in order."""
        return list(self._rules)

    def add_rule(self, phonemes: Iterable[str] | Form, graphemes: Iterable[Grapheme | int], context: Context | None = None,
                 unit: SpellingUnit = SpellingUnit.PHONEMES) -> SpellingRule:
        """Add a Spelling Rule to the end: a Phoneme sequence, the Graphemes it's written with, and where it applies.

        The Phonemes are IPA symbols, or a Form. The Graphemes are Graphemes of this Orthography's Script, or their IDs,
        and can be empty for Phonemes that aren't written.
        The context's sides can each be a Phoneme (or its IPA symbol), a Phoneme Class, WORD_BOUNDARY, or None for anything.
        Leaving it out means the rule applies everywhere.
        A SYLLABLE rule writes a whole syllable, or the start of one, like /ka/ → か.
        A VOWEL_MARK rule writes a vowel that comes right after a consonant in its syllable, like /i/ → ि in Devanagari.
        A vowel mark rule with no Graphemes is the inherent vowel, which the consonant already carries.

        :raises ValueError: If there are no Phonemes, a Grapheme isn't in the Script,
            or the context names a Phoneme or Class that isn't in the Language.
        """
        rule = SpellingRule(self._new_id(), self._check_phonemes(phonemes), self._check_graphemes(graphemes),
                            self._check_context(context), SpellingUnit(unit))
        self._rules.append(rule)
        return rule

    def set_rule(self, rule: SpellingRule, phonemes: Iterable[str] | Form | None = None,
                 graphemes: Iterable[Grapheme | int] | None = None, context: Context | None = None,
                 unit: SpellingUnit | None = None):
        """Change a rule's Phonemes, its Graphemes, its context, its unit, or any of them. None leaves that part as it is.

        Give ANYWHERE as the context to take it off.

        :raises KeyError: If the rule isn't in this Orthography.
        :raises ValueError: Like add_rule. Nothing is changed then.
        """
        self._check(rule)
        new_phonemes = rule._phonemes if phonemes is None else self._check_phonemes(phonemes)
        new_graphemes = rule._grapheme_ids if graphemes is None else self._check_graphemes(graphemes)
        new_context = rule._context if context is None else self._check_context(context)
        rule._phonemes, rule._grapheme_ids, rule._context = new_phonemes, new_graphemes, new_context
        if unit is not None:
            rule._unit = SpellingUnit(unit)

    def leave_out(self, symbols: Iterable[str]) -> list[SpellingRule]:
        """Add a rule that writes nothing for each Phoneme that doesn't have a rule of its own yet, like an abjad's vowels.

        A Phoneme that already has a one-Phoneme rule with no context is skipped, so it keeps its spelling.
        Gives back the rules it added, in order.
        """
        # Only a plain Phoneme rule counts: a syllable or vowel mark rule doesn't spell the Phoneme on its own.
        have = {rule.phonemes for rule in self._rules if rule.context.is_empty and rule.unit is SpellingUnit.PHONEMES}
        added = []
        for symbol in dict.fromkeys(symbols):
            if (symbol,) not in have:
                added.append(self.add_rule([symbol], []))
        return added

    def move_rule(self, rule: SpellingRule, index: int):
        """Move a rule to a new place in the order. Order only matters between rules of the same length.

        :raises KeyError: If the rule isn't in this Orthography.
        """
        self._check(rule)
        self._rules.remove(rule)
        self._rules.insert(max(0, min(index, len(self._rules))), rule)

    def remove_rule(self, rule: SpellingRule):
        """Remove a rule. Its ID is never handed out again.

        :raises KeyError: If the rule isn't in this Orthography.
        """
        self._check(rule)
        self._rules.remove(rule)

    def get_rule(self, id: int) -> SpellingRule | None:
        return next((r for r in self._rules if r.id == id), None)

    def graphemes_of(self, rule: SpellingRule | EntrySpellingRule) -> list[Grapheme | None]:
        """The Graphemes a rule writes, with None for one that's been removed from the Script."""
        return [self._script.get_grapheme(id) for id in rule.grapheme_ids]

    def is_broken(self, rule: SpellingRule | EntrySpellingRule) -> bool:
        """Whether a rule can't spell anything: it writes a Grapheme that's been removed from the Script,
        or, for a sound-level rule, its context names a Phoneme or Class that's been removed from the Language.
        """
        if any(grapheme is None for grapheme in self.graphemes_of(rule)):
            return True
        return isinstance(rule, SpellingRule) and not self.context_is_live(rule)

    def context_is_live(self, rule: SpellingRule) -> bool:
        """Whether the Phonemes and Classes a rule's context names are still in the Language.

        A rule whose context lost one is broken, and isn't saved, the same as an Allophone Rule.
        """
        if self._inventory is None or self._classes is None:
            return True
        return context_exists(rule.context, self._inventory, self._classes)

    def parse_graphemes(self, text: str) -> list[Grapheme]:
        """Read typed text as Graphemes of the Script, one per character, so "sh" is s then h.

        A code point like U+E000 counts as one Grapheme, so Private Use ones can be typed too. Spaces are ignored.

        :raises ValueError: If a character isn't a Grapheme in the Script.
        """
        graphemes = []
        position = 0
        text = "".join(text.split())
        while position < len(text):
            token = _CODE_POINT_TOKEN.match(text, position)
            piece = token.group() if token is not None else text[position]
            code_point = parse_code_point(piece)
            grapheme = self._script.grapheme_for(code_point)
            if grapheme is None:
                raise ValueError(f"{self._script.name} doesn't have a Grapheme for {piece!r}")
            graphemes.append(grapheme)
            position += len(piece)
        return graphemes

    def spell(self, form: Form | Entry) -> Spelling:
        """Spell a Form, or an Entry's Form, in this Orthography.

        At each Phoneme the longest rule that matches, and whose context fits, wins.
        Of rules for the same Phonemes, the one with the more specific context wins, then the earlier one.
        A Phoneme no rule matches is a gap, and spelling carries on after it.
        With syllable or vowel mark rules, the Form is split into syllables first. See syllable_spelling.py.
        An Entry with an Entry-level rule, or built from Morphemes that all have one, is spelled with those first.
        """
        if isinstance(form, Entry):
            by_entry = self._spell_by_entry(form)
            if by_entry is not None:
                return by_entry
            form = form.form
        phonemes = form.phonemes
        # Broken rules are skipped, so their Phonemes show up as gaps until the rule is fixed.
        live = [(rule, tuple(g for g in self.graphemes_of(rule) if g is not None)) for rule in self._rules if not self.is_broken(rule)]
        # Longest first, then the most specific context. sort() is stable, so rules that tie keep their order.
        live.sort(key=lambda pair: rule_order_key(pair[0]), reverse=True)
        if syllable_spelling.uses_syllables(self._rules) or self._composition_rules:
            syllables = self._syllabify(form) if self._syllabify is not None else None
            # Blocks need each syllable spelled on its own, then they're composed. See block_composition.py.
            pieces = syllable_spelling.spell(phonemes, syllables, live, each_syllable=bool(self._composition_rules))
            if self._composition_rules:
                pieces = block_composition.compose(phonemes, syllables, pieces, self._composition_rules, self._script)
            return Spelling(form, pieces)
        pieces = []
        position = 0
        while position < len(phonemes):
            match = next(((rule, graphemes) for rule, graphemes in live if rule_fits(rule, phonemes, position)), None)
            if match is None:
                pieces.append(SpelledPiece(position, phonemes[position:position + 1], None, ()))
                position += 1
                continue
            rule, graphemes = match
            pieces.append(SpelledPiece(position, rule.phonemes, rule, graphemes))
            position += len(rule.phonemes)
        return Spelling(form, tuple(pieces))

    @property
    def input_method(self) -> InputMethod:
        """The input method settings, with the custom readings and picks of the Logograms its Entry-level rules write."""
        return self._input_method

    @property
    def entry_rules(self) -> list[EntrySpellingRule]:
        """The Entry-level Spelling Rules, in the order they were added. Their order doesn't change spelling."""
        return list(self._entry_rules.values())

    def add_entry_rule(self, entry: Entry, graphemes: Iterable[Grapheme | int]) -> EntrySpellingRule:
        """Add an Entry-level Spelling Rule, which writes a whole Entry with Graphemes of the Script, like a logogram.

        It wins over the sound-level rules, so the Entry is always spelled with it.

        :raises ValueError: If the Entry already has one here, there are no Graphemes, or a Grapheme isn't in the Script.
        """
        if entry.id in self._entry_rules:
            raise ValueError(f"/{entry.form}/ already has an Entry-level rule in {self.name}")
        rule = EntrySpellingRule(self._new_id(), entry.id, self._check_entry_graphemes(graphemes))
        self._entry_rules[entry.id] = rule
        return rule

    def set_entry_rule(self, rule: EntrySpellingRule, graphemes: Iterable[Grapheme | int]):
        """Change the Graphemes an Entry-level rule writes.

        :raises KeyError: If the rule isn't in this Orthography.
        :raises ValueError: Like add_entry_rule. Nothing is changed then.
        """
        self._check_entry_rule(rule)
        rule._grapheme_ids = self._check_entry_graphemes(graphemes)

    def remove_entry_rule(self, rule: EntrySpellingRule):
        """Remove an Entry-level rule, so the Entry is spelled by sound again. Its ID is never handed out again.

        :raises KeyError: If the rule isn't in this Orthography.
        """
        self._check_entry_rule(rule)
        del self._entry_rules[rule.entry_id]

    def get_entry_rule(self, id: int) -> EntrySpellingRule | None:
        return next((r for r in self._entry_rules.values() if r.id == id), None)

    def entry_rule_for(self, entry: Entry | int) -> EntrySpellingRule | None:
        """The Entry-level rule for an Entry, or its ID, if it has one."""
        return self._entry_rules.get(entry.id if isinstance(entry, Entry) else entry)

    def _spell_by_entry(self, entry: Entry) -> Spelling | None:
        # The hook for Entry-level rules: the whole Form is one piece, or one piece per Morpheme for a word built from them.
        # A word's Form doesn't always split cleanly into its Morphemes' Forms, so the first piece holds all its Phonemes.
        found = entry_rules_spelling(entry, self._entry_rules, self.graphemes_of)
        if found is None:
            return None
        phonemes = entry.form.phonemes
        pieces = tuple(SpelledPiece(0, phonemes, rule, graphemes) if index == 0 else SpelledPiece(len(phonemes), (), rule, graphemes)
                       for index, (rule, graphemes) in enumerate(found))
        return Spelling(entry.form, pieces)

    def _check_entry_rule(self, rule: EntrySpellingRule):
        if self._entry_rules.get(rule.entry_id) is not rule:
            raise KeyError(f"Entry-level rule {rule.id} isn't in {self.name}")

    def _check_entry_graphemes(self, graphemes: Iterable[Grapheme | int]) -> tuple[int, ...]:
        ids = self._check_graphemes(graphemes)
        if not ids:
            raise ValueError("An Entry-level rule needs the Graphemes the Entry is written with")
        return ids

    def _restore_entry_rule(self, rule: EntrySpellingRule):
        # Put back a rule loaded from a file, keeping its ID.
        self._entry_rules[rule.entry_id] = rule

    def _drop_entry(self, entry: Entry):
        # The Entry was removed from the Lexicon, so its Entry-level rule goes too.
        self._entry_rules.pop(entry.id, None)
    def read(self, text: str, lexicon: Iterable[Entry] = (), check: Callable[[Form], Sequence[object]] | None = None) -> "TextReading":
        """Read text written in this Orthography back into the Forms it spells, word by word.

        Each word gets every Form that spells it, best first, with Forms that Entries in `lexicon` have listed first.
        `check` checks a Form against the Phonotactics, so Forms that pass go before ones that don't.
        Where the text can be read more than one way, each word says why, and where it can't be read, it says where.
        See spelling_reader.SpellingReader.
        """
        # It's imported here, since the reader builds on this module.
        from spelling_reader import SpellingReader
        return SpellingReader(self, lexicon, check).read(text)

    @property
    def composition_rules(self) -> list[CompositionRule]:
        """The Composition Rules, in order. With any, each syllable is written as one block."""
        return list(self._composition_rules)

    @property
    def composes(self) -> bool:
        """Whether the Orthography writes each syllable as one block, which it does once it has a Composition Rule."""
        return bool(self._composition_rules)

    def add_composition_rule(self, placements: Iterable[ComponentPlacement | int]) -> CompositionRule:
        """Add a Composition Rule to the end: the layout of a block, as one placement per Grapheme, like Left + Right + Below.

        Once an Orthography has one, it spells each syllable on its own, then writes it as the block whose Components are
        the syllable's Graphemes, in order, with a rule's placements. The first rule whose block is in the Script wins.
        A syllable no block matches is a gap.

        :raises ValueError: If there are fewer than two placements, or another rule already has this layout.
        """
        rule = CompositionRule(self._new_id(), self._check_layout(placements))
        self._composition_rules.append(rule)
        return rule

    def add_script_layouts(self) -> list[CompositionRule]:
        """Add a Composition Rule for each layout the Script's composed Graphemes use that doesn't have one yet.

        Gives back the rules it added, in the Script's order.
        """
        have = {rule.placements for rule in self._composition_rules}
        return [self.add_composition_rule(layout) for layout in layouts_in(self._script) if layout not in have]

    def set_composition_rule(self, rule: CompositionRule, placements: Iterable[ComponentPlacement | int]):
        """Give a Composition Rule a new layout.

        :raises KeyError: If the rule isn't in this Orthography.
        :raises ValueError: Like add_composition_rule. Nothing is changed then.
        """
        self._check_composition_rule(rule)
        rule._placements = self._check_layout(placements, rule)

    def move_composition_rule(self, rule: CompositionRule, index: int):
        """Move a Composition Rule to a new place in the order.

        Order only matters when two rules with as many placements both find a block for the same Graphemes.

        :raises KeyError: If the rule isn't in this Orthography.
        """
        self._check_composition_rule(rule)
        self._composition_rules.remove(rule)
        self._composition_rules.insert(max(0, min(index, len(self._composition_rules))), rule)

    def remove_composition_rule(self, rule: CompositionRule):
        """Remove a Composition Rule. Its ID is never handed out again. Without any left, syllables aren't composed.

        :raises KeyError: If the rule isn't in this Orthography.
        """
        self._check_composition_rule(rule)
        self._composition_rules.remove(rule)

    def get_composition_rule(self, id: int) -> CompositionRule | None:
        return next((r for r in self._composition_rules if r.id == id), None)

    def _check_composition_rule(self, rule: CompositionRule):
        if self.get_composition_rule(rule.id) is not rule:
            raise KeyError(f"Composition Rule {rule.id} isn't in {self.name}")

    def _check_layout(self, placements: Iterable[ComponentPlacement | int], rule: CompositionRule | None = None) -> tuple[ComponentPlacement, ...]:
        layout = check_layout(placements)
        other = next((r for r in self._composition_rules if r.placements == layout), None)
        if other is not None and other is not rule:
            raise ValueError(f"There's already a Composition Rule for {other.notation}")
        return layout

    def _restore_composition_rule(self, rule: CompositionRule):
        # Put back a rule loaded from a file, keeping its ID. They come back in their saved order.
        self._composition_rules.append(rule)

    def gaps(self, entries: Iterable[Entry]) -> list[SpellingGap]:
        """Every Entry whose Form this Orthography can't fully spell, with where it fails, in the order given.

        It's worked out fresh each time, so it always matches the current rules. Unfinished Entries are left out.
        """
        gaps = []
        for entry in entries:
            if entry.is_unfinished:
                continue
            spelling = self.spell(entry)
            if not spelling.is_complete:
                gaps.append(SpellingGap(entry, spelling))
        return gaps

    def _check(self, rule: SpellingRule):
        if self.get_rule(rule.id) is not rule:
            raise KeyError(f"Spelling Rule {rule.id} isn't in {self.name}")

    @staticmethod
    def _check_phonemes(phonemes: Iterable[str] | Form) -> tuple[str, ...]:
        phonemes = phonemes.phonemes if isinstance(phonemes, Form) else tuple(phonemes)
        phonemes = tuple(p.strip() for p in phonemes)
        if not phonemes or not all(phonemes):
            raise ValueError("A Spelling Rule needs the Phonemes it spells")
        return phonemes

    def _check_context(self, context: Context | None) -> Context:
        # Contexts name the Language's Phonemes and Classes. Without a Language, only the word edge can be checked.
        if self._inventory is None or self._classes is None:
            if context is not None and not all(side is None or side is WORD_BOUNDARY for side in (context.before, context.after)):
                raise ValueError("Only an Orthography in a Language can have a context with Phonemes or Classes")
            return context or ANYWHERE
        return check_context(context, self._inventory, self._classes)

    def _check_graphemes(self, graphemes: Iterable[Grapheme | int]) -> tuple[int, ...]:
        ids = []
        for grapheme in graphemes:
            id = grapheme.id if isinstance(grapheme, Grapheme) else grapheme
            found = self._script.get_grapheme(id)
            if found is None or (isinstance(grapheme, Grapheme) and found is not grapheme):
                raise ValueError(f"That Grapheme isn't in {self._script.name}")
            ids.append(id)
        return tuple(ids)

    def _restore_rule(self, rule: SpellingRule):
        # Put back a rule loaded from a file, keeping its ID. They come back in their saved order.
        self._rules.append(rule)

    @property
    def collation(self) -> list[Grapheme]:
        """The Collation Order the Orthography sets, the Graphemes in the order its spellings are sorted.

        Empty means it doesn't set one, so spellings sort in the Script's Grapheme order. Removed Graphemes are left out.
        """
        found = (self._script.get_grapheme(grapheme_id) for grapheme_id in self._collation)
        return [grapheme for grapheme in found if grapheme is not None]

    def set_collation(self, graphemes: Iterable[Grapheme | int]):
        """Set the Collation Order. Leave it empty to sort in the Script's Grapheme order again.

        Graphemes it doesn't list sort after the ones it does, in the Script's order. A capital it doesn't list sorts
        with its small letter, so "Ka" and "ka" sit together.

        :raises ValueError: If a Grapheme isn't in the Script, or is listed twice.
        """
        ids = self._check_graphemes(graphemes)
        if len(set(ids)) != len(ids):
            raise ValueError("A Grapheme can only be in the Collation Order once")
        self._collation = ids

    def collation_key(self, spelling: Spelling) -> tuple[int, ...]:
        """A sort key for a spelling, so spellings sort in the Collation Order, or the Script's Grapheme order without one.

        Gaps are skipped, since they aren't written with any Grapheme.
        """
        ranks = self._collation_ranks()
        last = len(ranks)
        return tuple(ranks.get(grapheme.id, last) for grapheme in spelling.graphemes)

    def _collation_ranks(self) -> dict[int, int]:
        # Each Grapheme's place: the listed ones first, then the rest in Script order.
        listed = [grapheme.id for grapheme in self.collation]
        unlisted = [grapheme.id for grapheme in self._script if grapheme.id not in set(listed)]
        ranks = {grapheme_id: rank for rank, grapheme_id in enumerate(listed + unlisted)}
        # A capital sorts with its small letter, unless the Collation Order puts it somewhere of its own.
        for code_point, capital in capital_pairs(self._script).items():
            small = self._script.grapheme_for(code_point)
            if small is not None and capital.id not in listed:
                ranks[capital.id] = ranks[small.id]
        return ranks

    def _move_to(self, script: Script, new_ids: dict[int, int]):
        # Write with another Script from now on (see script_change.py). The Graphemes it wrote with are there now,
        # with the same IDs, or as the ones `new_ids` gives for them.
        def ids(old: tuple[int, ...]) -> tuple[int, ...]:
            return tuple(new_ids.get(id, id) for id in old)
        for rule in self._rules:
            rule._grapheme_ids = ids(rule._grapheme_ids)
        for entry_rule in self._entry_rules.values():
            entry_rule._grapheme_ids = ids(entry_rule._grapheme_ids)
        self._collation = ids(self._collation)
        self._script = script
        self._conventions._move_to(script, new_ids)

    def __iter__(self) -> Iterator[SpellingRule]:
        return iter(list(self._rules))

    def __len__(self) -> int:
        return len(self._rules)

    def __repr__(self) -> str:
        return f"<Orthography {self.id} {self.name!r} in {self._script.name}: {len(self._rules)} Spelling Rules>"

class Orthographies:
    """A Language's Orthographies, in order, with one marked as primary while there are any."""

    def __init__(self, new_id: Callable[[], int], inventory: PhonemeInventory | None = None, classes: PhonemeClasses | None = None,
                 syllabify: "Callable[[Form], list[Syllable] | None] | None" = None):
        """
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        :param inventory: The Language's Phonemes, which Spelling Rule contexts can name.
        :param classes: The Language's Phoneme Classes, which Spelling Rule contexts can name too.
        :param syllabify: Splits a Form into syllables, for syllable and vowel mark rules. It's the Language's Phonotactics.syllabify.
        """
        self._new_id = new_id
        self._inventory = inventory
        self._classes = classes
        self._syllabify = syllabify
        self._orthographies: list[Orthography] = []
        self._primary: Orthography | None = None

    @property
    def primary(self) -> Orthography | None:
        """The primary Orthography, or None if there aren't any. The first one added is primary until another is picked."""
        return self._primary

    @primary.setter
    def primary(self, orthography: Orthography):
        """:raises KeyError: If the Orthography isn't in this Language."""
        self._check(orthography)
        self._primary = orthography

    def add(self, name: str, script: Script, writing_system_type: WritingSystemType = WritingSystemType.ALPHABET) -> Orthography:
        """Make a new Orthography with no Spelling Rules yet, writing with one of the Project's Scripts.

        :raises ValueError: If the name is blank or another of the Language's Orthographies already has it.
        """
        orthography = Orthography(self._new_id(), self._check_name(name), script, self._new_id, writing_system_type)
        self._restore(orthography)
        return orthography

    def rename(self, orthography: Orthography, name: str):
        """:raises KeyError: If the Orthography isn't in this Language.
        :raises ValueError: If the name is blank or another Orthography already has it.
        """
        self._check(orthography)
        orthography._name = self._check_name(name, orthography)

    def remove(self, orthography: Orthography):
        """Remove an Orthography and its Spelling Rules. Their IDs are never handed out again.

        If it was primary, the first one left becomes primary.

        :raises KeyError: If the Orthography isn't in this Language.
        """
        self._check(orthography)
        self._orthographies.remove(orthography)
        if self._primary is orthography:
            self._primary = self._orthographies[0] if self._orthographies else None

    def move(self, orthography: Orthography, index: int):
        """Move an Orthography to a new place in the order. It doesn't change which one is primary.

        :raises KeyError: If the Orthography isn't in this Language.
        """
        self._check(orthography)
        self._orthographies.remove(orthography)
        self._orthographies.insert(max(0, min(index, len(self._orthographies))), orthography)

    def get(self, id: int) -> Orthography | None:
        return next((o for o in self._orthographies if o.id == id), None)

    def find(self, name: str) -> Orthography | None:
        """Find an Orthography by name, ignoring case and spaces around it."""
        key = name.strip().casefold()
        return next((o for o in self._orthographies if o.name.casefold() == key), None)

    def using(self, script: Script) -> list[Orthography]:
        """The Orthographies that write with a Script."""
        return [o for o in self._orthographies if o.script is script]

    def by_primary(self) -> list[Orthography]:
        """Every Orthography, with the primary one first and the rest in order. Handy for showing spellings."""
        return sorted(self._orthographies, key=lambda o: o is not self._primary)

    def _check(self, orthography: Orthography):
        if self.get(orthography.id) is not orthography:
            raise KeyError(f"Orthography {orthography.id} isn't in this Language")

    def _check_name(self, name: str, orthography: Orthography | None = None) -> str:
        # Names are unique in a Language, so the Lexicon and pickers can tell them apart.
        name = name.strip()
        if not name:
            raise ValueError("An Orthography needs a name")
        other = self.find(name)
        if other is not None and other is not orthography:
            raise ValueError(f"There's already an Orthography called {other.name!r}")
        return name

    def _restore(self, orthography: Orthography):
        # Put back an Orthography, keeping its ID. The first one is primary until another is picked.
        orthography._inventory, orthography._classes = self._inventory, self._classes
        if orthography._syllabify is None:
            orthography._syllabify = self._syllabify
        self._orthographies.append(orthography)
        if self._primary is None:
            self._primary = orthography

    def _drop_entry(self, entry: Entry):
        # The Entry was removed from the Lexicon, so the Entry-level rules that spell it go too.
        for orthography in self._orthographies:
            orthography._drop_entry(entry)

    def _drop_script(self, script: Script):
        # The Script was removed from the Project, so the Orthographies that write with it go too.
        for orthography in self.using(script):
            self.remove(orthography)

    def __iter__(self) -> Iterator[Orthography]:
        return iter(list(self._orthographies))

    def __len__(self) -> int:
        return len(self._orthographies)

    def __contains__(self, orthography: Orthography) -> bool:
        return self.get(orthography.id) is orthography

__all__ = ["CompositionRule", "EntrySpellingRule", "GAP_MARK", "Orthographies", "Orthography", "SpelledPiece", "Spelling", "SpellingGap", "SpellingRule", "SpellingUnit",
           "WritingSystemType"]

# At the end, since it uses SpelledPiece and SpellingUnit from here.
import block_composition  # noqa: E402
import syllable_spelling  # noqa: E402
