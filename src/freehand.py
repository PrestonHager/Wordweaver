# freehand.py
#
# Fitting freehand drawing to smooth Bézier curves, without any Qt.
# The raw points go through a Ramer–Douglas–Peucker simplification first, then a Schneider-style cubic Bézier fit
# ("An Algorithm for Automatically Fitting Digitized Curves", Graphics Gems, 1990). Smoothness sets both tolerances.
#
# Everything here works on plain (x, y) float pairs in em units, so it can fit closed shapes (Freehand Glyphs drawn as
# closed shapes) and open strokes alike. fit_path is the general entry point, and fit_shape turns a closed shape into a Contour.

import math
from bisect import bisect_left
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from glyphs import MAX_COORDINATE, MIN_COORDINATE, Contour, Outline, Point, PointKind, check_coordinate

Vec = tuple[float, float]
# One cubic Bézier: its start, its two handles, and its end.
Cubic = tuple[Vec, Vec, Vec, Vec]

# Smoothness is a whole number from 0 (follow every wobble) to 100 (ignore a lot of it).
MIN_SMOOTHNESS = 0
MAX_SMOOTHNESS = 100
DEFAULT_SMOOTHNESS = 50
# A shape has to have at least this many different points, spread at least this far apart in em units, to be fitted.
MIN_SHAPE_POINTS = 3
MIN_SHAPE_SIZE = 4
# How sharply the drawing has to turn, in degrees, for it to be a corner instead of part of a curve.
CORNER_ANGLE = 55
# How far apart, in em units, the samples the fit is checked against are.
_SAMPLE_STEP = 8
# A cubic whose handles are this close to the straight line between its ends is saved as a straight line.
_STRAIGHT = 1.0
# How many times the fit nudges its parameters before splitting a curve in two.
_REPARAMETERIZE = 4

def check_smoothness(smoothness: int) -> int:
    """Make sure a number can be a Smoothness, and give it back.

    :raises ValueError: If it isn't a whole number from 0 to 100.
    """
    if not isinstance(smoothness, int) or isinstance(smoothness, bool) or not MIN_SMOOTHNESS <= smoothness <= MAX_SMOOTHNESS:
        raise ValueError(f"Smoothness has to be a whole number from {MIN_SMOOTHNESS} to {MAX_SMOOTHNESS}, not {smoothness!r}")
    return smoothness

def tolerances(smoothness: int) -> tuple[float, float]:
    """The simplification threshold and the fit's error tolerance, in em units, for a Smoothness.

    Both grow with Smoothness, so more of the drawing's wobble falls under them and is smoothed away.
    """
    check_smoothness(smoothness)
    return 0.5 + 0.3 * smoothness, 1.0 + 0.4 * smoothness

def corner_reach(smoothness: int) -> float:
    """How far, in em units, to each side of a point the drawing is looked at to see if it turns a corner there.

    It grows with Smoothness, so wider wobbles stop counting as corners.
    """
    check_smoothness(smoothness)
    return 16.0 + 0.8 * smoothness

def check_shape(points: Sequence[tuple[int, int]]):
    """Make sure some drawn points are enough to fit, like a click or a tiny scribble isn't.

    :raises ValueError: If there are too few different points, or they're all too close together.
    """
    distinct = set(map(tuple, points))
    if len(distinct) < MIN_SHAPE_POINTS:
        raise ValueError(f"A freehand shape needs at least {MIN_SHAPE_POINTS} different points")
    xs = [p[0] for p in distinct]
    ys = [p[1] for p in distinct]
    if max(max(xs) - min(xs), max(ys) - min(ys)) < MIN_SHAPE_SIZE:
        raise ValueError("A freehand shape is too small to fit")

# A little vector arithmetic.

def _sub(a: Vec, b: Vec) -> Vec:
    return a[0] - b[0], a[1] - b[1]

def _add(a: Vec, b: Vec) -> Vec:
    return a[0] + b[0], a[1] + b[1]

def _mul(a: Vec, k: float) -> Vec:
    return a[0] * k, a[1] * k

def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1]

