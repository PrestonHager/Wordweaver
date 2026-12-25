# promote.py
#
# Promotion: turning an Intermediate Stage into a full Language, which splits its Descent link in two at the Stage.
# The new Language goes between the parent and the daughter, the Changes before the Stage go on the link into it,
# and the ones after go on the link out of it, in order. Exceptions attached at or before the Stage move into it as hand edits.
# split_link does the splitting, so suggesting a shared ancestor (#90) can split a link the same way.

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from descent_exception import EntryException
from intermediate_stage import IntermediateStage
from language_change import LanguageChange, Scope
from lexicon import Entry, EtymonKind
from sound_change import NotationError, SoundChange, parse_notation

if TYPE_CHECKING:
    from descent import Descent, Descents
    from wordweaver_project import Language, LanguageKind, Project

@dataclass(frozen=True)
class PromotionPlan:
    """What promoting a Stage would do, so the user can be asked first.

    `before` and `after` count the Changes that go on the link into the new Language and the link out of it.
    `moved` counts the Exceptions attached at or before the Stage, which move into the new Language as hand edits,
    and `stays` the ones after it, which stay on the daughter.
    """
    parent: "Language"
    daughter: "Language"
    before: int
    after: int
    moved: int
    stays: int

def promotion_plan(descents: "Descents", stage: IntermediateStage) -> PromotionPlan:
    """What promote_stage would do with a Stage, without doing it.

    :raises ValueError: If the Stage isn't on a link in this Project.
    """
    descent = descents.descent_of_stage(stage)
    moving = _moving_exceptions(descents, descent, stage)
    return PromotionPlan(descents.parent_of(descent), descents.daughter_of(descent), len(descents.changes_before(stage)),
                         len(descents.changes_after(stage)), len(moving), len(descents.exceptions(descent)) - len(moving))

def promote_stage(project: "Project", stage: IntermediateStage, name: str | None=None, kind: "LanguageKind | None"=None) -> "Language":
    """Turn an Intermediate Stage into a full Language between its link's parent and daughter, and give back the new Language.

    The new Language is named after the Stage unless `name` is given, and has the parent's Language Kind unless `kind` is.
    It's made like a daughter of the parent, and its Lexicon is the Stage's Lexicon. See split_link for the rest.
    The Stage itself goes, since the new Language takes its place. Stages before it stay on the link into the new Language,
    and the ones after it go on the link out of it.

    :raises ValueError: If the Stage isn't on a link in this Project, or a Change after it can't be read against the new Language.
    """
    descent = project.descents.descent_of_stage(stage)
    return split_link(project, descent, stage.position, name or stage.name, kind, stage)

def split_link(project: "Project", descent: "Descent", position: int, name: str, kind: "LanguageKind | None"=None,
               stage: IntermediateStage | None=None) -> "Language":
    """Split a Descent link in two after `position` of its Changes, with a new Language in the middle, and give back the new Language.

    - **The new Language** gets a copy of the parent's sounds (Phoneme Inventory, Phoneme Classes, Suprasegmentals, and Phonotactics)
      so the later Changes read the same way. Its Grammar comes down the link into it when it's Recalculated, like any daughter's.
      It has the parent's Language Kind unless `kind` is given.
    - **The link into it** is a new link from the parent. It gets the Changes before `position`, in order, and the Stages before the split.
      The new Language is Recalculated down it straight away, so its Lexicon is what the link made at that point.
    - **The link out of it** is the old link, which keeps its ID and now starts at the new Language. It keeps the Changes after `position`,
      in order, read again against the new Language, and the Stages after the split, moved back by `position`.
      Their Scopes point at the new Language's Entries, Parts of Speech, and Inflection Classes with the same names.
    - **Exceptions** attached at a Stage before the split move to the new Language as hand edits, on the link into it,
      at the same Stage. With `stage`, the Stage being promoted, the ones at it go at the end of the link into the new Language.
      The ones at the end of the old link or at a later Stage stay with the daughter.
    - **The daughter's inherited Etymons** down the old link now point at the new Language's Entries.
    - **The daughter's Inherited Grammar** now comes from the new Language's records (see Descents.rebase_grammar), keeping its IDs.

    `stage` says where the split falls among the Stages at `position`: the ones before it go into the new Language and the ones after it stay,
    and the Stage itself is removed. Without it, every Stage at `position` stays on the link out of the new Language, at its start.
    The daughter's Forms aren't touched. Its link reads a new parent now, so it shows out of date, and Recalculating it gives the same Forms.
    New Entries in the new Language get their parent Entry's Tags, so Tag filters on the later Changes still pick the same Entries.

    :raises ValueError: If the link isn't in this Project, or a Change after `position` can't be read against the new Language.
        Nothing changes then.
    """
    return _split(project, descent, position, name, kind, stage)

