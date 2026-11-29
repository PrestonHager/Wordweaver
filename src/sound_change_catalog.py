# sound_change_catalog.py
#
# The Change catalog: common kinds of historical sound change, each with its technical name, a plain description,
# and template Changes you pick and then adjust. The catalog itself is data, in sound_change_catalog.json,
# so adding a kind of change means adding an entry there, not code.
# It also has the six named kinds of Semantic Change (semantic_change.py), whose template is a new Definition in your own words.

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from language_change import ChangeKind
from polysemy import MERGER_NAME, SPLIT_NAME
from semantic_change import SemanticKind
from sound_change import SoundChange, SoundRule

if TYPE_CHECKING:
    from descent import Descent, Descents

CATALOG_PATH = Path(__file__).parent / "sound_change_catalog.json"
# The Semantic Changes that aren't one of the named kinds, by their name in the catalog.
POLYSEMY_KINDS = {SPLIT_NAME.casefold(): ChangeKind.SEMANTIC_SPLIT, MERGER_NAME.casefold(): ChangeKind.SEMANTIC_MERGER}

@dataclass(frozen=True)
class CatalogEntry:
    """One kind of sound change in the catalog, like Lenition: a sound softens.

    `changes` is the template, one or more Sound Changes in notation that run in order, like p > b / V_V.
    Classes in it are written by the default labels, like V and C, so they're the parent Language's own once it's added.
    `example` is a Form before and after the template, and `note` says anything the template can't do yet.
    A Semantic Change's entry has a `semantic_kind` and no `changes`, since its template is a new Definition you write,
    and its example is a Gloss before and after. A split's or merger's entry (polysemy.py) has its `change_kind` instead, since they aren't
    one of the named kinds, and its example is a word before and after.
    """
    name: str
    description: str
    changes: tuple[str, ...]
    example: tuple[str, str] | None = None
    note: str = ""
    semantic_kind: SemanticKind | None = None
    change_kind: ChangeKind | None = None

    @property
    def kind(self) -> ChangeKind:
        """Which kind of Language Change the entry adds."""
        if self.change_kind is not None:
            return self.change_kind
        return ChangeKind.SEMANTIC if self.semantic_kind is not None else ChangeKind.SOUND

    @property
    def title(self) -> str:
        """The name and plain description together, like "Lenition: a sound softens"."""
        return f"{self.name}: {self.description}"

    @property
    def template(self) -> str:
        """The template Changes on one line, in order, like "e > i, ɛ > e". A Semantic Change's says what you write."""
        if self.semantic_kind is not None:
            return "Definition → the new meaning, in your words"
        if self.change_kind is ChangeKind.SEMANTIC_SPLIT:
            return "Definitions → a new Entry each"
        if self.change_kind is ChangeKind.SEMANTIC_MERGER:
            return "Definitions 1 + 2 → one"
        return ", ".join(self.changes)

    @property
    def example_text(self) -> str:
        """The example in words, like "For example, /lupu/ becomes /lubu/", or blank if there isn't one."""
        if self.example is None:
            return ""
        before, after = self.example
        if self.change_kind is not None:
            return f"For example, {before} becomes {after}"
        if self.semantic_kind is not None:
            return f"For example, '{before}' comes to mean '{after}'"
        return f"For example, /{before}/ becomes /{after}/"

    def read(self, descents: "Descents", descent: "Descent") -> list[SoundRule]:
        """Read the template for a link, with the parent's Phoneme Classes, without adding anything.

        :raises NotationError: If a template Change can't be read there, like when the parent has no Class labelled V.
        :raises ValueError: If the link isn't in that Project.
        """
        return [descents.read_notation(descent, notation) for notation in self.changes]

    def add_to(self, descents: "Descents", descent: "Descent", index: int | None=None) -> list[SoundChange]:
        """Add the template's Sound Changes to a link, in order, on the end or from `index`.

        Each one keeps the catalog's technical name and plain description, and is ready to edit like any other Change.
        Either every Change is added or none are.

        :raises NotationError: If a template Change can't be read for that link's parent. Nothing's added then.
        :raises ValueError: If the link isn't in that Project, or the entry is a Semantic Change's, which needs its new Definition first
            (see Descents.add_semantic_change).
        """
        if self.semantic_kind is not None:
            raise ValueError(f"{self.name} needs its new Definition, so add it with Descents.add_semantic_change")
        if self.change_kind is not None:
            raise ValueError(f"{self.name} needs its Definitions picked, so add it with Descents.add_split or add_merger")
        self.read(descents, descent)
        added = []
        for i, notation in enumerate(self.changes):
            at = None if index is None else index + i
            added.append(descents.add_sound_change(descent, notation, self.name, self.description, at))
        return added

