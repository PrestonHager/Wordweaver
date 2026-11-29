# pen_stroke.py
#
# Turning pen strokes into closed outlines, without any Qt.
# A Freehand Glyph can be drawn as pen strokes with a width, like writing with a round-nibbed pen. Each stroke's centre line is
# fitted at a Smoothness like a closed shape is (freehand.fit_path, open), then swept with a round pen as wide as the stroke,
# which gives round caps at its ends and round joins at its corners.
#
# Glyph outlines fill by the even-odd rule, so strokes that cross, or one stroke that loops over itself, would cut holes where
# they overlap. So all the strokes are swept together and only the outside edge of everything they cover is kept: the union.
# That edge is found exactly where it crosses a fine grid of lines, joined up with marching squares, and fitted to cubics again
# with tight tolerances. Outer edges run counterclockwise and holes clockwise, so the result fills the same way by the
# even-odd rule and by the nonzero rule fonts use.

import math
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import NamedTuple

from freehand import DEFAULT_SMOOTHNESS, Cubic, Vec, bezier_point, cubics_to_contour, dedupe, fit_loop, fit_path, is_straight
from glyphs import Contour, check_coordinate

# A stroke's width is a whole number of em units, from a hairline to a very heavy pen.
MIN_STROKE_WIDTH = 4
MAX_STROKE_WIDTH = 300
DEFAULT_STROKE_WIDTH = 80
# How far apart, in em units, the points along a fitted centre line are.
_FLATTEN_STEP = 4.0
# The grid the outline is found on is at most this fine and at most this coarse, in em units. Thin strokes get a finer one.
_FINEST_GRID = 0.5
_COARSEST_GRID = 2.0
# How closely the outline's cubics follow the swept edge, in em units.
_OUTLINE_SIMPLIFY = 0.25
_OUTLINE_TOLERANCE = 1.0
# Where strokes meet, the edge has a crease. A turn sharper than this, in degrees, is kept as a corner.
_CREASE_ANGLE = 30

def check_width(width: int) -> int:
    """Make sure a number can be a stroke width, and give it back.

    :raises ValueError: If it isn't a whole number of em units from MIN_STROKE_WIDTH to MAX_STROKE_WIDTH.
    """
    if not isinstance(width, int) or isinstance(width, bool) or not MIN_STROKE_WIDTH <= width <= MAX_STROKE_WIDTH:
        raise ValueError(f"A stroke's width has to be a whole number from {MIN_STROKE_WIDTH} to {MAX_STROKE_WIDTH}, not {width!r}")
    return width

def check_stroke(points: Sequence[tuple[int, int]]):
    """Make sure some drawn points can be a stroke. Any point will do, since a tap with the pen makes a dot.

    :raises ValueError: If there are no points.
    """
    if not points:
        raise ValueError("A pen stroke needs at least one point")

@dataclass(frozen=True)
class PenStroke:
    """One pen stroke of a Freehand Glyph as it was drawn: the points along its centre line on the em grid, in order, and its width."""
    points: tuple[tuple[int, int], ...]
    width: int = DEFAULT_STROKE_WIDTH

    def __post_init__(self):
        points = tuple((check_coordinate(x), check_coordinate(y)) for x, y in self.points)
        check_stroke(points)
        object.__setattr__(self, "points", points)
        check_width(self.width)

    def with_width(self, width: int) -> "PenStroke":
        return PenStroke(self.points, width)

    def moved(self, dx: int, dy: int) -> "PenStroke":
        """The same stroke moved over by (dx, dy) em units.

        :raises ValueError: If a point would go off the em grid.
        """
        return PenStroke(tuple((x + dx, y + dy) for x, y in self.points), self.width)

class StrokeContour(NamedTuple):
    """One closed contour of the strokes' outline, and which strokes (by index) its edge comes from."""
    contour: Contour
    strokes: frozenset[int]

# The centre line.

def _flatten(cubics: Sequence[Cubic], step: float) -> list[Vec]:
    # Points along a chain of cubics, about `step` apart on curves. Straight ones just need their ends.
    points = [cubics[0][0]]
    for curve in cubics:
        if is_straight(curve):
            points.append(curve[3])
            continue
        hull = sum(math.dist(a, b) for a, b in zip(curve, curve[1:]))
        pieces = max(2, math.ceil(hull / step))
        points += [bezier_point(curve, k / pieces) for k in range(1, pieces + 1)]
    return points

