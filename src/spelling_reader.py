# spelling_reader.py
#
# Reading spelled text back into Forms: the Writing module's "read this text back" entry point.
# Reading back is ambiguous in general (abjad vowels that aren't written, two rules writing the same Graphemes),
# so it gives back every Form that spells the text, ranked, and says why there's more than one.
#
# It works by guessing and checking. Step sources read the Orthography's rules backwards to guess the Phonemes behind
# each run of Graphemes, and a guess is only kept if spelling it forwards gives back exactly the same Graphemes.
# That way contexts, longest match first, and rule order are all handled by Orthography.spell, and a new kind of rule
# (syllables, whole Entries) only needs a step source of its own.

import heapq
import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import NamedTuple

from block_composition import CompositionRule, decompose
from conventions import Capitalization, WordBreak, capital_pairs
from lexicon import Entry, Form
from orthography import EntrySpellingRule, Orthography, Spelling, SpellingRule, SpellingUnit
from writing import Grapheme, parse_code_point

class ReadStep(NamedTuple):
    """One guess from a step source: the Phonemes behind the Graphemes from where it starts up to `end`.

    A step with `end` where it started reads no Graphemes at all, for Phonemes that aren't written, like an abjad's vowels.
    """
    end: int
    phonemes: tuple[str, ...]

# A step source gets a word's Grapheme IDs and a position in them, and guesses what Phonemes could be written there.
# Each kind of Spelling Rule has one, so new kinds of rule plug in next to the others.
StepSource = Callable[[tuple[int, ...], int], Iterable[ReadStep]]

def _rule_steps(orthography: Orthography, units: frozenset[SpellingUnit]) -> StepSource:
    # Read the Orthography's unbroken rules of these units backwards: a rule that writes Graphemes is a step over them,
    # and one that writes nothing is a step that reads no Graphemes.
    written: dict[int, list[tuple[tuple[int, ...], tuple[str, ...]]]] = {}
    silent: list[tuple[str, ...]] = []
    seen = set()
    for rule in orthography.rules:
        key = (rule.phonemes, rule.grapheme_ids)
        if rule.unit not in units or orthography.is_broken(rule) or key in seen:
            continue
        seen.add(key)
        if rule.grapheme_ids:
            written.setdefault(rule.grapheme_ids[0], []).append((rule.grapheme_ids, rule.phonemes))
        else:
            silent.append(rule.phonemes)

    def steps(ids: tuple[int, ...], position: int) -> Iterator[ReadStep]:
        if position < len(ids):
            for grapheme_ids, phonemes in written.get(ids[position], ()):
                end = position + len(grapheme_ids)
                if ids[position:end] == grapheme_ids:
                    yield ReadStep(end, phonemes)
        for phonemes in silent:
            yield ReadStep(position, phonemes)
    return steps

def sound_rule_steps(orthography: Orthography) -> StepSource:
    """The step source for an Orthography's Phonemes Spelling Rules, read backwards.

    Broken rules are left out, since they don't spell anything. Contexts aren't checked here: the reader checks
    every guess by spelling it forwards, which is where contexts and rule order come in.
    """
    return _rule_steps(orthography, frozenset({SpellingUnit.PHONEMES}))

def syllable_rule_steps(orthography: Orthography) -> StepSource:
    """The step source for an Orthography's syllable and vowel mark rules (#100), read backwards.

    An inherent vowel (a vowel mark rule that writes nothing) is a step that reads no Graphemes, like an abjad's vowels,
    so it counts as left out. Whether a syllable rule or a mark fits where it's guessed is up to spelling forwards,
    which splits the guess into syllables.
    """
    return _rule_steps(orthography, frozenset({SpellingUnit.SYLLABLE, SpellingUnit.VOWEL_MARK}))

