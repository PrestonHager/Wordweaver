# glyph_derivation.py

"""Glyph Derivation: redrawing a Grapheme's Glyph from its Source Grapheme's, with named steps, the way a Script's shapes wear down over time.

Each step is a line of text, like "rotate 90" or "drop_strokes 2". They run in order on the source Glyph's pieces: a Freehand Glyph's
shapes and pen strokes, then any contours drawn with Bézier tools. Rotating, mirroring and scaling go about the middle of all the points,
and ones in a row go about the same middle and are put back on the em grid once, so turning there and back gives what you started with.

- ``drop_strokes N …``: take out pieces, counted from 1 in that order.
- ``simplify [T]``: take out the points of the drawn shapes and strokes within T em units of a straight line (20 by default).
- ``angular``: fit the drawing and turn every curve into a straight line. It's no longer a Freehand Glyph after this.
- ``round [A]``: fit the drawing A Smoothness smoother (30 by default), so it has fewer, rounder curves.
- ``rotate D``: turn it D degrees anticlockwise.
- ``mirror [horizontal | vertical]``: flip it left to right (by default) or upside down.
- ``scale X [Y]``: make it X times as wide and Y times as tall (Y is X by default).

The source is left as it is, and the target gets a Freehand Glyph if there's still a drawing, or else a Bézier one.
"""

import math
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from enum import Enum

from freehand import FreehandDrawing, check_smoothness, simplify
from glyphs import Contour, Glyph, Glyphs, Outline, Point, check_coordinate
from writing import Grapheme

DEFAULT_SIMPLIFY = 20
DEFAULT_ROUND = 30
MAX_SCALE = 10
MAX_TOLERANCE = 500

class StepKind(Enum):
    DROP_STROKES = "drop_strokes"
    SIMPLIFY = "simplify"
    ANGULAR = "angular"
    ROUND = "round"
    ROTATE = "rotate"
    MIRROR = "mirror"
    SCALE = "scale"

AXES = ("horizontal", "vertical")

@dataclass(frozen=True)
class DerivationStep:
    """One step of a Glyph Derivation, and its numbers: which pieces, the tolerance, the amount, the angle, or the scales."""
    kind: StepKind
    numbers: tuple[float, ...] = ()
    axis: str | None = None

    def __str__(self) -> str:
        words = [self.kind.value] + [str(_whole(float(n))) for n in self.numbers] + ([self.axis] if self.axis else [])
        if self.kind is StepKind.SCALE and len(self.numbers) == 2 and self.numbers[0] == self.numbers[1]:
            words = words[:2]
        return " ".join(words)

STEP_NAMES = ", ".join(kind.value for kind in StepKind)

def parse_step(text: str) -> DerivationStep:
    """Read one step, like "rotate 90". Names ignore case, and dashes or spaces in them work like underscores.

    :raises ValueError: If it isn't a step, or its numbers are missing or out of range. The message says what it can be.
    """
    words = text.strip().split()
    if not words:
        raise ValueError(f"A step needs a name. It can be: {STEP_NAMES}")
    name = words[0].casefold().replace("-", "_")
    # "drop strokes 2" works too.
    if name == "drop" and len(words) > 1 and words[1].casefold() == "strokes":
        name, words = "drop_strokes", words[1:]
    args = words[1:]
    kind = next((k for k in StepKind if k.value == name), None)
    if kind is None:
        raise ValueError(f"{words[0]!r} isn't a step. It can be: {STEP_NAMES}")

    def numbers(least: int, most: int) -> list[float]:
        if not least <= len(args) <= most:
            wanted = f"{least}" if least == most else f"{least} to {most}" if most < 99 else f"at least {least}"
            raise ValueError(f"{kind.value} takes {wanted} number{'s' if most != 1 else ''}, not {len(args)}: {text.strip()!r}")
        try:
            return [float(arg) for arg in args]
        except ValueError:
            raise ValueError(f"{kind.value} takes numbers: {text.strip()!r}") from None

    if kind is StepKind.DROP_STROKES:
        found = numbers(1, 99)
        if any(n < 1 or not n.is_integer() for n in found):
            raise ValueError(f"drop_strokes counts pieces from 1: {text.strip()!r}")
        return DerivationStep(kind, tuple(int(n) for n in found))
    if kind is StepKind.SIMPLIFY:
        found = numbers(0, 1) or [DEFAULT_SIMPLIFY]
        if not 0 < found[0] <= MAX_TOLERANCE:
            raise ValueError(f"simplify's tolerance is in em units, from above 0 to {MAX_TOLERANCE}: {text.strip()!r}")
        return DerivationStep(kind, (_whole(found[0]),))
    if kind is StepKind.ANGULAR:
        numbers(0, 0)
        return DerivationStep(kind)
    if kind is StepKind.ROUND:
        found = numbers(0, 1) or [DEFAULT_ROUND]
        if not 0 < found[0] <= 100 or not found[0].is_integer():
            raise ValueError(f"round's amount is a whole number of Smoothness, from 1 to 100: {text.strip()!r}")
        return DerivationStep(kind, (int(found[0]),))
    if kind is StepKind.ROTATE:
        return DerivationStep(kind, (_whole(numbers(1, 1)[0]),))
    if kind is StepKind.MIRROR:
        if len(args) > 1 or (args and args[0].casefold() not in AXES):
            raise ValueError(f"mirror takes horizontal or vertical: {text.strip()!r}")
        return DerivationStep(kind, axis=args[0].casefold() if args else "horizontal")
    found = numbers(1, 2)
    if any(not 0 < n <= MAX_SCALE for n in found):
        raise ValueError(f"scale's sizes are above 0 and up to {MAX_SCALE}: {text.strip()!r}")
    return DerivationStep(kind, (_whole(found[0]), _whole(found[-1])))

