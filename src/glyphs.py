# glyphs.py
#
# Glyphs: the drawn shapes of Graphemes (see ADR 0003).
# A Glyph's outline is a list of closed contours made of quadratic or cubic Bézier segments and straight lines,
# with integer coordinates on a 1000-unit em grid. The y axis points up and the baseline is at y = 0, like in a font.
#
# The Project's Glyphs collection is the one place outlines are set and read, so later specs can grow it
# (fitting Freehand Glyphs, composing Glyphs from Components) without callers changing.
# A composed Grapheme's Glyph is built from its Components' Glyphs whenever it's asked for (see glyph_composition.py),
# unless an override has been drawn for it.

import math
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from enum import IntEnum
from typing import TYPE_CHECKING

from guide_lines import DEFAULT_GUIDE_LINES
from writing import Component, Grapheme, Script, Scripts

if TYPE_CHECKING:
    # freehand.py and glyph_composition.py build on the outlines here, so they're imported where they're used.
    from freehand import FreehandDrawing
    from glyph_composition import Composition

# How many units tall the em square is.
EM = 1000
# Where the em square sits on the y axis for a new Script. Each Script has its own guide lines (see guide_lines.py).
ASCENDER = DEFAULT_GUIDE_LINES.ascender
DESCENDER = DEFAULT_GUIDE_LINES.descender
# How wide a new Glyph is: the em square. Each Glyph has its own advance width after that.
DEFAULT_ADVANCE_WIDTH = EM
# Coordinates have to fit in 16 bits, which is what an OpenType font can hold.
MIN_COORDINATE = -32768
MAX_COORDINATE = 32767

class PointKind(IntEnum):
    """What a point in a contour is."""
    # The values match GlyphPointKind in the .proto, so they can be saved as is.
    # A point the outline passes through.
    ON_CURVE = 0
    # The one control point of a quadratic segment.
    QUADRATIC = 1
    # One of the two control points (handles) of a cubic segment.
    CUBIC = 2

class SegmentKind(IntEnum):
    """What kind of piece joins two on-curve points."""
    LINE = 0
    QUADRATIC = 1
    CUBIC = 2

    def __str__(self) -> str:
        return {SegmentKind.LINE: "Straight line", SegmentKind.QUADRATIC: "Quadratic curve", SegmentKind.CUBIC: "Cubic curve"}[self]

# How many control points each kind of segment has, and which kind they are.
_CONTROLS = {SegmentKind.LINE: (), SegmentKind.QUADRATIC: (PointKind.QUADRATIC,), SegmentKind.CUBIC: (PointKind.CUBIC, PointKind.CUBIC)}

