# reanalysis.py
#
# Reanalysis: a Grammatical Change that redraws a word's Morpheme boundaries, like "a napron" becoming "an apron", or hamburger
# coming apart as ham + burger. The word's Form doesn't change, only its Morpheme breakdown, and the parts that aren't one of the
# parent's Morphemes any more become new Morpheme Entries in the daughter, made by the Change.
# The Descent module adds them (Descents.add_reanalysis) and calls recalculate_made_morphemes and carry_breakdowns while Recalculating.

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from language_change import REGULAR, ChangeKind, Draft, LanguageChange, LanguageDraft, MorphemeKey, Scope
from polysemy import is_split_draft, is_split_entry
from lexicon import AffixType, Definition, Entry, Form, Lexicon, MorphemeRole
from polysemy import is_split_draft, is_split_entry

if TYPE_CHECKING:
    from descent import Descent, Descents
    from wordweaver_project import Language

# What the catalog and the Sound Changes page call it, so you learn the term next to what it means.
NAME = "Reanalysis"
DESCRIPTION = "a word's parts get reinterpreted, like a napron becoming an apron"

# How the Sound Changes page and the notation mark a boundary inside a Form.
BOUNDARY = "+"

@dataclass(frozen=True)
class ReanalysedPart:
    """One Morpheme in a Reanalysis's new breakdown.

    It's one of the parent's Roots or Affixes (`morpheme_id`), so the daughter's word uses the Entry inherited from it,
    or, with no `morpheme_id`, a new Morpheme the Change makes from that part of the Form, with its own role, affix type, and Glosses.
    A part that keeps a parent Morpheme takes nothing else, since that Morpheme is inherited as it is.
    """
    morpheme_id: int | None = None
    role: MorphemeRole = MorphemeRole.ROOT
    affix_type: AffixType | None = None
    glosses: tuple[str, ...] = field(default=())

    def __post_init__(self):
        object.__setattr__(self, "glosses", tuple(g.strip() for g in self.glosses if g.strip()))
        if self.morpheme_id is not None:
            if self.glosses or self.affix_type is not None or self.role is not MorphemeRole.ROOT:
                raise ValueError("A part that keeps one of the parent's Morphemes takes its role and Glosses from it")
            return
        if self.role is MorphemeRole.WORD:
            raise ValueError("A new Morpheme is a Root or an Affix, not a word")
        if (self.role is MorphemeRole.AFFIX) != (self.affix_type is not None):
            raise ValueError("A new Affix needs its affix type, and a new Root can't have one")
        if not self.glosses:
            raise ValueError("A new Morpheme needs at least one Gloss")

    @classmethod
    def keep(cls, morpheme: Entry | int) -> "ReanalysedPart":
        """A part that is one of the parent's Roots or Affixes (or its ID)."""
        return cls(morpheme if isinstance(morpheme, int) else morpheme.id)

    @classmethod
    def root(cls, *glosses: str) -> "ReanalysedPart":
        """A new Root, with its Glosses."""
        return cls(None, MorphemeRole.ROOT, None, glosses)

    @classmethod
    def affix(cls, affix_type: AffixType, *glosses: str) -> "ReanalysedPart":
        """A new Affix of a type, like a prefix, with its Glosses."""
        return cls(None, MorphemeRole.AFFIX, affix_type, glosses)

    @property
    def is_new(self) -> bool:
        """Whether the Change makes this Morpheme, instead of keeping one of the parent's."""
        return self.morpheme_id is None