def _whole(number: float) -> float:
    # Whole numbers read back without ".0".
    return int(number) if number.is_integer() else number

def parse_steps(text: str | Iterable[str]) -> list[DerivationStep]:
    """Read steps from text with one per line or separated by semicolons, or from a list of them. Blank ones are skipped."""
    lines = re.split(r"[;\n]", text) if isinstance(text, str) else list(text)
    return [parse_step(line) for line in lines if line.strip()]

@dataclass(frozen=True)
class _Pieces:
    # What a derivation works on: a Freehand Glyph's drawing, if it still has one, and any contours drawn with Bézier tools.
    drawing: FreehandDrawing | None
    contours: tuple[Contour, ...]

    @property
    def count(self) -> int:
        return (len(self.drawing.shapes) + len(self.drawing.strokes) if self.drawing else 0) + len(self.contours)

    def all_points(self) -> list[tuple[float, float]]:
        found: list[tuple[float, float]] = []
        if self.drawing is not None:
            found += [p for shape in self.drawing.shapes for p in shape]
            found += [p for stroke in self.drawing.strokes for p in stroke.points]
        found += [(p.x, p.y) for contour in self.contours for p in contour.points]
        return found

    def mapped(self, move: Callable[[float, float], tuple[float, float]]) -> "_Pieces":
        def grid(x: float, y: float) -> tuple[int, int]:
            nx, ny = move(x, y)
            try:
                return check_coordinate(round(nx)), check_coordinate(round(ny))
            except ValueError:
                raise ValueError("That would move the Glyph off the em grid") from None
        drawing = None
        if self.drawing is not None:
            shapes = tuple(tuple(grid(x, y) for x, y in shape) for shape in self.drawing.shapes)
            strokes = tuple(replace(stroke, points=tuple(grid(x, y) for x, y in stroke.points)) for stroke in self.drawing.strokes)
            drawing = FreehandDrawing(shapes, self.drawing.smoothness, strokes)
        contours = tuple(Contour(tuple(Point(*grid(p.x, p.y), p.kind) for p in contour.points)) for contour in self.contours)
        return _Pieces(drawing, contours)

def _pieces_of(glyphs: Glyphs, source: Grapheme) -> _Pieces:
    glyph = glyphs.get(source)
    outline = glyphs.outline(source)
    if glyph is None or outline is None or (outline.is_empty and (glyph.drawing is None or glyph.drawing.is_empty)):
        raise ValueError(f"{source.name} has no Glyph to derive from")
    if glyph.drawing is not None:
        # The fitted contours come from the drawing, so only the ones after them were drawn with Bézier tools.
        return _Pieces(glyph.drawing, outline.contours[glyph.fitted_count:])
    return _Pieces(None, outline.contours)

def _needs_drawing(pieces: _Pieces, step: DerivationStep) -> FreehandDrawing:
    if pieces.drawing is None:
        raise ValueError(f"{step} needs a Freehand Glyph, drawn by hand, and this one is drawn with Bézier tools"
                         + (" (or a step before made it angular)" if step.kind is not StepKind.ANGULAR else ""))
    return pieces.drawing

def _middle(pieces: _Pieces) -> tuple[float, float]:
    points = pieces.all_points()
    if not points:
        return 0.0, 0.0
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

def _simplify_shape(shape: Sequence[tuple[int, int]], tolerance: float) -> tuple[tuple[int, int], ...]:
    # A closed shape is simplified as a line from its first point round and back to it, and keeps at least 3 points.
    loop = simplify(list(shape) + [shape[0]], tolerance)[:-1]
    return tuple(loop) if len(loop) >= 3 else tuple(shape)  # pyright: ignore[reportReturnType]  simplify keeps the points it's given.