def check_coordinate(value: int) -> int:
    """Make sure a number can be a coordinate, and give it back.

    :raises ValueError: If it isn't a whole number that fits in 16 bits.
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{value!r} isn't a whole number, and Glyph coordinates are on the em grid")
    if not MIN_COORDINATE <= value <= MAX_COORDINATE:
        raise ValueError(f"{value} is too far off the em grid")
    return value

@dataclass(frozen=True)
class Point:
    """One point of a contour, in em units."""
    x: int
    y: int
    kind: PointKind = PointKind.ON_CURVE

    def __post_init__(self):
        check_coordinate(self.x)
        check_coordinate(self.y)
        object.__setattr__(self, "kind", PointKind(self.kind))

    @property
    def is_on_curve(self) -> bool:
        return self.kind is PointKind.ON_CURVE

    def moved(self, x: int, y: int) -> "Point":
        """The same kind of point somewhere else."""
        return Point(x, y, self.kind)

@dataclass(frozen=True)
class Segment:
    """One piece of a contour, from an on-curve point to the next, with its control points in between."""
    start: Point
    controls: tuple[Point, ...]
    end: Point

    @property
    def kind(self) -> SegmentKind:
        return SegmentKind(len(self.controls))

@dataclass(frozen=True)
class Contour:
    """A closed loop of points. The last point joins back to the first.

    Between each two on-curve points there's either nothing (a straight line), one QUADRATIC point, or two CUBIC points.
    """
    points: tuple[Point, ...]

    def __post_init__(self):
        points = tuple(self.points)
        object.__setattr__(self, "points", points)
        if len(points) < 2:
            raise ValueError("A contour needs at least two points")
        first = next((i for i, point in enumerate(points) if point.is_on_curve), None)
        if first is None:
            raise ValueError("A contour needs at least one on-curve point")
        # Walk round from the first on-curve point, checking what's between each two.
        controls: list[PointKind] = []
        for point in points[first + 1:] + points[:first + 1]:
            if not point.is_on_curve:
                controls.append(point.kind)
                continue
            if tuple(controls) not in _CONTROLS.values():
                raise ValueError("Between two on-curve points there has to be nothing, one quadratic control point, or two cubic ones")
            controls = []

    @classmethod
    def from_segments(cls, segments: Iterable[tuple[tuple[int, int], SegmentKind, list[tuple[int, int]]]]) -> "Contour":
        """Build a contour from (start point, segment kind, control points) for each segment, in order.

        Each segment ends where the next one starts, and the last one ends at the first.
        """
        points = []
        for (x, y), kind, controls in segments:
            points.append(Point(x, y))
            if len(controls) != len(_CONTROLS[kind]):
                raise ValueError(f"A {str(kind).lower()} needs {len(_CONTROLS[kind])} control points")
            points.extend(Point(cx, cy, control) for (cx, cy), control in zip(controls, _CONTROLS[kind]))
        return cls(tuple(points))

    def segments(self) -> list[Segment]:
        """The contour's segments in order, starting at its first on-curve point and going all the way round."""
        first = next(i for i, point in enumerate(self.points) if point.is_on_curve)
        ordered = self.points[first:] + self.points[:first]
        segments = []
        start, controls = ordered[0], []
        for point in ordered[1:] + ordered[:1]:
            if point.is_on_curve:
                segments.append(Segment(start, tuple(controls), point))
                start, controls = point, []
            else:
                controls.append(point)
        return segments

    def moved(self, dx: int, dy: int) -> "Contour":
        """The same contour shifted by dx, dy.

        :raises ValueError: If that takes it off the em grid.
        """
        return Contour(tuple(point.moved(point.x + dx, point.y + dy) for point in self.points))

    def __len__(self) -> int:
        return len(self.points)

@dataclass(frozen=True)
class Outline:
    """A Glyph's shape: any number of closed contours.

    Where contours overlap, they're drawn with the even-odd rule, so a contour inside another makes a hole whichever way it runs.
    """
    contours: tuple[Contour, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "contours", tuple(self.contours))

    @property
    def is_empty(self) -> bool:
        return not self.contours

    def points(self) -> list[Point]:
        """Every point of every contour, in order."""
        return [point for contour in self.contours for point in contour.points]

    def bounds(self) -> tuple[int, int, int, int] | None:
        """The box (left, bottom, right, top) around every point, controls included, or None for an empty outline."""
        points = self.points()
        if not points:
            return None
        xs = [p.x for p in points]
        ys = [p.y for p in points]
        return min(xs), min(ys), max(xs), max(ys)

    def ink_bounds(self) -> tuple[int, int, int, int] | None:
        """The box (left, bottom, right, top) around the drawn shape itself, or None for an empty outline.

        Unlike bounds, control points that stick out past a curve don't count, only how far the curve really goes.
        It's rounded outwards to whole em units.
        """
        if self.is_empty:
            return None
        xs: list[float] = []
        ys: list[float] = []
        for contour in self.contours:
            for segment in contour.segments():
                for x, y in _segment_extremes(segment):
                    xs.append(x)
                    ys.append(y)
        # Rounding first stops a tiny float error from pushing a whole-number edge out by one.
        return (math.floor(round(min(xs), 6)), math.floor(round(min(ys), 6)), math.ceil(round(max(xs), 6)), math.ceil(round(max(ys), 6)))

    def moved(self, dx: int, dy: int) -> "Outline":
        """The same outline shifted by dx, dy.

        :raises ValueError: If that takes it off the em grid.
        """
        return Outline(tuple(contour.moved(dx, dy) for contour in self.contours))

