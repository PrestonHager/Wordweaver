# detach.py
#
# Detaching a daughter from one of its parents: the Descent link goes, with its Changes, Stages, and Exceptions,
# and the Entries that came down it become ordinary Entries you edit by hand (ADR 0001).
# Removing a parent Language detaches its daughters the same way, so both go through detach_link.
# The Grammar the link carried becomes the daughter's own too, and its Grammar Exceptions go with the link (ADR 0005).

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from carried_texts import release_link
from descent_exception import DefinitionContent, EntryContent, EntryException
from grammar import IrregularOrigin
from inherited_grammar import forget_origins
from lexicon import Definition, Entry, Etymon, EtymonKind, Form
from reanalysis import forget_made
from polysemy import forget_splits

if TYPE_CHECKING:
    from descent import Descent, Descents

@dataclass(frozen=True)
class DetachReport:
    """What detaching a daughter from a parent did.

    `ordinary` has the Entries that came down the link and are ordinary Entries now, in Lexicon order.
    `folded` has the ones among them whose Exception was folded into the Entry, and `irregular_forms` counts the
    Irregular Forms from Recalculation that are hand-made now. `changes` and `stages` count what was on the link.
    An Entry that still comes down another link stays inherited, so it's in none of these.
    """
    ordinary: tuple[Entry, ...] = ()
    folded: tuple[Entry, ...] = ()
    irregular_forms: int = 0
    changes: int = 0
    stages: int = 0

def detach_plan(descents: "Descents", descent: "Descent") -> DetachReport:
    """What detach_link would do to a link, without doing it, so the user can be asked first."""
    daughter = descents.daughter_of(descent)
    exceptions = {exception.entry_id for exception in descents.exceptions(descent)}
    ordinary = [entry for entry in daughter.lexicon
                if any(etymon.descent_id == descent.id for etymon in entry.etymons) and _other_link(descents, entry, descent) is None]
    irregular_forms = sum(1 for entry in ordinary for irregular in daughter.grammar.irregular_forms_of(entry)
                          if irregular.origin is IrregularOrigin.RECALCULATION)
    return DetachReport(tuple(ordinary), tuple(entry for entry in ordinary if entry.id in exceptions), irregular_forms,
                        len(descents.changes(descent)), len(descents.stages(descent)))

