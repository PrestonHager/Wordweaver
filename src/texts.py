# texts.py
#
# Texts: passages written in one Language, made of Sentences.
# A Sentence is a sequence of tokens. A word token points at an Entry and the Paradigm cell Values it uses,
# so the plain text is never stored: it's worked out from the Lexicon, the Grammar, and an Orthography each time.

import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from conventions import OPENING_PUNCTUATION
from grammar import Grammar, ParadigmCell, Value
from lexicon import Entry, Form, Lexicon
from orthography import GAP_MARK, Orthographies, Orthography, Spelling

# Shown for a word whose Form is still empty.
NO_FORM = "…"

@dataclass(frozen=True)
class WordToken:
    """A word in a Sentence: an Entry, and the Values of the Paradigm cell it uses.

    No Values means the Entry's own Form, which is the only cell of an Entry that doesn't inflect.
    """
    entry_id: int
    value_ids: tuple[int, ...] = ()

@dataclass(frozen=True)
class PunctuationToken:
    """A punctuation mark in a Sentence, like . or ?, kept as the text to show."""
    text: str

@dataclass(frozen=True)
class UnknownWordToken:
    """A word that isn't in the Lexicon yet, kept as it was typed until it's coined as an Entry.

    It's the only place a Sentence holds plain text for a word, and it's always flagged.
    """
    text: str

Token = WordToken | PunctuationToken | UnknownWordToken

@dataclass(frozen=True)
class ResolvedToken:
    """A token looked up in its Language: the Entry, the Values, and the Form it stands for.

    For a word, `cell` is the Paradigm cell its Values pick. It's None if they don't pick one any more,
    like after a Value was removed or the Entry got a different Part of Speech. The word then shows the Entry's own Form.
    """
    token: Token
    entry: Entry | None = None
    values: tuple[Value, ...] = ()
    cell: ParadigmCell | None = None

    @property
    def is_word(self) -> bool:
        return isinstance(self.token, WordToken)

    @property
    def is_punctuation(self) -> bool:
        return isinstance(self.token, PunctuationToken)

    @property
    def is_unknown(self) -> bool:
        """Whether it's a word that isn't in the Lexicon, waiting to be coined."""
        return isinstance(self.token, UnknownWordToken)

    @property
    def fits_paradigm(self) -> bool:
        """Whether a word's Values still pick a cell of its Entry's Paradigm. Punctuation and unknown words always fit."""
        return not self.is_word or self.cell is not None

    @property
    def form(self) -> Form | None:
        """The inflected Form of a word, from #64's Paradigm, or None for punctuation and unknown words."""
        if self.entry is None:
            return None
        return self.cell.form if self.cell is not None else self.entry.form

@dataclass(frozen=True)
class SpelledToken:
    """A token written out: a word spelled in an Orthography, or in IPA when there's no Orthography."""
    resolved: ResolvedToken
    # The word's Spelling in the Orthography, or None for IPA, punctuation, and unknown words.
    spelling: Spelling | None
    # What to show for the token. Gaps in the Spelling are marked with GAP_MARK.
    text: str

    @property
    def has_gaps(self) -> bool:
        return self.spelling is not None and not self.spelling.is_complete

