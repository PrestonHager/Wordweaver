# syllable_context.py
#
# Syllable positions and Suprasegmentals in Sound Change contexts, like k > x / {Coda} or V > ə / {unstressed},
# and Sound Changes that give or take away a Suprasegmental, like V > {tone ˩} / _b for tonogenesis.
# Forms are split into syllables with the parent's Phonotactics, the same way the Phonotactics check splits them.

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum, IntEnum

from lexicon import LENGTH_MARK
from phoneme_classes import PhonemeClass
from phonology import same_sound
from phonotactics import STRESS_MARK, TONE_DIACRITICS, TONE_LETTERS, Phonotactics, SyllablePart, tone_mark
from sound_context import Context, ContextSide, Membership, Segment, Sound, WordBoundary

class ToneTest(IntEnum):
    """What a context says about Tone. The values match the file format's."""
    # Any tone, or none.
    ANY = 0
    # This tone.
    IS = 1
    # Any tone but this one, or none.
    IS_NOT = 2
    # No tone at all.
    NONE = 3

@dataclass(frozen=True)
class SyllableConditions:
    """What a sound's syllable has to be like for a Sound Change to match it, written in braces like {Coda, unstressed}.

    `part` is the syllable position the sound has to be in. `stressed` and `long` say whether its syllable has to have Stress
    and whether the sound has to be long, and None means either. Tone is `tone_test` with `tone`, which is written like ˥, 55, or high.
    """
    part: SyllablePart | None = None
    stressed: bool | None = None
    long: bool | None = None
    tone: str = ""
    tone_test: ToneTest = ToneTest.ANY

    @property
    def is_empty(self) -> bool:
        return self.part is None and self.stressed is None and self.long is None and self.tone_test is ToneTest.ANY

    @property
    def needs_syllables(self) -> bool:
        """Whether the Form has to be split into syllables to check these. Length is on the sound, so it doesn't."""
        return self.part is not None or self.stressed is not None or self.tone_test is not ToneTest.ANY

    def fits(self, spot: "Spot") -> bool:
        """Check one sound in a Form. Stress that can't be known, like free stress with no ˈ written, never fits either way."""
        if self.part is not None and spot.part is not self.part:
            return False
        if self.stressed is not None and spot.stressed is not self.stressed:
            return False
        if self.long is not None and spot.long is not self.long:
            return False
        if self.tone_test is ToneTest.IS:
            return spot.tone == tone_mark(self.tone)
        if self.tone_test is ToneTest.IS_NOT:
            return spot.tone != tone_mark(self.tone)
        if self.tone_test is ToneTest.NONE:
            return spot.tone is None
        return True

    @property
    def words(self) -> list[str]:
        """What goes in the braces, in order: the position, Stress, Length, then Tone."""
        words = [] if self.part is None else [str(self.part)]
        if self.stressed is not None:
            words.append("stressed" if self.stressed else "unstressed")
        if self.long is not None:
            words.append("long" if self.long else "short")
        if self.tone_test is ToneTest.IS:
            words.append(f"tone {self.tone}")
        elif self.tone_test is ToneTest.IS_NOT:
            words.append(f"not tone {self.tone}")
        elif self.tone_test is ToneTest.NONE:
            words.append("toneless")
        return words

    def __str__(self) -> str:
        return "{" + ", ".join(self.words) + "}" if not self.is_empty else ""

ANY_SYLLABLE = SyllableConditions()

@dataclass(frozen=True)
class SuprasegmentalEdit:
    """What a Sound Change does to the Suprasegmentals of the sounds it makes, written in braces after the >, like {long} or {tone ˥}.

    `stressed` True moves the word's Stress onto their syllable, and False takes a written ˈ off it. `long` makes them long or short.
    `tone` gives their syllable that tone, and `toneless` takes its tone away. None and blank leave it as it is.
    """
    stressed: bool | None = None
    long: bool | None = None
    tone: str = ""
    toneless: bool = False

    @property
    def is_empty(self) -> bool:
        return self.stressed is None and self.long is None and not self.tone and not self.toneless

    @property
    def needs_syllables(self) -> bool:
        return self.stressed is not None or bool(self.tone) or self.toneless

    @property
    def words(self) -> list[str]:
        words = [] if self.stressed is None else ["stressed" if self.stressed else "unstressed"]
        if self.long is not None:
            words.append("long" if self.long else "short")
        if self.tone:
            words.append(f"tone {self.tone}")
        elif self.toneless:
            words.append("toneless")
        return words

    def __str__(self) -> str:
        return "{" + ", ".join(self.words) + "}" if not self.is_empty else ""

