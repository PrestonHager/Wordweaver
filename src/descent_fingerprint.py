# descent_fingerprint.py
#
# What a Descent link's Recalculation depends on, boiled down to a fingerprint.
# Each link keeps the fingerprint from its last Recalculation, and a daughter is out of date when any link's fingerprint has changed since.
# Anything new that Recalculation reads, like Paradigms, Exceptions, or the Stages they're attached at, adds its own lines to link_inputs.

import hashlib
from collections.abc import Iterator
from typing import TYPE_CHECKING

import analogy
from category_change import CategoryChange
from competing_forms import ancestor_ids
from fusion import FusionChange
from grammar import Grammar, ParadigmCell
from grammar_draft import GrammarDraft
from grammaticalization import GrammaticalizationChange
from language_change import Scope
from leveling import Leveling
from lexicon import Entry, EtymonKind
from phoneme_classes import PhonemeClass
from phonology import Phoneme
from reanalysis import ReanalysisChange
from polysemy import SemanticSplit
from semantic_change import SemanticChange
from sound_change import SoundChange
from sound_context import ContextSide
from texts import Token, WordToken
from word_order_shift import WordOrderShift

# The Descent module imports this one, so we only import it back for type checking.
if TYPE_CHECKING:
    from descent import Descent, Descents
    from descent_exception import EntryException
    from grammar_exception import GrammarException
    from intermediate_stage import IntermediateStage
    from language_change import LanguageChange
    from wordweaver_project import Language

# Goes first in every fingerprint. Bump it if the same inputs ever get written differently, so old fingerprints all count as changed.
# 3 added the parent's whole Grammar and the Grammar Exceptions, since the first link carries the Grammar now (ADR 0005).
VERSION = "descent-fingerprint/3"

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

    That's the link's Language Changes, as Descents.changes gives them, and the parent's Phonotactics when one of them needs syllables,
    then every Entry in the parent's Lexicon with its Grammar and Paradigm cells (and, when the daughter has more than one parent,
    the oldest Entries it was inherited from), then the link's Exceptions, then the Paradigm cells of the daughter's Entries inherited down the link.
    A daughter's first link carries its Grammar too, so that one also has the parent's Grammar and the link's Grammar Exceptions.
    Each part is a tuple that starts with what it is, so two kinds of part never look the same.
    Last come the parent's carried Texts and the daughter's copies of them, which give nothing when no Text is carried.
    Intermediate Stages only count through the Exceptions attached at them, since Recalculation runs the whole link
    and only reads a Stage to put an Exception on there.
    """
    parent = descents.parent_of(descent)
    changes = descents.changes(descent)
    for change in changes:
        yield from change_inputs(change, parent)
    # A Change with a syllable position, Stress, or Tone splits Forms with the parent's Phonotactics (#77), so those count too.
    if any(isinstance(change, SoundChange) and change.rule.needs_syllables for change in changes):
        yield from phonotactics_inputs(parent)
    # A parent Entry's Tags only matter when a Change's Scope filters by Tags.
    tagged = any(change.scope.tags for change in changes)
    # With two parents or more, a parent Entry joins the daughter's Entry it shares an ancestor with (see competing_forms.py).
    joins = len(descents.links_into(descents.daughter_of(descent))) > 1
    for entry in parent.lexicon:
        yield from entry_inputs(entry)
        yield from paradigm_inputs(parent.grammar, entry, tagged)
        if joins:
            yield ("ancestors", entry.id, tuple(sorted(ancestor_ids(descents, entry))))
    for exception in descents.exceptions(descent):
        yield from exception_inputs(exception, descents.exception_stage(exception))
    if descents.grammar_link(descents.daughter_of(descent)) is descent:
        yield ("grammar carried", descent._grammar_carried)
        yield from grammar_inputs(GrammarDraft.of(parent.grammar))
        for grammar_exception in descents.grammar_exceptions(descent):
            yield from grammar_exception_inputs(grammar_exception)
    elif any(isinstance(change, Leveling) for change in changes):
        # A Leveling inflects the parent's Entries by the parent's rules partway along the link (#120). The Grammar link has them already.
        yield ("leveling",)
        yield from grammar_inputs(GrammarDraft.of(parent.grammar))
    yield from daughter_inputs(descents, descent)
    yield from text_inputs(descents, descent)

def change_inputs(change: "LanguageChange", parent: "Language") -> Iterator[object]:
    """What one Change on the link adds to its fingerprint, in the link's order."""
    yield ("change", change.id, int(change.kind), change.enabled, scope_inputs(change.scope, parent), change.notation)
    if isinstance(change, SoundChange):
        # The notation names its Classes, so what's in them counts too. Untouched default Classes also cover new sounds by IPA features.
        for phoneme_class in change.rule.classes:
            members = tuple(sorted(phoneme.symbol for phoneme in phoneme_class.phonemes))
            untouched = phoneme_class.is_default and not phoneme_class.is_hand_edited
            yield ("class", phoneme_class.id, untouched, members)
    # Analogy and Inflection Class Merge name the parent's Inflection Classes.
    yield from analogy.fingerprint_inputs(change, parent)
    if isinstance(change, CategoryChange):
        # It follows its Category or Value by key, which the notation's names don't show.
        yield ("category-change", *change.fingerprint_inputs())
    if isinstance(change, GrammaticalizationChange):
        # It follows its word, Values, and Classes by ID and key, and its shape and Glosses come from the word too (#119).
        yield ("grammaticalization", *change.fingerprint_inputs(), int(change.edit.affix_type), change.edit.source.glosses)
    if isinstance(change, FusionChange):
        # The notation has the Affixes' Forms, but not which Entries they are, and only the Form it's given.
        yield ("fusion", change.first.id, change.second.id, None if change.form is None else change.form.phonemes, change.gloss)
    if isinstance(change, ReanalysisChange):
        # The notation only has the Forms, so the word and what each part is go in too.
        parts = tuple((p.morpheme_id, int(p.role), None if p.affix_type is None else int(p.affix_type), p.glosses) for p in change.parts)
        yield ("reanalysis", change.entry_id, change.boundaries, parts)
    if isinstance(change, SemanticChange):
        # The notation only has the Glosses, so the rest of the new Definition, and what happens to the Concept Reference, count too.
        definition = change.definition
        yield ("semantic", int(change.semantic_kind), change.position, definition.glosses, definition.terms, definition.description,
               repr(definition.concept_reference), change.keeps_concept_reference)
    if isinstance(change, SemanticSplit):
        # The notation has the groups but not which Entry it splits.
        yield ("split", change.entry_id, change.groups)
    if isinstance(change, WordOrderShift):
        # The notation gives its Word Orders. It finds verbs and nouns by these Parts of Speech, the parent Entries' ones counting in paradigm_inputs.
        yield ("word order shift", tuple(p.id for p in change.live_verbs(parent)), tuple(p.id for p in change.live_nouns(parent)))

