# glyph_composition.py
#
# Composed Glyphs: a composed Grapheme's Glyph built from its Components' Glyphs, so radicals and jamo are drawn once and reused.
#
# Each Component's Glyph is put in a spot (a cell) of the composed Glyph by its placement, then moved and scaled by the
# Component's own offset and scale. Composing is done fresh each time a composed Glyph's outline is asked for, so it always
# follows its Components' Glyphs: a composed Glyph is stored as references to its parts, never as a baked copy of them.
#
# How the placements lay out, in the frame from x = 0 to the em (1000) and from the Script's descender to its ascender:
# - Over: the part is drawn as it is, unmoved and unscaled, on top of the others, like a mark drawn in place.
# - Around: the part fills the whole frame, and every Component that isn't Around or Over goes in the middle of it,
#   inset by a fifth on each side, like 大 inside 囗 in 因.
# - Everything else is set in rows, from the top: each Above Component on its own row, in order, then one row for the
#   Left, Inside, and Right Components side by side (Left ones first and Right ones last, otherwise in order), then each
#   Below Component on its own row, in order. The rows share the height, and the parts in a row share its width.
#   So 林 is 木 Left + 木 Right, and a Hangul block like 한 is ㅎ Left + ㅏ Right + ㄴ Below.
# Each part's em box (from 0 to its advance width, and from the descender to the ascender) is stretched to fill its cell.

from collections.abc import Callable
from dataclasses import dataclass

from glyphs import MAX_COORDINATE, MIN_COORDINATE, EM, Contour, Glyph, Outline
from guide_lines import GuideLines
from writing import FULL_SCALE, Component, ComponentPlacement, Grapheme, Script

# How far in from each side of an Around Component its inside starts, as a share of its size.
AROUND_INSET = 0.2
# Left Components come first in their row and Right ones last.
_ROW_ORDER = {ComponentPlacement.LEFT: 0, ComponentPlacement.INSIDE: 1, ComponentPlacement.RIGHT: 2}

@dataclass(frozen=True)
class Box:
    """A box in em units, with y up."""
    left: float
    bottom: float
    right: float
    top: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.top - self.bottom

    @property
    def center(self) -> tuple[float, float]:
        return (self.left + self.right) / 2, (self.bottom + self.top) / 2

    def inset(self, share: float) -> "Box":
        dx, dy = self.width * share, self.height * share
        return Box(self.left + dx, self.bottom + dy, self.right - dx, self.top - dy)

@dataclass(frozen=True)
class Transform:
    """Scale then move: a point (x, y) goes to (x * x_scale + dx, y * y_scale + dy).

    It's what an OpenType composite glyph can hold for each of its components (a 2×2 scale and an offset), so a font
    export can either flatten a composed Glyph's outline or point at its parts' glyphs with these.
    """
    x_scale: float = 1.0
    y_scale: float = 1.0
    dx: float = 0.0
    dy: float = 0.0

    def apply(self, x: float, y: float) -> tuple[float, float]:
        return x * self.x_scale + self.dx, y * self.y_scale + self.dy

    def then(self, other: "Transform") -> "Transform":
        """This transform followed by another one."""
        return Transform(self.x_scale * other.x_scale, self.y_scale * other.y_scale,
                         self.dx * other.x_scale + other.dx, self.dy * other.y_scale + other.dy)

    def outline(self, outline: Outline) -> Outline:
        """An outline moved and scaled by this, rounded to the em grid. Points that would go off the grid stop at its edge."""
        return Outline(tuple(self._contour(contour) for contour in outline.contours))

    def _contour(self, contour: Contour) -> Contour:
        points = []
        for point in contour.points:
            x, y = self.apply(point.x, point.y)
            points.append(point.moved(_on_grid(x), _on_grid(y)))
        return Contour(tuple(points))

def _on_grid(value: float) -> int:
    return max(MIN_COORDINATE, min(MAX_COORDINATE, round(value)))

def frame(guide_lines: GuideLines) -> Box:
    """The box a composed Glyph's Components are laid out in: the em wide, from the descender to the ascender."""
    return Box(0, guide_lines.descender, EM, guide_lines.ascender)

def layout_cells(placements: list[ComponentPlacement], frame: Box) -> list[Box | None]:
    """The spot each Component's placement gives it in the frame, in order. Over Components get None: they aren't moved."""
    cells: list[Box | None] = [None] * len(placements)
    around = ComponentPlacement.AROUND in placements
    inner = frame.inset(AROUND_INSET) if around else frame
    above, middle, below = [], [], []
    for index, placement in enumerate(placements):
        if placement is ComponentPlacement.OVER:
            continue
        if placement is ComponentPlacement.AROUND:
            cells[index] = frame
        elif placement is ComponentPlacement.ABOVE:
            above.append(index)
        elif placement is ComponentPlacement.BELOW:
            below.append(index)
        else:
            middle.append(index)
    middle.sort(key=lambda index: _ROW_ORDER[placements[index]])
    rows = [[index] for index in above] + ([middle] if middle else []) + [[index] for index in below]
    if rows:
        height = inner.height / len(rows)
        for number, row in enumerate(rows):
            top = inner.top - number * height
            width = inner.width / len(row)
            for place, index in enumerate(row):
                left = inner.left + place * width
                cells[index] = Box(left, top - height, left + width, top)
    return cells