def _segment_extremes(segment: Segment) -> list[tuple[float, float]]:
    # The segment's ends, plus the points where its curve turns round in x or in y, which are its furthest points.
    ends: list[tuple[float, float]] = [(segment.start.x, segment.start.y), (segment.end.x, segment.end.y)]
    if segment.kind is SegmentKind.LINE:
        return ends
    points = [(p.x, p.y) for p in (segment.start, *segment.controls, segment.end)]
    turns: list[float] = []
    for axis in (0, 1):
        values: list[float] = [p[axis] for p in points]
        turns += _turning_points(values)
    return ends + [_bezier_at(points, t) for t in turns]

def _turning_points(values: list[float]) -> list[float]:
    # Where the Bézier's derivative is 0 along one axis, for 0 < t < 1.
    if len(values) == 3:
        p0, p1, p2 = values
        divisor = p0 - 2 * p1 + p2
        candidates = [(p0 - p1) / divisor] if divisor else []
    else:
        p0, p1, p2, p3 = values
        # The derivative is a quadratic, a t² + b t + c.
        first, second, third = p1 - p0, p2 - p1, p3 - p2
        a, b, c = first - 2 * second + third, 2 * (second - first), first
        if abs(a) < 1e-12:
            candidates = [-c / b] if b else []
        else:
            discriminant = b * b - 4 * a * c
            if discriminant < 0:
                candidates = []
            else:
                root = math.sqrt(discriminant)
                candidates = [(-b + root) / (2 * a), (-b - root) / (2 * a)]
    return [t for t in candidates if 0 < t < 1]

def _bezier_at(points: list[tuple[int, int]], t: float) -> tuple[float, float]:
    # De Casteljau: keep taking the points part way between each two until one is left.
    current = [(float(x), float(y)) for x, y in points]
    while len(current) > 1:
        current = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(current, current[1:])]
    return current[0]