def block_steps(orthography: Orthography, inner: Sequence[StepSource], limit: int = 200) -> StepSource:
    """The step source for blocks written by an Orthography's Composition Rules (#102), like Hangul 간.

    A block whose layout is one of the rules' is split into its Components (block_composition.decompose),
    and those are read with the `inner` sources as one syllable. Each whole reading is one step over the block.
    Blocks with any other layout are left alone, so they're only read if a rule writes them.
    """
    layouts = {rule.placements for rule in orthography.composition_rules}
    script = orthography.script
    cache: dict[int, list[tuple[str, ...]]] = {}

    def readings(block_id: int) -> list[tuple[str, ...]]:
        if block_id not in cache:
            block = script.get_grapheme(block_id)
            found: list[tuple[str, ...]] = []
            if block is not None and block.is_composed and tuple(c.placement for c in block.components) in layouts:
                parts = _ids(decompose(block, script))
                found = list(_Search(parts, inner, 1, limit))
            cache[block_id] = found
        return cache[block_id]

    def steps(ids: tuple[int, ...], position: int) -> Iterator[ReadStep]:
        if position < len(ids):
            for phonemes in readings(ids[position]):
                yield ReadStep(position + 1, phonemes)
    return steps

def default_sources(orthography: Orthography) -> list[StepSource]:
    """The step sources for every kind of Spelling Rule an Orthography has."""
    # Entry-level rules (#99) don't need a source: a rule only knows its Entry's ID, and the reader's Entry index
    # already spells each Lexicon Entry with spell(entry), logograms and Morpheme-built words included.
    sources = [sound_rule_steps(orthography), syllable_rule_steps(orthography)]
    if orthography.composition_rules:
        sources.append(block_steps(orthography, list(sources)))
    return sources

@dataclass(frozen=True)
class ReadPiece:
    """One run of a read word: the Graphemes from `start` up to `end`, and the Phonemes and rule behind them.

    The positions count Graphemes in the word from 0. A piece for Phonemes that aren't written has `start == end`.
    """
    start: int
    end: int
    phonemes: tuple[str, ...]
    # An EntrySpellingRule for a word read as a logogram, and a CompositionRule for a block.
    rule: SpellingRule | EntrySpellingRule | CompositionRule | None

    @property
    def is_left_out(self) -> bool:
        """Whether the piece's Phonemes aren't written at all, like an abjad's vowels."""
        return self.start == self.end

@dataclass(frozen=True)
class Candidate:
    """One Form a word could be, with how it's spelled and the Lexicon Entries that have it."""
    form: Form
    spelling: Spelling
    pieces: tuple[ReadPiece, ...]
    entries: tuple[Entry, ...] = ()
    breaks_phonotactics: bool = False

    @property
    def is_entry(self) -> bool:
        """Whether a Lexicon Entry has this Form, spelled this way."""
        return bool(self.entries)

    @property
    def left_out(self) -> tuple[str, ...]:
        """The Phonemes of this reading that aren't written in the text, in order."""
        return tuple(p for piece in self.pieces if piece.is_left_out for p in piece.phonemes)

class FailureKind(Enum):
    """Why a word couldn't be read."""
    NOT_IN_SCRIPT = "not in the Script"
    NO_RULE = "no Spelling Rule writes it"
    NO_FIT = "no Spelling Rule fits there"

@dataclass(frozen=True)
class ReadFailure:
    """Where a word couldn't be read: the character in the text, and why."""
    position: int
    text: str
    kind: FailureKind

    @property
    def message(self) -> str:
        if self.kind is FailureKind.NOT_IN_SCRIPT:
            return f"⟨{self.text}⟩ at character {self.position + 1} isn't a Grapheme in the Script"
        if self.kind is FailureKind.NO_RULE:
            return f"No Spelling Rule writes ⟨{self.text}⟩ at character {self.position + 1}"
        if self.text:
            return f"No Spelling Rule fits ⟨{self.text}⟩ at character {self.position + 1}, so the rules that write it must apply somewhere else"
        return f"No Spelling Rule fits the end of the word at character {self.position + 1}"

    def __str__(self) -> str:
        return self.message

