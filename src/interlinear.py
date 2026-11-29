# interlinear.py
#
# Interlinear Glosses: a Sentence laid out the way linguists show examples, in four lines.
#
#     Shati   mira.
#     ʃat-i   mira
#     cat-PL  see
#     ‘The cats see.’
#
# The first line is the Sentence spelled in an Orthography, the second its Morpheme breakdown, the third a Gloss for each
# Morpheme, and the last the free translation. Each word is one column, so its three lines can be lined up.
# It's built fresh from the Sentence's tokens each time, and has no Qt in it, so exports like LaTeX can use it too.
#
# The breakdown follows the Leipzig Glossing Rules (https://www.eva.mpg.de/lingua/resources/glossing-rules.php):
# - Morphemes are split by hyphens, in both lines, so they line up one to one: ʃat-i over cat-PL.
# - The Values one Affix marks, like a fused past plural, are joined with a period: PST.PL.
# - A Value with no Affix of its own, like an unmarked singular or an Irregular Form, goes on the Root's Gloss with a period:
#   ʃat over cat.SG, or went over go.PST.
# - A Value marked by a Root change goes on with a backslash, since it has no Morpheme to split off: sang over sing\PST.
# - An infix goes in angle brackets with no hyphen: s<um>ulat over write<AV>.
# - A circumfix is glossed on both sides of what it wraps: ge-spiel-t over PTCP-play-PTCP.

import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from grammar import Grammar, Value
from lexicon import AffixType, Entry, Lexicon
from orthography import Orthography
from texts import NO_FORM, OPENING_PUNCTUATION, ResolvedToken, Sentence, SpelledToken, UnknownWordToken

if TYPE_CHECKING:
    from wordweaver_project import Language

# The Gloss for a Morpheme with no Gloss yet, and for a word that isn't in the Lexicon.
NO_GLOSS = "?"
# Shown between columns when the lines are written out as plain text.
COLUMN_GAP = "  "
# What splits a Gloss into pieces: hyphens between Morphemes, periods between fused Values, a backslash before a Root change,
# angle brackets around an infix, and = for a clitic.
_GLOSS_SEPARATORS = re.compile(r"([-.=\\<>])")
# A grammatical gloss: capitals and digits, with at least one capital, like PST or 3SG.
_GRAMMATICAL = re.compile(r"(\d*)([A-Z][A-Z0-9]*)")

class OrthographyChoice(Enum):
    """Which Orthography to spell the Interlinear Gloss's first line in, when it isn't one picked by hand."""
    # The Language's primary Orthography, or IPA if it has none.
    PRIMARY = "primary"

PRIMARY = OrthographyChoice.PRIMARY

@dataclass(frozen=True)
class InterlinearWord:
    """One column of an Interlinear Gloss: a word as it's written, its Morpheme breakdown, and its Gloss.

    Punctuation has no Morphemes, so it's written next to its word, like the full stop in `mira.`
    A Sentence that's only punctuation gets one column with no word.
    """
    # The word and the punctuation next to it, as the first line shows them.
    text: str
    # The word's Morphemes, like ʃat-i. Blank for a column with no word.
    morphemes: str
    # A Gloss for each Morpheme, like cat-PL. Blank for a column with no word.
    gloss: str
    # The spelled tokens the column is made from: the word, and its punctuation in order.
    tokens: tuple[SpelledToken, ...]

    @property
    def word(self) -> SpelledToken | None:
        """The column's word, or None if it's only punctuation."""
        return next((t for t in self.tokens if not t.resolved.is_punctuation), None)

    @property
    def is_unknown(self) -> bool:
        """Whether the word isn't in the Lexicon yet, so it has no breakdown."""
        word = self.word
        return word is not None and word.resolved.is_unknown

    @property
    def has_gaps(self) -> bool:
        """Whether the Orthography couldn't fully spell the word."""
        word = self.word
        return word is not None and word.has_gaps

    @property
    def fits_paradigm(self) -> bool:
        """Whether the word's Values still pick a cell of its Entry's Paradigm."""
        word = self.word
        return word is None or word.resolved.fits_paradigm

