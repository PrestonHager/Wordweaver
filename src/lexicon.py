# lexicon.py

import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from enum import Enum, IntEnum
from typing import TYPE_CHECKING, Protocol, TypeVar

from phonology import TIE_BARS, is_ipa_diacritic, is_valid_phoneme
from tags import Tag, Tags

# The Grammar module imports this one, so we only import it back for type checking.
if TYPE_CHECKING:
    from grammar import InflectionClass, PartOfSpeech

# The IPA length mark. A long Phoneme is a Phoneme followed by it, like aː.
LENGTH_MARK = "ː"

# What a check passed to Lexicon.failing finds wrong with a Form.
V = TypeVar("V")

def _take_diacritics(text: str, start: int, end: int) -> int:
    # Where a Phoneme starting at `start` ends once it has the IPA diacritics after it, like the ʰ after p.
    # Only a Phoneme takes them, so marks like the ʰ in a tone written ⁽ʰⁱᵍʰ⁾ stay apart.
    while end < len(text) and is_ipa_diacritic(text[end]) and is_valid_phoneme(text[start:end]):
        end += 1
    return end

class Form:
    """How an Entry is said, as a sequence of Phonemes written as IPA symbols."""

    def __init__(self, phonemes: Iterable[str]=()):
        self._phonemes = tuple(phonemes)

    @classmethod
    def parse(cls, text: str, symbols: Iterable[str]=()) -> "Form":
        """Split IPA text into Phonemes, matching the longest of `symbols` first.

        Anything that doesn't match one of `symbols` becomes one Phoneme per letter, keeping any combining marks with it.
        Letters joined by a tie bar, like t͡s, stay together.
        IPA diacritics after a Phoneme stay with it too, like the ʰ in pʰ, so a Phoneme that isn't in `symbols` stays whole.
        A Phoneme written another way in Unicode, like ã as a and a combining tilde, becomes the way `symbols` writes it.
        Spaces are ignored.
        """
        symbols = sorted({s for s in symbols if s}, key=len, reverse=True)
        # The same Phonemes with their marks composed, for matching however a Form writes them.
        composed = {unicodedata.normalize("NFC", s): s for s in reversed(symbols)}
        text = "".join(text.split())
        phonemes = []
        i = 0
        while i < len(text):
            # First, try the Language's own Phonemes, so things like affricates stay in one piece.
            match = next((s for s in symbols if text.startswith(s, i)), None)
            if match is None:
                # Otherwise take one letter, plus any combining marks right after it.
                # A tie bar is a combining mark too, so when one ends the run we take the next letter with it.
                end = i + 1
                while end < len(text) and unicodedata.combining(text[end]):
                    end += 1
                    if text[end - 1] in TIE_BARS and end < len(text):
                        end += 1
            else:
                end = i + len(match)
            end = _take_diacritics(text, i, end)
            phoneme = text[i:end]
            if phoneme != match:
                phoneme = composed.get(unicodedata.normalize("NFC", phoneme), phoneme)
            phonemes.append(phoneme)
            i = end
        return cls(phonemes)

    @property
    def phonemes(self) -> tuple[str, ...]:
        return self._phonemes

    def __str__(self) -> str:
        return "".join(self._phonemes)

    def __repr__(self) -> str:
        return f"<Form /{self}/>"

    def __eq__(self, other) -> bool:
        return isinstance(other, Form) and self._phonemes == other._phonemes

    def __hash__(self) -> int:
        return hash(self._phonemes)

    def __len__(self) -> int:
        return len(self._phonemes)

@dataclass(frozen=True)
class FormCheck:
    """What check_form found in a Form. It's only a warning, so nothing here stops an Entry being saved.

    `unknown` has the IPA Phonemes that aren't in the Phoneme Inventory, and `invalid` has the text that isn't an IPA consonant or vowel.
    Both are in the order they first show up in the Form, without repeats.
    """
    unknown: tuple[str, ...] = ()
    invalid: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.unknown and not self.invalid

def check_form(form: Form | str, symbols: Iterable[str]) -> FormCheck:
    """Check a Form against a Phoneme Inventory, given as its IPA symbols.

    A Form given as a string is split with Form.parse using the same symbols.
    An empty Form always passes, since unfinished Entries have one.
    A Phoneme followed by ː is that Phoneme made long, so only the base Phoneme has to be in the Inventory.
    Whether Length is allowed there is up to the Phonotactics check, not this one.
    """
    symbols = set(symbols)
    if not isinstance(form, Form):
        form = Form.parse(form, symbols)
    unknown = {}
    invalid = {}
    # This is whether the last thing was a Phoneme that a ː can make long.
    can_lengthen = False
    for phoneme in form.phonemes:
        if phoneme in symbols:
            can_lengthen = True
            continue
        # A ː right after a Phoneme makes it long. One with nothing before it, or after another ː, falls through as invalid.
        if phoneme == LENGTH_MARK and can_lengthen:
            can_lengthen = False
            continue
        # A Phoneme with its ː already on it, like in a Form built by hand, gets checked by its base.
        long = len(phoneme) > len(LENGTH_MARK) and phoneme.endswith(LENGTH_MARK)
        if long:
            phoneme = phoneme[:-len(LENGTH_MARK)]
            if phoneme in symbols:
                can_lengthen = False
                continue
        # Use the same check as the Phoneme Inventory, so anything flagged as unknown can be added to it.
        if is_valid_phoneme(phoneme):
            unknown[phoneme] = None
            can_lengthen = not long
        else:
            invalid[phoneme + (LENGTH_MARK if long else "")] = None
            can_lengthen = False
    return FormCheck(tuple(unknown), tuple(invalid))

