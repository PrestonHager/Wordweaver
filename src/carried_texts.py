# carried_texts.py
#
# Carrying Texts into daughter Languages on Recalculation (#107), so you can read the same story told centuries later.
# A parent's Text marked carried gets a copy in each daughter. Each word of the copy points at the daughter Entry inherited
# from the word's Entry, with the same Paradigm cell, so the Sentence reads in the daughter's own Forms and Orthographies.
# Syntactic Changes on the link, like a Word Order Shift, reorder each Sentence first (see word_order_shift.py).

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from grammar import Grammar, Value
from inherited_grammar import CarriedGrammar
from lexicon import Entry, EtymonKind
from grammar_draft import GrammarDraft
from texts import NO_FORM, PunctuationToken, Sentence, Text, Texts, Token, UnknownWordToken, WordToken
from word_order_shift import SyntacticChange, follow_syntax, syntactic_steps

# The Descent module imports this one, so we only import it back for type checking.
if TYPE_CHECKING:
    from descent import Descent, Descents
    from wordweaver_project import Language

@dataclass(frozen=True)
class CarriedTexts:
    """What carrying Texts into a daughter did, for the Recalculation report.

    `changed` has the copies that were made, rebuilt with changes, or made the daughter's own, in that order.
    `reordered` has the ones of those with a Sentence that a Syntactic Change, like a Word Order Shift, put in a different order from the parent's.
    `unordered` has the carried Sentences, in any copy, that a Syntactic Change couldn't follow, so they kept the parent's order (see word_order_shift.reorder).
    """
    changed: tuple[Text, ...] = ()
    reordered: tuple[Text, ...] = ()
    unordered: tuple[Sentence, ...] = ()

def carry_texts(descents: "Descents", daughter: "Language") -> CarriedTexts:
    """Rebuild a daughter's copy of each carried Text of each of its parents, and say which copies changed.

    - A carried Text the daughter has no copy of yet gets one, after its own Texts, with the parent Text's name
      (or the name and the parent's name, if the daughter already has a Text by that name). The copy is carried too,
      so the story goes on down the family, and you can unmark it in the daughter. After that, its name is the daughter's own.
    - Each of the parent's Sentences is rebuilt in the copy, in the parent's order, with its tokens carried (see carry_token)
      and its free translation copied. The copy's Sentences keep their IDs from one Recalculation to the next.
    - The link's Syntactic Changes run on each of those Sentences first, so a Word Order Shift puts its words in the daughter's order.
      One a Change can't follow, like a Sentence with no verb it knows, keeps the parent's order and is listed in `unordered`.
    - A Sentence you edited by hand in the copy is kept as it is, like an Exception (see Text.rebuild_sentence),
      unless the parent's Sentence it came from is gone, and then it goes too.
    - Sentences you added to the copy yourself stay, after the carried Sentence they came after.
      A carried Sentence you removed or moved comes back in its place, since the parent's Text says what's in it.
    - A copy whose parent Text is gone, or isn't carried any more, or whose link was detached, becomes a Text of the daughter's own:
      it keeps its Sentences, and Recalculation leaves it alone from then on.

    Orthographies aren't carried: the copy is read in the daughter's own, or in IPA.
    """
    texts = daughter.texts
    carried: dict[int, tuple["Descent", Text]] = {}
    for descent in descents.links_into(daughter):
        for text in descents.parent_of(descent).texts:
            if text.carried:
                carried[text.id] = (descent, text)
    changed: list[Text] = []
    reordered: list[Text] = []
    unordered: list[Sentence] = []
    for text in texts:
        if text.carried_from is not None and text.carried_from not in carried:
            release(text)
            changed.append(text)
    steps = {descent.id: syntactic_steps(descents, descent) for descent, _ in carried.values()}
    for source_id, (descent, source) in carried.items():
        copy = texts.copy_of(source_id)
        if copy is None:
            copy = texts._make(texts._new_id(), _free_name(texts, source, descents.parent_of(descent)), carried=True, carried_from=source_id)
            texts._restore(copy)
            changed.append(copy)
        rebuilt, moved, left = _rebuild(descents, descent, source, copy, steps[descent.id])
        if rebuilt and copy not in changed:
            changed.append(copy)
        if moved and copy in changed:
            reordered.append(copy)
        unordered += left
    return CarriedTexts(tuple(changed), tuple(reordered), tuple(unordered))

def release(text: Text):
    """Make a carried copy a Text of its Language's own, keeping its Sentences, so Recalculation leaves it alone."""
    text._carried_from = None
    for sentence in text._sentences:
        sentence._carried_from = None
        sentence._edited = False

def release_link(descents: "Descents", descent: "Descent"):
    """Make the daughter's copies of the parent's Texts its own, for when the link is detached or the parent removed."""
    parent_texts = {text.id for text in descents.parent_of(descent).texts}
    for text in descents.daughter_of(descent).texts:
        if text.carried_from in parent_texts:
            release(text)

