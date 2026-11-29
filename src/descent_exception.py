# descent_exception.py
#
# Exceptions: hand edits to an inherited Entry, kept on a Descent link so they survive Recalculation.
# The Descent module makes, applies, and removes them. This module only holds what they are.
# NOTE: "Exception" here is the glossary term, not a Python error. The class is called EntryException so it doesn't hide the built-in.

from dataclasses import dataclass, replace

from lexicon import ConceptReference, Definition, Entry, Form

@dataclass(frozen=True)
class DefinitionContent:
    """What one Definition says, without its ID: its Glosses, technical terms, description, and Concept Reference."""
    glosses: tuple[str, ...]
    terms: tuple[str, ...] = ()
    description: str = ""
    concept_reference: ConceptReference | None = None

    @classmethod
    def of(cls, definition: Definition) -> "DefinitionContent":
        return cls(definition.glosses, definition.terms, definition.description, definition.concept_reference)

@dataclass(frozen=True)
class EntryContent:
    """The parts of an Entry that Recalculation makes and an Exception can keep: its Form and its Definitions, in order."""
    form: Form
    definitions: tuple[DefinitionContent, ...]

    @classmethod
    def of(cls, entry: Entry) -> "EntryContent":
        """What an Entry has now. Take one before editing an inherited Entry and hand it to Descents.keep_edits after."""
        return cls(entry.form, tuple(DefinitionContent.of(d) for d in entry.definitions))

@dataclass(frozen=True)
class EntryException:
    """An Exception: a hand edit to an inherited Entry, kept through Recalculation.

    It's attached to the Descent link that made the Entry, at the end of it or at one of its Intermediate Stages (`stage_id`).
    At the end, Recalculation runs the link's Changes and then puts it on.
    At a Stage, Recalculation runs the Changes before the Stage, puts the kept Form on there, and then runs the later Changes on it,
    so a kept Form is the Form at the Stage and can still change. Kept Definitions always go on at the end of the link, wherever it's attached,
    so a hand-written meaning is the one the Entry ends up with, even after a Semantic Change that comes after the Stage.
    It keeps the Form, the Definitions, or both. A part it doesn't keep (None) still comes from the parent Entry.
    It keeps its ID when it's edited again, and Descents is what makes, changes, and removes one.
    """
    id: int
    # The link it's on, and the inherited Entry in the daughter it keeps the edit for.
    descent_id: int
    entry_id: int
    form: Form | None = None
    definitions: tuple[DefinitionContent, ...] | None = None
    # The Intermediate Stage on the link it's attached at, or None for the end of the link.
    stage_id: int | None = None

    def __post_init__(self):
        if self.form is None and self.definitions is None:
            raise ValueError("An Exception has to keep the Form, the Definitions, or both")
        if self.definitions is not None and not self.definitions:
            raise ValueError("An Exception that keeps the Definitions needs at least one")

    @property
    def keeps_form(self) -> bool:
        return self.form is not None

    @property
    def keeps_definitions(self) -> bool:
        return self.definitions is not None

    @property
    def at_stage(self) -> bool:
        """Whether it's attached at an Intermediate Stage instead of the end of the link."""
        return self.stage_id is not None

    def apply(self, computed: EntryContent) -> EntryContent:
        """Put the hand edit on what the link's Changes made, keeping the parts it doesn't hold.

        A Form kept at a Stage was already put on partway along (see Descents.recalculate), so only the Definitions go on here.
        """
        form = computed.form if self.form is None or self.at_stage else self.form
        return EntryContent(form, computed.definitions if self.definitions is None else self.definitions)

    def _with(self, form: Form | None, definitions: tuple[DefinitionContent, ...] | None) -> "EntryException":
        return replace(self, form=form, definitions=definitions)

    def _at(self, stage_id: int | None) -> "EntryException":
        return replace(self, stage_id=stage_id)

__all__ = ["DefinitionContent", "EntryContent", "EntryException"]