def centre_line(points: Sequence[Vec], smoothness: int = DEFAULT_SMOOTHNESS) -> list[Vec]:
    """A stroke's centre line fitted at a Smoothness, as points close enough together to sweep the pen along.

    A stroke that doesn't go anywhere, like a tap, is just its first point.

    :raises ValueError: If the Smoothness isn't valid.
    """
    cleaned = dedupe(points)
    if len(cleaned) < 2:
        return cleaned[:1]
    cubics = fit_path(cleaned, smoothness, closed=False)
    return _flatten(cubics, _FLATTEN_STEP) if cubics else cleaned[:1]

# Sweeping the pen. Each piece of a centre line, swept with a round pen, covers a capsule: every point within the pen's
# radius of the piece. A capsule is convex, so a straight line crosses it in one interval.

# The two ends of a piece, the pen's radius, and which stroke it's from.
_Capsule = tuple[float, float, float, float, float, int]

def _chord(capsule: _Capsule, c: float) -> tuple[float, float] | None:
    # Where the horizontal line y = c crosses the capsule, as an interval of x, or None if it misses.
    ax, ay, bx, by, r, _ = capsule
    lo, hi = math.inf, -math.inf
    # The round ends.
    for px, py in ((ax, ay), (bx, by)):
        d = c - py
        if abs(d) <= r:
            h = math.sqrt(r * r - d * d)
            lo, hi = min(lo, px - h), max(hi, px + h)
    # The band along the piece: along it from 0 to its length, and within r of it to the side.
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    if length > 1e-9:
        ux, uy = dx / length, dy / length
        x_lo, x_hi = -math.inf, math.inf
        # Along = ux * x + (c - ay) * uy - ax * ux, and across = -uy * x + (c - ay) * ux + ax * uy.
        for k, b, low, high in ((ux, (c - ay) * uy - ax * ux, 0.0, length), (-uy, (c - ay) * ux + ax * uy, -r, r)):
            if abs(k) < 1e-12:
                if not low <= b <= high:
                    x_lo, x_hi = math.inf, -math.inf
                continue
            x1, x2 = (low - b) / k, (high - b) / k
            x_lo, x_hi = max(x_lo, min(x1, x2)), min(x_hi, max(x1, x2))
        if x_lo <= x_hi:
            lo, hi = min(lo, x_lo), max(hi, x_hi)
    return (lo, hi) if lo <= hi else None

def _merge(intervals: list[tuple[float, float, int]]) -> list[tuple[float, float, int, int]]:
    # Join overlapping intervals into one, keeping which stroke each end came from.
    intervals.sort()
    merged: list[list] = []
    for lo, hi, source in intervals:
        if merged and lo <= merged[-1][1]:
            if hi > merged[-1][1]:
                merged[-1][1], merged[-1][3] = hi, source
        else:
            merged.append([lo, hi, source, source])
    return [(lo, hi, lo_source, hi_source) for lo, hi, lo_source, hi_source in merged]