def _apply(pieces: _Pieces, step: DerivationStep) -> _Pieces:
    kind = step.kind
    if kind is StepKind.DROP_STROKES:
        count = pieces.count
        if any(n > count for n in step.numbers):
            raise ValueError(f"There {'is' if count == 1 else 'are'} only {count} piece{'' if count == 1 else 's'} to drop from")
        drop = {int(n) - 1 for n in step.numbers}
        if len(drop) >= count:
            raise ValueError("That would drop every piece, and leave nothing to draw")
        drawing = pieces.drawing
        offset = 0
        if drawing is not None:
            shapes = tuple(s for i, s in enumerate(drawing.shapes) if i not in drop)
            offset = len(drawing.shapes)
            strokes = tuple(s for i, s in enumerate(drawing.strokes) if i + offset not in drop)
            offset += len(drawing.strokes)
            drawing = FreehandDrawing(shapes, drawing.smoothness, strokes)
        contours = tuple(c for i, c in enumerate(pieces.contours) if i + offset not in drop)
        return _Pieces(drawing, contours)
    if kind is StepKind.SIMPLIFY:
        drawing = _needs_drawing(pieces, step)
        tolerance = step.numbers[0]
        shapes = tuple(_simplify_shape(shape, tolerance) for shape in drawing.shapes)
        strokes = tuple(replace(stroke, points=tuple(simplify(stroke.points, tolerance))) for stroke in drawing.strokes)
        return _Pieces(FreehandDrawing(shapes, drawing.smoothness, strokes), pieces.contours)  # pyright: ignore[reportArgumentType]  simplify keeps int points.
    if kind is StepKind.ROUND:
        drawing = _needs_drawing(pieces, step)
        return _Pieces(drawing.at(check_smoothness(min(100, drawing.smoothness + int(step.numbers[0])))), pieces.contours)
    if kind is StepKind.ANGULAR:
        fitted = pieces.drawing.fit().contours if pieces.drawing is not None else ()
        corners = []
        for contour in fitted + pieces.contours:
            on_curve = tuple(p for p in contour.points if p.is_on_curve)
            if len(on_curve) >= 2:
                corners.append(Contour(on_curve))
        return _Pieces(None, tuple(corners))
    raise AssertionError(f"{kind} is turned with _matrix")

# A 2×2 matrix (a, b, c, d) for x' = a·x + b·y, y' = c·x + d·y, about a middle point.
Matrix = tuple[float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0)

def _matrix(step: DerivationStep) -> Matrix | None:
    """The matrix for a rotate, mirror or scale step, or None for the other steps."""
    if step.kind is StepKind.ROTATE:
        angle = math.radians(step.numbers[0])
        cos, sin = math.cos(angle), math.sin(angle)
        return cos, -sin, sin, cos
    if step.kind is StepKind.MIRROR:
        return (1.0, 0.0, 0.0, -1.0) if step.axis == "vertical" else (-1.0, 0.0, 0.0, 1.0)
    if step.kind is StepKind.SCALE:
        return step.numbers[0], 0.0, 0.0, step.numbers[1]
    return None

def _then(first: Matrix, second: Matrix) -> Matrix:
    """The matrix for `first`, then `second`."""
    a, b, c, d = second
    e, f, g, h = first
    return a * e + b * g, a * f + b * h, c * e + d * g, c * f + d * h

def _turn(pieces: _Pieces, matrix: Matrix) -> _Pieces:
    if all(abs(x - y) < 1e-12 for x, y in zip(matrix, IDENTITY)):
        return pieces
    cx, cy = _middle(pieces)
    a, b, c, d = matrix
    return pieces.mapped(lambda x, y: (cx + a * (x - cx) + b * (y - cy), cy + c * (x - cx) + d * (y - cy)))

def _run(pieces: _Pieces, steps: Iterable[DerivationStep]) -> _Pieces:
    # Rotate, mirror and scale steps in a row are put together and turned about one middle point, then put on the grid once,
    # so "rotate 45; rotate -45" gives back what it started with, and "rotate 30; rotate 30" is "rotate 60".
    matrix = IDENTITY
    for step in steps:
        turn = _matrix(step)
        if turn is not None:
            matrix = _then(matrix, turn)
            continue
        pieces = _turn(pieces, matrix)
        matrix = IDENTITY
        pieces = _apply(pieces, step)
    return _turn(pieces, matrix)

def derived_outline(glyphs: Glyphs, source: Grapheme, steps: Iterable[DerivationStep]) -> tuple[Outline, FreehandDrawing | None]:
    """What the steps make of the source's Glyph, without changing anything: the outline, and the drawing if it's still freehand.

    :raises ValueError: If the source has no Glyph, a step doesn't fit it, or the result goes off the em grid.
    """
    pieces = _run(_pieces_of(glyphs, source), steps)
    if pieces.drawing is not None:
        return Outline(pieces.drawing.fit().contours + pieces.contours), pieces.drawing
    return Outline(pieces.contours), None

def derive_glyph(glyphs: Glyphs, source: Grapheme, target: Grapheme, steps: Iterable[DerivationStep]) -> Glyph:
    """Redraw the target's Glyph from the source's with these steps, replacing any Glyph the target had. The source doesn't change.

    :raises ValueError: If the source has no Glyph, a step doesn't fit it (like round on a Glyph drawn with Bézier tools),
        or the result goes off the em grid. Then the target doesn't change.
    :raises KeyError: If either Grapheme isn't in the Project.
    """
    outline, drawing = derived_outline(glyphs, source, steps)
    if drawing is not None:
        return glyphs.set_outline(target, outline, drawing, drawing.fitted_count)
    return glyphs.set_outline(target, outline)

__all__ = ["DerivationStep", "StepKind", "derive_glyph", "derived_outline", "parse_step", "parse_steps"]
