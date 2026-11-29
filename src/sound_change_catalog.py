# sound_change_catalog.py
#
# The Change catalog: common kinds of historical sound change, each with its technical name, a plain description,
# and template Changes you pick and then adjust. The catalog itself is data, in sound_change_catalog.json,
# so adding a kind of change means adding an entry there, not code.
# It also has the other kinds of Language Change, keyed by their ChangeKind: the six named kinds of Semantic Change (semantic_change.py),
# whose template is a new Definition in your own words, the Semantic split and merger (polysemy.py), Category Changes, Leveling, Analogy,
# Inflection Class Merge, Reanalysis, Fusion, Grammaticalization, and the Word Order Shift (word_order_shift.py).

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from language_change import ChangeKind, LanguageChange
from leveling import NOTATION as LEVELING_NOTATION
from semantic_change import SemanticKind
from sound_change import NotationError, SoundRule

if TYPE_CHECKING:
    from descent import Descent, Descents
    from grammar import InflectionClass

CATALOG_PATH = Path(__file__).parent / "sound_change_catalog.json"
# The kinds of Change an entry can be, by the ChangeKind of the Change it adds. An entry without one is a Sound Change.
SOUND = ChangeKind.SOUND
# The six named kinds of Semantic Change, each with its SemanticKind (semantic_change.py).
SEMANTIC = ChangeKind.SEMANTIC
# A Polysemous Entry splitting into separate Entries, and two of its Definitions merging into one (polysemy.py).
SEMANTIC_SPLIT = ChangeKind.SEMANTIC_SPLIT
SEMANTIC_MERGER = ChangeKind.SEMANTIC_MERGER
POLYSEMY_KINDS = (SEMANTIC_SPLIT, SEMANTIC_MERGER)
# Category Changes, written like +Value Number: dual (DU) (category_change.py).
CATEGORY = ChangeKind.CATEGORY
VALUE = ChangeKind.VALUE
CATEGORY_KINDS = (CATEGORY, VALUE)
LEVELING = ChangeKind.LEVELING
# Analogy and Inflection Class Merge (analogy.py) need the parent's Inflection Classes picked before they're added.
ANALOGY = ChangeKind.ANALOGY
INFLECTION_CLASS_MERGE = ChangeKind.INFLECTION_CLASS_MERGE
CLASS_KINDS = (ANALOGY, INFLECTION_CLASS_MERGE)
REANALYSIS = ChangeKind.REANALYSIS
FUSION = ChangeKind.FUSION
# Grammaticalization names one of the parent's words, so its builder fills it in (grammaticalization.py, #119).
GRAMMATICALIZATION = ChangeKind.GRAMMATICALIZATION
# A Syntactic Change, whose Word Orders and Parts of Speech are picked in its own dialog (word_order_shift_dialog.py).
WORD_ORDER_SHIFT = ChangeKind.WORD_ORDER_SHIFT
KINDS = (SOUND, SEMANTIC, *POLYSEMY_KINDS, CATEGORY, VALUE, LEVELING, ANALOGY, INFLECTION_CLASS_MERGE, REANALYSIS, FUSION, GRAMMATICALIZATION,
         WORD_ORDER_SHIFT)
# The kinds whose Changes are filled in by their own dialog, so their entry has template text that shows what to fill in instead of Changes.
FILLED_IN = (SEMANTIC, *POLYSEMY_KINDS, *CLASS_KINDS, REANALYSIS, FUSION, GRAMMATICALIZATION, WORD_ORDER_SHIFT)
# How the catalog file writes each kind. One it doesn't know is refused.
KIND_NAMES = {SOUND: "sound", SEMANTIC: "semantic", SEMANTIC_SPLIT: "semantic split", SEMANTIC_MERGER: "semantic merger", CATEGORY: "category",
              VALUE: "value", LEVELING: "leveling", ANALOGY: "analogy", INFLECTION_CLASS_MERGE: "inflection class merge", REANALYSIS: "reanalysis",
              FUSION: "fusion", GRAMMATICALIZATION: "grammaticalization", WORD_ORDER_SHIFT: "word order shift"}
