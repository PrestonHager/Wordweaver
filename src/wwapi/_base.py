# wwapi/_base.py

"""The core of WWProject: opening and saving the file, finding records by name or ID, and marking which operations change the project.

The operations themselves are in mixins, one per area (see project.py), which all build on this.
"""

import contextlib
import functools
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Literal, TypeVar

from descent import Descent
from lexicon import Entry, Form, check_form
from sound_change import NotationError
from sound_context import WORD_BOUNDARY, ContextSide, Sound
from wordweaver_project import Language, Project
from writing import Grapheme, Script, code_point_notation, parse_code_point
from wwapi.errors import Ambiguous, Conflict, Invalid, NotFound, WWError
from wwapi.resolve import Ref, as_id, candidates, resolve
from wwapi.shapes import language_shape, out_of_date_names
from wwformat import ProjectFileError

F = TypeVar("F", bound=Callable[..., Any])

# What kind of operation a method is. The MCP server and the CLI read this.
# "read" doesn't change the project, "mutate" does (the MCP server saves after it), and "file" is save and reload themselves.
OperationKind = Literal["read", "mutate", "file"]

def operation(kind: OperationKind = "read") -> Callable[[F], F]:
    """Mark a method as an API operation, so the MCP server makes a `ww_<name>` tool of it and the CLI a command."""
    def mark(method: F) -> F:
        method._ww_operation = kind  # type: ignore[attr-defined]
        return method
    return mark

def mutation(method: F) -> F:
    """Mark a method as an operation that changes the project.

    Its result is a dict, and this adds `out_of_date_languages` to it: the Languages that now need Recalculating (ADR 0001).
    """
    @functools.wraps(method)
    def run(self: "Base", *args, **kwargs):
        result = method(self, *args, **kwargs)
        if not isinstance(result, dict):
            result = {"result": result}
        result["out_of_date_languages"] = out_of_date_names(self._project)
        return result
    run._ww_operation = "mutate"  # type: ignore[attr-defined]
    return run  # type: ignore[return-value]

@contextlib.contextmanager
def model_errors() -> Iterator[None]:
    """Turn the model's own errors into WWErrors, with the model's message: a broken rule or a file that can't be written is Invalid,
    and a missing record (KeyError) is NotFound. Callers then see one kind of error."""
    try:
        yield
    except WWError:
        raise
    except NotationError as error:
        raise Invalid(str(error)) from None
    except KeyError as error:
        raise NotFound(f"{error.args[0] if error.args else error} isn't there") from None
    except ValueError as error:
        raise Invalid(str(error)) from None
    except OSError as error:
        raise Invalid(f"A file couldn't be read or written: {error}") from None

def _stamp(path: str | None) -> tuple[int, int] | None:
    # What the file looks like on disk, so a save can tell whether something else wrote it since.
    if path is None:
        return None
    try:
        stat = os.stat(path)
    except FileNotFoundError:
        return None
    return stat.st_mtime_ns, stat.st_size

def load_project(path: str | Path) -> Project:
    """Load a project file through Wordweaver's own loader.

    :raises NotFound: If there's no file there.
    :raises Invalid: If it isn't a project file, or it's damaged or from a newer Wordweaver.
    """
    try:
        return Project.load(path)
    except FileNotFoundError:
        raise NotFound(f"There's no project file at {path}") from None
    except (ProjectFileError, ValueError, OSError) as error:
        raise Invalid(f"{path} can't be opened as a Wordweaver project: {error}") from None

# Until Graphemes can name the Grapheme they came from (#322), the source goes in the name after this, like "ka ← road".
SOURCE_MARK = " ← "

def split_source(name: str) -> tuple[str, str | None]:
    """A Grapheme's name without its source, and the source, if the name has one, like ("ka", "road") for "ka ← road"."""
    if SOURCE_MARK in name:
        base, source = name.split(SOURCE_MARK, 1)
        return base, source
    return name, None

