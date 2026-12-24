# guide_lines.py
#
# Guide lines: the heights a Script's Glyphs line up on (baseline, x-height, cap height, ascender, and descender).
# They're in em units with y up, like a Glyph's outline, and the baseline is always y = 0.
# This module doesn't need the rest of the model, so writing.py can give every Script its own.

from dataclasses import dataclass, fields, replace

# The guide heights have to fit in 16 bits, like Glyph coordinates (see glyphs.py).
MIN_HEIGHT = -32768
MAX_HEIGHT = 32767

@dataclass(frozen=True)
class GuideLines:
    """The heights of a Script's guide lines, in em units above the baseline.

    The ascender is the top of the tallest Glyphs and the descender is the bottom of the ones that hang below the baseline,
    so it's at or below 0. The x-height and cap height can be anywhere, since not every Script has small and capital letters.
    """
    x_height: int = 500
    cap_height: int = 700
    ascender: int = 800
    descender: int = -200

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"The {_names[field.name]} has to be a whole number of em units")
            if not MIN_HEIGHT <= value <= MAX_HEIGHT:
                raise ValueError(f"The {_names[field.name]} is too far off the em grid")
        if self.ascender < 0:
            raise ValueError("The ascender can't be below the baseline")
        if self.descender > 0:
            raise ValueError("The descender can't be above the baseline")

    @property
    def baseline(self) -> int:
        """The line Glyphs sit on, which is always y = 0."""
        return 0

    @property
    def top(self) -> int:
        """The highest guide line."""
        return max(self.ascender, self.cap_height, self.x_height)

    @property
    def bottom(self) -> int:
        """The lowest guide line."""
        return min(self.descender, self.cap_height, self.x_height, 0)

    def lines(self) -> list[tuple[str, int]]:
        """Each guide line's name and height, from the top down."""
        lines = [("Ascender", self.ascender), ("Cap height", self.cap_height), ("x-height", self.x_height),
                 ("Baseline", self.baseline), ("Descender", self.descender)]
        return sorted(lines, key=lambda line: -line[1])

    def changed(self, **heights: int) -> "GuideLines":
        """A copy with some heights changed, like changed(x_height=450).

        :raises ValueError: If the new heights aren't valid.
        """
        return replace(self, **heights)

_names = {"x_height": "x-height", "cap_height": "cap height", "ascender": "ascender", "descender": "descender"}

# What a new Script starts with. The ascender and descender fill the 1000-unit em square.
DEFAULT_GUIDE_LINES = GuideLines()

__all__ = ["DEFAULT_GUIDE_LINES", "GuideLines", "MAX_HEIGHT", "MIN_HEIGHT"]
