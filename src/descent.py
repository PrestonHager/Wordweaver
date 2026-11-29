# descent.py
#
# The Descent module: the links from parent Languages to their daughters, the ordered Language Changes on each link,
# and Recalculating a daughter from its parents through them (ADR 0001).
# Exceptions, hand edits to inherited Entries, are kept at the end of a link or at one of its Stages (descent_exception.py),
# and Intermediate Stages mark named points along a link's Changes (intermediate_stage.py).
# A daughter's first link also carries its Grammar (inherited_grammar.py, ADR 0005), and Grammar Exceptions keep hand edits to it (grammar_exception.py).

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from types import EllipsisType
from typing import TYPE_CHECKING

from analogy import Analogy, InflectionClassMerge, check_merge
from carried_texts import carry_texts
from category_change import CategoryChange, CategoryEdit, read_category_notation
from competing_forms import CompetingForm, SharedAncestors, ancestor_ids, competing_forms, has_competing_forms, is_unpicked
from descent_exception import DefinitionContent, EntryContent, EntryException
from descent_fingerprint import fingerprint
from detach import DetachReport, detach_link, detach_plan
import follow_source
from fusion import FusedAffix, FusionChange, fusion_candidates, fusion_problem
from grammar import GrammarOrigin, InflectionClass, IrregularForm
from grammar_draft import GrammarDraft, RuleDraft
from grammaticalization import GrammaticalizationChange, GrammaticalizationEdit, read_grammaticalization_notation, renewed_cells
from grammar_exception import KEPT_PARTS, SETTINGS, GrammarContent, GrammarException, GrammarRecordKind
from inherited_grammar import (CarriedGrammar, ExceptionKey, GrammarChanges, GrammarRecord, carry_grammar_down, computed_contents, forget_origins,
                               snapshot_key)
from inherited_paradigms import carry_grammar, recalculate_irregular_forms
from leveling import DESCRIPTION as LEVELING_DESCRIPTION, NAME as LEVELING_NAME, Leveling, cell_evolver, clear_hand_made, leveled_of
from intermediate_stage import IntermediateStage, check_stage_name
from language_change import REGULAR, ChangeKind, ChangeProblem, Draft, LanguageChange, LanguageDraft, Scope
from lexicon import ConceptReference, Definition, Entry, Etymon, EtymonKind, Form
from semantic_change import SemanticChange, SemanticKind, check_semantic, new_definition
from sound_change import SoundChange, SoundRule, parse_notation
from loanwords import adapt
from reanalysis import ReanalysedPart, ReanalysisChange, carry_breakdowns, default_parts, recalculate_made_morphemes
from polysemy import MERGER_NAME, SPLIT_NAME, SemanticMerger, SemanticSplit, check_merger, evolve_part, kind_description, recalculate_split_entries

# The Project module imports this one, so we only import the Language back for type checking.
if TYPE_CHECKING:
    from texts import Sentence, Text
    from wordweaver_project import Language

class Descent:
    """The link from a parent Language to a daughter Language that evolved from it.

    It holds an ordered list of Language Changes, which Recalculation runs on the parent Language, in order.
    It starts with none, so Recalculating copies the parent's Entries as they are, and a daughter's first link copies the parent's Grammar too.
    It can also have Intermediate Stages, named points between its Changes.
    Descents edits the Changes and Stages, since it can check them against the parent.
    """

    def __init__(self, id: int, parent_id: int, daughter_id: int):
        # Links are made by Descents.link, which hands out the ID.
        self._id = id
        self._parent_id = parent_id
        self._daughter_id = daughter_id
        # Every Change on the link, in order, even ones that stopped counting. Descents.changes leaves those out.
        self._changes: list[LanguageChange] = []
        # The fingerprint of what the link read at its last Recalculation (see descent_fingerprint.py), or None if it's never run.
        self._fingerprint: bytes | None = None
        # The Exceptions kept at the end of the link, by the ID of the inherited Entry each one is for.
        self._exceptions: dict[int, EntryException] = {}
        # Its Intermediate Stages, kept in position order. Descents.stages gives them.
        self._stages: list[IntermediateStage] = []
        # The Grammar Exceptions kept at the end of the link, by the kind and key of the computed record each one is for.
        # Only a daughter's first link carries its Grammar, so only that one's are used.
        self._grammar_exceptions: dict[ExceptionKey, GrammarException] = {}
        # Whether the link has carried the Grammar into the daughter at a Recalculation yet. The first time it does,
        # it fits in around what the daughter already has (see inherited_grammar.carry_grammar_down). Links from old files haven't.
        self._grammar_carried = False

    @property
    def id(self) -> int:
        return self._id

    @property
    def fingerprint(self) -> bytes | None:
        """The fingerprint of the parent's Entries and the link's Changes at the last Recalculation, or None if it's never been Recalculated.

        Descents.is_link_out_of_date compares it with the fingerprint they have now.
        """
        return self._fingerprint

    @property
    def parent_id(self) -> int:
        """The ID of the parent Language. Descents.parent_of gives the Language."""
        return self._parent_id

    @property
    def daughter_id(self) -> int:
        """The ID of the daughter Language. Descents.daughter_of gives the Language."""
        return self._daughter_id

    def __repr__(self) -> str:
        return f"<Descent {self.id}: {self.parent_id} > {self.daughter_id}>"

@dataclass(frozen=True)
class RecalculationReport:
    """What one Recalculation did to a daughter's Lexicon and Grammar.

    `added` has the inherited Entries that are new, `changed` the ones whose Form, Definitions, Etymons, or Grammar changed,
    and `removed` the ones taken out because the parent Entry they came from is gone.
    The `irregular_` lists are the same for the Irregular Forms Recalculation made from evolved Paradigm cells (ADR 0002),
    and the `grammar_` lists for the inherited Grammar records, like Values and Inflection rules (ADR 0005).
    `grammar_settings_changed` says whether the Word Order or Morphological Type changed.
    Each list is in the order Recalculation got to them. `old_form` gives a changed Entry's Form from before.
    """
    added: tuple[Entry, ...] = ()
    changed: tuple[Entry, ...] = ()
    removed: tuple[Entry, ...] = ()
    irregular_added: tuple[IrregularForm, ...] = ()
    irregular_changed: tuple[IrregularForm, ...] = ()
    irregular_removed: tuple[IrregularForm, ...] = ()
    # What the Changes couldn't do, like Forms they couldn't split into syllables, so the user can be told instead of them being skipped quietly.
    problems: tuple[ChangeProblem, ...] = ()
    # Each changed Entry's Form from before Recalculation, by Entry ID.
    old_forms: Mapping[int, Form] = field(default_factory=dict, compare=False, repr=False)
    # The inherited Entries whose parents give them different Forms, with none picked yet (see Descents.unpicked_entries).
    competing: tuple[Entry, ...] = ()
    grammar_added: tuple[GrammarRecord, ...] = ()
    grammar_changed: tuple[GrammarRecord, ...] = ()
    grammar_removed: tuple[GrammarRecord, ...] = ()
    grammar_settings_changed: tuple[GrammarRecordKind, ...] = ()
    # The changed Entries whose Definitions changed, like after a Semantic Change, and what their Definitions said before, by Entry ID.
    definitions_changed: tuple[Entry, ...] = ()
    old_definitions: Mapping[int, tuple[DefinitionContent, ...]] = field(default_factory=dict, compare=False, repr=False)
    # The daughter's copies of carried Texts that were made, rebuilt with changes, or made its own (see carried_texts.carry_texts).
    texts: "tuple[Text, ...]" = ()
    # The ones of those whose Sentences a Word Order Shift put in a different order from the parent's.
    texts_reordered: "tuple[Text, ...]" = ()
    # The carried Sentences a Word Order Shift couldn't reorder, since it couldn't find their subject, verb, and object,
    # so they kept the parent's order. Like `competing`, they're listed every time, even when nothing changed.
    sentences_unordered: "tuple[Sentence, ...]" = ()
    # The carried Sentences with a word a Grammatical Change left flagged, since the app couldn't map it, like a Grammaticalization's
    # source word next to a word that already marks its Category (see carried_texts.follow_grammaticalizations). Listed every time too.
    sentences_unmapped: "tuple[Sentence, ...]" = ()
    # The words whose Morpheme breakdown changed, like one a Reanalysis redrew, with each one's Morpheme IDs from before, by Entry ID.
    # Added Entries aren't in it. See old_breakdown.
    breakdowns: tuple[Entry, ...] = ()
    old_breakdowns: Mapping[int, tuple[int, ...]] = field(default_factory=dict, compare=False, repr=False)

    def old_form(self, entry: Entry) -> Form | None:
        """The Form an Entry had before Recalculation: a changed Entry's old Form, or a removed Entry's last one. None for an added Entry."""
        if entry in self.removed:
            return entry.form
        return self.old_forms.get(entry.id)

    def old_breakdown(self, entry: Entry) -> tuple[int, ...] | None:
        """The Morpheme IDs a word was built from before Recalculation, if its breakdown changed, or None. Its new ones are entry.morpheme_ids."""
        return self.old_breakdowns.get(entry.id)

    def new_form(self, entry: Entry) -> Form | None:
        """The Form an Entry has after Recalculation, or None for a removed Entry."""
        return None if entry in self.removed else entry.form

    @property
    def is_empty(self) -> bool:
        """Whether the daughter was already up to date, so nothing changed."""
        return not (self.added or self.changed or self.removed or self.irregular_added or self.irregular_changed or self.irregular_removed
                    or self.grammar_added or self.grammar_changed or self.grammar_removed or self.grammar_settings_changed
                    or self.texts)

@dataclass(frozen=True)
class PreviewRow:
    """One parent Entry a previewed Change would change: what the link makes of its Form without the Change, and with it.

    `problem` says why the previewed Change would skip the Form, like one it can't split into syllables (#77).
    A row with a problem is listed even when its Form doesn't change, so a skipped Form isn't hidden.
    `before_definitions` and `after_definitions` are what the link makes of its Definitions, which a Semantic Change changes.
    """
    entry: Entry
    before: Form
    after: Form
    problem: str | None = None
    before_definitions: tuple[DefinitionContent, ...] = ()
    after_definitions: tuple[DefinitionContent, ...] = ()

    @property
    def form_changed(self) -> bool:
        return self.before != self.after

    @property
    def definitions_changed(self) -> bool:
        return self.before_definitions != self.after_definitions

@dataclass(frozen=True)
class TraceStep:
    """One enabled Change in a Trace, and the Form just before and just after it ran.

    `problem` says why the Change skipped the Form, like one it couldn't split into syllables, or is None if it didn't.
    `before_definitions` and `after_definitions` are the Definitions just before and after, which a Semantic Change changes.
    """
    change: LanguageChange
    before: Form
    after: Form
    problem: str | None = None
    before_definitions: tuple[DefinitionContent, ...] = ()
    after_definitions: tuple[DefinitionContent, ...] = ()

    @property
    def changed(self) -> bool:
        """Whether this Change did anything to the Form or the Definitions."""
        return self.before != self.after or self.definitions_changed

    @property
    def definitions_changed(self) -> bool:
        return self.before_definitions != self.after_definitions

@dataclass(frozen=True)
class ExceptionStep:
    """Where a Trace puts the inherited Entry's kept Form on: its Exception, the Stage it's at (None for the end of the link),
    how many of the Trace's steps come before it, and the Form just before and just after."""
    exception: EntryException
    stage: IntermediateStage | None
    index: int
    before: Form
    after: Form

@dataclass(frozen=True)
class Trace:
    """One parent Entry's history along a Descent link: its Form to start with, then a step for each enabled Change, in order.

    `exception` is where the inherited Entry's Exception puts its kept Form on, if it keeps one. The steps after it run on that Form.
    """
    entry: Entry
    start: Form
    steps: tuple[TraceStep, ...] = ()
    exception: ExceptionStep | None = None

    @property
    def problems(self) -> list[str]:
        """Why Changes skipped the Form along the way, in order, the same as Recalculation reports them."""
        return [step.problem for step in self.steps if step.problem is not None]

    @property
    def end(self) -> Form:
        """The Form after every step, which is what Recalculation gives the inherited Entry."""
        if self.exception is not None and self.exception.index == len(self.steps):
            return self.exception.after
        return self.steps[-1].after if self.steps else self.start

    @property
    def start_definitions(self) -> tuple[DefinitionContent, ...]:
        """The parent Entry's Definitions."""
        return tuple(DefinitionContent.of(d) for d in self.entry.definitions)

    @property
    def end_definitions(self) -> tuple[DefinitionContent, ...]:
        """The Definitions after every step, before any Exception, which keeps its Definitions on top at the end of the link."""
        return self.steps[-1].after_definitions if self.steps else self.start_definitions

