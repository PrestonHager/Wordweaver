# wordweaver_project.py

import os
import re
from collections.abc import Callable, Iterable
from dataclasses import replace
from enum import IntEnum
from pathlib import Path
from typing import TYPE_CHECKING

from allophones import AllophoneRule, AllophoneRules
from descent import Descent, Descents, RecalculationReport
from language_change import REGULAR, ChangeKind, LanguageChange, Scope, ScopeKind
from grammar import DerivationRule, Grammar, GrammaticalCategory, InflectionAction, InflectionClass, InflectionRule, IrregularForm, IrregularOrigin, MorphemeAction, MorphologicalType, Paradigm, PartOfSpeech, Value, WordOrder
from lexicon import AffixType, ConceptReference, ConceptSource, Definition, Entry, Etymon, EtymonKind, Form, InfixEdge, InfixPosition, Lexicon, MorphemeRole
from lexicon_csv import export_csv
from conventions import Capitalization, Conventions, WordBreak
from orthography import CompositionRule, EntrySpellingRule, Orthographies, Orthography, SpellingGap, SpellingRule, SpellingUnit, WritingSystemType
from phoneme_classes import DEFAULT_CLASS_ID_BLOCK, PhonemeClass, PhonemeClasses
from phonology import Phoneme, PhonemeInventory
from sound_change import NotationError, SoundChange, SoundRule
from sound_context import WORD_BOUNDARY, Context, ContextSide, Sound
from spelling_reader import TextReading
from syllable_context import SuprasegmentalEdit, SyllableConditions, ToneTest
from phonotactics import ConstraintAtom, ConstraintMode, IPAFeature, Phonotactics, StressRule, Syllable, SyllablePart, SyllablePosition, SyllableStructure, Violation, parse_notation
from suprasegmentals import Suprasegmentals
from texts import PunctuationToken, Sentence, Text, Texts, Token, UnknownWordToken, WordToken
from keyboard import KEYS, Key, KeyboardLayout, Layer, key as keyboard_key
from keyboard_suggestion import KeyboardSuggestion, fill_suggested
from tags import Tag, Tags
from glyphs import DEFAULT_ADVANCE_WIDTH, Glyph, Glyphs, Outline, check_advance_width, check_fitted_count, outline_from_deltas, outline_to_deltas
from guide_lines import DEFAULT_GUIDE_LINES, GuideLines
from freehand import FreehandDrawing, drawing_from_deltas, drawing_to_deltas, strokes_to_deltas
from writing import DEFAULT_FONT_VERSION, FULL_SCALE, Component, FontVersion, ComponentPlacement, ComponentRole, Grapheme, Script, Scripts, WritingDirection, check_code_point, is_private_use
from wwformat import ChunkType, CorruptFileError, FileContents, NewerVersionError, ProjectFileError, StringTable, UnknownChunkError, pb

if TYPE_CHECKING:
    # font_export needs fontTools, which is only loaded once a font is exported.
    from font_export import ExportedFont

DEFAULT_GLOSS_LANGUAGE = "en"

# A loose check for BCP 47 codes: an ISO 639 language, then any subtags like a region or script.
_LANGUAGE_CODE = re.compile(r"[a-z]{2,3}(-[a-z0-9]{1,8})*")

def normalize_language_code(code: str) -> str:
    """Tidy a BCP 47 code like " EN-gb " into "en-GB".

    :raises ValueError: If it doesn't look like a language code.
    """
    code = code.strip().replace("_", "-").lower()
    if not _LANGUAGE_CODE.fullmatch(code):
        raise ValueError(f"{code!r} isn't a language code like \"en\"")
    # Regions are written in capitals by convention, like "en-GB".
    primary, *subtags = code.split("-")
    return "-".join([primary] + [tag.upper() if len(tag) == 2 else tag for tag in subtags])

# Compact the file on save once patches would be more than this share of it.
COMPACT_AT = 0.25

class LanguageKind(IntEnum):
    """A label for a Language. It's only a description and doesn't change how the Language works."""
    # The values match the LanguageKind enum in the .proto, so they can be saved as is.
    LANGUAGE = 0
    PROTO_LANGUAGE = 1
    DIALECT = 2
    CREOLE = 3

    def __str__(self) -> str:
        return self.name.replace("_", "-").title()

class Language:
    """One conlang inside a Project, with its own Phoneme Inventory, Lexicon, Grammar, Orthographies, and Texts."""

    def __init__(self, id: int, name: str, new_id: Callable[[], int], kind: LanguageKind, default_class_ids_start: int, tags: Tags | None=None):
        # Languages are made by Project.add_language, which hands out the IDs.
        self._id = id
        self.name = name
        self.kind = kind
        self.inventory = PhonemeInventory(new_id)
        self._classes = PhonemeClasses(self.inventory, new_id, default_class_ids_start)
        self.lexicon = Lexicon(new_id, tags=tags)
        self._allophone_rules = AllophoneRules(self.inventory, self._classes, new_id)
        self._phonotactics = Phonotactics(self.inventory, self._classes, new_id, Suprasegmentals())
        self._grammar = Grammar(self.lexicon, new_id, self.inventory, self._classes)
        self._orthographies = Orthographies(new_id, self.inventory, self._classes, self._phonotactics.syllabify)
        # Removing an Entry also removes the Entry-level Spelling Rules that spell it.
        self.lexicon._removed_listeners.append(self._orthographies._drop_entry)
        self._texts = Texts(new_id, self.lexicon, self._grammar, self._orthographies)

    @property
    def id(self) -> int:
        return self._id

    @property
    def orthographies(self) -> Orthographies:
        """The Language's Orthographies, each writing its Forms in one of the Project's Scripts. Add, rename, and remove them here."""
        return self._orthographies

    @property
    def texts(self) -> Texts:
        """The Language's Texts, made of Sentences whose words point at its Entries. Add, rename, and remove them here,
        and read their Sentences in any of its Orthographies."""
        return self._texts

    def spelling_gaps(self, orthography: Orthography) -> list[SpellingGap]:
        """Every Entry in the Lexicon whose Form an Orthography can't fully spell, with the Phonemes that had no rule.

        It's worked out fresh each time, so it always matches the current rules. Entries with an empty Form are left out.

        :raises KeyError: If the Orthography isn't one of this Language's.
        """
        self._orthographies._check(orthography)
        return orthography.gaps(self.lexicon)

    def read_spelling(self, orthography: Orthography, text: str) -> TextReading:
        """Read text written in one of the Language's Orthographies back into Forms, word by word.

        Each word gets every Form that spells it. Forms Lexicon Entries have come first, then ones the Phonotactics allow.

        :raises KeyError: If the Orthography isn't one of this Language's.
        """
        self._orthographies._check(orthography)
        # Without Syllable Structures every Form breaks the Phonotactics, so they'd tell nothing apart.
        check = self._phonotactics.check if self._phonotactics.syllable_structures else None
        return orthography.read(text, self.lexicon, check)

    def suggest_keyboard_layout(self, orthography: Orthography, replace: bool = False) -> KeyboardSuggestion:
        """Fill in the Keyboard Layout of an Orthography's Script with a suggestion based on how the Orthography spells
        the Lexicon. See keyboard_suggestion.py for how keys are picked.

        Keys already mapped, and dead keys, are kept, and only free keys are filled, unless `replace` is set.
        Then every key is cleared first and the whole layout is suggested. The layout's name is kept either way.

        :raises KeyError: If the Orthography isn't one of this Language's.
        """
        self._orthographies._check(orthography)
        return fill_suggested(orthography.script.keyboard_layout, orthography, self.lexicon, replace)

    @property
    def grammar(self) -> Grammar:
        """The Language's Grammar, with its Parts of Speech and Grammatical Categories, and the Entries' place in it."""
        return self._grammar

    @property
    def suprasegmentals(self) -> Suprasegmentals:
        """The Language's Suprasegmental settings. The Phonotactics read them to put Stress on syllables."""
        return self._phonotactics.suprasegmentals

    @suprasegmentals.setter
    def suprasegmentals(self, suprasegmentals: Suprasegmentals):
        self._phonotactics.suprasegmentals = suprasegmentals

    @property
    def phonotactics(self) -> Phonotactics:
        """The Language's Phonotactics: its Syllable Structures, Phonotactic Constraints, and stress rule, and checking Forms against them."""
        return self._phonotactics

    @property
    def classes(self) -> list[PhonemeClass]:
        """Every Phoneme Class in the Language, defaults first."""
        return list(self._classes)

    def add_class(self, name: str, label: str="") -> PhonemeClass:
        """Make a new, empty Phoneme Class, with an optional short label like N for Syllable Structures.

        :raises ValueError: If the name is empty or another Class has it, or the label isn't valid or is taken.
        """
        return self._classes.add(name, label)

    def remove_class(self, phoneme_class: PhonemeClass):
        """Delete one of the user's own Phoneme Classes.

        :raises ValueError: If it's a default Class, or isn't in this Language.
        """
        self._classes.remove(phoneme_class)

    def get_class(self, name: str) -> PhonemeClass | None:
        return self._classes.get(name)

    def class_with_label(self, label: str) -> PhonemeClass | None:
        """Get the Phoneme Class with a short label, like C."""
        return self._classes.with_label(label)

    def classes_of(self, symbol: str) -> list[PhonemeClass]:
        """Get every Phoneme Class a Phoneme is in."""
        return self._classes.of(symbol)

    def generate_forms(self, count: int, syllables: tuple[int, int] = (1, 3),
                       seed: int | None = None, attempt_limit: int | None = None) -> list[Form]:
        """Generate new Forms that pass this Language's Phonotactics."""
        return self._phonotactics.generate_forms(
            count, syllables, seed, attempt_limit, (entry.form for entry in self.lexicon)
        )

    def generate_syllables(self, count: int, syllables: tuple[int, int] = (1, 3),
                           seed: int | None = None, attempt_limit: int | None = None) -> list[list[Syllable]]:
        """Generate new Forms like `generate_forms`, each one as its syllables with their Suprasegmentals."""
        return self._phonotactics.generate_syllables(
            count, syllables, seed, attempt_limit, (entry.form for entry in self.lexicon)
        )

    def entries_breaking_phonotactics(self) -> list[tuple[Entry, list[Violation]]]:
        """Every Entry in the Lexicon whose Form breaks the Phonotactics, with its violations.

        It's worked out fresh each time, so it always matches the current rules. Entries with an empty Form are left out.
        """
        return self.lexicon.failing(self._phonotactics.check)

    def paradigm(self, entry: Entry) -> Paradigm:
        """Work out an Entry's Paradigm like Grammar.paradigm, with each cell's Form checked against the Phonotactics.

        A cell whose Form breaks them still gets built, it just carries its violations as a warning.

        :raises KeyError: If the Entry isn't in this Language's Lexicon.
        """
        # The Grammar doesn't know about the Phonotactics, so we check its cells here, where the Language has both.
        paradigm = self._grammar.paradigm(entry)
        cells = [replace(cell, violations=tuple(self._phonotactics.check(cell.form))) for cell in paradigm]
        return Paradigm(paradigm.entry, paradigm.categories, cells)

    @property
    def allophone_rules(self) -> list[AllophoneRule]:
        return list(self._allophone_rules)

    def add_allophone_rule(self, phoneme: str, allophone: str, before: ContextSide | str=None, after: ContextSide | str=None) -> AllophoneRule:
        """Say a Phoneme is pronounced as an Allophone between two contexts, like /t/ → [ɾ] / Vowel _ Vowel.

        Each side of the context is a Phoneme (or its IPA symbol), a Phoneme Class, WORD_BOUNDARY, or None for anything.

        :raises ValueError: If a Phoneme or Class isn't in this Language, or the Allophone isn't valid IPA.
        """
        return self._allophone_rules.add(phoneme, allophone, before, after)

    def remove_allophone_rule(self, rule: AllophoneRule):
        self._allophone_rules.remove(rule)

    def allophones_of(self, symbol: str) -> list[str]:
        """Get the Allophones a Phoneme's rules give it, each once."""
        return self._allophone_rules.of(symbol)

    def __repr__(self) -> str:
        return f"<Language {self.id} {self.name!r}: {', '.join(self.inventory.symbols)}>"