def entry_inputs(entry: Entry) -> Iterator[object]:
    """What one parent Entry adds to its link's fingerprint: what Recalculation copies or evolves from it."""
    yield ("entry", entry.id, entry.form.phonemes)
    # Recalculation carries a word's Morpheme breakdown. Only words that have one add it, so other links' fingerprints stay the same.
    if entry.morpheme_ids:
        yield ("morphemes", entry.morpheme_ids)
    for definition in entry.definitions:
        yield ("definition", definition.glosses, definition.terms, definition.description, repr(definition.concept_reference))

def phonotactics_inputs(parent: "Language") -> Iterator[object]:
    """What splitting Forms into syllables reads from the parent: its Suprasegmentals, stress rule, Phonemes, and Syllable Structures."""
    phonotactics = parent.phonotactics
    suprasegmentals = phonotactics.suprasegmentals
    yield ("syllables", suprasegmentals.stress, int(phonotactics.stress_rule), tuple(suprasegmentals.tones), suprasegmentals.length,
           tuple(sorted(parent.inventory.symbols)))
    for structure in phonotactics.syllable_structures:
        positions = tuple(None if p.phoneme_class is None else
                          (p.phoneme_class.id, tuple(sorted(p.phoneme_class.symbols)), p.phoneme_class.is_default and not p.phoneme_class.is_hand_edited)
                          for p in structure.positions)
        yield ("structure", structure.notation, tuple(sorted(structure.long_positions)), positions)

def scope_inputs(scope: Scope, parent: "Language") -> tuple[object, ...]:
    """A Change's Scope as plain values, by ID and in a fixed order, with only what's still in the parent, which is what Recalculation uses.

    Its repr won't do, since the filters are sets of objects, and a set's order can change from one run of the app to the next.
    """
    return (int(scope.kind), tuple(scope.live_entry_ids(parent)), tuple(sorted(p.id for p in scope.live_parts_of_speech(parent))),
            tuple(sorted(c.id for c in scope.live_inflection_classes(parent))), tuple(t.id for t in scope.live_tags(parent)))