NO_EDIT = SuprasegmentalEdit()

@dataclass(frozen=True)
class Spot:
    """What a context can check about one sound in a Form: its syllable position, its syllable's Stress and Tone, and its Length.

    `part` is None when the Form wasn't split into syllables, `stressed` is None when Stress can't be known,
    and `tone` is the tone mark written on the syllable, like ˥ or ⁵⁵, or None when it has none.
    """
    part: SyllablePart | None = None
    stressed: bool | None = None
    long: bool = False
    tone: str | None = None

@dataclass(frozen=True)
class Outcome:
    """What running a Sound Change on one Form made. `problem` says why it was skipped, like a Form that can't be split into syllables."""
    sounds: tuple[str, ...]
    changed: bool
    problem: str | None = None

class _Kind(Enum):
    SOUND = 1
    STRESS = 2
    TONE = 3
    MARK = 4

# Marks that aren't sounds and don't say anything a context can check, like a syllable break.
_OTHER_MARKS = frozenset("ˌ.")
_SUPERSCRIPT_DIGITS = frozenset("⁰¹²³⁴⁵⁶⁷⁸⁹")

def has_marks(sounds: Sequence[str]) -> bool:
    """Whether a Form has any Stress or Tone written in it, or a syllable break."""
    return any(_kind(sound) is not _Kind.SOUND or split_tone(sound)[1] is not None for sound in sounds)

def run(sounds: Sequence[str], target: Sequence[Segment], replacement: Sequence[str], context: Context, conditions: SyllableConditions,
        before: SyllableConditions, after: SyllableConditions, edit: SuprasegmentalEdit, phonotactics: Phonotactics | None,
        member: Membership) -> Outcome:
    """Run target > replacement / context on a Form's sounds, with syllable positions and Suprasegmentals.

    It matches like sound_context.find_spots, every match at once, but Stress and tone marks aren't sounds, so they're stepped over and stay where they are.
    A tone diacritic on a vowel, like á, is matched as the plain vowel, and it stays on what the vowel becomes.
    `conditions` is for each sound that changes, and `before` and `after` are for the context's sides.
    An empty `replacement` with an `edit` keeps the sounds and only changes their Suprasegmentals.

    When anything needs syllables, the Form is split with the parent's `phonotactics`. If it can't be, nothing changes,
    and the Outcome's `problem` says so. Stress comes from a written ˈ, or else from the parent's stress rule. Free stress with no ˈ can't be known.
    """
    original = tuple(sounds)
    layout = _Layout(_join_marks(original), phonotactics)
    needs_syllables = conditions.needs_syllables or before.needs_syllables or after.needs_syllables or edit.needs_syllables
    spots = layout.find(target, context, conditions, before, after, member, check=not needs_syllables)
    if not spots:
        return Outcome(original, False)
    if needs_syllables:
        # Only split the Form once something could match, so Forms the Change can't touch anyway aren't reported.
        problem = layout.split(member)
        if problem is not None:
            return Outcome(original, False, problem)
        spots = layout.find(target, context, conditions, before, after, member, check=True)
        if not spots:
            return Outcome(original, False)
    tokens = layout.rewrite(target, replacement, spots, keep=not replacement and not edit.is_empty)
    if edit.long is not None:
        tokens = _lengthen(tokens, edit.long)
    if edit.needs_syllables:
        changed = _Layout([t.text for t in tokens], phonotactics)
        problem = changed.split(member)
        if problem is not None:
            return Outcome(original, False, problem)
        tokens = changed.edit_syllables(tokens, edit)
    return Outcome(tuple(t.text for t in tokens), True)

@dataclass
class _Token:
    text: str
    # Whether the Change made or kept this sound, so its edit applies to it.
    affected: bool = False

