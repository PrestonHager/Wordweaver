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
from sound_change import NotationError, SoundRule

if TYPE_CHECKING:
    from descent import Descent, Descents

CATALOG_PATH = Path(__file__).parent / "sound_change_catalog.json"
# The kinds of Change an entry can be. An entry without one is a Sound Change.
SOUND = "sound"
LEVELING = "leveling"
CATEGORY = "category"
FUSION = "fusion"
REANALYSIS = "reanalysis"
KINDS = (SOUND, LEVELING, CATEGORY, FUSION, REANALYSIS)
# The kinds whose Changes are filled in by their own dialog, so their entry has template text to show instead of Changes.
FILLED_IN = (FUSION, REANALYSIS)

# The kind of most catalog entries. Others name a Language Change kind, like "fusion".
SOUND = "sound"

@dataclass(frozen=True)
class CatalogEntry:
    """One kind of sound change in the catalog, like Lenition: a sound softens.

    `changes` is the template, one or more Sound Changes in notation that run in order, like p > b / V_V.
    Classes in it are written by the default labels, like V and C, so they're the parent Language's own once it's added.
    `example` is a Form before and after the template, and `note` says anything the template can't do yet.
    `kind` says which kind of Language Change the entry is: SOUND for Sound Changes, LEVELING (whose `changes` is its notation),
    CATEGORY for Category Changes, written like +Value Number: dual (DU) (see category_change.py), or a kind that's FILLED_IN by
    its own dialog, like FUSION or REANALYSIS. Those have no `changes`: their `parameters` is text that shows what to fill in,
    and the Sound Changes dialog opens their dialog when one is picked.
    """
    name: str
    description: str
    changes: tuple[str, ...]
    example: tuple[str, str] | None = None
    note: str = ""
    kind: str = SOUND
    # The template text of a kind that's filled in by a dialog, like FUSION.
    parameters: str = ""

    @property
    def title(self) -> str:
        """The name and plain description together, like "Lenition: a sound softens"."""
        return f"{self.name}: {self.description}"

    @property
    def template(self) -> str:
        """The template Changes on one line, in order, like "e > i, ɛ > e", or what to fill in for a kind that isn't "sound"."""
        return self.parameters if self.kind in FILLED_IN else ", ".join(self.changes)

    def read(self, descents: "Descents", descent: "Descent", index: int | None=None) -> list[SoundRule]:
        """Read the template for a link, with the parent's Phoneme Classes, without adding anything.

        A Category Change's template has no Sound Rules, so it gives none, but its first Change is still checked against the Grammar at `index`.

        :raises NotationError: If a template Change can't be read there, like when the parent has no Class labelled V.
        :raises ValueError: If the link isn't in that Project, or it isn't a Sound Change entry.
        """
        if self.kind == CATEGORY:
            # A Category Change's template has no Sound Rules. Only the first is checked, since later ones can name what it makes.
            descents.read_category_notation(descent, self.changes[0], index)
            return []
        if self.kind != SOUND:
            return []
        return [descents.read_notation(descent, notation) for notation in self.changes]

    def add_to(self, descents: "Descents", descent: "Descent", index: int | None=None) -> list[LanguageChange]:
        """Add the template's Changes to a link, in order, on the end or from `index`: Sound Changes, or the entry's other kind.

        Each one keeps the catalog's technical name and plain description, and is ready to edit like any other Change.
        Either every Change is added or none are.

        :raises NotationError: If a template Change can't be read for that link's parent. Nothing's added then.
        :raises ValueError: If the link isn't in that Project.
        """
        if self.kind in FILLED_IN:
            raise ValueError(f"{self.name} is filled in by its own dialog, so it has no template to add as it is")
        # Leveling (#120) has nothing to fill in but its Scope, which is picked after it's added.
        if self.kind == LEVELING:
            return [descents.add_leveling(descent, self.name, self.description, index)]
        if self.kind != CATEGORY:
            self.read(descents, descent)
        added: list[LanguageChange] = []
        for i, notation in enumerate(self.changes):
            at = None if index is None else index + i
            if self.kind == CATEGORY:
                # Each one is read after the ones before it are added, since a later one can name what an earlier one makes.
                try:
                    added.append(descents.add_category_change(descent, notation, self.name, self.description, at))
                except NotationError:
                    for change in added:
                        descents.remove_change(change)
                    raise
            else:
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

def catalog(kind: str | None=SOUND) -> list[CatalogEntry]:
    """The catalog that comes with the app, read once: the entries of one kind, Sound Changes unless it's given, or every one for None."""
    global _catalog
    if _catalog is None:
        _catalog = read_catalog()
    return [entry for entry in _catalog if kind is None or entry.kind == kind]

def _entry(item: Any, path: str | Path) -> CatalogEntry:
    if not isinstance(item, dict):
        raise ValueError(f"Each entry in {path} has to be an object")
    name = item.get("name")
    description = item.get("description")
    changes = item.get("changes")
    kind = item.get("kind", SOUND)
    if kind not in KINDS:
        raise ValueError(f"An entry in {path} is a kind of Change this version doesn't know: {kind!r}")
    # A Leveling has no template to write, so its notation stands in for it.
    if kind == LEVELING and changes is None:
        changes = [LEVELING_NOTATION]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"An entry in {path} has no name")
    if not isinstance(description, str) or not description.strip():
        raise ValueError(f"{name} in {path} has no plain description")
    if not isinstance(kind, str) or not kind.strip():
        raise ValueError(f"{name} in {path} has a kind that isn't text")
    parameters = item.get("template", "")
    if kind in FILLED_IN:
        # A kind that's filled in by its own dialog has template text that shows what to fill in, instead of Changes.
        if not isinstance(parameters, str) or not parameters.strip():
            raise ValueError(f"{name} in {path} needs a template")
        changes = []
    elif not isinstance(changes, list) or not changes or not all(isinstance(c, str) and c.strip() for c in changes):
        raise ValueError(f"{name} in {path} needs a list of template Changes")
    example = item.get("example")
    if example is not None and not (_is_pair(example)):
        raise ValueError(f"{name} in {path} has an example that isn't a Form before and after")
    note = item.get("note", "")
    if not isinstance(note, str):
        raise ValueError(f"{name} in {path} has a note that isn't text")
    return CatalogEntry(name.strip(), description.strip(), tuple(c.strip() for c in changes),
                        (example[0], example[1]) if example is not None else None, note.strip(), kind, parameters.strip())

def _is_pair(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str) and len(value) == 2 and all(isinstance(v, str) for v in value)

__all__ = ["CATALOG_PATH", "CATEGORY", "FILLED_IN", "FUSION", "KINDS", "LEVELING", "REANALYSIS", "SOUND", "CatalogEntry", "catalog", "read_catalog"]
