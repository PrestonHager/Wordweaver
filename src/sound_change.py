# sound_change.py
#
# Sound Changes, the first kind of Language Change, written in the usual target > replacement / before_after notation.
# Parsing and writing the notation is here, and running one is the shared rewrite step in sound_context.py.

import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from allophones import is_valid_allophone
from language_change import REGULAR, ChangeKind, Draft, LanguageChange, Scope
from lexicon import LENGTH_MARK, Form
from phoneme_classes import PhonemeClass
from sound_context import ANYWHERE, WORD_BOUNDARY, Context, ContextSide, Segment, Sound, WordBoundary, rewrite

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
_SPECIAL = set("#[]_/>") | set(NOTHING)

class NotationError(ValueError):
    """Sound Change notation that can't be read, with a message that says what's wrong and how to write it."""

@dataclass(frozen=True)
class SoundRule:
    """What a Sound Change does, read from its notation: `target` > `replacement` / `context`.

    The target is the sounds that change, each a Sound or any sound in a Phoneme Class, or nothing to add a sound (epenthesis).
    The replacement is the sounds they become, or nothing to drop them.
    The context is what has to come before and after, and each side is one Sound, a Phoneme Class, #, or nothing in particular.
    """
    target: tuple[Sound | PhonemeClass, ...]
    replacement: tuple[str, ...]
    context: Context = ANYWHERE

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
        changed, spots = rewrite(form.phonemes, self.target, self.replacement, self.context, member=PhonemeClass.covers)
        return Form(changed) if spots else form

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
        return draft.with_form(self._rule.apply_to(draft.form))

def parse_notation(text: str, symbols: Iterable[str], classes: Iterable[PhonemeClass], language: str="the parent Language") -> SoundRule:
    """Read Sound Change notation, like p > b / V_V, k > tʃ / _i, e > ∅ / _#, or ∅ > e / #_s.

    Sounds are IPA, split the same way as Forms, matching the longest of `symbols` first so affricates stay in one piece.
    A Phoneme Class is written by its label or its name, like V or Vowel, or as [Front vowel] when the name has spaces.
    Labels can run together, like VC. # is the edge of a word, and ∅ (or 0) is nothing.
    `language` names where the Classes come from, for the error messages.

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
    target = _segments(target_text, symbols, classes, language, "the sounds that change")
    if any(isinstance(part, WordBoundary) for part in target):
        raise NotationError("# only goes in the context, after the /, like e > ∅ / _#")
    replacement = _segments(replacement_text, symbols, classes, language, "what they become")
    if any(isinstance(part, PhonemeClass) for part in replacement):
        raise NotationError("Sounds can't become a Phoneme Class yet. Write the sounds they become, like p > b")
    if any(isinstance(part, WordBoundary) for part in replacement):
        raise NotationError("# only goes in the context, after the /, like e > ∅ / _#")
    sounds = tuple(part.symbol for part in replacement if isinstance(part, Sound))
    context = ANYWHERE
    if contexts:
        context = _context(contexts[0].strip(), symbols, classes, language)
    if not target and not sounds:
        raise NotationError("∅ > ∅ doesn't change anything")
    if all(isinstance(part, Sound) for part in target) and tuple(part.symbol for part in target if isinstance(part, Sound)) == sounds:
        raise NotationError(f"{_write_segments(target)} > {_write_segments(target)} doesn't change anything")
    if not target and context.is_empty:
        raise NotationError("Adding a sound needs a context that says where, like ∅ > e / #_s")
    return SoundRule(tuple(part for part in target if isinstance(part, (Sound, PhonemeClass))), sounds, context)

def write_notation(rule: SoundRule) -> str:
    """Write a rule back as notation, like p > b / V_V. The context is left off when it matches anywhere.

    Classes are written by their label, or by their name when they don't have one, so renaming a Class changes the notation.
    """
    text = f"{_write_segments(rule.target) or '∅'} > {''.join(rule.replacement) or '∅'}"
    if rule.context.is_empty:
        return text
    return f"{text} / {_write_side(rule.context.before)}_{_write_side(rule.context.after)}"

def _context(text: str, symbols: list[str], classes: list[PhonemeClass], language: str) -> Context:
    if not text:
        raise NotationError("Write the context after the /, like V_V, or leave the / off")
    if text.count("_") != 1:
        raise NotationError("Put one _ in the context, where the sounds that change go, like V_V or _#")
    before_text, after_text = text.split("_")
    sides: list[ContextSide] = []
    for side_text, where in ((before_text, "before the _"), (after_text, "after the _")):
        parts = _segments(side_text, symbols, classes, language, f"the context {where}") if side_text.strip() else []
        if len(parts) > 1:
            raise NotationError(f"The context {where} can only be one sound, Phoneme Class, or # for now")
        sides.append(parts[0] if parts else None)
    return Context(sides[0], sides[1])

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
                if not (is_valid_allophone(sound) or sound == LENGTH_MARK):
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

__all__ = ["ARROWS", "NOTHING", "NotationError", "SoundChange", "SoundRule", "parse_notation", "write_notation"]