class _Layout:
    # A Form's sounds and marks, and once it's split, which syllable each sound is in and what that syllable carries.

    def __init__(self, texts: list[str], phonotactics: Phonotactics | None):
        self.texts = texts
        self.phonotactics = phonotactics
        self.kinds = [_kind(text) for text in texts]
        # The index in `texts` of each sound, so matching can step over the marks.
        self.sounds = [i for i, kind in enumerate(self.kinds) if kind is _Kind.SOUND]
        split = [split_tone(texts[i]) for i in self.sounds]
        self.bases = [base for base, _ in split]
        self.diacritics = [tone for _, tone in split]
        self.syllable_of: list[int] = []
        self.parts: list[SyllablePart | None] = [None] * len(self.sounds)
        # Each syllable's first and last sound, as indexes into `sounds`.
        self.spans: list[tuple[int, int]] = []
        self.stressed: list[bool | None] = []
        self.tones: list[str | None] = []

    def split(self, member: Membership) -> str | None:
        # Split the sounds into syllables, giving back why it couldn't be done, or None.
        phonotactics = self.phonotactics
        form = "".join(self.texts)
        if phonotactics is None or not any(s.problem is None for s in phonotactics.syllable_structures):
            return f"/{form}/ can't be split into syllables, since the parent has no Syllable Structures that can be used"
        syllables = phonotactics.syllabify(tuple(self.bases), member)
        if syllables is None:
            return f"/{form}/ can't be split into syllables that fit the parent's Syllable Structures"
        # Line the syllables' Phonemes back up with the sounds. A long Phoneme can be one sound, like aː, or a sound then a ː.
        p = 0
        for s, syllable in enumerate(syllables):
            first = p
            for j, phoneme in enumerate(syllable.phonemes):
                if p >= len(self.bases):
                    return f"/{form}/ can't be split into syllables that fit the parent's Syllable Structures"
                self._place(p, s, syllable.parts[j])
                p += 1
                if j in syllable.long and self.bases[p - 1] == phoneme and p < len(self.bases) and self.bases[p] == LENGTH_MARK:
                    self._place(p, s, syllable.parts[j])
                    p += 1
            self.spans.append((first, p - 1))
        if p != len(self.bases):
            return f"/{form}/ can't be split into syllables that fit the parent's Syllable Structures"
        # Stress written with ˈ wins. Otherwise the parent's stress rule says where it goes, if it uses Stress.
        if _Kind.STRESS in self.kinds:
            self.stressed = [any(self.kinds[i] is _Kind.STRESS for i in self._before(s)) for s in range(len(self.spans))]
        else:
            place = phonotactics.stress_rule.place(len(self.spans)) if phonotactics.uses_stress else None
            self.stressed = [None if place is None else s == place for s in range(len(self.spans))]
        # A syllable's tone is a diacritic on one of its sounds, or a tone mark after it.
        for s, (first, last) in enumerate(self.spans):
            tone = next((t for t in self.diacritics[first:last + 1] if t is not None), None)
            if tone is None:
                tone = "".join(self.texts[i] for i in self._tone_marks(s)) or None
            self.tones.append(tone)
        return None

    def _place(self, p: int, syllable: int, part: SyllablePart):
        self.syllable_of.append(syllable)
        self.parts[p] = part

    def _before(self, s: int) -> range:
        # The indexes in `texts` between the syllable before and this one, where its ˈ goes.
        start = self.sounds[self.spans[s - 1][1]] + 1 if s > 0 else 0
        return range(start, self.sounds[self.spans[s][0]])

    def _tone_marks(self, s: int) -> list[int]:
        # The indexes in `texts` of the syllable's tone marks. They go after it, but one typed inside it, like pa˥k, counts too.
        end = self.sounds[self.spans[s + 1][0]] if s + 1 < len(self.spans) else len(self.texts)
        return [i for i in range(self.sounds[self.spans[s][0]], end) if self.kinds[i] is _Kind.TONE]

    def spot(self, p: int) -> Spot:
        base = self.bases[p]
        long = (len(base) > 1 and base.endswith(LENGTH_MARK)) or (p + 1 < len(self.bases) and self.bases[p + 1] == LENGTH_MARK)
        if not self.syllable_of:
            return Spot(long=long)
        s = self.syllable_of[p]
        return Spot(self.parts[p], self.stressed[s], long, self.tones[s])

    def fits(self, side: ContextSide, p: int, member: Membership) -> bool:
        # Like sound_context.side_matches, but a sound with a tone diacritic matches both with it and without it.
        if side is None:
            return True
        outside = p < 0 or p >= len(self.bases)
        if isinstance(side, WordBoundary):
            return outside
        if outside:
            return False
        text = self.texts[self.sounds[p]]
        if isinstance(side, PhonemeClass):
            return member(side, self.bases[p]) or (text != self.bases[p] and member(side, text))
        return same_sound(side.symbol, self.bases[p]) or same_sound(side.symbol, text)

    def find(self, target: Sequence[Segment], context: Context, conditions: SyllableConditions, before: SyllableConditions,
             after: SyllableConditions, member: Membership, check: bool) -> list[int]:
        # Find every match left to right without overlaps, like sound_context.find_spots, as indexes into `sounds`.
        # Without `check`, the syllable conditions are left out, to see whether the Form needs splitting at all.
        def side(part: ContextSide, conds: SyllableConditions, p: int) -> bool:
            if not self.fits(part, p, member):
                return False
            return not check or conds.is_empty or (0 <= p < len(self.bases) and conds.fits(self.spot(p)))

        count = len(self.bases)
        if not target:
            return [g for g in range(count + 1) if side(context.before, before, g - 1) and side(context.after, after, g)]
        spots = []
        p = 0
        while p + len(target) <= count:
            if (all(side(segment, conditions, p + j) for j, segment in enumerate(target))
                    and side(context.before, before, p - 1) and side(context.after, after, p + len(target))):
                spots.append(p)
                p += len(target)
            else:
                p += 1
        return spots

    def rewrite(self, target: Sequence[Segment], replacement: Sequence[str], spots: list[int], keep: bool) -> list[_Token]:
        # Swap each match for the replacement, keeping the marks where they are. With `keep`, the matched sounds stay and are marked for the edit.
        # A tone diacritic on a changed sound goes on the sound in the same place in what it becomes, unless the target named it.
        replaced: dict[int, list[_Token]] = {}
        dropped: set[int] = set()
        inserted: dict[int, list[_Token]] = {}
        for p in spots:
            if not target:
                # Epenthesis goes right after the sound before the gap, so a ˈ or tone mark stays with its own syllable.
                at = self.sounds[p - 1] if p > 0 else -1
                inserted.setdefault(at, []).extend(_Token(sound, True) for sound in replacement)
                continue
            if keep:
                for j in range(len(target)):
                    replaced[self.sounds[p + j]] = [_Token(self.texts[self.sounds[p + j]], True)]
                continue
            made = [_Token(sound, True) for sound in replacement]
            for j, segment in enumerate(target):
                tone = self.diacritics[p + j]
                named = isinstance(segment, Sound) and same_sound(segment.symbol, self.texts[self.sounds[p + j]])
                if made and tone is not None and not named:
                    k = min(j, len(made) - 1)
                    if split_tone(made[k].text)[1] is None:
                        made[k].text = _with_tone(made[k].text, tone)
                dropped.add(self.sounds[p + j])
            replaced[self.sounds[p]] = made
        tokens = list(inserted.get(-1, []))
        for i, text in enumerate(self.texts):
            if i in replaced:
                tokens.extend(replaced[i])
            elif i not in dropped:
                tokens.append(_Token(text))
            tokens.extend(inserted.get(i, []))
        return tokens

    def edit_syllables(self, tokens: list[_Token], edit: SuprasegmentalEdit) -> list[_Token]:
        # Give or take away Stress and Tone on each syllable with a sound the Change made or kept.
        hit = sorted({self.syllable_of[p] for p, i in enumerate(self.sounds) if tokens[i].affected})
        texts = [t.text for t in tokens]
        dropped: set[int] = set()
        before: dict[int, str] = {}
        after: dict[int, str] = {}
        if edit.stressed is True:
            # Stress moves onto the syllable, so every other ˈ goes.
            dropped |= {i for i, kind in enumerate(self.kinds) if kind is _Kind.STRESS}
            for s in hit:
                before[self.sounds[self.spans[s][0]]] = STRESS_MARK
        elif edit.stressed is False:
            for s in hit:
                dropped |= {i for i in self._before(s) if self.kinds[i] is _Kind.STRESS}
        if edit.tone or edit.toneless:
            mark = tone_mark(edit.tone) if edit.tone else ""
            for s in hit:
                first, last = self.spans[s]
                for p in range(first, last + 1):
                    texts[self.sounds[p]] = split_tone(texts[self.sounds[p]])[0] if self.diacritics[p] is not None else texts[self.sounds[p]]
                dropped |= set(self._tone_marks(s))
                if not mark:
                    continue
                if all(c in TONE_DIACRITICS for c in mark):
                    # A diacritic goes on the last sound of the Nucleus, like Syllable writes it.
                    nucleus = [p for p in range(first, last + 1) if self.parts[p] is SyllablePart.NUCLEUS and self.bases[p] != LENGTH_MARK]
                    i = self.sounds[nucleus[-1] if nucleus else last]
                    texts[i] = _with_tone(texts[i], mark)
                else:
                    after[self.sounds[last]] = mark
        result = []
        for i, token in enumerate(tokens):
            if i in before:
                result.append(_Token(before[i]))
            if i not in dropped:
                result.append(_Token(texts[i], token.affected))
            if i in after:
                result.append(_Token(after[i]))
        return result

