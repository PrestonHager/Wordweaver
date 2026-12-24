# morphological_type.py
#
# Works out which Morphological Type a Language's Grammar looks like, so the app can point out when the label no longer fits (#126).
# The label stays the user's: nothing here ever sets Grammar.morphological_type.

from dataclasses import dataclass

from grammar import Grammar, InflectionRule, MorphologicalType
from lexicon import AffixType, Entry, Lexicon

# Words that average this many Morphemes or more look polysynthetic. Greenberg's synthesis index puts West Greenlandic at about 3.7,
# Swahili at about 2.6, and Vietnamese at about 1.1.
POLYSYNTHETIC_MORPHEMES = 3.5
# Words that average fewer Morphemes than this look isolating: most word forms are a bare Root.
ISOLATING_MORPHEMES = 1.25
# At least this share of the Inflection rules marking more than one Value, or changing the Root, looks fusional.
FUSIONAL_SHARE = 0.5
# Only this many inflecting or built words are read, in Lexicon order, so a big Lexicon doesn't slow the Grammar page down.
MAX_WORDS = 300

@dataclass(frozen=True)
class TypeReading:
    """Which Morphological Type a Language's Grammar looks like, and why, in plain words."""
    type: MorphologicalType
    # Why, like "2 of its 3 Inflection rules mark more than one Value at once, like -tapi (PST.PL)."
    reason: str
    # The average Morphemes per word form, over the words read, or None when no word inflects or is built from Morphemes.
    morphemes_per_word: float | None
    # How many live Inflection rules there are, and how many of them mark more than one Value or change the Root.
    rules: int
    fused_rules: int

def type_name(kind: MorphologicalType) -> str:
    """The type as a word in a sentence, like "fusional"."""
    return kind.name.lower()

def read_type(grammar: Grammar, lexicon: Lexicon) -> TypeReading | None:
    """Work out which Morphological Type the Grammar looks like, or None when there's not enough to tell.

    It looks at two things (see the Morphological Type section of docs/source/guides/grammar.rst):
    - **Morphemes per word.** Every word form of the Entries that inflect (a cell of their Paradigm, when their Part of Speech has Categories)
      or are built from Morphemes counts its Morphemes: the Entry's own (one, or its Morpheme list) plus each Affix the cell's rules attach.
      Affixes and Entries with no Paradigm and no Morphemes aren't words of their own here, so they're left out.
    - **Fused rules.** A live Inflection rule that marks Values of more than one Category with one Affix, like a past plural -tapi,
      or that changes the Root, like sing → sang, can't be split into one-meaning pieces.
    Then, in order: 3.5 Morphemes per word or more is polysynthetic; at least half the rules fused is fusional;
    under 1.25 Morphemes per word is isolating; and anything else is agglutinative.
    Irregular Forms don't count, since they're single words, and Recalculation makes them whenever a Sound Change hits a Paradigm (ADR 0002).
    With no Inflection rules and no words read, it can't tell, so a Language that's just begun gets no hint.
    """
    rules = [r for r in grammar.inflection_rules if _is_live(grammar, r)]
    fused = [r for r in rules if r.is_root_change or len(r.value_ids) > 1]
    morphemes = _morphemes_per_word(grammar, lexicon)
    if not rules and morphemes is None:
        return None
    if morphemes is not None and morphemes >= POLYSYNTHETIC_MORPHEMES:
        return TypeReading(MorphologicalType.POLYSYNTHETIC, f"Its words have {morphemes:.1f} Morphemes each on average, "
                           "so a single word holds what other languages say in a phrase.", morphemes, len(rules), len(fused))
    if rules and len(fused) >= FUSIONAL_SHARE * len(rules):
        reason = _fused_reason(len(fused), len(rules))
        return TypeReading(MorphologicalType.FUSIONAL, f"{reason}, {_example(grammar, fused[0])}.", morphemes, len(rules), len(fused))
    if morphemes is not None and morphemes < ISOLATING_MORPHEMES:
        why = ("It has no Inflection rules, so its words never change for their Values." if not rules else
               f"Its words have {morphemes:.1f} Morphemes each on average, so most of them are a bare Root.")
        return TypeReading(MorphologicalType.ISOLATING, why, morphemes, len(rules), len(fused))
    reason = "Its Affixes each mark one Value and stack up"
    if morphemes is not None:
        reason += f", with {morphemes:.1f} Morphemes per word on average"
    return TypeReading(MorphologicalType.AGGLUTINATIVE, reason + ".", morphemes, len(rules), len(fused))

def type_mismatch(grammar: Grammar, lexicon: Lexicon) -> TypeReading | None:
    """What the Grammar looks like when it isn't the Morphological Type it's labelled, or None when it matches or there's not enough to tell."""
    reading = read_type(grammar, lexicon)
    if reading is None or reading.type is grammar.morphological_type:
        return None
    return reading

def mismatch_text(grammar: Grammar, reading: TypeReading) -> str:
    """The hint in a sentence or two, like "This Grammar looks fusional, but it's labelled agglutinative. 3 of its 3 Inflection rules ..."."""
    return (f"This Grammar looks {type_name(reading.type)}, but it's labelled {type_name(grammar.morphological_type)}. {reading.reason}")

def _is_live(grammar: Grammar, rule: InflectionRule) -> bool:
    # The same rules Paradigms run: a Root change whose Phonemes are all there, or a rule attaching a prefix or suffix.
    if not grammar.rule_is_live(rule):
        return False
    if rule.is_root_change:
        return True
    affix = grammar.affix_of(rule)
    return affix is not None and affix.is_affix and affix.affix_type in (AffixType.PREFIX, AffixType.SUFFIX)

def _morphemes_per_word(grammar: Grammar, lexicon: Lexicon) -> float | None:
    counts: list[int] = []
    read = 0
    for entry in lexicon:
        if read >= MAX_WORDS:
            break
        if entry.is_affix:
            continue
        own = max(1, len(entry.morpheme_ids))
        paradigm = grammar.paradigm(entry)
        if not paradigm.categories and not entry.morpheme_ids:
            continue
        read += 1
        for cell in paradigm:
            counts.append(own + sum(1 for rule in cell.rules if not rule.is_root_change))
    return sum(counts) / len(counts) if counts else None

def _fused_reason(fused: int, rules: int) -> str:
    # Like "Its one Inflection rule marks", "All 3 of its Inflection rules mark", or "2 of its 3 Inflection rules mark".
    if rules == 1:
        return "Its one Inflection rule marks more than one Value at once, or changes the Root"
    who = f"All {rules} of its" if fused == rules else f"{fused} of its {rules}"
    return f"{who} Inflection rules mark more than one Value at once, or change the Root"

def _example(grammar: Grammar, rule: InflectionRule) -> str:
    # One fused rule to point at, like "like -tapi for past and plural" or "like a Root change for past".
    values = " and ".join(v.name for v in grammar.values_of_rule(rule))
    if rule.is_root_change:
        return f"like a Root change for {values}"
    affix: Entry | None = grammar.affix_of(rule)
    assert affix is not None
    text = f"-{affix.form}" if affix.affix_type is AffixType.SUFFIX else f"{affix.form}-"
    return f"like {text} for {values}"

__all__ = ["FUSIONAL_SHARE", "ISOLATING_MORPHEMES", "MAX_WORDS", "POLYSYNTHETIC_MORPHEMES", "TypeReading", "mismatch_text", "read_type",
           "type_mismatch", "type_name"]