def _split(project: "Project", descent: "Descent", position: int, name: str, kind: "LanguageKind | None"=None,
           stage: IntermediateStage | None=None, siblings: "Iterable[Descent]"=()) -> "Language":
    # split_link, and with `siblings`, also hang other links from the same parent off the new Language (see shared_ancestor).
    # Each sibling's first `position` live Changes are dropped, since they're the same as the ones on the link into the new Language,
    # and the rest are read against it the same as the split link's. Its Stages before the split go on the link into the new Language,
    # unless one with the same name and place is already there. The caller checks the siblings first: same parent, the same first Changes,
    # and no Exception at a Stage before the split, on the split link or a sibling, since those would move into every daughter.
    descents = project.descents
    descents._check_descent(descent)
    siblings = list(siblings)
    for sibling in siblings:
        descents._check_descent(sibling)
    if stage is not None and descents.descent_of_stage(stage) is not descent:
        raise ValueError(f"Stage {stage.id} isn't on that link")
    parent, daughter = descents.parent_of(descent), descents.daughter_of(descent)
    live = descents.changes(descent)
    position = max(0, min(position, len(live)))
    late = live[position:]
    stages = descents.stages(descent)
    if stage is not None:
        split = stages.index(stage)
        first_stages, second_stages = stages[:split], stages[split + 1:]
    else:
        first_stages = [s for s in stages if s.position < position]
        second_stages = [s for s in stages if s.position >= position]
    moving = _moving_exceptions(descents, descent, stage, first_stages)
    sibling_late = {sibling.id: descents.changes(sibling)[position:] for sibling in siblings}

    # First, make the new Language and check every later Change reads the same against it, before anything else changes.
    middle = project.add_language(name, kind if kind is not None else parent.kind)
    copy_sounds(parent, middle, project._new_id)
    try:
        rules = {change.id: parse_notation(change.notation, middle.inventory.symbols, middle.classes, middle.name, middle.phonotactics)
                 for change in [*late, *(c for changes in sibling_late.values() for c in changes)] if isinstance(change, SoundChange)}
    except NotationError as e:
        project.remove_language(middle)
        raise ValueError(f"A Change after the split can't be read in {name}: {e}") from e

    # Then the link into it takes the early Changes, the ones that stopped counting (they name the parent's things), and the early Stages.
    first = descents.link(parent, middle)
    first._changes = [change for change in descent._changes if change not in late]
    first._stages = first_stages
    descent._changes = list(late)
    descent._stages = second_stages
    for later in second_stages:
        later._position = max(0, later._position - position)
    for sibling in siblings:
        shared = descents.changes(sibling)[:position]
        sibling._changes = [change for change in sibling._changes if not any(change is s for s in shared)]
        for early in [s for s in sibling._stages if s.position < position]:
            if not any(s.name == early.name and s.position == early.position for s in first._stages):
                descents._place(first, early)
        sibling._stages = [s for s in sibling._stages if s.position >= position]
        for later in sibling._stages:
            later._position = max(0, later._position - position)

    # Recalculate the new Language, so it has an Entry for each parent Entry, then put the moved Exceptions on its Entries.
    descents.recalculate(middle)
    made = _made_from(middle, first)
    for exception, stage_id in moving:
        earlier_id = _earlier_id(daughter, descent, exception.entry_id)
        entry = made.get(earlier_id) if earlier_id is not None else None
        if entry is not None:
            descents._move_exception(exception, first, entry.id, stage_id)
        else:
            del descent._exceptions[exception.entry_id]
    for earlier_id, entry in made.items():
        earlier = parent.lexicon.get(earlier_id)
        if earlier is not None:
            for tag in (t for t in (parent.lexicon.tags or ()) if t.id in earlier.tag_ids):
                middle.lexicon.tag(entry, tag)
    if moving:
        descents.recalculate(middle)

    # Last, the old link (and each sibling) starts at the new Language, with its Changes pointing at it, and the daughter's Etymons follow.
    _start_at(descents, descent, first, late, parent, middle, made, rules)
    for sibling in siblings:
        _start_at(descents, sibling, first, sibling_late[sibling.id], parent, middle, made, rules)
    return middle

def _start_at(descents: "Descents", descent: "Descent", first: "Descent", late: "list[LanguageChange]", parent: "Language", middle: "Language",
              made: dict[int, Entry], rules: dict):
    # Move a link from the parent to start at the new Language, which inherits down `first`: its Changes read against it,
    # and its daughter's Etymons and Inherited Grammar point at the new Language's Entries and Grammar records.
    for change in late:
        if isinstance(change, SoundChange):
            change._rule = rules[change.id]
        change._scope = _moved_scope(change, parent, middle, made)
    descent._parent_id = middle.id
    lexicon = descents.daughter_of(descent).lexicon
    for entry in lexicon:
        if any(e.descent_id == descent.id for e in entry.etymons):
            lexicon._set_etymons(entry, [_repointed(e, descent, made) for e in entry.etymons])
    # The daughter's Inherited Grammar now comes from the new Language's records, which keep their IDs (#115).
    descents.rebase_grammar(descent, first)