def _lengthen(tokens: list[_Token], long: bool) -> list[_Token]:
    # Make each sound the Change made or kept long or short. A long sound is one ending in ː, or one with a ː after it.
    result: list[_Token] = []
    for i, token in enumerate(tokens):
        if token.text == LENGTH_MARK and result and result[-1].affected and not long:
            continue
        if not token.affected or _kind(token.text) is not _Kind.SOUND or token.text == LENGTH_MARK:
            result.append(token)
            continue
        ends_long = len(token.text) > 1 and token.text.endswith(LENGTH_MARK)
        if long:
            result.append(token)
            if not ends_long and not (i + 1 < len(tokens) and tokens[i + 1].text == LENGTH_MARK):
                result.append(_Token(LENGTH_MARK))
        else:
            result.append(_Token(token.text[:-len(LENGTH_MARK)] if ends_long else token.text, True))
    return result

def _join_marks(sounds: Sequence[str]) -> list[str]:
    # Form.parse makes each tone letter or superscript its own sound, so ˥˩ comes out as ˥, ˩, and ⁽ʰⁱᵍʰ⁾ as six. Join each run back into one mark.
    # A tone diacritic after one of the Language's Phonemes comes out on its own too, like ã and ◌́, and that goes back on its sound.
    joined: list[str] = []
    i = 0
    while i < len(sounds):
        sound = sounds[i]
        end = i + 1
        for chars in (TONE_LETTERS, _SUPERSCRIPT_DIGITS):
            if all(c in chars for c in sound):
                while end < len(sounds) and all(c in chars for c in sounds[end]):
                    end += 1
        if sound == "⁽" and "⁾" in sounds[i + 1:]:
            end = sounds.index("⁾", i + 1) + 1
        if joined and sound and all(c in TONE_DIACRITICS for c in sound) and _kind(joined[-1]) is _Kind.SOUND:
            joined[-1] += sound
        else:
            joined.append("".join(sounds[i:end]))
        i = end
    return joined

