# sketch_history.py

"""The Grammar Sketch's History part: where a Language came from, built from its Descent links and its Borrowings.

- Descent: each parent, and the Changes on the link from it, in the order they run, with the Intermediate Stages between them.
  Each Change shows its notation, its kind, and its own name and plain description, the same ones the Sound Changes page lists.
- Borrowings: each Loanword and Calque in the Lexicon, with the Language and the Entry it came from.

Each is a section of its own, so it can be turned off and given notes, at orders 400 to 499 (see grammar_sketch.py).
"""

from typing import TYPE_CHECKING

from grammar_sketch import SketchContext, SketchSection, register_section
from language_change import ChangeKind, LanguageChange
from lexicon import EtymonKind
from pdf_document import Block, Heading, Paragraph, Run, Table

if TYPE_CHECKING:
    from descent import Descent

# The Change kinds that aren't Grammatical Changes. Every other kind is one.
_KINDS = {
    ChangeKind.SOUND: "Sound",
    ChangeKind.SEMANTIC: "Semantic",
    ChangeKind.SEMANTIC_SPLIT: "Semantic",
    ChangeKind.SEMANTIC_MERGER: "Semantic",
    ChangeKind.WORD_ORDER_SHIFT: "Syntactic",
}

def kind_label(change: LanguageChange) -> str:
    """Which of the four kinds of Language Change it is: Sound, Semantic, Grammatical, or Syntactic."""
    return _KINDS.get(change.kind, "Grammatical")

def _about(change: LanguageChange) -> str:
    # The Change's own name and plain description, like "Lenition: a sound softens", the way the Sound Changes page shows them.
    return ": ".join(part for part in (change.name, change.description) if part)

def _names(names: list[str]) -> str:
    # Like "A", "A and B", or "A, B, and C".
    if len(names) <= 2:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]

def descent(context: SketchContext) -> list[Block]:
    """Each of the Language's parents, and for each link from one, its Changes in order with their plain descriptions,
    and its Intermediate Stages where they fall between them. Changes that are turned off are left out, since Recalculation skips them."""
    language = context.language
    descents = context.project.descents
    links = descents.links_into(language)
    if not links:
        return [Paragraph.plain(f"{language.name} has no parents, so it has no recorded history.")]
    parents = [descents.parent_of(link) for link in links]
    lines = [f"{language.name} descends from {_names([p.name for p in parents])}."]
    older = [a for a in descents.ancestors(language) if a not in parents]
    if older:
        lines.append(f"Further back, it comes from {_names([a.name for a in older])}.")
    blocks: list[Block] = [Paragraph.plain(" ".join(lines))]
    for link, parent in zip(links, parents):
        blocks.append(Heading(f"From {parent.name}", 3))
        blocks += _link_blocks(context, link, parent.name)
    return blocks

def _link_blocks(context: SketchContext, link: "Descent", parent: str) -> list[Block]:
    # The link's Changes as numbered tables, split where each Intermediate Stage falls.
    descents = context.project.descents
    changes = descents.changes(link)
    stages = descents.stages(link)
    if not any(change.enabled for change in changes):
        text = f"There are no Changes on this link, so {context.language.name} keeps {parent}'s words as they are."
        blocks: list[Block] = [Paragraph.plain(text)]
        blocks += [_stage_paragraph(stage.name) for stage in stages]
        return blocks
    blocks = []
    rows: list[tuple[str, ...]] = []
    number = 0

    def flush():
        if rows:
            blocks.append(Table((("", "Change", "Kind", "Description"),) + tuple(rows)))
            rows.clear()

    # A Stage's position counts every Change on the link, even ones turned off, so walk them all.
    for index in range(len(changes) + 1):
        for stage in (s for s in stages if s.position == index):
            flush()
            blocks.append(_stage_paragraph(stage.name))
        if index < len(changes) and changes[index].enabled:
            change = changes[index]
            number += 1
            rows.append((f"{number}.", change.notation, kind_label(change), _about(change)))
    flush()
    return blocks

def _stage_paragraph(name: str) -> Paragraph:
    return Paragraph((Run("Intermediate Stage: ", bold=True), Run(name, italic=True)))

def borrowings(context: SketchContext) -> list[Block]:
    """Each Loanword and Calque in the Lexicon, in Lexicon order, with the Language and the Entry it was borrowed from."""
    language = context.language
    descents = context.project.descents
    rows: list[tuple[str, ...]] = []
    for entry in language.lexicon:
        for etymon in entry.etymons:
            if etymon.kind is EtymonKind.INHERITED:
                continue
            kind = str(etymon.kind) + (", follows its source" if etymon.follows_source else "")
            found = descents.earlier_entry(etymon)
            if found is None:
                source, earlier = "", "an Entry that's been removed"
            else:
                source_language, source_entry = found
                glosses = "; ".join(source_entry.glosses)
                source, earlier = source_language.name, f"/{source_entry.form}/" + (f" ‘{glosses}’" if glosses else "")
            rows.append((f"/{entry.form}/", "; ".join(entry.glosses), kind, source, earlier))
    if not rows:
        return [Paragraph.plain(f"{language.name} has no Loanwords or Calques yet.")]
    return [Table((("Word", "Meaning", "Kind", "From", "Source word"),) + tuple(rows))]

HISTORY = "History"
register_section(SketchSection("descent", "Descent", HISTORY, 400, descent))
register_section(SketchSection("borrowings", "Borrowings", HISTORY, 410, borrowings))

__all__ = ["HISTORY", "borrowings", "descent", "kind_label"]