class Project:
    """A collection of Languages and Scripts, saved to and loaded from a v1 .wwproj file."""

    def __init__(self, name: str, file: str | Path | None=None):
        self.name = name
        self.file = file
        self._languages: list[Language] = []
        # Every record in the Project takes its ID from this counter, so IDs are never reused.
        self._next_id = 1
        # Ancillary chunks from a newer app that we skipped on load, held so saving doesn't lose them.
        self._unknown_chunks = []
        # Tags are shared by every Language, and removing one takes it off every Entry.
        self.tags = Tags(self._new_id, self._untag_everywhere)
        # Scripts belong to the Project, so every Language can write with them.
        # Removing one also removes the Orthographies that write with it.
        self._scripts = Scripts(self._new_id, self._drop_script_everywhere)
        # Glyphs are the drawn shapes of the Scripts' Graphemes.
        self._glyphs = Glyphs(self._new_id, self._scripts)
        self._gloss_language = DEFAULT_GLOSS_LANGUAGE
        # The Descent links between Languages, which also Recalculate daughters.
        self._descents = Descents(lambda: self._languages, self._new_id)
        # What the file held after the last save or load, so saves can append only the changes.
        self._saved: FileContents | None = None
        self._saved_path: str | None = None
        self._saved_stat: tuple[int, int] | None = None

    @property
    def gloss_language(self) -> str:
        """The language Glosses are written in, as a BCP 47 code like "en". It decides which dictionary is searched."""
        return self._gloss_language

    @gloss_language.setter
    def gloss_language(self, code: str):
        """:raises ValueError: If `code` doesn't look like a BCP 47 language code."""
        self._gloss_language = normalize_language_code(code)

    @property
    def languages(self) -> list[Language]:
        return list(self._languages)

    @property
    def descents(self) -> Descents:
        """The Descent links between the Project's Languages. Use it to add parents and to Recalculate a daughter."""
        return self._descents

    @property
    def scripts(self) -> Scripts:
        """The Project's Scripts, which any of its Languages can write with. Add, rename, and remove them here."""
        return self._scripts

    @property
    def glyphs(self) -> Glyphs:
        """The Glyphs of the Project's Graphemes. Set and get a Grapheme's outline here."""
        return self._glyphs

    @property
    def is_dirty(self) -> bool:
        """Whether the Project has changes that are not in its saved file."""
        if self.file is None or self._saved is None:
            return True
        return self._to_contents(self._saved.strings.copy()).patch_from(self._saved) is not None

    def add_language(self, name: str, kind: LanguageKind=LanguageKind.LANGUAGE) -> Language:
        language = Language(self._new_id(), name, self._new_id, kind, self._reserve_ids(DEFAULT_CLASS_ID_BLOCK), tags=self.tags)
        self._languages.append(language)
        return language

    def add_daughter(self, parent: Language, name: str, kind: LanguageKind=LanguageKind.LANGUAGE) -> Language:
        """Make a new Language that descends from `parent`.

        It starts with a copy of the parent's Phoneme Inventory, so its inherited Forms use sounds it has.
        Its Lexicon starts empty, and Recalculating it fills in the inherited Entries.

        :raises ValueError: If the parent isn't in this Project.
        """
        if parent not in self._languages:
            raise ValueError(f"{parent.name} isn't in this Project")
        daughter = self.add_language(name, kind)
        daughter.inventory.set_symbols(parent.inventory.symbols)
        for symbol in parent.inventory.symbols:
            daughter.inventory.set_frequency(symbol, parent.inventory.frequency(symbol))
        self._descents.link(parent, daughter)
        return daughter

    def recalculate(self, daughter: Language) -> RecalculationReport:
        """Rebuild a daughter's inherited Entries from its parents. See Descents.recalculate.

        :raises ValueError: If the Language isn't in this Project.
        """
        return self._descents.recalculate(daughter)

    def borrow(self, entry: Entry, borrower: Language, form: Form | str | None=None) -> Entry:
        """Borrow an Entry from another Language as a Loanword, with its Form adapted to the borrower. See Descents.borrow.

        :raises ValueError: If the borrower or the Entry isn't in this Project, or the Entry is already the borrower's.
        """
        return self._descents.borrow(entry, borrower, form)

    def calque(self, entry: Entry, borrower: Language, morphemes: Iterable[Entry], form: Form | str | None=None) -> Entry:
        """Make a Calque of an Entry from another Language, built from the borrower's own Morphemes. See Descents.calque.

        :raises ValueError: If either Language or the Entry isn't in this Project, or a Morpheme isn't a Root or Affix in the borrower.
        """
        return self._descents.calque(entry, borrower, morphemes, form)

    def generate_forms(self, language: Language, count: int, syllables: tuple[int, int] = (1, 3),
                       seed: int | None = None, attempt_limit: int | None = None) -> list[Form]:
        """Generate new Forms for a Language, skipping its existing Lexicon Forms."""
        if language not in self._languages:
            raise ValueError(f"{language.name} isn't in this Project")
        return language.generate_forms(count, syllables, seed, attempt_limit)

    def generate_syllables(self, language: Language, count: int, syllables: tuple[int, int] = (1, 3),
                           seed: int | None = None, attempt_limit: int | None = None) -> list[list[Syllable]]:
        """Generate new Forms for a Language like `generate_forms`, each one as its syllables with their Suprasegmentals."""
        if language not in self._languages:
            raise ValueError(f"{language.name} isn't in this Project")
        return language.generate_syllables(count, syllables, seed, attempt_limit)

    def apply_generated_forms(self, language: Language, forms: Iterable[Form],
                              fill_unfinished: bool = False) -> list[Entry]:
        """Add generated Forms to a Language's Lexicon or fill its unfinished Entries."""
        if language not in self._languages:
            raise ValueError(f"{language.name} isn't in this Project")
        return (language.lexicon.fill_unfinished(forms) if fill_unfinished
                else language.lexicon.add_generated_forms(forms))

    def entries_breaking_phonotactics(self, language: Language) -> list[tuple[Entry, list[Violation]]]:
        """Every Entry in a Language's Lexicon whose Form breaks its Phonotactics, with the violations."""
        if language not in self._languages:
            raise ValueError(f"{language.name} isn't in this Project")
        return language.entries_breaking_phonotactics()

    def remove_language(self, language: Language):
        """Remove a Language and everything in it. Its IDs are never handed out again.

        Its Descent links go too, and its daughters' inherited Entries from it become ordinary Entries.

        :raises ValueError: If the Language isn't in this Project.
        """
        if language not in self._languages:
            raise ValueError(f"{language.name} isn't in this Project")
        self._descents._language_removed(language)
        self._languages.remove(language)

    def tagged(self, tag: Tag) -> list[Entry]:
        """Find every Entry with a Tag, in every Language."""
        return [entry for language in self._languages for entry in language.lexicon.tagged(tag)]

    def export_lexicon_csv(self, language: Language) -> str:
        """Return a Language's Lexicon as CSV text, with one row per Definition. See lexicon_csv for the columns.

        :raises ValueError: If the Language isn't in this Project.
        """
        if language not in self._languages:
            raise ValueError(f"Language {language.id} isn't in this Project")
        return export_csv(language.lexicon, self.tags)

    def export_font(self, script: Script) -> "ExportedFont":
        """Return a Script exported as an OpenType font, with its name, version, and install instructions. See font_export.

        :raises ValueError: If the Script isn't in this Project.
        """
        if script not in self._scripts:
            raise ValueError(f"Script {script.id} isn't in this Project")
        from font_export import export_font
        return export_font(self._glyphs, script)

    def _untag_everywhere(self, tag: Tag):
        for language in self._languages:
            for entry in language.lexicon.tagged(tag):
                language.lexicon.untag(entry, tag)

    def _drop_script_everywhere(self, script: Script):
        for language in self._languages:
            language.orthographies._drop_script(script)

    def _new_id(self) -> int:
        return self._reserve_ids(1)

    def _reserve_ids(self, count: int) -> int:
        # Hand out `count` IDs in a row and return the first one.
        start = self._next_id
        self._next_id += count
        return start

    def save(self, file: str | Path | None=None):
        """Save the whole Project to `file`, or to the file it was last saved to or loaded from.

        :raises ValueError: If there's no file to save to.
        """
        if file is not None:
            self.file = file
        if self.file is None:
            raise ValueError("The Project doesn't have a file to save to")
        if self._saved is not None and self._saved_path == os.path.abspath(self.file) and self._saved_stat == _stat(self.file):
            # The file already holds what we last saved, so we only append what changed since then.
            contents = self._to_contents(self._saved.strings.copy())
            assert self._saved_stat is not None
            patch = contents.patch_from(self._saved) or b""
            contents.patch_bytes = self._saved.patch_bytes + len(patch)
            file_size = self._saved_stat[0] + len(patch)
            # Once patches would take up more than about a quarter of the file, write it out clean instead.
            if contents.patch_bytes > file_size * COMPACT_AT:
                self.compact()
                return
            if patch:
                FileContents.append(self.file, patch)
        else:
            # The first save to a file writes the whole Project.
            self.compact()
            return
        self._remember_saved(contents)

    def compact(self):
        """Save the whole Project to its file, leaving out all the patches.

        It's written to a new file that then replaces the old one, so a crash part way through leaves the old file as it was.

        :raises ValueError: If there's no file to save to.
        """
        if self.file is None:
            raise ValueError("The Project doesn't have a file to save to")
        contents = self._to_contents(StringTable())
        contents.write(self.file)
        self._remember_saved(contents)

    def _remember_saved(self, contents: FileContents):
        # Keep what's in the file, so the next save can tell what changed.
        assert self.file is not None
        self._saved = contents
        self._saved_path = os.path.abspath(self.file)
        self._saved_stat = _stat(self.file)

    @classmethod
    def load(cls, file: str | Path) -> "Project":
        """Load a Project from a v1 .wwproj file.

        :raises FileNotFoundError: If the file doesn't exist.
        :raises ProjectFileError: If the file isn't a Project file, or is damaged.
        """
        contents = FileContents.read(file)
        project = cls._from_contents(contents)
        project.file = file
        # A broken patch is still sitting at the end of the file, so the next save has to write the whole file.
        if not contents.dropped_patch:
            project._remember_saved(contents)
        return project

    def _to_contents(self, strings: StringTable) -> FileContents:
        # Each record goes in its own table, pointing at its parent by ID.
        contents = FileContents(strings)
        strings = contents.strings
        info = contents.get(ChunkType.PROJECT)
        info.name = strings.index(self.name)
        info.next_id = self._next_id
        info.gloss_language = strings.index(self.gloss_language)
        info.last_private_use_code_point = self._scripts.last_private_use or 0
        for tag in self.tags:
            contents.add_record(ChunkType.TAGS, pb.Tag(id=tag.id, name=strings.index(tag.name)))
        for script in self._scripts:
            guides = script.guide_lines
            version = script.export_font_version
            contents.add_record(ChunkType.SCRIPTS, pb.Script(
                id=script.id, name=strings.index(script.name), font=strings.index(script.font),
                # The default font name and version are left out too, so a Script that never set them saves the same as before.
                export_font_name=strings.index(script.export_font_name),
                **({} if version == DEFAULT_FONT_VERSION else dict(export_font_version_major=version.major, export_font_version_minor=version.minor)),
                direction=int(script.direction),  # pyright: ignore[reportArgumentType]  WritingDirection has the proto enum's values.
                # The default guide lines are left out, so a Script that never changed them saves the same as before.
                **({} if guides == DEFAULT_GUIDE_LINES else dict(
                    x_height=guides.x_height, cap_height=guides.cap_height, ascender=guides.ascender, descender=guides.descender))))
            # The code point is left out when there isn't one, so it loads back as None.
            for position, grapheme in enumerate(script.graphemes):
                contents.add_record(ChunkType.GRAPHEMES, pb.Grapheme(
                    id=grapheme.id, script_id=script.id, name=strings.index(grapheme.name),
                    code_point=grapheme.code_point, position=position,
                    components=[_save_component(c) for c in grapheme.components]))
            # A Keyboard Layout with nothing in it isn't saved, so Scripts without one don't grow the file.
            layout = script.keyboard_layout
            if not layout.is_empty:
                contents.add_record(ChunkType.KEYBOARD_LAYOUTS, pb.KeyboardLayout(
                    id=script.id, name=strings.index(layout.custom_name), keys=_save_key_mappings(layout, strings)))
        # A composed Glyph is saved without contours, since it's built from its Components' Glyphs when it's loaded.
        for glyph in self._glyphs._stored():
            contents.add_record(ChunkType.GLYPHS, pb.Glyph(
                id=glyph.id, grapheme_id=glyph.grapheme_id,
                advance_width=None if glyph.advance_width == DEFAULT_ADVANCE_WIDTH else glyph.advance_width,
                composed=glyph.is_composed,
                contours=[] if glyph.is_composed else [pb.GlyphContour(kinds=kinds, deltas=deltas) for kinds, deltas in outline_to_deltas(glyph.outline)]))  # pyright: ignore[reportArgumentType]  PointKind has the proto enum's values.
            if glyph.drawing is not None:
                # The drawing shares its Glyph's ID, since a Glyph has at most one.
                contents.add_record(ChunkType.FREEHAND_DRAWINGS, pb.FreehandDrawing(  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
                    id=glyph.id, smoothness=glyph.drawing.smoothness,
                    shapes=[pb.FreehandShape(deltas=deltas) for deltas in drawing_to_deltas(glyph.drawing)],  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
                    strokes=[pb.FreehandStroke(deltas=deltas, width=width) for deltas, width in strokes_to_deltas(glyph.drawing)],  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
                    stroke_contours=glyph.fitted_count - len(glyph.drawing.shapes)))
        for language in self._languages:
            suprasegmentals = language.suprasegmentals
            contents.add_record(ChunkType.LANGUAGES, pb.Language(
                id=language.id, name=strings.index(language.name), kind=language.kind, default_class_ids_start=language._classes.default_ids_start,  # pyright: ignore[reportArgumentType]  LanguageKind has the proto enum's values.
                stress=suprasegmentals.stress, tones=[strings.index(tone) for tone in suprasegmentals.tones], length=suprasegmentals.length,
                stress_rule=int(language.phonotactics.stress_rule),  # pyright: ignore[reportArgumentType]  StressRule has the proto enum's values.
                word_order=int(language.grammar.word_order), morphological_type=int(language.grammar.morphological_type),  # pyright: ignore[reportArgumentType]  Same for these.
                primary_orthography_id=language.orthographies.primary.id if language.orthographies.primary is not None else 0))
            for position, orthography in enumerate(language.orthographies):
                contents.add_record(ChunkType.ORTHOGRAPHIES, pb.Orthography(
                    id=orthography.id, language_id=language.id, name=strings.index(orthography.name), script_id=orthography.script.id,
                    writing_system_type=int(orthography.writing_system_type), position=position,  # pyright: ignore[reportArgumentType]  WritingSystemType has the proto enum's values.
                    **_conventions_fields(orthography.conventions, strings)))
                # Rules broken by a removed Grapheme are saved too, so fixing the Script doesn't lose them.
                # A rule whose context lost its Phoneme or Class isn't saved, the same as an Allophone Rule.
                for rule_position, rule in enumerate(orthography.rules):
                    if not orthography.context_is_live(rule):
                        continue
                    contents.add_record(ChunkType.SPELLING_RULES, pb.SpellingRule(
                        id=rule.id, orthography_id=orthography.id, phonemes=[strings.index(symbol) for symbol in rule.phonemes],
                        grapheme_ids=rule.grapheme_ids, position=rule_position, unit=int(rule.unit),  # pyright: ignore[reportArgumentType]  SpellingUnit has the proto enum's values.
                        context_before=_side_to_record(rule.context.before), context_after=_side_to_record(rule.context.after)))
                for rule_position, rule in enumerate(orthography.entry_rules):
                    contents.add_record(ChunkType.ENTRY_SPELLING_RULES, pb.EntrySpellingRule(
                        id=rule.id, orthography_id=orthography.id, entry_id=rule.entry_id,
                        grapheme_ids=rule.grapheme_ids, position=rule_position))
                for rule_position, rule in enumerate(orthography.composition_rules):
                    contents.add_record(ChunkType.COMPOSITION_RULES, pb.CompositionRule(
                        id=rule.id, orthography_id=orthography.id, position=rule_position,
                        placements=[int(p) for p in rule.placements]))  # pyright: ignore[reportArgumentType]  ComponentPlacement has the proto enum's values.
            for position, text in enumerate(language.texts):
                contents.add_record(ChunkType.TEXTS, pb.Text(id=text.id, language_id=language.id, name=strings.index(text.name), position=position))
                for sentence_position, sentence in enumerate(text.sentences):
                    contents.add_record(ChunkType.SENTENCES, pb.Sentence(
                        id=sentence.id, text_id=text.id, tokens=[_token_to_record(token, strings) for token in sentence.tokens],
                        translation=strings.index(sentence.translation), position=sentence_position))
            for phoneme in language.inventory:
                # The Frequency is left out when there isn't one, so it loads back as None.
                contents.add_record(ChunkType.PHONEMES, pb.Phoneme(id=phoneme.id, language_id=language.id, symbol=strings.index(phoneme.symbol), frequency=language.inventory.frequency(phoneme.symbol)))
            # Default Classes are rebuilt on load, so only save the ones the user changed.
            for phoneme_class in language.classes:
                if phoneme_class.is_default and not (phoneme_class.is_renamed or phoneme_class.is_hand_edited or phoneme_class.is_relabeled):
                    continue
                record = pb.PhonemeClass(id=phoneme_class.id, language_id=language.id, name=strings.index(phoneme_class.name), label=strings.index(phoneme_class.label))  # pyright: ignore[reportCallIssue]  Generated protobuf stubs omit an optional field.
                if phoneme_class.is_default:
                    default = phoneme_class._default
                    if default is not None:
                        record.default_key = strings.index(default.key)
                if not phoneme_class.is_default or phoneme_class.is_hand_edited:
                    record.hand_edited = True
                    record.phoneme_ids.extend(p.id for p in phoneme_class.phonemes)
                contents.add_record(ChunkType.PHONEME_CLASSES, record)
            for part_of_speech in language.grammar.parts_of_speech:
                contents.add_record(ChunkType.PARTS_OF_SPEECH, pb.PartOfSpeech(id=part_of_speech.id, language_id=language.id, name=strings.index(part_of_speech.name)))
            # Categories and Values keep their place in the order, so Paradigms come back the same way round.
            for position, category in enumerate(language.grammar.categories):
                contents.add_record(ChunkType.GRAMMATICAL_CATEGORIES, pb.GrammaticalCategory(
                    id=category.id, language_id=language.id, name=strings.index(category.name),
                    part_of_speech_ids=category.part_of_speech_ids, position=position))
                for value_position, value in enumerate(category.values):
                    contents.add_record(ChunkType.CATEGORY_VALUES, pb.CategoryValue(
                        id=value.id, category_id=category.id, name=strings.index(value.name),
                        abbreviation=strings.index(value.abbreviation), position=value_position))
            # Inflection Classes and their rules are saved, but the Paradigm cells they make aren't (ADR 0003).
            for inflection_class in language.grammar.inflection_classes:
                contents.add_record(ChunkType.INFLECTION_CLASSES, pb.InflectionClass(
                    id=inflection_class.id, part_of_speech_id=inflection_class.part_of_speech_id,
                    name=strings.index(inflection_class.name), is_default=inflection_class.is_default))
                for rule_position, rule in enumerate(inflection_class.rules):
                    # A rule that names a Phoneme or Class that's gone isn't saved, like an Allophone Rule.
                    if not language.grammar.rule_is_live(rule):
                        continue
                    record = pb.InflectionRule(id=rule.id, inflection_class_id=inflection_class.id, value_ids=rule.value_ids, position=rule_position)
                    _action_to_record(rule.morpheme_action, record)
                    contents.add_record(ChunkType.INFLECTION_RULES, record)
            # Derivation rules that name a gone Phoneme or Class aren't saved either, and their Entries lose the link, like removing the rule.
            saved_derivation_rules = set()
            for derivation_rule in language.grammar.derivation_rules:
                if not language.grammar.rule_is_live(derivation_rule):
                    continue
                record = pb.DerivationRule(id=derivation_rule.id, source_part_of_speech_id=derivation_rule.source_part_of_speech_id,
                                           target_part_of_speech_id=derivation_rule.target_part_of_speech_id)
                _action_to_record(derivation_rule.morpheme_action, record)
                contents.add_record(ChunkType.DERIVATION_RULES, record)
                saved_derivation_rules.add(derivation_rule.id)
            for entry in language.lexicon:
                # Inherited Entries are saved like any other, since Recalculation only runs when asked (ADR 0003).
                for position, etymon in enumerate(entry.etymons):
                    contents.add_record(ChunkType.ETYMONS, pb.Etymon(
                        id=etymon.id, entry_id=entry.id, kind=int(etymon.kind),  # pyright: ignore[reportArgumentType]  EtymonKind has the proto enum's values.
                        earlier_entry_id=etymon.earlier_entry_id, descent_id=etymon.descent_id or 0, position=position))
                derivation_rule_id = entry.derivation_rule_id if entry.derivation_rule_id in saved_derivation_rules else 0
                form = [strings.index(symbol) for symbol in entry.form.phonemes]
                # An infix whose Phoneme Class was removed has nowhere to go, so it's saved without a position.
                infix_class = language.grammar.infix_class_of(entry)
                infix_edge = int(entry.infix_position.edge) if entry.infix_position is not None and infix_class is not None else 0
                contents.add_record(ChunkType.ENTRIES, pb.Entry(
                    id=entry.id, language_id=language.id, form=form, tag_ids=entry.tag_ids,
                    part_of_speech_id=entry.part_of_speech_id or 0,
                    morpheme_role=int(entry.morpheme_role),  # pyright: ignore[reportArgumentType]  MorphemeRole has the proto enum's values.
                    affix_type=int(entry.affix_type or 0),  # pyright: ignore[reportArgumentType]  AffixType has the proto enum's values.
                    morpheme_ids=entry.morpheme_ids, inflection_class_id=entry.inflection_class_id or 0,
                    derived_from_id=entry.derived_from_id or 0, derivation_rule_id=derivation_rule_id,
                    infix_edge=infix_edge,  # pyright: ignore[reportArgumentType]  InfixEdge has the proto enum's values.
                    infix_class_id=infix_class.id if infix_edge and infix_class is not None else 0,
                    circumfix_split=entry.circumfix_split or 0))
                for position, definition in enumerate(entry.definitions):
                    record = pb.Definition(
                        id=definition.id,
                        entry_id=entry.id,
                        glosses=[strings.index(gloss) for gloss in definition.glosses],
                        position=position,
                        terms=[strings.index(term) for term in definition.terms],
                        description=strings.index(definition.description),
                    )
                    reference = definition.concept_reference
                    if reference is not None:
                        record.concept_source = reference.source  # pyright: ignore[reportAttributeAccessIssue]  ConceptSource has the proto enum's values.
                        record.concept_id = strings.index(reference.id)
                    contents.add_record(ChunkType.DEFINITIONS, record)
            # Only the Irregular Forms are saved, even orphaned ones, since regular cells come back from the rules.
            for irregular in language.grammar.irregular_forms:
                contents.add_record(ChunkType.IRREGULAR_FORMS, pb.IrregularForm(
                    id=irregular.id, entry_id=irregular.entry_id, value_ids=irregular.value_ids,
                    form=[strings.index(symbol) for symbol in irregular.form.phonemes],
                    origin=int(irregular.origin),  # pyright: ignore[reportArgumentType]  IrregularOrigin has the proto enum's values.
                    suppletion_root_id=irregular.suppletion_root_id or 0))
            for rule in language.allophone_rules:
                contents.add_record(ChunkType.ALLOPHONE_RULES, pb.AllophoneRule(
                    id=rule.id, language_id=language.id, phoneme_id=rule.phoneme.id, allophone=strings.index(rule.allophone),
                    before=_side_to_record(rule.before), after=_side_to_record(rule.after)))
            for structure in language.phonotactics.syllable_structures:
                contents.add_record(ChunkType.SYLLABLE_STRUCTURES, pb.SyllableStructure(  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf message.
                    id=structure.id, language_id=language.id, notation=strings.index(structure.notation),
                    long_positions=sorted(structure.long_positions)))
            for constraint in language.phonotactics.constraints:
                contents.add_record(ChunkType.PHONOTACTIC_CONSTRAINTS, pb.PhonotacticConstraint(
                    id=constraint.id,
                    language_id=language.id,
                    atoms=[strings.index(atom.value) for atom in constraint.atoms],
                    atom_classes=[atom.is_class for atom in constraint.atoms],
                    part=0 if constraint.part is None else list(SyllablePart).index(constraint.part) + 1,
                    position=int(constraint.position),
                    across_boundaries=constraint.across_boundaries,
                    mode=int(constraint.mode),
                    disabled=not constraint.enabled,
                    target=strings.index(constraint.target.value) if constraint.target is not None else 0,
                    target_class=constraint.target is not None and constraint.target.is_class,
                    target_part=0 if constraint.target_part is None else list(SyllablePart).index(constraint.target_part) + 1,
                    feature=int(constraint.feature),
                ))
        for descent in self._descents:
            contents.add_record(ChunkType.DESCENTS, pb.Descent(id=descent.id, parent_language_id=descent.parent_id, daughter_language_id=descent.daughter_id))
            # Only the Changes that still count are saved, like Allophone Rules.
            for position, change in enumerate(self._descents.changes(descent)):
                contents.add_record(ChunkType.LANGUAGE_CHANGES, _change_to_record(change, descent, self._descents, position, strings))
        contents.unknown_chunks = list(self._unknown_chunks)
        return contents

    @classmethod
    def _from_contents(cls, contents: FileContents) -> "Project":
        strings = contents.strings
        info = contents.get(ChunkType.PROJECT)
        project = cls(strings[info.name])
        # Files saved before the Gloss Language existed have none, so they stay English.
        try:
            project.gloss_language = strings[info.gloss_language] or DEFAULT_GLOSS_LANGUAGE
        except ValueError as e:
            raise CorruptFileError(f"The Gloss Language {strings[info.gloss_language]!r} isn't a language code") from e
        # First, rebuild the Languages, then put each Phoneme back into its Language.
        # First, make sure new IDs can't collide with loaded ones, even if next_id was missing.
        reserved = [r.default_class_ids_start + DEFAULT_CLASS_ID_BLOCK for r in contents.records(ChunkType.LANGUAGES) if r.default_class_ids_start]
        project._next_id = max([info.next_id, 1] + [id + 1 for id in contents.record_ids()] + reserved)
        # Then rebuild the Languages, then put each Phoneme back into its Language.
        languages = {}
        for record in contents.records(ChunkType.LANGUAGES):
            # A kind from a newer version that we don't know about falls back to a plain Language.
            kind = LanguageKind(record.kind) if record.kind in LanguageKind._value2member_map_ else LanguageKind.LANGUAGE
            # Files from before Phoneme Classes don't have default Class IDs yet, so give them some now.
            class_ids_start = record.default_class_ids_start or project._reserve_ids(DEFAULT_CLASS_ID_BLOCK)
            language = Language(record.id, strings[record.name], project._new_id, kind, class_ids_start, tags=project.tags)
            try:
                language.suprasegmentals = Suprasegmentals(record.stress, [strings[tone] for tone in record.tones], record.length)
            except ValueError as e:
                raise CorruptFileError(f"Language {record.id} has bad tones") from e
            # A stress rule from a newer version that we don't know about falls back to initial stress.
            if record.stress_rule in StressRule._value2member_map_:
                language.phonotactics.stress_rule = StressRule(record.stress_rule)
            # Same for the Word Order and Morphological Type, which fall back to the defaults.
            if record.word_order in WordOrder._value2member_map_:
                language.grammar.word_order = WordOrder(record.word_order)
            if record.morphological_type in MorphologicalType._value2member_map_:
                language.grammar.morphological_type = MorphologicalType(record.morphological_type)
            languages[record.id] = language
            project._languages.append(language)
        _load_descents(project, contents, languages)
        for record in contents.records(ChunkType.PHONEMES):
            if record.language_id not in languages:
                raise CorruptFileError(f"Phoneme {record.id} belongs to a Language that isn't in the file")
            inventory = languages[record.language_id].inventory
            inventory._restore(Phoneme(record.id, strings[record.symbol]))
            if record.HasField("frequency"):
                try:
                    inventory.set_frequency(strings[record.symbol], record.frequency)
                except ValueError as e:
                    raise CorruptFileError(f"Phoneme {record.id} has a bad Frequency") from e
        # Then apply the user's changes to the default Classes, and put back their own Classes.
        for record in contents.records(ChunkType.PHONEME_CLASSES):
            if record.language_id not in languages:
                raise CorruptFileError(f"Phoneme Class {record.id} belongs to a Language that isn't in the file")
            classes = languages[record.language_id]._classes
            # A default Class from a newer version that we don't know about comes back as a user Class.
            phoneme_class = classes.default(strings[record.default_key]) if record.default_key else None
            if phoneme_class is None:
                phoneme_class = classes._restore(record.id, strings[record.name])
            else:
                phoneme_class._name = strings[record.name]
            # Files from before labels leave it out, so default Classes keep their default labels.
            if record.HasField("label"):
                phoneme_class._label = strings[record.label]  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf stubs omit this field.
            if record.hand_edited:
                phoneme_class._restore_members(record.phoneme_ids)
        # Then put back the Tags, so the Entries can point at them.
        for record in contents.records(ChunkType.TAGS):
            project.tags._restore(Tag(record.id, strings[record.name]))
        # And the Parts of Speech, which the Entries point at too.
        for record in contents.records(ChunkType.PARTS_OF_SPEECH):
            if record.language_id not in languages:
                raise CorruptFileError(f"Part of Speech {record.id} belongs to a Language that isn't in the file")
            languages[record.language_id].grammar._restore_part_of_speech(PartOfSpeech(record.id, strings[record.name]))
        # Then the Grammatical Categories, which point at the Parts of Speech, and their Values.
        # The records come in ID order, so sorting by position keeps ID order for ties.
        grammars = {}
        for record in sorted(contents.records(ChunkType.GRAMMATICAL_CATEGORIES), key=lambda record: record.position):
            if record.language_id not in languages:
                raise CorruptFileError(f"Grammatical Category {record.id} belongs to a Language that isn't in the file")
            grammar = languages[record.language_id].grammar
            if any(grammar.get_part_of_speech(id) is None for id in record.part_of_speech_ids):
                raise CorruptFileError(f"Grammatical Category {record.id} has a Part of Speech that isn't in its Language")
            grammar._restore_category(GrammaticalCategory(record.id, strings[record.name], record.part_of_speech_ids))
            grammars[record.id] = grammar
        for record in sorted(contents.records(ChunkType.CATEGORY_VALUES), key=lambda record: record.position):
            if record.category_id not in grammars:
                raise CorruptFileError(f"Value {record.id} belongs to a Grammatical Category that isn't in the file")
            grammars[record.category_id]._restore_value(Value(record.id, record.category_id, strings[record.name], strings[record.abbreviation]))
        # And the Inflection Classes, which belong to a Part of Speech.
        part_of_speech_grammars = {p.id: language.grammar for language in project._languages for p in language.grammar.parts_of_speech}
        class_grammars = {}
        for record in contents.records(ChunkType.INFLECTION_CLASSES):
            if record.part_of_speech_id not in part_of_speech_grammars:
                raise CorruptFileError(f"Inflection Class {record.id} belongs to a Part of Speech that isn't in the file")
            grammar = part_of_speech_grammars[record.part_of_speech_id]
            if record.is_default and any(c.is_default and c.part_of_speech_id == record.part_of_speech_id for c in grammar.inflection_classes):
                raise CorruptFileError(f"Inflection Class {record.id} is a second default Class for its Part of Speech")
            grammar._restore_inflection_class(InflectionClass(record.id, record.part_of_speech_id, strings[record.name], record.is_default))
            class_grammars[record.id] = grammar
        # Files from before Inflection Classes don't have the default ones, so make them.
        for language in project._languages:
            language.grammar._fill_default_classes()
        # Then gather each Entry's Definitions, and put the Entries back into their Lexicons.
        # The records come in ID order, so sorting by position keeps ID order for ties, like in files saved before positions.
        definitions: dict[int, list[Definition]] = {}
        for record in sorted(contents.records(ChunkType.DEFINITIONS), key=lambda record: record.position):
            definition = Definition(
                record.id,
                [strings[g] for g in record.glosses],
                [strings[t] for t in record.terms],
                strings[record.description],
                _load_concept_reference(record, strings),
            )
            definitions.setdefault(record.entry_id, []).append(definition)
        entry_ids = set()
        for record in contents.records(ChunkType.ENTRIES):
            if record.language_id not in languages:
                raise CorruptFileError(f"Entry {record.id} belongs to a Language that isn't in the file")
            if record.id not in definitions:
                raise CorruptFileError(f"Entry {record.id} doesn't have a Definition")
            if any(project.tags.get(tag_id) is None for tag_id in record.tag_ids):
                raise CorruptFileError(f"Entry {record.id} has a Tag that isn't in the file")
            language = languages[record.language_id]
            # Files from before Parts of Speech leave it out, so those Entries load without one.
            part_of_speech_id = record.part_of_speech_id or None
            if part_of_speech_id is not None and language.grammar.get_part_of_speech(part_of_speech_id) is None:
                raise CorruptFileError(f"Entry {record.id} has a Part of Speech that isn't in its Language")
            form = Form(strings[symbol] for symbol in record.form)
            # A Morpheme role from a newer version that we don't know about falls back to a word.
            role = MorphemeRole(record.morpheme_role) if record.morpheme_role in MorphemeRole._value2member_map_ else MorphemeRole.WORD
            affix_type = None
            if role is MorphemeRole.AFFIX:
                # Likewise an Affix Type we don't know about falls back to a suffix.
                affix_type = AffixType(record.affix_type) if record.affix_type in AffixType._value2member_map_ else AffixType.SUFFIX
            entry = Entry(record.id, form, definitions[record.id], record.tag_ids, part_of_speech_id,
                          morpheme_role=role, affix_type=affix_type, morpheme_ids=record.morpheme_ids,
                          inflection_class_id=_load_inflection_class_id(record, language.grammar, part_of_speech_id),
                          derived_from_id=record.derived_from_id or None, derivation_rule_id=record.derivation_rule_id or None,
                          infix_position=_load_infix_position(record, language, affix_type),
                          circumfix_split=_load_circumfix_split(record, form, affix_type))
            language.lexicon._restore(entry)
            entry_ids.add(record.id)
        if not definitions.keys() <= entry_ids:
            raise CorruptFileError("A Definition belongs to an Entry that isn't in the file")
        _load_etymons(project, contents)
        _load_changes(project, contents)
        # Now every Entry is back, check each word's Morphemes are Roots or Affixes in its own Lexicon.
        for language in project._languages:
            for entry in language.lexicon:
                if entry.morpheme_ids and not entry.is_word:
                    raise CorruptFileError(f"Entry {entry.id} is built from Morphemes but isn't a word")
                for morpheme_id in entry.morpheme_ids:
                    morpheme = language.lexicon.get(morpheme_id)
                    if morpheme is None or not morpheme.is_morpheme:
                        raise CorruptFileError(f"Entry {entry.id} is built from a Morpheme that isn't a Root or Affix in its Language")
        # Now the Inflection rules, which point at Values and Affix Entries. They go back in their Class's order.
        for record in sorted(contents.records(ChunkType.INFLECTION_RULES), key=lambda record: record.position):
            if record.inflection_class_id not in class_grammars:
                raise CorruptFileError(f"Inflection rule {record.id} belongs to an Inflection Class that isn't in the file")
            grammar = class_grammars[record.inflection_class_id]
            if not record.value_ids or any(grammar.get_value(id) is None for id in record.value_ids):
                raise CorruptFileError(f"Inflection rule {record.id} marks a Value that isn't in its Language")
            action = _action_from_record(record, grammar, f"Inflection rule {record.id}")
            grammar._restore_inflection_rule(InflectionRule(record.id, record.inflection_class_id, record.value_ids, action))
        _load_irregular_forms(project, contents)
        # Then the Derivation rules, which point at two Parts of Speech, and an Affix Entry or Phonemes, in one Language.
        for record in contents.records(ChunkType.DERIVATION_RULES):
            grammar = part_of_speech_grammars.get(record.source_part_of_speech_id)
            if grammar is None or part_of_speech_grammars.get(record.target_part_of_speech_id) is not grammar:
                raise CorruptFileError(f"Derivation rule {record.id} has a Part of Speech that isn't in its Language")
            # Files from before Derivation rules had a Morpheme action leave it out, so every rule reads as attaching its Affix.
            action = _action_from_record(record, grammar, f"Derivation rule {record.id}")
            grammar._restore_derivation_rule(DerivationRule(record.id, record.source_part_of_speech_id, record.target_part_of_speech_id, action))
        # Now the rules are back, check each derived Entry's links point inside its own Language.
        for language in project._languages:
            for entry in language.lexicon:
                if entry.derived_from_id is not None and language.lexicon.get(entry.derived_from_id) is None:
                    raise CorruptFileError(f"Entry {entry.id} is derived from an Entry that isn't in its Language")
                if entry.derivation_rule_id is not None and language.grammar.get_derivation_rule(entry.derivation_rule_id) is None:
                    raise CorruptFileError(f"Entry {entry.id} was made with a Derivation rule that isn't in its Language")
        # Then put back the Allophone Rules, now that everything they point at is loaded.
        for record in contents.records(ChunkType.ALLOPHONE_RULES):
            if record.language_id not in languages:
                raise CorruptFileError(f"Allophone Rule {record.id} belongs to a Language that isn't in the file")
            language = languages[record.language_id]
            phonemes = {p.id: p for p in language.inventory}
            classes = {c.id: c for c in language.classes}
            if record.phoneme_id not in phonemes:
                raise CorruptFileError(f"Allophone Rule {record.id} is for a Phoneme that isn't in its Language")
            before = _side_from_record(record.before, phonemes, classes, f"Allophone Rule {record.id}")
            after = _side_from_record(record.after, phonemes, classes, f"Allophone Rule {record.id}")
            language._allophone_rules._restore(record.id, phonemes[record.phoneme_id], strings[record.allophone], before, after)
        # And the Syllable Structures, which only need their notation to be readable.
        for record in contents.records(ChunkType.SYLLABLE_STRUCTURES):
            if record.language_id not in languages:
                raise CorruptFileError(f"Syllable Structure {record.id} belongs to a Language that isn't in the file")
            try:
                positions = parse_notation(strings[record.notation])
            except ValueError as e:
                raise CorruptFileError(f"Syllable Structure {record.id} isn't written right") from e
            if any(i >= len(positions) for i in record.long_positions):
                raise CorruptFileError(f"Syllable Structure {record.id} allows Length on a position it doesn't have")
            languages[record.language_id].phonotactics._restore(record.id, strings[record.notation], record.long_positions)
        for record in contents.records(ChunkType.PHONOTACTIC_CONSTRAINTS):
            if record.language_id not in languages:
                raise CorruptFileError(f"Phonotactic Constraint {record.id} belongs to a Language that isn't in the file")
            if not record.atoms or len(record.atom_classes) != len(record.atoms):
                raise CorruptFileError(f"Phonotactic Constraint {record.id} has no valid atom sequence")
            try:
                part = None if record.part == 0 else list(SyllablePart)[record.part - 1]
                position = SyllablePosition(record.position)
                mode = ConstraintMode(record.mode)
                target_part = None if record.target_part == 0 else list(SyllablePart)[record.target_part - 1]
                feature = IPAFeature(record.feature)
            except (IndexError, ValueError) as e:
                raise CorruptFileError(f"Phonotactic Constraint {record.id} has an invalid scope") from e
            atoms = tuple(ConstraintAtom(strings[value], is_class)
                          for value, is_class in zip(record.atoms, record.atom_classes))
            if mode is ConstraintMode.MATCH and len(atoms) != 1:
                raise CorruptFileError(f"Phonotactic Constraint {record.id} matches a feature but doesn't have one first spot")
            target = ConstraintAtom(strings[record.target], record.target_class) if record.target else None
            # Files from before the switch leave disabled out, so their constraints come back on.
            languages[record.language_id].phonotactics._restore_constraint(
                record.id, atoms, part, position, record.across_boundaries, mode, not record.disabled,
                target, target_part, feature)
        _load_scripts(project, contents)
        _load_orthographies(project, contents, languages)
        _load_texts(contents, languages)
        project._unknown_chunks = list(contents.unknown_chunks)
        return project