def _kind(text: str) -> _Kind:
    if text == STRESS_MARK:
        return _Kind.STRESS
    if text in _OTHER_MARKS:
        return _Kind.MARK
    if text and (all(c in TONE_LETTERS for c in text) or all(c in _SUPERSCRIPT_DIGITS for c in text)
                 or (len(text) > 2 and text.startswith("⁽") and text.endswith("⁾"))):
        return _Kind.TONE
    return _Kind.SOUND

def split_tone(text: str) -> tuple[str, str | None]:
    """Take any tone diacritics off a sound, like á to a and ◌́, giving back the plain sound and the tone, or None if it has none.

    Any other marks stay written how they were, so a nasal vowel stored as a and a combining tilde still is once its tone is off.
    """
    decomposed = unicodedata.normalize("NFD", text)
    tone = "".join(c for c in decomposed if c in TONE_DIACRITICS)
    if not tone:
        return text, None
    if all(c in text for c in tone):
        return "".join(c for c in text if c not in TONE_DIACRITICS), tone
    return unicodedata.normalize("NFC", "".join(c for c in decomposed if c not in TONE_DIACRITICS)), tone

def _with_tone(text: str, tone: str) -> str:
    # Put a tone diacritic on a sound, before its ː if it has one, the same as a syllable is written.
    # It's composed, like á, the same as typing it gives.
    if len(text) > 1 and text.endswith(LENGTH_MARK):
        return unicodedata.normalize("NFC", text[:-len(LENGTH_MARK)] + tone) + LENGTH_MARK
    return unicodedata.normalize("NFC", text + tone)

__all__ = ["ANY_SYLLABLE", "NO_EDIT", "Outcome", "Spot", "SuprasegmentalEdit", "SyllableConditions", "ToneTest", "has_marks", "run", "split_tone"]
