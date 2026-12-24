# context_picker.py

from PyQt6.QtWidgets import QComboBox, QWidget

from sound_context import WORD_BOUNDARY, ContextSide
from wordweaver_project import Language

class ContextSidePicker(QComboBox):
    """Picks one side of an A_B context: anything, the word edge, a Phoneme Class, or a Phoneme.

    Allophone Rules and Inflection conditions both use it, so the choices read the same everywhere.
    """

    def __init__(self, tooltip: str="", parent: QWidget | None = None):
        super().__init__(parent)
        self.setToolTip(tooltip)
        # QComboBox can't compare Python objects, so we keep them in a list and store their index.
        self._sides: list[ContextSide] = []

    def set_language(self, language: Language | None):
        """Refill the choices from a Language, keeping the pick if it's still there."""
        picked = self.side()
        options: list[tuple[str, ContextSide]] = [("anything", None), ("# word edge", WORD_BOUNDARY)]
        if language is not None:
            options += [(c.name, c) for c in language.classes if c.phonemes or not c.is_default]
            options += [(f"/{p.symbol}/", p) for p in language.inventory]
        self.blockSignals(True)
        self.clear()
        self._sides = [side for _, side in options]
        for i, (text, _) in enumerate(options):
            self.addItem(text, i)
        self.set_side(picked)
        self.blockSignals(False)

    def side(self) -> ContextSide:
        index = self.currentData()
        return self._sides[index] if index is not None and index < len(self._sides) else None

    def set_side(self, side: ContextSide):
        """Pick a side, or anything if it isn't one of the choices."""
        index = next((i for i, s in enumerate(self._sides) if s is side or (s is not None and s == side)), 0)
        self.setCurrentIndex(index if self._sides else -1)

__all__ = ["ContextSidePicker"]
