# wwapi/_scripts.py

"""Scripts, their Graphemes, and the Glyphs that draw them: Freehand Glyphs from pen strokes, and text rendered from the Glyphs."""

import os

from freehand import FreehandDrawing
from glyphs import Outline
from pen_stroke import DEFAULT_STROKE_WIDTH, PenStroke
from writing import Grapheme, Script, WritingDirection, code_point_notation, parse_code_point
from wwapi._base import Base, model_errors, mutation, operation
from wwapi.errors import Ambiguous, Invalid, NotFound
from wwapi.resolve import Ref, as_id, candidates, parse_enum

# Until Graphemes can name the Grapheme they came from (#322), the source goes in the name after this, like "ka ← road".
SOURCE_MARK = " ← "

def split_source(name: str) -> tuple[str, str | None]:
    """A Grapheme's name without its source, and the source, if the name has one, like ("ka", "road") for "ka ← road"."""
    if SOURCE_MARK in name:
        base, source = name.split(SOURCE_MARK, 1)
        return base, source
    return name, None

def script_shape(project, script: Script) -> dict:
    """A Script: its name, which way it runs, and how many Graphemes it has and how many of them are drawn."""
    graphemes = script.graphemes
    return {"id": script.id, "name": script.name, "direction": script.direction.name.lower().replace("_", "-"),
            "graphemes": len(graphemes), "drawn": sum(1 for g in graphemes if project.glyphs.get(g) is not None)}

def grapheme_shape(project, script: Script, grapheme: Grapheme) -> dict:
    """A Grapheme: its name, its code point like "U+E000", the text it stands for, and whether it has a Glyph."""
    base, source = split_source(grapheme.name)
    return {"id": grapheme.id, "script": script.name, "name": grapheme.name, "base_name": base, "source": source,
            "code_point": code_point_notation(grapheme.code_point) if grapheme.code_point is not None else None,
            "text": grapheme.text, "composed": grapheme.is_composed, "drawn": project.glyphs.get(grapheme) is not None}

def svg_path(outline: Outline, dx: float = 0, dy: float = 0, flip: bool = True) -> str:
    """An outline as SVG path data. Em units have y going up, and SVG's go down, so y is flipped unless `flip` is off."""
    def point(x: float, y: float) -> str:
        return f"{_n(x + dx)} {_n((-y if flip else y) + dy)}"
    parts = []
    for contour in outline.contours:
        segments = contour.segments()
        parts.append("M" + point(segments[0].start.x, segments[0].start.y))
        for segment in segments:
            controls, end = segment.controls, segment.end
            if len(controls) == 2:
                parts.append("C" + point(controls[0].x, controls[0].y) + " " + point(controls[1].x, controls[1].y) + " " + point(end.x, end.y))
            elif len(controls) == 1:
                parts.append("Q" + point(controls[0].x, controls[0].y) + " " + point(end.x, end.y))
            else:
                parts.append("L" + point(end.x, end.y))
        parts.append("Z")
    return "".join(parts)