@dataclass(frozen=True)
class Ambiguity:
    """A spot in a word where the readings differ, which is why the word has more than one candidate Form.

    `start` and `end` count Graphemes in the word. When they're the same, the spot is between two Graphemes,
    and the readings differ in what isn't written there, like an abjad's vowels. Otherwise the same Graphemes
    are written by different rules. Each reading is a Phoneme sequence, and an empty one means nothing goes there.
    """
    start: int
    end: int
    graphemes: tuple[Grapheme, ...]
    readings: tuple[tuple[str, ...], ...]
    before: Grapheme | None = None
    after: Grapheme | None = None

    @property
    def is_left_out(self) -> bool:
        """Whether the readings differ in Phonemes that aren't written, rather than in how written Graphemes are read."""
        return self.start == self.end

    @property
    def message(self) -> str:
        choices = " or ".join(f"/{''.join(r)}/" if r else "nothing" for r in self.readings)
        if not self.is_left_out:
            return f"⟨{_text(self.graphemes)}⟩ can be read as {choices}"
        if self.before is None and self.after is None:
            where = "in the word"
        elif self.before is None:
            where = f"before ⟨{_text((self.after,))}⟩"  # pyright: ignore[reportArgumentType]  It's not None here.
        elif self.after is None:
            where = f"after ⟨{_text((self.before,))}⟩"
        else:
            where = f"between ⟨{_text((self.before,))}⟩ and ⟨{_text((self.after,))}⟩"
        return f"Phonemes that aren't written can go {where}: {choices}"

    def __str__(self) -> str:
        return self.message

@dataclass(frozen=True)
class WordReading:
    """One word of a read text, and every Form it could be, best first.

    Forms that Lexicon Entries have come first. `failure` says where reading failed, when nothing fits.
    `truncated` means there were too many ways to read it, so only the first ones were tried. Entries are always found.
    """
    text: str
    start: int
    graphemes: tuple[Grapheme, ...]
    candidates: tuple[Candidate, ...]
    ambiguities: tuple[Ambiguity, ...] = ()
    failure: ReadFailure | None = None
    truncated: bool = False

    @property
    def best(self) -> Candidate | None:
        return self.candidates[0] if self.candidates else None

    @property
    def forms(self) -> tuple[Form, ...]:
        return tuple(c.form for c in self.candidates)

    @property
    def is_read(self) -> bool:
        """Whether at least one Form spells the word."""
        return bool(self.candidates)

    @property
    def is_ambiguous(self) -> bool:
        """Whether more than one Form spells the word."""
        return len(self.candidates) > 1

@dataclass(frozen=True)
class TextReading:
    """A text read back into Forms, word by word."""
    text: str
    words: tuple[WordReading, ...]

    @property
    def failures(self) -> tuple[ReadFailure, ...]:
        """Where reading failed, one for each word that couldn't be read, in order."""
        return tuple(word.failure for word in self.words if word.failure is not None)

    @property
    def is_read(self) -> bool:
        """Whether every word could be read."""
        return all(word.is_read for word in self.words)

    @property
    def is_ambiguous(self) -> bool:
        """Whether some word can be read more than one way."""
        return any(word.is_ambiguous for word in self.words)

    @property
    def forms(self) -> tuple[Form | None, ...]:
        """The best Form for each word, or None for a word that couldn't be read."""
        return tuple(word.best.form if word.best is not None else None for word in self.words)

def _text(graphemes: Iterable[Grapheme]) -> str:
    return "".join(g.text if g.text is not None else "?" for g in graphemes)

# A code point written out, like U+E000, which counts as one Grapheme, the same as Orthography.parse_graphemes.
_CODE_POINT_TOKEN = re.compile(r"[Uu]\+[0-9A-Fa-f]{4,6}")
_WORD = re.compile(r"\S+")