def _length(a: Vec) -> float:
    return math.hypot(a[0], a[1])

def _unit(a: Vec) -> Vec:
    length = _length(a)
    return (a[0] / length, a[1] / length) if length > 1e-12 else (0.0, 0.0)

def _distance_to_segment(p: Vec, a: Vec, b: Vec) -> float:
    ab = _sub(b, a)
    length2 = _dot(ab, ab)
    if length2 < 1e-12:
        return _length(_sub(p, a))
    t = max(0.0, min(1.0, _dot(_sub(p, a), ab) / length2))
    return _length(_sub(p, _add(a, _mul(ab, t))))

# Evaluating Béziers.

def bezier_point(curve: Cubic, t: float) -> Vec:
    """Where a cubic is at t, from 0 at its start to 1 at its end."""
    p0, p1, p2, p3 = curve
    s = 1 - t
    a, b, c, d = s * s * s, 3 * s * s * t, 3 * s * t * t, t * t * t
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])

def _bezier_derivatives(curve: Cubic, t: float) -> tuple[Vec, Vec]:
    p0, p1, p2, p3 = curve
    s = 1 - t
    d1 = [3 * (s * s * (p1[i] - p0[i]) + 2 * s * t * (p2[i] - p1[i]) + t * t * (p3[i] - p2[i])) for i in (0, 1)]
    d2 = [6 * (s * (p2[i] - 2 * p1[i] + p0[i]) + t * (p3[i] - 2 * p2[i] + p1[i])) for i in (0, 1)]
    return (d1[0], d1[1]), (d2[0], d2[1])

# Cleaning up the raw points.

def dedupe(points: Sequence[Vec], closed: bool = False) -> list[Vec]:
    """The points without any that repeat the one before them (or, for a closed shape, the first one at the end)."""
    cleaned: list[Vec] = []
    for point in points:
        point = (float(point[0]), float(point[1]))
        if not cleaned or point != cleaned[-1]:
            cleaned.append(point)
    while closed and len(cleaned) > 1 and cleaned[-1] == cleaned[0]:
        cleaned.pop()
    return cleaned

def simplify(points: Sequence[Vec], tolerance: float) -> list[Vec]:
    """Ramer–Douglas–Peucker: drop the points of an open polyline that are within `tolerance` of the line through their neighbors.

    The first and last points are always kept.
    """
    points = list(points)
    if len(points) <= 2:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    # Use a stack instead of recursion, since a long drawing can have thousands of points.
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        far, far_distance = -1, tolerance
        for i in range(first + 1, last):
            distance = _distance_to_segment(points[i], points[first], points[last])
            if distance > far_distance:
                far, far_distance = i, distance
        if far >= 0:
            keep[far] = True
            stack += [(first, far), (far, last)]
    return [point for point, kept in zip(points, keep) if kept]

def _densify(points: Sequence[Vec]) -> list[Vec]:
    # Put extra points along each edge of a polyline, so the fit is checked along the whole of it and not just at its corners.
    # Short runs get at least a few points too.
    total = sum(_length(_sub(b, a)) for a, b in zip(points, points[1:]))
    step = max(0.5, min(_SAMPLE_STEP, total / 8))
    dense = [points[0]]
    for a, b in zip(points, points[1:]):
        pieces = max(1, math.ceil(_length(_sub(b, a)) / step))
        dense += [_add(a, _mul(_sub(b, a), k / pieces)) for k in range(1, pieces)] + [b]
    return dense