class Descents:
    """Every Descent link in a Project, and Recalculation along them.

    A Language can have any number of parents and daughters, but no Language can descend from itself, even through others.
    A daughter only changes when it's Recalculated, never when its parents are edited (ADR 0001).
    """

    def __init__(self, languages: Callable[[], "list[Language]"], new_id: Callable[[], int]):
        """
        :param languages: Callable[[], list[Language]]: Gives the Project's Languages, so links can be checked and followed.
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        """
        self._languages = languages
        self._new_id = new_id
        self._links: dict[int, Descent] = {}

    def link(self, parent: "Language", daughter: "Language") -> Descent:
        """Say `daughter` descends from `parent`. The daughter's Lexicon doesn't change until it's Recalculated.

        :raises ValueError: If either Language isn't in the Project, they're the same Language, the link is already there,
            or the parent already descends from the daughter, which would make a loop.
        """
        problem = self._link_problem(parent, daughter)
        if problem is not None:
            raise ValueError(problem)
        descent = Descent(self._new_id(), parent.id, daughter.id)
        self._links[descent.id] = descent
        return descent

    def can_link(self, parent: "Language", daughter: "Language") -> bool:
        """Whether `link` would accept this parent and daughter."""
        return self._link_problem(parent, daughter) is None

    def fingerprint(self, descent: Descent) -> bytes:
        """The fingerprint of everything the link's Recalculation would read now. See descent_fingerprint.link_inputs.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        return fingerprint(self, descent)

    def is_link_out_of_date(self, descent: Descent) -> bool:
        """Whether the parent's Entries or the link's Changes changed since the link was last Recalculated, or it never has been.

        :raises ValueError: If the link isn't in this Project.
        """
        return descent.fingerprint != self.fingerprint(descent)

    def out_of_date_links(self, daughter: "Language") -> list[Descent]:
        """The links into a daughter that changed since it was last Recalculated, oldest first."""
        return [descent for descent in self.links_into(daughter) if self.is_link_out_of_date(descent)]

    def is_out_of_date(self, language: "Language") -> bool:
        """Whether a Language should be Recalculated, since a parent's Entries or the Changes on a link into it changed since the last time,
        or a Loanword in it follows a source that changed (see out_of_date_borrowings).

        A Language with no parents and no followed Loanwords is never out of date. Nothing changes until it's Recalculated (ADR 0001).
        """
        return any(self.is_link_out_of_date(descent) for descent in self.links_into(language)) or bool(self.out_of_date_borrowings(language))

    def possible_parents(self, daughter: "Language") -> "list[Language]":
        """Every Language that could be linked as another parent of `daughter`, in Project order."""
        return [language for language in self._languages() if self.can_link(language, daughter)]

    def get(self, id: int) -> Descent | None:
        return self._links.get(id)

    def links_into(self, daughter: "Language") -> list[Descent]:
        """The links from each of a Language's parents, oldest first."""
        return [descent for descent in self._links.values() if descent.daughter_id == daughter.id]

    def links_from(self, parent: "Language") -> list[Descent]:
        """The links to each of a Language's daughters, oldest first."""
        return [descent for descent in self._links.values() if descent.parent_id == parent.id]

    def parent_of(self, descent: Descent) -> "Language":
        return self._language(descent.parent_id)

    def daughter_of(self, descent: Descent) -> "Language":
        return self._language(descent.daughter_id)

    def parents(self, language: "Language") -> "list[Language]":
        """The Languages this one descends from directly, in the order they were linked."""
        return [self.parent_of(descent) for descent in self.links_into(language)]

    def daughters(self, language: "Language") -> "list[Language]":
        """The Languages that descend from this one directly, in the order they were linked."""
        return [self.daughter_of(descent) for descent in self.links_from(language)]

    def ancestors(self, language: "Language") -> "list[Language]":
        """Every Language this one descends from, through any number of links, nearest first."""
        found: list[int] = []
        queue = [language.id]
        while queue:
            current = queue.pop(0)
            for descent in self._links.values():
                if descent.daughter_id == current and descent.parent_id not in found:
                    found.append(descent.parent_id)
                    queue.append(descent.parent_id)
        return [self._language(id) for id in found if id != language.id]

    def changes(self, descent: Descent) -> list[LanguageChange]:
        """The link's Language Changes, in the order they run. Ones that stopped counting are left out (see LanguageChange.is_live_in)."""
        parent = self.parent_of(descent)
        return [change for change in descent._changes if change.is_live_in(parent)]

    def descent_of(self, change: LanguageChange) -> Descent:
        """The link a Change is on.

        :raises ValueError: If the Change isn't on any link in this Project.
        """
        for descent in self._links.values():
            if any(c is change for c in descent._changes):
                return descent
        raise ValueError(f"Change {change.id} isn't on a Descent link in this Project")

    def read_notation(self, descent: Descent, notation: str) -> SoundRule:
        """Read Sound Change notation for a link without adding it, so you can check it as it's typed.

        Its Phoneme Classes are the parent's. See sound_change.parse_notation for how to write it.

        :raises NotationError: If the notation can't be read. The message says what's wrong.
        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        parent = self.parent_of(descent)
        return parse_notation(notation, parent.inventory.symbols, parent.classes, parent.name, parent.phonotactics)

    def add_sound_change(self, descent: Descent, notation: str, name: str="", description: str="", index: int | None=None) -> SoundChange:
        """Add a Sound Change to a link, written like p > b / V_V. It goes on the end, or at `index` in the order.

        The daughter doesn't change until it's Recalculated.

        :raises NotationError: If the notation can't be read. Nothing's added then.
        :raises ValueError: If the link isn't in this Project.
        """
        change = SoundChange(self._new_id(), self.read_notation(descent, notation), name, description)
        self._insert(descent, change, index)
        return change

    def add_leveling(self, descent: Descent, name: str=LEVELING_NAME, description: str=LEVELING_DESCRIPTION, index: int | None=None,
                     scope: Scope | None=None) -> Leveling:
        """Add a Leveling to a link, which makes the Irregular Forms that Recalculation made regular again (see leveling.py).

        It goes on the end, or at `index` in the order, and only levels what the Changes before it made irregular.
        Give it a Scope here or with set_scope. The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the link isn't in this Project, or the Scope points at something that isn't the parent's (see set_scope).
        """
        self._check_descent(descent)
        change = Leveling(self._new_id(), name, description)
        self._insert(descent, change, index)
        if scope is not None:
            try:
                self.set_scope(change, scope)
            except ValueError:
                self.remove_change(change)
                raise
        return change

    def set_notation(self, change: SoundChange, notation: str):
        """Rewrite a Sound Change's notation. It keeps its ID, place, name, description, and enabled flag.

        :raises NotationError: If the notation can't be read. The Change stays as it was then.
        :raises ValueError: If the Change isn't on a link in this Project.
        """
        change._rule = self.read_notation(self.descent_of(change), notation)

    # Analogy and Inflection Class Merge (analogy.py).

    def add_analogy(self, descent: Descent, model: InflectionClass, name: str="", description: str="", index: int | None=None,
                    scope: Scope | None=None) -> Analogy:
        """Add an Analogy to a link: the Entries in its Scope move into the parent's `model` Class and inflect by its rules.

        It goes on the end, or at `index` in the order. It starts Regular, so it takes every Entry of the model's Part of Speech,
        unless `scope` is given (see set_scope). The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the link isn't in this Project, or the Class or Scope isn't the parent's.
        """
        self._check_class(descent, model)
        change = Analogy(self._new_id(), model, name, description)
        self._insert(descent, change, index)
        if scope is not None:
            self.set_scope(change, scope)
        return change

    def set_analogy_model(self, change: Analogy, model: InflectionClass):
        """Give an Analogy another model Class. It keeps its ID, place, name, description, Scope, and enabled flag.

        :raises ValueError: If the Change isn't on a link in this Project, or the Class isn't its parent's.
        """
        self._check_class(self.descent_of(change), model)
        change._model = model

    def add_class_merge(self, descent: Descent, merged: InflectionClass, into: InflectionClass, name: str="", description: str="",
                        index: int | None=None) -> InflectionClassMerge:
        """Add an Inflection Class Merge to a link: the parent's `merged` Class falls together with `into`, which its Entries move into.

        It goes on the end, or at `index` in the order. The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the link isn't in this Project, a Class isn't the parent's, or they can't merge (see analogy.check_merge).
        """
        self._check_class(descent, merged)
        self._check_class(descent, into)
        change = InflectionClassMerge(self._new_id(), merged, into, name, description)
        self._insert(descent, change, index)
        return change

    def set_class_merge(self, change: InflectionClassMerge, merged: InflectionClass, into: InflectionClass):
        """Change which Classes a merge merges. It keeps its ID, place, name, description, and enabled flag.

        :raises ValueError: If the Change isn't on a link in this Project, a Class isn't its parent's, or they can't merge.
        """
        descent = self.descent_of(change)
        self._check_class(descent, merged)
        self._check_class(descent, into)
        check_merge(merged, into)
        change._merged, change._into = merged, into

    def _check_class(self, descent: Descent, inflection_class: InflectionClass):
        parent = self.parent_of(descent)
        if parent.grammar.get_inflection_class(inflection_class.id) is not inflection_class:
            raise ValueError(f"A Change can only name {parent.name}'s Inflection Classes")

    # Category Changes (#118): adding or removing a Grammatical Category or a Value. See category_change.py for the notation.

    def read_category_notation(self, descent: Descent, notation: str, index: int | None=None) -> CategoryEdit:
        """Read Category Change notation, like +Value Number: dual (DU), for the place `index` in a link's order, or the end, without adding it.

        Names are read against the Grammar just before that place, so it can name a Value an earlier Change adds.

        :raises NotationError: If the notation can't be read, or names something that isn't there by then. The message says what's wrong.
        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        return read_category_notation(notation, self.evolve_language(descent, until=index).grammar, self.parent_of(descent).grammar)

    def add_category_change(self, descent: Descent, notation: str | CategoryEdit, name: str="", description: str="",
                            index: int | None=None) -> CategoryChange:
        """Add a Change that adds or removes a Grammatical Category or Value, from its notation or a CategoryEdit, on the end or at `index`.

        Only a daughter's first link carries its Grammar (see grammar_link), so on any other link it does nothing to the daughter.
        The daughter doesn't change until it's Recalculated.

        :raises NotationError: If the notation can't be read there. Nothing's added then.
        :raises ValueError: If the link isn't in this Project.
        """
        edit = self.read_category_notation(descent, notation, index) if isinstance(notation, str) else notation
        change = CategoryChange(self._new_id(), edit, name, description)
        self._insert(descent, change, index)
        return change

    def set_category_notation(self, change: CategoryChange, notation: str | CategoryEdit):
        """Rewrite a Category Change, read at its place in the order. It keeps its ID, place, name, description, and enabled flag.

        :raises NotationError: If the notation can't be read there. The Change stays as it was then.
        :raises ValueError: If the Change isn't on a link in this Project.
        """
        descent = self.descent_of(change)
        if isinstance(notation, str):
            live = self.changes(descent)
            notation = self.read_category_notation(descent, notation, live.index(change) if change in live else None)
        change.edit = notation

    # Grammaticalization (#119): a word becomes an Affix. See grammaticalization.py for the notation.

    def read_grammaticalization_notation(self, descent: Descent, notation: str, index: int | None=None) -> GrammaticalizationEdit:
        """Read Grammaticalization notation, like Grammaticalize ɡoɪŋ > suffix = Tense: future, for the place `index` in a link's order, or the end.

        The word is one of the parent's Entries, and names are read against the Grammar just before that place. Nothing's added.

        :raises NotationError: If the notation can't be read, or names something that isn't there by then. The message says what's wrong.
        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        return read_grammaticalization_notation(notation, self.evolve_language(descent, until=index).grammar, self.parent_of(descent))

    def add_grammaticalization(self, descent: Descent, notation: str | GrammaticalizationEdit, name: str="", description: str="",
                               index: int | None=None) -> GrammaticalizationChange:
        """Add a Change that turns one of the parent's words into an Affix, from its notation or a GrammaticalizationEdit, on the end or at `index`.

        The daughter gets the Affix on any link, but only its first link carries the Grammar (see grammar_link), so only there does a rule attach it.
        The daughter doesn't change until it's Recalculated.

        :raises NotationError: If the notation can't be read there. Nothing's added then.
        :raises ValueError: If the link isn't in this Project, or the edit's word isn't the parent's.
        """
        edit = self.read_grammaticalization_notation(descent, notation, index) if isinstance(notation, str) else notation
        if edit.source not in self.parent_of(descent).lexicon:
            raise ValueError(f"A Grammaticalization can only turn one of {self.parent_of(descent).name}'s words into an Affix")
        change = GrammaticalizationChange(self._new_id(), edit, name, description)
        self._insert(descent, change, index)
        return change

    def set_grammaticalization_notation(self, change: GrammaticalizationChange, notation: str | GrammaticalizationEdit):
        """Rewrite a Grammaticalization, read at its place in the order. It keeps its ID, place, name, description, and enabled flag.

        :raises NotationError: If the notation can't be read there. The Change stays as it was then.
        :raises ValueError: If the Change isn't on a link in this Project, or the edit's word isn't the parent's.
        """
        descent = self.descent_of(change)
        if isinstance(notation, str):
            live = self.changes(descent)
            notation = self.read_grammaticalization_notation(descent, notation, live.index(change) if change in live else None)
        if notation.source not in self.parent_of(descent).lexicon:
            raise ValueError(f"A Grammaticalization can only turn one of {self.parent_of(descent).name}'s words into an Affix")
        change.edit = notation

    def grammaticalized(self, daughter: "Language") -> "list[tuple[GrammaticalizationChange, Entry | None, Entry]]":
        """Each Grammaticalization on the links into a daughter that made an Affix there at the last Recalculation, in Lexicon order,
        with the daughter's Entry inherited from the word (None if it has none) and the Affix Entry made from it.

        :raises ValueError: If the Language isn't in the Project.
        """
        self._check(daughter)
        found: list[tuple[GrammaticalizationChange, Entry | None, Entry]] = []
        for entry in daughter.lexicon:
            change = self.made_by(entry)
            if isinstance(change, GrammaticalizationChange) and entry.made_by == change.made_by:
                words = self._entries_down(self.descent_of(change))
                found.append((change, words.get(change.source.id), entry))
        return found

    def preview_grammar(self, descent: Descent, candidate: LanguageChange, index: int | None=None) -> tuple[LanguageDraft, LanguageDraft]:
        """The whole Language just before `index` in a link's order (or at the end), and what `candidate` makes of it, even if it's turned off.

        This is how a Change that only changes the Grammar is previewed, since preview_change only looks at Entries' Forms. Nothing changes.

        :raises ValueError: If the link isn't in this Project.
        """
        before = self.evolve_language(descent, until=index)
        return before, candidate.run_language(before)

    # Reanalysis (#122): redrawing a parent word's Morpheme boundaries. See reanalysis.py.

    def add_reanalysis(self, descent: Descent, entry: Entry, boundaries: Iterable[int], parts: Iterable[ReanalysedPart] | None=None,
                       name: str="", description: str="", index: int | None=None) -> ReanalysisChange:
        """Add a Reanalysis to a link: it redraws the Morpheme boundaries of one of the parent's words (see reanalysis.py).

        The boundaries are counted in Phonemes along the word's Form where the Change goes, which is what the link's Changes before it make
        of it (reanalysis_form gives it). There's one part for each piece between them. Without `parts`, each piece keeps the old Morpheme
        it lines up with, or becomes a new one (see reanalysis.default_parts). It goes on the end, or at `index` in the order.
        The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the link isn't in this Project, the Entry isn't one of the parent's words, the boundaries don't fit,
            or a part keeps a Morpheme that isn't one of the parent's Roots or Affixes. Nothing's added then.
        """
        form = self.reanalysis_form(descent, entry, index)
        change = ReanalysisChange(self._new_id(), entry.id, form, boundaries, self._reanalysed_parts(descent, entry, form, boundaries, parts),
                                  name, description)
        self._insert(descent, change, index)
        return change

    def set_reanalysis(self, change: ReanalysisChange, boundaries: Iterable[int], parts: Iterable[ReanalysedPart] | None=None,
                       entry: Entry | None=None):
        """Draw a Reanalysis's boundaries again, on its word's Form where it is now, or on another word's. See add_reanalysis.

        It keeps its ID, place, name, description, Scope, and enabled flag. A new Morpheme it made before keeps its ID if it's still at the
        same place among the parts.

        :raises ValueError: If the Change isn't on a link in this Project, or the new boundaries or parts don't fit. It stays as it was then.
        """
        descent = self.descent_of(change)
        parent = self.parent_of(descent)
        word = entry if entry is not None else parent.lexicon.get(change.entry_id)
        if word is None:
            raise ValueError(f"The word Reanalysis {change.id} redraws isn't in {parent.name}'s Lexicon any more, so pick another")
        live = self.changes(descent)
        form = self.reanalysis_form(descent, word, live.index(change) if change in live else None)
        boundaries = tuple(boundaries)
        new = ReanalysisChange(change.id, word.id, form, boundaries, self._reanalysed_parts(descent, word, form, boundaries, parts))
        change._entry_id, change._form, change._boundaries, change._parts = new.entry_id, new.form, new.boundaries, new.parts

    def reanalysis_form(self, descent: Descent, entry: Entry, index: int | None=None) -> Form:
        """A parent word's Form where a Reanalysis at `index` would go (the end with None): what the enabled Changes before it make of it.

        :raises ValueError: If the link isn't in this Project, or the Entry isn't one of the parent's words.
        """
        parent = self.parent_of(descent)
        if parent.lexicon.get(entry.id) is not entry:
            raise ValueError(f"/{entry.form}/ isn't in {parent.name}'s Lexicon, so a Reanalysis on this link can't redraw it")
        if not entry.is_word:
            raise ValueError(f"/{entry.form}/ is a {entry.morpheme_role}, so it has no breakdown to redraw. Pick a word")
        return self.evolve(descent, entry, until=index).form

    def _reanalysed_parts(self, descent: Descent, entry: Entry, form: Form, boundaries: Iterable[int], parts: Iterable[ReanalysedPart] | None
                          ) -> list[ReanalysedPart]:
        # The parts of a Reanalysis, checked against the parent, or the default ones.
        parent = self.parent_of(descent)
        boundaries = tuple(boundaries)
        if parts is None:
            return default_parts(parent.lexicon, entry, form, boundaries)
        parts = list(parts)
        for part in parts:
            morpheme = parent.lexicon.get(part.morpheme_id) if part.morpheme_id is not None else None
            if part.morpheme_id is not None and (morpheme is None or not morpheme.is_morpheme):
                raise ValueError(f"A part can only keep one of {parent.name}'s Roots or Affixes")
        return parts
    def add_semantic_change(self, descent: Descent, kind: SemanticKind, glosses: Iterable[str], terms: Iterable[str]=(), description: str="",
                            position: int=0, keeps_concept_reference: bool=False, concept_reference: ConceptReference | None=None,
                            name: str | None=None, about: str | None=None, index: int | None=None) -> SemanticChange:
        """Add a Semantic Change to a link: the Entries in its Scope get a new Definition, written in your words. See SemanticChange.

        `glosses`, `terms`, and `description` are the new Definition, and `position` picks which of each Entry's Definitions it replaces,
        counting from 0. Its Concept Reference is `concept_reference`, so it's cleared unless you link one, or keep the old one with
        `keeps_concept_reference`. The Change is named for its kind with the kind's plain description unless `name` and `about` say otherwise,
        and starts Regular, so pick a Scope with set_scope. It goes on the end, or at `index` in the order.
        The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the link isn't in this Project, there's no Gloss, the position is negative,
            or it both keeps the old Concept Reference and links a new one. Nothing's added then.
        """
        self._check_descent(descent)
        definition = new_definition(glosses, terms, description, concept_reference)
        check_semantic(kind, definition, position, keeps_concept_reference)
        change = SemanticChange(self._new_id(), kind, definition, position, keeps_concept_reference,
                                kind.title if name is None else name, kind.description if about is None else about)
        self._insert(descent, change, index)
        return change

    def set_semantic(self, change: SemanticChange, kind: SemanticKind | None=None, glosses: Iterable[str] | None=None, terms: Iterable[str] | None=None,
                     description: str | None=None, position: int | None=None, keeps_concept_reference: bool | None=None,
                     concept_reference: "ConceptReference | None | EllipsisType"=...):
        """Change a Semantic Change's kind or new Definition. Anything left out stays the same, and it keeps its ID, place, name, and Scope.

        A name and description that were the old kind's own follow the new kind, so they don't go on teaching the wrong term.

        :raises ValueError: If the Change isn't on a link in this Project, or what it would become is wrong, the same as add_semantic_change.
            It stays as it was then.
        """
        self.descent_of(change)
        old = change.definition
        definition = new_definition(old.glosses if glosses is None else glosses, old.terms if terms is None else terms,
                                    old.description if description is None else description,
                                    old.concept_reference if concept_reference is ... else concept_reference)  # pyright: ignore[reportArgumentType]  ... is ruled out.
        new_kind = change.semantic_kind if kind is None else kind
        new_position = change.position if position is None else position
        keeps = change.keeps_concept_reference if keeps_concept_reference is None else keeps_concept_reference
        if keeps and concept_reference is ...:
            # Keeping the old one replaces a new one, so it's one or the other.
            definition = replace(definition, concept_reference=None)
        check_semantic(new_kind, definition, new_position, keeps)
        if new_kind is not change.semantic_kind:
            if change.name == change.semantic_kind.title:
                change.name = new_kind.title
            if change.description == change.semantic_kind.description:
                change.description = new_kind.description
        change._semantic_kind = new_kind
        change._definition = definition
        change._position = new_position
        change._keeps_concept_reference = keeps

    def add_split(self, descent: Descent, entry: Entry, groups: Iterable[Iterable[int]], name: str | None=None, about: str | None=None,
                  index: int | None=None) -> SemanticSplit:
        """Add a split to a link: one of the parent's Polysemous Entries becomes several Entries in the daughter. See polysemy.SemanticSplit.

        `groups` are the Definitions each new Entry takes, by position from 0, among the ones the Entry has where the Change goes
        (split_definitions gives them). The Entry keeps its ID and the rest. It's named Semantic split with its plain description unless
        `name` and `about` say otherwise, and goes on the end, or at `index` in the order. The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the link isn't in this Project, the Entry isn't one of the parent's, or the groups don't fit its Definitions there.
            Nothing's added then.
        """
        change = SemanticSplit(self._new_id(), entry.id, groups, SPLIT_NAME if name is None else name,
                               kind_description(ChangeKind.SEMANTIC_SPLIT) if about is None else about)
        self.check_split(descent, entry, change, index)
        self._insert(descent, change, index)
        return change

    def set_split(self, change: SemanticSplit, groups: Iterable[Iterable[int]], entry: Entry | None=None):
        """Change which Definitions a split takes into new Entries, or which Entry it splits. It keeps its ID, place, name, and Scope.

        A new Entry it made before keeps its ID if its group is still there, counted in order.

        :raises ValueError: If the Change isn't on a link in this Project, or the groups don't fit, as in add_split. It stays as it was then.
        """
        descent = self.descent_of(change)
        word = entry if entry is not None else self.parent_of(descent).lexicon.get(change.entry_id)
        if word is None:
            raise ValueError(f"The Entry split {change.id} splits isn't in {self.parent_of(descent).name}'s Lexicon any more, so pick another")
        new = SemanticSplit(change.id, word.id, groups)
        live = self.changes(descent)
        self.check_split(descent, word, new, live.index(change) if change in live else None)
        change._entry_id, change._groups = new.entry_id, new.groups

    def split_definitions(self, descent: Descent, entry: Entry, index: int | None=None) -> tuple[DefinitionContent, ...]:
        """A parent Entry's Definitions where a split at `index` would go (the end with None): what the enabled Changes before it make of them.

        :raises ValueError: If the link isn't in this Project, or the Entry isn't one of the parent's.
        """
        parent = self.parent_of(descent)
        if parent.lexicon.get(entry.id) is not entry:
            raise ValueError(f"/{entry.form}/ isn't in {parent.name}'s Lexicon, so a split on this link can't split it")
        return self.evolve(descent, entry, until=index).definitions

    def check_split(self, descent: Descent, entry: Entry, change: SemanticSplit, index: int | None=None):
        """Check that a split fits a parent Entry's Definitions where it would go, at `index` (the end with None).

        :raises ValueError: If it doesn't, saying why.
        """
        problem = change.problem(Draft(entry, entry.form, definitions=self.split_definitions(descent, entry, index)))
        if problem is not None:
            raise ValueError(problem)

    def add_merger(self, descent: Descent, first: int=0, second: int=1, name: str | None=None, about: str | None=None,
                   index: int | None=None) -> SemanticMerger:
        """Add a merger to a link: two of each Entry's Definitions, by position from 0, become one. See polysemy.SemanticMerger.

        It starts Regular, so Entries with fewer Definitions are left alone, and you pick a Scope with set_scope. It's named Semantic merger
        with its plain description unless `name` and `about` say otherwise, and goes on the end, or at `index`.

        :raises ValueError: If the link isn't in this Project, or the positions are wrong. Nothing's added then.
        """
        self._check_descent(descent)
        change = SemanticMerger(self._new_id(), first, second, MERGER_NAME if name is None else name,
                                kind_description(ChangeKind.SEMANTIC_MERGER) if about is None else about)
        self._insert(descent, change, index)
        return change

    def set_merger(self, change: SemanticMerger, first: int, second: int):
        """Change which two Definitions a merger joins. It keeps its ID, place, name, and Scope.

        :raises ValueError: If the Change isn't on a link in this Project, or the positions are wrong. It stays as it was then.
        """
        self.descent_of(change)
        check_merger(first, second)
        change._first, change._second = first, second

    def set_scope(self, change: LanguageChange, scope: Scope):
        """Change which Entries a Change applies to. See Scope for how Regular and Sporadic Scopes and their filters work.

        A Sporadic Scope's Entries and the filters' Parts of Speech and Inflection Classes have to be the link's parent's,
        since Changes run on the parent's Entries. The Tags have to be the Project's. The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the Change isn't on a link in this Project, the Scope points at something that isn't the parent's,
            or the Change can't have a Scope (see LanguageChange.has_scope) and this one isn't plain Regular.
        """
        parent = self.parent_of(self.descent_of(change))
        grammar = parent.grammar
        if not change.has_scope and scope != REGULAR:
            raise ValueError("This kind of Change changes the whole Language, so it can't have a Scope")
        if any(parent.lexicon.get(id) is None for id in scope.entry_ids):
            raise ValueError(f"A Sporadic Change can only pick Entries in {parent.name}'s Lexicon")
        if any(grammar.get_part_of_speech(p.id) is not p for p in scope.parts_of_speech):
            raise ValueError(f"A Change can only filter by {parent.name}'s Parts of Speech")
        if any(grammar.get_inflection_class(c.id) is not c for c in scope.inflection_classes):
            raise ValueError(f"A Change can only filter by {parent.name}'s Inflection Classes")
        tags = parent.lexicon.tags
        if tags is not None and any(t not in tags for t in scope.tags):
            raise ValueError("A Change can only filter by this Project's Tags")
        change._scope = scope

    # Fusion (#123): two Affixes used together merge into one. See fusion.py.

    def add_fusion(self, descent: Descent, first: Entry, second: Entry, name: str="", description: str="", index: int | None=None,
                   form: Form | str | None=None, gloss: str="") -> FusionChange:
        """Add a Fusion to a link: the parent's Affixes `first` and `second`, written in that order in a word, merge into one.

        `form` gives the fused Affix's Form, as a Form or IPA text in the parent's Phonemes, instead of joining the two Affixes' Forms,
        and `gloss` its Gloss instead of its Values' abbreviations. It goes on the end, or at `index`. The daughter doesn't change until it's Recalculated.

        :raises ValueError: If the link isn't in this Project, or the Affixes aren't two different prefixes or suffixes in the parent's Lexicon.
        """
        self._check_fusion(descent, first, second)
        change = FusionChange(self._new_id(), first, second, name, description, form=self._fusion_form(descent, form), gloss=gloss)
        self._insert(descent, change, index)
        return change

    def set_fusion(self, change: FusionChange, first: Entry, second: Entry, form: Form | str | None=None, gloss: str=""):
        """Change which Affixes a Fusion merges, and the fused Affix's Form and Gloss. It keeps its ID, place, name, and Scope.

        :raises ValueError: If the Change isn't on a link in this Project, or the Affixes can't fuse. The Change stays as it was then.
        """
        descent = self.descent_of(change)
        self._check_fusion(descent, first, second)
        fused = FusionChange(change.id, first, second, form=self._fusion_form(descent, form), gloss=gloss)
        change._first, change._second, change._form, change._gloss = fused.first, fused.second, fused.form, fused.gloss

    def fusion_candidates(self, descent: Descent) -> list[tuple[Entry, Entry]]:
        """The pairs of the parent's Affixes that it uses together, which a Fusion can merge, in the order they're written in a word."""
        return fusion_candidates(self.parent_of(descent))

    def made_by(self, entry: Entry) -> LanguageChange | None:
        """The Change on a link that made an Entry in its daughter, like a Fusion's fused Affix or a Morpheme a Reanalysis split off,
        or None for an Entry no Change made (see Entry.made_by)."""
        if entry.made_by is None:
            return None
        return next((c for descent in self._links.values() for c in descent._changes if c.id == entry.made_by[0]), None)

    def fused_affixes(self, daughter: "Language") -> list[FusedAffix]:
        """The daughter's fused Affixes as its last Recalculation made them, in Lexicon order, each with its Fusion and the Values it marks.

        :raises ValueError: If the Language isn't in the Project.
        """
        self._check(daughter)
        grammar = daughter.grammar
        fused: list[FusedAffix] = []
        for entry in daughter.lexicon:
            change = self.made_by(entry)
            if isinstance(change, FusionChange) and entry.made_by == change.made_by:
                fused.append(FusedAffix(change, entry, tuple(frozenset(r.value_ids) for r in grammar.rules_attaching(entry))))
        return fused

    def _check_fusion(self, descent: Descent, first: Entry, second: Entry):
        parent = self.parent_of(descent)
        if first not in parent.lexicon or second not in parent.lexicon:
            raise ValueError(f"A Fusion can only merge Affixes in {parent.name}'s Lexicon")
        if (problem := fusion_problem(first, second)) is not None:
            raise ValueError(problem)

    def _fusion_form(self, descent: Descent, form: Form | str | None) -> Form | None:
        if isinstance(form, str):
            return Form.parse(form, self.parent_of(descent).inventory.symbols) if form.strip() else None
        return form

    def remove_change(self, change: LanguageChange):
        """Take a Change off its link. Its ID is never handed out again.

        :raises ValueError: If the Change isn't on a link in this Project.
        """
        descent = self.descent_of(change)
        live = self.changes(descent)
        if change in live:
            self._shift_stages(descent, live.index(change), -1)
        descent._changes = [c for c in descent._changes if c is not change]

    def move_change(self, change: LanguageChange, index: int):
        """Move a Change to `index` in its link's order, counting only the Changes that `changes` gives.

        :raises ValueError: If the Change isn't on a link in this Project.
        """
        descent = self.descent_of(change)
        live = self.changes(descent)
        live.remove(change)
        index = max(0, min(index, len(live)))
        # Changes that stopped counting stay where they were, just before the next live one, so they come back in place if they're fixed.
        anchor = live[index] if index < len(live) else None
        descent._changes.remove(change)
        descent._changes.insert(len(descent._changes) if anchor is None else descent._changes.index(anchor), change)

    def evolve(self, descent: Descent, entry: Entry, form: Form | None=None, until: int | None=None) -> Draft:
        """Run a link's enabled Changes, in order, on one of the parent's Entries, and give back what they make of it.

        `form` starts from another Form instead of the Entry's own, like one of its Paradigm cells. Scopes still check the Entry.
        Changes that are turned off are skipped. `until` stops after that many of the link's Changes, counting the ones turned off,
        which is how an Intermediate Stage partway along the link can see its Entries.
        Nothing in the daughter changes.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        draft = Draft.of(entry, form)
        for change in self.changes(descent)[:until]:
            if change.enabled:
                draft = change.run(draft)
        return draft

    def evolve_language(self, descent: Descent, until: int | None=None, kept: "Mapping[int, tuple[Form, int]] | None"=None) -> LanguageDraft:
        """Run a link's enabled Changes, in order, on the whole parent Language, and give back what they make of it: every Entry, and the Grammar.

        Each Change runs on everything the ones before it made (see LanguageChange.run_language), so it's the same pass Recalculation makes.
        `until` stops after that many of the link's Changes, counting the ones turned off, like evolve.
        `kept` puts Forms on partway along, the way Exceptions at an Intermediate Stage do: by parent Entry ID, the Form and how many of the
        link's Changes run before it goes on. The Changes after that run on it. Nothing in the daughter changes.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        draft = LanguageDraft.of(self.parent_of(descent))
        changes = self.changes(descent)
        end = len(changes) if until is None else max(0, min(until, len(changes)))
        for index in range(end + 1):
            if kept:
                draft = _put_kept(draft, kept, index)
            if index < end and changes[index].enabled:
                draft = changes[index].run_language(draft)
        return draft

    def grammar_link(self, daughter: "Language") -> Descent | None:
        """The link a daughter's Grammar comes down: its first, oldest link. None for a Language with no parents.

        A daughter with two parents can only have one Grammar, so the other links only bring Entries,
        and their Parts of Speech and Inflection Classes are matched to the daughter's by name.
        """
        links = self.links_into(daughter)
        return links[0] if links else None

    def computed_grammar(self, daughter: "Language") -> GrammarDraft | None:
        """What Recalculation would make of a daughter's inherited Grammar, before Grammar Exceptions, from its parent as it is now.

        It names the parent's records, like a Stage's Grammar. None for a Language with no parents. Nothing in the daughter changes.
        """
        descent = self.grammar_link(daughter)
        return self.evolve_language(descent).grammar if descent is not None else None

    def preview_change(self, change: LanguageChange, notation: str | None=None, candidate: LanguageChange | None=None) -> "list[PreviewRow]":
        """What a Change on a link does to the daughter: every parent Entry whose evolved Form or Definitions it changes, without it and with it.

        Each Form is what the whole link makes of the Entry, so the after Forms are what Recalculation then gives the daughter,
        and a Change that a later one undoes shows nothing. A turned-off Change is previewed as if it were on.
        `notation` previews a Sound Change as if it were rewritten like that, in its place.
        `candidate` previews any Change in its place instead, like a Semantic Change with a new Definition that isn't saved yet.
        Nothing in the Project changes.

        :raises NotationError: If `notation` can't be read.
        :raises ValueError: If the Change isn't on a link in this Project, or `notation` is given for a Change that isn't a Sound Change.
        """
        descent = self.descent_of(change)
        if candidate is not None:
            return self._preview(descent, candidate, change, replaces=True)
        candidate = change
        if notation is not None:
            if not isinstance(change, SoundChange):
                raise ValueError(f"Change {change.id} isn't a Sound Change, so it has no notation to rewrite")
            candidate = SoundChange(change.id, self.read_notation(descent, notation), scope=change.scope)
        return self._preview(descent, candidate, change, replaces=True)

    def preview_notation(self, descent: Descent, notation: str, index: int | None=None) -> "list[PreviewRow]":
        """What a new Sound Change would do to the daughter, before you add it. See preview_change.

        It goes on the end, or at `index` in the order, the same as add_sound_change. Nothing in the Project changes.

        :raises NotationError: If the notation can't be read.
        :raises ValueError: If the link isn't in this Project.
        """
        # ID 0 is never handed out, so the Change can't be mistaken for one on the link.
        candidate = SoundChange(0, self.read_notation(descent, notation))
        return self._preview(descent, candidate, self._at(descent, index), replaces=False)

    def preview_new_change(self, descent: Descent, candidate: LanguageChange, index: int | None=None) -> "list[PreviewRow]":
        """What a Change that isn't on the link yet would do to the daughter, like a Semantic Change you're still writing. See preview_change.

        Make it with ID 0, which is never handed out. It goes on the end, or at `index` in the order. Nothing in the Project changes.

        :raises ValueError: If the link isn't in this Project.
        """
        return self._preview(descent, candidate, self._at(descent, index), replaces=False)

    def trace(self, descent: Descent, entry: Entry, form: Form | None=None) -> "Trace":
        """Step one parent Entry through a link's enabled Changes, in order, keeping its Form after each one.

        If the Entry it gives the daughter has an Exception that keeps the Form, the Trace puts it on where it's attached,
        at a Stage or at the end, and the later Changes run on it, the same as Recalculation.
        So the end Form is the one Recalculation gives the inherited Entry.
        `form` starts from another Form, like one of its Paradigm cells, and then no Exception goes on. Nothing in the daughter changes.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        draft = Draft.of(entry, form)
        start = draft.form
        kept = self._kept_form(descent, entry) if form is None else None
        steps: list[TraceStep] = []
        exception_step = None
        for index, change in enumerate([*self.changes(descent), None]):
            if kept is not None and exception_step is None and kept[1] <= index:
                exception, position, stage = kept
                assert exception.form is not None
                exception_step = ExceptionStep(exception, stage, len(steps), draft.form, exception.form)
                draft = draft.with_form(exception.form)
            if change is not None and change.enabled:
                after = change.run(draft)
                # A Change that skipped the Form adds a problem to the Draft, so the step keeps its message.
                new = after.problems[len(draft.problems):]
                steps.append(TraceStep(change, draft.form, after.form, new[0].message if new else None, draft.definitions, after.definitions))
                draft = after
        return Trace(entry, start, tuple(steps), exception_step)

    def _at(self, descent: Descent, index: int | None) -> LanguageChange | None:
        # The Change a new one put at `index` among the live ones would go just before, or None for the end.
        live = self.changes(descent)
        if index is None or index >= len(live):
            return None
        return live[max(index, 0)]

    def _preview(self, descent: Descent, candidate: LanguageChange, place: LanguageChange | None, replaces: bool) -> "list[PreviewRow]":
        # Run the link without and with `candidate`, which goes in place of `place` when it `replaces` it, or just before it otherwise,
        # or on the end when `place` is None. Turned-off Changes are skipped, but the candidate always runs.
        self._check_descent(descent)
        parent = self.parent_of(descent)
        without: list[LanguageChange] = []
        with_candidate: list[LanguageChange] = []
        for change in descent._changes:
            if change is place and candidate.is_live_in(parent):
                with_candidate.append(candidate)
            if change is place and replaces:
                continue
            if change.enabled and change.is_live_in(parent):
                without.append(change)
                with_candidate.append(change)
        if place is None and candidate.is_live_in(parent):
            with_candidate.append(candidate)
        rows = []
        for earlier in parent.lexicon:
            # A Form kept at a Stage goes on there in both runs, so the later Changes, and the candidate if it's later, run on it.
            kept = self._kept_form(descent, earlier, at_stage_only=True)
            before = self._run_keeping(Draft.of(earlier), without, kept, descent, place, False)
            after = self._run_keeping(Draft.of(earlier), with_candidate, kept, descent, place, True, candidate)
            # A Form the candidate had to skip, like one it can't split into syllables (#77), is listed too.
            problem = next((p.message for p in after.problems if p.change is candidate), None)
            if before.form != after.form or before.definitions != after.definitions or problem is not None:
                rows.append(PreviewRow(earlier, before.form, after.form, problem, before.definitions, after.definitions))
        return rows

    def _run_keeping(self, draft: Draft, changes: "list[LanguageChange]", kept: "tuple[EntryException, int, IntermediateStage | None] | None",
                     descent: Descent, place: LanguageChange | None, with_candidate: bool, candidate: LanguageChange | None=None) -> Draft:
        # Run `changes` in order, putting the kept Form on just before the first one that comes after its Stage on the link.
        # Where a Change sits on the link is how many of the live Changes come before it. The candidate goes just before `place`,
        # and a Stage right there stays before it, the same as when a Change is added (see _insert).
        if kept is None:
            for change in changes:
                draft = change.run(draft)
            return draft
        exception, position, _ = kept
        assert exception.form is not None
        live = self.changes(descent)
        end = len(live)
        done = False
        for change in changes:
            if change is candidate:
                at = live.index(place) if place is not None and place in live else end
            else:
                at = live.index(change)
            if not done and position <= at:
                draft = draft.with_form(exception.form)
                done = True
            draft = change.run(draft)
        if not done:
            draft = draft.with_form(exception.form)
        return draft

    def stages(self, descent: Descent) -> list[IntermediateStage]:
        """A link's Intermediate Stages, in order along it. Ones at the same place keep the order they were put there.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        return list(descent._stages)

    def add_stage(self, descent: Descent, name: str, position: int | None=None) -> IntermediateStage:
        """Add a named Intermediate Stage to a link, after `position` of its Changes, or after all of them.

        A position past either end is moved to that end. A Stage at the same place as others goes after them.

        :raises ValueError: If the name is blank, or the link isn't in this Project.
        """
        self._check_descent(descent)
        stage = IntermediateStage(self._new_id(), check_stage_name(name), self._clamp(descent, position))
        self._place(descent, stage)
        return stage

    def rename_stage(self, stage: IntermediateStage, name: str):
        """Rename a Stage. It keeps its ID and place.

        :raises ValueError: If the name is blank, or the Stage isn't on a link in this Project.
        """
        self.descent_of_stage(stage)
        stage._name = check_stage_name(name)

    def move_stage(self, stage: IntermediateStage, position: int):
        """Move a Stage to after `position` of its link's Changes. A position past either end is moved to that end.

        :raises ValueError: If the Stage isn't on a link in this Project.
        """
        descent = self.descent_of_stage(stage)
        stage._position = self._clamp(descent, position)
        self._place(descent, stage)

    def remove_stage(self, stage: IntermediateStage, drop_exceptions: bool=False):
        """Take a Stage off its link. The Changes around it stay as they are, and its ID is never handed out again.

        The Exceptions attached at it move to the end of the link, keeping what they keep, or are removed if `drop_exceptions`.
        See exceptions_at to ask the user first.

        :raises ValueError: If the Stage isn't on a link in this Project.
        """
        descent = self.descent_of_stage(stage)
        for exception in self.exceptions_at(stage):
            if drop_exceptions:
                del descent._exceptions[exception.entry_id]
            else:
                descent._exceptions[exception.entry_id] = exception._at(None)
        descent._stages = [s for s in descent._stages if s is not stage]

    def descent_of_stage(self, stage: IntermediateStage) -> Descent:
        """The link a Stage is on.

        :raises ValueError: If the Stage isn't on any link in this Project.
        """
        for descent in self._links.values():
            if any(s is stage for s in descent._stages):
                return descent
        raise ValueError(f"Stage {stage.id} isn't on a Descent link in this Project")

    def changes_before(self, stage: IntermediateStage) -> list[LanguageChange]:
        """The Changes that run before a Stage, in order, including ones turned off."""
        return self.changes(self.descent_of_stage(stage))[:stage.position]

    def changes_after(self, stage: IntermediateStage) -> list[LanguageChange]:
        """The Changes that run after a Stage, in order, including ones turned off."""
        return self.changes(self.descent_of_stage(stage))[stage.position:]

    def stage_lexicon(self, stage: IntermediateStage) -> list[Draft]:
        """The whole Lexicon as it was at a Stage: each of the parent's Entries, in Lexicon order, after the enabled Changes before the Stage,
        then the Entries those Changes made, like a fused Affix, in the order they were made.

        Each Draft's `earlier` is the parent Entry, or a stand-in for a made one (see Draft.made_by), and its `form` is the Form at the Stage. It's worked out each time, and nothing is stored.
        An Exception attached at this Stage, or at one before it, puts its kept Form on where it's attached, and the Changes up to here run on it.
        Ones at the end of the link, or at a later Stage, don't show yet. See stage_language.

        :raises ValueError: If the Stage isn't on a link in this Project.
        """
        language = self.stage_language(stage)
        return [*language.entries, *language.made]

    def stage_grammar(self, stage: IntermediateStage) -> GrammarDraft:
        """The Grammar as it was at a Stage: the parent's Grammar after the enabled Changes before the Stage. See stage_language.

        :raises ValueError: If the Stage isn't on a link in this Project.
        """
        return self.stage_language(stage).grammar

    def stage_language(self, stage: IntermediateStage) -> LanguageDraft:
        """The whole Language as it was at a Stage, its Lexicon and its Grammar, after the enabled Changes before the Stage (see evolve_language).

        Forms kept by Exceptions at this Stage or one before it go on where they're attached, as in stage_lexicon.
        The Grammar's records still name the parent's ones, and its Inflection rules the parent's Affix Entries, since nothing at a Stage is stored.

        :raises ValueError: If the Stage isn't on a link in this Project.
        """
        descent = self.descent_of_stage(stage)
        return self.evolve_language(descent, until=stage.position, kept=self._stage_forms(descent, stage))

    def _stage_forms(self, descent: Descent, upto: IntermediateStage | None=None) -> dict[int, tuple[Form, int]]:
        # The Forms Exceptions keep at the link's Stages, by the parent Entry they're for, with how many Changes run before each goes on.
        # `upto` leaves out the ones at Stages after it. Ones at the end of the link go on later, in _rebuild.
        daughter = self.daughter_of(descent)
        order = self.stages(descent)
        kept: dict[int, tuple[Form, int]] = {}
        for exception in descent._exceptions.values():
            stage = self._stage_by_id(descent, exception.stage_id)
            if exception.form is None or stage is None or (upto is not None and order.index(stage) > order.index(upto)):
                continue
            entry = self._exception_entry(descent, daughter, exception.entry_id)
            if entry is None or entry.made_by is not None:
                continue
            for etymon in entry.etymons:
                if etymon.kind is EtymonKind.INHERITED and etymon.descent_id == descent.id:
                    kept[etymon.earlier_entry_id] = (exception.form, stage.position)
        return kept

    def recalculate(self, daughter: "Language") -> RecalculationReport:
        """Rebuild a daughter's inherited Entries and Grammar from its parents, and say what changed.

        Each link's enabled Changes run in order on the whole parent Language (see evolve_language), so one Change can feed or bleed the ones after it.
        Each parent Entry gives the daughter one inherited Entry with an inherited Etymon pointing back at it,
        and the Form and Definitions the Changes made, so Semantic Changes give it new meanings. Then the Entry's Exception, if it has one, puts back the Form or Definitions it keeps, so hand edits survive.
        One attached at an Intermediate Stage puts its Form on there instead, and the Changes after the Stage run on it.
        A parent Entry that shares an ancestor with one the daughter got down another link joins it instead, so it has Competing Forms.
        The first link also carries the Grammar: the Parts of Speech, Grammatical Categories and Values, Inflection Classes and rules,
        Word Order, and Morphological Type, as the Changes left them, with Grammar Exceptions on top (see inherited_grammar.carry_grammar_down).
        Each inherited Entry gets the parent Entry's Morpheme role, and the daughter's Part of Speech and Inflection Class for the parent Entry's ones
        (see inherited_paradigms.carry_grammar).
        A Change like Analogy can move an Entry into another of the parent's Classes on the way (analogy.py), and then it gets that one's.
        Each inherited word gets the parent word's Morpheme breakdown, as the daughter's Entries inherited from those Morphemes, unless a Reanalysis
        redrew it. The new Morphemes a Reanalysis splits off are Entries the Change makes, found again by the Change each time (see reanalysis.py).
        Then the Changes run on every cell of the parent Entry's Paradigm too, and each cell that comes out different from what
        the daughter's own rules make is kept as an Irregular Form with origin Recalculation, like foot and feet (ADR 0002).
        Those are replaced each time, while hand-made ones are left alone (see inherited_paradigms.recalculate_irregular_forms).
        An Entry whose Exception keeps its Form gets none of those, since its Form no longer comes from the parent's.
        Inherited Entries and Grammar records keep their IDs from one Recalculation to the next, so doing it twice changes nothing the second time.
        An inherited Entry whose parent Entry is gone loses that Etymon, and is removed if it has no Etymon left. Inherited Grammar goes the same way.
        The daughter's own Coinages and Grammar records are left alone.
        A Change that can't run on a Form, like one that needs syllables when the Form can't be split, skips it and is listed in the report's `problems`.
        Hand edits that aren't kept as an Exception (see keep_edits and keep_grammar_edits) are overwritten.
        Then each Loanword that follows its source is updated from it, running the adaptation again, and is listed as changed
        (see follow_source.py). That works for a Language with no parents too. Other Borrowings are left alone.
        Last, each parent Text marked carried is rebuilt in the daughter, its words pointing at the inherited Entries,
        and listed in the report's `texts` (see carried_texts.carry_texts). A Word Order Shift on the link puts each one's words
        in the new order first, and the Sentences it can't reorder are listed in `sentences_unordered` (see word_order_shift.py).
        A Grammaticalization joins its source word to the word it marks, and the Sentences with a word it can't map are listed
        in `sentences_unmapped`. Reanalyses and Fusions are followed through each word's Entry and Paradigm cell.

        It goes in steps, each a method of its own: evolve each link's parent Language (evolve_language), rebuild the Entries
        (_recalculate_entries), drop what came from parent Entries that are gone (_drop_orphans), make the Entries Changes make
        (reanalysis.recalculate_made_morphemes), carry the Grammar (_recalculate_grammar), give the Entries their Grammar from it
        (_carry_entry_grammar), give the words their breakdowns (reanalysis.carry_breakdowns), recalculate the Paradigms (_recalculate_paradigms),
        update followed Borrowings, carry the Texts (carried_texts.carry_texts), and store the fingerprints.

        :raises ValueError: If the Language isn't in the Project.
        """
        self._check(daughter)
        lexicon = daughter.lexicon
        # Each Entry's Form before this Recalculation, for the report.
        old_forms = {entry.id: entry.form for entry in lexicon}
        # And each one's Morpheme breakdown, so the report can say which words a Reanalysis redrew (#125 uses it for carried Texts).
        old_breakdowns = {entry.id: entry.morpheme_ids for entry in lexicon}
        old_definitions = {entry.id: EntryContent.of(entry).definitions for entry in lexicon}
        # First, run each link's Changes on its whole parent, putting on the Forms Exceptions keep at Stages as it goes.
        states = {descent.id: self.evolve_language(descent, kept=self._stage_forms(descent)) for descent in self.links_into(daughter)}
        problems = [problem for state in states.values() for problem in state.problems]
        # Then rebuild the Entries from what that made.
        made = self._made_entries(daughter)
        inherited, added, changed = self._recalculate_entries(daughter, states, made)
        removed = self._drop_orphans(daughter, made, changed)
        changed = [entry for entry in changed if entry not in removed]
        # The Entries splits give some of a Polysemous Entry's Definitions, found again by their split (polysemy.py). They're inherited too.
        split = recalculate_split_entries(self, daughter, states)
        inherited += split.inherited
        added += split.added
        changed += [entry for entry in split.changed if entry not in changed]
        removed += split.removed
        # The other Entries Changes made, like the Morphemes a Reanalysis splits off, keyed by their Change (reanalysis.py).
        # A split's Entries are inherited, so they're left to the step above.
        made_morphemes = recalculate_made_morphemes(daughter, states, skip=split.by_key.keys())
        added += made_morphemes.added
        changed += [entry for entry in made_morphemes.changed if entry not in changed]
        removed += made_morphemes.removed
        changed = [entry for entry in changed if entry not in made_morphemes.removed]
        made_by = {**split.by_key, **made_morphemes.by_key}
        # Exceptions for Entries that are gone now go with them.
        for descent in self.links_into(daughter):
            descent._exceptions = {e.entry_id: e for e in self.exceptions(descent)}
        # Then the Grammar, whose rules attach the Entries just made as their Affixes, and the Entries' own Grammar from it.
        # Note each Entry's Inflection Class first, since carrying the Grammar takes Entries out of a Class that goes, like one a merge took.
        classes_before = {entry.id: daughter.grammar.inflection_class_of(entry) for _, _, entry in inherited}
        carried, grammar = self._recalculate_grammar(daughter, states, inherited, made_by)
        # The Classes Changes like Analogy moved Entries into.
        moved = self._moved_classes(states)
        regrouped = self._carry_entry_grammar(daughter, inherited, carried, moved)
        regrouped += [entry for _, _, entry in inherited if daughter.grammar.inflection_class_of(entry) is not classes_before[entry.id]]
        for entry in regrouped:
            if entry not in changed and entry not in added:
                changed.append(entry)
        # Then each word's Morpheme breakdown, now that every Morpheme has its role: the parent's, or the one a Reanalysis redrew.
        for entry in carry_breakdowns(self, daughter, states, inherited, made_by):
            if entry not in changed and entry not in added:
                changed.append(entry)
        irregular = self._recalculate_paradigms(daughter, inherited, carried, states)
        changed += [entry for entry in follow_source.update_followed_borrowings(self, daughter) if entry not in changed]
        # The words whose breakdown changed, from before to now, like one a Reanalysis redrew.
        breakdowns = tuple(entry for entry in lexicon if entry.id in old_breakdowns and entry.morpheme_ids != old_breakdowns[entry.id])
        # Carried Texts go last, once every word they point at has its Form, Grammar, and Irregular Forms.
        carried_texts = carry_texts(self, daughter)
        # The daughter's up to date with each link now. Nothing above touches the parents, so this is what it read.
        for descent in self.links_into(daughter):
            descent._fingerprint = fingerprint(self, descent)
        competing = tuple(dict.fromkeys(entry for _, _, entry in inherited if entry in lexicon and is_unpicked(self, entry)))
        # The changed Entries that mean something different now, like after a Semantic Change, for the report.
        meanings = tuple(entry for entry in changed if EntryContent.of(entry).definitions != old_definitions[entry.id])
        return RecalculationReport(tuple(added), tuple(changed), tuple(removed), *irregular,
                                   problems=tuple(problems), old_forms={entry.id: old_forms[entry.id] for entry in changed}, competing=competing,
                                   grammar_added=grammar.added, grammar_changed=grammar.changed, grammar_removed=grammar.removed,
                                   grammar_settings_changed=grammar.settings_changed, definitions_changed=meanings, texts=carried_texts.changed,
                                   texts_reordered=carried_texts.reordered, sentences_unordered=carried_texts.unordered,
                                   sentences_unmapped=carried_texts.unmapped,
                                   old_definitions={entry.id: old_definitions[entry.id] for entry in meanings},
                                   breakdowns=breakdowns, old_breakdowns={entry.id: old_breakdowns[entry.id] for entry in breakdowns})

    def _made_entries(self, daughter: "Language") -> dict[tuple[int, int], Entry]:
        # The Entries each link made last time, by the link and the parent Entry they came from.
        # Entries a Change made, like the ones a split makes, are found again by their Change instead (see polysemy.py).
        made: dict[tuple[int, int], Entry] = {}
        for entry in daughter.lexicon:
            if entry.made_by is not None:
                continue
            for etymon in entry.etymons:
                if etymon.kind is EtymonKind.INHERITED and etymon.descent_id is not None:
                    made.setdefault((etymon.descent_id, etymon.earlier_entry_id), entry)
        return made

    def _recalculate_entries(self, daughter: "Language", states: Mapping[int, LanguageDraft], made: dict[tuple[int, int], Entry]
                             ) -> "tuple[list[tuple[Descent, Entry, Entry]], list[Entry], list[Entry]]":
        # Walk each parent's evolved Lexicon, updating the Entries that are there and adding the ones that aren't.
        # What's left in `made` afterwards came from parent Entries that are gone.
        # Gives (link, parent Entry, Entry) for each parent Entry, then the added and changed Entries.
        lexicon = daughter.lexicon
        inherited: list[tuple[Descent, Entry, Entry]] = []
        added: list[Entry] = []
        changed: list[Entry] = []
        # A parent Entry that shares an ancestor with one the daughter got down another link joins it, so it has Competing Forms.
        shared = SharedAncestors(self, daughter)
        for descent in self.links_into(daughter):
            for draft in states[descent.id].entries:
                earlier = draft.earlier
                entry = made.pop((descent.id, earlier.id), None)
                if entry is None and (entry := shared.match(descent, earlier)) is not None:
                    self._join(descent, entry, earlier)
                    if entry not in added and entry not in changed:
                        changed.append(entry)
                elif entry is None:
                    etymon = Etymon(self._new_id(), EtymonKind.INHERITED, earlier.id, descent.id)
                    entry = lexicon._add_copy(_stand_in(earlier, draft.form, draft.definitions), [etymon], draft.form)
                    shared.add(entry, ancestor_ids(self, earlier))
                    added.append(entry)
                elif not self._takes_from(descent, entry):
                    # It has Competing Forms, and takes its Form and the rest from its first inherited Etymon's link.
                    pass
                elif self._rebuild(descent, entry, earlier, draft.form, draft.definitions) and entry not in changed:
                    changed.append(entry)
                inherited.append((descent, earlier, entry))
        return inherited, added, changed

    def _drop_orphans(self, daughter: "Language", made: Mapping[tuple[int, int], Entry], changed: list[Entry]) -> list[Entry]:
        # Whatever's left in `made` came from a parent Entry that's gone, so it loses that Etymon, and goes if it has none left. Gives the removed ones.
        lexicon = daughter.lexicon
        removed: list[Entry] = []
        for (descent_id, earlier_id), entry in made.items():
            etymons = [e for e in entry.etymons if not (e.descent_id == descent_id and e.earlier_entry_id == earlier_id)]
            if etymons:
                lexicon._set_etymons(entry, etymons)
                self._rebuild_from_first(entry)
                if entry not in changed:
                    changed.append(entry)
            else:
                # Words built from it lose it as a Morpheme, the same as removing it by hand with unlink.
                lexicon.remove(entry, unlink=True)
                removed.append(entry)
        return removed

    def _recalculate_grammar(self, daughter: "Language", states: Mapping[int, LanguageDraft], inherited: "list[tuple[Descent, Entry, Entry]]",
                             made: Mapping[tuple[int, int], Entry]) -> tuple[CarriedGrammar | None, GrammarChanges]:
        # Carry the Grammar the first link's Changes made into the daughter. Its Affixes are the daughter's Entries inherited down that link.
        descent = self.grammar_link(daughter)
        if descent is None:
            return None, GrammarChanges()
        entries = {earlier.id: entry for link, earlier, entry in inherited if link is descent}
        carried, changes = carry_grammar_down(descent.id, states[descent.id].grammar, daughter.grammar, descent._grammar_exceptions,
                                              _affix_lookup(entries, made), self._new_id, first=not descent._grammar_carried)
        descent._grammar_carried = True
        # Grammar Exceptions for records the link doesn't make any more go with them. The settings are always made.
        live = {(kind, *key) for kind, key in _draft_keys(states[descent.id].grammar)}
        descent._grammar_exceptions = {key: e for key, e in descent._grammar_exceptions.items() if key in live or key[0] in SETTINGS}
        return carried, changes

    def _moved_classes(self, states: Mapping[int, LanguageDraft]) -> dict[tuple[int, int], InflectionClass]:
        # The parent's Class each Entry inflects by once a link's Changes moved it into another (analogy.py), by the link and the parent Entry.
        moved: dict[tuple[int, int], InflectionClass] = {}
        for descent_id, state in states.items():
            grammar = self.parent_of(self._links[descent_id]).grammar
            for draft in state.entries:
                key = draft.inflection_class_key
                # Only the parent's own Classes can be moved into for now.
                if key is None or key[1] != 0:
                    continue
                inflection_class = grammar.get_inflection_class(key[0])
                if inflection_class is not None and inflection_class is not grammar.inflection_class_of(draft.earlier):
                    moved[(descent_id, draft.earlier.id)] = inflection_class
        return moved

    def _carry_entry_grammar(self, daughter: "Language", inherited: "list[tuple[Descent, Entry, Entry]]", carried: CarriedGrammar | None,
                             moved: Mapping[tuple[int, int], InflectionClass] | None=None) -> list[Entry]:
        # Give each inherited Entry its Morpheme role, Part of Speech, and Inflection Class. Gives the ones that changed.
        # Down the Grammar link they're the records carried from the parent Entry's ones, and down any other link the ones with the same names.
        grammar_link = self.grammar_link(daughter)
        parts = carried.parent_parts_of_speech() if carried is not None else None
        classes = carried.parent_inflection_classes() if carried is not None else None
        changed: list[Entry] = []
        done: set[int] = set()
        for descent, earlier, entry in inherited:
            # An Entry inherited down two links takes its Grammar from the link its first inherited Etymon is on.
            if entry.id in done or not self._takes_from(descent, entry):
                continue
            done.add(entry.id)
            by_origin = descent is grammar_link and carried is not None
            if carry_grammar(self.parent_of(descent).grammar, daughter.grammar, earlier, entry,
                             parts if by_origin else None, classes if by_origin else None, (moved or {}).get((descent.id, earlier.id))):
                changed.append(entry)
        return changed

    def _recalculate_paradigms(self, daughter: "Language", inherited: "list[tuple[Descent, Entry, Entry]]", carried: CarriedGrammar | None=None,
                               states: "Mapping[int, LanguageDraft] | None"=None
                               ) -> tuple[tuple[IrregularForm, ...], tuple[IrregularForm, ...], tuple[IrregularForm, ...]]:
        # The daughter's Inflection rules attach its own inherited Affixes, so this waits until every Entry has its new Form.
        # Down the Grammar link, cells are matched up by where their Values came from (`carried`), and down any other by name.
        # A Leveling in `states` (each link's evolved Language) starts the cells it leveled from what it made of them (see leveling.py),
        # and an Entry an Analogy or merge moved into another Class has its parent cells made by that Class's rules (see analogy.py).
        added: list[IrregularForm] = []
        changed: list[IrregularForm] = []
        removed: list[IrregularForm] = []
        done: set[int] = set()
        grammar_link = self.grammar_link(daughter)
        values = carried.parent_values() if carried is not None else None
        moved = self._moved_classes(states) if states is not None else {}
        # Cells a Grammaticalization gave a new rule start afresh from it, so the parent's cells for them aren't kept as Irregular Forms (#119).
        renewed = (renewed_cells(states[grammar_link.id].grammar, self.changes(grammar_link), self.parent_of(grammar_link).grammar)
                   if grammar_link is not None and states is not None and grammar_link.id in states else [])
        for descent, earlier, entry in inherited:
            # An Entry inherited down two links takes its Paradigm from the first one, or from the one whose Form was picked.
            if entry.id in done:
                continue
            done.add(entry.id)
            # An Entry a Change made, like a fused Affix, has no parent Paradigm to evolve.
            if earlier not in self.parent_of(descent).lexicon:
                continue
            exception = descent._exceptions.get(entry.id)
            picked = self._picked_link(entry, exception.form) if exception is not None and exception.form is not None else None
            if picked is not None:
                descent, earlier = picked
                evolve: Callable[[Form], Form] = lambda form, descent=descent, earlier=earlier: self.evolve(descent, earlier, form).form
            elif exception is not None and exception.form is not None:
                # The Form is a hand edit now, so the parent's Paradigm no longer says how it inflects, and it inflects by the daughter's rules.
                # Evolving every cell into nothing keeps none, and takes off the ones an earlier Recalculation made. Hand-made ones stay.
                # A parent Entry with a hand-edited Form is evolved like any other: since #115 its Paradigm comes from Inflection rules
                # the parent inherited too, so its cells are history the daughter can inherit.
                evolve = lambda form: Form(())
            else:
                evolve = lambda form, descent=descent, earlier=earlier: self.evolve(descent, earlier, form).form
            # Leveling (#120): a Sporadic one that names the Entry takes off its hand-made ones too, and the cells start from what it made.
            leveled = leveled_of(states, descent, earlier) if states is not None and (exception is None or exception.form is None or picked) else None
            if leveled is not None and leveled.hand_made:
                removed += clear_hand_made(daughter.grammar, entry)
            result = recalculate_irregular_forms(self.parent_of(descent).grammar, daughter.grammar, earlier, entry, evolve,
                                                 values if descent is grammar_link else None, cell_evolver(self, descent, earlier, leveled),
                                                 moved.get((descent.id, earlier.id)), renewed if descent is grammar_link else ())
            added += result.added
            changed += result.changed
            removed += result.removed
        return tuple(added), tuple(changed), tuple(removed)

    def inflects_by_rules(self, entry: Entry) -> bool:
        """Whether an inherited Entry's Paradigm comes only from its own Language's Inflection rules, not from its parent's history.

        That's when its Exception keeps a Form that isn't one of its Competing Forms, so Recalculation made no Irregular Forms for it.
        It doesn't reach up the family: since #115 a Language inherits its parent's Inflection rules, so a parent Entry with a kept Form
        still has a Paradigm its daughters can inherit.
        """
        exception = self.exception_of(entry)
        return exception is not None and exception.form is not None and self._picked_link(entry, exception.form) is None

    def detach(self, descent: Descent) -> DetachReport:
        """Detach a daughter from one of its parents, and say what that did. The daughter keeps every Form it has now.

        The link goes, with its Changes, Intermediate Stages, and Exceptions. The Entries that came down it become ordinary Entries:
        each keeps its inherited Etymon, detached from the link so you can still see where it came from,
        its Exception is folded into it, and its Irregular Forms from Recalculation turn hand-made.
        Recalculating the daughter afterwards leaves them alone, so later edits to the parent don't flow down.
        An Entry that also comes down another link stays inherited from that one. Removing the parent Language does the same.
        See detach.detach_link.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        return detach_link(self, descent)

    def detach_plan(self, descent: Descent) -> DetachReport:
        """What detach would do to a link, without changing anything, so the user can be asked first.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        return detach_plan(self, descent)

    def grammar_exceptions(self, descent: Descent) -> list[GrammarException]:
        """The Grammar Exceptions kept on a link, oldest first. Only a daughter's first link carries its Grammar, so any other link's are left out.

        :raises ValueError: If the link isn't in this Project.
        """
        self._check_descent(descent)
        if self.grammar_link(self.daughter_of(descent)) is not descent:
            return []
        return sorted(descent._grammar_exceptions.values(), key=lambda e: e.id)

    def grammar_exceptions_into(self, daughter: "Language") -> list[GrammarException]:
        """Every Grammar Exception for a daughter, oldest first."""
        descent = self.grammar_link(daughter)
        return self.grammar_exceptions(descent) if descent is not None else []

    def grammar_exception_of(self, daughter: "Language", kind: GrammarRecordKind, record: GrammarRecord | None=None) -> GrammarException | None:
        """The Grammar Exception kept for one of a daughter's inherited records, or for its Word Order or Morphological Type with `record` None.

        None if there isn't one, or the record isn't inherited.
        """
        descent = self.grammar_link(daughter)
        if descent is None:
            return None
        if kind in SETTINGS:
            return descent._grammar_exceptions.get((kind, 0, 0))
        if record is None or record.origin is None or record.origin.descent_id != descent.id:
            return None
        return descent._grammar_exceptions.get((kind, *record.origin.key))

    def keep_grammar_edits(self, daughter: "Language", before: GrammarContent) -> list[GrammarException]:
        """Keep whatever was hand-edited in a daughter's inherited Grammar since `before` as Grammar Exceptions, and give back the ones it changed.

        Take `before` with GrammarContent.of(daughter.grammar) just before editing. Each part of an inherited record that changed since then,
        like a Value's name or abbreviation, or a rule's Affix, is kept, and dropped from the Exception if it was edited back to what Recalculation
        would make. A part that wasn't touched stays as it was, so a stale one isn't kept by accident.
        An inherited record that was removed gets a removed Exception, unless what held it was removed with it, like the Values of a removed Category.
        The Word Order and Morphological Type count as inherited too. The daughter's own records are left alone,
        so it's safe to call after editing any Language's Grammar.
        """
        self._check(daughter)
        descent = self.grammar_link(daughter)
        if descent is None:
            return []
        after = GrammarContent.of(daughter.grammar)
        entries = self._entries_down(descent)
        made = {entry.made_by: entry for entry in daughter.lexicon if entry.made_by is not None}
        computed = computed_contents(descent.id, self.evolve_language(descent).grammar, daughter.grammar, _affix_lookup(entries, made))
        kept: list[GrammarException] = []
        for (kind, record_id), was in before.records.items():
            key = snapshot_key(kind, was, descent.id)
            if key is None:
                continue
            now = after.records.get((kind, record_id))
            if now == was:
                continue
            existing = descent._grammar_exceptions.get(key)
            if now is None:
                if not self._removed_on_its_own(kind, was, after):
                    continue
                parts: dict[str, object] = {part: None for part in KEPT_PARTS}
                exception = existing._with(removed=True, **parts) if existing is not None else GrammarException(
                    self._new_id(), descent.id, kind, key[1], key[2], removed=True)
                descent._grammar_exceptions[key] = exception
                kept.append(exception)
                continue
            parts = {part: getattr(existing, part) if existing is not None else None for part in KEPT_PARTS}
            target = computed.get(key)
            for part in KEPT_PARTS:
                old, new = getattr(was.content, part), getattr(now.content, part)
                if old != new:
                    parts[part] = None if target is not None and getattr(target, part) == new else new
            if all(value is None for value in parts.values()):
                if existing is not None:
                    del descent._grammar_exceptions[key]
                    kept.append(existing)
                continue
            exception = existing._with(removed=False, **parts) if existing is not None else GrammarException(
                self._new_id(), descent.id, kind, key[1], key[2], **parts)  # pyright: ignore[reportArgumentType]
            descent._grammar_exceptions[key] = exception
            kept.append(exception)
        return kept

    def remove_grammar_exception(self, exception: GrammarException):
        """Take a Grammar Exception off its link. Its record goes back to what the Changes make the next time the daughter is Recalculated.

        :raises ValueError: If the Grammar Exception isn't in this Project.
        """
        descent = self._links.get(exception.descent_id)
        if descent is None or descent._grammar_exceptions.get(exception.key) is not exception:
            raise ValueError(f"Grammar Exception {exception.id} isn't in this Project")
        del descent._grammar_exceptions[exception.key]

    def rebase_grammar(self, descent: Descent, via: Descent):
        """Point a daughter's Inherited Grammar and Grammar Exceptions at a link's new parent, after the link was split in two.

        It's for promoting a Stage: `descent` now starts at a new Language in the middle, which inherits from the old parent down `via`.
        Each inherited record that came from one of the old parent's records, or from a Change that's on `via` now, comes from the middle
        Language's record carried from that one instead, keeping its own ID, so the next Recalculation changes nothing.
        Ones made by Changes still on `descent` are left as they are. Call it after the middle Language has been Recalculated.

        :raises ValueError: If either link isn't in this Project, or `via` doesn't go into `descent`'s parent.
        """
        self._check_descent(descent)
        self._check_descent(via)
        middle = self.parent_of(descent)
        if via.daughter_id != middle.id:
            raise ValueError(f"Descent {via.id} doesn't go into {middle.name}")
        sources = {record.origin.key: record.id for record in _grammar_records(middle.grammar)
                   if record.origin is not None and record.origin.descent_id == via.id}
        for record in _grammar_records(self.daughter_of(descent).grammar):
            origin = record.origin
            if origin is not None and origin.descent_id == descent.id and origin.key in sources:
                record._origin = GrammarOrigin(descent.id, sources[origin.key])
        rebased: dict[ExceptionKey, GrammarException] = {}
        for (kind, *key), exception in descent._grammar_exceptions.items():
            source = sources.get((key[0], key[1]))
            if source is not None:
                exception = replace(exception, source_id=source, part=0)
            rebased[exception.key] = exception
        descent._grammar_exceptions = rebased

    def _removed_on_its_own(self, kind: GrammarRecordKind, was, after: GrammarContent) -> bool:
        # Whether a record that's gone was removed by itself, rather than with the Category, Part of Speech, Class, or Value it needs.
        if kind is GrammarRecordKind.VALUE:
            return (GrammarRecordKind.CATEGORY, was.container_id) in after.records
        if kind is GrammarRecordKind.INFLECTION_CLASS:
            return (GrammarRecordKind.PART_OF_SPEECH, was.container_id) in after.records
        if kind is GrammarRecordKind.INFLECTION_RULE:
            rule = was.content.rule
            return ((GrammarRecordKind.INFLECTION_CLASS, was.container_id) in after.records
                    and all((GrammarRecordKind.VALUE, id) in after.records for id in rule.value_ids))
        return True

    def _entries_down(self, descent: Descent) -> dict[int, Entry]:
        # The daughter's Entries inherited down a link, by the parent Entry they came from.
        return {earlier_id: entry for (descent_id, earlier_id), entry in self._made_entries(self.daughter_of(descent)).items()
                if descent_id == descent.id}

    def _carry_grammar_outline(self, descent: Descent):
        # Give a new daughter the parent's Grammar straight away, so its Entries have Paradigms when they're first Recalculated.
        # Its Inflection rules have no Affixes to attach yet, so those come with the first Recalculation.
        daughter = self.daughter_of(descent)
        carry_grammar_down(descent.id, self.evolve_language(descent).grammar, daughter.grammar, descent._grammar_exceptions, lambda rule: None,
                           self._new_id)

    def exceptions(self, descent: Descent) -> list[EntryException]:
        """The Exceptions kept at the end of a link, oldest first.

        One whose Entry was removed from the daughter, or no longer comes down this link, stops counting: it's left out here and isn't saved.
        """
        daughter = self.daughter_of(descent)
        return sorted((e for e in descent._exceptions.values() if self._exception_entry(descent, daughter, e.entry_id) is not None), key=lambda e: e.id)

    def exceptions_into(self, daughter: "Language") -> list[EntryException]:
        """Every Exception on the links into a daughter, link by link, oldest first."""
        return [exception for descent in self.links_into(daughter) for exception in self.exceptions(descent)]

    def exception_of(self, entry: Entry) -> EntryException | None:
        """The Exception kept for an inherited Entry, or None if it doesn't have one."""
        found = self._inherited_from(entry)
        if found is None or entry not in self.daughter_of(found[0]).lexicon:
            return None
        return found[0]._exceptions.get(entry.id)

    def entry_of(self, exception: EntryException) -> Entry:
        """The inherited Entry an Exception is for.

        :raises ValueError: If the Exception isn't in this Project, or stopped counting.
        """
        descent = self._exception_descent(exception)
        entry = self._exception_entry(descent, self.daughter_of(descent), exception.entry_id)
        assert entry is not None
        return entry

    def add_exception(self, entry: Entry, form: Form | None=None, definitions: Iterable[DefinitionContent] | None=None,
                      stage: "IntermediateStage | None | EllipsisType"=...) -> EntryException:
        """Keep a hand-edited Form, Definitions, or both for an inherited Entry, so Recalculation puts them back.

        It's attached to the link that made the Entry, at `stage`, or at the end for None. Left out, a new one goes at the end and
        one that's there stays where it is. A Form kept at a Stage is the Form there, and the Changes after the Stage still run on it.
        If the Entry already has an Exception, the parts given here replace that one's, it keeps the parts that aren't given,
        and it keeps its ID. The Entry itself isn't changed: this only says what to keep.

        :raises ValueError: If neither part is given, the Definitions are empty, the Entry isn't an inherited Entry in this Project,
            or the Stage isn't on the Entry's link.
        """
        if form is None and definitions is None:
            raise ValueError("Give the Form, the Definitions, or both, to keep as an Exception")
        descent = self._inheriting_link(entry)
        if entry.made_by is not None and stage is not ...:
            # An Entry a split made only exists after its split, so its Exception goes at the end of the link.
            stage = None
        existing = descent._exceptions.get(entry.id)
        stage_id = self._stage_id(descent, existing, stage)
        kept_definitions = tuple(definitions) if definitions is not None else None
        if existing is None:
            exception = EntryException(self._new_id(), descent.id, entry.id, form, kept_definitions, stage_id)
        else:
            exception = existing._with(form if form is not None else existing.form,
                                       kept_definitions if kept_definitions is not None else existing.definitions)._at(stage_id)
        descent._exceptions[entry.id] = exception
        return exception

    def keep_edits(self, entry: Entry, before: EntryContent, stage: "IntermediateStage | None | EllipsisType"=...) -> EntryException | None:
        """Keep whatever was hand-edited on an inherited Entry since `before` as its Exception, and give back the Exception, if any.

        Take `before` with EntryContent.of(entry) just before editing. The Form and the Definitions are each kept if they changed since then,
        and dropped from the Exception if they were edited back to what Recalculation would make. A part that wasn't touched stays as it was,
        so a stale Form, left over from before the parent changed, isn't kept by accident.
        `stage` attaches it at an Intermediate Stage, or at the end for None, like add_exception. Then an edited Form is the Form at the Stage,
        and it's dropped if it's what the Changes before the Stage make.
        Nothing happens for an Entry that isn't inherited, so it's safe to call after editing any Entry.

        :raises ValueError: If the Stage isn't on the Entry's link.
        """
        found = self._inherited_from(entry)
        if found is None or entry not in self.daughter_of(found[0]).lexicon:
            return None
        descent, _ = found
        if entry.made_by is not None and stage is not ...:
            # An Entry a split made only exists after its split, so its Exception goes at the end of the link (see add_exception).
            stage = None
        now = EntryContent.of(entry)
        existing = self.exception_of(entry)
        stage_id = self._stage_id(descent, existing, stage)
        computed = self.computed(entry, self._stage_by_id(descent, stage_id))
        form = existing.form if existing is not None else None
        definitions = existing.definitions if existing is not None else None
        if now.form != before.form:
            form = None if computed is not None and now.form == computed.form else now.form
        if now.definitions != before.definitions:
            # Kept Definitions go on at the end of the link, wherever the Exception is, so they're compared with what the whole link makes.
            at_end = self.computed(entry) if stage_id is not None else computed
            definitions = None if at_end is not None and now.definitions == at_end.definitions else now.definitions
        if form is None and definitions is None:
            if existing is not None:
                self.remove_exception(existing)
            return None
        if existing is None:
            exception = EntryException(self._new_id(), descent.id, entry.id, form, definitions, stage_id)
        else:
            exception = existing._with(form, definitions)._at(stage_id)
        descent._exceptions[entry.id] = exception
        return exception

    def exception_link(self, entry: Entry) -> Descent | None:
        """The link an inherited Entry's Exception goes on, which is the one its first inherited Etymon came down, or None if it isn't inherited.

        Its Stages are where the Exception can be attached (see add_exception).
        """
        found = self._inherited_from(entry)
        return found[0] if found is not None and entry in self.daughter_of(found[0]).lexicon else None

    def exception_stage(self, exception: EntryException) -> IntermediateStage | None:
        """The Intermediate Stage an Exception is attached at, or None if it's at the end of its link.

        :raises ValueError: If the Exception isn't in this Project.
        """
        return self._stage_by_id(self._exception_descent(exception), exception.stage_id)

    def exceptions_at(self, stage: IntermediateStage) -> list[EntryException]:
        """The Exceptions attached at a Stage, oldest first.

        :raises ValueError: If the Stage isn't on a link in this Project.
        """
        return [e for e in self.exceptions(self.descent_of_stage(stage)) if e.stage_id == stage.id]

    def attach_exception(self, exception: EntryException, stage: IntermediateStage | None) -> EntryException:
        """Move an Exception to an Intermediate Stage on its link, or to the end for None, and give back the moved one.

        It keeps its ID and what it keeps. A kept Form then goes on at the new place, so the Changes after it run on it.

        :raises ValueError: If the Exception isn't in this Project, or the Stage isn't on its link.
        """
        descent = self._exception_descent(exception)
        moved = exception._at(self._stage_id(descent, exception, stage))
        descent._exceptions[exception.entry_id] = moved
        return moved

    def remove_exception(self, exception: EntryException):
        """Take an Exception off its link. The Entry goes back to what the Changes make the next time the daughter is Recalculated.

        :raises ValueError: If the Exception isn't in this Project.
        """
        descent = self._exception_descent(exception)
        del descent._exceptions[exception.entry_id]

    def computed(self, entry: Entry, stage: IntermediateStage | None=None) -> EntryContent | None:
        """What Recalculation would make of an inherited Entry without its Exception, from its parent Entry as it is now.

        With `stage`, a Stage on the Entry's link, it's the Form at that Stage instead of the end.
        None if the Entry isn't inherited, or its parent Entry is gone, like for an Entry a Change made (see made_by), which
        Recalculation makes again from the Change each time. Nothing in the daughter changes.
        """
        found = self._inherited_from(entry)
        if found is None:
            return None
        descent, earlier_id = found
        earlier = self.parent_of(descent).lexicon.get(earlier_id)
        until = stage.position if stage is not None and any(s is stage for s in descent._stages) else None
        if earlier is None:
            return None
        until = stage.position if stage is not None and any(s is stage for s in descent._stages) else None
        if entry.made_by is not None:
            # An Entry a split made is what the Changes make of its part of the parent Entry (polysemy.py).
            part = evolve_part(self, descent, earlier, entry.made_by, until)
            return EntryContent(part.form, part.definitions) if part is not None else None
        draft = self.evolve(descent, earlier, until=until)
        return EntryContent(draft.form, draft.definitions)

    def competing_forms(self, entry: Entry) -> list[CompetingForm]:
        """The Form each parent gives an inherited Entry, before any Exception, one per inherited Etymon. See competing_forms.py.

        An Entry has more than one when a parent Entry on another link shares an ancestor with it, so Recalculation joined them.
        """
        return competing_forms(self, entry)

    def has_competing_forms(self, entry: Entry) -> bool:
        """Whether an Entry's parents give it different Forms, picked or not."""
        return has_competing_forms(self, entry)

    def is_unpicked(self, entry: Entry) -> bool:
        """Whether an Entry has Competing Forms and none picked yet, so it's flagged. A Form kept as an Exception counts as the pick."""
        return is_unpicked(self, entry)

    def unpicked_entries(self, daughter: "Language") -> list[Entry]:
        """The daughter's Entries with Competing Forms and none picked yet, in Lexicon order.

        :raises ValueError: If the Language isn't in the Project.
        """
        self._check(daughter)
        if len(self.links_into(daughter)) < 2:
            return []
        return [entry for entry in daughter.lexicon if is_unpicked(self, entry)]

    def pick_form(self, entry: Entry, form: Form) -> EntryException:
        """Pick an Entry's Form, usually one of its Competing Forms, and keep it as the Entry's Exception so Recalculation keeps it.

        It sets the Entry's Form now too, so you don't have to Recalculate to see it. A pick that's one of the parents' Forms also
        takes that parent's Paradigm for its Irregular Forms. Picking again replaces the pick, and removing the Exception unpicks it.
        The pick always goes at the end of the link, so it's the Form the Entry ends up with. If the Entry's Exception was at an
        Intermediate Stage, it moves to the end, and the pick replaces the Form it kept there.

        :raises ValueError: If the Entry isn't an inherited Entry in this Project.
        """
        exception = self.add_exception(entry, form=form, stage=None)
        self.daughter_of(self._inheriting_link(entry)).lexicon.edit(entry, form=form)
        return exception

    def recalculated(self, entry: Entry) -> EntryContent | None:
        """What Recalculation would give an inherited Entry now, with its Exception, from its parent Entry as it is now.

        A Form kept at a Stage has the Changes after the Stage run on it, so this is the way to fold any Exception into its Entry,
        like when its link goes. None if the Entry isn't inherited, or its parent Entry is gone. Nothing in the daughter changes.
        """
        found = self._inherited_from(entry)
        if found is None or entry not in self.daughter_of(found[0]).lexicon:
            return None
        descent, earlier_id = found
        earlier = self.parent_of(descent).lexicon.get(earlier_id)
        exception = descent._exceptions.get(entry.id)
        if earlier is None:
            return None
        draft = self._evolve_inherited(descent, earlier, entry)
        if draft is None:
            return None
        content = EntryContent(draft.form, draft.definitions)
        return exception.apply(content) if exception is not None else content

    def earlier_entry(self, etymon: Etymon) -> "tuple[Language, Entry] | None":
        """Find an Etymon's earlier Entry and the Language it's in, or None if it was removed."""
        for language in self._languages():
            entry = language.lexicon.get(etymon.earlier_entry_id)
            if entry is not None:
                return language, entry
        return None

    def borrow(self, entry: Entry, borrower: "Language", form: Form | str | None=None, follows_source: bool=False) -> Entry:
        """Borrow an Entry from another Language as a Loanword, and get back the new Entry in the borrower's Lexicon.

        The new Entry has the source Entry's Definitions and a Loanword Etymon pointing at it.
        Its Form is `form` when given, like one the user adjusted, or else the source's Form adapted to the borrower (see loanwords.adapt).
        A Loanword isn't inherited, so Recalculation leaves it alone, even when the borrower descends from the source's Language,
        unless it `follows_source`: then each Recalculation updates it from the source (see set_follows_source).

        :raises ValueError: If the borrower or the Entry isn't in the Project, or the Entry is already in the borrower's Lexicon.
        """
        self._borrowing_problem(entry, borrower)
        if form is None:
            form = adapt(entry.form, borrower.phonotactics).form
        elif not isinstance(form, Form):
            form = Form.parse(form, borrower.inventory.symbols)
        lexicon = borrower.lexicon
        loanword = lexicon._add_copy(entry, [Etymon(self._new_id(), EtymonKind.LOANWORD, entry.id, follows_source=follows_source)])
        lexicon.edit(loanword, form=form)
        return loanword

    def calque(self, entry: Entry, borrower: "Language", morphemes: Iterable[Entry], form: Form | str | None=None) -> Entry:
        """Make a Calque of an Entry from another Language, built from the borrower's own Morphemes, and get back the new Entry.

        The new Entry has the source Entry's Definitions, `morphemes` as its Morpheme breakdown, and a Calque Etymon pointing at the source.
        Its Form is `form` when given, or else the Morphemes' Forms joined in order (see calque_form).
        Like a Loanword, Recalculation leaves a Calque alone.

        :raises ValueError: If the borrower or the Entry isn't in the Project, the Entry is already in the borrower's Lexicon,
            there are no Morphemes, or one of them isn't a Root or Affix in the borrower's Lexicon.
        """
        self._borrowing_problem(entry, borrower)
        morphemes = list(morphemes)
        if not morphemes:
            raise ValueError(f"A Calque has to be built from at least one of {borrower.name}'s Morphemes")
        lexicon = borrower.lexicon
        # Check every Morpheme before adding anything, so a bad one doesn't leave a half-made Calque behind.
        for morpheme in morphemes:
            if lexicon.get(morpheme.id) is not morpheme:
                raise ValueError(f"/{morpheme.form}/ isn't in {borrower.name}'s Lexicon, so a Calque there can't be built from it")
            if not morpheme.is_morpheme:
                raise ValueError(f"/{morpheme.form}/ is a word, so it can't be one of the Morphemes. Make it a Root or Affix first")
        if form is None:
            form = calque_form(morphemes)
        elif not isinstance(form, Form):
            form = Form.parse(form, borrower.inventory.symbols)
        calque = lexicon._add_copy(entry, [Etymon(self._new_id(), EtymonKind.CALQUE, entry.id)])
        lexicon.edit(calque, form=form)
        lexicon.set_morphemes(calque, morphemes)
        return calque

    def add_etymon(self, entry: Entry, earlier: Entry, kind: EtymonKind=EtymonKind.LOANWORD) -> Etymon:
        """Say that an Entry also came from `earlier`, an Entry in another Language, and get back the new Etymon.

        It goes after the Entry's other Etymons, so a compound or a blend can list each of the words it came from.
        Only a Borrowing (a Loanword or a Calque) can be added by hand.
        Inherited Etymons follow Descent links, so only Recalculation adds them.

        :raises ValueError: If either Entry isn't in the Project, they're in the same Language,
            the kind is inherited, or `earlier` is already one of the Entry's Etymons.
        """
        kind = EtymonKind(kind)
        if kind is EtymonKind.INHERITED:
            raise ValueError("Inherited Etymons come from Recalculating the daughter, so they can't be added by hand")
        language = self.language_of(entry)
        if language is None:
            raise ValueError(f"/{entry.form}/ isn't in this Project")
        self._borrowing_problem(earlier, language)
        if any(etymon.earlier_entry_id == earlier.id for etymon in entry.etymons):
            raise ValueError(f"/{earlier.form}/ is already one of /{entry.form}/'s Etymons")
        etymon = Etymon(self._new_id(), kind, earlier.id)
        language.lexicon._set_etymons(entry, [*entry.etymons, etymon])
        return etymon

    def remove_etymon(self, entry: Entry, etymon: Etymon):
        """Take a Borrowing, or an inherited Etymon that's been detached (see detach), off an Entry's Etymons.

        An Entry left with none is a Coinage.

        :raises ValueError: If the Entry isn't in the Project, the Etymon isn't one of its Etymons,
            or it's inherited down a link, since Recalculation would only put it back.
        """
        language = self.language_of(entry)
        if language is None:
            raise ValueError(f"/{entry.form}/ isn't in this Project")
        if etymon not in entry.etymons:
            raise ValueError(f"Etymon {etymon.id} isn't one of /{entry.form}/'s Etymons")
        if etymon.kind is EtymonKind.INHERITED and etymon.descent_id is not None:
            raise ValueError("Inherited Etymons come from Recalculating the daughter, so removing one would only bring it back. Detach the daughter first")
        language.lexicon._set_etymons(entry, [e for e in entry.etymons if e != etymon])

    def set_follows_source(self, entry: Entry, etymon: Etymon, follows: bool=True) -> Etymon:
        """Turn "follow source" on or off for a Loanword Etymon, and give back the Etymon as it is now (Etymons are frozen, so it's a new one).

        A followed Loanword is updated from its source each time its Language is Recalculated, running the adaptation again.
        Only a Loanword on an Entry that isn't inherited can follow its source, and an Entry follows at most one:
        turning it on turns it off for the Entry's other Etymons. See follow_source.py.

        :raises ValueError: If the Entry isn't in the Project, the Etymon isn't one of its own,
            or it's turned on for one that can't follow (a Calque, an inherited Etymon or Entry, or a source that was removed).
        """
        return follow_source.set_follows_source(self, entry, etymon, follows)

    def follow_problem(self, entry: Entry, etymon: Etymon) -> str | None:
        """Why set_follows_source would refuse to turn following on for this Etymon, or None if it wouldn't."""
        return follow_source.follow_problem(self, entry, etymon)

    def is_borrowing_out_of_date(self, entry: Entry) -> bool:
        """Whether an Entry follows a source that changed, so Recalculating its Language would update it."""
        return follow_source.is_borrowing_out_of_date(self, entry)

    def out_of_date_borrowings(self, language: "Language") -> list[Entry]:
        """The followed Loanwords in a Language whose sources changed, so Recalculating it would update them, in Lexicon order."""
        return follow_source.out_of_date_borrowings(self, language)

    def out_of_date_lenders(self, language: "Language") -> "list[Language]":
        """The Languages whose Entries the out-of-date followed Loanwords in `language` come from, in Project order."""
        ids = set()
        for entry in self.out_of_date_borrowings(language):
            etymon = follow_source.followed_etymon(entry)
            found = self.earlier_entry(etymon) if etymon is not None else None
            if found is not None:
                ids.add(found[0].id)
        return [lender for lender in self._languages() if lender.id in ids]

    def follows_any_source(self, language: "Language") -> bool:
        """Whether any Entry in a Language follows a Borrowing's source, so Recalculating it can update something."""
        return any(follow_source.followed_etymon(entry) is not None for entry in language.lexicon)

    def keep_borrowing_edits(self, entry: Entry, before: EntryContent) -> bool:
        """Stop following the source if a followed Loanword's Form or Definitions were hand-edited since `before`, and say whether it stopped.

        Like keep_edits, take `before` with EntryContent.of(entry) just before editing. Safe to call after editing any Entry.
        """
        return follow_source.keep_borrowing_edits(self, entry, before)

    def lenders(self, borrower: "Language") -> "list[Language]":
        """Every Language that `borrower` can take a Loanword or a Calque from, which is every other one, in Project order."""
        return [language for language in self._languages() if language is not borrower]

    def language_of(self, entry: Entry) -> "Language | None":
        """Find which of the Project's Languages has an Entry in its Lexicon, or None if none of them do."""
        return next((language for language in self._languages() if language.lexicon.get(entry.id) is entry), None)

    def _link_problem(self, parent: "Language", daughter: "Language") -> str | None:
        # Why the link can't be made, or None if it can. Loading uses this too, to catch broken files.
        languages = self._languages()
        if parent not in languages or daughter not in languages:
            return "Both Languages have to be in the Project"
        if parent is daughter:
            return f"{parent.name} can't descend from itself"
        if any(d.parent_id == parent.id and d.daughter_id == daughter.id for d in self._links.values()):
            return f"{daughter.name} already descends from {parent.name}"
        if daughter in self.ancestors(parent):
            return f"{parent.name} already descends from {daughter.name}, so this would make a loop"
        return None

    def _borrowing_problem(self, entry: Entry, borrower: "Language"):
        # A Borrowing takes an Entry from another Language in the Project.
        self._check(borrower)
        source = self.language_of(entry)
        if source is None:
            raise ValueError(f"/{entry.form}/ isn't in this Project")
        if source is borrower:
            raise ValueError(f"/{entry.form}/ is already in {borrower.name}, so it can't be borrowed into it")

    def _language_removed(self, language: "Language"):
        # Drop every link to or from a removed Language. Its daughters are detached from it, the same as with detach.
        for descent in [d for d in self._links.values() if language.id in (d.parent_id, d.daughter_id)]:
            if descent.parent_id == language.id:
                detach_link(self, descent)
            else:
                del self._links[descent.id]

    def _rebuild(self, descent: Descent, entry: Entry, earlier: Entry, form: Form, definitions: Iterable[DefinitionContent]) -> bool:
        # Rebuild an inherited Entry that's already there from its parent Entry and the evolved Form and Definitions, then put its Exception on.
        # Its Definitions keep their IDs, matched up by position. Say whether anything changed.
        lexicon = self.daughter_of(descent).lexicon
        exception = descent._exceptions.get(entry.id)
        content = EntryContent(form, tuple(definitions))
        if exception is not None:
            content = exception.apply(content)
        return lexicon._copy_into(entry, _stand_in(earlier, content.form, content.definitions), content.form)

    def _join(self, descent: Descent, entry: Entry, earlier: Entry):
        # Give an inherited Entry another inherited Etymon, for a parent Entry on another link that shares an ancestor with it.
        # It goes last, so the Entry still takes its Form, Definitions, and Grammar from its first link.
        etymon = Etymon(self._new_id(), EtymonKind.INHERITED, earlier.id, descent.id)
        self.daughter_of(descent).lexicon._set_etymons(entry, [*entry.etymons, etymon])

    def _takes_from(self, descent: Descent, entry: Entry) -> bool:
        # Whether Recalculation rebuilds an inherited Entry from this link: the one its first inherited Etymon is on.
        found = self._inherited_from(entry)
        return found is None or found[0] is descent

    def _rebuild_from_first(self, entry: Entry):
        # An Entry that lost its first inherited Etymon now takes everything from the next one, so rebuild it from there.
        found = self._inherited_from(entry)
        if found is None:
            return
        descent, earlier_id = found
        parent = self.parent_of(descent)
        earlier = parent.lexicon.get(earlier_id)
        if earlier is not None:
            draft = self.evolve(descent, earlier)
            self._rebuild(descent, entry, earlier, draft.form, draft.definitions)
            carry_grammar(parent.grammar, self.daughter_of(descent).grammar, earlier, entry)

    def _picked_link(self, entry: Entry, form: Form) -> tuple[Descent, Entry] | None:
        # The link and parent Entry whose Form was picked for an Entry with Competing Forms, or None if it isn't one of theirs.
        candidates = competing_forms(self, entry)
        if len({candidate.form for candidate in candidates}) < 2:
            return None
        return next(((c.descent, c.earlier) for c in candidates if c.form == form), None)

    def _evolve_inherited(self, descent: Descent, earlier: Entry, entry: Entry | None) -> Draft | None:
        # What Recalculation makes of a parent Entry for the daughter's `entry`, putting on a Form its Exception keeps at a Stage.
        # A Form kept at the end goes on later, in _rebuild. An Entry a split made is its part of the parent Entry, or None if the split doesn't make it.
        if entry is not None and entry.made_by is not None:
            return evolve_part(self, descent, earlier, entry.made_by)
        exception = descent._exceptions.get(entry.id) if entry is not None else None
        stage = self._stage_by_id(descent, exception.stage_id) if exception is not None else None
        if exception is None or stage is None or exception.form is None:
            return self.evolve(descent, earlier)
        return self._evolve_keeping(descent, earlier, exception, stage.position)

    def _evolve_keeping(self, descent: Descent, earlier: Entry, exception: EntryException, position: int, until: int | None=None) -> Draft:
        # Run the link's enabled Changes on a parent Entry, putting the Exception's kept Form on after `position` of them.
        assert exception.form is not None
        draft = self.evolve(descent, earlier, until=position).with_form(exception.form)
        for change in self.changes(descent)[position:until]:
            if change.enabled:
                draft = change.run(draft)
        return draft

    def _kept_form(self, descent: Descent, earlier: Entry, at_stage_only: bool=False
                   ) -> "tuple[EntryException, int, IntermediateStage | None] | None":
        # The Exception that keeps a Form for the Entry a parent Entry gives the daughter down this link, if there's one,
        # with how many of the live Changes run before it goes on, and its Stage. `at_stage_only` leaves out ones at the end.
        daughter = self.daughter_of(descent)
        for exception in descent._exceptions.values():
            if exception.form is None:
                continue
            entry = self._exception_entry(descent, daughter, exception.entry_id)
            if entry is None or entry.made_by is not None or not any(e.kind is EtymonKind.INHERITED and e.descent_id == descent.id and e.earlier_entry_id == earlier.id
                                        for e in entry.etymons):
                continue
            stage = self._stage_by_id(descent, exception.stage_id)
            if stage is None and at_stage_only:
                return None
            return exception, stage.position if stage is not None else len(self.changes(descent)), stage
        return None

    def _stage_by_id(self, descent: Descent, stage_id: int | None) -> IntermediateStage | None:
        # The Stage on the link with this ID. An ID that isn't one counts as the end of the link.
        return next((s for s in descent._stages if s.id == stage_id), None) if stage_id is not None else None

    def _stage_id(self, descent: Descent, existing: EntryException | None, stage: "IntermediateStage | None | EllipsisType") -> int | None:
        # Where an Exception goes: `stage` (None for the end), or where `existing` is when it's left out (...).
        if stage is ...:
            return existing.stage_id if existing is not None else None
        if stage is None:
            return None
        assert isinstance(stage, IntermediateStage)
        if not any(s is stage for s in descent._stages):
            raise ValueError(f"Stage {stage.id} isn't on the link the Entry comes down, so its Exception can't go there")
        return stage.id

    def _inherited_from(self, entry: Entry) -> tuple[Descent, int] | None:
        # The link that made an inherited Entry, and the ID of the parent Entry it came from. The first inherited Etymon counts.
        for etymon in entry.etymons:
            if etymon.kind is EtymonKind.INHERITED and etymon.descent_id is not None:
                descent = self._links.get(etymon.descent_id)
                if descent is not None:
                    return descent, etymon.earlier_entry_id
        return None

    def _inheriting_link(self, entry: Entry) -> Descent:
        found = self._inherited_from(entry)
        if found is None or entry not in self.daughter_of(found[0]).lexicon:
            raise ValueError(f"Entry {entry.id} isn't an inherited Entry in this Project, so it can't have an Exception")
        return found[0]

    def _exception_entry(self, descent: Descent, daughter: "Language", entry_id: int) -> Entry | None:
        # The Entry an Exception on this link is for, if it's still in the daughter and still came down this link.
        entry = daughter.lexicon.get(entry_id)
        if entry is None:
            return None
        found = self._inherited_from(entry)
        return entry if found is not None and found[0] is descent else None

    def _exception_descent(self, exception: EntryException) -> Descent:
        descent = self._links.get(exception.descent_id)
        if descent is None or descent._exceptions.get(exception.entry_id) is not exception:
            raise ValueError(f"Exception {exception.id} isn't in this Project")
        return descent

    def _move_exception(self, exception: EntryException, descent: Descent, entry_id: int | None=None,
                        stage_id: "int | None | EllipsisType"=..., form: "Form | None | EllipsisType"=...) -> EntryException:
        # Move an Exception onto another link, for `entry_id` there (the same Entry by default), keeping its ID and what it keeps,
        # or `form` in place of its Form when that's given, like Detach folding a Form kept at a Stage. Detach and Promotion both do this.
        # It goes at `stage_id`, or stays at its Stage when that's left out,
        # but only if the Stage is on the new link: a Stage from another link would be a broken file, so it goes at the end then.
        old = self._links.get(exception.descent_id)
        if old is not None and old._exceptions.get(exception.entry_id) is exception:
            del old._exceptions[exception.entry_id]
        stage_id = exception.stage_id if stage_id is ... else stage_id
        if self._stage_by_id(descent, stage_id) is None:
            stage_id = None
        moved = replace(exception, descent_id=descent.id, entry_id=exception.entry_id if entry_id is None else entry_id, stage_id=stage_id,
                        form=exception.form if form is ... else form)
        descent._exceptions[moved.entry_id] = moved
        return moved

    def _restore_exception(self, descent: Descent, exception: EntryException):
        # Put back an Exception loaded from a file, keeping its ID.
        descent._exceptions[exception.entry_id] = exception

    def _restore(self, descent: Descent):
        # Put back a link loaded from a file, keeping its ID.
        self._links[descent.id] = descent

    def _restore_change(self, descent: Descent, change: LanguageChange):
        # Put back a Change loaded from a file, keeping its ID. They're loaded in order, so it goes on the end.
        descent._changes.append(change)

    def _insert(self, descent: Descent, change: LanguageChange, index: int | None):
        # Put a new Change at `index` among the live ones, or on the end.
        descent._changes.append(change)
        if index is not None:
            self.move_change(change, index)
        # Stages after it move along, so the same Changes stay before each one. One right where it goes stays before it.
        self._shift_stages(descent, self.changes(descent).index(change), 1)

    def _restore_grammar_exception(self, descent: Descent, exception: GrammarException):
        # Put back a Grammar Exception loaded from a file, keeping its ID.
        descent._grammar_exceptions[exception.key] = exception

    def _restore_stage(self, descent: Descent, stage: IntermediateStage):
        # Put back a Stage loaded from a file, keeping its ID. They're loaded in order, so it goes on the end.
        descent._stages.append(stage)

    def _clamp(self, descent: Descent, position: int | None) -> int:
        # Keep a Stage's position on the link: from before the first Change to after the last.
        count = len(self.changes(descent))
        return count if position is None else max(0, min(position, count))

    def _place(self, descent: Descent, stage: IntermediateStage):
        # Put a Stage after every other one at or before its position, so the list stays in order.
        others = [s for s in descent._stages if s is not stage]
        index = sum(1 for s in others if s.position <= stage.position)
        descent._stages = others[:index] + [stage] + others[index:]

    def _shift_stages(self, descent: Descent, index: int, by: int):
        # A Change was added or removed at `index` among the live ones, so move the Stages after it to keep the same Changes before them.
        # Moving a Change doesn't call this, so Stages keep their place when Changes are reordered around them.
        for stage in descent._stages:
            if stage._position > index:
                stage._position += by

    def _check_descent(self, descent: Descent):
        if self._links.get(descent.id) is not descent:
            raise ValueError(f"Descent {descent.id} isn't in this Project")

    def _language(self, id: int) -> "Language":
        return next(language for language in self._languages() if language.id == id)

    def _check(self, language: "Language"):
        if language not in self._languages():
            raise ValueError(f"{language.name} isn't in this Project")

    def __iter__(self) -> Iterator[Descent]:
        return iter(list(self._links.values()))

    def __len__(self) -> int:
        return len(self._links)