class SpellingReader:
    """Reads text written in an Orthography back into the Forms it spells.

    Make one for a batch of reading, since it spells the whole Lexicon once up front to find Entries quickly.
    It doesn't follow later changes to the rules or the Lexicon.
    """

    def __init__(self, orthography: Orthography, lexicon: Iterable[Entry] = (), check: Callable[[Form], Sequence[object]] | None = None,
                 sources: Sequence[StepSource] | None = None, left_out_in_a_row: int = 1, limit: int = 200, search_limit: int = 20_000):
        """
        :param orthography: The Orthography the text is written in.
        :param lexicon: The Entries to look for. Forms they have are listed first and marked.
        :param check: Checks a Form against the Phonotactics, giving back what it breaks. Forms that pass go before ones that don't.
        :param sources: The step sources to guess with. It's every kind of rule the Orthography has by default.
        :param left_out_in_a_row: How many Phoneme runs that aren't written can follow each other, like one vowel between
            two consonants of an abjad. More than that is never guessed, so reading always ends.
        :param limit: The most candidate Forms to find for one word, not counting Lexicon Entries, which are always found.
            An abjad word with a few consonants can have thousands, so readings that leave the fewest Phonemes out are found first.
        :param search_limit: How many steps to try for one word before giving up on finding more readings.
        """
        self.orthography = orthography
        self._check = check
        self._sources = list(sources) if sources is not None else default_sources(orthography)
        self._left_out_in_a_row = left_out_in_a_row
        self._limit = limit
        self._search_limit = search_limit
        # Undo the Orthography's conventions (#105) where that's clear: a separator Grapheme, or a one-Grapheme
        # punctuation mark, ends a word, and with sentence capitals, a word's first Grapheme is read as its small letter.
        # A Grapheme that a Spelling Rule writes is always read as itself.
        written = {id for rule in orthography.rules if not orthography.is_broken(rule) for id in rule.grapheme_ids}
        written.update(id for rule in orthography.entry_rules if not orthography.is_broken(rule) for id in rule.grapheme_ids)
        conventions = orthography.conventions
        breaks = {ids[0] for mark, ids in conventions.punctuation.items() if len(ids) == 1 and not conventions.is_broken(mark)}
        if conventions.word_break is WordBreak.SEPARATOR and conventions.separator_id is not None and not conventions.separator_is_broken:
            breaks.add(conventions.separator_id)
        self._breaks = breaks - written
        self._small: dict[int, Grapheme] = {}
        if conventions.capitalization is Capitalization.SENTENCE_START:
            for code_point, capital in capital_pairs(orthography.script).items():
                small = orthography.script.grapheme_for(code_point)
                if small is not None and capital.id not in written:
                    self._small.setdefault(capital.id, small)
        # The Lexicon, by how each Entry is spelled, so Entries are found even when there are too many readings to try.
        self._entries: dict[tuple[int, ...], list[Entry]] = {}
        for entry in lexicon:
            if entry.is_unfinished:
                continue
            spelling = orthography.spell(entry)
            if spelling.is_complete:
                self._entries.setdefault(_ids(spelling.graphemes), []).append(entry)

    def read(self, text: str) -> TextReading:
        """Read text back into Forms, one word at a time. Words are split at spaces.

        A punctuation mark the Script doesn't have a Grapheme for also splits words, so "ka, ta." reads as two words.
        So do the Orthography's separator and the Graphemes its punctuation marks are written with, and with
        sentence capitals, a capital at the start of a word is read as its small letter, unless a rule writes them.
        Type a Grapheme as itself, or as a code point like U+E000.
        """
        words = []
        for match in _WORD.finditer(text):
            words.extend(self._read_chunk(match.group(), match.start()))
        return TextReading(text, tuple(words))

    def _read_chunk(self, chunk: str, offset: int) -> list[WordReading]:
        # Split one run of text without spaces into words at punctuation, and read each one.
        words = []
        graphemes: list[Grapheme] = []
        start = offset
        unknown: ReadFailure | None = None
        position = 0
        while position < len(chunk):
            token = _CODE_POINT_TOKEN.match(chunk, position)
            piece = token.group() if token is not None else chunk[position]
            grapheme = self.orthography.script.grapheme_for(parse_code_point(piece))
            if grapheme is not None and not graphemes and grapheme.id in self._small:
                grapheme = self._small[grapheme.id]
            if (grapheme is None and unicodedata.category(piece[0]).startswith("P") and token is None) or \
                    (grapheme is not None and grapheme.id in self._breaks):
                # Punctuation ends the word, unless the Script has a Grapheme for it.
                if graphemes or unknown is not None:
                    words.append(self._word(chunk[start - offset:position], start, graphemes, unknown))
                graphemes, unknown = [], None
                start = offset + position + len(piece)
            elif grapheme is None:
                if unknown is None:
                    unknown = ReadFailure(offset + position, piece, FailureKind.NOT_IN_SCRIPT)
            else:
                graphemes.append(grapheme)
            position += len(piece)
        if graphemes or unknown is not None:
            words.append(self._word(chunk[start - offset:], start, graphemes, unknown))
        return words

    def _word(self, text: str, start: int, graphemes: list[Grapheme], unknown: ReadFailure | None) -> WordReading:
        if unknown is not None:
            return WordReading(text, start, tuple(graphemes), (), failure=unknown)
        return self.read_graphemes(graphemes, text, start)

    def read_graphemes(self, graphemes: Sequence[Grapheme], text: str | None = None, start: int = 0) -> WordReading:
        """Read one word, given as its Graphemes, back into every Form that spells it.

        :param text: The word as it was typed, for showing. It's the Graphemes' text by default.
        :param start: Where the word starts in the whole text, so failures can say where they are.
        """
        graphemes = tuple(graphemes)
        ids = _ids(graphemes)
        text = _text(graphemes) if text is None else text
        search = _Search(ids, self._sources, self._left_out_in_a_row, self._search_limit)
        candidates: dict[tuple[str, ...], Candidate] = {}
        closest: Spelling | None = None
        truncated = False
        for phonemes in search:
            spelling = self.orthography.spell(Form(phonemes))
            if spelling.is_complete and _ids(spelling.graphemes) == ids:
                candidates.setdefault(phonemes, self._candidate(spelling, ids))
                if len(candidates) >= self._limit:
                    truncated = True
                    break
            elif closest is None:
                closest = spelling
        truncated = truncated or search.truncated
        furthest = search.furthest
        # Entries are always there, even if the search was cut short.
        for entry in self._entries.get(ids, ()):
            phonemes = entry.form.phonemes
            if phonemes not in candidates:
                candidates[phonemes] = self._candidate(self.orthography.spell(entry), ids)
        ranked = tuple(sorted(candidates.values(), key=self._rank))
        failure = None
        if not ranked:
            failure = self._failure(graphemes, text, start, ids, furthest, closest)
        return WordReading(text, start, graphemes, ranked, _ambiguities(graphemes, ranked), failure, truncated)

    def _candidate(self, spelling: Spelling, ids: tuple[int, ...]) -> Candidate:
        pieces = []
        position = 0
        for piece in spelling.pieces:
            pieces.append(ReadPiece(position, position + len(piece.graphemes), piece.phonemes, piece.rule))
            position += len(piece.graphemes)
        entries = tuple(e for e in self._entries.get(ids, ()) if e.form == spelling.form)
        breaks = bool(self._check(spelling.form)) if self._check is not None else False
        return Candidate(spelling.form, spelling, tuple(pieces), entries, breaks)

    @staticmethod
    def _rank(candidate: Candidate) -> tuple:
        # Lexicon Entries first, then Forms the Phonotactics allow, then the fewest Phonemes left out of the writing,
        # then the fewest pieces (so a digraph is read as one Phoneme first), then alphabetically, so it's always the same.
        return (not candidate.is_entry, candidate.breaks_phonotactics, len(candidate.left_out), len(candidate.pieces), str(candidate.form))

    def _failure(self, graphemes: tuple[Grapheme, ...], text: str, start: int, ids: tuple[int, ...],
                 furthest: int, closest: Spelling | None) -> ReadFailure:
        # Say where reading stopped. If no guess got to the end, it's the furthest Grapheme any of them reached.
        if furthest < len(ids):
            written = any(step.end > furthest for source in self._sources for step in source(ids, furthest))
            kind = FailureKind.NO_FIT if written else FailureKind.NO_RULE
            return ReadFailure(_offset(graphemes, text, start, furthest), _text(graphemes[furthest:furthest + 1]), kind)
        # Every Grapheme can be read, but spelling the guesses forwards never gives the text back,
        # so a rule's context doesn't fit. Point at the first piece a guess spells differently from the text.
        at = 0
        for piece in closest.pieces if closest is not None else ():
            written = _ids(piece.graphemes)
            if piece.is_gap or ids[at:at + len(written)] != written:
                break
            at += len(written)
        at = min(at, len(ids))
        return ReadFailure(_offset(graphemes, text, start, at), _text(graphemes[at:at + 1]), FailureKind.NO_FIT)