def detach_link(descents: "Descents", descent: "Descent") -> DetachReport:
    """Take a Descent link out of the Project, keeping every Form in the daughter, and say what that did.

    Each Entry that came down the link keeps its inherited Etymon, so you can still see where it came from,
    but the Etymon no longer names a link (it's detached), so Recalculation leaves the Entry alone from then on.
    - Its Exception, if it has one, is folded into it: the Form and Definitions the Exception keeps go onto the Entry.
    - Its Irregular Forms from Recalculation turn hand-made, so they stay.
    - A Form its Exception keeps at an Intermediate Stage goes on there, and the Changes after the Stage run on it, as in Recalculation.
    An Entry that still comes down another link stays inherited from that one. Its Exception moves there, at the end,
    unless that link already has one for it, since Exceptions go on the first inherited Etymon's link.
    A Form kept at a Stage is folded first, since the Stage is only on this link: it moves as the Form it gives at the end.
    A Form kept at the end goes, since with two links it was a pick between their Competing Forms, which there's no need for now.
    The link's Changes and Intermediate Stages go with it. The parent isn't touched.
    Entries the link's Changes made, like the Morphemes a Reanalysis split off, become the daughter's own, and words keep their breakdowns.
    If it's the link the daughter's Grammar comes down, the Grammar stays as it is now and becomes the daughter's own,
    and the link's Grammar Exceptions go too, since what they kept is in the Grammar already.
    The next link, if there is one, carries the Grammar from then on, fitting in around what the daughter has (see Descents.grammar_link).
    The daughter's copies of the parent's carried Texts become Texts of its own (see carried_texts.release_link).
    """
    report = detach_plan(descents, descent)
    daughter = descents.daughter_of(descent)
    lexicon = daughter.lexicon
    exceptions = {exception.entry_id: exception for exception in descents.exceptions(descent)}
    # First, the Entries that stay inherited down another link take the Exception along.
    for entry in lexicon:
        exception = exceptions.get(entry.id)
        other = _other_link(descents, entry, descent)
        if exception is None or other is None or entry.id in other._exceptions:
            continue
        # A Stage is only on this link, so a Form kept at one is folded: it moves as the Form it gives at the end of this link.
        # A Form kept at the end was a pick between the two links' Competing Forms, which there's no need for now, so it goes.
        form = _stage_form(descents, entry, exception)
        if form is not None or exception.definitions is not None:
            descents._move_exception(exception, other, stage_id=None, form=form)
    # Then the ordinary ones get their Exceptions folded in, and keep their Irregular Forms as hand-made ones.
    for entry in report.ordinary:
        exception = exceptions.get(entry.id)
        if exception is not None:
            content = exception.apply(EntryContent.of(entry))
            stage_form = _stage_form(descents, entry, exception)
            if stage_form is not None:
                content = EntryContent(stage_form, content.definitions)
            # The Lexicon copies from an Entry, so the kept content goes in a stand-in that's never added anywhere, as in Recalculation.
            source = Entry(entry.id, content.form, [_definition(d) for d in content.definitions])
            lexicon._copy_into(entry, source, content.form)
        for irregular in daughter.grammar.irregular_forms_of(entry):
            if irregular.origin is IrregularOrigin.RECALCULATION:
                irregular._origin = IrregularOrigin.HAND_MADE
    # Last, every Etymon down the link is detached, and the link goes, with its Changes, Stages, and Exceptions.
    for entry in lexicon:
        if any(etymon.descent_id == descent.id for etymon in entry.etymons):
            lexicon._set_etymons(entry, [_detached(etymon) if etymon.descent_id == descent.id else etymon for etymon in entry.etymons])
    forget_origins(daughter.grammar, descent.id)
    # The Morphemes the link's Changes made, like a Reanalysis's new parts, become the daughter's own too.
    forget_made(daughter, (change.id for change in descent._changes))
    # The Entries the link's splits made become the daughter's own too.
    forget_splits(daughter, (change.id for change in descent._changes))
    # The daughter's copies of the parent's carried Texts become its own, so they keep their Sentences.
    release_link(descents, descent)
    del descents._links[descent.id]
    return report

def _stage_form(descents: "Descents", entry: Entry, exception: EntryException) -> Form | None:
    # The Form a Form Exception at a Stage gives the Entry: the Changes before the Stage, the kept Form, then the ones after it,
    # which is what Recalculation would give it now. Exception.apply leaves it off, since Recalculation puts it on partway along.
    # None for one at the end, or when the parent Entry's gone, so there's nothing to run the Changes on and the Entry keeps its Form.
    if not exception.at_stage or exception.form is None:
        return None
    content = descents.recalculated(entry)
    return content.form if content is not None else None

def _other_link(descents: "Descents", entry: Entry, descent: "Descent") -> "Descent | None":
    # The first other link an Entry still comes down, which is the one it's inherited from once `descent` is gone.
    for etymon in entry.etymons:
        if etymon.kind is EtymonKind.INHERITED and etymon.descent_id is not None and etymon.descent_id != descent.id:
            other = descents.get(etymon.descent_id)
            if other is not None:
                return other
    return None

def _detached(etymon: Etymon) -> Etymon:
    # An inherited Etymon whose link is gone. It still says the Entry was inherited, but not down any link.
    assert etymon.kind is EtymonKind.INHERITED
    return replace(etymon, descent_id=None)

def _definition(content: DefinitionContent) -> Definition:
    return Definition(0, content.glosses, content.terms, content.description, content.concept_reference)

__all__ = ["DetachReport", "detach_link", "detach_plan"]