def _n(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")

class ScriptsMixin(Base):
    @operation()
    def scripts(self) -> list[dict]:
        """Every Script in the project. Any Language can write with any of them."""
        return [script_shape(self._project, script) for script in self._project.scripts]

    @mutation
    def add_script(self, name: str, direction: str = "left-to-right") -> dict:
        """Add a Script.

        :param name: Its name, which no other Script may have.
        :param direction: Which way its text runs: "left-to-right", "right-to-left" or "top-to-bottom".
        """
        writing_direction = parse_enum("writing direction", WritingDirection, direction)
        name = name.strip()
        if any(script.name.casefold() == name.casefold() for script in self._project.scripts):
            raise Invalid(f"There's already a Script named {name}")
        with model_errors():
            script = self._project.scripts.add(name, writing_direction)
        return script_shape(self._project, script)

    @operation()
    def graphemes(self, script: Ref) -> list[dict]:
        """A Script's Graphemes, in order.

        :param script: The Script's name or ID.
        """
        target = self._script(script)
        return [grapheme_shape(self._project, target, grapheme) for grapheme in target.graphemes]

    @mutation
    def add_grapheme(self, script: Ref, name: str, code_point: str | None = None, source: str | None = None) -> dict:
        """Add a Grapheme to the end of a Script.

        :param script: The Script's name or ID.
        :param name: Its name, like "ka".
        :param code_point: Its code point, like "U+0061", or the character itself. By default, the next free one in the Private Use Area.
        :param source: The Grapheme it evolved from, like "road". Graphemes can't store that yet (#322), so for now it's written into
            the name, like "ka ← road".
        """
        target = self._script(script)
        full_name = name.strip() + (SOURCE_MARK + source.strip() if source is not None and source.strip() else "")
        with model_errors():
            grapheme = target.add_grapheme(code_point, full_name)
        return grapheme_shape(self._project, target, grapheme)

    @mutation
    def draw_glyph(self, script: Ref, grapheme: Ref, strokes: list[list[list[int]]], width: int = DEFAULT_STROKE_WIDTH,
                   smoothness: int | None = None) -> dict:
        """Draw a Grapheme as a Freehand Glyph from pen strokes, fitted the way the app fits what you draw. It replaces any Glyph it had.

        :param script: The Script's name or ID.
        :param grapheme: The Grapheme's name, ID or code point.
        :param strokes: The pen strokes, each a list of [x, y] points along its centre line on the 1000-unit em grid, with y going up
            from the baseline, like [[[100, 700], [500, 700]], [[300, 700], [300, 0]]] for a T.
        :param width: How wide each stroke is, in em units, from 4 to 300.
        :param smoothness: How much wobble to ignore, from 0 to 100. By default, 50.
        """
        target = self._script(script)
        found = self._grapheme(target, grapheme)
        with model_errors():
            pen = tuple(PenStroke(tuple((int(x), int(y)) for x, y in stroke), width) for stroke in strokes)
            drawing = FreehandDrawing(strokes=pen) if smoothness is None else FreehandDrawing(strokes=pen, smoothness=smoothness)
            self._project.glyphs.fit_drawing(found, drawing)
        return grapheme_shape(self._project, target, found)

    @operation()
    def glyph(self, script: Ref, grapheme: Ref) -> dict:
        """A Grapheme's Glyph: the pen strokes it was drawn with, if it's a Freehand Glyph, and its outline, as contours of points and as SVG path data.

        :param script: The Script's name or ID.
        :param grapheme: The Grapheme's name, ID or code point.
        """
        target = self._script(script)
        found = self._grapheme(target, grapheme)
        glyph = self._project.glyphs.get(found)
        if glyph is None:
            return {"script": target.name, "grapheme": found.name, "drawn": False}
        drawing = glyph.drawing
        outline = glyph.outline
        return {
            "script": target.name,
            "grapheme": found.name,
            "drawn": True,
            "freehand": drawing is not None,
            "composed": glyph.is_composed,
            "strokes": [{"points": [list(point) for point in stroke.points], "width": stroke.width} for stroke in drawing.strokes] if drawing else [],
            "shapes": [[list(point) for point in shape] for shape in drawing.shapes] if drawing else [],
            "smoothness": drawing.smoothness if drawing else None,
            "advance_width": glyph.advance_width,
            "contours": [[{"x": p.x, "y": p.y, "kind": p.kind.name.lower()} for p in contour.points] for contour in outline.contours],
            "svg_path": svg_path(outline, flip=False),
        }

    @operation()
    def render(self, script: Ref, text: str | list[Ref], path: str, size: int = 96) -> dict:
        """Write text in a Script to an SVG or PNG file, drawn from its Glyphs and laid out the way it runs.

        :param script: The Script's name or ID.
        :param text: Text whose characters are the Graphemes' code points, or a list of Graphemes by name, ID or code point.
        :param path: The file to write. Its extension, .svg or .png, picks the format.
        :param size: How tall a line is, in pixels.
        """
        from glyph_run import lay_out
        target = self._script(script)
        extension = os.path.splitext(path)[1].lower()
        if extension not in (".svg", ".png"):
            raise Invalid(f"render writes .svg or .png files, not {extension or 'files with no extension'}")
        if isinstance(text, str):
            graphemes = []
            for character in text:
                grapheme = target.grapheme_for(ord(character))
                if grapheme is None:
                    raise NotFound(f"{target.name} has no Grapheme for {character!r} ({code_point_notation(ord(character))})")
                graphemes.append(grapheme)
        else:
            graphemes = [self._grapheme(target, ref) for ref in text]
        drawn, missing = [], []
        for grapheme in graphemes:
            glyph = self._project.glyphs.get(grapheme)
            if glyph is None:
                missing.append(grapheme.name)
            else:
                drawn.append((glyph.outline, glyph.advance_width))
        run = lay_out(drawn, target.direction, target.guide_lines)
        top = target.guide_lines.top
        scale = size / max(run.line_height, 1)
        width_em = max(run.width, 1)
        height_em = max(run.height, run.line_height)
        if extension == ".svg":
            paths = "".join(f'<path d="{svg_path(placed.outline, placed.x, top - placed.y)}"/>' for placed in run.glyphs)
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{_n(width_em * scale)}" height="{_n(height_em * scale)}" '
                   f'viewBox="0 0 {width_em} {height_em}"><g fill="black" fill-rule="evenodd">{paths}</g></svg>\n')
            with model_errors():
                with open(path, "w", encoding="utf-8") as file:
                    file.write(svg)
        else:
            _write_png(path, run, top, scale, width_em, height_em)
        return {"path": path, "glyphs": len(drawn), "missing": missing, "width": round(width_em * scale), "height": round(height_em * scale)}

    # Helpers.

    def _grapheme(self, script: Script, ref: Ref) -> Grapheme:
        """A Grapheme by ID, by name (with or without its source), or by code point, like "U+E000"."""
        graphemes = script.graphemes
        if isinstance(ref, str) and ref.strip().upper().startswith("U+"):
            try:
                grapheme = script.grapheme_for(parse_code_point(ref))
            except ValueError as error:
                raise Invalid(str(error)) from None
            if grapheme is None:
                raise NotFound(f"{script.name} has no Grapheme at {ref.strip().upper()}")
            return grapheme
        wanted = as_id(ref)
        if wanted is not None:
            found = next((g for g in graphemes if g.id == wanted), None)
            if found is None:
                raise NotFound(f"{script.name} has no Grapheme with ID {wanted}. Its Graphemes are: {candidates(graphemes, _describe)}")
            return found
        assert isinstance(ref, str)
        text = ref.strip()
        for match in (lambda g: g.name == text, lambda g: split_source(g.name)[0] == text,
                      lambda g: g.name.casefold() == text.casefold(), lambda g: split_source(g.name)[0].casefold() == text.casefold()):
            found_all = [g for g in graphemes if match(g)]
            if len(found_all) == 1:
                return found_all[0]
            if found_all:
                raise Ambiguous(f"{len(found_all)} Graphemes in {script.name} are named {text!r}, so name one by ID: {candidates(found_all, _describe)}")
        raise NotFound(f"{script.name} has no Grapheme named {text!r}. Its Graphemes are: {candidates(graphemes, _describe)}")

def _describe(grapheme: Grapheme) -> str:
    code = code_point_notation(grapheme.code_point) if grapheme.code_point is not None else "no code point"
    return f"{grapheme.name} (ID {grapheme.id}, {code})"

def _write_png(path: str, run, top: int, scale: float, width_em: int, height_em: int):
    # Qt draws the outlines. It mustn't need a display.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPainterPath, QTransform
    from glyph_editor import outline_path
    if QGuiApplication.instance() is None:
        _write_png.app = QGuiApplication([])  # type: ignore[attr-defined]
    image = QImage(max(1, round(width_em * scale)), max(1, round(height_em * scale)), QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("black"))
    for placed in run.glyphs:
        # Em units have y going up from the baseline, and the image's go down from the top.
        transform = QTransform(scale, 0, 0, -scale, placed.x * scale, (top - placed.y) * scale)
        path_in_pixels: QPainterPath = transform.map(outline_path(placed.outline))
        painter.drawPath(path_in_pixels)
    painter.end()
    if not image.save(path, "PNG"):
        raise Invalid(f"Couldn't write {path}")
