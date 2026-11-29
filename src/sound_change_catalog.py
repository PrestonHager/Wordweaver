# sound_change_catalog.py
#
# The Sound Change catalog: common kinds of historical sound change, each with its technical name, a plain description,
# and template Changes you pick and then adjust. The catalog itself is data, in sound_change_catalog.json,
# so adding a kind of change means adding an entry there, not code.

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from language_change import LanguageChange
from leveling import NOTATION as LEVELING_NOTATION
from sound_change import SoundRule

if TYPE_CHECKING:
    from descent import Descent, Descents
    from grammar import InflectionClass

CATALOG_PATH = Path(__file__).parent / "sound_change_catalog.json"

# The kinds of Change an entry can be. An entry without one is a Sound Change.
SOUND = "sound"
LEVELING = "leveling"
# Analogy and Inflection Class Merge (analogy.py, #121) need the parent's Inflection Classes picked before they're added.
ANALOGY = "analogy"
INFLECTION_CLASS_MERGE = "inflection class merge"
CLASS_KINDS = (ANALOGY, INFLECTION_CLASS_MERGE)
KINDS = (SOUND, LEVELING, *CLASS_KINDS)
# What stands in for the template of a kind with nothing to write.
_NOTATIONS = {LEVELING: LEVELING_NOTATION, ANALOGY: "Analogy → model Class", INFLECTION_CLASS_MERGE: "merged Class → surviving Class"}

@dataclass(frozen=True)
class CatalogEntry:
    """One kind of sound change in the catalog, like Lenition: a sound softens.

    `changes` is the template, one or more Sound Changes in notation that run in order, like p > b / V_V.
    Classes in it are written by the default labels, like V and C, so they're the parent Language's own once it's added.
    `example` is a Form before and after the template, and `note` says anything the template can't do yet.
    `kind` is "sound" for Sound Changes, or another kind of Change from the Changes spec, like "leveling", whose `changes` is its notation.
    """
    name: str
    description: str
    changes: tuple[str, ...]
    example: tuple[str, str] | None = None
    note: str = ""
    kind: str = SOUND

    @property
    def title(self) -> str:
        """The name and plain description together, like "Lenition: a sound softens"."""
        return f"{self.name}: {self.description}"

    @property
    def template(self) -> str:
        """The template Changes on one line, in order, like "e > i, ɛ > e"."""
        return ", ".join(self.changes)

    def read(self, descents: "Descents", descent: "Descent") -> list[SoundRule]:
        """Read the template for a link, with the parent's Phoneme Classes, without adding anything.

        :raises NotationError: If a template Change can't be read there, like when the parent has no Class labelled V.
        :raises ValueError: If the link isn't in that Project.
        """
        if self.kind != SOUND:
            return []
        return [descents.read_notation(descent, notation) for notation in self.changes]

    @property
    def needs_classes(self) -> bool:
        """Whether Inflection Classes have to be picked to add it: one model Class for an Analogy, or the merged and surviving ones for a merge."""
        return self.kind in CLASS_KINDS

    def add_to(self, descents: "Descents", descent: "Descent", index: int | None=None, classes: "Sequence[InflectionClass]"=()
               ) -> list[LanguageChange]:
        """Add the template's Sound Changes to a link, in order, on the end or from `index`.

        Each one keeps the catalog's technical name and plain description, and is ready to edit like any other Change.
        Either every Change is added or none are.

        :raises NotationError: If a template Change can't be read for that link's parent. Nothing's added then.
        :raises ValueError: If the link isn't in that Project, or `classes` isn't what the kind needs (see needs_classes),
            or the Classes aren't the parent's or can't merge.
        """
        if self.kind == ANALOGY:
            if len(classes) != 1:
                raise ValueError("An Analogy needs one model Inflection Class")
            return [descents.add_analogy(descent, classes[0], self.name, self.description, index)]
        if self.kind == INFLECTION_CLASS_MERGE:
            if len(classes) != 2:
                raise ValueError("An Inflection Class Merge needs the Class that goes and the one it merges into")
            return [descents.add_class_merge(descent, classes[0], classes[1], self.name, self.description, index)]
        # Leveling (#120) has nothing to fill in but its Scope, which is picked after it's added.
        if self.kind == LEVELING:
            return [descents.add_leveling(descent, self.name, self.description, index)]
        self.read(descents, descent)
        added: list[LanguageChange] = []
        for i, notation in enumerate(self.changes):
            at = None if index is None else index + i
            added.append(descents.add_sound_change(descent, notation, self.name, self.description, at))
        return added

def read_catalog(path: str | Path=CATALOG_PATH) -> list[CatalogEntry]:
    """Read a catalog file like sound_change_catalog.json, keeping its order.

    :raises ValueError: If the file isn't a catalog, or an entry is missing its name, description, or Changes.
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ValueError(f"{path} isn't a Sound Change catalog: it needs a list of entries")
    return [_entry(item, path) for item in entries]

_catalog: list[CatalogEntry] | None = None

def catalog() -> list[CatalogEntry]:
    """The catalog that comes with the app, read once."""
    global _catalog
    if _catalog is None:
        _catalog = read_catalog()
    return list(_catalog)

def _entry(item: Any, path: str | Path) -> CatalogEntry:
    if not isinstance(item, dict):
        raise ValueError(f"Each entry in {path} has to be an object")
    name = item.get("name")
    description = item.get("description")
    changes = item.get("changes")
    kind = item.get("kind", SOUND)
    if kind not in KINDS:
        raise ValueError(f"An entry in {path} is a kind of Change this version doesn't know: {kind!r}")
    # A Leveling, Analogy, or merge has no template to write, so its notation stands in for it.
    if kind in _NOTATIONS and changes is None:
        changes = [_NOTATIONS[kind]]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"An entry in {path} has no name")
    if not isinstance(description, str) or not description.strip():
        raise ValueError(f"{name} in {path} has no plain description")
    if not isinstance(changes, list) or not changes or not all(isinstance(c, str) and c.strip() for c in changes):
        raise ValueError(f"{name} in {path} needs a list of template Changes")
    example = item.get("example")
    if example is not None and not (_is_pair(example)):
        raise ValueError(f"{name} in {path} has an example that isn't a Form before and after")
    note = item.get("note", "")
    if not isinstance(note, str):
        raise ValueError(f"{name} in {path} has a note that isn't text")
    return CatalogEntry(name.strip(), description.strip(), tuple(c.strip() for c in changes),
                        (example[0], example[1]) if example is not None else None, note.strip(), kind)

def _is_pair(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str) and len(value) == 2 and all(isinstance(v, str) for v in value)

__all__ = ["ANALOGY", "CATALOG_PATH", "CLASS_KINDS", "INFLECTION_CLASS_MERGE", "KINDS", "LEVELING", "SOUND", "CatalogEntry", "catalog", "read_catalog"]