def _stat(file: str | Path) -> tuple[int, int] | None:
    # If the file's size or modified time changed, something else wrote to it since we last did.
    try:
        stat = os.stat(file)
    except FileNotFoundError:
        return None
    return stat.st_size, stat.st_mtime_ns

def _load_concept_reference(record, strings) -> ConceptReference | None:
    # No source means no reference.
    if record.concept_source == pb.CONCEPT_SOURCE_NONE:
        return None
    # NOTE: a source from a newer version that we don't know about is dropped, like an unknown Language Kind.
    if record.concept_source not in ConceptSource._value2member_map_:
        return None
    if not strings[record.concept_id]:
        raise CorruptFileError(f"Definition {record.id} has a Concept Reference without an ID")
    return ConceptReference(ConceptSource(record.concept_source), strings[record.concept_id])

def _load_descents(project: "Project", contents: FileContents, languages: dict[int, Language]):
    # Put back the Descent links, once the Languages are. They come in ID order, so each one is checked against the ones before it.
    for record in contents.records(ChunkType.DESCENTS):
        parent = languages.get(record.parent_language_id)
        daughter = languages.get(record.daughter_language_id)
        if parent is None or daughter is None:
            raise CorruptFileError(f"Descent {record.id} links a Language that isn't in the file")
        problem = project._descents._link_problem(parent, daughter)
        if problem is not None:
            raise CorruptFileError(f"Descent {record.id} can't be loaded: {problem}")
        project._descents._restore(Descent(record.id, parent.id, daughter.id))