def find_corners(points: Sequence[Vec], reach: float, closed: bool) -> list[int]:
    """The indexes of the points where the drawing turns sharply enough to be a corner.

    The turn at each point is measured between the drawing `reach` em units before it and `reach` after it, so small wobble
    doesn't count, and only the sharpest point of each turn is a corner.
    """
    n = len(points)
    if n < 3:
        return []
    # How far along the drawing each point is.
    along = [0.0]
    for a, b in zip(points, points[1:]):
        along.append(along[-1] + _length(_sub(b, a)))
    total = along[-1] + (_length(_sub(points[0], points[-1])) if closed else 0.0)
    # A small drawing is looked at more closely, so it can still have corners.
    reach = min(reach, total / 8)
    if reach <= 0:
        return []

    def at(distance: float) -> Vec | None:
        # The point `distance` along the drawing, going round again for a closed shape.
        if closed:
            distance %= total
        elif not 0 <= distance <= along[-1]:
            return None
        i = bisect_left(along, distance)
        if i == 0:
            return points[0]
        if i >= n:
            a, b, start, length = points[-1], points[0], along[-1], total - along[-1]
        else:
            a, b, start, length = points[i - 1], points[i], along[i - 1], along[i] - along[i - 1]
        return _add(a, _mul(_sub(b, a), (distance - start) / length)) if length > 1e-12 else a

    # Each place is averaged with the drawing just around it, so one shaky point can't look like a corner on its own.
    spread = [reach / 3 * k / 3 for k in range(-3, 4)]

    def smoothed(distance: float) -> Vec | None:
        nearby = [at(distance + d) for d in spread]
        nearby = [p for p in nearby if p is not None]
        if not nearby:
            return None
        return sum(p[0] for p in nearby) / len(nearby), sum(p[1] for p in nearby) / len(nearby)

    turns = [0.0] * n
    for i in range(n):
        before, here, after = smoothed(along[i] - reach), smoothed(along[i]), smoothed(along[i] + reach)
        if before is None or here is None or after is None or at(along[i] - reach) is None or at(along[i] + reach) is None:
            continue
        into, out = _unit(_sub(here, before)), _unit(_sub(after, here))
        turns[i] = math.degrees(math.acos(max(-1.0, min(1.0, _dot(into, out)))))
    candidates = [i for i in range(n) if turns[i] >= CORNER_ANGLE]
    corners = []
    for i in candidates:
        # Keep only the sharpest point within reach, taking the first one on a tie.
        sharpest = True
        for j in candidates:
            if j == i:
                continue
            gap = abs(along[j] - along[i])
            if closed:
                gap = min(gap, total - gap)
            if gap <= reach and (turns[j] > turns[i] or (turns[j] == turns[i] and j < i)):
                sharpest = False
                break
        if sharpest:
            corners.append(i)
    return corners

# The Schneider fit.

def _parameterize(points: Sequence[Vec]) -> list[float]:
    # Chord-length parameters: how far along the points each one is, from 0 to 1.
    u = [0.0]
    for a, b in zip(points, points[1:]):
        u.append(u[-1] + _length(_sub(b, a)))
    total = u[-1]
    return [value / total for value in u] if total > 0 else [i / (len(u) - 1) for i in range(len(u))]

def _generate(points: Sequence[Vec], u: Sequence[float], start_tangent: Vec, end_tangent: Vec) -> Cubic:
    # The least-squares cubic through the end points, leaving them along the given tangents (end_tangent points backwards).
    first, last = points[0], points[-1]
    c00 = c01 = c11 = x0 = x1 = 0.0
    for point, t in zip(points, u):
        s = 1 - t
        b0, b1, b2, b3 = s * s * s, 3 * s * s * t, 3 * s * t * t, t * t * t
        a0, a1 = _mul(start_tangent, b1), _mul(end_tangent, b2)
        c00 += _dot(a0, a0)
        c01 += _dot(a0, a1)
        c11 += _dot(a1, a1)
        rest = _sub(point, _add(_mul(first, b0 + b1), _mul(last, b2 + b3)))
        x0 += _dot(a0, rest)
        x1 += _dot(a1, rest)
    det = c00 * c11 - c01 * c01
    chord = _length(_sub(last, first))
    alpha_start = alpha_end = 0.0
    if abs(det) > 1e-12:
        alpha_start = (x0 * c11 - x1 * c01) / det
        alpha_end = (c00 * x1 - c01 * x0) / det
    # Handles that are tiny, point the wrong way, or reach past the far end mean the solve broke down (they'd make a loop),
    # so fall back to a third of the chord.
    if not (1e-6 * chord < alpha_start <= chord and 1e-6 * chord < alpha_end <= chord):
        alpha_start = alpha_end = chord / 3
    return first, _add(first, _mul(start_tangent, alpha_start)), _add(last, _mul(end_tangent, alpha_end)), last