_KINDS_BY_NAME = {name: kind for kind, name in KIND_NAMES.items()}
# A Semantic Change's template is a new Definition you write.
SEMANTIC_TEMPLATE = "Definition → the new meaning, in your words"

@dataclass(frozen=True)
class CatalogEntry:
    """One kind of Language Change in the catalog, like Lenition: a sound softens.

    `changes` is the template, one or more Sound Changes in notation that run in order, like p > b / V_V.
    Classes in it are written by the default labels, like V and C, so they're the parent Language's own once it's added.
    `example` is a Form before and after the template, and `note` says anything the template can't do yet.
    `kind` is the ChangeKind of what it adds: SOUND for Sound Changes, LEVELING (whose `changes` is its notation),
    CATEGORY or VALUE for Category Changes, whose `changes` are in Category notation, or a kind that's FILLED_IN by its own dialog,
    like FUSION or SEMANTIC. Those have no `changes`: their `parameters` is text that shows what to fill in,
    and the Sound Changes dialog opens their dialog to add or edit one.
    A Semantic Change's entry has a `semantic_kind` too, and its example is a Gloss before and after.
    A split's or merger's example is a word before and after.
    """
    name: str
    description: str
    changes: tuple[str, ...]
    example: tuple[str, str] | None = None
    note: str = ""
    kind: ChangeKind = SOUND
    # The template text of a kind that's filled in by a dialog, like FUSION.
    parameters: str = ""
    semantic_kind: SemanticKind | None = None

    @property
    def change_kind(self) -> ChangeKind:
        """The kind of Language Change the entry adds, the same as `kind`."""
        return self.kind

    @property
    def title(self) -> str:
        """The name and plain description together, like "Lenition: a sound softens"."""
        return f"{self.name}: {self.description}"

    @property
    def template(self) -> str:
        """The template Changes on one line, in order, like "e > i, ɛ > e", or what to fill in for a kind that's FILLED_IN."""
        return self.parameters if self.kind in FILLED_IN else ", ".join(self.changes)

    @property
    def example_text(self) -> str:
        """The example in words, like "For example, /lupu/ becomes /lubu/", or blank if there isn't one."""
        if self.example is None:
            return ""
        before, after = self.example
        if self.kind == SEMANTIC:
            return f"For example, '{before}' comes to mean '{after}'"
        if self.kind in POLYSEMY_KINDS:
            return f"For example, {before} becomes {after}"
        return f"For example, /{before}/ becomes /{after}/"

    def read(self, descents: "Descents", descent: "Descent", index: int | None=None) -> list[SoundRule]:
        """Read the template for a link, with the parent's Phoneme Classes, without adding anything.

        A Category Change's template has no Sound Rules, so it gives none, but its first Change is still checked against the Grammar at `index`.

        :raises NotationError: If a template Change can't be read there, like when the parent has no Class labelled V.
        :raises ValueError: If the link isn't in that Project, or it isn't a Sound Change entry.
        """
        if self.kind in CATEGORY_KINDS:
            # A Category Change's template has no Sound Rules. Only the first is checked, since later ones can name what it makes.
            descents.read_category_notation(descent, self.changes[0], index)
            return []
        if self.kind != SOUND:
            return []
        return [descents.read_notation(descent, notation) for notation in self.changes]

    @property
    def needs_classes(self) -> bool:
        """Whether Inflection Classes have to be picked to add it: one model Class for an Analogy, or the merged and surviving ones for a merge."""
        return self.kind in CLASS_KINDS

    def add_to(self, descents: "Descents", descent: "Descent", index: int | None=None, classes: "Sequence[InflectionClass]"=()
               ) -> list[LanguageChange]:
        """Add the template's Changes to a link, in order, on the end or from `index`: Sound Changes, or the entry's other kind.

        Each one keeps the catalog's technical name and plain description, and is ready to edit like any other Change.
        Either every Change is added or none are.

        :raises NotationError: If a template Change can't be read for that link's parent. Nothing's added then.
        :raises ValueError: If the link isn't in that Project, or `classes` isn't what the kind needs (see needs_classes),
            or the Classes aren't the parent's or can't merge, or it's another kind that's FILLED_IN by its own dialog,
            like a Semantic Change, which needs its new Definition first (see Descents.add_semantic_change), or a split or merger,
            which needs its Definitions picked (see Descents.add_split and add_merger).
        """
        if self.kind == ANALOGY:
            if len(classes) != 1:
                raise ValueError("An Analogy needs one model Inflection Class")
            return [descents.add_analogy(descent, classes[0], self.name, self.description, index)]
        if self.kind == INFLECTION_CLASS_MERGE:
            if len(classes) != 2:
                raise ValueError("An Inflection Class Merge needs the Class that goes and the one it merges into")
            return [descents.add_class_merge(descent, classes[0], classes[1], self.name, self.description, index)]
        if self.kind in FILLED_IN:
            raise ValueError(f"{self.name} is filled in by its own dialog, so it has no template to add as it is")
        # Leveling has nothing to fill in but its Scope, which is picked after it's added.
        if self.kind == LEVELING:
            return [descents.add_leveling(descent, self.name, self.description, index)]
        if self.kind == SOUND:
            self.read(descents, descent)
        added: list[LanguageChange] = []
        for i, notation in enumerate(self.changes):
            at = None if index is None else index + i
            if self.kind in CATEGORY_KINDS:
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