class _Search:
    """Every way the step sources can read a word's Graphemes, as Phoneme sequences, without repeats.

    The ones that leave the fewest Phonemes out of the writing come first, so cutting the search short keeps the likeliest.
    After going through it, `furthest` is how many Graphemes the furthest reading got through,
    and `truncated` is whether it gave up after `limit` steps.
    """

    def __init__(self, ids: tuple[int, ...], sources: Sequence[StepSource], left_out_in_a_row: int, limit: int):
        self.ids = ids
        self.sources = sources
        self.left_out_in_a_row = left_out_in_a_row
        self.limit = limit
        self.furthest = 0
        self.truncated = False

    def __iter__(self) -> Iterator[tuple[str, ...]]:
        found = set()
        count = 0
        # Each entry is (Phonemes left out so far, how far back it is, a tie breaker, position, left out in a row, Phonemes).
        # Going furthest first among ties gets to whole readings quickly.
        queue: list[tuple[int, int, int, int, int, tuple[str, ...]]] = [(0, 0, 0, 0, 0, ())]
        while queue:
            count += 1
            if count > self.limit:
                self.truncated = True
                return
            left_out, _, _, position, in_a_row, phonemes = heapq.heappop(queue)
            self.furthest = max(self.furthest, position)
            if position == len(self.ids) and phonemes and phonemes not in found:
                found.add(phonemes)
                yield phonemes
            for source in self.sources:
                for step in source(self.ids, position):
                    if step.end == position:
                        if in_a_row < self.left_out_in_a_row:
                            heapq.heappush(queue, (left_out + len(step.phonemes), -position, count, position, in_a_row + 1, phonemes + step.phonemes))
                    elif step.end > position:
                        heapq.heappush(queue, (left_out, -step.end, count, step.end, 0, phonemes + step.phonemes))