def _describe(grapheme: Grapheme) -> str:
    code = code_point_notation(grapheme.code_point) if grapheme.code_point is not None else "no code point"
    return f"{grapheme.name} (ID {grapheme.id}, {code})"

def has_gloss(entry: Entry, gloss: str) -> bool:
    """Whether one of an Entry's Definitions has this Gloss, ignoring case."""
    wanted = gloss.strip().casefold()
    return any(g.casefold() == wanted for definition in entry.definitions for g in definition.glosses)

class Base:
    """One open Wordweaver project. Every change goes through Wordweaver's model and stays in memory until `save`."""

    def __init__(self, project: Project, path: str | None):
        self._project = project
        self._path = path
        self._stamp = _stamp(path)

    # The file.

    @property
    def path(self) -> str | None:
        """The file the project saves to, or None for a new project that hasn't been given one."""
        return self._path

    @property
    def project(self) -> Project:
        """The Wordweaver model under the API, for anything the API doesn't cover. Changes made to it are saved like any other."""
        return self._project

    @operation("file")
    def save(self, force: bool = False) -> dict:
        """Write the project to its file.

        :param force: Save even if the file changed on disk since it was opened or last saved, like when the app saved it.
            That throws away whatever the other save wrote.
        :raises Conflict: If the file changed on disk and `force` is off. Reload it to pick up the other changes.
        """
        if self._path is None:
            raise Invalid("This project doesn't have a file yet. Make it with new(name, path) to give it one")
        if not force and _stamp(self._path) != self._stamp:
            raise Conflict(f"{self._path} changed on disk since it was opened or last saved, maybe by the app. "
                           "Reload it to pick up the changes, or save with force to write over them")
        self._project.save(self._path)
        self._stamp = _stamp(self._path)
        return {"saved": self._path}

    @operation("file")
    def reload(self) -> dict:
        """Read the project file again, throwing away every change that wasn't saved. Gives back the new summary."""
        if self._path is None:
            raise Invalid("This project doesn't have a file to reload from")
        self._project = load_project(self._path)
        self._stamp = _stamp(self._path)
        return self.summary()

    @operation()
    def summary(self) -> dict:
        """The project's name, Languages, Descent links, Scripts, and the Languages that are out of date."""
        project = self._project
        descents = project.descents
        return {
            "name": project.name,
            "path": self._path,
            "languages": [language.name for language in project.languages],
            "links": [{"parent": descents.parent_of(descent).name, "daughter": descents.daughter_of(descent).name} for descent in descents],
            "scripts": [script.name for script in project.scripts],
            "out_of_date": out_of_date_names(project),
        }

    # Languages, which every area needs.

    @operation()
    def languages(self) -> list[dict]:
        """Every Language in the project, in order."""
        return [language_shape(self._project, language) for language in self._project.languages]

    @operation()
    def language(self, name: Ref) -> dict:
        """One Language.

        :param name: The Language's name or ID.
        """
        return language_shape(self._project, self._language(name))

    # Finding records. Every operation names records through these, so they all give the same errors.

    def _language(self, ref: Ref) -> Language:
        return resolve("Language", self._project.languages, ref)

    def _script(self, ref: Ref) -> Script:
        return resolve("Script", list(self._project.scripts), ref)

    def _descent(self, parent: Ref, daughter: Ref) -> Descent:
        """The Descent link from one Language to another, named by the two Languages."""
        parent_language, daughter_language = self._language(parent), self._language(daughter)
        descents = self._project.descents
        for descent in descents.links_into(daughter_language):
            if descent.parent_id == parent_language.id:
                return descent
        links = [f"{descents.parent_of(d).name} > {descents.daughter_of(d).name}" for d in descents]
        raise NotFound(f"{daughter_language.name} doesn't descend from {parent_language.name}. The links are: {candidates(links, str)}")

    def _entry(self, language: Language, ref: Ref) -> Entry:
        """An Entry by its ID, or by a Gloss only it has in the Language's Lexicon."""
        describe = lambda e: f"{e.id} /{e.form}/ '{', '.join(e.glosses)}'"
        wanted = as_id(ref)
        if wanted is not None:
            entry = language.lexicon.get(wanted)
            if entry is None:
                raise NotFound(f"{language.name} has no Entry with ID {wanted}")
            return entry
        assert isinstance(ref, str)
        found = [entry for entry in language.lexicon if has_gloss(entry, ref)]
        if len(found) == 1:
            return found[0]
        if not found:
            glosses = sorted({gloss for entry in language.lexicon for definition in entry.definitions for gloss in definition.glosses})
            raise NotFound(f"No Entry in {language.name} has the Gloss {ref!r}. Its Glosses are: {candidates(glosses, str)}")
        raise Ambiguous(f"{len(found)} Entries in {language.name} have the Gloss {ref!r}, so name one by ID: {candidates(found, describe)}")

    def _form(self, language: Language, text: str) -> Form:
        """IPA text as a Form of the Language's Phonemes. Each one has to be in its Phoneme Inventory."""
        symbols = language.inventory.symbols
        form = Form.parse(text, symbols)
        check = check_form(form, symbols)
        if check.invalid:
            raise Invalid(f"/{text}/ has {', '.join(check.invalid)}, which {'isn' if len(check.invalid) == 1 else 'aren'}'t IPA")
        if check.unknown:
            raise Invalid(f"/{text}/ has {', '.join(check.unknown)}, which {language.name}'s Phoneme Inventory doesn't have. "
                          f"Add {'it' if len(check.unknown) == 1 else 'them'} with add_phoneme first. It has: {candidates(symbols, str)}")
        return form

    def _side(self, language: Language, side: str | None) -> ContextSide:
        """One side of a context: "#" for a word boundary, a Phoneme Class by name or label, or else a Phoneme's symbol.
        The model checks the Phoneme is in the Language."""
        if side is None or not side.strip():
            return None
        text = side.strip()
        if text == "#":
            return WORD_BOUNDARY
        for phoneme_class in language.classes:
            if phoneme_class.name == text or (phoneme_class.label and phoneme_class.label == text):
                return phoneme_class
        return Sound(text)

    def _grapheme(self, script: Script, ref: Ref) -> Grapheme:
        """A Grapheme by ID, by name (with or without its source), or by code point, like "U+E000"."""
        graphemes = script.graphemes
        if isinstance(ref, str) and ref.strip().upper().startswith("U+"):
            try:
                grapheme = script.grapheme_for(parse_code_point(ref))
            except ValueError as error:
                raise Invalid(str(error)) from None
            if grapheme is None:
                raise NotFound(f"{script.name} has no Grapheme at {ref.strip().upper()}")
            return grapheme
        wanted = as_id(ref)
        if wanted is not None:
            found = next((g for g in graphemes if g.id == wanted), None)
            if found is None:
                raise NotFound(f"{script.name} has no Grapheme with ID {wanted}. Its Graphemes are: {candidates(graphemes, _describe)}")
            return found
        assert isinstance(ref, str)
        text = ref.strip()
        for match in (lambda g: g.name == text, lambda g: split_source(g.name)[0] == text,
                      lambda g: g.name.casefold() == text.casefold(), lambda g: split_source(g.name)[0].casefold() == text.casefold()):
            found_all = [g for g in graphemes if match(g)]
            if len(found_all) == 1:
                return found_all[0]
            if found_all:
                raise Ambiguous(f"{len(found_all)} Graphemes in {script.name} are named {text!r}, so name one by ID: {candidates(found_all, _describe)}")
        raise NotFound(f"{script.name} has no Grapheme named {text!r}. Its Graphemes are: {candidates(graphemes, _describe)}")