def source_box(glyph: Glyph, guide_lines: GuideLines) -> Box:
    """The box of a part's Glyph that's stretched to fill its cell: its em box, from 0 to its width and from the descender to the ascender.

    A part with no width, like a mark, uses how wide its shape is instead.
    """
    left, right = 0.0, float(glyph.advance_width)
    if right <= 0:
        bounds = glyph.outline.ink_bounds()
        left, right = (bounds[0], bounds[2]) if bounds is not None and bounds[2] > bounds[0] else (0.0, float(EM))
    return Box(left, guide_lines.descender, right, guide_lines.ascender)

def component_transform(component: Component, cell: Box | None, source: Box, frame: Box) -> Transform:
    """Where a Component's Glyph goes: stretched from its source box to its cell, then moved and scaled by the Component's own offset and scale.

    The Component's scale is around the middle of its cell, or of the frame for an Over Component, which has no cell.
    """
    if cell is None:
        placed = Transform()
        pivot = frame.center
    else:
        x_scale = cell.width / source.width if source.width else 1.0
        y_scale = cell.height / source.height if source.height else 1.0
        placed = Transform(x_scale, y_scale, cell.left - source.left * x_scale, cell.bottom - source.bottom * y_scale)
        pivot = cell.center
    x_scale, y_scale = component.scale[0] / FULL_SCALE, component.scale[1] / FULL_SCALE
    adjust = Transform(x_scale, y_scale, pivot[0] - pivot[0] * x_scale + component.offset[0], pivot[1] - pivot[1] * y_scale + component.offset[1])
    return placed.then(adjust)

@dataclass(frozen=True)
class PlacedComponent:
    """One Component in a composition: where it went, and its Glyph's outline there, or None if its Grapheme has no Glyph yet."""
    index: int
    component: Component
    grapheme: Grapheme
    # Its spot from its placement, or None for an Over Component.
    cell: Box | None
    # From the part's own Glyph coordinates to the composed Glyph's. Without a Glyph, it's from the em box.
    transform: Transform
    outline: Outline | None

    @property
    def is_missing(self) -> bool:
        return self.outline is None

@dataclass(frozen=True)
class Composition:
    """A composed Grapheme's Glyph built from its Components' Glyphs."""
    grapheme: Grapheme
    parts: tuple[PlacedComponent, ...]

    @property
    def missing(self) -> list[Grapheme]:
        """The Components' Graphemes that don't have a Glyph yet, each once, in order."""
        return list({id(part.grapheme): part.grapheme for part in self.parts if part.is_missing}.values())

    @property
    def is_complete(self) -> bool:
        """Whether every Component has a Glyph, so the composed Glyph shows. Until then the Grapheme shows from its code point."""
        return bool(self.parts) and not any(part.is_missing for part in self.parts)

    @property
    def outline(self) -> Outline:
        """Every part's contours together, in the Components' order. Parts without a Glyph are left out."""
        return Outline(tuple(contour for part in self.parts if part.outline is not None for contour in part.outline.contours))

def compose(grapheme: Grapheme, script: Script, glyph_of: Callable[[Grapheme], Glyph | None],
            components: list[Component] | None = None) -> Composition:
    """Build a composed Grapheme's Glyph from its Components' Glyphs, laid out in its Script's guide lines.

    :param glyph_of: Gives a Grapheme's Glyph, or None. A part that's composed itself gives its own composed Glyph, so nesting works.
    :param components: Components to compose instead of the Grapheme's own, like ones being edited that aren't saved yet.
    """
    guides = script.guide_lines
    box = frame(guides)
    components = grapheme.components if components is None else list(components)
    cells = layout_cells([component.placement for component in components], box)
    parts = []
    for index, (component, cell) in enumerate(zip(components, cells)):
        part = script.get_grapheme(component.grapheme_id)
        if part is None:
            continue
        glyph = glyph_of(part) if part is not grapheme else None
        source = source_box(glyph, guides) if glyph is not None else box
        transform = component_transform(component, cell, source, box)
        outline = transform.outline(glyph.outline) if glyph is not None else None
        parts.append(PlacedComponent(index, component, part, cell, transform, outline))
    return Composition(grapheme, tuple(parts))

__all__ = ["AROUND_INSET", "Box", "Composition", "PlacedComponent", "Transform", "component_transform", "compose", "frame", "layout_cells", "source_box"]