def check_advance_width(value: int) -> int:
    """Make sure a number can be a Glyph's advance width, and give it back.

    :raises ValueError: If it isn't a whole number from 0 up to what fits in 16 bits.
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError("A Glyph's width has to be a whole number of em units")
    if not 0 <= value <= MAX_COORDINATE:
        raise ValueError("A Glyph's width has to be from 0 up to 32767 em units")
    return value

def outline_to_deltas(outline: Outline) -> list[tuple[list[int], list[int]]]:
    """Turn an outline into what's saved: for each contour, its point kinds and the x and y of each point
    as the change from the point before it (the first point is from 0, 0), so small moves take few bytes as varints.
    """
    saved = []
    x = y = 0
    for contour in outline.contours:
        kinds, deltas = [], []
        for point in contour.points:
            kinds.append(int(point.kind))
            deltas += [point.x - x, point.y - y]
            x, y = point.x, point.y
        saved.append((kinds, deltas))
    return saved

def outline_from_deltas(saved: Iterable[tuple[Iterable[int], Iterable[int]]]) -> Outline:
    """Read back what outline_to_deltas made.

    :raises ValueError: If it isn't a valid outline.
    """
    contours = []
    x = y = 0
    for kinds, deltas in saved:
        kinds, deltas = list(kinds), list(deltas)
        if len(deltas) != 2 * len(kinds):
            raise ValueError("A contour needs an x and a y for each point")
        points = []
        for i, kind in enumerate(kinds):
            if kind not in PointKind._value2member_map_:
                raise ValueError(f"{kind} isn't a kind of point")
            x, y = x + deltas[2 * i], y + deltas[2 * i + 1]
            points.append(Point(x, y, PointKind(kind)))
        contours.append(Contour(tuple(points)))
    return Outline(tuple(contours))

def check_fitted_count(drawing: "FreehandDrawing", fitted_count: int):
    """Make sure a number of fitted contours can go with a freehand drawing: one for each shape, and then however many
    its pen strokes made, which is none if it doesn't have any.

    :raises ValueError: If it can't.
    """
    strokes = fitted_count - len(drawing.shapes) if isinstance(fitted_count, int) and not isinstance(fitted_count, bool) else -1
    if strokes < 0 or (strokes > 0 and not drawing.strokes):
        raise ValueError(f"A freehand drawing with {len(drawing.shapes)} shapes and {len(drawing.strokes)} strokes can't be fitted to {fitted_count!r} contours")

class Glyph:
    """The drawn shape of one Grapheme. Each Grapheme has at most one.

    Its metrics say how it's spaced in text. The advance width is how far along the next Glyph starts.
    The left side bearing is the gap from x = 0 to the left edge of the shape, and the right side bearing is the gap
    from its right edge to the advance width. Only the advance width is kept: the side bearings come from where the shape is.

    A Freehand Glyph also keeps the drawing it was fitted from. Its outline starts with the contours fitted from the drawing
    (fitted_count of them): one for each of the drawing's shapes, in order, then the ones its pen strokes were fitted to.
    They may have been fixed up by hand since, and the outline can have more contours after them drawn with the Bézier tools.

    A composed Glyph has no outline of its own: it's built from its Grapheme's Components' Glyphs each time its outline is read,
    so it always follows them. A Glyph drawn for a composed Grapheme is an override, and doesn't follow them.
    """

    def __init__(self, id: int, grapheme_id: int, outline: Outline | None, advance_width: int = DEFAULT_ADVANCE_WIDTH,
                 drawing: "FreehandDrawing | None" = None, fitted_count: int = 0, compose: Callable[[], Outline] | None = None):
        """
        :param outline: Its own outline, or None for a composed Glyph.
        :param compose: Builds a composed Glyph's outline.
        """
        # Glyphs are made and changed by the Project's Glyphs, which hands out the ID.
        self._id = id
        self._grapheme_id = grapheme_id
        self._outline = outline
        self._advance_width = advance_width
        self._drawing = drawing
        self._compose = compose
        self._fitted_count = fitted_count if drawing is not None else 0

    @property
    def id(self) -> int:
        return self._id

    @property
    def grapheme_id(self) -> int:
        return self._grapheme_id

    @property
    def outline(self) -> Outline:
        """Its shape. A composed Glyph's is built from its Components' Glyphs as they are now."""
        if self._outline is not None:
            return self._outline
        return self._compose() if self._compose is not None else Outline()

    @property
    def is_composed(self) -> bool:
        """Whether it's built from its Grapheme's Components' Glyphs, instead of being drawn."""
        return self._outline is None

    @property
    def advance_width(self) -> int:
        """How far, in em units, the next Glyph starts from the start of this one."""
        return self._advance_width

    @property
    def left_side_bearing(self) -> int:
        """The gap from x = 0 to the left edge of the shape. It's 0 for a blank Glyph."""
        return side_bearings(self.outline, self._advance_width)[0]

    @property
    def right_side_bearing(self) -> int:
        """The gap from the right edge of the shape to the advance width. It's the whole width for a blank Glyph."""
        return side_bearings(self.outline, self._advance_width)[1]

    @property
    def drawing(self) -> "FreehandDrawing | None":
        """The freehand drawing the Glyph was fitted from, or None if it was only drawn with the Bézier tools."""
        return self._drawing

    @property
    def is_freehand(self) -> bool:
        return self._drawing is not None

    @property
    def fitted_count(self) -> int:
        """How many contours, at the start of the outline, were fitted from the drawing. 0 for a Glyph without one.

        It's kept rather than worked out again, so a fit that changes in a later version can't mix up which contours are which.
        """
        return self._fitted_count

    def __repr__(self) -> str:
        what = "composed" if self.is_composed else "drawn"
        return f"<Glyph {self.id} of Grapheme {self.grapheme_id}, {what}: {len(self.outline.contours)} contours>"