def paradigm_inputs(grammar: Grammar, entry: Entry, tagged: bool=False) -> Iterator[object]:
    """What a parent Entry's Grammar adds: what Recalculation carries over to the inherited Entry, and its Paradigm's cells (ADR 0002).

    The Part of Speech and Inflection Class go by ID for Scopes and by name for the daughter's Grammar. The Tags only go in when `tagged`.
    """
    part_of_speech = grammar.part_of_speech_of(entry)
    inflection_class = grammar.inflection_class_of(entry)
    yield ("grammar", int(entry.morpheme_role), None if entry.affix_type is None else int(entry.affix_type),
           (part_of_speech.id, part_of_speech.name) if part_of_speech is not None else None,
           (inflection_class.id, inflection_class.name) if inflection_class is not None else None)
    if tagged:
        yield ("tags", tuple(sorted(entry.tag_ids)))
    # An infix's position and a circumfix's split come down too (see inherited_paradigms.carry_affix_shape). Only Affixes that have one
    # add anything, so other Entries' fingerprints stay as they were.
    if entry.infix_position is not None:
        infix_class = grammar.infix_class_of(entry)
        yield ("infix", int(entry.infix_position.edge), infix_class.name if infix_class is not None else None)
    if entry.circumfix_split is not None:
        yield ("circumfix", entry.circumfix_split)
    for cell in grammar.paradigm(entry):
        if cell.values:
            yield ("cell", _cell_names(grammar, cell), cell.form.phonemes)

def grammar_inputs(grammar: GrammarDraft) -> Iterator[object]:
    """What the parent's Grammar adds to its daughter's Grammar link: every record Recalculation carries down, in order (see inherited_grammar.py)."""
    yield ("settings", int(grammar.word_order), int(grammar.morphological_type))
    for part_of_speech in grammar.parts_of_speech:
        yield ("part of speech", part_of_speech.key, part_of_speech.name)
    for category in grammar.categories:
        yield ("category", category.key, category.name, category.part_of_speech_keys)
        for value in category.values:
            yield ("value", value.key, value.name, value.abbreviation)
    for inflection_class in grammar.inflection_classes:
        yield ("class", inflection_class.key, inflection_class.part_of_speech_key, inflection_class.name, inflection_class.is_default)
        for rule in inflection_class.rules:
            yield ("rule", rule.key, rule.value_keys, rule.affix_id, side_input(rule.condition.before), side_input(rule.condition.after),
                   int(rule.action), side_input(rule.change_from), side_input(rule.change_to))

def grammar_exception_inputs(exception: "GrammarException") -> Iterator[object]:
    """What a Grammar Exception adds: what it keeps, or that it removes its record."""
    rule = exception.rule
    kept_rule = None if rule is None else (rule.value_ids, rule.affix_id, side_input(rule.condition.before), side_input(rule.condition.after),
                                           int(rule.action), side_input(rule.change_from), side_input(rule.change_to))
    yield ("grammar exception", exception.key, exception.removed, exception.name, exception.abbreviation, exception.part_of_speech_ids,
           kept_rule, exception.setting)

def side_input(side: ContextSide) -> object:
    """One side of a rule's condition as a plain value. The daughter's own Phonemes and Classes take the parent's place by symbol and name."""
    if isinstance(side, Phoneme):
        return ("phoneme", side.symbol)
    if isinstance(side, PhonemeClass):
        return ("class", side.name.casefold())
    return None if side is None else str(side)

def exception_inputs(exception: "EntryException", stage: "IntermediateStage | None"=None) -> Iterator[object]:
    """What an Exception adds: the Form and Definitions it keeps, which Recalculation puts on top (see descent_exception.py).

    One attached at an Intermediate Stage also gives the Stage and how many Changes come before it, since that's where its Form goes on.
    One at the end gives the same parts as before Stages could have Exceptions, so its link's fingerprint doesn't change.
    """
    definitions = None if exception.definitions is None else tuple(
        (d.glosses, d.terms, d.description, repr(d.concept_reference)) for d in exception.definitions)
    place = () if stage is None else (("stage", stage.id, stage.position),)
    yield ("exception", exception.entry_id, None if exception.form is None else exception.form.phonemes, definitions, *place)