class ReanalysisChange(LanguageChange):
    """A Reanalysis: it redraws the Morpheme boundaries of one of the parent's words, so the daughter's word is built from new parts.

    `form` is the word's Form where the Change sits on the link, which the boundaries were drawn on, and `boundaries` are where each new
    part starts, counted in Phonemes from the start of it, so "an+apron" on /anapron/ is (2,). There's one ReanalysedPart for each part.
    No boundaries at all joins the whole word into one Morpheme. The Form itself never changes.
    When the Changes before it have made the word's Form a different length, the boundaries don't fit any more, so it skips the word
    and says so, and the word keeps the breakdown it had.
    Descents.add_reanalysis makes one.
    """
    kind = ChangeKind.REANALYSIS

    def __init__(self, id: int, entry_id: int, form: Form, boundaries: Iterable[int], parts: Iterable[ReanalysedPart], name: str="",
                 description: str="", enabled: bool=True, scope: Scope=REGULAR):
        super().__init__(id, name, description, enabled, scope)
        boundaries = tuple(boundaries)
        parts = tuple(parts)
        check_boundaries(form, boundaries)
        if len(parts) != len(boundaries) + 1:
            raise ValueError(f"{len(boundaries) + 1} parts need {len(boundaries) + 1} Morphemes, not {len(parts)}")
        self._entry_id = entry_id
        self._form = form
        self._boundaries = boundaries
        self._parts = parts

    @property
    def entry_id(self) -> int:
        """The ID of the parent word it redraws."""
        return self._entry_id

    @property
    def form(self) -> Form:
        """The word's Form the boundaries were drawn on: what the Changes before this one make of it."""
        return self._form

    @property
    def boundaries(self) -> tuple[int, ...]:
        return self._boundaries

    @property
    def parts(self) -> tuple[ReanalysedPart, ...]:
        return self._parts

    def segments(self, form: Form | None=None) -> list[Form]:
        """The Form cut at the boundaries, one Form per part. `form` cuts another Form of the same length instead."""
        return cut(self._form if form is None else form, self._boundaries)

    def is_live_in(self, parent: "Language") -> bool:
        """Whether the word and every parent Morpheme a part keeps are still in the parent, on top of the Scope.

        One that isn't stops counting, so Recalculation skips it and it isn't saved, like a Sound Change whose Class is gone.
        """
        lexicon = parent.lexicon
        return (super().is_live_in(parent) and lexicon.get(self._entry_id) is not None
                and all(part.morpheme_id is None or lexicon.get(part.morpheme_id) is not None for part in self._parts))

    def keys(self) -> tuple[MorphemeKey, ...]:
        """The new breakdown, as the Morphemes Recalculation turns into the daughter's Entries."""
        return tuple(MorphemeKey(earlier_id=part.morpheme_id) if part.morpheme_id is not None else MorphemeKey(made_by=(self.id, n))
                     for n, part in enumerate(self._parts))

    def problem(self, draft: Draft) -> str | None:
        """Why the Change can't redraw this Draft's word, or None when it can. A Draft of another Entry isn't a problem: it's just left alone."""
        if draft.earlier.morpheme_role is not MorphemeRole.WORD:
            return f"/{draft.form}/ is a {draft.earlier.morpheme_role} now, not a word, so it has no breakdown to redraw"
        if len(draft.form) != len(self._form):
            return (f"The Changes before it make /{draft.form}/, not /{self._form}/, so the boundaries drawn on /{self._form}/ don't fit. "
                    "Draw them again")
        return None

    def _applies(self, draft: Draft) -> bool:
        return draft.made_by is None and draft.earlier.id == self._entry_id

    def _apply(self, draft: Draft) -> Draft:
        if not self._applies(draft):
            return draft
        problem = self.problem(draft)
        if problem is not None:
            return draft.with_problem(self, problem)
        return draft.with_morphemes(self.keys())

    def run_language(self, draft: LanguageDraft) -> LanguageDraft:
        """Redraw the word's breakdown, and add a Draft for each new Morpheme, cut from the word's Form, for the later Changes to run on."""
        result = super().run_language(draft)
        before = draft.entry(self._entry_id)
        if before is None or not self._scope.includes(before.earlier) or self.problem(before) is not None:
            return result
        made = [Draft(stand_in(segment, part), segment, made_by=(self.id, n))
                for n, (part, segment) in enumerate(zip(self._parts, self.segments(before.form))) if part.is_new]
        return result.with_made((*result.made, *made))

    @property
    def notation(self) -> str:
        """Like "anapron → an + apron": the Form, then its new parts."""
        return f"{self._form} → {f' {BOUNDARY} '.join(str(segment) for segment in self.segments())}"