def carry_token(descents: "Descents", descent: "Descent", token: Token, inherited: dict[int, Entry],
                origins: Mapping[int, Value] | None=None) -> Token:
    """One parent token in the daughter. `inherited` gives the daughter Entry inherited down the link from each parent Entry ID.

    A word points at the inherited Entry, with its Values carried by carry_values, through `origins` (see value_origins) when given. A word whose Entry has no inherited Entry
    becomes an unknown word, so it's flagged, spelled with its Form evolved down the link. Punctuation and unknown words are copied.
    """
    if not isinstance(token, WordToken):
        return token
    parent = descents.parent_of(descent)
    entry = inherited.get(token.entry_id)
    if entry is not None:
        daughter = descents.daughter_of(descent)
        value_ids = carry_values(parent.grammar, daughter.grammar, token.value_ids, origins)
        try:
            value_ids = daughter.grammar.paradigm(entry).cell(value_ids).value_ids
        except KeyError:
            # The daughter's Paradigm has no such cell, so the word keeps what Values it can and is flagged as not fitting.
            pass
        return WordToken(entry.id, value_ids)
    earlier = parent.lexicon.get(token.entry_id)
    if earlier is None:
        return UnknownWordToken(NO_FORM)
    try:
        form = parent.grammar.paradigm(earlier).cell(token.value_ids).form
    except KeyError:
        form = earlier.form
    text = "".join(str(descents.evolve(descent, earlier, form).form).split())
    return UnknownWordToken(text or NO_FORM)

def carry_values(parent: Grammar, daughter: Grammar, value_ids: Iterable[int], origins: Mapping[int, Value] | None=None) -> tuple[int, ...]:
    """The daughter's Values for a parent word's Paradigm cell Values.

    `origins` gives the daughter's Value inherited from each parent Value ID, on the link the daughter's Grammar comes down (see value_origins),
    which holds across renames on either side, the same way Recalculation carries Entries' Grammar (ADR 0005).
    A Value with no origin there, like one on another link, is matched by Category and Value name, ignoring case.
    A Value the daughter has no match for is left out, so a distinction the daughter lost falls away.
    This is the one place Texts read the two Grammars.
    """
    names = {(category.name.casefold(), value.name.casefold()): value.id for category in daughter.categories for value in category.values}
    carried = []
    for value_id in value_ids:
        inherited = origins.get(value_id) if origins is not None else None
        if inherited is not None:
            carried.append(inherited.id)
            continue
        value = parent.get_value(value_id)
        if value is None:
            continue
        match = names.get((parent.category_of(value).name.casefold(), value.name.casefold()))
        if match is not None:
            carried.append(match)
    return tuple(carried)

def value_origins(descents: "Descents", descent: "Descent") -> dict[int, Value] | None:
    """The daughter's Value inherited from each of the parent's Values, by the parent Value's ID, or None when the daughter's Grammar
    doesn't come down this link (see Descents.grammar_link), so Values are matched by name."""
    daughter = descents.daughter_of(descent)
    if descents.grammar_link(daughter) is not descent:
        return None
    return CarriedGrammar.of(daughter.grammar, descent.id).parent_values()

def inherited_entries(descents: "Descents", descent: "Descent") -> dict[int, Entry]:
    """The daughter's Entries inherited down a link, by the ID of the parent Entry each came from.

    When a split gave the parent Entry's Definitions several Entries, it's the one that kept the parent's ID, not one the split made,
    since a word in a Text doesn't say which Definition it means.
    """
    inherited: dict[int, Entry] = {}
    for entry in descents.daughter_of(descent).lexicon:
        if entry.made_by is not None:
            continue
        for etymon in entry.etymons:
            if etymon.kind is EtymonKind.INHERITED and etymon.descent_id == descent.id:
                inherited.setdefault(etymon.earlier_entry_id, entry)
    return inherited

def _rebuild(descents: "Descents", descent: "Descent", source: Text, copy: Text,
             steps: "Sequence[tuple[SyntacticChange, GrammarDraft]]"=()) -> tuple[bool, bool, list[Sentence]]:
    # Rebuild the copy's Sentences from the parent Text's. Gives whether anything changed, whether a Syntactic Change reordered a Sentence,
    # and the Sentences one couldn't follow.
    lexicon = descents.parent_of(descent).lexicon
    moved = False
    left: list[Sentence] = []
    before = [(s.id, s._tokens, s._translation) for s in copy._sentences]
    inherited = inherited_entries(descents, descent)
    origins = value_origins(descents, descent)
    source_ids = {sentence.id for sentence in source._sentences}
    kept = {s._carried_from: s for s in copy._sentences if s._carried_from is not None}
    # Each Sentence of the copy's own goes after the carried Sentence before it that's still there.
    after: dict[int | None, list[Sentence]] = {}
    anchor = None
    for sentence in copy._sentences:
        if sentence._carried_from is None:
            after.setdefault(anchor, []).append(sentence)
        elif sentence._carried_from in source_ids:
            anchor = sentence._carried_from
    sentences = list(after.get(None, []))
    for earlier in source._sentences:
        sentence = kept.get(earlier.id)
        if sentence is None:
            sentence = Sentence(copy._new_id(), carried_from=earlier.id)
        if not sentence._edited:
            # The Syntactic Changes run on the parent's words, whose Parts of Speech they read, and then each word is carried.
            tokens = follow_syntax(steps, earlier._tokens, lexicon)
            if tokens is None:
                tokens = earlier._tokens
                left.append(sentence)
            moved = moved or tokens != earlier._tokens
            sentence._tokens = tuple(carry_token(descents, descent, token, inherited, origins) for token in tokens)
            sentence._translation = earlier._translation
        sentences.append(sentence)
        sentences.extend(after.get(earlier.id, []))
    copy._sentences = sentences
    return before != [(s.id, s._tokens, s._translation) for s in copy._sentences], moved, left

def _free_name(texts: Texts, source: Text, parent: "Language") -> str:
    # The parent Text's name, unless the daughter already has a Text by that name.
    for name in [source.name, f"{source.name} ({parent.name})"] + [f"{source.name} ({parent.name} {n})" for n in range(2, 1000)]:
        if texts.find(name) is None:
            return name
    return f"{source.name} ({source.id})"

__all__ = ["CarriedTexts", "carry_texts", "carry_token", "carry_values", "inherited_entries", "release", "release_link", "value_origins"]