def _draft_keys(grammar: GrammarDraft) -> "Iterator[tuple[GrammarRecordKind, tuple[int, int]]]":
    # Every record in a Grammar draft, by kind and key.
    for part_of_speech in grammar.parts_of_speech:
        yield GrammarRecordKind.PART_OF_SPEECH, part_of_speech.key
    for category in grammar.categories:
        yield GrammarRecordKind.CATEGORY, category.key
        for value in category.values:
            yield GrammarRecordKind.VALUE, value.key
    for inflection_class in grammar.inflection_classes:
        yield GrammarRecordKind.INFLECTION_CLASS, inflection_class.key
        for rule in inflection_class.rules:
            yield GrammarRecordKind.INFLECTION_RULE, rule.key

def _grammar_records(grammar) -> "list[GrammarRecord]":
    # Every record a daughter can inherit, in a Grammar.
    return [*grammar.parts_of_speech, *grammar.categories, *(v for c in grammar.categories for v in c.values), *grammar.inflection_classes,
            *grammar.inflection_rules]

def _put_kept(draft: LanguageDraft, kept: "Mapping[int, tuple[Form, int]]", index: int) -> LanguageDraft:
    # Put on the kept Forms that go on after `index` of the Changes.
    if not any(position == index for _, position in kept.values()):
        return draft
    return draft.with_entries(d.with_form(kept[d.earlier.id][0]) if d.earlier.id in kept and kept[d.earlier.id][1] == index else d
                              for d in draft.entries)

