# seed_texts.py

"""Seed Texts: well-known passages that ship with the app, so you can start translating right away.

Each one in translation_texts/ is a JSON file with its title, where it's from, why it's free to use, its English Sentences in order,
and its content words in dictionary form, like "blow" for "blew". Seeding one adds a Text whose Sentences have only their translations,
then lists the content words with no Entry yet, so translating grows the Lexicon too.
"""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from lexicon import Entry, Form, Lexicon
from texts import Text, Texts

# The texts that ship with the app. PyInstaller puts them next to the modules too.
SEED_TEXTS_DIR = Path(__file__).parent / "translation_texts"

@dataclass(frozen=True)
class SeedText:
    """A passage to translate, like The North Wind and the Sun, with its English Sentences in order."""
    id: str
    name: str
    sentences: tuple[str, ...]
    # The content words, in dictionary form, that the Lexicon needs an Entry for to translate it.
    words: tuple[str, ...] = ()
    description: str = ""
    source: str = ""
    license: str = ""
    # Why it's free to use, like when it was published.
    license_note: str = ""
    attribution: str = ""

    @classmethod
    def load(cls, path: str | Path) -> "SeedText":
        """Read a seed text from a JSON file like the ones in translation_texts/.

        :raises OSError: If the file can't be read.
        :raises ValueError: If it isn't a seed text.
        """
        with open(path, encoding="utf-8") as f_in:
            data = json.load(f_in)
        try:
            sentences = tuple(str(s).strip() for s in data["sentences"])
            words = tuple(str(w).strip() for w in data.get("words", ()))
            seed = cls(data["id"], data.get("name", data["id"]), sentences, words, data.get("description", ""), data.get("source", ""),
                       data.get("license", ""), data.get("license_note", ""), data.get("attribution", ""))
        except (KeyError, TypeError) as e:
            raise ValueError(f"{path} isn't a seed text") from e
        if not seed.sentences or not all(seed.sentences) or not all(seed.words):
            raise ValueError(f"{path} has a blank Sentence or word")
        return seed

    def __len__(self) -> int:
        return len(self.sentences)

def seed_texts(folder: str | Path=SEED_TEXTS_DIR) -> list[SeedText]:
    """Every seed text in `folder`, which is the ones that ship with the app by default, sorted by name."""
    return sorted((SeedText.load(path) for path in Path(folder).glob("*.json")), key=lambda seed: seed.name)

def seed_text(texts: Texts, seed: SeedText) -> Text:
    """Add a Text with the seed's name, and a Sentence for each of its Sentences, with the English as the translation and no words yet.

    If the Language already has a Text by that name, the new one gets a number, like "The North Wind and the Sun 2".
    """
    name = seed.name
    number = 1
    while texts.find(name) is not None:
        number += 1
        name = f"{seed.name} {number}"
    text = texts.add(name)
    for sentence in seed.sentences:
        text.add_sentence((), sentence)
    return text

def _gloss_key(gloss: str) -> str:
    # A Gloss like "warm (hot)" from a Concept List counts as "warm".
    return " ".join(re.sub(r"\s*\([^)]*\)\s*$", "", gloss).split()).casefold()

def missing_words(lexicon: Lexicon, words: Iterable[str]) -> list[str]:
    """The words no Entry has a matching Gloss for, each once, in order.

    A Gloss matches ignoring case, and ignoring a note in brackets at the end, like "warm (hot)".
    """
    known = {_gloss_key(gloss) for entry in lexicon for gloss in entry.glosses}
    missing = {}
    for word in words:
        key = _gloss_key(word)
        if key and key not in known and key not in missing:
            missing[key] = word.strip()
    return list(missing.values())

def add_missing_words(lexicon: Lexicon, words: Iterable[str]) -> list[Entry]:
    """Add an unfinished Entry for each word with no matching Gloss yet, like seeding from a Concept List, and return the new Entries.

    Words that have an Entry already are skipped, so it never makes a second Entry for the same Gloss.
    """
    return [lexicon.add(Form(), [word]) for word in missing_words(lexicon, words)]

__all__ = ["SEED_TEXTS_DIR", "SeedText", "add_missing_words", "missing_words", "seed_text", "seed_texts"]