@dataclass(frozen=True)
class SpelledSentence:
    """A Sentence written out in one Orthography, or in IPA when `orthography` is None."""
    orthography: Orthography | None
    tokens: tuple[SpelledToken, ...]

    @property
    def gaps(self) -> tuple[SpelledToken, ...]:
        """The words the Orthography couldn't fully spell."""
        return tuple(t for t in self.tokens if t.has_gaps)

    @property
    def unknown(self) -> tuple[SpelledToken, ...]:
        """The words that aren't in the Lexicon yet."""
        return tuple(t for t in self.tokens if t.resolved.is_unknown)

    @property
    def is_complete(self) -> bool:
        """Whether every word is in the Lexicon and fully spelled."""
        return not self.gaps and not self.unknown

    def text(self) -> str:
        """The Sentence as one line, and punctuation sits against its word.

        In IPA, words are split by spaces. In an Orthography, its conventions decide the capitals, how each mark
        is written, and what goes between words.
        """
        pieces = [(t.text, t.resolved.is_punctuation) for t in self.tokens]
        if self.orthography is None:
            return join_tokens(pieces)
        return self.orthography.conventions.write(pieces)

    def written(self) -> tuple[str, ...]:
        """Each token's text as it's written in the line, one per token: with the Orthography's capitalization and
        punctuation Graphemes applied, unlike SpelledToken.text. In IPA it's the same as each SpelledToken.text."""
        pieces = [(t.text, t.resolved.is_punctuation) for t in self.tokens]
        if self.orthography is None:
            return tuple(text for text, _ in pieces)
        return tuple(self.orthography.conventions.written(pieces))

    def __str__(self) -> str:
        return self.text()

def join_tokens(pieces: Iterable[tuple[str, bool]]) -> str:
    """Join (text, is_punctuation) pieces into a line: a space between words, none before closing punctuation
    or after opening punctuation like ¿ or «."""
    line = ""
    glue_next = True
    for text, is_punctuation in pieces:
        opening = is_punctuation and text[:1] in OPENING_PUNCTUATION
        closing = is_punctuation and not opening
        if line and not glue_next and not closing:
            line += " "
        line += text
        glue_next = opening
    return line

def is_punctuation(text: str) -> bool:
    """Whether every character of `text` is a Unicode punctuation mark."""
    return bool(text) and all(unicodedata.category(c).startswith("P") for c in text)

class Sentence:
    """One Sentence of a Text: an ordered list of tokens, and a free translation.

    In a Text carried into a daughter Language (see carried_texts.py), `carried_from` is the parent's Sentence it's rebuilt from.
    Editing it by hand makes it `is_hand_edited`, so Recalculation keeps it as it is, the way an Exception keeps an Entry.
    """

    def __init__(self, id: int, tokens: tuple[Token, ...] = (), translation: str = "", carried_from: int | None = None, edited: bool = False):
        # Sentences are made and changed by their Text, which hands out the ID.
        self._id = id
        self._tokens = tokens
        self._translation = translation
        self._carried_from = carried_from
        self._edited = edited

    @property
    def id(self) -> int:
        return self._id

    @property
    def tokens(self) -> tuple[Token, ...]:
        return self._tokens

    @property
    def translation(self) -> str:
        """The free translation, in the Gloss Language."""
        return self._translation

    @property
    def carried_from(self) -> int | None:
        """The ID of the parent's Sentence that Recalculation rebuilds this one from, or None for a Sentence of your own."""
        return self._carried_from

    @property
    def is_hand_edited(self) -> bool:
        """Whether it's a carried Sentence you changed by hand, so Recalculation leaves it alone. See Text.rebuild_sentence."""
        return self._carried_from is not None and self._edited

    @property
    def entry_ids(self) -> tuple[int, ...]:
        """The IDs of the Entries its words use, each once, in order."""
        return tuple(dict.fromkeys(t.entry_id for t in self._tokens if isinstance(t, WordToken)))

    def __repr__(self) -> str:
        return f"<Sentence {self.id}: {len(self._tokens)} tokens>"