def _affix_lookup(entries: Mapping[int, Entry], made: Mapping[tuple[int, int], Entry]) -> "Callable[[RuleDraft], Entry | None]":
    # The daughter's Entry for a drafted rule's Affix: inherited from the parent's Affix down the link, or made by a Change on it.
    return lambda rule: made.get(rule.affix_made_by) if rule.affix_made_by is not None else entries.get(rule.affix_id)

def _stand_in(earlier: Entry, form: Form, definitions: Iterable[DefinitionContent]) -> Entry:
    # The Lexicon copies an inherited Entry from an Entry, so what the Changes and the Exception made goes in a stand-in that's never added anywhere.
    return Entry(earlier.id, form, [Definition(0, d.glosses, d.terms, d.description, d.concept_reference) for d in definitions])

def calque_form(morphemes: Iterable[Entry]) -> Form:
    """The Form a Calque starts with: its Morphemes' Forms joined in order.

    Affixes are joined on like Roots, so an Infix or a Circumfix isn't put inside the Root. The Form can be changed after.
    """
    return Form(phoneme for morpheme in morphemes for phoneme in morpheme.form.phonemes)

__all__ = ["CompetingForm", "Descent", "Descents", "DetachReport", "ExceptionStep", "IntermediateStage", "PreviewRow", "RecalculationReport", "Trace",
           "TraceStep", "calque_form"]
