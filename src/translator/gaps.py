# translator/gaps.py
#
# Filling Lexical Gaps (#276). A Lexical Gap is a sense the forward pipeline found no Definition for (forward.LexicalGap).
# Filling one gives the Language a Definition with the gap's Concept Reference, in one of two ways:
# - coin a word: a new Entry, with a Form from the Word Generator (or one the user typed), or
# - reuse an Entry: another Definition on an Entry the Language already has.
# Both go through the core's public interfaces, Lexicon.add, add_definition and set_concept_reference, and the Word Generator,
# Language.generate_forms. The next translation finds the new Definition, since the Translator re-reads the Lexicon each time.

from grammar import PartOfSpeech
from lexicon import Entry, Form
from translator.forward import LexicalGap
from translator.matching import ConceptIndex, Match
from wordweaver_project import Language

def gap_gloss(gap: LexicalGap) -> str:
    """The Gloss a filled gap's Definition gets: the native word's lemma, or the word as written if it has none."""
    return gap.lemma.strip() or gap.text.strip()

def coin_word(language: Language, gap: LexicalGap, form: Form | str | None = None, part_of_speech: PartOfSpeech | None = None,
              syllables: tuple[int, int] = (1, 3), seed: int | None = None) -> Match:
    """Fill a gap with a new Entry whose one Definition has the gap's Gloss and Concept Reference.

    With no `form`, the Word Generator makes one that passes the Phonotactics and isn't already in the Lexicon, using
    `syllables` and `seed` like Language.generate_forms. A `form` given as a string is read with the Phoneme Inventory,
    and an empty Form makes an unfinished Entry, to give a Form later.

    :raises ValueError: If the sense already has a Definition, so the gap was filled already, or the Word Generator can't make a Form.
    """
    if ConceptIndex(language.lexicon).matches(gap.sense.reference):
        raise ValueError(f"\"{gap_gloss(gap)}\" ({gap.sense.id}) already has a Definition")
    if form is None:
        form = language.generate_forms(1, syllables, seed)[0]
    elif isinstance(form, str):
        form = Form.parse(form, language.inventory.symbols)
    entry = language.lexicon.add(form, [gap_gloss(gap)])
    definition = entry.definitions[0]
    language.lexicon.set_concept_reference(entry, definition, gap.sense.reference)
    if part_of_speech is not None:
        language.grammar.set_part_of_speech(entry, part_of_speech)
    return Match(entry, definition)

def reuse_entry(language: Language, gap: LexicalGap, entry: Entry) -> Match:
    """Fill a gap with an Entry the Language has, by giving it another Definition with the gap's Gloss and Concept Reference.

    If one of the Entry's Definitions already has the reference, nothing changes and that one comes back.

    :raises KeyError: If the Entry isn't in the Language's Lexicon.
    :raises ValueError: If the Entry is an Affix, which can't be a word on its own, so the translation would never use it.
    """
    lexicon = language.lexicon
    if lexicon.get(entry.id) is not entry:
        raise KeyError(f"{entry!r} isn't in {language.name}'s Lexicon")
    if entry.is_affix:
        raise ValueError("An Affix can't fill a Lexical Gap, since it can't be a word on its own")
    for definition in entry.definitions:
        if definition.concept_reference == gap.sense.reference:
            return Match(entry, definition)
    definition = lexicon.add_definition(entry, [gap_gloss(gap)])
    lexicon.set_concept_reference(entry, definition, gap.sense.reference)
    return Match(entry, definition)

__all__ = ["coin_word", "gap_gloss", "reuse_entry"]
