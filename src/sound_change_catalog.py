# sound_change_catalog.py
#
# The Sound Change catalog: common kinds of historical sound change, each with its technical name, a plain description,
# and template Changes you pick and then adjust. The catalog itself is data, in sound_change_catalog.json,
# so adding a kind of change means adding an entry there, not code.
# Other kinds of Language Change go in the same catalog with a "kind", like the Word Order Shift, whose template is two Word Orders.

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from grammar import WordOrder
from language_change import ChangeKind, LanguageChange
from sound_change import SoundChange, SoundRule
from word_order_shift import add_word_order_shift, order_text

if TYPE_CHECKING:
    from descent import Descent, Descents

CATALOG_PATH = Path(__file__).parent / "sound_change_catalog.json"

# The "kind" a catalog entry can have, by its name in the file. An entry with no kind is a Sound Change.
KINDS = {"sound": ChangeKind.SOUND, "word order shift": ChangeKind.WORD_ORDER_SHIFT}

@dataclass(frozen=True)
class CatalogEntry:
    """One kind of sound change in the catalog, like Lenition: a sound softens.

    `changes` is the template, one or more Sound Changes in notation that run in order, like p > b / V_V.
    Classes in it are written by the default labels, like V and C, so they're the parent Language's own once it's added.
    `example` is a Form before and after the template, and `note` says anything the template can't do yet.
    An entry of another `kind` has no `changes`, and its own template instead: a Word Order Shift's is `word_order`, the order from and to.
    """
    name: str
    description: str
    changes: tuple[str, ...]
    example: tuple[str, str] | None = None
    note: str = ""
    kind: ChangeKind = ChangeKind.SOUND
    word_order: tuple[WordOrder, WordOrder] | None = None

    @property
    def title(self) -> str:
        """The name and plain description together, like "Lenition: a sound softens"."""
        return f"{self.name}: {self.description}"

    @property
    def template(self) -> str:
        """The template Changes on one line, in order, like "e > i, ɛ > e", or "SOV > SVO" for a Word Order Shift."""
        if self.word_order is not None:
            return " > ".join(order_text(order) for order in self.word_order)
        return ", ".join(self.changes)

    def read(self, descents: "Descents", descent: "Descent") -> list[SoundRule]:
        """Read the template for a link, with the parent's Phoneme Classes, without adding anything.

        :raises NotationError: If a template Change can't be read there, like when the parent has no Class labelled V.
        :raises ValueError: If the link isn't in that Project.
        """
        return [descents.read_notation(descent, notation) for notation in self.changes]

    def add_to(self, descents: "Descents", descent: "Descent", index: int | None=None) -> list[LanguageChange]:
        """Add the template's Changes to a link, in order, on the end or from `index`.

        Each one keeps the catalog's technical name and plain description, and is ready to edit like any other Change.
        Either every Change is added or none are.

        :raises NotationError: If a template Change can't be read for that link's parent. Nothing's added then.
        :raises ValueError: If the link isn't in that Project.
        """
        if self.word_order is not None:
            old_order, new_order = self.word_order
            return [add_word_order_shift(descents, descent, old_order, new_order, name=self.name, description=self.description, index=index)]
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
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"An entry in {path} has no name")
    if not isinstance(description, str) or not description.strip():
        raise ValueError(f"{name} in {path} has no plain description")
    kind = KINDS.get(item.get("kind", "sound"))
    if kind is None:
        raise ValueError(f"{name} in {path} has a kind that isn't one of {', '.join(KINDS)}")
    if kind is ChangeKind.WORD_ORDER_SHIFT:
        return _word_order_entry(item, name.strip(), description.strip(), path)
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

def _word_order_entry(item: dict[str, Any], name: str, description: str, path: str | Path) -> CatalogEntry:
    orders: Any = item.get("word_order")
    names = {order_text(order): order for order in WordOrder}
    if not (_is_pair(orders) and all(order in names for order in orders) and orders[0] != orders[1]):
        raise ValueError(f"{name} in {path} needs two different Word Orders to shift from and to, like [\"SOV\", \"SVO\"]")
    note = item.get("note", "")
    if not isinstance(note, str):
        raise ValueError(f"{name} in {path} has a note that isn't text")
    return CatalogEntry(name, description, (), None, note.strip(), ChangeKind.WORD_ORDER_SHIFT, (names[orders[0]], names[orders[1]]))

def _is_pair(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str) and len(value) == 2 and all(isinstance(v, str) for v in value)

__all__ = ["CATALOG_PATH", "KINDS", "CatalogEntry", "catalog", "read_catalog"]