class Glyphs:
    """The Project's Glyphs. Set and get a Grapheme's outline here.

    A Glyph goes with its Grapheme, so removing the Grapheme (or its Script) removes its Glyph too.

    A composed Grapheme (one with Components) has a composed Glyph once every one of its Components has a Glyph.
    It's built from them each time it's read, so it follows any change to them, or to the Components' placements, offsets, and scales.
    Setting an outline for a composed Grapheme draws an override, which stops it following them until clear_override.
    A composed Glyph that's never been given a width doesn't need saving, so it takes its Grapheme's ID, which no other Glyph can have.
    """

    def __init__(self, new_id: Callable[[], int], scripts: Scripts):
        """
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        :param scripts: Scripts: The Project's Scripts, which hold the Graphemes.
        """
        self._new_id = new_id
        self._scripts = scripts

    def set_outline(self, grapheme: Grapheme, outline: Outline, drawing: "FreehandDrawing | None" = None, fitted_count: int | None = None) -> Glyph:
        """Give a Grapheme this outline, making its Glyph if it doesn't have one yet. The Glyph keeps its ID.

        An empty outline still makes a Glyph, for a Grapheme that's drawn blank on purpose.

        :param drawing: The freehand drawing the outline was fitted from, kept so it can be refitted later.
            The contours fitted from it have to come first in the outline (see Glyph). Without one, the Glyph is drawn only with Bézier tools.
        :param fitted_count: How many contours at the start of the outline were fitted from the drawing: one for each shape, then
            however many its pen strokes made. By default, as many as the drawing fits to now.
        :raises KeyError: If the Grapheme isn't in this Project.
        :raises TypeError: If it isn't an Outline, or the drawing isn't a FreehandDrawing.
        :raises ValueError: If the outline has fewer contours than were fitted, or fitted_count doesn't fit the drawing.

        For a composed Grapheme, this draws an override, which keeps the composed Glyph's width.
        """
        from freehand import FreehandDrawing
        self._check(grapheme)
        if not isinstance(outline, Outline):
            raise TypeError("A Glyph's outline has to be an Outline")
        if drawing is not None:
            if not isinstance(drawing, FreehandDrawing):
                raise TypeError("A Glyph's drawing has to be a FreehandDrawing")
            if fitted_count is None:
                fitted_count = drawing.fitted_count
            check_fitted_count(drawing, fitted_count)
            if len(outline.contours) < fitted_count:
                raise ValueError("A Freehand Glyph's outline needs the contours fitted from its drawing")
        glyph = grapheme._glyph
        if glyph is None:
            glyph = Glyph(self._new_id(), grapheme.id, outline, drawing=drawing, fitted_count=fitted_count or 0)
            grapheme._glyph = glyph
        else:
            glyph._outline = outline
            glyph._drawing = drawing
            glyph._fitted_count = (fitted_count or 0) if drawing is not None else 0
        return glyph

    def set_advance_width(self, grapheme: Grapheme, width: int) -> Glyph:
        """Set how wide a Grapheme's Glyph is. The shape stays where it is, so the right side bearing changes.

        :raises KeyError: If the Grapheme isn't in this Project or doesn't have a Glyph.
        :raises ValueError: If the width isn't a whole number from 0 to 32767.
        """
        glyph = self._glyph_of(grapheme)
        glyph._advance_width = check_advance_width(width)
        return glyph

    def set_side_bearings(self, grapheme: Grapheme, left: int | None = None, right: int | None = None) -> Glyph:
        """Set the gaps on either side of a Grapheme's Glyph. Leave one out to keep it.

        Changing the left side bearing moves the shape sideways and keeps the right side bearing, so the width changes too.
        Changing the right side bearing changes the width. A blank Glyph has no shape to move, so only its right side bearing,
        which is its whole width, can change.

        A composed Glyph moves by moving every one of its Components by the same amount.

        :raises KeyError: If the Grapheme isn't in this Project or doesn't have a Glyph.
        :raises ValueError: If that would move the shape off the em grid or make the width less than 0. Nothing changes then.
        """
        glyph = self._glyph_of(grapheme)
        outline, width = with_side_bearings(glyph.outline, glyph.advance_width, left, right)
        if glyph.is_composed:
            self._move_components(grapheme, side_bearings(outline, width)[0] - glyph.left_side_bearing)
            glyph._advance_width = width
            return glyph
        drawing = glyph._drawing
        if drawing is not None:
            # A Freehand Glyph's drawing moves with its contours, so refitting puts the shapes where they are now.
            dx = side_bearings(outline, width)[0] - glyph.left_side_bearing
            if dx:
                drawing = drawing.moved(dx, 0)
        glyph._outline, glyph._advance_width, glyph._drawing = outline, width, drawing
        return glyph

    def _move_components(self, grapheme: Grapheme, dx: int):
        # Move every Component sideways, checking them all first so nothing changes if one can't move.
        if not dx:
            return
        script = self._script_of(grapheme)
        moved = [replace(c, offset=(c.offset[0] + dx, c.offset[1])) for c in grapheme.components]
        for index, component in enumerate(moved):
            script.change_component(grapheme, index, offset=component.offset)

    def _glyph_of(self, grapheme: Grapheme) -> Glyph:
        # The Glyph to change. A composed Glyph that was only made up when read is kept from now on, so it can hold its width.
        glyph = self.get(grapheme)
        if glyph is None:
            raise KeyError(f"Grapheme {grapheme.id} doesn't have a Glyph")
        if glyph.is_composed and grapheme._glyph is not glyph:
            grapheme._glyph = glyph
        return glyph

    def composition(self, grapheme: Grapheme, components: list[Component] | None = None) -> "Composition":
        """How a Grapheme's Glyph is built from its Components' Glyphs: where each one goes, and which don't have a Glyph yet.

        It's worked out even when the Grapheme has an override, or isn't complete yet. A Grapheme without Components has no parts.

        :param components: Components to compose instead of the Grapheme's own, like ones being edited that aren't saved yet.
        :raises KeyError: If the Grapheme isn't in this Project.
        """
        from glyph_composition import compose
        return compose(grapheme, self._script_of(grapheme), self.get, components)

    def has_override(self, grapheme: Grapheme) -> bool:
        """Whether a composed Grapheme has a Glyph drawn for it, which stops it following its Components."""
        glyph = grapheme._glyph
        return grapheme.is_composed and glyph is not None and not glyph.is_composed

    def clear_override(self, grapheme: Grapheme) -> Glyph | None:
        """Throw away the override drawn for a composed Grapheme, so its Glyph follows its Components again. It keeps its width.

        :returns: The composed Glyph, or None if some Components don't have a Glyph yet.
        :raises KeyError: If the Grapheme isn't in this Project.
        :raises ValueError: If the Grapheme isn't composed, so there's nothing to follow. Use remove to take its Glyph away.
        """
        self._check(grapheme)
        if not grapheme.is_composed:
            raise ValueError(f"{grapheme.name} isn't built from Components, so its Glyph can't follow them")
        glyph = grapheme._glyph
        if glyph is not None:
            glyph._outline = None
            glyph._drawing = None
            glyph._fitted_count = 0
            glyph._compose = self._composer(grapheme)
        return self.get(grapheme)

    def _composer(self, grapheme: Grapheme) -> Callable[[], Outline]:
        return lambda: self.composition(grapheme).outline

    def _script_of(self, grapheme: Grapheme) -> Script:
        self._check(grapheme)
        script = self._scripts.get(grapheme.script_id)
        assert script is not None
        return script
    def fit_drawing(self, grapheme: Grapheme, drawing: "FreehandDrawing", smoothness: int | None = None) -> Glyph:
        """Make a Grapheme a Freehand Glyph: fit a freehand drawing at a Smoothness, and keep the drawing so it can be refitted.

        The fitted outline replaces whatever outline the Glyph had.

        :param smoothness: How much wobble to ignore, from 0 to 100. By default, the drawing's own Smoothness.
        :raises KeyError: If the Grapheme isn't in this Project.
        :raises ValueError: If the Smoothness isn't valid.
        """
        if smoothness is not None:
            drawing = drawing.at(smoothness)
        return self.set_outline(grapheme, drawing.fit(), drawing, drawing.fitted_count)

    def refit(self, grapheme: Grapheme, smoothness: int | None = None, width: int | None = None) -> Glyph:
        """Fit a Freehand Glyph's kept drawing again, replacing its outline (and any fixes made to it by hand).

        :param smoothness: The Smoothness to fit at. By default, the one it has.
        :param width: How wide to make every pen stroke, in em units. By default, each keeps its own width.
        :raises KeyError: If the Grapheme isn't in this Project.
        :raises ValueError: If the Grapheme doesn't have a Freehand Glyph, or the Smoothness or width isn't valid.
        """
        self._check(grapheme)
        glyph = grapheme._glyph
        if glyph is None or glyph.drawing is None:
            raise ValueError(f"Grapheme {grapheme.id} doesn't have a Freehand Glyph to refit")
        drawing = glyph.drawing if width is None else glyph.drawing.with_width(width)
        return self.fit_drawing(grapheme, drawing, smoothness)

    def outline(self, grapheme: Grapheme) -> Outline | None:
        """The Grapheme's outline, or None if it doesn't have a Glyph. A composed Grapheme's is composed now, from its Components' Glyphs."""
        glyph = self.get(grapheme)
        return glyph.outline if glyph is not None else None

    def get(self, grapheme: Grapheme) -> Glyph | None:
        """The Grapheme's Glyph, or None if it doesn't have one.

        A composed Grapheme without an override has a composed Glyph once every one of its Components has a Glyph.
        """
        glyph = grapheme._glyph
        if glyph is not None and not glyph.is_composed:
            return glyph
        if not grapheme.has_glyph:
            return None
        if glyph is None:
            glyph = Glyph(grapheme.id, grapheme.id, None, compose=self._composer(grapheme))
        return glyph

    def remove(self, grapheme: Grapheme):
        """Take away a Grapheme's Glyph, if it has one. Its ID is never handed out again.

        A composed Grapheme loses its override and its width, and goes back to a composed Glyph that follows its Components.

        :raises KeyError: If the Grapheme isn't in this Project.
        """
        self._check(grapheme)
        grapheme._glyph = None

    def _check(self, grapheme: Grapheme):
        if self._scripts.grapheme(grapheme.id) is not grapheme:
            raise KeyError(f"Grapheme {grapheme.id} isn't in this Project")

    def _restore(self, id: int, grapheme: Grapheme, outline: Outline | None, advance_width: int = DEFAULT_ADVANCE_WIDTH):
        # Put back a Glyph loaded from a file, keeping its ID. Without an outline, it's a composed Glyph.
        grapheme._glyph = Glyph(id, grapheme.id, outline, advance_width=advance_width, compose=self._composer(grapheme))

    def _restore_drawing(self, glyph: Glyph, drawing: "FreehandDrawing", fitted_count: int):
        # Put back a Freehand Glyph's drawing loaded from a file, and how many of its contours were fitted from it.
        glyph._drawing = drawing
        glyph._fitted_count = fitted_count

    def __iter__(self) -> Iterator[Glyph]:
        """Every Glyph in the Project, composed ones too, in Script and Grapheme order."""
        found = (self.get(g) for script in self._scripts for g in script)
        return iter([glyph for glyph in found if glyph is not None])

    def _stored(self) -> list[Glyph]:
        # The Glyphs that are saved: every drawn one, and the composed ones that hold a width.
        return [g._glyph for script in self._scripts for g in script if g._glyph is not None]

    def __len__(self) -> int:
        return len(list(iter(self)))