def catalog(kind: ChangeKind | None=SOUND) -> list[CatalogEntry]:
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
    written = item.get("kind", "sound")
    kind = _KINDS_BY_NAME.get(written) if isinstance(written, str) else None
    if kind is None:
        raise ValueError(f"An entry in {path} is a kind of Change this version doesn't know: {item.get('kind')!r}")
    # A Leveling has nothing to fill in, so its notation stands in for its template.
    if kind == LEVELING and changes is None:
        changes = [LEVELING_NOTATION]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"An entry in {path} has no name")
    if not isinstance(description, str) or not description.strip():
        raise ValueError(f"{name} in {path} has no plain description")
    if kind == SEMANTIC:
        return _semantic_entry(item, name.strip(), description.strip(), path)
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

def _semantic_entry(item: dict, name: str, description: str, path: str | Path) -> CatalogEntry:
    # A Semantic Change's entry is named for its kind, and its example is a Gloss before and after.
    try:
        kind = SemanticKind.from_title(name)
    except ValueError:
        raise ValueError(f"{name} in {path} is a Semantic Change, but isn't one of the kinds: "
                         f"{', '.join(k.title for k in SemanticKind)}") from None
    example = item.get("example")
    if example is not None and not _is_pair(example):
        raise ValueError(f"{name} in {path} has an example that isn't a Gloss before and after")
    note = item.get("note", "")
    if not isinstance(note, str):
        raise ValueError(f"{name} in {path} has a note that isn't text")
    return CatalogEntry(name, description, (), (example[0], example[1]) if example is not None else None, note.strip(), SEMANTIC,
                        SEMANTIC_TEMPLATE, kind)

def _is_pair(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str) and len(value) == 2 and all(isinstance(v, str) for v in value)

__all__ = ["ANALOGY", "CATALOG_PATH", "CATEGORY", "CATEGORY_KINDS", "CLASS_KINDS", "FILLED_IN", "FUSION", "GRAMMATICALIZATION",
           "INFLECTION_CLASS_MERGE", "KINDS", "KIND_NAMES", "LEVELING", "POLYSEMY_KINDS", "REANALYSIS", "SEMANTIC", "SEMANTIC_MERGER",
           "SEMANTIC_SPLIT", "SEMANTIC_TEMPLATE", "SOUND", "VALUE", "WORD_ORDER_SHIFT", "CatalogEntry", "catalog", "read_catalog"]
