# follow_source.py
#
# "Follow source" Borrowings: a Loanword that's updated from its source Entry each time its Language is Recalculated,
# running the adaptation again (see loanwords.adapt). A Loanword that doesn't follow its source keeps its Form.
# Borrowings have no Descent link, so instead of a stored fingerprint, a followed Loanword is out of date when updating it
# would change it. That's cheap (one adaptation per followed Loanword), exact, and needs nothing saved but the flag itself.
# Descents calls these, so the rest of the app goes through it.

from dataclasses import replace
from typing import TYPE_CHECKING

from descent_exception import DefinitionContent, EntryContent
from lexicon import Entry, Etymon, EtymonKind
from loanwords import adapt

# The Descent module imports this one, so we only import it back for type checking.
if TYPE_CHECKING:
    from descent import Descents
    from wordweaver_project import Language

def followed_etymon(entry: Entry) -> Etymon | None:
    """The Loanword Etymon an Entry follows, or None if it doesn't follow one. An Entry follows at most one."""
    return next((etymon for etymon in entry.etymons if etymon.follows_source), None)

def follow_problem(descents: "Descents", entry: Entry, etymon: Etymon) -> str | None:
    """Why an Entry can't follow the source of one of its Etymons, or None if it can."""
    if etymon.kind is not EtymonKind.LOANWORD:
        if etymon.kind is EtymonKind.CALQUE:
            return "A Calque is built from its Language's own Morphemes, so it can't follow its source. Only a Loanword can"
        return "An inherited Entry already comes from its parent each time it's Recalculated, so it can't follow a Borrowing too"
    if entry.is_inherited:
        return f"/{entry.form}/ is inherited, so Recalculation rebuilds it from its parent, and it can't follow a Borrowing's source too"
    if descents.earlier_entry(etymon) is None:
        return "Its source Entry has been removed, so there's nothing to follow"
    return None

def set_follows_source(descents: "Descents", entry: Entry, etymon: Etymon, follows: bool) -> Etymon:
    """Turn "follow source" on or off for one of an Entry's Loanword Etymons, and give back the Etymon as it is now.

    Turning it on turns it off for the Entry's other Etymons, since only one source can give its Form.
    Nothing else changes until the Language is Recalculated, which updates the Entry from the source.
    """
    language = descents.language_of(entry)
    if language is None:
        raise ValueError(f"/{entry.form}/ isn't in this Project")
    if etymon not in entry.etymons:
        raise ValueError(f"Etymon {etymon.id} isn't one of /{entry.form}/'s Etymons")
    if follows:
        problem = follow_problem(descents, entry, etymon)
        if problem is not None:
            raise ValueError(problem)
    etymons = [replace(e, follows_source=follows and e.id == etymon.id) if e.id == etymon.id or follows else e for e in entry.etymons]
    language.lexicon._set_etymons(entry, etymons)
    return next(e for e in etymons if e.id == etymon.id)

def followed_content(descents: "Descents", entry: Entry) -> EntryContent | None:
    """What updating a followed Loanword would make it: its source's Definitions, and its source's Form adapted again.

    None when the Entry doesn't follow a source, its source was removed or has no Form, or it's inherited (Recalculation rebuilds it).
    """
    etymon = followed_etymon(entry)
    if etymon is None or etymon.kind is not EtymonKind.LOANWORD or entry.is_inherited:
        return None
    found = descents.earlier_entry(etymon)
    language = descents.language_of(entry)
    if found is None or language is None or not found[1].form.phonemes:
        return None
    source = found[1]
    return EntryContent(adapt(source.form, language.phonotactics).form, tuple(DefinitionContent.of(d) for d in source.definitions))

def is_borrowing_out_of_date(descents: "Descents", entry: Entry) -> bool:
    """Whether Recalculating the Entry's Language would update it from the source it follows."""
    content = followed_content(descents, entry)
    return content is not None and content != EntryContent.of(entry)

def out_of_date_borrowings(descents: "Descents", language: "Language") -> list[Entry]:
    """The followed Loanwords in a Language that Recalculating it would update, in Lexicon order."""
    return [entry for entry in language.lexicon if is_borrowing_out_of_date(descents, entry)]

def update_followed_borrowings(descents: "Descents", language: "Language") -> list[Entry]:
    """Update every followed Loanword in a Language from its source, and give back the ones that changed.

    Definitions keep their IDs, like an inherited Entry's, so saving only patches what changed.
    """
    changed = []
    for entry in language.lexicon:
        content = followed_content(descents, entry)
        if content is None or content == EntryContent.of(entry):
            continue
        found = descents.earlier_entry(followed_etymon(entry))  # pyright: ignore[reportArgumentType]  updated checked it's there.
        assert found is not None
        if language.lexicon._copy_into(entry, found[1], content.form):
            changed.append(entry)
    return changed

def keep_borrowing_edits(descents: "Descents", entry: Entry, before: EntryContent) -> bool:
    """Stop following the source if the Entry's Form or Definitions were hand-edited since `before`, and say whether it stopped.

    Updating would undo a hand edit, so a hand edit means the Loanword goes its own way now.
    Take `before` with EntryContent.of(entry) just before editing. It's safe to call after editing any Entry.
    """
    etymon = followed_etymon(entry)
    if etymon is None or EntryContent.of(entry) == before:
        return False
    set_follows_source(descents, entry, etymon, False)
    return True

__all__ = ["follow_problem", "followed_etymon", "is_borrowing_out_of_date", "keep_borrowing_edits", "out_of_date_borrowings",
           "update_followed_borrowings", "followed_content", "set_follows_source"]