class Text:
    """A passage written in one Language, like a story, a poem, or an example, as an ordered list of Sentences.

    A Text that's `carried` is rebuilt in each daughter Language when the daughter is Recalculated (see carried_texts.py).
    The daughter's copy has `carried_from` set to this Text's ID.
    """

    def __init__(self, id: int, name: str, new_id: Callable[[], int], check_tokens: Callable[[Iterable[Token]], tuple[Token, ...]],
                 carried: bool = False, carried_from: int | None = None):
        # Texts are made by their Language's Texts, which hands out the IDs and checks tokens against the Lexicon.
        self._id = id
        self._name = name
        self._new_id = new_id
        self._check_tokens = check_tokens
        self._sentences: list[Sentence] = []
        self._carried = carried
        self._carried_from = carried_from

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def sentences(self) -> list[Sentence]:
        return list(self._sentences)

    @property
    def carried(self) -> bool:
        """Whether Recalculating a daughter of its Language rebuilds this Text in the daughter. See Texts.set_carried."""
        return self._carried

    @property
    def carried_from(self) -> int | None:
        """For a daughter's copy of a carried Text, the ID of the parent's Text it's rebuilt from. None for a Text of the Language's own."""
        return self._carried_from

    def add_sentence(self, tokens: Iterable[Token] = (), translation: str = "", index: int | None = None) -> Sentence:
        """Add a Sentence, at the end or at `index`.

        :raises ValueError: If a token isn't valid. See Texts.check_tokens.
        """
        sentence = Sentence(self._new_id(), self._check_tokens(tokens), translation.strip())
        self._sentences.insert(len(self._sentences) if index is None else max(0, min(index, len(self._sentences))), sentence)
        return sentence

    def set_tokens(self, sentence: Sentence, tokens: Iterable[Token]):
        """Replace a Sentence's tokens.

        :raises KeyError: If the Sentence isn't in this Text.
        :raises ValueError: If a token isn't valid. Nothing is changed then.
        """
        self._check(sentence)
        tokens = self._check_tokens(tokens)
        if tokens != sentence._tokens:
            sentence._tokens = tokens
            sentence._edited = True

    def set_translation(self, sentence: Sentence, translation: str):
        """:raises KeyError: If the Sentence isn't in this Text."""
        self._check(sentence)
        translation = translation.strip()
        if translation != sentence._translation:
            sentence._translation = translation
            sentence._edited = True

    def rebuild_sentence(self, sentence: Sentence):
        """Stop keeping a carried Sentence's hand edits, so the next Recalculation rebuilds it from the parent's Sentence.

        :raises KeyError: If the Sentence isn't in this Text.
        """
        self._check(sentence)
        sentence._edited = False

    def move_sentence(self, sentence: Sentence, index: int):
        """:raises KeyError: If the Sentence isn't in this Text."""
        self._check(sentence)
        self._sentences.remove(sentence)
        self._sentences.insert(max(0, min(index, len(self._sentences))), sentence)

    def remove_sentence(self, sentence: Sentence):
        """Remove a Sentence. Its ID is never handed out again.

        :raises KeyError: If the Sentence isn't in this Text.
        """
        self._check(sentence)
        self._sentences.remove(sentence)

    def get_sentence(self, id: int) -> Sentence | None:
        return next((s for s in self._sentences if s.id == id), None)

    def _check(self, sentence: Sentence):
        if self.get_sentence(sentence.id) is not sentence:
            raise KeyError(f"Sentence {sentence.id} isn't in {self.name}")

    def _restore_sentence(self, sentence: Sentence):
        # Put back a Sentence loaded from a file, keeping its ID. They come back in their saved order.
        self._sentences.append(sentence)

    def __iter__(self) -> Iterator[Sentence]:
        return iter(list(self._sentences))

    def __len__(self) -> int:
        return len(self._sentences)

    def __repr__(self) -> str:
        return f"<Text {self.id} {self.name!r}: {len(self._sentences)} Sentences>"

