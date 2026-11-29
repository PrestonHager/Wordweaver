# sound_change.py
#
# Sound Changes, the first kind of Language Change, written in the usual target > replacement / before_after notation.
# Parsing and writing the notation is here, and running one is the shared rewrite step in sound_context.py,
# or syllable_context.py when it names syllable positions or Suprasegmentals, like k > x / {Coda}.

import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from allophones import is_valid_allophone
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, Scope
from lexicon import LENGTH_MARK, Form
from phoneme_classes import PhonemeClass
from phonotactics import Phonotactics, SyllablePart
from sound_context import ANYWHERE, WORD_BOUNDARY, Context, ContextSide, Segment, Sound, WordBoundary, rewrite
from syllable_context import ANY_SYLLABLE, NO_EDIT, Outcome, SuprasegmentalEdit, SyllableConditions, ToneTest, has_marks, run, split_tone

if TYPE_CHECKING:
    from wordweaver_project import Language

# What you can write for nothing, as the whole target or replacement, like ∅ > e / #_s or e > ∅ / _#.
NOTHING = ("∅", "0", "Ø")
# What you can write between the target and the replacement. They all mean the same, and the notation is written back with >.
ARROWS = ("->", "→", ">")
# What a Class name runs on with after its capital letter, like the f in Nf.
_NAME_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
# Tie bars join two letters into one sound, like the affricate t͡s.
_TIE_BARS = "͜͡"
# What ends a run of IPA sounds in the notation.
_SPECIAL = set("#[]_/>{}") | set(NOTHING)
# The syllable positions you can write in braces, like {Coda}, by their lowercase name.
_PARTS = {str(part).lower(): part for part in SyllablePart}
_BRACE_WORDS = "Onset, Nucleus, Coda, stressed, unstressed, long, short, tone ˥, or toneless"

class NotationError(ValueError):
    """Sound Change notation that can't be read, with a message that says what's wrong and how to write it."""

@dataclass(frozen=True)
class SoundRule:
    """What a Sound Change does, read from its notation: `target` > `replacement` / `context`.

    The target is the sounds that change, each a Sound or any sound in a Phoneme Class, or nothing to add a sound (epenthesis).
    The replacement is the sounds they become, or nothing to drop them.
    The context is what has to come before and after, and each side is one Sound, a Phoneme Class, #, or nothing in particular.

    The context can also say what syllable the sounds have to be in: `conditions` is for each sound that changes, like {Coda} or {unstressed},
    and `before_conditions` and `after_conditions` are for the context's sides. `edit` gives or takes away Suprasegmentals, like {long},
    and with no replacement sounds it keeps the sounds that change as they are, like V > {tone ˩} / _b.
    `phonotactics` is the parent's, which splits Forms into syllables for these. It doesn't count when comparing rules.
    """
    target: tuple[Sound | PhonemeClass, ...]
    replacement: tuple[str, ...]
    context: Context = ANYWHERE
    conditions: SyllableConditions = ANY_SYLLABLE
    before_conditions: SyllableConditions = ANY_SYLLABLE
    after_conditions: SyllableConditions = ANY_SYLLABLE
    edit: SuprasegmentalEdit = NO_EDIT
    phonotactics: Phonotactics | None = field(default=None, compare=False, repr=False)

    @property
    def is_plain(self) -> bool:
        """Whether it only uses sounds, Classes, and #, without syllable positions or Suprasegmentals."""
        return (self.conditions.is_empty and self.before_conditions.is_empty and self.after_conditions.is_empty and self.edit.is_empty)

    @property
    def needs_syllables(self) -> bool:
        """Whether Forms have to be split into syllables to run it, for a syllable position, Stress, or Tone."""
        return any(c.needs_syllables for c in (self.conditions, self.before_conditions, self.after_conditions, self.edit))

    @property
    def classes(self) -> list[PhonemeClass]:
        """Every Phoneme Class the rule uses, each once."""
        found: list[PhonemeClass] = []
        for part in (*self.target, self.context.before, self.context.after):
            if isinstance(part, PhonemeClass) and all(c is not part for c in found):
                found.append(part)
        return found

    def apply_to(self, form: Form) -> Form:
        """Run the rule on a Form, changing every match at once.

        Matches go left to right without overlapping, and they're all found in the Form as it was, so the rule can't feed itself.
        A Class matches the sounds the parent's Class covers, including sounds an earlier Change made (see PhonemeClass.covers).
        """
        return self.run(form)[0]

    def run(self, form: Form) -> tuple[Form, str | None]:
        """Run the rule on a Form like apply_to, also giving back why it was skipped, or None.

        A rule with a syllable position, Stress, or Tone skips a Form it can't split into syllables, which is reported instead of skipped quietly.
        Stress and tone marks in the Form, like ˈ and ˥, aren't sounds, so the rule steps over them.
        """
        if self.is_plain and not has_marks(form.phonemes):
            changed, spots = rewrite(form.phonemes, self.target, self.replacement, self.context, member=PhonemeClass.covers)
            return (Form(changed) if spots else form), None
        outcome: Outcome = run(form.phonemes, self.target, self.replacement, self.context, self.conditions, self.before_conditions,
                               self.after_conditions, self.edit, self.phonotactics, PhonemeClass.covers)
        return (Form(outcome.sounds) if outcome.changed else form), outcome.problem