def check_boundaries(form: Form, boundaries: Sequence[int]):
    """Check that boundaries fit inside a Form, in order, with at least one Phoneme in each part.

    :raises ValueError: If they don't. The message says what's wrong.
    """
    if not form:
        raise ValueError("A word with no Form has no boundaries to redraw")
    edges = [0, *boundaries, len(form)]
    if any(b <= a for a, b in zip(edges, edges[1:])):
        raise ValueError(f"Each boundary has to fall inside /{form}/, after the one before it, so every part has a sound")

def cut(form: Form, boundaries: Sequence[int]) -> list[Form]:
    """A Form cut at boundaries, counted in Phonemes from the start of it."""
    edges = [0, *boundaries, len(form)]
    return [Form(form.phonemes[a:b]) for a, b in zip(edges, edges[1:])]

def read_breakdown(text: str, form: Form, symbols: Iterable[str]=()) -> tuple[int, ...]:
    """Read a breakdown typed like "an+apron" for a Form, giving its boundaries. Spaces don't matter.

    :raises ValueError: If the parts don't join up into the Form, or a part is empty. The message says what's wrong.
    """
    symbols = list(symbols)
    pieces = [Form.parse(piece, symbols) for piece in text.split(BOUNDARY)]
    if any(not piece for piece in pieces):
        raise ValueError(f"Put each {BOUNDARY} between two sounds, so every part has one")
    joined = Form(phoneme for piece in pieces for phoneme in piece.phonemes)
    if joined != form:
        raise ValueError(f"The parts make /{joined}/, but the word is /{form}/ here. Only add or move the {BOUNDARY} marks")
    boundaries: list[int] = []
    for piece in pieces[:-1]:
        boundaries.append((boundaries[-1] if boundaries else 0) + len(piece))
    return tuple(boundaries)

def breakdown_text(form: Form, boundaries: Sequence[int]) -> str:
    """A Form with its boundaries marked, like "an+apron", the way read_breakdown reads it."""
    return BOUNDARY.join(str(segment) for segment in cut(form, boundaries))

def old_boundaries(lexicon: Lexicon, word: Entry, form: Form) -> tuple[int, ...]:
    """Where a parent word's own Morphemes meet, along `form`, its Form where the Change goes. Each Morpheme takes as many sounds as its Form has.

    When the Morphemes' Forms don't add up to the word's, the last one takes up the difference, and a Morpheme past the end is left off.
    """
    boundaries: list[int] = []
    end = 0
    for morpheme in lexicon.morphemes_of(word)[:-1]:
        end += len(morpheme.form)
        if 0 < end < len(form) and (not boundaries or end > boundaries[-1]):
            boundaries.append(end)
    return tuple(boundaries)