@dataclass(frozen=True)
class InterlinearGloss:
    """A Sentence laid out as an Interlinear Gloss. See interlinear_gloss to make one."""
    sentence: Sentence
    # The Orthography the first line is spelled in, or None for IPA.
    orthography: Orthography | None
    # The word columns, in order.
    words: tuple[InterlinearWord, ...]
    # The whole first line, as the Texts page shows the Sentence.
    text: str

    @property
    def translation(self) -> str:
        return self.sentence.translation

    @property
    def is_complete(self) -> bool:
        """Whether every word is in the Lexicon, fully spelled, and still fits its Paradigm."""
        return all(not w.is_unknown and not w.has_gaps and w.fits_paradigm for w in self.words)

    @property
    def morpheme_line(self) -> str:
        """The Morpheme breakdown, one word after another, like ʃat-i mira."""
        return " ".join(w.morphemes for w in self.words if w.morphemes)

    @property
    def gloss_line(self) -> str:
        """The Glosses, one word after another, like cat-PL see."""
        return " ".join(w.gloss for w in self.words if w.gloss)

    @property
    def translation_line(self) -> str:
        """The free translation in quotes, the usual way, or blank if there isn't one."""
        return f"‘{self.translation}’" if self.translation else ""

    def lines(self) -> tuple[str, str, str, str]:
        """The four lines: the spelled Sentence, the Morpheme breakdown, the Glosses, and the free translation."""
        return self.text, self.morpheme_line, self.gloss_line, self.translation_line

    def aligned_lines(self) -> tuple[str, str, str, str]:
        """The four lines with the first three padded into columns, so each word's lines sit over each other in a fixed-width font."""
        widths = [max(display_width(w.text), display_width(w.morphemes), display_width(w.gloss)) for w in self.words]

        def line(pieces: Iterable[str]) -> str:
            return COLUMN_GAP.join(_pad(piece, width) for piece, width in zip(pieces, widths)).rstrip()

        return (line(w.text for w in self.words), line(w.morphemes for w in self.words), line(w.gloss for w in self.words),
                self.translation_line)

    def __str__(self) -> str:
        return "\n".join(line for line in self.aligned_lines() if line)

def interlinear_gloss(language: "Language", sentence: Sentence, orthography: Orthography | OrthographyChoice | None = PRIMARY) -> InterlinearGloss:
    """Lay a Sentence of a Language out as an Interlinear Gloss.

    The first line is spelled in `orthography`: the primary one by default, or IPA when it's None or the Language has none.

    :raises KeyError: If the Orthography isn't one of the Language's.
    """
    if orthography is PRIMARY:
        orthography = language.orthographies.primary
    assert not isinstance(orthography, OrthographyChoice)
    spelled = language.texts.spell(sentence, orthography)
    # The column texts follow the Orthography's conventions (#105), so they agree with the first line:
    # capitals, and punctuation written with its Graphemes, or left out.
    written = {id(token): text for token, text in zip(spelled.tokens, spelled.written())}
    columns = _columns(spelled.tokens)
    words = []
    for tokens in columns:
        word = next((t for t in tokens if not t.resolved.is_punctuation), None)
        morphemes, gloss = word_breakdown(language.lexicon, language.grammar, word.resolved) if word is not None else ("", "")
        words.append(InterlinearWord(_join_written(tokens, written), morphemes, gloss, tokens))
    return InterlinearGloss(sentence, orthography, tuple(words), spelled.text())

