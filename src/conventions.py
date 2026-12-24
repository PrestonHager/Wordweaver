# conventions.py
#
# An Orthography's conventions for written text: capitalization, punctuation, and word breaks.
# They don't change how a Form is spelled. They only apply when a Sentence is written out as a line in that Orthography.
# Like Spelling Rules, they point at Graphemes of the Orthography's Script by their stable ID.

from collections.abc import Iterable
from enum import IntEnum

from writing import Grapheme, Script

# Punctuation that opens, so it sits against the word after it, not the one before.
OPENING_PUNCTUATION = frozenset("([{¿¡«‹“‘„‚")

class Capitalization(IntEnum):
    """Whether an Orthography capitalizes the first word of a Sentence."""
    # The values match the Capitalization enum in the .proto, so they can be saved as is.
    NONE = 0
    SENTENCE_START = 1

    def __str__(self) -> str:
        return "Off" if self is Capitalization.NONE else "Start of a Sentence"

class WordBreak(IntEnum):
    """What an Orthography writes between two words."""
    # The values match the WordBreak enum in the .proto, so they can be saved as is.
    SPACE = 0
    SEPARATOR = 1
    NONE = 2

    def __str__(self) -> str:
        return {WordBreak.SPACE: "Space", WordBreak.SEPARATOR: "Separator", WordBreak.NONE: "Nothing"}[self]

def capital_pairs(script: Script) -> dict[int, Grapheme]:
    """Each Grapheme of a Script that has a capital in the same Script, as {its code point: the capital}.

    The pairs come from Unicode's case mapping (title case, so ǆ pairs with ǅ). Private Use Graphemes and scripts
    without case, like Hebrew or Arabic, have none, and neither does a letter whose capital isn't in the Script.
    """
    pairs = {}
    for grapheme in script:
        if grapheme.code_point is None or grapheme.is_private_use:
            continue
        capital = chr(grapheme.code_point).title()
        if len(capital) != 1 or ord(capital) == grapheme.code_point:
            continue
        found = script.grapheme_for(ord(capital))
        if found is not None:
            pairs[grapheme.code_point] = found
    return pairs