class SearchField(Enum):
    """What part of an Entry a Lexicon search looks at."""
    FORM = "Form"
    GLOSS = "Gloss"
    DESCRIPTION = "Description"

    def __str__(self) -> str:
        return self.value

class SortOrder(Enum):
    """How a Lexicon search orders the Entries it finds."""
    BEST_MATCH = "Best match"
    FORM = "Form"
    GLOSS = "Gloss"

    def __str__(self) -> str:
        return self.value

class ConceptSource(IntEnum):
    """An open dictionary that a Concept Reference can point into."""
    # The values match the ConceptSource enum in the .proto, so they can be saved as is.
    OPEN_ENGLISH_WORDNET = 1
    OPEN_MULTILINGUAL_WORDNET = 2
    CONCEPTICON = 3

    @property
    def prefix(self) -> str:
        """A short name for the source, used when a reference is written out as text."""
        return _SOURCE_PREFIXES[self]

    @classmethod
    def from_prefix(cls, prefix: str) -> "ConceptSource":
        """:raises ValueError: If no source has that prefix."""
        for source, known in _SOURCE_PREFIXES.items():
            if known == prefix:
                return source
        raise ValueError(f"No Concept Reference source is called {prefix!r}")

_SOURCE_PREFIXES = {
    ConceptSource.OPEN_ENGLISH_WORDNET: "oewn",
    ConceptSource.OPEN_MULTILINGUAL_WORDNET: "omw",
    ConceptSource.CONCEPTICON: "concepticon",
}

@dataclass(frozen=True)
class ConceptReference:
    """A link from a Definition to one exact sense in an open dictionary, like an Open English WordNet synset.

    It's the source plus that source's own stable ID, such as `oewn-09213565-n`.
    """
    source: ConceptSource
    id: str

    def __post_init__(self):
        if not isinstance(self.source, ConceptSource):
            raise ValueError(f"{self.source!r} isn't a Concept Reference source")
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("A Concept Reference needs an ID")
        # The dataclass is frozen, so this is how we tidy the ID.
        object.__setattr__(self, "id", self.id.strip())

    @classmethod
    def parse(cls, text: str) -> "ConceptReference":
        """Read a reference written as `source:id`, like `oewn:oewn-09213565-n`.

        :raises ValueError: If the text isn't in that shape, or the source isn't known.
        """
        prefix, colon, id = text.partition(":")
        if not colon:
            raise ValueError(f"{text!r} isn't a Concept Reference")
        return cls(ConceptSource.from_prefix(prefix.strip()), id)

    def __str__(self) -> str:
        return f"{self.source.prefix}:{self.id}"

class Definition:
    """One precise meaning of an Entry.

    It has an ordered list of Glosses, and optionally some technical linguistic terms, a free-text description, and a Concept Reference.
    """

    def __init__(self, id: int, glosses: Iterable[str], terms: Iterable[str]=(), description: str="", concept_reference: ConceptReference | None=None):
        # Definitions are made and changed by the Lexicon, which hands out the ID.
        self._id = id
        self._glosses = tuple(glosses)
        self._terms = tuple(terms)
        self._description = description
        self._concept_reference = concept_reference

    @property
    def id(self) -> int:
        return self._id

    @property
    def glosses(self) -> tuple[str, ...]:
        return self._glosses

    @property
    def terms(self) -> tuple[str, ...]:
        """Technical linguistic terms, like "plural" or "inalienable", in order."""
        return self._terms

    @property
    def description(self) -> str:
        return self._description

    @property
    def concept_reference(self) -> ConceptReference | None:
        """The exact dictionary sense this Definition means, if one is linked."""
        return self._concept_reference

    def __repr__(self) -> str:
        return f"<Definition {self.id}: {'; '.join(self.glosses)}>"

class MorphemeRole(IntEnum):
    """Whether an Entry is a Root, an Affix, or a word built from Morphemes."""
    # The values match the MorphemeRole enum in the .proto, so they can be saved as is.
    WORD = 0
    ROOT = 1
    AFFIX = 2

    def __str__(self) -> str:
        return self.name.capitalize()

class AffixType(IntEnum):
    """How an Affix attaches to a Root."""
    # The values match the AffixType enum in the .proto. 0 there means "not an Affix".
    PREFIX = 1
    SUFFIX = 2
    INFIX = 3
    CIRCUMFIX = 4

    def __str__(self) -> str:
        return self.name.capitalize()

class EtymonKind(IntEnum):
    """How an Entry came from its Etymon: inherited from a parent Language, or borrowed as a Loanword or a Calque."""
    # The values match the EtymonKind enum in the .proto, so they can be saved as is.
    INHERITED = 1
    LOANWORD = 2
    CALQUE = 3

    def __str__(self) -> str:
        return self.name.capitalize()

@dataclass(frozen=True)
class Etymon:
    """An earlier Entry that an Entry came from, usually in another Language.

    An inherited Etymon also names the Descent link it came down, so Recalculation can find the Entries it made.
    One whose link was taken away, by detaching the daughter or removing the parent, is detached: it names no link,
    so Recalculation leaves its Entry alone, but it still says where the Entry came from.
    The earlier Entry is only kept by ID, since it's in another Lexicon. Descents.earlier_entry looks it up.
    """
    id: int
    kind: EtymonKind
    earlier_entry_id: int
    # The Descent link an inherited Etymon came down. Borrowings and detached Etymons don't have one.
    descent_id: int | None = None
    # A Loanword that follows its source is refreshed from it each time its Language is Recalculated (see follow_source.py).
    follows_source: bool = False

    @property
    def is_detached(self) -> bool:
        """Whether it's an inherited Etymon whose Descent link is gone, so it no longer makes the Entry inherited."""
        return self.kind is EtymonKind.INHERITED and self.descent_id is None