class SoundChange(LanguageChange):
    """A Language Change that alters sounds in Forms, like p > b / V_V for "/p/ becomes /b/ between vowels".

    Its Phoneme Classes are the parent Language's, since the Changes on a link start from the parent's sounds.
    Descents.add_sound_change makes one from its notation, and Descents.set_notation changes it.
    """

    kind = ChangeKind.SOUND

    def __init__(self, id: int, rule: SoundRule, name: str="", description: str="", enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        self._rule = rule

    @property
    def rule(self) -> SoundRule:
        return self._rule

    @property
    def notation(self) -> str:
        return write_notation(self._rule)

    def apply_to(self, form: Form) -> Form:
        """Run the Change on one Form. See SoundRule.apply_to."""
        return self._rule.apply_to(form)

    def is_live_in(self, parent: "Language") -> bool:
        # It stops counting once one of its Classes is taken out of the parent.
        classes = parent.classes
        return super().is_live_in(parent) and all(any(c is used for c in classes) for used in self._rule.classes)

    def _apply(self, draft: Draft) -> Draft:
        form, problem = self._rule.run(draft.form)
        if problem is not None:
            return draft.with_problem(self, f"{problem}, so {self.notation} skipped it")
        return draft.with_form(form)

def parse_notation(text: str, symbols: Iterable[str], classes: Iterable[PhonemeClass], language: str="the parent Language",
                   phonotactics: Phonotactics | None=None) -> SoundRule:
    """Read Sound Change notation, like p > b / V_V, k > tʃ / _i, e > ∅ / _#, or ∅ > e / #_s.

    Sounds are IPA, split the same way as Forms, matching the longest of `symbols` first so affricates stay in one piece.
    A Phoneme Class is written by its label or its name, like V or Vowel, or as [Front vowel] when the name has spaces.
    Labels can run together, like VC. # is the edge of a word, and ∅ (or 0) is nothing.
    `language` names where the Classes come from, for the error messages.

    Braces name syllable positions and Suprasegmentals. In the context on their own, they're for the sounds that change, like k > x / {Coda}
    or V > ə / {unstressed}. Right after a context side, they're for that side, like V > {long} / _s{Coda}. After the >, they're what the sounds get,
    like V > {tone ˩} / _b, which keeps the vowel and gives it a low tone. `phonotactics` is the parent's, for splitting Forms into syllables.

    :raises NotationError: If the notation can't be read. The message says what's wrong.
    """
    symbols = list(symbols)
    classes = list(classes)
    text = text.strip()
    if not text:
        raise NotationError("Write a Sound Change, like p > b / V_V")
    change, *contexts = text.split("/")
    if len(contexts) > 1:
        raise NotationError("Use / only once, between the change and its context, like p > b / V_V")
    for arrow in ARROWS[:-1]:
        change = change.replace(arrow, ">")
    if change.count(">") != 1:
        raise NotationError("Use > once, between the sounds that change and what they become, like p > b")
    target_text, replacement_text = (part.strip() for part in change.split(">"))
    if not target_text:
        raise NotationError("Write the sounds that change before the >, or ∅ to add a sound")
    if not replacement_text:
        raise NotationError("Write what they become after the >, or ∅ to drop them")
    # Braces on the sounds that change are the same as braces in the context, and braces after the > are what they get.
    target_text, target_groups = _all_braces(target_text)
    replacement_text, edit_groups = _all_braces(replacement_text)
    target_text = target_text.strip()
    replacement_text = replacement_text.strip()
    if not target_text:
        raise NotationError("Write the sounds that change before the {, or ∅ to add a sound")
    edit = _edit(edit_groups)
    if replacement_text in NOTHING and not edit.is_empty:
        raise NotationError(f"∅ drops the sounds, so they can't get {edit}. Leave the ∅ off to keep them, like V > {edit}")
    target = _segments(target_text, symbols, classes, language, "the sounds that change")
    if any(isinstance(part, WordBoundary) for part in target):
        raise NotationError("# only goes in the context, after the /, like e > ∅ / _#")
    replacement = _segments(replacement_text, symbols, classes, language, "what they become") if replacement_text else []
    if any(isinstance(part, PhonemeClass) for part in replacement):
        raise NotationError("Sounds can't become a Phoneme Class yet. Write the sounds they become, like p > b")
    if any(isinstance(part, WordBoundary) for part in replacement):
        raise NotationError("# only goes in the context, after the /, like e > ∅ / _#")
    sounds = tuple(part.symbol for part in replacement if isinstance(part, Sound))
    context, before, after = ANYWHERE, ANY_SYLLABLE, ANY_SYLLABLE
    if contexts:
        context, before, after, groups = _context(contexts[0].strip(), symbols, classes, language)
        target_groups += groups
    conditions = _conditions(target_groups, "The sounds that change")
    if not target and not sounds:
        raise NotationError("∅ > ∅ doesn't change anything" if edit.is_empty else "Adding a sound needs the sound it adds, like ∅ > e / #_s")
    if (edit.is_empty and all(isinstance(part, Sound) for part in target)
            and tuple(part.symbol for part in target if isinstance(part, Sound)) == sounds):
        raise NotationError(f"{_write_segments(target)} > {_write_segments(target)} doesn't change anything")
    if not target and context.is_empty:
        raise NotationError("Adding a sound needs a context that says where, like ∅ > e / #_s")
    if not target and not conditions.is_empty:
        raise NotationError(f"∅ has no sounds to be {conditions}. Put it on a side of the context instead, like ∅ > e / #_s{{Onset}}")
    return SoundRule(tuple(part for part in target if isinstance(part, (Sound, PhonemeClass))), sounds, context, conditions, before, after, edit,
                     phonotactics)

def write_notation(rule: SoundRule) -> str:
    """Write a rule back as notation, like p > b / V_V. The context is left off when it matches anywhere.

    Classes are written by their label, or by their name when they don't have one, so renaming a Class changes the notation.
    Syllable positions and Suprasegmentals go in braces: the ones for the sounds that change at the end of the context, like p > f / V_V {Onset},
    the ones for a side right after it, and what the sounds get after the replacement, like V > {long} / _s{Coda}.
    """
    sounds = "".join(rule.replacement)
    edit = str(rule.edit)
    replacement = f"{sounds} {edit}" if sounds and edit else edit or sounds or "∅"
    text = f"{_write_segments(rule.target) or '∅'} > {replacement}"
    sides = ""
    if not rule.context.is_empty:
        sides = f"{_write_side(rule.context.before)}{rule.before_conditions}_{_write_side(rule.context.after)}{rule.after_conditions}"
    context = " ".join(part for part in (sides, str(rule.conditions)) if part)
    return f"{text} / {context}" if context else text

def _context(text: str, symbols: list[str], classes: list[PhonemeClass], language: str
             ) -> tuple[Context, SyllableConditions, SyllableConditions, list[str]]:
    # Read the context, giving back the conditions on each side and the brace groups that are for the sounds that change.
    if not text:
        raise NotationError("Write the context after the /, like V_V, or leave the / off")
    text, groups = _loose_braces(text)
    if not text.strip() and groups:
        # Only braces, like / {Coda}, so the sounds can be next to anything.
        return ANYWHERE, ANY_SYLLABLE, ANY_SYLLABLE, groups
    if text.count("_") != 1:
        raise NotationError("Put one _ in the context, where the sounds that change go, like V_V or _#")
    before_text, after_text = text.split("_")
    sides: list[ContextSide] = []
    side_conditions: list[SyllableConditions] = []
    for side_text, where in ((before_text, "before the _"), (after_text, "after the _")):
        side_text, attached = _all_braces(side_text)
        parts = _segments(side_text, symbols, classes, language, f"the context {where}") if side_text.strip() else []
        if len(parts) > 1:
            raise NotationError(f"The context {where} can only be one sound, Phoneme Class, or # for now")
        side = parts[0] if parts else None
        conditions = _conditions(attached, f"The context {where}")
        if isinstance(side, WordBoundary) and not conditions.is_empty:
            raise NotationError(f"# is the edge of the word, so it can't be {conditions}")
        sides.append(side)
        side_conditions.append(conditions)
    return Context(sides[0], sides[1]), side_conditions[0], side_conditions[1], groups

def _brace_end(text: str, start: int) -> int:
    # Find the } for the { at `start`.
    end = text.find("}", start)
    if end < 0 or "{" in text[start + 1:end]:
        raise NotationError("A { needs a } after it, like {Coda}")
    return end

def _all_braces(text: str) -> tuple[str, list[str]]:
    # Take every {…} out of part of the notation, giving back the rest and what was in each pair of braces.
    rest, groups = "", []
    i = 0
    while i < len(text):
        if text[i] == "}":
            raise NotationError("A } needs a { before it, like {Coda}")
        if text[i] == "{":
            end = _brace_end(text, i)
            groups.append(text[i + 1:end])
            i = end + 1
        else:
            rest += text[i]
            i += 1
    return rest, groups

def _loose_braces(text: str) -> tuple[str, list[str]]:
    # Take the {…} that stand on their own out of a context, at its start or after a space or the _, since they're for the sounds that change.
    # Braces right after a side, like s{Coda}, are left in for that side.
    rest, groups = "", []
    i = 0
    while i < len(text):
        if text[i] == "}":
            raise NotationError("A } needs a { before it, like {Coda}")
        if text[i] == "{":
            end = _brace_end(text, i)
            if rest and not rest[-1].isspace() and rest[-1] != "_":
                rest += text[i:end + 1]
            else:
                groups.append(text[i + 1:end])
            i = end + 1
        else:
            rest += text[i]
            i += 1
    return rest, groups

def _read_braces(groups: list[str], where: str) -> dict[str, tuple[object, str]]:
    # Read the words in braces, like Coda, unstressed, or tone ˥, into what they set and how each was written.
    words = " ".join(group.replace(",", " ") for group in groups).split()
    if groups and not words:
        raise NotationError("Write a syllable position or Suprasegmental in the { }, like {Coda} or {unstressed}")
    found: dict[str, tuple[object, str]] = {}

    def put(key: str, value: object, written: str):
        if key in found and found[key][0] != value:
            raise NotationError(f"{where} can't be both {found[key][1]} and {written}")
        found[key] = (value, written)

    i = 0
    while i < len(words):
        word = words[i]
        i += 1
        negated = word.lower() == "not"
        if negated:
            if i >= len(words):
                raise NotationError("Say what it isn't after not, like {not stressed} or {not tone ˥}")
            word = words[i]
            i += 1
        lower = word.lower()
        if lower in _PARTS and not negated:
            put("part", _PARTS[lower], str(_PARTS[lower]))
        elif lower in ("stressed", "unstressed"):
            stressed = (lower == "stressed") != negated
            put("stressed", stressed, "stressed" if stressed else "unstressed")
        elif lower in ("long", "short"):
            long = (lower == "long") != negated
            put("long", long, "long" if long else "short")
        elif lower == "toneless" and not negated:
            put("tone", (ToneTest.NONE, ""), "toneless")
        elif lower == "tone":
            if i >= len(words):
                raise NotationError("Say which tone after tone, like {tone ˥} or {tone high}")
            tone = words[i]
            i += 1
            put("tone", (ToneTest.IS_NOT if negated else ToneTest.IS, tone), f"{'not ' if negated else ''}tone {tone}")
        elif negated:
            raise NotationError(f"{{not {word}}} can't be used. Say what it has to be instead, like {{Onset}} or {{tone ˥}}")
        else:
            raise NotationError(f"{word} isn't a syllable position or Suprasegmental. Use {_BRACE_WORDS}")
    return found

def _conditions(groups: list[str], where: str) -> SyllableConditions:
    found = _read_braces(groups, where)
    tone_test, tone = found["tone"][0] if "tone" in found else (ToneTest.ANY, "")  # pyright: ignore[reportGeneralTypeIssues]  Tone is always a pair.
    return SyllableConditions(found["part"][0] if "part" in found else None,  # pyright: ignore[reportArgumentType]  Each key holds its own type.
                              found["stressed"][0] if "stressed" in found else None,  # pyright: ignore[reportArgumentType]
                              found["long"][0] if "long" in found else None,  # pyright: ignore[reportArgumentType]
                              tone, tone_test)

def _edit(groups: list[str]) -> SuprasegmentalEdit:
    found = _read_braces(groups, "What they become")
    if "part" in found:
        raise NotationError("A Sound Change can't move sounds to another syllable position. "
                            "Put the position in the context to say where they change, like k > x / {Coda}")
    tone_test, tone = found["tone"][0] if "tone" in found else (ToneTest.ANY, "")  # pyright: ignore[reportGeneralTypeIssues]  Tone is always a pair.
    if tone_test is ToneTest.IS_NOT:
        raise NotationError("Write the tone they get, like {tone ˥}, or {toneless} to take it away")
    return SuprasegmentalEdit(found["stressed"][0] if "stressed" in found else None,  # pyright: ignore[reportArgumentType]  Each key holds its own type.
                              found["long"][0] if "long" in found else None,  # pyright: ignore[reportArgumentType]
                              tone if tone_test is ToneTest.IS else "", tone_test is ToneTest.NONE)

def read_conditions(text: str, where: str="It") -> SyllableConditions:
    """Read what goes in one pair of braces for a sound or a side of the context, like Coda, unstressed. The braces are optional.

    :raises NotationError: If it can't be read.
    """
    return _conditions([text.strip().removeprefix("{").removesuffix("}")], where) if text.strip() else ANY_SYLLABLE

def read_edit(text: str) -> SuprasegmentalEdit:
    """Read what goes in the braces after the >, like long or tone ˥. The braces are optional.

    :raises NotationError: If it can't be read.
    """
    return _edit([text.strip().removeprefix("{").removesuffix("}")]) if text.strip() else NO_EDIT

def _segments(text: str, symbols: list[str], classes: list[PhonemeClass], language: str, where: str) -> list[Sound | PhonemeClass | WordBoundary]:
    # Split one part of the notation into its sounds, Classes, and word edges. ∅ on its own is nothing.
    if text in NOTHING:
        return []
    parts: list[Sound | PhonemeClass | WordBoundary] = []
    i = 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
        elif c == "#":
            parts.append(WORD_BOUNDARY)
            i += 1
        elif c == "[":
            end = text.find("]", i)
            if end < 0:
                raise NotationError("A [ needs a ] after the Class name, like [Front vowel]")
            name = text[i + 1:end].strip()
            phoneme_class = _find_class(name, classes)
            if phoneme_class is None:
                raise NotationError(f"There's no Phoneme Class called {name} in {language}")
            parts.append(phoneme_class)
            i = end + 1
        elif "A" <= c <= "Z":
            phoneme_class, i = _read_class(text, i, classes, language)
            parts.append(phoneme_class)
        elif c in NOTHING:
            raise NotationError(f"∅ has to stand on its own, as all of {where}")
        elif c in _SPECIAL:
            raise NotationError(f"{c} can't go in {where}")
        else:
            # A run of IPA, up to the next space, Class, or mark. It's split like a Form, so the parent's affricates stay whole.
            end = i
            while end < len(text) and not text[end].isspace() and text[end] not in _SPECIAL and not "A" <= text[end] <= "Z":
                end += 1
            for sound in _join_marks(Form.parse(text[i:end], symbols).phonemes):
                # A tone diacritic, like the one on á, is a Suprasegmental, so the sound is checked without it.
                if not (is_valid_allophone(split_tone(sound)[0]) or sound == LENGTH_MARK):
                    raise NotationError(f"{sound} in {where} isn't an IPA sound")
                parts.append(Sound(sound))
            i = end
    return parts

def _join_marks(sounds: Sequence[str]) -> list[str]:
    # Form.parse matches the Language's Phonemes first, so with /t/ in the inventory, t͡ʃ comes out as t, ͡, ʃ.
    # A mark on its own belongs to the sound before it, and so does the sound after a tie bar.
    joined: list[str] = []
    for sound in sounds:
        if joined and (unicodedata.combining(sound[0]) or joined[-1][-1] in _TIE_BARS):
            joined[-1] += sound
        else:
            joined.append(sound)
    return joined

def _read_class(text: str, start: int, classes: list[PhonemeClass], language: str) -> tuple[PhonemeClass, int]:
    # Read the longest label or name starting at a capital letter, so VC is V then C, and Vk is V then k.
    end = start + 1
    while end < len(text) and text[end] in _NAME_CHARS:
        end += 1
    for stop in range(end, start, -1):
        phoneme_class = _find_class(text[start:stop], classes)
        if phoneme_class is not None:
            return phoneme_class, stop
    raise NotationError(f"There's no Phoneme Class called or labelled {text[start:end]} in {language}")

def _find_class(name: str, classes: list[PhonemeClass]) -> PhonemeClass | None:
    # Labels come first, since they're what Sound Change notation usually uses.
    return next((c for c in classes if c.label and c.label == name), None) or next((c for c in classes if c.name == name), None)

def _write_class(phoneme_class: PhonemeClass) -> str:
    if phoneme_class.label:
        return phoneme_class.label
    name = phoneme_class.name
    if name and "A" <= name[0] <= "Z" and all(c in _NAME_CHARS for c in name):
        return name
    return f"[{name}]"

def _write_segments(parts: Sequence[Segment | WordBoundary]) -> str:
    text = ""
    for i, part in enumerate(parts):
        if isinstance(part, PhonemeClass):
            written = _write_class(part)
            # A name runs on into whatever comes next, so it gets a space. Labels and [names] don't need one.
            text += written + (" " if i + 1 < len(parts) and written != part.label and not written.startswith("[") else "")
        else:
            text += str(part)
    return text

def _write_side(side: ContextSide) -> str:
    return "" if side is None else _write_segments([side])

__all__ = ["ARROWS", "NOTHING", "NotationError", "SoundChange", "SoundRule", "parse_notation", "read_conditions", "read_edit", "write_notation"]