def word_breakdown(lexicon: Lexicon, grammar: Grammar, resolved: ResolvedToken) -> tuple[str, str]:
    """A word's Morpheme breakdown and its Gloss line, like ("ʃat-i", "cat-PL").

    The Root's Gloss is its first Definition's first Gloss. An Affix put on by Inflection is glossed by the Values its rule marks,
    as Leipzig abbreviations, and an Affix in a word built from Morphemes by its own first Gloss.
    The breakdown is in IPA, since spelling each Morpheme on its own can come out different from spelling the whole word.
    An unknown word is shown as typed, with a ? for its Gloss.
    """
    token = resolved.token
    entry = resolved.entry
    if entry is None:
        return (token.text if isinstance(token, UnknownWordToken) else NO_FORM), NO_GLOSS
    form = resolved.form
    sounds = form.phonemes if form is not None else ()
    cell = resolved.cell
    if cell is None or cell.is_irregular:
        # A word that doesn't fit its Paradigm any more, or an Irregular Form like went, can't be split up,
        # so every Value goes on the Root with a period, like go.PST.
        return _morphs(sounds), first_gloss(entry) + "".join(f".{abbreviation(v)}" for v in resolved.values)

    # Peel the Affixes the rules put on off the Form, outside in, to find the stem in the middle.
    order = {value.id: index for index, value in enumerate(cell.values)}
    prefixes: list[tuple[tuple[str, ...], str]] = []
    suffixes: list[tuple[tuple[str, ...], str]] = []
    root_changes: list[str] = []
    marked: set[int] = set()
    for rule in cell.rules:
        values = sorted((v for v in cell.values if v.id in rule.value_ids), key=lambda v: order[v.id])
        label = ".".join(abbreviation(v) for v in values)
        marked.update(rule.value_ids)
        if rule.is_root_change:
            root_changes.append(label)
            continue
        affix = lexicon.get(rule.affix_id)
        parts = affix.circumfix_parts if affix is not None and affix.affix_type is AffixType.CIRCUMFIX else None
        if parts is not None:
            # A circumfix wraps everything put on before it, so it's glossed on both sides, like ge-spiel-t over PTCP-play-PTCP.
            prefixes.insert(0, (parts[0].phonemes, label))
            suffixes.append((parts[1].phonemes, label))
        elif affix is not None and affix.affix_type is AffixType.PREFIX:
            prefixes.insert(0, (affix.form.phonemes, label))
        elif affix is not None and affix.affix_type is AffixType.SUFFIX:
            suffixes.append((affix.form.phonemes, label))
        else:
            # NOTE: an infix put in by Inflection lands inside the Root, so it can't be split off with hyphens.
            # It's glossed on the Root like a Root change for now, like sulat\AV for sumulat.
            root_changes.append(label)
    start = sum(len(p) for p, _ in prefixes)
    end = len(sounds) - sum(len(p) for p, _ in suffixes)
    peeled = (end >= start and tuple(p for piece, _ in prefixes for p in piece) == sounds[:start]
              and tuple(p for piece, _ in suffixes for p in piece) == sounds[end:])
    if not peeled:
        # Can't happen with plain prefixes and suffixes, but don't split the word wrong if it does.
        prefixes, suffixes, start, end = [], [], 0, len(sounds)
        root_changes = [abbreviation(v) for v in cell.values if v.id in marked]

    # The stem is the Root, or a word built from Morphemes, with the Values no Affix marks put on its Gloss.
    if root_changes:
        stem, stem_gloss = _morphs(sounds[start:end]), first_gloss(entry)
    else:
        stem, stem_gloss = _stem_breakdown(lexicon, entry, sounds[start:end])
    stem_gloss += "".join(f".{abbreviation(v)}" for v in cell.values if v.id not in marked)
    stem_gloss += "".join(f"\\{label}" for label in root_changes)
    morphs = [_morphs(p) for p, _ in prefixes] + [stem] + [_morphs(p) for p, _ in suffixes]
    glosses = [g for _, g in prefixes] + [stem_gloss] + [g for _, g in suffixes]
    return "-".join(morphs), "-".join(glosses)

def first_gloss(entry: Entry) -> str:
    """The Gloss a Morpheme breakdown uses for an Entry: its first Definition's first Gloss, with a period for each space,
    like come.out, or ? if it has none."""
    definitions = entry.definitions
    glosses = definitions[0].glosses if definitions and definitions[0].glosses else entry.glosses
    if not glosses:
        return NO_GLOSS
    return ".".join(glosses[0].split()) or NO_GLOSS

def abbreviation(value: Value) -> str:
    """A Value as a Gloss shows it: its abbreviation, like PST, or its name in capitals if it has no abbreviation."""
    return value.abbreviation or ".".join(value.name.upper().split())

def gloss_pieces(gloss: str, abbreviations: frozenset[str] = frozenset()) -> list[tuple[str, bool]]:
    """A Gloss split into pieces, each with whether the Leipzig rules set it in small caps, like [("cat-", False), ("PL", True)].

    The grammatical glosses, the all-capital pieces like PST, go in small caps, and so do `abbreviations`, like the Language's
    Value abbreviations that aren't all capitals. A person number in front, like the 3 in 3SG, doesn't. Pieces next to each
    other in the same style are joined, so the text of the pieces put together is always the Gloss.
    """
    pieces: list[tuple[str, bool]] = []

    def add(text: str, small_caps: bool):
        if not text:
            return
        if pieces and pieces[-1][1] == small_caps:
            pieces[-1] = (pieces[-1][0] + text, small_caps)
        else:
            pieces.append((text, small_caps))

    for piece in _GLOSS_SEPARATORS.split(gloss):
        match = _GRAMMATICAL.fullmatch(piece)
        if piece in abbreviations:
            add(piece, True)
        elif match is not None:
            add(match.group(1), False)
            add(match.group(2), True)
        else:
            add(piece, False)
    return pieces

def value_abbreviations(language: "Language") -> frozenset[str]:
    """Every Value's abbreviation as a Gloss shows it, so even ones that aren't all capitals are set in small caps."""
    return frozenset(abbreviation(v) for category in language.grammar.categories for v in category.values)

def display_width(text: str) -> int:
    """How many columns text takes up in a fixed-width font. Combining marks take none, and wide characters like 字 take two."""
    width = 0
    for c in text:
        if unicodedata.combining(c) or unicodedata.category(c) in ("Mn", "Me", "Cf"):
            continue
        width += 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
    return width