def default_parts(lexicon: Lexicon, word: Entry, form: Form, boundaries: Sequence[int]) -> list[ReanalysedPart]:
    """A first guess at what each new part is, which the Sound Changes page fills in for you to adjust.

    A part that lines up with one of the word's own Morphemes keeps it. Any other part becomes a new Morpheme with the role and affix type
    of the old Morpheme it overlaps most. It takes the first Glosses of the old Morphemes it covers at least half of, joined with a period
    like "bread.guard", or else of the one it overlaps most, so "an" from "a + napron" gets "a"'s Gloss and "apron" gets "napron"'s.
    A word with no breakdown counts as one Root with its own Gloss.
    """
    morphemes = lexicon.morphemes_of(word)
    old = cut(form, old_boundaries(lexicon, word, form))
    # Each old part: its span along the Form, and what a new part that overlaps it most takes from it.
    spans: list[tuple[int, int, Entry | None]] = []
    start = 0
    for i, piece in enumerate(old):
        spans.append((start, start + len(piece), morphemes[i] if i < len(morphemes) else None))
        start += len(piece)
    parts = []
    edges = [0, *boundaries, len(form)]
    for a, b in zip(edges, edges[1:]):
        same = next((m for s, e, m in spans if (s, e) == (a, b) and m is not None), None)
        if same is not None:
            parts.append(ReanalysedPart.keep(same))
            continue
        overlaps = [(min(b, e) - max(a, s), e - s, m) for s, e, m in spans if min(b, e) > max(a, s)]
        most = max(overlaps, key=lambda o: o[0])[2] if overlaps else None
        covered = [m for overlap, length, m in overlaps if overlap * 2 >= length]
        glosses = [_gloss(m, word) for m in covered] or [_gloss(most, word)]
        gloss = ".".join(g for g in glosses if g) or "?"
        if most is not None and most.is_affix and most.affix_type is not None:
            parts.append(ReanalysedPart.affix(most.affix_type, gloss))
        else:
            parts.append(ReanalysedPart.root(gloss))
    return parts

def _gloss(morpheme: Entry | None, word: Entry) -> str:
    # The first Gloss of an old Morpheme, or of the word itself when it had no breakdown.
    entry = morpheme if morpheme is not None else word
    return entry.glosses[0] if entry.glosses else ""

def stand_in(form: Form, part: ReanalysedPart) -> Entry:
    """What a new Morpheme starts from: an Entry in no Lexicon, with ID 0, holding its Form, Glosses, and role."""
    return Entry(0, form, [Definition(0, part.glosses)], morpheme_role=part.role, affix_type=part.affix_type)

@dataclass(frozen=True)
class MadeMorphemes:
    """What Recalculation did to the Entries Changes make in a daughter: every one by its key, and which were added, changed, or removed."""
    by_key: Mapping[tuple[int, int], Entry] = field(default_factory=dict)
    added: tuple[Entry, ...] = ()
    changed: tuple[Entry, ...] = ()
    removed: tuple[Entry, ...] = ()

def recalculate_made_morphemes(daughter: "Language", states: "Mapping[int, LanguageDraft]", skip: Collection[tuple[int, int]]=()) -> MadeMorphemes:
    """Make, update, or remove the daughter's Entries that Changes make, like the Morphemes a Reanalysis splits off.

    Each made Draft from every link's run (`states`, by link ID) gives one Entry, found again by its key, so it keeps its ID from one
    Recalculation to the next. Its Form, Definitions, and Morpheme role come from the Change each time. Anything else on it, like a Part of Speech
    or Tags, is left alone. One whose Change no longer makes it, because it was removed, turned off, or can't redraw its word, is removed,
    and words built from it lose it as a Morpheme.
    The Entries a split makes are inherited, so polysemy.recalculate_split_entries makes them instead: their keys are in `skip`,
    and an Entry with an inherited Etymon is never one of these.
    """
    lexicon = daughter.lexicon
    existing = {entry.made_by: entry for entry in lexicon if entry.made_by is not None and not is_split_entry(entry)}
    skip = set(skip)
    by_key: dict[tuple[int, int], Entry] = {}
    added: list[Entry] = []
    changed: list[Entry] = []
    for state in states.values():
        for draft in state.made:
            key = draft.made_by
            assert key is not None
            if key in by_key or key in skip or is_split_draft(draft):
                continue
            source = draft.earlier
            entry = existing.pop(key, None)
            if entry is None:
                entry = lexicon._add_copy(source, [], draft.form)
                lexicon._set_made_by(entry, key)
                added.append(entry)
            elif lexicon._copy_into(entry, source, draft.form) and entry not in changed:
                changed.append(entry)
            if (entry.morpheme_role, entry.affix_type) != (source.morpheme_role, source.affix_type):
                entry._morpheme_role = source.morpheme_role
                entry._affix_type = source.affix_type
                if entry not in added and entry not in changed:
                    changed.append(entry)
            by_key[key] = entry
    removed = list(existing.values())
    for entry in removed:
        lexicon.remove(entry, unlink=True)
    return MadeMorphemes(by_key, tuple(added), tuple(changed), tuple(removed))