class Texts:
    """A Language's Texts, in order, and the way to read their Sentences against its Lexicon, Grammar, and Orthographies."""

    def __init__(self, new_id: Callable[[], int], lexicon: Lexicon, grammar: Grammar, orthographies: Orthographies):
        """
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        """
        self._new_id = new_id
        self._lexicon = lexicon
        self._grammar = grammar
        self._orthographies = orthographies
        self._texts: list[Text] = []
        # A removed Entry's words turn into unknown words, so the Sentence keeps its shape and the gap is flagged.
        lexicon._removed_listeners.append(self._on_entry_removed)

    # Texts.

    def add(self, name: str) -> Text:
        """Make a new, empty Text.

        :raises ValueError: If the name is blank or another of the Language's Texts already has it.
        """
        text = self._make(self._new_id(), self._check_name(name))
        self._texts.append(text)
        return text

    def rename(self, text: Text, name: str):
        """:raises KeyError: If the Text isn't in this Language.
        :raises ValueError: If the name is blank or another Text already has it.
        """
        self._check(text)
        text._name = self._check_name(name, text)

    def remove(self, text: Text):
        """Remove a Text and its Sentences. Their IDs are never handed out again.

        :raises KeyError: If the Text isn't in this Language.
        """
        self._check(text)
        self._texts.remove(text)

    def move(self, text: Text, index: int):
        """:raises KeyError: If the Text isn't in this Language."""
        self._check(text)
        self._texts.remove(text)
        self._texts.insert(max(0, min(index, len(self._texts))), text)

    def get(self, id: int) -> Text | None:
        return next((t for t in self._texts if t.id == id), None)

    def find(self, name: str) -> Text | None:
        """Find a Text by name, ignoring case and spaces around it."""
        key = name.strip().casefold()
        return next((t for t in self._texts if t.name.casefold() == key), None)

    def set_carried(self, text: Text, carried: bool = True):
        """Mark a Text to be carried into the Language's daughters, or unmark it.

        Each time a daughter is Recalculated, it gets a copy of each carried Text whose words point at the Entries it inherited.
        Unmarking it leaves the copies in the daughters as they are, and the next Recalculation makes them Texts of their own.

        :raises KeyError: If the Text isn't in this Language.
        """
        self._check(text)
        text._carried = carried

    def copy_of(self, text_id: int) -> Text | None:
        """The Language's copy of a carried Text, by the parent Text's ID, or None if it hasn't got one."""
        return next((t for t in self._texts if t.carried_from == text_id), None)

    def using(self, entry: Entry) -> list[tuple[Text, Sentence]]:
        """Every Sentence with a word that uses an Entry, with its Text, in order. Handy for warning before removing it."""
        return [(text, sentence) for text in self._texts for sentence in text._sentences if entry.id in sentence.entry_ids]

    # Reading Sentences.

    def check_tokens(self, tokens: Iterable[Token]) -> tuple[Token, ...]:
        """Check tokens before they go in a Sentence, and give them back with each word's Values in Paradigm order.

        :raises ValueError: If a word's Entry isn't in the Lexicon or is an Affix, its Values don't pick a cell of its
            Paradigm, or punctuation or an unknown word is blank.
        """
        checked = []
        for token in tokens:
            if isinstance(token, WordToken):
                entry = self._lexicon.get(token.entry_id)
                if entry is None:
                    raise ValueError(f"Entry {token.entry_id} isn't in the Lexicon")
                if entry.is_affix:
                    raise ValueError(f"/{entry.form}/ is an Affix, so it can't be a word on its own")
                try:
                    cell = self._grammar.paradigm(entry).cell(token.value_ids)
                except KeyError:
                    raise ValueError(f"Those Values aren't a cell of /{entry.form}/'s Paradigm") from None
                token = WordToken(entry.id, cell.value_ids)
            elif isinstance(token, PunctuationToken):
                text = token.text.strip()
                if not text or any(c.isspace() for c in text):
                    raise ValueError("Punctuation needs a mark, with no spaces")
                token = PunctuationToken(text)
            elif isinstance(token, UnknownWordToken):
                text = token.text.strip()
                if not text or any(c.isspace() for c in text):
                    raise ValueError("An unknown word needs its text, with no spaces")
                token = UnknownWordToken(text)
            else:
                raise ValueError(f"{token!r} isn't a token")
            checked.append(token)
        return tuple(checked)

    def resolve(self, sentence: Sentence) -> list[ResolvedToken]:
        """Look up each token of a Sentence: the Entry, the Values, and the inflected Form of each word."""
        paradigms = {}
        resolved = []
        for token in sentence.tokens:
            if not isinstance(token, WordToken):
                resolved.append(ResolvedToken(token))
                continue
            entry = self._lexicon.get(token.entry_id)
            if entry is None:
                # Can't happen, since removing an Entry turns its words into unknown words, but don't crash on it.
                resolved.append(ResolvedToken(token))
                continue
            if entry.id not in paradigms:
                paradigms[entry.id] = self._grammar.paradigm(entry)
            try:
                cell = paradigms[entry.id].cell(token.value_ids)
                values = cell.values
            except KeyError:
                cell = None
                values = tuple(v for v in (self._grammar.get_value(id) for id in token.value_ids) if v is not None)
            resolved.append(ResolvedToken(token, entry, values, cell))
        return resolved

    def spell(self, sentence: Sentence, orthography: Orthography | None = None) -> SpelledSentence:
        """Write a Sentence out in one of the Language's Orthographies, or in IPA when `orthography` is None.

        Each word is its inflected Form spelled with Orthography.spell, with GAP_MARK for each Phoneme no rule spells.
        An unknown word shows as typed.

        :raises KeyError: If the Orthography isn't one of this Language's.
        """
        if orthography is not None:
            self._orthographies._check(orthography)
        spelled = []
        for resolved in self.resolve(sentence):
            token = resolved.token
            form = resolved.form
            if isinstance(token, (PunctuationToken, UnknownWordToken)):
                spelled.append(SpelledToken(resolved, None, token.text))
            elif form is None or not form.phonemes:
                spelled.append(SpelledToken(resolved, None, NO_FORM))
            elif orthography is None:
                spelled.append(SpelledToken(resolved, None, str(form)))
            else:
                # The uninflected word is spelled as its Entry, so Entry-level Spelling Rules can see it.
                assert resolved.entry is not None
                spelling = orthography.spell(resolved.entry if form == resolved.entry.form else form)
                spelled.append(SpelledToken(resolved, spelling, spelling.text(GAP_MARK)))
        return SpelledSentence(orthography, tuple(spelled))

    def parse(self, line: str, orthography: Orthography | None = None, keep: Iterable[Token] = ()) -> tuple[Token, ...]:
        """Read a typed line into tokens. Each word is matched to an Entry and a Paradigm cell by its IPA Form,
        or by its spelling in `orthography` (the primary one when None), ignoring case.

        Punctuation at either end of a word becomes punctuation tokens. A word that matches nothing becomes an unknown word.
        When a word matches several, like Homophones, the first Entry in the Lexicon wins. See candidates for the others.
        With `keep`, like a Sentence's old tokens, a word that could be the word in the same place there stays that word,
        so editing a Sentence doesn't lose a Homophone that was picked by hand.
        """
        index = self._index(orthography)
        keep = tuple(keep)
        tokens: list[Token] = []
        for chunk in line.split():
            start, end = 0, len(chunk)
            while start < end and is_punctuation(chunk[start]):
                start += 1
            while end > start and is_punctuation(chunk[end - 1]):
                end -= 1
            tokens.extend(PunctuationToken(c) for c in chunk[:start])
            word = chunk[start:end]
            if word:
                matches = index.get(word.casefold(), [])
                kept = keep[len(tokens)] if len(tokens) < len(keep) else None
                tokens.append(kept if kept in matches else matches[0] if matches else UnknownWordToken(word))
            tokens.extend(PunctuationToken(c) for c in chunk[end:])
        return tuple(tokens)

    def candidates(self, word: str, orthography: Orthography | None = None) -> list[WordToken]:
        """Every Entry and Paradigm cell a typed word could be, in the order parse tries them."""
        return list(self._index(orthography).get(word.strip().casefold(), []))

    def coin(self, word: str, form: Form | str, glosses: Iterable[str]) -> Entry:
        """Coin a new Entry for an unknown word, and use it for every unknown word typed the same way in every Text.

        :raises ValueError: If there isn't at least one Gloss, or the Form is empty.
        """
        form = form if isinstance(form, Form) else Form.parse(form)
        if not form.phonemes:
            raise ValueError("A coined Entry needs a Form")
        entry = self._lexicon.add(form, glosses)
        key = word.strip().casefold()
        for text in self._texts:
            for sentence in text._sentences:
                if any(isinstance(t, UnknownWordToken) and t.text.casefold() == key for t in sentence._tokens):
                    # In a carried Text that's a hand edit, so Recalculation keeps the coined word.
                    sentence._edited = True
                    sentence._tokens = tuple(WordToken(entry.id) if isinstance(t, UnknownWordToken) and t.text.casefold() == key else t
                                             for t in sentence._tokens)
        return entry

    def _index(self, orthography: Orthography | None) -> dict[str, list[WordToken]]:
        # Every way each word can be typed: each Paradigm cell's IPA Form, and its spelling if the Orthography spells it fully.
        orthography = orthography if orthography is not None else self._orthographies.primary
        index: dict[str, list[WordToken]] = {}
        for entry in self._lexicon:
            if entry.is_affix or entry.is_unfinished:
                continue
            for cell in self._grammar.paradigm(entry):
                token = WordToken(entry.id, cell.value_ids)
                keys = [str(cell.form)]
                if orthography is not None:
                    spelling = orthography.spell(entry if cell.form == entry.form else cell.form)
                    if spelling.is_complete:
                        keys.append(spelling.text())
                for key in dict.fromkeys(k.casefold() for k in keys if k):
                    matches = index.setdefault(key, [])
                    if token not in matches:
                        matches.append(token)
        return index

    # Keeping up with the Lexicon.

    def _on_entry_removed(self, entry: Entry):
        # Each word that used it keeps its place as an unknown word with the Entry's Form, so it can be coined again.
        # NOTE: the Entry is already gone from the Lexicon here, so an inflected word falls back to the Entry's own Form.
        text = str(entry.form) or (entry.glosses[0] if entry.glosses else NO_FORM)
        for passage in self._texts:
            for sentence in passage._sentences:
                if entry.id in sentence.entry_ids:
                    sentence._tokens = tuple(UnknownWordToken(text) if isinstance(t, WordToken) and t.entry_id == entry.id else t
                                             for t in sentence._tokens)

    def _make(self, id: int, name: str, carried: bool = False, carried_from: int | None = None) -> Text:
        return Text(id, name, self._new_id, self.check_tokens, carried, carried_from)

    def _check(self, text: Text):
        if self.get(text.id) is not text:
            raise KeyError(f"Text {text.id} isn't in this Language")

    def _check_name(self, name: str, text: Text | None = None) -> str:
        # Names are unique in a Language, so the Texts list can tell them apart.
        name = name.strip()
        if not name:
            raise ValueError("A Text needs a name")
        other = self.find(name)
        if other is not None and other is not text:
            raise ValueError(f"There's already a Text called {other.name!r}")
        return name

    def _restore(self, text: Text):
        # Put back a Text loaded from a file, keeping its ID.
        self._texts.append(text)

    def __iter__(self) -> Iterator[Text]:
        return iter(list(self._texts))

    def __len__(self) -> int:
        return len(self._texts)

    def __contains__(self, text: Text) -> bool:
        return self.get(text.id) is text

__all__ = ["NO_FORM", "OPENING_PUNCTUATION", "PunctuationToken", "ResolvedToken", "Sentence", "SpelledSentence", "SpelledToken",
           "Text", "Texts", "Token", "UnknownWordToken", "WordToken", "is_punctuation", "join_tokens"]