def _load_etymons(project: "Project", contents: FileContents):
    # Put back each Entry's Etymons, once every Entry is loaded, in their order on the Entry.
    languages = {entry.id: language for language in project._languages for entry in language.lexicon}
    etymons: dict[int, list[Etymon]] = {}
    for record in sorted(contents.records(ChunkType.ETYMONS), key=lambda record: record.position):
        language = languages.get(record.entry_id)
        if language is None:
            raise CorruptFileError(f"Etymon {record.id} belongs to an Entry that isn't in the file")
        # NOTE: a kind from a newer version that we don't know about is dropped, like an unknown Concept Reference source.
        if record.kind not in EtymonKind._value2member_map_:
            continue
        kind = EtymonKind(record.kind)
        descent = project._descents.get(record.descent_id) if record.descent_id else None
        if kind is EtymonKind.INHERITED:
            # An inherited Etymon has to come down a link into its own Language.
            if descent is None or descent.daughter_id != language.id:
                raise CorruptFileError(f"Etymon {record.id} is inherited, but not down a Descent link into its Language")
            # Its earlier Entry may be gone since the last Recalculation, but if it's there it has to be in the parent.
            earlier = languages.get(record.earlier_entry_id)
            if earlier is not None and earlier.id != descent.parent_id:
                raise CorruptFileError(f"Etymon {record.id} is inherited from an Entry that isn't in its parent Language")
        elif descent is not None:
            raise CorruptFileError(f"Etymon {record.id} is a Borrowing, but names a Descent link")
        elif languages.get(record.earlier_entry_id) is language:
            # A Borrowing comes from another Language, so its earlier Entry can't be in its own.
            raise CorruptFileError(f"Etymon {record.id} is a Borrowing from an Entry in its own Language")
        etymons.setdefault(record.entry_id, []).append(Etymon(record.id, kind, record.earlier_entry_id, descent.id if descent is not None else None))
    for entry_id, entry_etymons in etymons.items():
        lexicon = languages[entry_id].lexicon
        entry = lexicon.get(entry_id)
        assert entry is not None
        lexicon._set_etymons(entry, entry_etymons)