class _Lines:
    # The swept area along one set of parallel grid lines: for each line, the intervals the strokes cover on it.

    def __init__(self, capsules: Sequence[_Capsule], first: int, count: int, step: float, across: bool):
        # across=False is the rows (y = (first + j) * step, intervals of x), and across=True is the columns, with x and y swapped.
        self.first, self.step = first, step
        lines: list[list[tuple[float, float, int]]] = [[] for _ in range(count)]
        for capsule in capsules:
            if across:
                ay, ax, by, bx, r, source = capsule
                capsule = (ax, ay, bx, by, r, source)
            ax, ay, bx, by, r, source = capsule
            for j in range(max(0, math.ceil((min(ay, by) - r) / step) - first), min(count - 1, math.floor((max(ay, by) + r) / step) - first) + 1):
                chord = _chord(capsule, (first + j) * step)
                if chord is not None:
                    lines[j].append((chord[0], chord[1], source))
        self.intervals = [_merge(line) for line in lines]
        self.starts = [[interval[0] for interval in line] for line in self.intervals]

    def mask(self, j: int, first: int) -> int:
        # Which grid points on line j are covered, as bits counted from grid point `first` along it.
        bits = 0
        for lo, hi, _, _ in self.intervals[j]:
            i_lo, i_hi = math.ceil(lo / self.step) - first, math.floor(hi / self.step) - first
            if i_lo <= i_hi:
                bits |= ((1 << (i_hi - i_lo + 1)) - 1) << i_lo
        return bits

    def crossing(self, j: int, a: float, b: float, leaving: bool) -> tuple[float, int]:
        # Where the edge crosses line j between a and b (a < b), going from covered at a to not at b if leaving, or the other way.
        # It falls back to halfway if rounding put the grid point on the other side, and the source to -1 if nothing's there.
        intervals, starts = self.intervals[j], self.starts[j]
        if leaving:
            # The end of the interval a is in.
            k = bisect_right(starts, a + 1e-9) - 1
            if k >= 0:
                return min(b, max(a, intervals[k][1])), intervals[k][3]
        else:
            # The start of the interval b is in.
            k = bisect_right(starts, b + 1e-9) - 1
            if k >= 0:
                return min(b, max(a, intervals[k][0])), intervals[k][2]
        return (a + b) / 2, -1

def _grid_step(capsules: Sequence[_Capsule]) -> float:
    thinnest = min(capsule[4] for capsule in capsules) * 2
    return max(_FINEST_GRID, min(_COARSEST_GRID, thinnest / 8))

def swept_edges(capsules: Sequence[_Capsule]) -> list[tuple[list[Vec], frozenset[int]]]:
    """The edge of everything the capsules cover, as closed loops of points on it, with which strokes each loop's edge comes from.

    Outer edges go counterclockwise and the edges of holes go clockwise, so what's covered is always on the left.
    """
    if not capsules:
        return []
    step = _grid_step(capsules)
    # The grid goes one line past everything covered on every side, so the edge never reaches it.
    x_first = math.floor(min(min(c[0], c[2]) - c[4] for c in capsules) / step) - 1
    x_last = math.ceil(max(max(c[0], c[2]) + c[4] for c in capsules) / step) + 1
    y_first = math.floor(min(min(c[1], c[3]) - c[4] for c in capsules) / step) - 1
    y_last = math.ceil(max(max(c[1], c[3]) + c[4] for c in capsules) / step) + 1
    nx, ny = x_last - x_first + 1, y_last - y_first + 1
    rows = _Lines(capsules, y_first, ny, step, across=False)
    columns = _Lines(capsules, x_first, nx, step, across=True)
    # Whether each grid point is covered comes from the rows only, so the two never disagree.
    covered = [rows.mask(j, x_first) for j in range(ny)]

    def x(i: int) -> float:
        return (x_first + i) * step

    def y(j: int) -> float:
        return (y_first + j) * step

    # The edge crosses grid lines between grid points. Each crossing is known by the grid line piece it's on:
    # horizontal pieces from (i, j) to (i + 1, j) are even, and vertical ones from (i, j) to (i, j + 1) are odd.
    def key(i: int, j: int, vertical: int) -> int:
        return ((j * nx + i) << 1) | vertical

    points: dict[int, tuple[Vec, int]] = {}

    def crossing(k: int) -> tuple[Vec, int]:
        if k not in points:
            vertical, cell = k & 1, k >> 1
            j, i = divmod(cell, nx)
            if vertical:
                leaving = bool((covered[j] >> i) & 1)
                along, source = columns.crossing(i, y(j), y(j + 1), leaving)
                points[k] = ((x(i), along), source)
            else:
                leaving = bool((covered[j] >> i) & 1)
                along, source = rows.crossing(j, x(i), x(i + 1), leaving)
                points[k] = ((along, y(j)), source)
        return points[k]

    # Marching squares: each grid cell the edge goes through gives one or two pieces of it, from one side of the cell to another.
    # Going round the cell's corners counterclockwise, the edge leaves through a side that goes from covered to not, and comes
    # back in through one that goes from not to covered. A cell with two covered corners across from each other has both ends
    # cut off, so the covered parts join up through its middle.
    following: dict[int, int] = {}
    cells = (1 << (nx - 1)) - 1
    for j in range(ny - 1):
        below, above = covered[j], covered[j + 1]
        some = below | (below >> 1) | above | (above >> 1)
        every = below & (below >> 1) & above & (above >> 1)
        edge = some & ~every & cells
        while edge:
            low = edge & -edge
            i = low.bit_length() - 1
            edge ^= low
            corners = ((below >> i) & 1, (below >> (i + 1)) & 1, (above >> (i + 1)) & 1, (above >> i) & 1)
            sides = (key(i, j, 0), key(i + 1, j, 1), key(i, j + 1, 0), key(i, j, 1))
            for side in range(4):
                if corners[side] and not corners[(side + 1) % 4]:
                    # The edge leaves through this side, and comes back in through the next side round that goes into covered.
                    for turn in range(1, 4):
                        other = (side + turn) % 4
                        if not corners[other] and corners[(other + 1) % 4]:
                            following[sides[side]] = sides[other]
                            break

    # Then follow the pieces round into loops.
    loops = []
    while following:
        start, here = next(iter(following.items()))
        del following[start]
        loop_keys = [start]
        while here != start and here in following:
            loop_keys.append(here)
            here = following.pop(here)
        if here != start:
            continue
        loop = [crossing(k) for k in loop_keys]
        loops.append(([p for p, _ in loop], frozenset(source for _, source in loop if source >= 0)))
    return loops