def _max_error(points: Sequence[Vec], curve: Cubic, u: Sequence[float]) -> tuple[float, int]:
    # The farthest any point is from where the curve puts it, and which point that is (never an end point).
    worst, split = 0.0, len(points) // 2
    for i in range(1, len(points) - 1):
        error = _length(_sub(bezier_point(curve, u[i]), points[i]))
        if error >= worst:
            worst, split = error, i
    return worst, split

def _reparameterize(points: Sequence[Vec], curve: Cubic, u: Sequence[float]) -> list[float]:
    # One step of Newton's method for each point, moving its t to where the curve comes closest to it.
    better = []
    for point, t in zip(points, u):
        d1, d2 = _bezier_derivatives(curve, t)
        off = _sub(bezier_point(curve, t), point)
        denominator = _dot(d1, d1) + _dot(off, d2)
        better.append(min(1.0, max(0.0, t - _dot(off, d1) / denominator)) if abs(denominator) > 1e-12 else t)
    # Newton can swap neighbors, and t has to keep going up.
    for i in range(1, len(better)):
        better[i] = max(better[i], better[i - 1])
    return better

def fit_cubics(points: Sequence[Vec], tolerance: float, start_tangent: Vec | None = None, end_tangent: Vec | None = None) -> list[Cubic]:
    """Fit an open run of points with as few cubics as stay within `tolerance` em units of every point.

    The cubics join smoothly, start at the first point, and end at the last one.

    :param start_tangent: Which way the first cubic leaves the first point. By default, toward the second point.
    :param end_tangent: Which way the last cubic leaves the last point, going backwards. By default, toward the one before it.
    """
    points = list(points)
    if len(points) < 2:
        return []
    start_tangent = _unit(start_tangent) if start_tangent is not None else _unit(_sub(points[1], points[0]))
    end_tangent = _unit(end_tangent) if end_tangent is not None else _unit(_sub(points[-2], points[-1]))
    cubics: list[Cubic] = []
    # Fit pieces left to right with a stack, so a long drawing doesn't run out of recursion.
    stack = [(points, start_tangent, end_tangent)]
    while stack:
        run, t1, t2 = stack.pop()
        if len(run) == 2:
            third = _length(_sub(run[1], run[0])) / 3
            cubics.append((run[0], _add(run[0], _mul(t1, third)), _add(run[1], _mul(t2, third)), run[1]))
            continue
        u = _parameterize(run)
        curve = _generate(run, u, t1, t2)
        error, split = _max_error(run, curve, u)
        if error > tolerance and error < 4 * tolerance:
            for _ in range(_REPARAMETERIZE):
                u = _reparameterize(run, curve, u)
                curve = _generate(run, u, t1, t2)
                error, split = _max_error(run, curve, u)
                if error <= tolerance:
                    break
        if error <= tolerance:
            cubics.append(curve)
            continue
        # Split at the worst point, with the curve going through it smoothly.
        center = _unit(_sub(run[split - 1], run[split + 1]))
        if center == (0.0, 0.0):
            center = _unit(_sub(run[split - 1], run[split]))
        # The right half goes on the stack first, so the left half is fitted first.
        stack.append((run[split:], _mul(center, -1), t2))
        stack.append((run[:split + 1], t1, center))
    return cubics

def _fit_run(points: Sequence[Vec], smoothness: int, start_tangent: Vec | None = None, end_tangent: Vec | None = None) -> list[Cubic]:
    # Simplify, then fit, one run of points between two corners.
    simplify_tolerance, fit_tolerance = tolerances(smoothness)
    simplified = simplify(points, simplify_tolerance)
    if len(simplified) < 2:
        return []
    return fit_cubics(_densify(simplified), fit_tolerance, start_tangent, end_tangent)