def _change_to_record(change: LanguageChange, descent: Descent, descents: Descents, position: int, strings: StringTable) -> pb.LanguageChange:
    record = pb.LanguageChange(id=change.id, descent_id=descent.id, position=position, kind=int(change.kind), disabled=not change.enabled,  # pyright: ignore[reportArgumentType]  ChangeKind has the proto enum's values.
                               name=strings.index(change.name), description=strings.index(change.description), scope=int(change.scope.kind))  # pyright: ignore[reportArgumentType]  Same for ScopeKind.
    # Only what's still in the parent is saved. Changes whose filters lost every value aren't saved at all (see Scope.is_live_in).
    scope, parent = change.scope, descents.parent_of(descent)
    record.scope_entry_ids.extend(scope.live_entry_ids(parent))
    record.scope_part_of_speech_ids.extend(p.id for p in scope.live_parts_of_speech(parent))
    record.scope_inflection_class_ids.extend(c.id for c in scope.live_inflection_classes(parent))
    record.scope_tag_ids.extend(t.id for t in scope.live_tags(parent))
    if isinstance(change, SoundChange):
        rule = change.rule
        record.target.extend(_change_side_to_record(part, strings) for part in rule.target)
        record.replacement.extend(strings.index(sound) for sound in rule.replacement)
        record.before.CopyFrom(_change_side_to_record(rule.context.before, strings))
        record.after.CopyFrom(_change_side_to_record(rule.context.after, strings))
        # Syllable positions and Suprasegmentals are only written when there are some, so plain Changes stay as small as before.
        if not rule.conditions.is_empty:
            record.target_conditions.CopyFrom(_conditions_to_record(rule.conditions, strings))
        if not rule.before_conditions.is_empty:
            record.before.conditions.CopyFrom(_conditions_to_record(rule.before_conditions, strings))
        if not rule.after_conditions.is_empty:
            record.after.conditions.CopyFrom(_conditions_to_record(rule.after_conditions, strings))
        if not rule.edit.is_empty:
            edit = rule.edit
            record.suprasegmentals.CopyFrom(pb.SuprasegmentalEdit(stress=_requirement(edit.stressed), length=_requirement(edit.long),
                                                                  tone=strings.index(edit.tone), toneless=edit.toneless))
    return record

def _requirement(value: bool | None) -> "pb.Requirement":
    return pb.REQUIREMENT_ANY if value is None else pb.REQUIREMENT_YES if value else pb.REQUIREMENT_NO

def _requirement_from(value: int) -> bool | None:
    # A value from a newer version that we don't know about means either.
    return True if value == pb.REQUIREMENT_YES else False if value == pb.REQUIREMENT_NO else None

def _conditions_to_record(conditions: SyllableConditions, strings: StringTable) -> pb.SyllableConditions:
    return pb.SyllableConditions(part=0 if conditions.part is None else list(SyllablePart).index(conditions.part) + 1,
                                 stress=_requirement(conditions.stressed), length=_requirement(conditions.long),
                                 tone=strings.index(conditions.tone), tone_test=int(conditions.tone_test))  # pyright: ignore[reportArgumentType]  ToneTest has the proto enum's values.