def _area(points: Sequence[Vec]) -> float:
    # Positive when the points go counterclockwise.
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, list(points[1:]) + [points[0]])) / 2

def fit_strokes(strokes: Sequence[PenStroke], smoothness: int = DEFAULT_SMOOTHNESS) -> tuple[StrokeContour, ...]:
    """The closed contours of everything a drawing's pen strokes cover, at a Smoothness, with which strokes each comes from.

    Overlapping strokes are joined into one outline, so the result never overlaps itself: outer contours run counterclockwise
    and holes clockwise. The same strokes and Smoothness always give the same contours, and moving every stroke by whole
    units moves the contours by exactly as much. The contours are in a set order: by where they start, bottom to top and
    then left to right.

    :raises ValueError: If the Smoothness isn't valid.
    """
    if not strokes:
        return ()
    # Everything is worked out relative to the drawing's bottom left, so moving the drawing doesn't change any of the arithmetic.
    ox = min(x for stroke in strokes for x, _ in stroke.points)
    oy = min(y for stroke in strokes for _, y in stroke.points)
    capsules: list[_Capsule] = []
    for index, stroke in enumerate(strokes):
        line = centre_line([(x - ox, y - oy) for x, y in stroke.points], smoothness)
        r = stroke.width / 2
        pieces = list(zip(line, line[1:])) or [(line[0], line[0])]
        capsules += [(a[0], a[1], b[0], b[1], r, index) for a, b in pieces]
    # A round cap turns about 2 * reach / radius radians across the reach, which has to stay well under the crease angle.
    reach = max(_FINEST_GRID * 2, min(stroke.width for stroke in strokes) / 16)
    contours = []
    for loop, sources in swept_edges(capsules):
        if abs(_area(loop)) < 1:
            # Too small to see, like where two strokes only just touch.
            continue
        cubics = fit_loop(loop, _OUTLINE_SIMPLIFY, _OUTLINE_TOLERANCE, reach, _CREASE_ANGLE)
        try:
            contour = cubics_to_contour(cubics, (ox, oy)) if cubics else None
        except ValueError:
            contour = None
        if contour is not None:
            contours.append(StrokeContour(contour, sources))
    contours.sort(key=lambda fitted: (fitted.contour.points[0].y, fitted.contour.points[0].x))
    return tuple(contours)

def strokes_from(points: Iterable[Iterable[tuple[int, int]]], width: int = DEFAULT_STROKE_WIDTH) -> tuple[PenStroke, ...]:
    """Pen strokes from lists of points, all the same width."""
    return tuple(PenStroke(tuple(stroke), width) for stroke in points)

__all__ = ["DEFAULT_STROKE_WIDTH", "MAX_STROKE_WIDTH", "MIN_STROKE_WIDTH", "PenStroke", "StrokeContour", "centre_line", "check_stroke",
           "check_width", "fit_strokes", "strokes_from", "swept_edges"]
