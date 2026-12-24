# concepticon.py

"""Concepticon concepts, for Concept References and for seeding a Lexicon from a concept list.

Concepticon (https://concepticon.clld.org) links the concepts in published word lists, like the Swadesh 100, to one shared set of concept sets.
Its data is licensed CC-BY 4.0. Each list in concept_lists/ says where it came from and who to credit.
"""

import csv
import json
import re
import shutil
import urllib.request
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from lexicon import ConceptReference, ConceptSource
from senses import NotDownloadedError, Sense

CONCEPTICON_VERSION = "v3.4.0"
CONCEPTICON_URL = f"https://raw.githubusercontent.com/concepticon/concepticon-data/{CONCEPTICON_VERSION}/concepticondata/concepticon.tsv"
# The concept lists that ship with the app. PyInstaller puts them next to the modules too.
LISTS_DIR = Path(__file__).parent / "concept_lists"

@dataclass(frozen=True)
class Concept:
    """One Concepticon concept set, like 948 WATER, as it shows up in a concept list."""
    id: str
    gloss: str
    definition: str = ""
    # The list's own English word for it, like "fat (grease)", and where it sits in the list.
    english: str = ""
    number: str = ""

    @property
    def reference(self) -> ConceptReference:
        return ConceptReference(ConceptSource.CONCEPTICON, self.id)

    @property
    def seed_gloss(self) -> str:
        """The Gloss a seeded Entry gets.

        The list's English word reads better than Concepticon's capitals, like "warm (hot)" for HOT OR WARM.
        Some lists write their English words in capitals too, like "GREY", so those words are lower-cased, but "I" stays as it is.
        """
        if not self.english:
            return self.gloss.lower()
        return _CAPITALS.sub(lambda match: match.group().lower(), self.english)

    @property
    def sense(self) -> Sense:
        """The concept as a sense, for showing a Concept Reference without the Concepticon table."""
        # Concept lists don't give the ontological category, so it has no part of speech.
        return Sense(ConceptSource.CONCEPTICON, self.id, (self.gloss,), "", self.definition)

# A word in capitals, like GREY, but not a single capital like I.
_CAPITALS = re.compile(r"\b[A-Z]{2,}\b")

@dataclass(frozen=True)
class ConceptList:
    """A published list of concepts, like the Swadesh 100, in its own order."""
    id: str
    name: str
    concepts: tuple[Concept, ...]
    source: str = ""
    license: str = ""
    attribution: str = ""
    description: str = ""

    @classmethod
    def load(cls, path: str | Path) -> "ConceptList":
        """Read a list from a JSON file like the ones in concept_lists/.

        :raises OSError: If the file can't be read.
        :raises ValueError: If it isn't a concept list.
        """
        with open(path, encoding="utf-8") as f_in:
            data = json.load(f_in)
        try:
            concepts = tuple(Concept(str(c["id"]), c["gloss"], c.get("definition", ""), c.get("english", ""), str(c.get("number", ""))) for c in data["concepts"])
            return cls(data["id"], data.get("name", data["id"]), concepts, data.get("source", ""), data.get("license", ""), data.get("attribution", ""), data.get("description", ""))
        except (KeyError, TypeError) as e:
            raise ValueError(f"{path} isn't a concept list") from e

    def __len__(self) -> int:
        return len(self.concepts)

    def __iter__(self):
        return iter(self.concepts)

def concept_lists(folder: str | Path=LISTS_DIR) -> list[ConceptList]:
    """Every concept list in `folder`, which is the ones that ship with the app by default, sorted by name."""
    return sorted((ConceptList.load(path) for path in Path(folder).glob("*.json")), key=lambda concept_list: concept_list.name)

@cache
def listed_concepts(folder: Path=LISTS_DIR) -> dict[str, Concept]:
    """Every concept in the lists in `folder`, by ID, so seeded concepts can be named without the Concepticon table.

    A list that can't be read is left out, since this is only used to show names.
    """
    concepts: dict[str, Concept] = {}
    for path in sorted(Path(folder).glob("*.json")):
        try:
            concept_list = ConceptList.load(path)
        except (OSError, ValueError):
            continue
        for concept in concept_list:
            concepts.setdefault(concept.id, concept)
    return concepts

