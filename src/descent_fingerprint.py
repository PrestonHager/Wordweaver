# descent_fingerprint.py
#
# What a Descent link's Recalculation depends on, boiled down to a fingerprint.
# Each link keeps the fingerprint from its last Recalculation, and a daughter is out of date when any link's fingerprint has changed since.
# Anything new that Recalculation reads, like Paradigms, Exceptions, or Stages, adds its own lines to link_inputs.

import hashlib
from collections.abc import Iterator
from typing import TYPE_CHECKING

from language_change import Scope
from lexicon import Entry
from sound_change import SoundChange

# The Descent module imports this one, so we only import it back for type checking.
if TYPE_CHECKING:
    from descent import Descent, Descents
    from language_change import LanguageChange
    from wordweaver_project import Language

# Goes first in every fingerprint. Bump it if the same inputs ever get written differently, so old fingerprints all count as changed.
VERSION = "descent-fingerprint/1"

def fingerprint(descents: "Descents", descent: "Descent") -> bytes:
    """A short digest of everything the link's Recalculation reads. It changes whenever the result could change."""
    digest = hashlib.sha256(VERSION.encode())
    for part in link_inputs(descents, descent):
        # repr escapes anything odd, so the separator can't turn up inside a part.
        digest.update(repr(part).encode())
        digest.update(b"\0")
    return digest.digest()

def link_inputs(descents: "Descents", descent: "Descent") -> Iterator[object]:
    """Everything a link's Recalculation reads, as plain values, in a fixed order.

    That's the link's Language Changes, as Descents.changes gives them, and every Entry in the parent's Lexicon.
    Each part is a tuple that starts with what it is, so two kinds of part never look the same.
    """
    parent = descents.parent_of(descent)
    changes = descents.changes(descent)
    for change in changes:
        yield from change_inputs(change, parent)
    # A Scope filter reads the parent Entries' Parts of Speech, Inflection Classes, and Tags, so they only count when one's on the link.
    filtered = any(change.scope.is_filtered for change in changes)
    for entry in parent.lexicon:
        yield from entry_inputs(entry, filtered)

def change_inputs(change: "LanguageChange", parent: "Language") -> Iterator[object]:
    """What one Change on the link adds to its fingerprint, in the link's order."""
    yield ("change", change.id, int(change.kind), change.enabled, change.notation)
    yield scope_inputs(change.scope)
    if isinstance(change, SoundChange):
        # The notation names its Classes, so what's in them counts too. Untouched default Classes also cover new sounds by IPA features.
        for phoneme_class in change.rule.classes:
            members = tuple(sorted(phoneme.symbol for phoneme in phoneme_class.phonemes))
            untouched = phoneme_class.is_default and not phoneme_class.is_hand_edited
            yield ("class", phoneme_class.id, untouched, members)

def scope_inputs(scope: Scope) -> tuple:
    """A Change's Scope, by IDs in a fixed order, since its sets don't keep one."""
    return ("scope", int(scope.kind), tuple(sorted(scope.entry_ids)), tuple(sorted(p.id for p in scope.parts_of_speech)),
            tuple(sorted(c.id for c in scope.inflection_classes)), tuple(sorted(t.id for t in scope.tags)))

def entry_inputs(entry: Entry, filtered: bool=False) -> Iterator[object]:
    """What one parent Entry adds to its link's fingerprint: what Recalculation copies or evolves from it.

    `filtered` adds what Scope filters check, for a link with a filtered Change on it.
    """
    yield ("entry", entry.id, entry.form.phonemes)
    if filtered:
        yield ("grammar", entry.part_of_speech_id, entry.inflection_class_id, tuple(sorted(entry.tag_ids)))
    for definition in entry.definitions:
        yield ("definition", definition.glosses, definition.terms, definition.description, repr(definition.concept_reference))

__all__ = ["VERSION", "change_inputs", "entry_inputs", "fingerprint", "link_inputs", "scope_inputs"]