def copy_sounds(parent: "Language", language: "Language", new_id):
    """Give a Language a copy of another's sounds: its Phoneme Inventory with the Frequencies, its Phoneme Classes with their labels and
    Phonemes, its Suprasegmentals and stress rule, and its Syllable Structures and Phonotactic Constraints.

    It's a one-time copy, like a new daughter's Phoneme Inventory, so the two can grow apart after. Allophone Rules aren't copied,
    since they don't change Forms. `new_id` hands out the IDs.
    """
    language.inventory.set_symbols(parent.inventory.symbols)
    for symbol in parent.inventory.symbols:
        language.inventory.set_frequency(symbol, parent.inventory.frequency(symbol))
    classes = language._classes
    # Labels go on after every Class has its name, so two Classes that swapped labels in the parent don't clash on the way.
    for phoneme_class in classes:
        if phoneme_class.is_default:
            phoneme_class._label = ""
    labels = []
    for phoneme_class in parent.classes:
        if phoneme_class.is_default:
            assert phoneme_class._default is not None
            copy = classes.default(phoneme_class._default.key)
            assert copy is not None
            copy._name = phoneme_class.name
        else:
            copy = classes._restore(new_id(), phoneme_class.name)
        if phoneme_class._member_ids is not None:
            copy._restore_members([p.id for p in (language.inventory.get(s) for s in phoneme_class.symbols) if p is not None])
        labels.append((copy, phoneme_class.label))
    for copy, label in labels:
        copy._label = label
    phonotactics = language.phonotactics
    source = parent.phonotactics
    language.suprasegmentals = type(parent.suprasegmentals)(parent.suprasegmentals.stress, parent.suprasegmentals.tones,
                                                            parent.suprasegmentals.length)
    phonotactics.stress_rule = source.stress_rule
    for structure in source.syllable_structures:
        phonotactics._restore(new_id(), structure.notation, structure.long_positions, structure.frequency)
    for c in source.constraints:
        phonotactics._restore_constraint(new_id(), c.atoms, c.part, c.position, c.across_boundaries, c.mode, c.enabled,
                                         c.target, c.target_part, c.feature, c.allowed)

def _moving_exceptions(descents: "Descents", descent: "Descent", stage: IntermediateStage | None,
                       first_stages: "list[IntermediateStage] | None"=None) -> "list[tuple[EntryException, int | None]]":
    # The Exceptions that move into the new Language, each with the Stage ID it goes at there: the same Stage, or the end for `stage`'s own.
    if first_stages is None:
        assert stage is not None
        stages = descents.stages(descent)
        first_stages = stages[:stages.index(stage)]
    before = {s.id for s in first_stages}
    moving = []
    for exception in descents.exceptions(descent):
        if exception.stage_id in before:
            moving.append((exception, exception.stage_id))
        elif stage is not None and exception.stage_id == stage.id:
            moving.append((exception, None))
    return moving

def _made_from(language: "Language", descent: "Descent") -> dict[int, Entry]:
    # The Language's Entries inherited down a link, by the ID of the parent Entry each came from.
    made: dict[int, Entry] = {}
    for entry in language.lexicon:
        for etymon in entry.etymons:
            if etymon.kind is EtymonKind.INHERITED and etymon.descent_id == descent.id:
                made.setdefault(etymon.earlier_entry_id, entry)
    return made

def _earlier_id(daughter: "Language", descent: "Descent", entry_id: int) -> int | None:
    # The parent Entry a daughter Entry came from down a link.
    entry = daughter.lexicon.get(entry_id)
    if entry is None:
        return None
    return next((e.earlier_entry_id for e in entry.etymons if e.kind is EtymonKind.INHERITED and e.descent_id == descent.id), None)

def _repointed(etymon, descent: "Descent", made: dict[int, Entry]):
    # An Etymon down the old link, pointing at the new Language's Entry for the same parent Entry. One whose parent Entry is gone stays,
    # so the next Recalculation removes it the same as before.
    if etymon.descent_id != descent.id or etymon.earlier_entry_id not in made:
        return etymon
    return replace(etymon, earlier_entry_id=made[etymon.earlier_entry_id].id)

def _moved_scope(change: LanguageChange, parent: "Language", middle: "Language", made: dict[int, Entry]) -> Scope:
    # A later Change's Scope, pointing at the new Language's Entries, Parts of Speech, and Inflection Classes instead of the parent's.
    scope = change.scope
    grammar = middle.grammar
    parts_of_speech = []
    for part_of_speech in scope.parts_of_speech:
        found = grammar.find_part_of_speech(part_of_speech.name)
        if found is not None:
            parts_of_speech.append(found)
    inflection_classes = []
    for inflection_class in scope.inflection_classes:
        owner = parent.grammar.get_part_of_speech(inflection_class.part_of_speech_id)
        found_part = grammar.find_part_of_speech(owner.name) if owner is not None else None
        found = grammar.find_inflection_class(found_part, inflection_class.name) if found_part is not None else None
        if found is not None:
            inflection_classes.append(found)
    entry_ids = frozenset(made[id].id for id in scope.entry_ids if id in made)
    return Scope(scope.kind, entry_ids, frozenset(parts_of_speech), frozenset(inflection_classes), scope.tags)

__all__ = ["PromotionPlan", "copy_sounds", "promote_stage", "promotion_plan", "split_link"]