class ConcepticonSenses:
    """Every Concepticon concept set, searchable by gloss, so a Definition can link to one.

    The table is about 500 KB, so it's downloaded on request into the user's data folder instead of shipping with the app.
    Until then, `get` still knows the concepts in the lists that ship with the app, so seeded Entries can show what they link to.

    Concepticon retires some concept sets and points them at another one, like THIGH at UPPER LEG (THIGH).
    Searching gives the one that replaces it, so a link made by hand matches the one a concept list seeds.
    """

    download_note = "It needs an internet connection, it's about 500 KB, and it only happens once."

    def __init__(self, path: str | Path | None=None, url: str=CONCEPTICON_URL, name: str="Concepticon", lists: str | Path=LISTS_DIR):
        """
        :param path: str | Path | None: Where the table is kept. Defaults to the user's data folder.
        :param url: str: Where to download the table from, which is the pinned Concepticon release.
        :param lists: str | Path: The concept lists to name concepts from before the table is downloaded.
        """
        self.source = ConceptSource.CONCEPTICON
        self.name = name
        self._path = Path(path) if path is not None else None
        self._url = url
        self._lists = Path(lists)
        self._senses: dict[str, Sense] | None = None
        # Retired concept sets, by ID, with the ID of the one that replaces each.
        self._replacements: dict[str, str] = {}

    def is_downloaded(self) -> bool:
        return self._file().exists()

    def download(self):
        file = self._file()
        file.parent.mkdir(parents=True, exist_ok=True)
        # Download to another name first, so a broken download never looks finished.
        partial = file.with_name(file.name + ".part")
        with urllib.request.urlopen(self._url, timeout=60) as response, open(partial, "wb") as f_out:
            shutil.copyfileobj(response, f_out)
        partial.replace(file)
        self._senses = None

    def search(self, lemma: str) -> list[Sense]:
        """Concepts with this word in their gloss. An exact match comes first, then shorter glosses.

        "water" finds WATER, then things like BOILED WATER, but not WATERFALL.
        """
        key = _fold(lemma)
        if not key:
            return []
        senses = self._all()
        matches = []
        for sense in senses.values():
            gloss = _fold(sense.lemmas[0])
            if gloss == key:
                rank = 0
            elif re.search(rf"\b{re.escape(key)}\b", gloss):
                rank = 1
            else:
                continue
            # A retired concept set is found by its own gloss, but it's the one that replaces it that gets linked.
            matches.append((rank, len(gloss), self._current(sense)))
        found = []
        for match in sorted(matches, key=lambda match: match[:2]):
            if match[2] not in found:
                found.append(match[2])
        return found

    def get(self, id: str) -> Sense | None:
        """The concept with this ID, even a retired one, or None if there isn't one.

        Before the table is downloaded, it looks in the concept lists that ship with the app,
        and only raises NotDownloadedError for a concept that isn't in any of them.
        """
        id = id.strip()
        if self._senses is None and not self.is_downloaded():
            concept = listed_concepts(self._lists).get(id)
            if concept is None:
                raise NotDownloadedError(f"{self.name} hasn't been downloaded yet")
            return concept.sense
        return self._all().get(id)

    def replacement(self, id: str) -> Sense | None:
        """The concept that replaces a retired one, or None if it isn't retired or the table isn't downloaded."""
        if self._senses is None and not self.is_downloaded():
            return None
        sense = self._all().get(id.strip())
        return self._current(sense) if sense is not None and sense.id in self._replacements else None

    def _file(self) -> Path:
        if self._path is None:
            from platformdirs import user_data_path
            self._path = user_data_path("Wordweaver", False) / "concepticon" / f"concepticon-{CONCEPTICON_VERSION}.tsv"
        return self._path

    def _all(self) -> dict[str, Sense]:
        if self._senses is None:
            if not self.is_downloaded():
                raise NotDownloadedError(f"{self.name} hasn't been downloaded yet")
            senses, replacements = {}, {}
            for sense, replacement in _read_table(self._file()):
                senses[sense.id] = sense
                if replacement:
                    replacements[sense.id] = replacement
            self._senses, self._replacements = senses, replacements
        return self._senses

    def _current(self, sense: Sense) -> Sense:
        # Follow a retired concept set to the one that replaces it. Replacements can be retired too, so it follows them all.
        senses = self._all()
        seen = {sense.id}
        while (replacement := senses.get(self._replacements.get(sense.id, ""))) is not None and replacement.id not in seen:
            seen.add(replacement.id)
            sense = replacement
        return sense

_lookup: ConcepticonSenses | None = None

def concepticon_lookup() -> ConcepticonSenses:
    """The app's one Concepticon lookup. Making it doesn't load anything, that waits for the first search."""
    global _lookup
    if _lookup is None:
        _lookup = ConcepticonSenses()
    return _lookup

def _read_table(path: Path) -> Iterable[tuple[Sense, str]]:
    # Concepticon's tables are tab separated with no quoting, so quotes in a definition are just quotes.
    with open(path, encoding="utf-8-sig", newline="") as f_in:
        for row in csv.DictReader(f_in, delimiter="\t", quoting=csv.QUOTE_NONE):
            if not row.get("ID") or not row.get("GLOSS"):
                continue
            # The ontological category, like Person/Thing, stands in for a part of speech.
            # A retired concept set names the one that replaces it. Rows without one can leave the column off.
            yield (Sense(ConceptSource.CONCEPTICON, row["ID"], (row["GLOSS"],), (row.get("ONTOLOGICAL_CATEGORY") or "").lower(), row.get("DEFINITION") or ""),
                   (row.get("REPLACEMENT_ID") or "").strip())

def _fold(text: str) -> str:
    return " ".join(text.split()).casefold()

__all__ = ["CONCEPTICON_URL", "CONCEPTICON_VERSION", "Concept", "ConceptList", "ConcepticonSenses", "LISTS_DIR", "concept_lists", "concepticon_lookup", "listed_concepts"]