def fit_path(points: Sequence[Vec], smoothness: int = DEFAULT_SMOOTHNESS, closed: bool = True) -> list[Cubic]:
    """Fit drawn points to cubic Béziers at a Smoothness. Higher Smoothness ignores more wobble and gives fewer cubics.

    Sharp turns stay as corners, and everything between them is smooth.
    For a closed shape, the last cubic ends where the first one starts.

    :raises ValueError: If the Smoothness isn't valid.
    """
    simplify_tolerance, _ = tolerances(smoothness)
    points = dedupe(points, closed)
    if len(points) < 2:
        return []
    corners = find_corners(points, corner_reach(smoothness), closed)
    if not closed:
        cuts = [0] + [c for c in corners if 0 < c < len(points) - 1] + [len(points) - 1]
        return [cubic for a, b in zip(cuts, cuts[1:]) for cubic in _fit_run(points[a:b + 1], smoothness)]
    if corners:
        # Go round from the first corner, fitting each run from one corner to the next.
        n = len(points)
        cubics = []
        for k, a in enumerate(corners):
            b = corners[(k + 1) % len(corners)]
            run = [points[i % n] for i in range(a, (b if b > a else b + n) + 1)]
            cubics += _fit_run(run, smoothness)
        return cubics
    # A smooth loop with no corners: simplify it whole, then split it in two at the points farthest apart, so it's smooth there too.
    far = max(range(len(points)), key=lambda i: _length(_sub(points[i], points[0])))
    first_part = simplify(points[:far + 1], simplify_tolerance)
    loop = first_part[:-1] + simplify(points[far:] + points[:1], simplify_tolerance)[:-1]
    half = len(first_part) - 1
    n = len(loop)

    def tangent(i: int) -> Vec:
        # Through a point, from the one before it to the one after.
        return _unit(_sub(loop[(i + 1) % n], loop[(i - 1) % n]))

    _, fit_tolerance = tolerances(smoothness)
    first_half = loop[:half + 1]
    second_half = loop[half:] + loop[:1]
    return (fit_cubics(_densify(first_half), fit_tolerance, tangent(0), _mul(tangent(half), -1))
            + fit_cubics(_densify(second_half), fit_tolerance, tangent(half), _mul(tangent(0), -1)))

# Turning the fit into a Contour on the em grid.

def _grid(value: float) -> int:
    return max(MIN_COORDINATE, min(MAX_COORDINATE, round(value)))

def is_straight(curve: Cubic) -> bool:
    """Whether a cubic is near enough a straight line to save as one."""
    start, c1, c2, end = curve
    return _distance_to_segment(c1, start, end) <= _STRAIGHT and _distance_to_segment(c2, start, end) <= _STRAIGHT

def cubics_to_contour(cubics: Sequence[Cubic]) -> Contour:
    """A closed chain of cubics as a Contour on the em grid, with nearly straight cubics made straight lines.

    :raises ValueError: If there's nothing left once it's rounded to the grid.
    """
    points: list[Point] = []
    for curve in cubics:
        start = Point(_grid(curve[0][0]), _grid(curve[0][1]))
        end = (_grid(curve[3][0]), _grid(curve[3][1]))
        if is_straight(curve):
            # A straight line that rounds to nothing isn't worth a point.
            if (start.x, start.y) != end:
                points.append(start)
            continue
        points += [start, Point(_grid(curve[1][0]), _grid(curve[1][1]), PointKind.CUBIC), Point(_grid(curve[2][0]), _grid(curve[2][1]), PointKind.CUBIC)]
    if sum(point.is_on_curve for point in points) < 2:
        raise ValueError("The freehand shape is too small to fit")
    return Contour(tuple(points))

def fit_shape(points: Sequence[tuple[int, int]], smoothness: int = DEFAULT_SMOOTHNESS) -> Contour:
    """Fit a freehand closed shape to a Contour at a Smoothness. The same points and Smoothness always give the same Contour.

    :raises ValueError: If the shape is too small to fit (see check_shape), or the Smoothness isn't valid.
    """
    check_shape(points)
    return cubics_to_contour(fit_path([(float(x), float(y)) for x, y in points], smoothness, closed=True))