def _conditions_from_record(record: pb.SyllableConditions, strings: StringTable, owner: str) -> SyllableConditions:
    # A position or tone test from a newer version that we don't know about means anywhere, or any tone.
    part = list(SyllablePart)[record.part - 1] if 1 <= record.part <= len(SyllablePart) else None
    tone_test = ToneTest(record.tone_test) if record.tone_test in ToneTest._value2member_map_ else ToneTest.ANY
    tone = strings[record.tone] if tone_test in (ToneTest.IS, ToneTest.IS_NOT) else ""
    if tone_test in (ToneTest.IS, ToneTest.IS_NOT) and not tone.strip():
        raise CorruptFileError(f"{owner} looks for a tone that's blank")
    return SyllableConditions(part, _requirement_from(record.stress), _requirement_from(record.length), tone, tone_test)

def _change_side_to_record(side: ContextSide, strings: StringTable) -> pb.ContextSide:
    # Sound Changes can use free Sounds as well as everything an Allophone Rule can.
    if isinstance(side, Sound):
        return pb.ContextSide(kind=pb.CONTEXT_SOUND, symbol=strings.index(side.symbol))
    return _side_to_record(side)

def _load_changes(project: "Project", contents: FileContents):
    # Put back each link's Language Changes in order, once the parents' Phoneme Classes are loaded.
    strings = contents.strings
    for record in sorted(contents.records(ChunkType.LANGUAGE_CHANGES), key=lambda record: (record.descent_id, record.position)):
        descent = project._descents.get(record.descent_id)
        if descent is None:
            raise CorruptFileError(f"Language Change {record.id} is on a Descent link that isn't in the file")
        # NOTE: a kind from a newer version that we don't know about is dropped, like an unknown Etymon kind.
        if record.kind not in ChangeKind._value2member_map_:
            continue
        scope = _load_scope(record, project._descents.parent_of(descent), project)
        classes = {c.id: c for c in project._descents.parent_of(descent).classes}
        owner = f"Sound Change {record.id}"
        target = tuple(_load_change_side(side, strings, classes, owner, target=True) for side in record.target)
        replacement = tuple(strings[sound] for sound in record.replacement)
        # An empty replacement keeps the target when it gives a Suprasegmental, so that's only wrong with nothing to keep.
        if not all(replacement) or not (target or replacement):
            raise CorruptFileError(f"{owner} has a sound that's blank, or doesn't change anything")
        context = Context(_load_change_side(record.before, strings, classes, owner), _load_change_side(record.after, strings, classes, owner))
        conditions = _conditions_from_record(record.target_conditions, strings, owner)
        before = _conditions_from_record(record.before.conditions, strings, owner)
        after = _conditions_from_record(record.after.conditions, strings, owner)
        edit_record = record.suprasegmentals
        edit = SuprasegmentalEdit(_requirement_from(edit_record.stress), _requirement_from(edit_record.length), strings[edit_record.tone], edit_record.toneless)
        if edit.tone and edit.toneless:
            raise CorruptFileError(f"{owner} both gives a tone and takes it away")
        if not target and not conditions.is_empty:
            raise CorruptFileError(f"{owner} adds a sound, but has a syllable position or Suprasegmental for the sounds that change")
        if any(not c.is_empty and (side is None or side is WORD_BOUNDARY) for c, side in ((before, context.before), (after, context.after))):
            raise CorruptFileError(f"{owner} has a syllable position or Suprasegmental on a context side that isn't a sound or Class")
        rule = SoundRule(target, replacement, context, conditions, before, after, edit,  # pyright: ignore[reportArgumentType]  The target sides are checked to be Sounds or Classes.
                         project._descents.parent_of(descent).phonotactics)
        change = SoundChange(record.id, rule, strings[record.name], strings[record.description], not record.disabled, scope)
        project._descents._restore_change(descent, change)

def _load_scope(record: pb.LanguageChange, parent: "Language", project: "Project") -> Scope:
    # A Change's Scope. What it points at has to be in the parent, or the Project for Tags, since only those are saved.
    owner = f"Language Change {record.id}"
    grammar = parent.grammar
    parts_of_speech = [grammar.get_part_of_speech(id) for id in record.scope_part_of_speech_ids]
    inflection_classes = [grammar.get_inflection_class(id) for id in record.scope_inflection_class_ids]
    tags = [project.tags.get(id) for id in record.scope_tag_ids]
    if None in parts_of_speech or None in inflection_classes:
        raise CorruptFileError(f"{owner} filters by a Part of Speech or Inflection Class that isn't in its parent Language")
    if None in tags:
        raise CorruptFileError(f"{owner} filters by a Tag that isn't in the file")
    filters = (parts_of_speech, inflection_classes, tags)
    if record.scope == pb.SCOPE_KIND_SPORADIC:
        if any(parent.lexicon.get(id) is None for id in record.scope_entry_ids):
            raise CorruptFileError(f"{owner} picks an Entry that isn't in its parent Language")
        return Scope.sporadic(record.scope_entry_ids, *filters)  # pyright: ignore[reportArgumentType]  None was ruled out above.
    if record.scope_entry_ids and record.scope in ScopeKind._value2member_map_:
        raise CorruptFileError(f"{owner} is Regular but picks Entries")
    # A Scope from a newer version falls back to Regular, keeping its filters.
    if not any(filters):
        return REGULAR
    return Scope.regular(*filters)  # pyright: ignore[reportArgumentType]  None was ruled out above.

def _load_change_side(record: pb.ContextSide, strings: StringTable, classes: dict[int, PhonemeClass], owner: str, target: bool=False) -> ContextSide:
    # A target sound has to be a Sound or a Class. A context side can also be the word edge or nothing.
    if record.kind == pb.CONTEXT_SOUND:
        if not strings[record.symbol]:
            raise CorruptFileError(f"{owner} has a blank sound")
        return Sound(strings[record.symbol])
    if record.kind == pb.CONTEXT_PHONEME_CLASS:
        if record.id not in classes:
            raise CorruptFileError(f"{owner} has a Class that isn't in its parent Language")
        return classes[record.id]
    if target:
        raise CorruptFileError(f"{owner} looks for something that isn't a sound or a Phoneme Class")
    if record.kind == pb.CONTEXT_WORD_BOUNDARY:
        return WORD_BOUNDARY
    if record.kind == pb.CONTEXT_PHONEME:
        raise CorruptFileError(f"{owner} has a context Phoneme, which only Allophone Rules use")
    # Anything else, including a kind from a newer version, means nothing in particular.
    return None

def _load_scripts(project: "Project", contents: FileContents):
    # Put back the Scripts, then each Grapheme into its Script in its saved order.
    # Files from before Scripts have neither chunk, so they load with none.
    strings = contents.strings
    scripts = {}
    for record in contents.records(ChunkType.SCRIPTS):
        name = strings[record.name].strip()
        if not name or project.scripts.find(name) is not None:
            raise CorruptFileError(f"Script {record.id} doesn't have a name of its own")
        # A direction from a newer version that we don't know about falls back to left to right.
        direction = WritingDirection(record.direction) if record.direction in WritingDirection._value2member_map_ else WritingDirection.LEFT_TO_RIGHT
        script = Script(record.id, name, project._new_id, direction, strings[record.font])
        script.guide_lines = _load_guide_lines(record)
        _load_export_font(script, record, strings)
        project.scripts._restore(script)
        scripts[record.id] = script
    # The records come in ID order, so sorting by position keeps ID order for ties.
    records = sorted(contents.records(ChunkType.GRAPHEMES), key=lambda record: record.position)
    for record in records:
        script = scripts.get(record.script_id)
        if script is None:
            raise CorruptFileError(f"Grapheme {record.id} belongs to a Script that isn't in the file")
        code_point = None
        if record.HasField("code_point"):
            try:
                code_point = check_code_point(record.code_point)
            except ValueError as e:
                raise CorruptFileError(f"Grapheme {record.id} has a code point that isn't valid") from e
            if script.grapheme_for(code_point) is not None:
                raise CorruptFileError(f"Grapheme {record.id} has the same code point as another Grapheme in its Script")
        name = strings[record.name].strip()
        if not name:
            raise CorruptFileError(f"Grapheme {record.id} doesn't have a name")
        script._restore(Grapheme(record.id, script.id, name, code_point))
    # Components point at other Graphemes, which may come later, so they're put back once every Grapheme is in.
    for record in records:
        script = scripts[record.script_id]
        grapheme = script.get_grapheme(record.id)
        assert grapheme is not None
        for component in record.components:
            if script.get_grapheme(component.grapheme_id) is None:
                raise CorruptFileError(f"Grapheme {record.id} has a Component that isn't in its Script")
            # A role or placement from a newer version that we don't know about falls back to the default.
            role = ComponentRole(component.role) if component.role in ComponentRole._value2member_map_ else ComponentRole.SHAPE
            placement = (ComponentPlacement(component.placement) if component.placement in ComponentPlacement._value2member_map_
                         else ComponentPlacement.LEFT)
            # Scales left out are the normal size.
            scale = (component.x_scale if component.HasField("x_scale") else FULL_SCALE,
                     component.y_scale if component.HasField("y_scale") else FULL_SCALE)
            try:
                grapheme._components.append(Component(component.grapheme_id, role, placement, (component.x_offset, component.y_offset), scale))
            except ValueError as e:
                raise CorruptFileError(f"Grapheme {record.id} has a Component moved or scaled too far") from e
    for script in scripts.values():
        for grapheme in script:
            if script.contains(grapheme, grapheme):
                raise CorruptFileError(f"Grapheme {grapheme.id} is built from itself")
    _load_keyboard_layouts(scripts, contents)
    # Then carry on handing out automatic code points after the last one, which gives the Graphemes
    # from older files that don't have a code point theirs.
    last = contents.get(ChunkType.PROJECT).last_private_use_code_point or None
    if last is not None and not is_private_use(last):
        raise CorruptFileError("The last automatic code point isn't in a Private Use Area")
    try:
        project.scripts._restore_private_use(last)
    except ValueError as e:
        raise CorruptFileError("There aren't enough Private Use Area code points for the Graphemes without one") from e
    _load_glyphs(project, contents)

def _load_glyphs(project: "Project", contents: FileContents):
    # Put each Glyph back on its Grapheme. Files from before Glyphs don't have the chunk, so they load with none.
    for record in contents.records(ChunkType.GLYPHS):
        grapheme = project.scripts.grapheme(record.grapheme_id)
        if grapheme is None:
            raise CorruptFileError(f"Glyph {record.id} belongs to a Grapheme that isn't in the file")
        if grapheme._glyph is not None:
            raise CorruptFileError(f"Glyph {record.id} belongs to a Grapheme that already has one")
        outline: Outline | None = None
        if record.composed:
            # A composed Glyph is built from the Components, so it can't have contours of its own.
            if record.contours:
                raise CorruptFileError(f"Glyph {record.id} is composed but has contours of its own")
        else:
            try:
                outline = outline_from_deltas((contour.kinds, contour.deltas) for contour in record.contours)
            except ValueError as e:
                raise CorruptFileError(f"Glyph {record.id} has an outline that isn't valid") from e
        advance_width = DEFAULT_ADVANCE_WIDTH
        if record.HasField("advance_width"):
            try:
                advance_width = check_advance_width(record.advance_width)
            except ValueError as e:
                raise CorruptFileError(f"Glyph {record.id} has a width that isn't valid") from e
        project.glyphs._restore(record.id, grapheme, outline, advance_width)
    _load_freehand_drawings(project, contents)

def _save_component(component: Component) -> pb.Component:  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
    # Defaults are left out, so a Component that was never moved or scaled saves the same bytes as before.
    x_scale, y_scale = component.scale
    return pb.Component(grapheme_id=component.grapheme_id, role=int(component.role), placement=int(component.placement),  # pyright: ignore[reportArgumentType]  The enums have the proto enums' values.
                        x_offset=component.offset[0], y_offset=component.offset[1],
                        x_scale=None if x_scale == FULL_SCALE else x_scale, y_scale=None if y_scale == FULL_SCALE else y_scale)

def _load_guide_lines(record) -> GuideLines:
    # Each guide height that's left out keeps its default, so Scripts from before guide lines get the defaults.
    heights = {name: getattr(record, name) for name in ("x_height", "cap_height", "ascender", "descender") if record.HasField(name)}
    try:
        return DEFAULT_GUIDE_LINES.changed(**heights)
    except ValueError as e:
        raise CorruptFileError(f"Script {record.id} has guide lines that aren't valid") from e