def side_bearings(outline: Outline, advance_width: int) -> tuple[int, int]:
    """The (left, right) side bearings of a shape that's advance_width wide. A blank shape counts as a point at x = 0."""
    bounds = outline.ink_bounds()
    left, right = (bounds[0], bounds[2]) if bounds is not None else (0, 0)
    return left, advance_width - right

def with_side_bearings(outline: Outline, advance_width: int, left: int | None = None, right: int | None = None) -> tuple[Outline, int]:
    """The shape and width you get from setting a shape's side bearings, like Glyphs.set_side_bearings does.

    :raises ValueError: If that would move the shape off the em grid or make the width less than 0.
    """
    current_left, current_right = side_bearings(outline, advance_width)
    if left is not None and not outline.is_empty and left != current_left:
        shift = left - current_left
        outline = outline.moved(shift, 0)
        advance_width += shift
    if right is not None:
        advance_width += right - current_right
    return outline, check_advance_width(advance_width)

__all__ = ["ASCENDER", "check_fitted_count", "Contour", "DEFAULT_ADVANCE_WIDTH", "DESCENDER", "EM", "Glyph", "Glyphs", "MAX_COORDINATE", "MIN_COORDINATE",
           "Outline", "Point", "PointKind", "Segment", "SegmentKind", "check_advance_width", "check_coordinate", "outline_from_deltas", "outline_to_deltas",
           "side_bearings", "with_side_bearings"]