class Conventions:
    """An Orthography's conventions for written text, used when a Sentence is written out in it.

    - Capitalization is off, or on for the first word of a Sentence. It only changes Graphemes that have a capital
      in the Script, so it does nothing for Scripts without case.
    - Punctuation marks can each be written with Graphemes of the Script, like ? as ; for Greek. A mark with no
      Graphemes here is written as typed, and one given no Graphemes at all is left out.
    - Word breaks are a space, a separator Grapheme like · between two words, or nothing.
    """

    def __init__(self, script: Script):
        # Conventions are made by their Orthography, and only ever write Graphemes of its Script.
        self._script = script
        self._capitalization = Capitalization.NONE
        self._word_break = WordBreak.SPACE
        self._separator_id: int | None = None
        # Each mark and the IDs of the Graphemes it's written with, in the order they were added.
        self._punctuation: dict[str, tuple[int, ...]] = {}

    @property
    def script(self) -> Script:
        return self._script

    # Capitalization.

    @property
    def capitalization(self) -> Capitalization:
        return self._capitalization

    @capitalization.setter
    def capitalization(self, capitalization: Capitalization):
        self._capitalization = Capitalization(capitalization)

    @property
    def has_case(self) -> bool:
        """Whether the Script has any Grapheme with a capital in it, so Capitalization can do anything."""
        return bool(capital_pairs(self._script))

    def capital_of(self, grapheme: Grapheme) -> Grapheme | None:
        """The Grapheme's capital in the Script, or None if it doesn't have one."""
        if grapheme.code_point is None:
            return None
        return capital_pairs(self._script).get(grapheme.code_point)

    def capitalize(self, text: str) -> str:
        """Write the first character of `text` as its capital, if it's a Grapheme of the Script that has one."""
        if not text:
            return text
        capital = capital_pairs(self._script).get(ord(text[0]))
        return capital.text + text[1:] if capital is not None and capital.text is not None else text

    # Word breaks.

    @property
    def word_break(self) -> WordBreak:
        return self._word_break

    @property
    def separator_id(self) -> int | None:
        """The ID of the separator Grapheme, when the word break is a separator."""
        return self._separator_id

    @property
    def separator(self) -> Grapheme | None:
        """The separator Grapheme, or None if there isn't one or it was removed from the Script."""
        return self._script.get_grapheme(self._separator_id) if self._separator_id is not None else None

    @property
    def separator_is_broken(self) -> bool:
        """Whether the separator Grapheme was removed from the Script. Words are split by spaces until it's fixed."""
        return self._separator_id is not None and self.separator is None

    def set_word_break(self, word_break: WordBreak, separator: Grapheme | int | None = None):
        """Set what goes between two words. A separator needs a Grapheme of the Script, and the others don't take one.

        :raises ValueError: If a separator has no Grapheme, or the Grapheme isn't in the Script. Nothing is changed then.
        """
        word_break = WordBreak(word_break)
        if word_break is not WordBreak.SEPARATOR:
            self._word_break, self._separator_id = word_break, None
            return
        if separator is None:
            raise ValueError("A separator word break needs the Grapheme to write between words")
        self._word_break, self._separator_id = word_break, self._check_graphemes((separator,))[0]

    @property
    def break_text(self) -> str:
        """What's written between two words."""
        if self._word_break is WordBreak.NONE:
            return ""
        separator = self.separator
        if self._word_break is WordBreak.SEPARATOR and separator is not None:
            return separator.text or ""
        return " "

    # Punctuation.

    @property
    def punctuation(self) -> dict[str, tuple[int, ...]]:
        """Each punctuation mark that has its own Graphemes, and their IDs, in the order they were added."""
        return dict(self._punctuation)

    @property
    def marks(self) -> list[str]:
        return list(self._punctuation)

    def set_punctuation(self, mark: str, graphemes: Iterable[Grapheme | int]):
        """Write a punctuation mark, like ? or ., with Graphemes of the Script. Empty Graphemes leave the mark out.

        :raises ValueError: If the mark is blank or has spaces, or a Grapheme isn't in the Script. Nothing is changed then.
        """
        mark = self._check_mark(mark)
        self._punctuation[mark] = self._check_graphemes(graphemes)

    def remove_punctuation(self, mark: str):
        """Stop writing a mark with its own Graphemes, so it's written as typed again.

        :raises KeyError: If the mark doesn't have its own Graphemes.
        """
        del self._punctuation[mark.strip()]

    def punctuation_graphemes(self, mark: str) -> list[Grapheme | None]:
        """The Graphemes a mark is written with, with None for one removed from the Script. Empty if it has none."""
        return [self._script.get_grapheme(id) for id in self._punctuation.get(mark.strip(), ())]

    def is_broken(self, mark: str) -> bool:
        """Whether a mark writes a Grapheme that was removed from the Script. It's written as typed until it's fixed."""
        return any(grapheme is None for grapheme in self.punctuation_graphemes(mark))

    def write_mark(self, mark: str) -> str:
        """How a punctuation mark is written: with its Graphemes, or as typed if it has none or they're broken."""
        if mark not in self._punctuation or self.is_broken(mark):
            return mark
        return "".join(g.text for g in self.punctuation_graphemes(mark) if g is not None and g.text is not None)

    # Writing a line.

    def written(self, pieces: Iterable[tuple[str, bool]]) -> list[str]:
        """Each piece of a Sentence as it's written: (text, is_punctuation) pairs, where a mark's text is the mark as typed.

        Marks are written with their Graphemes, and the first word is capitalized if Capitalization is on.
        """
        written = []
        capitalize = self._capitalization is Capitalization.SENTENCE_START
        for text, is_punctuation in pieces:
            if is_punctuation:
                written.append(self.write_mark(text))
                continue
            written.append(self.capitalize(text) if capitalize else text)
            capitalize = False
        return written

    def write(self, pieces: Iterable[tuple[str, bool]]) -> str:
        """Write a Sentence's pieces as one line, following the conventions.

        Closing punctuation sits against the word before it, and opening punctuation like ¿ against the word after it.
        The word break goes between two words. Next to punctuation, a space break is still a space, but a separator
        isn't written, since the mark already splits the words.
        """
        pieces = list(pieces)
        word_break = self.break_text
        punctuation_break = " " if self._word_break is WordBreak.SPACE or self.separator_is_broken else ""
        line = ""
        previous: tuple[bool, bool] | None = None  # (was punctuation, was opening)
        for (mark, is_punctuation), text in zip(pieces, self.written(pieces)):
            opening = is_punctuation and mark[:1] in OPENING_PUNCTUATION
            closing = is_punctuation and not opening
            if previous is not None and not previous[1] and not closing:
                line += punctuation_break if previous[0] or opening else word_break
            line += text
            previous = (is_punctuation, opening)
        return line

    @property
    def is_default(self) -> bool:
        """Whether these are the conventions a new Orthography starts with: no capitals, marks as typed, and spaces."""
        return self._capitalization is Capitalization.NONE and self._word_break is WordBreak.SPACE and not self._punctuation

    def _move_to(self, script: Script, new_ids: dict[int, int]):
        # Its Orthography writes with another Script now, where its Graphemes have these IDs (see script_change.py).
        self._script = script
        if self._separator_id is not None:
            self._separator_id = new_ids.get(self._separator_id, self._separator_id)
        self._punctuation = {mark: tuple(new_ids.get(id, id) for id in ids) for mark, ids in self._punctuation.items()}

    def _check_graphemes(self, graphemes: Iterable[Grapheme | int]) -> tuple[int, ...]:
        ids = []
        for grapheme in graphemes:
            id = grapheme.id if isinstance(grapheme, Grapheme) else grapheme
            found = self._script.get_grapheme(id)
            if found is None or (isinstance(grapheme, Grapheme) and found is not grapheme):
                raise ValueError(f"That Grapheme isn't in {self._script.name}")
            ids.append(id)
        return tuple(ids)

    @staticmethod
    def _check_mark(mark: str) -> str:
        mark = mark.strip()
        if not mark or any(c.isspace() for c in mark):
            raise ValueError("A punctuation mark needs its text, with no spaces")
        return mark

    def _restore(self, capitalization: Capitalization, word_break: WordBreak, separator_id: int | None,
                 punctuation: dict[str, tuple[int, ...]]):
        # Put back conventions loaded from a file as they were saved, keeping Grapheme IDs that were removed, like broken rules.
        self._capitalization = capitalization
        self._word_break = word_break
        self._separator_id = separator_id
        self._punctuation = dict(punctuation)

    def __repr__(self) -> str:
        return f"<Conventions capitalization={self._capitalization.name} word_break={self._word_break.name} marks={self.marks}>"

__all__ = ["Capitalization", "Conventions", "OPENING_PUNCTUATION", "WordBreak", "capital_pairs"]