def _load_export_font(script: Script, record, strings: StringTable):
    # The exported font's name and version. Left out, they're the defaults: named after the Script, version 1.000.
    try:
        script.export_font_name = strings[record.export_font_name]
        if record.HasField("export_font_version_major") or record.HasField("export_font_version_minor"):
            script.export_font_version = FontVersion(record.export_font_version_major if record.HasField("export_font_version_major") else 1,
                                                     record.export_font_version_minor)
    except ValueError as e:
        raise CorruptFileError(f"Script {record.id} has an exported font name or version that isn't valid") from e

def _load_freehand_drawings(project: "Project", contents: FileContents):
    # Put back each Freehand Glyph's drawing. The chunk is ancillary, so a drawing that doesn't fit its Glyph is dropped
    # instead of refusing the file: the Glyph keeps its outline, it just can't be refitted.
    # A composed Glyph isn't drawn, so it can't have a drawing.
    glyphs = {glyph.id: glyph for glyph in project.glyphs._stored() if not glyph.is_composed}
    for record in contents.records(ChunkType.FREEHAND_DRAWINGS):
        glyph = glyphs.get(record.id)
        if glyph is None:
            continue
        try:
            drawing = drawing_from_deltas((shape.deltas for shape in record.shapes), record.smoothness,
                                          ((stroke.deltas, stroke.width) for stroke in record.strokes))
            fitted_count = len(drawing.shapes) + record.stroke_contours
            check_fitted_count(drawing, fitted_count)
        except ValueError:
            continue
        if len(glyph.outline.contours) >= fitted_count:
            project.glyphs._restore_drawing(glyph, drawing, fitted_count)

def _load_keyboard_layouts(scripts: dict[int, Script], contents: FileContents):
    # Put back each Script's Keyboard Layout, once its Graphemes are loaded. Files from before them have none.
    strings = contents.strings
    for record in contents.records(ChunkType.KEYBOARD_LAYOUTS):
        script = scripts.get(record.id)
        if script is None:
            raise CorruptFileError(f"Keyboard Layout {record.id} belongs to a Script that isn't in the file")
        layout = script.keyboard_layout
        layout.name = strings[record.name]
        seen = set()
        for mapping in record.keys:
            key, layer, grapheme = _load_key_spot(record.id, script, strings, mapping)
            if (key, layer) in seen:
                raise CorruptFileError(f"Keyboard Layout {record.id} maps {key.name} on the {layer} layer twice")
            seen.add((key, layer))
            # Only a dead key can be saved without a Grapheme, and only a dead key has results.
            if grapheme is None and not mapping.dead:
                raise CorruptFileError(f"Keyboard Layout {record.id} saves {key.name} on the {layer} layer with nothing on it")
            if mapping.dead_key_results and not mapping.dead:
                raise CorruptFileError(f"Keyboard Layout {record.id} has results for {key.name} on the {layer} layer, which isn't a dead key")
            if grapheme is not None:
                layout.map(key, layer, grapheme)
            if not mapping.dead:
                continue
            try:
                layout.set_dead(key, layer)
            except ValueError as e:
                raise CorruptFileError(f"Keyboard Layout {record.id} has a dead key that types nothing") from e
            followers = set()
            for result in mapping.dead_key_results:
                follower, follower_layer, result_grapheme = _load_key_spot(record.id, script, strings, result)
                if result_grapheme is None:
                    raise CorruptFileError(f"Keyboard Layout {record.id} has a dead key result with no Grapheme")
                if (follower, follower_layer) in followers:
                    raise CorruptFileError(f"Keyboard Layout {record.id} has two results for {follower.name} on the {follower_layer} layer "
                                           f"after the same dead key")
                followers.add((follower, follower_layer))
                layout.set_dead_result(key, layer, follower, follower_layer, result_grapheme)

def _load_key_spot(layout_id: int, script: Script, strings: StringTable,
                   mapping: "pb.KeyMapping | pb.DeadKeyResult") -> tuple[Key, Layer, Grapheme | None]:
    # A saved key, layer, and Grapheme, which is None if it's left out.
    try:
        key, layer = keyboard_key(strings[mapping.key]), Layer(mapping.layer)
    except (KeyError, ValueError) as e:
        raise CorruptFileError(f"Keyboard Layout {layout_id} has a key or layer that isn't valid") from e
    grapheme = script.get_grapheme(mapping.grapheme_id) if mapping.grapheme_id else None
    if mapping.grapheme_id and grapheme is None:
        raise CorruptFileError(f"Keyboard Layout {layout_id} types a Grapheme that isn't in its Script")
    return key, layer, grapheme

def _save_key_mappings(layout: KeyboardLayout, strings: StringTable) -> list[pb.KeyMapping]:
    # One KeyMapping for each key that's mapped or dead, in key then layer order. A dead key that isn't mapped has no Grapheme.
    dead_keys = {(d.key, d.layer): d for d in layout.dead_keys()}
    spots = {(m.key, m.layer): m.grapheme.id for m in layout.mappings()}
    for spot in dead_keys:
        spots.setdefault(spot, 0)
    order = {k: n for n, k in enumerate(KEYS)}
    records = []
    for (key, layer), grapheme_id in sorted(spots.items(), key=lambda item: (order[item[0][0]], item[0][1])):
        dead = dead_keys.get((key, layer))
        records.append(pb.KeyMapping(
            key=strings.index(key.name), layer=int(layer), grapheme_id=grapheme_id, dead=dead is not None,  # pyright: ignore[reportArgumentType]  Layer has the proto enum's values.
            dead_key_results=[pb.DeadKeyResult(key=strings.index(r.key.name), layer=int(r.layer), grapheme_id=r.grapheme.id)  # pyright: ignore[reportArgumentType]  Same here.
                              for r in (dead.results if dead is not None else ())]))
    return records

def _load_orthographies(project: "Project", contents: FileContents, languages: dict[int, Language]):
    # Put back each Language's Orthographies once the Scripts are loaded, then each Spelling Rule into its Orthography.
    # Files from before Orthographies have neither chunk, so their Languages load with none.
    strings = contents.strings
    orthographies = {}
    orthography_languages: dict[int, Language] = {}
    for record in sorted(contents.records(ChunkType.ORTHOGRAPHIES), key=lambda record: record.position):
        language = languages.get(record.language_id)
        if language is None:
            raise CorruptFileError(f"Orthography {record.id} belongs to a Language that isn't in the file")
        script = project.scripts.get(record.script_id)
        if script is None:
            raise CorruptFileError(f"Orthography {record.id} writes with a Script that isn't in the file")
        name = strings[record.name].strip()
        if not name or language.orthographies.find(name) is not None:
            raise CorruptFileError(f"Orthography {record.id} doesn't have a name of its own")
        # A Writing System Type from a newer version that we don't know about falls back to an alphabet.
        kind = (WritingSystemType(record.writing_system_type) if record.writing_system_type in WritingSystemType._value2member_map_
                else WritingSystemType.ALPHABET)
        orthography = Orthography(record.id, name, script, project._new_id, kind)
        _load_conventions(project, orthography.conventions, record, strings)
        language.orthographies._restore(orthography)
        orthographies[record.id] = orthography
        orthography_languages[record.id] = language
    for record in contents.records(ChunkType.LANGUAGES):
        if record.primary_orthography_id:
            orthography = orthographies.get(record.primary_orthography_id)
            if orthography is None or orthography not in languages[record.id].orthographies:
                raise CorruptFileError(f"Language {record.id}'s primary Orthography isn't one of its own")
            languages[record.id].orthographies.primary = orthography
    for record in sorted(contents.records(ChunkType.SPELLING_RULES), key=lambda record: record.position):
        orthography = orthographies.get(record.orthography_id)
        if orthography is None:
            raise CorruptFileError(f"Spelling Rule {record.id} belongs to an Orthography that isn't in the file")
        phonemes = tuple(strings[symbol].strip() for symbol in record.phonemes)
        if not phonemes or not all(phonemes):
            raise CorruptFileError(f"Spelling Rule {record.id} doesn't spell any Phonemes")
        # A Grapheme from another Script can't be right. One that's in no Script was removed, so the rule is just broken.
        for grapheme_id in record.grapheme_ids:
            grapheme = project.scripts.grapheme(grapheme_id)
            if grapheme is not None and grapheme.script_id != orthography.script.id:
                raise CorruptFileError(f"Spelling Rule {record.id} writes a Grapheme from another Script")
        # Files from before contexts leave them out, which reads as anywhere.
        language = orthography_languages[orthography.id]
        owner = f"Spelling Rule {record.id}"
        phoneme_ids = {p.id: p for p in language.inventory}
        class_ids = {c.id: c for c in language.classes}
        context = Context(_side_from_record(record.context_before, phoneme_ids, class_ids, owner),
                          _side_from_record(record.context_after, phoneme_ids, class_ids, owner))
        # An unknown unit can't fall back like a Writing System Type can, since it changes how the rule spells.
        if record.unit not in set(SpellingUnit):
            raise CorruptFileError(f"Spelling Rule {record.id} has a unit this version doesn't know")
        orthography._restore_rule(SpellingRule(record.id, phonemes, tuple(record.grapheme_ids), context, SpellingUnit(record.unit)))
    _load_entry_spelling_rules(project, contents, orthographies)
    _load_composition_rules(contents, orthographies)

def _load_composition_rules(contents: FileContents, orthographies: dict[int, Orthography]):
    # Put back each Orthography's Composition Rules. Files from before them don't have the chunk, so nothing is composed.
    for record in sorted(contents.records(ChunkType.COMPOSITION_RULES), key=lambda record: record.position):
        orthography = orthographies.get(record.orthography_id)
        if orthography is None:
            raise CorruptFileError(f"Composition Rule {record.id} belongs to an Orthography that isn't in the file")
        # An unknown placement can't fall back like a Component's can, since it changes which blocks are found.
        if not all(placement in set(ComponentPlacement) for placement in record.placements):
            raise CorruptFileError(f"Composition Rule {record.id} has a placement this version doesn't know")
        try:
            layout = orthography._check_layout(record.placements)
        except ValueError as e:
            raise CorruptFileError(f"Composition Rule {record.id} isn't a layout of its own: {e}") from e
        orthography._restore_composition_rule(CompositionRule(record.id, layout))

def _load_entry_spelling_rules(project: "Project", contents: FileContents, orthographies: dict[int, Orthography]):
    # Put back each Orthography's Entry-level Spelling Rules, once its Language's Entries are loaded.
    # Files from before them don't have the chunk, so their Orthographies load with none.
    languages = {orthography.id: language for language in project.languages for orthography in language.orthographies}
    for record in sorted(contents.records(ChunkType.ENTRY_SPELLING_RULES), key=lambda record: record.position):
        orthography = orthographies.get(record.orthography_id)
        if orthography is None:
            raise CorruptFileError(f"Entry-level Spelling Rule {record.id} belongs to an Orthography that isn't in the file")
        if languages[orthography.id].lexicon.get(record.entry_id) is None:
            raise CorruptFileError(f"Entry-level Spelling Rule {record.id} spells an Entry that isn't in its Language")
        if orthography.entry_rule_for(record.entry_id) is not None:
            raise CorruptFileError(f"Entry-level Spelling Rule {record.id} spells an Entry that already has one")
        if not record.grapheme_ids:
            raise CorruptFileError(f"Entry-level Spelling Rule {record.id} doesn't write any Graphemes")
        # Like the sound-level rules, a Grapheme from another Script is corrupt, and one in no Script was removed.
        for grapheme_id in record.grapheme_ids:
            grapheme = project.scripts.grapheme(grapheme_id)
            if grapheme is not None and grapheme.script_id != orthography.script.id:
                raise CorruptFileError(f"Entry-level Spelling Rule {record.id} writes a Grapheme from another Script")
        orthography._restore_entry_rule(EntrySpellingRule(record.id, record.entry_id, tuple(record.grapheme_ids)))