def carry_breakdowns(descents: "Descents", daughter: "Language", states: "Mapping[int, LanguageDraft]",
                     inherited: "Sequence[tuple[Descent, Entry, Entry]]", made: Mapping[tuple[int, int], Entry]) -> list[Entry]:
    """Give each inherited word its Morpheme breakdown, and say which ones changed.

    It's the parent word's Morphemes, each as the daughter's Entry inherited from it down the same link, or the breakdown a Reanalysis
    redrew, whose new parts are the Entries the Change made (`made`). An Entry inherited down two links takes it from the link its Form
    comes from. A word whose parent has no breakdown, and that no Change redrew, keeps the one it has, so one you built in the daughter stays.
    A Morpheme the daughter doesn't have, or that's a word there, is left out.
    """
    drafts = {descent_id: {draft.earlier.id: draft for draft in state.entries} for descent_id, state in states.items()}
    down: dict[int, dict[int, Entry]] = {}
    for descent, earlier, entry in inherited:
        down.setdefault(descent.id, {})[earlier.id] = entry
    changed: list[Entry] = []
    done: set[int] = set()
    lexicon = daughter.lexicon
    for descent, earlier, entry in inherited:
        if entry.id in done or entry not in lexicon or not descents._takes_from(descent, entry):
            continue
        done.add(entry.id)
        draft = drafts[descent.id].get(earlier.id)
        keys = draft.morphemes if draft is not None else None
        if keys is None:
            if not earlier.morpheme_ids:
                continue
            keys = tuple(MorphemeKey(earlier_id=id) for id in earlier.morpheme_ids)
        if not entry.is_word:
            continue
        ids = []
        for key in keys:
            morpheme = down[descent.id].get(key.earlier_id) if key.earlier_id is not None else made.get(key.made_by)  # pyright: ignore[reportArgumentType]  One of the two is set.
            if morpheme is not None and morpheme is not entry and morpheme in lexicon and morpheme.is_morpheme:
                ids.append(morpheme.id)
        if tuple(ids) != entry.morpheme_ids:
            lexicon._set_morpheme_ids(entry, ids)
            changed.append(entry)
    return changed

def made_by_text(descents: "Descents", entry: Entry) -> str | None:
    """Which Change made an Entry, like "made by Reanalysis from Proto-Test", or None for one no Change on a link made."""
    change = descents.made_by(entry)
    if change is None:
        return None
    # A Change without a name goes by its kind, like Fusion.
    name = change.name or change.kind.name.replace("_", " ").capitalize()
    return f"made by {name} from {descents.parent_of(descents.descent_of(change)).name}"

def forget_made(daughter: "Language", change_ids: Iterable[int]):
    """Make the Entries these Changes made into the daughter's own, when their link goes, so Recalculation leaves them alone."""
    ids = set(change_ids)
    for entry in daughter.lexicon:
        if entry.made_by is not None and entry.made_by[0] in ids:
            daughter.lexicon._set_made_by(entry, None)

__all__ = ["BOUNDARY", "DESCRIPTION", "MadeMorphemes", "NAME", "ReanalysedPart", "ReanalysisChange", "breakdown_text", "carry_breakdowns",
           "check_boundaries", "cut", "default_parts", "forget_made", "made_by_text", "old_boundaries", "read_breakdown", "recalculate_made_morphemes", "stand_in"]