# The drawing a Freehand Glyph is fitted from.

# One closed shape as drawn: its points in order, on the em grid. The last point joins back to the first.
Shape = tuple[tuple[int, int], ...]

@dataclass(frozen=True)
class FreehandDrawing:
    """What the user drew by hand for a Freehand Glyph, kept so it can be refitted, and the Smoothness it's fitted at.

    Each shape is fitted to one closed contour, in order.
    """
    shapes: tuple[Shape, ...] = ()
    smoothness: int = DEFAULT_SMOOTHNESS

    def __post_init__(self):
        shapes = tuple(tuple((check_coordinate(x), check_coordinate(y)) for x, y in shape) for shape in self.shapes)
        for shape in shapes:
            check_shape(shape)
        object.__setattr__(self, "shapes", shapes)
        check_smoothness(self.smoothness)

    @property
    def is_empty(self) -> bool:
        return not self.shapes

    def with_shape(self, shape: Iterable[tuple[int, int]]) -> "FreehandDrawing":
        """The same drawing with one more shape at the end."""
        return FreehandDrawing(self.shapes + (tuple(shape),), self.smoothness)

    def without_shape(self, index: int) -> "FreehandDrawing":
        """The same drawing with one shape taken out."""
        return FreehandDrawing(self.shapes[:index] + self.shapes[index + 1:], self.smoothness)

    def moved(self, dx: int, dy: int) -> "FreehandDrawing":
        """The same drawing moved over by (dx, dy) em units. Its fit moves by the same amount.

        :raises ValueError: If a point would go off the em grid.
        """
        return FreehandDrawing(tuple(tuple((x + dx, y + dy) for x, y in shape) for shape in self.shapes), self.smoothness)

    def at(self, smoothness: int) -> "FreehandDrawing":
        """The same shapes at another Smoothness."""
        return FreehandDrawing(self.shapes, smoothness)

    def contours(self) -> tuple[Contour, ...]:
        """Each shape fitted at the drawing's Smoothness, in order."""
        return tuple(fit_shape(shape, self.smoothness) for shape in self.shapes)

    def fit(self) -> Outline:
        """The drawing fitted to an outline at its Smoothness. The same drawing always gives the same outline."""
        return Outline(self.contours())

def drawing_to_deltas(drawing: FreehandDrawing) -> list[list[int]]:
    """Turn a drawing's shapes into what's saved: for each shape, the x and y of each point as the change from the point
    before it, carrying on from one shape to the next (the first point is from 0, 0), like outline_to_deltas.
    """
    saved = []
    x = y = 0
    for shape in drawing.shapes:
        deltas = []
        for px, py in shape:
            deltas += [px - x, py - y]
            x, y = px, py
        saved.append(deltas)
    return saved

def drawing_from_deltas(saved: Iterable[Iterable[int]], smoothness: int) -> FreehandDrawing:
    """Read back what drawing_to_deltas made.

    :raises ValueError: If it isn't a valid drawing.
    """
    shapes = []
    x = y = 0
    for deltas in saved:
        deltas = list(deltas)
        if len(deltas) % 2:
            raise ValueError("A freehand shape needs an x and a y for each point")
        shape = []
        for i in range(0, len(deltas), 2):
            x, y = x + deltas[i], y + deltas[i + 1]
            shape.append((x, y))
        shapes.append(tuple(shape))
    return FreehandDrawing(tuple(shapes), smoothness)

__all__ = ["FreehandDrawing", "Shape", "drawing_from_deltas", "drawing_to_deltas", "CORNER_ANGLE", "Cubic", "DEFAULT_SMOOTHNESS", "MAX_SMOOTHNESS", "MIN_SHAPE_POINTS", "MIN_SHAPE_SIZE", "MIN_SMOOTHNESS", "Vec",
           "bezier_point", "check_shape", "corner_reach", "check_smoothness", "cubics_to_contour", "dedupe", "find_corners", "fit_cubics", "fit_path",
           "fit_shape", "is_straight", "simplify", "tolerances"]