def _conventions_fields(conventions: Conventions, strings: StringTable) -> dict:
    # The Orthography record's fields for its conventions. Broken Grapheme IDs are saved too, like broken rules.
    return dict(capitalization=int(conventions.capitalization), word_break=int(conventions.word_break),
                separator_id=conventions.separator_id or 0,
                punctuation=[pb.PunctuationMark(mark=strings.index(mark), grapheme_ids=ids) for mark, ids in conventions.punctuation.items()])

def _load_conventions(project: "Project", conventions: Conventions, record: pb.Orthography, strings: StringTable):
    # Files from before conventions don't have the fields, so they load as no capitals, marks as typed, and spaces.
    # A value from a newer version that we don't know about falls back the same way.
    capitalization = (Capitalization(record.capitalization) if record.capitalization in Capitalization._value2member_map_
                      else Capitalization.NONE)
    word_break = WordBreak(record.word_break) if record.word_break in WordBreak._value2member_map_ else WordBreak.SPACE
    script_id = conventions.script.id

    def check(grapheme_id: int, what: str):
        # A Grapheme from another Script can't be right. One that's in no Script was removed, so it's just broken.
        grapheme = project.scripts.grapheme(grapheme_id)
        if grapheme is not None and grapheme.script_id != script_id:
            raise CorruptFileError(f"Orthography {record.id}'s {what} is a Grapheme from another Script")

    separator_id = None
    if word_break is WordBreak.SEPARATOR:
        if not record.separator_id:
            raise CorruptFileError(f"Orthography {record.id} splits words with a separator, but doesn't say which")
        check(record.separator_id, "separator")
        separator_id = record.separator_id
    punctuation = {}
    for mark_record in record.punctuation:
        mark = strings[mark_record.mark].strip()
        if not mark or any(c.isspace() for c in mark) or mark in punctuation:
            raise CorruptFileError(f"Orthography {record.id} has a punctuation mark that's blank or there twice")
        for grapheme_id in mark_record.grapheme_ids:
            check(grapheme_id, f"punctuation for {mark!r}")
        punctuation[mark] = tuple(mark_record.grapheme_ids)
    conventions._restore(capitalization, word_break, separator_id, punctuation)

def _token_to_record(token: Token, strings: StringTable) -> pb.SentenceToken:
    if isinstance(token, WordToken):
        return pb.SentenceToken(word=pb.WordToken(entry_id=token.entry_id, value_ids=token.value_ids))
    if isinstance(token, PunctuationToken):
        return pb.SentenceToken(punctuation=strings.index(token.text))
    return pb.SentenceToken(unknown_word=strings.index(token.text))

def _load_texts(contents: FileContents, languages: dict[int, Language]):
    # Put back each Language's Texts once the Entries and Values are loaded, then each Sentence into its Text.
    # Files from before Texts have neither chunk, so their Languages load with none.
    strings = contents.strings
    texts: dict[int, tuple[Text, Language]] = {}
    for record in sorted(contents.records(ChunkType.TEXTS), key=lambda record: record.position):
        language = languages.get(record.language_id)
        if language is None:
            raise CorruptFileError(f"Text {record.id} belongs to a Language that isn't in the file")
        name = strings[record.name].strip()
        if not name or language.texts.find(name) is not None:
            raise CorruptFileError(f"Text {record.id} doesn't have a name of its own")
        text = language.texts._make(record.id, name)
        language.texts._restore(text)
        texts[record.id] = (text, language)
    for record in sorted(contents.records(ChunkType.SENTENCES), key=lambda record: record.position):
        if record.text_id not in texts:
            raise CorruptFileError(f"Sentence {record.id} belongs to a Text that isn't in the file")
        text, language = texts[record.text_id]
        tokens: list[Token] = []
        for token in record.tokens:
            kind = token.WhichOneof("kind")
            if kind == "word":
                # Removing an Entry turns its words into unknown words, so a missing one means the file is broken.
                # Values aren't checked: one that was removed just leaves the word not fitting its Paradigm, which is flagged.
                if language.lexicon.get(token.word.entry_id) is None:
                    raise CorruptFileError(f"Sentence {record.id} uses an Entry that isn't in its Language")
                tokens.append(WordToken(token.word.entry_id, tuple(token.word.value_ids)))
            elif kind in ("punctuation", "unknown_word"):
                value = strings[getattr(token, kind)].strip()
                if not value or any(c.isspace() for c in value):
                    raise CorruptFileError(f"Sentence {record.id} has a blank token")
                tokens.append(PunctuationToken(value) if kind == "punctuation" else UnknownWordToken(value))
            else:
                raise CorruptFileError(f"Sentence {record.id} has a token of no kind")
        text._restore_sentence(Sentence(record.id, tuple(tokens), strings[record.translation]))

def _load_irregular_forms(project: "Project", contents: FileContents):
    # Put back each Entry's Irregular Forms, once the Entries and Values they point at are loaded.
    strings = contents.strings
    languages = {entry.id: language for language in project._languages for entry in language.lexicon}
    for record in contents.records(ChunkType.IRREGULAR_FORMS):
        language = languages.get(record.entry_id)
        if language is None:
            raise CorruptFileError(f"Irregular Form {record.id} belongs to an Entry that isn't in the file")
        grammar = language.grammar
        if any(grammar.get_value(id) is None for id in record.value_ids):
            raise CorruptFileError(f"Irregular Form {record.id} has a Value that isn't in its Language")
        # NOTE: the Values don't have to make a cell of the Paradigm right now, since orphaned ones are kept on purpose.
        # An origin from a newer version that we don't know about falls back to hand-made, and so does a Suppletion whose Root is gone.
        origin = IrregularOrigin(record.origin) if record.origin in IrregularOrigin._value2member_map_ else IrregularOrigin.HAND_MADE
        root = language.lexicon.get(record.suppletion_root_id) if origin is IrregularOrigin.SUPPLETION else None
        if root is None:
            origin = IrregularOrigin.HAND_MADE
        form = Form(strings[symbol] for symbol in record.form)
        grammar._restore_irregular_form(IrregularForm(record.id, record.entry_id, record.value_ids, form, origin, root.id if root is not None else None))

# Inflection and Derivation rules save their Morpheme action in fields with the same names, so they share these.
def _action_to_record(action: MorphemeAction, record: pb.InflectionRule | pb.DerivationRule):
    record.affix_id = action.affix_id
    record.condition_before.CopyFrom(_side_to_record(action.condition.before))
    record.condition_after.CopyFrom(_side_to_record(action.condition.after))
    record.action = int(action.kind)  # pyright: ignore[reportAttributeAccessIssue]  InflectionAction has the proto enum's values.
    record.change_from = action.change_from.id if action.change_from is not None else 0
    record.change_to = action.change_to.id if action.change_to is not None else 0

def _action_from_record(record: pb.InflectionRule | pb.DerivationRule, grammar: Grammar, owner: str) -> MorphemeAction:
    # The owner is the rule, like "Inflection rule 12", for the error messages.
    # Files from before Root changes leave the action out, which reads as attaching the Affix.
    # NOTE: an action from a newer version can't be guessed at, so the file counts as corrupt.
    if record.action not in InflectionAction._value2member_map_:
        raise CorruptFileError(f"{owner} has an action we don't know about")
    # Files from before conditions leave them out, which reads as no condition.
    phonemes = {p.id: p for p in grammar._inventory}
    classes = {c.id: c for c in grammar._classes}
    condition = Context(_side_from_record(record.condition_before, phonemes, classes, owner),
                        _side_from_record(record.condition_after, phonemes, classes, owner))
    if InflectionAction(record.action) is InflectionAction.ROOT_CHANGE:
        # A Root change needs the Phoneme it changes, and the one it turns into unless it deletes.
        if record.change_from not in phonemes or (record.change_to and record.change_to not in phonemes):
            raise CorruptFileError(f"{owner} changes a Phoneme that isn't in its Language")
        return MorphemeAction.root_change(phonemes[record.change_from], phonemes[record.change_to] if record.change_to else None, condition)
    # The Affix only has to be there. It may have been made a Root since, which the rule just skips.
    if grammar._lexicon.get(record.affix_id) is None:
        raise CorruptFileError(f"{owner} attaches an Entry that isn't in its Language")
    return MorphemeAction.affix(record.affix_id, condition)

# Allophone Rules and Morpheme action conditions save their contexts the same way, one ContextSide record per side.
def _side_to_record(side: ContextSide) -> pb.ContextSide:
    if side is WORD_BOUNDARY:
        return pb.ContextSide(kind=pb.CONTEXT_WORD_BOUNDARY)
    if isinstance(side, PhonemeClass):
        return pb.ContextSide(kind=pb.CONTEXT_PHONEME_CLASS, id=side.id)
    if isinstance(side, Phoneme):
        return pb.ContextSide(kind=pb.CONTEXT_PHONEME, id=side.id)
    return pb.ContextSide()

def _side_from_record(record: pb.ContextSide, phonemes: dict[int, Phoneme], classes: dict[int, PhonemeClass], owner: str) -> ContextSide:
    # The owner is what the context belongs to, like "Allophone Rule 12", for the error message.
    if record.kind == pb.CONTEXT_WORD_BOUNDARY:
        return WORD_BOUNDARY
    if record.kind == pb.CONTEXT_PHONEME:
        if record.id not in phonemes:
            raise CorruptFileError(f"{owner} has a context Phoneme that isn't in its Language")
        return phonemes[record.id]
    if record.kind == pb.CONTEXT_PHONEME_CLASS:
        if record.id not in classes:
            raise CorruptFileError(f"{owner} has a context Class that isn't in its Language")
        return classes[record.id]
    # Anything else, including a kind from a newer version, means nothing in particular.
    return None

def _load_infix_position(record, language: Language, affix_type: AffixType | None) -> InfixPosition | None:
    # Only infixes have a position. Files from before Infix Positions leave it out, and so does an edge from a newer version.
    if affix_type is not AffixType.INFIX or record.infix_edge not in InfixEdge._value2member_map_:
        return None
    if not any(c.id == record.infix_class_id for c in language.classes):
        raise CorruptFileError(f"Entry {record.id} is an infix that goes by a Phoneme Class that isn't in its Language")
    return InfixPosition(InfixEdge(record.infix_edge), record.infix_class_id)

def _load_circumfix_split(record, form: Form, affix_type: AffixType | None) -> int | None:
    # Only circumfixes are split. Files from before circumfix parts leave it out, so their circumfixes load unsplit, for you to split by hand.
    if affix_type is not AffixType.CIRCUMFIX or not record.circumfix_split:
        return None
    if record.circumfix_split >= len(form.phonemes):
        raise CorruptFileError(f"Entry {record.id} is a circumfix split after {record.circumfix_split} of its {len(form.phonemes)} Phonemes")
    return record.circumfix_split

def _load_inflection_class_id(record, grammar: Grammar, part_of_speech_id: int | None) -> int | None:
    # 0 means the Entry uses the default, and so do files from before Entries could pick a Class.
    if not record.inflection_class_id:
        return None
    inflection_class = grammar.get_inflection_class(record.inflection_class_id)
    if inflection_class is None or inflection_class.part_of_speech_id != part_of_speech_id:
        raise CorruptFileError(f"Entry {record.id} has an Inflection Class that isn't for its Part of Speech")
    # The default is kept as None in memory, so the Entry follows it.
    return None if inflection_class.is_default else inflection_class.id

__all__ = ["DEFAULT_GLOSS_LANGUAGE", "ChangeKind", "Descent", "Descents", "Etymon", "EtymonKind", "LanguageChange", "NotationError", "Scope", "ScopeKind", "SoundChange", "Language", "RecalculationReport", "LanguageKind", "Project", "ProjectFileError", "CorruptFileError", "NewerVersionError", "UnknownChunkError", "Tag", "normalize_language_code", "FreehandDrawing", "Glyph", "Glyphs", "Grapheme", "Outline", "Script", "Scripts", "WritingDirection", "Orthography", "Orthographies", "SpellingRule", "SpellingUnit", "EntrySpellingRule", "WritingSystemType", "Text", "Texts", "Sentence", "WORD_BOUNDARY", "AllophoneRule", "Context", "SyllableStructure", "Grammar", "GrammaticalCategory", "PartOfSpeech", "Value"]