def daughter_inputs(descents: "Descents", descent: "Descent") -> Iterator[object]:
    """What the daughter's own Grammar makes of each Entry inherited down the link, which Recalculation compares evolved cells with.

    Each cell gives the Form the daughter's rules make, and where its Irregular Form came from, if it has one.
    This takes in the daughter's Inflection rules, Values, and the Affixes they attach, without listing them one by one.
    It also follows the inherited Entries' own Forms, so it's on the safe side: an edit Recalculation would undo shows too.
    """
    daughter = descents.daughter_of(descent)
    grammar = daughter.grammar
    for entry in daughter.lexicon:
        if not any(e.kind is EtymonKind.INHERITED and e.descent_id == descent.id for e in entry.etymons):
            continue
        for cell in grammar.paradigm(entry):
            if cell.values:
                regular = cell.regular_form if cell.irregular is not None and cell.regular_form is not None else cell.form
                origin = int(cell.irregular.origin) if cell.irregular is not None else None
                yield ("daughter cell", entry.id, _cell_names(grammar, cell), regular.phonemes, origin)

def text_inputs(descents: "Descents", descent: "Descent") -> Iterator[object]:
    """What carrying Texts reads (see carried_texts.py): each carried parent Text's Sentences, and the daughter's copies of the parent's Texts.

    A parent Sentence gives its tokens and translation. A word's Values go in by their Category and Value names too,
    since that's how they're matched in the daughter's Grammar, which daughter_inputs already follows for the inherited Entries.
    A copy gives which of its Sentences are carried and which are hand edited, and the tokens and translation of the carried ones
    Recalculation would overwrite. So removing a copy, editing a carried Sentence, or undoing that shows the daughter out of date,
    on the safe side, like an Exception does. A copy's own Sentences don't count, since Recalculation never changes them.
    With no carried Text and no copies, nothing goes in, so older fingerprints still match.
    """
    parent = descents.parent_of(descent)
    grammar = parent.grammar
    # A Word Order Shift only reorders Sentences when it starts from the parent's Word Order, which grammar_inputs only has on the Grammar link.
    shifts = any(isinstance(change, WordOrderShift) for change in descents.changes(descent))
    if shifts and any(text.carried for text in parent.texts):
        yield ("word order", int(grammar.word_order))
    for text in parent.texts:
        if text.carried:
            yield ("carried text", text.id)
            for sentence in text.sentences:
                yield ("carried sentence", sentence.id, tuple(_token_inputs(grammar, token) for token in sentence.tokens), sentence.translation)
    # A copy of a parent Text that isn't carried any more counts too, since Recalculation makes it the daughter's own.
    # So does a copy whose Text was removed from its parent: it goes in on every link, since there's no telling which one it came down.
    daughter = descents.daughter_of(descent)
    parent_texts = {text.id for text in parent.texts}
    every_parent = {text.id for other in descents.parents(daughter) for text in other.texts}
    for text in daughter.texts:
        if text.carried_from is not None and text.carried_from not in every_parent:
            yield ("gone copy", text.carried_from, text.id)
        if text.carried_from not in parent_texts:
            continue
        yield ("copy", text.carried_from, text.id)
        for sentence in text.sentences:
            if sentence.carried_from is None:
                continue
            if sentence.is_hand_edited:
                yield ("copy sentence", sentence.id, sentence.carried_from, True)
            else:
                yield ("copy sentence", sentence.id, sentence.carried_from, False, sentence.tokens, sentence.translation)

def _token_inputs(grammar: Grammar, token: Token) -> object:
    # A token as plain values, with a word's Values by name as well as ID.
    if isinstance(token, WordToken):
        values = (grammar.get_value(id) for id in token.value_ids)
        return ("word", token.entry_id, token.value_ids,
                tuple(None if v is None else (grammar.category_of(v).name.casefold(), v.name.casefold()) for v in values))
    return repr(token)

def _cell_names(grammar: Grammar, cell: ParadigmCell) -> tuple[tuple[str, str], ...]:
    # A cell by its Categories' and Values' names, ignoring case, the way Recalculation matches cells across Grammars.
    return tuple(sorted((grammar.category_of(value).name.casefold(), value.name.casefold()) for value in cell.values))

__all__ = ["VERSION", "change_inputs", "daughter_inputs", "entry_inputs", "exception_inputs", "fingerprint", "grammar_exception_inputs",
           "grammar_inputs", "link_inputs", "paradigm_inputs", "phonotactics_inputs", "scope_inputs", "side_input", "text_inputs"]