def _ids(graphemes: Iterable[Grapheme]) -> tuple[int, ...]:
    return tuple(g.id for g in graphemes)

def _offset(graphemes: tuple[Grapheme, ...], text: str, start: int, index: int) -> int:
    # Where the Grapheme at `index` is in the whole text. Graphemes typed as U+XXXX take more than one character.
    position = 0
    for grapheme in graphemes[:index]:
        if grapheme.text is not None and text.startswith(grapheme.text, position):
            position += len(grapheme.text)
        else:
            token = _CODE_POINT_TOKEN.match(text, position)
            position += len(token.group()) if token is not None else 1
    return start + position

def _ambiguities(graphemes: tuple[Grapheme, ...], candidates: Sequence[Candidate]) -> tuple[Ambiguity, ...]:
    # Find where the readings differ. A cut is a spot between Graphemes that no candidate reads across,
    # so each candidate reads the Graphemes between two cuts on its own. Things that aren't written sit right at a cut.
    if len(candidates) < 2:
        return ()
    count = len(graphemes)
    cuts = [p for p in range(count + 1)
            if not any(piece.start < p < piece.end for c in candidates for piece in c.pieces)]
    spots = []
    for i, cut in enumerate(cuts):
        spots.append((cut, cut))
        if i + 1 < len(cuts):
            spots.append((cut, cuts[i + 1]))
    ambiguities = []
    for start, end in spots:
        readings: dict[tuple[str, ...], None] = {}
        for candidate in candidates:
            if start == end:
                reading = tuple(p for piece in candidate.pieces if piece.is_left_out and piece.start == start for p in piece.phonemes)
            else:
                reading = tuple(p for piece in candidate.pieces if start <= piece.start and piece.end <= end
                                and not (piece.is_left_out and piece.start in (start, end)) for p in piece.phonemes)
            readings.setdefault(reading)
        if len(readings) > 1:
            before = graphemes[start - 1] if start == end and start > 0 else None
            after = graphemes[end] if start == end and end < count else None
            ambiguities.append(Ambiguity(start, end, graphemes[start:end], tuple(readings), before, after))
    return tuple(ambiguities)

def read(orthography: Orthography, text: str, lexicon: Iterable[Entry] = (), check: Callable[[Form], Sequence[object]] | None = None) -> TextReading:
    """Read text written in an Orthography back into Forms. See SpellingReader."""
    return SpellingReader(orthography, lexicon, check).read(text)

__all__ = ["Ambiguity", "Candidate", "FailureKind", "ReadFailure", "ReadPiece", "ReadStep", "SpellingReader", "StepSource", "TextReading",
           "WordReading", "block_steps", "default_sources", "read", "sound_rule_steps", "syllable_rule_steps"]