def read_catalog(path: str | Path=CATALOG_PATH) -> list[CatalogEntry]:
    """Read a catalog file like sound_change_catalog.json, keeping its order.

    :raises ValueError: If the file isn't a catalog, an entry is missing its name, description, or Changes,
        or a Semantic Change's entry isn't named for one of the kinds.
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ValueError(f"{path} isn't a Sound Change catalog: it needs a list of entries")
    return [_entry(item, path) for item in entries]

_catalog: list[CatalogEntry] | None = None

def catalog(kind: ChangeKind | None=None) -> list[CatalogEntry]:
    """The catalog that comes with the app, read once. `kind` keeps only the entries for one kind of Change, like ChangeKind.SOUND."""
    global _catalog
    if _catalog is None:
        _catalog = read_catalog()
    return [entry for entry in _catalog if kind is None or entry.kind is kind]

def _entry(item: Any, path: str | Path) -> CatalogEntry:
    if not isinstance(item, dict):
        raise ValueError(f"Each entry in {path} has to be an object")
    name = item.get("name")
    description = item.get("description")
    changes = item.get("changes")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"An entry in {path} has no name")
    if not isinstance(description, str) or not description.strip():
        raise ValueError(f"{name} in {path} has no plain description")
    if item.get("kind", "sound") == "semantic":
        return _semantic_entry(item, name.strip(), description.strip(), path)
    if not isinstance(changes, list) or not changes or not all(isinstance(c, str) and c.strip() for c in changes):
        raise ValueError(f"{name} in {path} needs a list of template Changes")
    example = item.get("example")
    if example is not None and not (_is_pair(example)):
        raise ValueError(f"{name} in {path} has an example that isn't a Form before and after")
    note = item.get("note", "")
    if not isinstance(note, str):
        raise ValueError(f"{name} in {path} has a note that isn't text")
    return CatalogEntry(name.strip(), description.strip(), tuple(c.strip() for c in changes),
                        (example[0], example[1]) if example is not None else None, note.strip())

def _semantic_entry(item: dict, name: str, description: str, path: str | Path) -> CatalogEntry:
    # A Semantic Change's entry is named for its kind, and its example is a Gloss before and after.
    # A split or merger isn't one of the named kinds, but a Change kind of its own (polysemy.py).
    change_kind = POLYSEMY_KINDS.get(name.casefold())
    kind = None
    try:
        if change_kind is None:
            kind = SemanticKind.from_title(name)
    except ValueError:
        raise ValueError(f"{name} in {path} is a Semantic Change, but isn't one of the kinds: "
                         f"{', '.join([*(k.title for k in SemanticKind), SPLIT_NAME, MERGER_NAME])}") from None
    example = item.get("example")
    if example is not None and not _is_pair(example):
        raise ValueError(f"{name} in {path} has an example that isn't a Gloss before and after")
    note = item.get("note", "")
    if not isinstance(note, str):
        raise ValueError(f"{name} in {path} has a note that isn't text")
    return CatalogEntry(name, description, (), (example[0], example[1]) if example is not None else None, note.strip(), kind, change_kind)

def _is_pair(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str) and len(value) == 2 and all(isinstance(v, str) for v in value)

__all__ = ["CATALOG_PATH", "CatalogEntry", "catalog", "read_catalog"]