def _pad(text: str, width: int) -> str:
    return text + " " * (width - display_width(text))

def _morphs(sounds: Iterable[str]) -> str:
    return "".join(sounds) or NO_FORM

def _join_written(tokens: Iterable[SpelledToken], written: dict[int, str]) -> str:
    # Like join_tokens, but with each token as it's written. Whether a mark opens or closes goes by the mark as typed,
    # as in Conventions.write, since its Graphemes might not be punctuation at all.
    line = ""
    glue_next = True
    for token in tokens:
        opening = token.resolved.is_punctuation and token.text[:1] in OPENING_PUNCTUATION
        closing = token.resolved.is_punctuation and not opening
        text = written[id(token)]
        if line and not glue_next and not closing and text:
            line += " "
        line += text
        glue_next = opening
    return line

def _columns(tokens: Iterable[SpelledToken]) -> list[tuple[SpelledToken, ...]]:
    # Each word starts a column. Opening punctuation like ¿ goes with the word after it, and the rest with the word before it.
    columns: list[list[SpelledToken]] = []
    waiting: list[SpelledToken] = []
    for token in tokens:
        if not token.resolved.is_punctuation:
            columns.append(waiting + [token])
            waiting = []
        elif token.text[:1] in OPENING_PUNCTUATION or not columns:
            waiting.append(token)
        else:
            columns[-1].append(token)
    if waiting:
        if columns:
            columns[-1].extend(waiting)
        else:
            columns.append(waiting)
    return [tuple(c) for c in columns]

def _stem_breakdown(lexicon: Lexicon, entry: Entry, sounds: tuple[str, ...]) -> tuple[str, str]:
    # A word built from Morphemes is split into them when their Forms still add up to its Form, like un-sun.
    # Otherwise, like after a Sound Change merged two of them, it's shown whole with its own Gloss.
    morphemes = lexicon.morphemes_of(entry) if entry.morpheme_ids else []
    for pieces, gloss in _layouts(morphemes):
        if tuple(p for kind, p in pieces if kind == _SOUND) == sounds:
            return "".join(p for _, p in pieces), gloss
    return _morphs(sounds), first_gloss(entry)

# The kinds of piece a stem's breakdown is made of.
_SOUND = 0
_MARK = 1

def _layouts(morphemes: list[Entry], pieces: tuple[tuple[int, str], ...] = (), gloss: str = "", joined: bool = False
             ) -> Iterator[tuple[tuple[tuple[int, str], ...], str]]:
    # Every way the Morphemes could be put together, in order: each one goes after the ones before it, split by a hyphen,
    # and an infix goes somewhere inside them, in angle brackets.
    if not morphemes:
        if joined:
            yield pieces, gloss
        return
    morpheme, rest = morphemes[0], morphemes[1:]
    sounds = tuple((_SOUND, p) for p in morpheme.form.phonemes)
    if not sounds:
        return
    if morpheme.affix_type is AffixType.INFIX:
        # The Leipzig rule puts an infix's Gloss in angle brackets too, with no hyphen, like write<AV>.
        spots = [i for i, (kind, _) in enumerate(pieces) if kind == _SOUND]
        for spot in spots[1:]:
            inside = pieces[:spot] + ((_MARK, "<"),) + sounds + ((_MARK, ">"),) + pieces[spot:]
            yield from _layouts(rest, inside, f"{gloss}<{first_gloss(morpheme)}>", joined)
    elif morpheme.affix_type is AffixType.CIRCUMFIX:
        # A circumfix wraps the Morphemes before it, and its Gloss goes on both sides, like ge-spiel-t over PTCP-play-PTCP.
        # One that isn't split yet, or has nothing to wrap, can't be placed, so the word stays whole.
        parts = morpheme.circumfix_parts
        if parts is None or not joined:
            return
        front = tuple((_SOUND, p) for p in parts[0].phonemes)
        back = tuple((_SOUND, p) for p in parts[1].phonemes)
        hyphen = ((_MARK, "-"),)
        g = first_gloss(morpheme)
        yield from _layouts(rest, front + hyphen + pieces + hyphen + back, f"{g}-{gloss}-{g}", True)
    else:
        hyphen = ((_MARK, "-"),) if joined else ()
        yield from _layouts(rest, pieces + hyphen + sounds, f"{gloss}-{first_gloss(morpheme)}" if joined else first_gloss(morpheme), True)

__all__ = ["COLUMN_GAP", "InterlinearGloss", "InterlinearWord", "NO_GLOSS", "OrthographyChoice", "PRIMARY", "abbreviation",
           "display_width", "first_gloss", "gloss_pieces", "interlinear_gloss", "value_abbreviations", "word_breakdown"]