class InfixEdge(IntEnum):
    """Which side of which matching sound an infix goes on, like after the first one. The values match the InfixEdge enum in the .proto."""
    AFTER_FIRST = 1
    BEFORE_FIRST = 2
    AFTER_LAST = 3
    BEFORE_LAST = 4

    def __str__(self) -> str:
        # Like "after the first".
        return self.name.lower().replace("_", " the ")

@dataclass(frozen=True)
class InfixPosition:
    """Where an infix Affix goes into the Root, like after the first Consonant or before the last Vowel.

    The Phoneme Class belongs to the Language, so this only keeps its ID. Grammar.infix_class_of gives the Class.
    """
    edge: InfixEdge
    phoneme_class_id: int

class Entry:
    """One item in a Lexicon, with one Form and one or more Definitions in order.

    An Entry is a Root, an Affix, or a word, which is its Morpheme role.
    A word can be built from an ordered list of Root and Affix Entries in the same Lexicon.
    """

    def __init__(self, id: int, form: Form, definitions: Iterable[Definition], tag_ids: Iterable[int]=(), part_of_speech_id: int | None=None,
                 morpheme_role: MorphemeRole=MorphemeRole.WORD, affix_type: AffixType | None=None, morpheme_ids: Iterable[int]=(),
                 inflection_class_id: int | None=None, derived_from_id: int | None=None, derivation_rule_id: int | None=None,
                 infix_position: InfixPosition | None=None, circumfix_split: int | None=None, etymons: Iterable[Etymon]=(),
                 made_by: tuple[int, int] | None=None):
        # Entries are made and changed by the Lexicon, which hands out the ID.
        self._id = id
        self._form = form
        # Tags belong to the Project, so an Entry only keeps their IDs, in the order they were added.
        self._tag_ids = list(dict.fromkeys(tag_ids))
        self._definitions = list(definitions)
        # The Part of Speech belongs to the Language's Grammar, so the Entry only keeps its ID too.
        self._part_of_speech_id = part_of_speech_id
        self._morpheme_role = morpheme_role
        self._affix_type = affix_type
        # The same Morpheme can show up twice, like in reduplication, so repeats are kept.
        self._morpheme_ids = list(morpheme_ids)
        # None means the Entry uses its Part of Speech's default Inflection Class.
        self._inflection_class_id = inflection_class_id
        # The Entry and Derivation rule this one was derived from, if any. Only the Grammar sets these.
        self._derived_from_id = derived_from_id
        self._derivation_rule_id = derivation_rule_id
        # Only an infix has a position. Only the Grammar sets it, since it's the one that knows the Phoneme Classes.
        self._infix_position = infix_position
        # Only a circumfix has a split: how many of its Form's Phonemes are the front part. The rest are the back part.
        self._circumfix_split = circumfix_split
        # Where the Entry came from, in order. Only the Descent module sets these.
        self._etymons = list(etymons)
        # The Language Change that made the Entry in a daughter, like a Morpheme a Reanalysis split off, or one a split gave some of a
        # Polysemous Entry's Definitions: its ID and which one it is.
        self._made_by = made_by

    @property
    def id(self) -> int:
        return self._id

    @property
    def form(self) -> Form:
        return self._form

    @property
    def definitions(self) -> list[Definition]:
        return list(self._definitions)

    @property
    def glosses(self) -> tuple[str, ...]:
        """The Glosses of every Definition, in order."""
        return tuple(gloss for definition in self._definitions for gloss in definition.glosses)

    @property
    def tag_ids(self) -> tuple[int, ...]:
        """The IDs of this Entry's Tags. Look them up in the Project's Tags to get their names."""
        return tuple(self._tag_ids)

    @property
    def part_of_speech_id(self) -> int | None:
        """The ID of this Entry's Part of Speech, or None. Look it up in the Language's Grammar to get its name."""
        return self._part_of_speech_id

    @property
    def inflection_class_id(self) -> int | None:
        """The ID of the Inflection Class this Entry picked, or None if it uses its Part of Speech's default. Grammar.inflection_class_of gives the Class."""
        return self._inflection_class_id

    @property
    def morpheme_role(self) -> MorphemeRole:
        return self._morpheme_role

    @property
    def affix_type(self) -> AffixType | None:
        """How the Affix attaches, or None if the Entry isn't an Affix."""
        return self._affix_type

    @property
    def infix_position(self) -> InfixPosition | None:
        """Where an infix goes into the Root, or None if the Entry isn't an infix or doesn't have one yet."""
        return self._infix_position

    @property
    def circumfix_split(self) -> int | None:
        """How many of a circumfix's Phonemes are its front part, like 2 for ge-…-t, or None if it isn't a circumfix or isn't split yet."""
        return self._circumfix_split

    @property
    def circumfix_parts(self) -> tuple[Form, Form] | None:
        """A circumfix's front and back parts, like ge and t, or None if it isn't a circumfix or isn't split yet."""
        if self._circumfix_split is None:
            return None
        sounds = self._form.phonemes
        return Form(sounds[:self._circumfix_split]), Form(sounds[self._circumfix_split:])

    @property
    def morpheme_ids(self) -> tuple[int, ...]:
        """The IDs of the Morpheme Entries a word is built from, in order. Use Lexicon.morphemes_of to get the Entries."""
        return tuple(self._morpheme_ids)

    @property
    def derived_from_id(self) -> int | None:
        """The ID of the Entry this one was derived from, or None. Grammar.derived_from gives the Entry."""
        return self._derived_from_id

    @property
    def derivation_rule_id(self) -> int | None:
        """The ID of the Derivation rule this Entry was made with, or None. Grammar.derivation_rule_of gives the rule."""
        return self._derivation_rule_id

    @property
    def is_root(self) -> bool:
        return self._morpheme_role is MorphemeRole.ROOT

    @property
    def is_affix(self) -> bool:
        return self._morpheme_role is MorphemeRole.AFFIX

    @property
    def is_word(self) -> bool:
        return self._morpheme_role is MorphemeRole.WORD

    @property
    def is_morpheme(self) -> bool:
        """Whether the Entry is a Root or an Affix, so a word can be built from it."""
        return not self.is_word

    @property
    def etymons(self) -> tuple[Etymon, ...]:
        """The earlier Entries this one came from, in order. An Entry with none is a Coinage."""
        return tuple(self._etymons)

    @property
    def made_by(self) -> tuple[int, int] | None:
        """The Change that made the Entry, and which of its Entries it is, like (Reanalysis ID, part) or (split ID, group), or None.

        Recalculation remakes such an Entry from its Change each time, keeping its ID, and removes it once the Change no longer makes it.
        """
        return self._made_by

    @property
    def is_coinage(self) -> bool:
        return not self._etymons

    @property
    def is_inherited(self) -> bool:
        """Whether the Entry came down a Descent link, so Recalculation rebuilds it. A detached inherited Etymon doesn't count."""
        return any(etymon.kind is EtymonKind.INHERITED and etymon.descent_id is not None for etymon in self._etymons)

    @property
    def is_unfinished(self) -> bool:
        """Whether the Entry still needs a Form, like one seeded from a concept list."""
        return not self._form

    def __repr__(self) -> str:
        return f"<Entry {self.id} /{self.form}/: {'; '.join(self.glosses)}>"

