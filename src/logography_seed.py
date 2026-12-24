# logography_seed.py
#
# Seeding a logography from the Lexicon: one new Grapheme and one Entry-level Spelling Rule for each Entry the Orthography
# doesn't spell with its own Graphemes yet, and then the list of Logograms that still need their Glyph drawn, in order.
# No Qt here, so it's easy to test. The Entry rules card and the Glyph editor drive it.

from collections.abc import Iterable
from dataclasses import dataclass

from lexicon import Entry
from orthography import Orthography
from tags import Tag
from wordweaver_project import Language, Project
from writing import Grapheme

@dataclass(frozen=True)
class SeededLogogram:
    """One Entry that was seeded, with the Grapheme it got and the Entry-level rule that links them."""
    entry: Entry
    grapheme: Grapheme
    rule_id: int

@dataclass(frozen=True)
class UndrawnLogogram:
    """A Logogram that still needs its Glyph drawn: an Entry, and the Grapheme its Entry-level rule writes it with."""
    entry: Entry
    grapheme: Grapheme

def logogram_name(entry: Entry) -> str:
    """The name a seeded Grapheme gets: the Entry's first Gloss, or its Form if it has no Gloss."""
    gloss = entry.glosses[0].strip() if entry.glosses else ""
    return gloss or f"/{entry.form}/"

def seed_candidates(language: Language, orthography: Orthography, tag: Tag | None = None, part_of_speech_id: int | None = None) -> list[Entry]:
    """The Entries a seed would add a Logogram for, in Lexicon order.

    That's each finished Entry with no Entry-level rule in the Orthography yet, optionally only those with `tag`,
    or the Part of Speech `part_of_speech_id`. Unfinished Entries are left out, since there's no word to write yet.
    """
    return [entry for entry in language.lexicon
            if not entry.is_unfinished
            and orthography.entry_rule_for(entry) is None
            and (tag is None or tag.id in entry.tag_ids)
            and (part_of_speech_id is None or entry.part_of_speech_id == part_of_speech_id)]

def seed_logography(orthography: Orthography, entries: Iterable[Entry]) -> list[SeededLogogram]:
    """Add a Grapheme to the Orthography's Script for each Entry, named by logogram_name, with an automatic Private Use code point,
    and an Entry-level rule that writes the Entry with it.

    An Entry that already has an Entry-level rule here is skipped, so seeding twice doesn't add duplicates.

    :raises ValueError: If the Script runs out of Private Use code points. The Entries seeded before that are kept.
    """
    seeded = []
    script = orthography.script
    for entry in entries:
        if entry.is_unfinished or orthography.entry_rule_for(entry) is not None:
            continue
        grapheme = script.add_grapheme(None, logogram_name(entry))
        rule = orthography.add_entry_rule(entry, [grapheme])
        seeded.append(SeededLogogram(entry, grapheme, rule.id))
    return seeded

def _is_unused(project: Project, orthography: Orthography, seeded: SeededLogogram) -> bool:
    # Whether a seeded Logogram is still only what the seed made: the same rule writes just its Grapheme,
    # it has no Glyph, and nothing else in the Project writes it, builds on it, or types it.
    grapheme = seeded.grapheme
    script = orthography.script
    rule = orthography.entry_rule_for(seeded.entry)
    if rule is None or rule.id != seeded.rule_id or rule.grapheme_ids != (grapheme.id,):
        return False
    if script.get_grapheme(grapheme.id) is not grapheme or grapheme.has_glyph or project.glyphs.get(grapheme) is not None:
        return False
    if script.graphemes_using(grapheme) or grapheme.components:
        return False
    if any(mapping.grapheme is grapheme for mapping in script.keyboard_layout.mappings()):
        return False
    for language in project.languages:
        for other in language.orthographies.using(script):
            if any(grapheme.id in r.grapheme_ids for r in other.rules):
                return False
            if any(grapheme.id in r.grapheme_ids for r in other.entry_rules if r.id != seeded.rule_id):
                return False
    return True

def unseed(project: Project, orthography: Orthography, seeded: Iterable[SeededLogogram]) -> list[SeededLogogram]:
    """Undo a seed: remove each seeded Grapheme and its Entry-level rule together, if nothing else uses them yet.

    One that was changed since, like given a Glyph or written by another rule, is kept, rule and all.

    :returns: The ones that were removed.
    """
    removed = []
    for logogram in seeded:
        if not _is_unused(project, orthography, logogram):
            continue
        rule = orthography.entry_rule_for(logogram.entry)
        assert rule is not None
        orthography.remove_entry_rule(rule)
        orthography.script.remove_grapheme(logogram.grapheme)
        removed.append(logogram)
    return removed

def undrawn_logograms(language: Language, orthography: Orthography) -> list[UndrawnLogogram]:
    """The Logograms that still need a Glyph, in the order of the Orthography's Entry-level rules.

    That's each Entry-level rule that writes a single Private Use Grapheme with no Glyph, which is what a seed makes.
    A Grapheme written by more than one rule is listed once, with its first Entry.
    """
    undrawn = []
    seen = set()
    for rule in orthography.entry_rules:
        if len(rule.grapheme_ids) != 1 or rule.grapheme_ids[0] in seen:
            continue
        grapheme = orthography.script.get_grapheme(rule.grapheme_ids[0])
        entry = language.lexicon.get(rule.entry_id)
        if grapheme is None or entry is None or not grapheme.is_private_use or grapheme.has_glyph:
            continue
        seen.add(grapheme.id)
        undrawn.append(UndrawnLogogram(entry, grapheme))
    return undrawn

def next_undrawn(language: Language, orthography: Orthography, after: Grapheme | None = None) -> UndrawnLogogram | None:
    """The next Logogram to draw: the first undrawn one after `after` in the Entry-level rules' order, going round to the start.

    `after` itself is never next, so saving it without drawing anything moves on.
    """
    undrawn = undrawn_logograms(language, orthography)
    if after is None:
        return undrawn[0] if undrawn else None
    others = [logogram for logogram in undrawn if logogram.grapheme is not after]
    order = {}
    for rule in orthography.entry_rules:
        if len(rule.grapheme_ids) == 1:
            order.setdefault(rule.grapheme_ids[0], len(order))
    if after.id not in order:
        return others[0] if others else None
    place = order[after.id]
    later = [logogram for logogram in others if order[logogram.grapheme.id] > place]
    return later[0] if later else others[0] if others else None

__all__ = ["SeededLogogram", "UndrawnLogogram", "logogram_name", "next_undrawn", "seed_candidates", "seed_logography", "undrawn_logograms", "unseed"]
