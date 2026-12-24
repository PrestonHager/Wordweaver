# translator/features.py
#
# Mapping a native word's Universal Dependencies features to the Values of its Paradigm, to pick the cell it's inflected for (#275).
# The table goes from a feature and its value, like Number=Plur, to Leipzig abbreviations, like PL, and a Language's Value
# matches by its abbreviation, or by the Leipzig abbreviation of its name, so "plural" marked PL or left blank both match.
# The table isn't stored or edited: a Value's abbreviation, which the user already edits, is what steers it.

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from grammar import GrammaticalCategory, Paradigm, ParadigmCell, Value
from leipzig import leipzig_abbreviation
from translator.analyzer import AnalyzedToken

# Each Universal Dependencies feature, and each of its values, to the Leipzig abbreviations for it, the best one first.
# See https://universaldependencies.org/u/feat/ for the features. Values with no Leipzig abbreviation, like Tense=Pqp, are left out,
# so a Language with a Category for the feature can't express them and they're reported as lost.
DEFAULT_TABLE: dict[str, dict[str, tuple[str, ...]]] = {
    "Number": {"Sing": ("SG",), "Plur": ("PL",), "Dual": ("DU",)},
    "Person": {"1": ("1",), "2": ("2",), "3": ("3",)},
    "Gender": {"Masc": ("M",), "Fem": ("F",), "Neut": ("N",)},
    "Case": {"Nom": ("NOM",), "Acc": ("ACC",), "Gen": ("GEN",), "Dat": ("DAT",), "Erg": ("ERG",), "Abs": ("ABS",), "Loc": ("LOC",),
             "Ins": ("INS",), "Abl": ("ABL",), "All": ("ALL",), "Voc": ("VOC",), "Com": ("COM",), "Ben": ("BEN",)},
    "Definite": {"Def": ("DEF",), "Ind": ("INDF",)},
    "Tense": {"Past": ("PST",), "Pres": ("PRS",), "Fut": ("FUT",)},
    # UD uses Perf for both the perfective and the perfect, so either Value matches it.
    "Aspect": {"Perf": ("PFV", "PRF"), "Imp": ("IPFV",), "Prog": ("PROG",)},
    "Mood": {"Ind": ("IND",), "Imp": ("IMP",), "Sub": ("SBJV",), "Cnd": ("COND",), "Irr": ("IRR",), "Qot": ("QUOT",)},
    "Voice": {"Pass": ("PASS",), "Cau": ("CAUS",), "Antip": ("ANTIP",)},
    "Polarity": {"Neg": ("NEG",)},
    "VerbForm": {"Inf": ("INF",), "Part": ("PTCP",), "Conv": ("CVB",)},
}

@dataclass(frozen=True)
class FeatureLoss:
    """A feature the native word marks that the Language has a Category for on that word, but can't express in its cell.

    Either the Category has no Value for it, like Number=Dual with only singular and plural, or another feature already took
    the Category, like Tense=Past and Aspect=Perf in one tense-aspect Category. `used` is the Value the cell has instead.
    """
    token: AnalyzedToken
    feature: str
    value: str
    category: GrammaticalCategory
    used: Value

    def __str__(self) -> str:
        return f'"{self.token.text}" is {self.feature}={self.value}, but its {self.category.name} can only be {self.used.name} here'

class FeatureMapping:
    """Maps Universal Dependencies features to the Values of a word's Paradigm, by Leipzig abbreviations.

    A Category is "for" a feature when one of its Values matches any abbreviation the feature's values map to,
    so a number Category with singular and plural is for Number whatever it's called.
    """

    def __init__(self, table: Mapping[str, Mapping[str, Sequence[str]]] | None = None):
        """
        :param table: Each feature's values to their abbreviations, the best one first. None uses DEFAULT_TABLE.
        """
        table = DEFAULT_TABLE if table is None else table
        self._table = {feature: {value: tuple(_fold(a) for a in abbreviations) for value, abbreviations in values.items()}
                       for feature, values in table.items()}

    def abbreviations(self, feature: str, value: str) -> tuple[str, ...]:
        """The abbreviations a feature's value maps to, best first, casefolded. Empty if the table has no row for it."""
        return self._table.get(feature, {}).get(value, ())

    def categories_for(self, feature: str, categories: Iterable[GrammaticalCategory]) -> list[GrammaticalCategory]:
        """The Categories, of those given, that are for a feature. None means the Language doesn't mark the feature on that word."""
        marks = {a for abbreviations in self._table.get(feature, {}).values() for a in abbreviations}
        return [c for c in categories if any(_marks(v) & marks for v in c.values)]

    def cell(self, paradigm: Paradigm, token: AnalyzedToken) -> tuple[ParadigmCell | None, tuple[FeatureLoss, ...]]:
        """Pick the cell of the Paradigm the native word is inflected for, and what of its features the cell can't express.

        Each feature goes to the Value it maps to, in the features' order. A feature the word's Paradigm has no Category for is
        dropped quietly, and a Category no feature picked a Value in, like number on a word the native text didn't mark, uses its
        first Value. A Paradigm with no cells, which grammar.paradigm never makes, gives None.
        """
        if not paradigm.cells:
            return None, ()
        chosen: dict[int, Value] = {}
        missed: list[tuple[str, str, GrammaticalCategory]] = []
        for feature, value in token.features.items():
            categories = self.categories_for(feature, paradigm.categories)
            if not categories:
                continue
            found = _find(self.abbreviations(feature, value), categories)
            if found is None:
                missed.append((feature, value, categories[0]))
                continue
            category, picked = found
            if chosen.setdefault(category.id, picked) is not picked:
                missed.append((feature, value, category))
        values = [chosen.get(c.id, c.values[0]) for c in paradigm.categories]
        losses = tuple(FeatureLoss(token, feature, value, category, chosen.get(category.id, category.values[0]))
                       for feature, value, category in missed)
        return paradigm.cell(values), losses

def _fold(abbreviation: str) -> str:
    return abbreviation.strip().casefold()

def _marks(value: Value) -> set[str]:
    # What a Value answers to: its own abbreviation, and the Leipzig one for its name, in case the abbreviation is blank or custom.
    marks = {_fold(value.abbreviation), _fold(leipzig_abbreviation(value.name) or "")}
    marks.discard("")
    return marks

def _find(abbreviations: Sequence[str], categories: Sequence[GrammaticalCategory]) -> tuple[GrammaticalCategory, Value] | None:
    # The first Value, by the abbreviations' order and then the Categories' order, that matches.
    for abbreviation in abbreviations:
        for category in categories:
            for value in category.values:
                if abbreviation in _marks(value):
                    return category, value
    return None

# The mapping the Translator uses unless it's given another.
DEFAULT_MAPPING = FeatureMapping()

__all__ = ["DEFAULT_MAPPING", "DEFAULT_TABLE", "FeatureLoss", "FeatureMapping"]