class MorphemeInUseError(ValueError):
    """An Entry can't be removed or made a word, since other words are built from it."""

    def __init__(self, morpheme: Entry, words: list[Entry]):
        super().__init__(f"Entry {morpheme.id} is a Morpheme in {len(words)} word{'s' if len(words) != 1 else ''}")
        self.morpheme = morpheme
        self.words = words

class SeedConcept(Protocol):
    """A concept to seed a Lexicon with, like a Concepticon concept from the Swadesh 100."""
    @property
    def reference(self) -> ConceptReference:
        ...

    @property
    def seed_gloss(self) -> str:
        """The Gloss its Entry starts with."""
        ...

class Lexicon:
    """A Language's dictionary of Entries, kept in the order they were added."""

    def __init__(self, new_id: Callable[[], int], tags: Tags | None=None):
        """
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        :param tags: Tags | None: The Project's Tags. If given, only those Tags can go on Entries.
        """
        self._new_id = new_id
        self._entries: dict[int, Entry] = {}
        self._tags = tags
        # Called with each removed Entry, so things that point at Entries, like Inflection rules, can let go of it.
        self._removed_listeners: list[Callable[[Entry], None]] = []

    def add(self, form: Form | str, glosses: Iterable[str], terms: Iterable[str]=(), description: str="") -> Entry:
        """Add an Entry with a Form and one Definition. Use add_definition to give it more.

        A Form given as a string is split one letter at a time; use Form.parse to match a Phoneme Inventory.

        :raises ValueError: If there isn't at least one Gloss.
        """
        # Check the Glosses before handing out any IDs.
        glosses = _clean_glosses(glosses)
        entry_id = self._new_id()
        entry = Entry(entry_id, _to_form(form), [self._new_definition(glosses, terms, description)])
        self._entries[entry.id] = entry
        return entry

    def add_generated(self, form: Form | str) -> Entry:
        """Add a generated Form with a blank Definition to fill in later."""
        entry = Entry(self._new_id(), _to_form(form), [Definition(self._new_id(), (), (), "")])
        self._entries[entry.id] = entry
        return entry

    def add_generated_forms(self, forms: Iterable[Form]) -> list[Entry]:
        """Add generated Forms with blank Definitions, skipping existing Forms."""
        added = []
        for form in forms:
            if self.homophones_of(form):
                continue
            added.append(self.add_generated(form))
        return added

    def fill_unfinished(self, forms: Iterable[Form]) -> list[Entry]:
        """Give generated Forms to unfinished Entries in Lexicon order."""
        filled = []
        for entry, form in zip(self.unfinished(), forms):
            self.edit(entry, form=form)
            filled.append(entry)
        return filled

    def edit(self, entry: Entry, form: Form | str | None=None, glosses: Iterable[str] | None=None):
        """Change an Entry's Form, the Glosses of its first Definition, or both. IDs stay the same.

        Use edit_definition to change any other Definition.

        :raises KeyError: If the Entry isn't in this Lexicon.
        :raises ValueError: If `glosses` is given but has no Gloss in it. The Entry isn't changed then.
        """
        self._check(entry)
        if glosses is not None:
            entry._definitions[0]._glosses = _clean_glosses(glosses)
        if form is not None:
            entry._form = _to_form(form)
            # A circumfix keeps its split if it still leaves sounds on both sides, and needs splitting again otherwise.
            if entry._circumfix_split is not None and not _splits(entry._form, entry._circumfix_split):
                entry._circumfix_split = None

    def remove(self, entry: Entry, unlink: bool=False):
        """Remove an Entry and its Definitions. Their IDs are never handed out again.

        If words are built from the Entry, it's only removed with `unlink`, which also takes it out of their Morphemes.
        Removing an Affix also removes the Inflection rules that attach it.

        :raises KeyError: If the Entry isn't in this Lexicon.
        :raises MorphemeInUseError: If words are built from the Entry and `unlink` is off. Nothing is removed then.
        """
        self._check(entry)
        words = self.built_from(entry)
        if words and not unlink:
            raise MorphemeInUseError(entry, words)
        # Take it out of every word first, so no word is left pointing at a missing Entry.
        for word in words:
            word._morpheme_ids = [id for id in word._morpheme_ids if id != entry.id]
        del self._entries[entry.id]
        for listener in self._removed_listeners:
            listener(entry)

    def set_morpheme_role(self, entry: Entry, role: MorphemeRole, affix_type: AffixType | None=None):
        """Make an Entry a Root, an Affix, or a word. An Affix needs an `affix_type`, and nothing else takes one.

        A word has to drop its Morphemes before it can become a Root or Affix, with set_morphemes(entry, []).

        :raises KeyError: If the Entry isn't in this Lexicon.
        :raises ValueError: If `affix_type` is missing for an Affix or given for anything else, or the Entry is a word that still has Morphemes.
        :raises MorphemeInUseError: If it would become a word while other words are built from it.
        """
        self._check(entry)
        role = MorphemeRole(role)
        if role is MorphemeRole.AFFIX:
            if affix_type is None:
                raise ValueError("An Affix needs an Affix Type, like prefix or suffix")
            affix_type = AffixType(affix_type)
        elif affix_type is not None:
            raise ValueError(f"Only an Affix has an Affix Type, not a {role}")
        if role is not MorphemeRole.WORD and entry._morpheme_ids:
            raise ValueError(f"Entry {entry.id} is built from Morphemes, so it can't be a {role} until they're cleared")
        if role is MorphemeRole.WORD:
            words = self.built_from(entry)
            if words:
                raise MorphemeInUseError(entry, words)
        entry._morpheme_role = role
        entry._affix_type = affix_type
        # Only an infix has a position, so anything else drops it.
        if affix_type is not AffixType.INFIX:
            entry._infix_position = None
        # And only a circumfix has a split.
        if affix_type is not AffixType.CIRCUMFIX:
            entry._circumfix_split = None

    def set_circumfix_split(self, entry: Entry, split: int | None):
        """Say where a circumfix's Form splits, as how many of its Phonemes are the front part, like 2 for /get/ as ge-…-t. None takes it off.

        Both parts need at least one sound, since a circumfix with an empty part is just a prefix or suffix.
        A circumfix with no split never fits a Form, so a rule attaching it doesn't apply.

        :raises KeyError: If the Entry isn't in this Lexicon.
        :raises ValueError: If the Entry isn't a circumfix Affix, or the split leaves a part empty. The Entry isn't changed then.
        """
        self._check(entry)
        if split is None:
            entry._circumfix_split = None
            return
        if entry.affix_type is not AffixType.CIRCUMFIX:
            raise ValueError(f"/{entry.form}/ isn't a circumfix, so it can't be split")
        if not _splits(entry.form, split):
            raise ValueError(f"A circumfix needs a sound in both its front and back parts, and /{entry.form}/ can't split after {split}")
        entry._circumfix_split = split

    def set_circumfix_parts(self, entry: Entry, front: Form | str, back: Form | str):
        """Give a circumfix its front and back parts, like ge and t. Its Form becomes the two together, like /get/.

        :raises KeyError: If the Entry isn't in this Lexicon.
        :raises ValueError: If the Entry isn't a circumfix Affix, or either part is empty. The Entry isn't changed then.
        """
        self._check(entry)
        front, back = _to_form(front), _to_form(back)
        form = Form(front.phonemes + back.phonemes)
        if entry.affix_type is not AffixType.CIRCUMFIX:
            raise ValueError(f"/{entry.form}/ isn't a circumfix, so it can't be split")
        if not _splits(form, len(front.phonemes)):
            raise ValueError("A circumfix needs a sound in both its front and back parts")
        entry._form = form
        entry._circumfix_split = len(front.phonemes)

    def set_morphemes(self, entry: Entry, morphemes: Iterable[Entry]):
        """Set the Roots and Affixes a word is built from, in order, replacing what it had.

        A compound is just a word built from several Roots. The same Morpheme can be listed more than once.
        An empty list makes it a plain word again.

        :raises KeyError: If the Entry or any of the Morphemes isn't in this Lexicon.
        :raises ValueError: If the Entry isn't a word, or one of the Morphemes is a word or the Entry itself.
        """
        self._check(entry)
        morphemes = list(morphemes)
        # Check everything before changing anything, so a bad Morpheme doesn't leave the word half built.
        if not entry.is_word:
            raise ValueError(f"Only a word can be built from Morphemes, and Entry {entry.id} is a {entry.morpheme_role}")
        for morpheme in morphemes:
            self._check(morpheme)
            if morpheme is entry:
                raise ValueError("A word can't be built from itself")
            if not morpheme.is_morpheme:
                raise ValueError(f"Entry {morpheme.id} is a word, so it can't be one of the Morphemes. Make it a Root or Affix first")
        entry._morpheme_ids = [morpheme.id for morpheme in morphemes]

    def morphemes_of(self, entry: Entry) -> list[Entry]:
        """The Root and Affix Entries a word is built from, in order. Empty for Roots, Affixes, and plain words.

        :raises KeyError: If the Entry isn't in this Lexicon.
        """
        self._check(entry)
        return [self._entries[id] for id in entry._morpheme_ids]

    def built_from(self, morpheme: Entry) -> list[Entry]:
        """Every word that has `morpheme` in its Morphemes, in Lexicon order."""
        return [e for e in self._entries.values() if morpheme.id in e._morpheme_ids]

    def with_role(self, *roles: MorphemeRole) -> list[Entry]:
        """Every Entry with one of these Morpheme roles, in Lexicon order. With no roles, every Root and Affix."""
        roles = roles or (MorphemeRole.ROOT, MorphemeRole.AFFIX)
        return [e for e in self._entries.values() if e.morpheme_role in roles]

    def add_definition(self, entry: Entry, glosses: Iterable[str], terms: Iterable[str]=(), description: str="", index: int | None=None) -> Definition:
        """Give an Entry another Definition, at the end or at `index`.

        :raises KeyError: If the Entry isn't in this Lexicon.
        :raises ValueError: If there isn't at least one Gloss.
        """
        self._check(entry)
        definition = self._new_definition(glosses, terms, description)
        entry._definitions.insert(len(entry._definitions) if index is None else index, definition)
        return definition

    def edit_definition(self, entry: Entry, definition: Definition, glosses: Iterable[str] | None=None, terms: Iterable[str] | None=None, description: str | None=None):
        """Change a Definition's Glosses, technical terms, or description. Anything left as None stays the same.

        :raises KeyError: If the Entry isn't in this Lexicon, or the Definition isn't on the Entry.
        :raises ValueError: If `glosses` is given but has no Gloss in it. The Definition isn't changed then.
        """
        self._check_definition(entry, definition)
        if glosses is not None:
            definition._glosses = _clean_glosses(glosses)
        if terms is not None:
            definition._terms = _clean_terms(terms)
        if description is not None:
            definition._description = description.strip()

    def set_concept_reference(self, entry: Entry, definition: Definition, reference: object):
        """Link a Definition to one exact sense in an open dictionary, replacing any link it had.

        :raises KeyError: If the Entry isn't in this Lexicon, or the Definition isn't on the Entry.
        :raises ValueError: If `reference` isn't a ConceptReference.
        """
        self._check_definition(entry, definition)
        if not isinstance(reference, ConceptReference):
            raise ValueError(f"{reference!r} isn't a Concept Reference")
        definition._concept_reference = reference

    def clear_concept_reference(self, entry: Entry, definition: Definition):
        """Unlink a Definition from its dictionary sense. Nothing happens if it wasn't linked.

        :raises KeyError: If the Entry isn't in this Lexicon, or the Definition isn't on the Entry.
        """
        self._check_definition(entry, definition)
        definition._concept_reference = None

    def remove_definition(self, entry: Entry, definition: Definition):
        """Remove one of an Entry's Definitions. Its ID is never handed out again.

        :raises KeyError: If the Entry isn't in this Lexicon, or the Definition isn't on the Entry.
        :raises ValueError: If it's the Entry's last Definition, since every Entry needs one.
        """
        self._check_definition(entry, definition)
        if len(entry._definitions) == 1:
            raise ValueError("An Entry needs at least one Definition")
        entry._definitions.remove(definition)

    def move_definition(self, entry: Entry, definition: Definition, index: int):
        """Move one of an Entry's Definitions to `index`, shifting the others along.

        :raises KeyError: If the Entry isn't in this Lexicon, or the Definition isn't on the Entry.
        """
        self._check_definition(entry, definition)
        entry._definitions.remove(definition)
        entry._definitions.insert(index, definition)

    def get(self, id: int) -> Entry | None:
        return self._entries.get(id)

    @property
    def tags(self) -> Tags | None:
        """The Project's Tags, which every Language shares."""
        return self._tags

    def tag(self, entry: Entry, tag: Tag):
        """Put a Tag on an Entry. Nothing happens if it's already there.

        :raises KeyError: If the Entry isn't in this Lexicon, or the Tag isn't in the Project.
        """
        self._check(entry)
        if self._tags is not None and tag not in self._tags:
            raise KeyError(f"Tag {tag.id} isn't in this Project")
        if tag.id not in entry._tag_ids:
            entry._tag_ids.append(tag.id)

    def untag(self, entry: Entry, tag: Tag):
        """Take a Tag off an Entry. Nothing happens if it wasn't there.

        :raises KeyError: If the Entry isn't in this Lexicon.
        """
        self._check(entry)
        if tag.id in entry._tag_ids:
            entry._tag_ids.remove(tag.id)

    def tagged(self, tag: Tag) -> list[Entry]:
        """Find every Entry with a Tag, in Lexicon order."""
        return [entry for entry in self._entries.values() if tag.id in entry._tag_ids]

    def with_part_of_speech(self, part_of_speech: "PartOfSpeech") -> list[Entry]:
        """Find every Entry with a Part of Speech, in Lexicon order."""
        return [entry for entry in self._entries.values() if entry._part_of_speech_id == part_of_speech.id]

    def _set_part_of_speech(self, entry: Entry, part_of_speech_id: int | None):
        # The Grammar calls this, since it's the one that knows which Parts of Speech exist.
        self._check(entry)
        # Inflection Classes belong to one Part of Speech, so a new Part of Speech puts the Entry back on the default.
        if part_of_speech_id != entry._part_of_speech_id:
            entry._inflection_class_id = None
        entry._part_of_speech_id = part_of_speech_id

    def _set_derivation(self, entry: Entry, derived_from_id: int | None, derivation_rule_id: int | None):
        # The Grammar calls this too, since it's the one that knows which Derivation rules exist.
        self._check(entry)
        entry._derived_from_id = derived_from_id
        entry._derivation_rule_id = derivation_rule_id

    def _set_infix_position(self, entry: Entry, position: InfixPosition | None):
        # The Grammar calls this, after checking the Entry is an infix and the Phoneme Class is in the Language.
        self._check(entry)
        entry._infix_position = position

    def with_inflection_class(self, inflection_class: "InflectionClass") -> list[Entry]:
        """Find every Entry that inflects by an Inflection Class, in Lexicon order.

        A default Class has every Entry of its Part of Speech that didn't pick another one.
        """
        return [entry for entry in self._entries.values() if _in_class(entry, inflection_class)]

    def _set_inflection_class(self, entry: Entry, inflection_class_id: int | None):
        # The Grammar calls this, after checking the Class goes with the Entry's Part of Speech.
        self._check(entry)
        entry._inflection_class_id = inflection_class_id

    def search(self, text: str="", field: SearchField=SearchField.GLOSS, tag: Tag | None=None, sort: SortOrder=SortOrder.BEST_MATCH,
               part_of_speech: "PartOfSpeech | None"=None, inflection_class: "InflectionClass | None"=None) -> list[Entry]:
        """Find the Entries whose Form, Gloss, or Definition description matches `text`, optionally only those with `tag`, `part_of_speech`, or `inflection_class`.

        Forms match the IPA text as typed, ignoring spaces. Glosses and descriptions ignore case.
        An Entry matches a Gloss or description search if any of its Definitions does.
        Blank `text` matches every Entry, so this also lists or sorts the whole Lexicon.

        With SortOrder.BEST_MATCH, exact matches come first, then ones that start with `text`, then ones that only contain it.
        SortOrder.FORM puts empty Forms last, and SortOrder.GLOSS goes by the first Gloss of the first Definition.
        Ties stay in Lexicon order.
        """
        query = _search_key(text, field)
        entries = self._entries.values() if tag is None else self.tagged(tag)
        if part_of_speech is not None:
            entries = [entry for entry in entries if entry._part_of_speech_id == part_of_speech.id]
        if inflection_class is not None:
            entries = [entry for entry in entries if _in_class(entry, inflection_class)]
        # First, rank every Entry against the query, and drop the ones that don't match at all.
        ranked = []
        for entry in entries:
            rank = 0
            if query:
                ranks = [_match_rank(query, value) for value in _search_values(entry, field)]
                rank = min((r for r in ranks if r is not None), default=None)
                if rank is None:
                    continue
            ranked.append((rank, entry))
        # Then put them in the order that was asked for. Python's sort is stable, so ties keep Lexicon order.
        if sort is SortOrder.FORM:
            ranked.sort(key=lambda pair: (not pair[1].form, _search_key(str(pair[1].form), SearchField.FORM)))
        elif sort is SortOrder.GLOSS:
            ranked.sort(key=lambda pair: _search_key(pair[1].glosses[0] if pair[1].glosses else "", SearchField.GLOSS))
        else:
            ranked.sort(key=lambda pair: pair[0])
        return [pair[1] for pair in ranked]

    def unfinished(self) -> list[Entry]:
        """Every Entry that still needs a Form, in Lexicon order."""
        return [entry for entry in self._entries.values() if entry.is_unfinished]

    def failing(self, check: Callable[[Form], list[V]]) -> list[tuple[Entry, list[V]]]:
        """Every Entry whose Form fails `check`, with what the check found, in Lexicon order.

        `check` gets each Form and returns a list of problems, where an empty list means it passes.
        Unfinished Entries are left out, since there's nothing to check yet.
        """
        failed = []
        for entry in self._entries.values():
            if entry.is_unfinished:
                continue
            problems = check(entry.form)
            if problems:
                failed.append((entry, problems))
        return failed

    def seed_from_concept_list(self, concepts: Iterable[SeedConcept]) -> list[Entry]:
        """Add one unfinished Entry per concept, in order, so you only need to fill in the Forms.

        Each one gets an empty Form, the concept's Gloss, and its Concept Reference.
        Concepts that a Definition in this Lexicon already links to are skipped, so seeding twice doesn't make duplicates.
        A list can have the same concept twice under different words, like "desk" and "table", and then they're one Entry with both Glosses.
        Returns the new Entries.
        """
        linked = {d.concept_reference for entry in self._entries.values() for d in entry._definitions if d.concept_reference is not None}
        added: dict[ConceptReference, Entry] = {}
        for concept in concepts:
            reference = concept.reference
            entry = added.get(reference)
            if entry is not None:
                # The list has this concept already, so its word becomes another Gloss of the same Definition.
                definition = entry._definitions[0]
                if concept.seed_gloss.strip() and concept.seed_gloss.strip() not in definition.glosses:
                    self.edit_definition(entry, definition, definition.glosses + (concept.seed_gloss,))
                continue
            if reference in linked:
                continue
            entry = self.add(Form(), [concept.seed_gloss])
            self.set_concept_reference(entry, entry._definitions[0], reference)
            added[reference] = entry
        return list(added.values())

    def homophones_of(self, form: Form | str, exclude: Entry | None=None) -> list[Entry]:
        """Every Entry with exactly this Form, other than `exclude`, in the order they were added.

        Call it before adding or editing an Entry to warn about Homophones. It never stops the save.
        An empty Form never matches, since unfinished Entries (like seeded ones) all have one.
        """
        form = _to_form(form)
        if not form:
            return []
        return [e for e in self._entries.values() if e.form == form and e is not exclude]

    def _check(self, entry: Entry):
        if self._entries.get(entry.id) is not entry:
            raise KeyError(f"Entry {entry.id} isn't in this Lexicon")

    def _check_definition(self, entry: Entry, definition: Definition):
        self._check(entry)
        if not any(d is definition for d in entry._definitions):
            raise KeyError(f"Definition {definition.id} isn't on Entry {entry.id}")

    def _new_definition(self, glosses: Iterable[str], terms: Iterable[str], description: str) -> Definition:
        return Definition(self._new_id(), _clean_glosses(glosses), _clean_terms(terms), description.strip())

    def _restore(self, entry: Entry):
        # Put back an Entry loaded from a file, keeping its IDs.
        self._entries[entry.id] = entry

    def _set_etymons(self, entry: Entry, etymons: Iterable[Etymon]):
        # Only the Descent module sets Etymons, since an inherited one has to match a Descent link.
        self._check(entry)
        entry._etymons = list(etymons)

    def _set_made_by(self, entry: Entry, made_by: tuple[int, int] | None):
        # Only the Descent module sets this, for the Entries a Language Change makes in a daughter.
        self._check(entry)
        entry._made_by = made_by

    def _set_morpheme_ids(self, entry: Entry, morpheme_ids: Iterable[int]):
        # Recalculation sets an inherited word's breakdown without set_morphemes' checks, since it checked them itself.
        self._check(entry)
        entry._morpheme_ids = list(morpheme_ids)

    def _add_copy(self, source: Entry, etymons: Iterable[Etymon], form: Form | None=None) -> Entry:
        # Add a new Entry with the Form and Definitions of one in another Lexicon, like an inherited Entry.
        # Recalculation passes the Form the Sound Changes made, which takes the place of the source's.
        entry = Entry(self._new_id(), source.form, [], etymons=etymons)
        self._entries[entry.id] = entry
        self._copy_into(entry, source, form)
        return entry

    def _copy_into(self, entry: Entry, source: Entry, form: Form | None=None) -> bool:
        # Make an Entry's Form and Definitions match another Entry's, and say whether anything changed.
        # Definitions are matched up by position and keep their IDs, so saving only patches what changed.
        self._check(entry)
        before = _content(entry)
        entry._form = source.form if form is None else form
        for i, earlier in enumerate(source._definitions):
            if i == len(entry._definitions):
                entry._definitions.append(Definition(self._new_id(), ()))
            definition = entry._definitions[i]
            definition._glosses = earlier.glosses
            definition._terms = earlier.terms
            definition._description = earlier.description
            definition._concept_reference = earlier.concept_reference
        del entry._definitions[len(source._definitions):]
        return _content(entry) != before

    def __iter__(self) -> Iterator[Entry]:
        return iter(list(self._entries.values()))

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, entry: Entry) -> bool:
        return self._entries.get(entry.id) is entry

def _in_class(entry: Entry, inflection_class: "InflectionClass") -> bool:
    # An Entry that didn't pick a Class is in its Part of Speech's default one.
    if entry._part_of_speech_id != inflection_class.part_of_speech_id:
        return False
    if entry._inflection_class_id is None:
        return inflection_class.is_default
    return entry._inflection_class_id == inflection_class.id

def _content(entry: Entry) -> tuple:
    # The parts of an Entry that Recalculation copies, to tell whether it changed.
    return entry._form, [(d.glosses, d.terms, d.description, d.concept_reference) for d in entry._definitions]

def _splits(form: Form, split: int) -> bool:
    # A split has to leave at least one sound on each side.
    return 0 < split < len(form.phonemes)

def _to_form(form: Form | str) -> Form:
    return form if isinstance(form, Form) else Form.parse(form)

def _search_key(text: str, field: SearchField) -> str:
    # Normalize the Unicode so a letter typed with a combining mark matches the same letter typed precomposed.
    text = unicodedata.normalize("NFC", text)
    if field is SearchField.FORM:
        # Forms ignore spaces like Form.parse does, but IPA cares about case, so that's kept.
        return "".join(text.split())
    return " ".join(text.split()).casefold()

def _search_values(entry: Entry, field: SearchField) -> list[str]:
    if field is SearchField.FORM:
        values = [str(entry.form)]
    elif field is SearchField.GLOSS:
        values = list(entry.glosses)
    else:
        values = [d.description for d in entry.definitions]
    return [_search_key(value, field) for value in values]

def _match_rank(query: str, value: str) -> int | None:
    # Lower is better: 0 is exact, 1 starts with the query, 2 only contains it, and None doesn't match.
    if value == query:
        return 0
    if value.startswith(query):
        return 1
    if query in value:
        return 2
    return None

def _clean_glosses(glosses: Iterable[str]) -> tuple[str, ...]:
    # Drop blank Glosses, so an empty line in the editor doesn't turn into one.
    glosses = tuple(g.strip() for g in glosses if g.strip())
    if not glosses:
        raise ValueError("A Definition needs at least one Gloss")
    return glosses

def _clean_terms(terms: Iterable[str]) -> tuple[str, ...]:
    # Technical terms are optional, so blank ones are just dropped.
    return tuple(t.strip() for t in terms if t.strip())

__all__ = ["AffixType", "ConceptReference", "ConceptSource", "Definition", "Entry", "Etymon", "EtymonKind", "Form", "FormCheck", "InfixEdge", "InfixPosition", "LENGTH_MARK", "Lexicon", "MorphemeInUseError", "MorphemeRole", "SearchField", "SeedConcept", "SortOrder", "check_form"]
