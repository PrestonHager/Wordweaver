# wwapi/_scripts.py

"""Scripts, their Graphemes, and the Glyphs that draw them: Freehand Glyphs from pen strokes, and text rendered from the Glyphs."""

import os

from freehand import FreehandDrawing
from descriptors import Descriptors
from glyph_derivation import derive_glyph, parse_steps
from glyphs import Outline
from pen_stroke import DEFAULT_STROKE_WIDTH, PenStroke
from writing import Grapheme, Script, WritingDirection, code_point_notation
from wwapi._base import Base, descriptor_pairs, model_errors, mutation, operation
from wwapi.shapes import descriptor_list
from wwapi.errors import Invalid, NotFound
from wwapi.resolve import Ref, parse_enum

def script_shape(project, script: Script) -> dict:
    """A Script: its name, which way it runs, how many Graphemes it has and how many of them are drawn, and its Descriptors."""
    graphemes = script.graphemes
    return {"id": script.id, "name": script.name, "direction": script.direction.name.lower().replace("_", "-"),
            "graphemes": len(graphemes), "drawn": sum(1 for g in graphemes if project.glyphs.get(g) is not None),
            "descriptors": descriptor_list(script.descriptors)}

def grapheme_shape(project, script: Script, grapheme: Grapheme) -> dict:
    """A Grapheme: its name, its code point like "U+E000", the text it stands for, whether it has a Glyph, and its Source Grapheme."""
    return {"id": grapheme.id, "script": script.name, "name": grapheme.name, "source": source_shape(project, grapheme),
            "code_point": code_point_notation(grapheme.code_point) if grapheme.code_point is not None else None,
            "text": grapheme.text, "composed": grapheme.is_composed, "drawn": project.glyphs.get(grapheme) is not None}

def source_shape(project, grapheme: Grapheme) -> dict | None:
    """The Source Grapheme a Grapheme evolved from, by ID, Script and name, or None if it has none."""
    source = project.scripts.source_of(grapheme)
    if source is None:
        return None
    script = project.scripts.script_of(source)
    return {"id": source.id, "script": script.name if script is not None else None, "name": source.name}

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
    def _source(self, script: Script, source: Ref, source_script: Ref | None) -> Grapheme:
        # A Source Grapheme, in the given Script or else the same one.
        return self._grapheme(self._script(source_script) if source_script is not None else script, source)

    def _new_script_name(self, name: str, script: Script | None = None) -> str:
        name = name.strip()
        if not name:
            raise Invalid("A Script needs a name")
        if any(other is not script and other.name.casefold() == name.casefold() for other in self._project.scripts):
            raise Invalid(f"There's already a Script named {name}")
        return name

    @operation()
    def scripts(self) -> list[dict]:
        """Every Script in the project. Any Language can write with any of them."""
        return [script_shape(self._project, script) for script in self._project.scripts]

    @operation()
    def script(self, name: Ref) -> dict:
        """One Script, with its Graphemes under `grapheme_list`.

        :param name: The Script's name or ID.
        """
        target = self._script(name)
        return script_shape(self._project, target) | {"grapheme_list": [grapheme_shape(self._project, target, g) for g in target.graphemes]}

    @mutation
    def add_script(self, name: str, direction: str = "left-to-right", descriptors: list[dict] | None = None) -> dict:
        """Add a Script.

        :param name: Its name, which no other Script may have.
        :param direction: Which way its text runs: "left-to-right", "right-to-left" or "top-to-bottom".
        :param descriptors: Its Descriptors, in order, each like {"name": "Era", "value": "Iron Age"}.
        """
        writing_direction = parse_enum("writing direction", WritingDirection, direction)
        name = self._new_script_name(name)
        pairs = descriptor_pairs(descriptors or [])
        with model_errors():
            # Checked first, so bad Descriptors don't leave a Script behind.
            Descriptors(pairs)
            script = self._project.scripts.add(name, writing_direction)
            script.descriptors.replace(pairs)
        return script_shape(self._project, script)

    @mutation
    def set_script(self, name: Ref, rename: str | None = None, direction: str | None = None, descriptors: list[dict] | None = None) -> dict:
        """Edit a Script's settings. Leave out what shouldn't change.

        :param name: The Script's name or ID.
        :param rename: A new name, which no other Script may have.
        :param direction: Which way its text runs: "left-to-right", "right-to-left" or "top-to-bottom".
        :param descriptors: Its Descriptors, which replace the ones it has, in this order, each like {"name": "Era", "value": "Iron Age"}.
            [] takes them all off.
        """
        script = self._script(name)
        writing_direction = parse_enum("writing direction", WritingDirection, direction) if direction is not None else None
        new_name = self._new_script_name(rename, script) if rename is not None else None
        pairs = descriptor_pairs(descriptors) if descriptors is not None else None
        with model_errors():
            # Everything is checked before anything changes, so a bad argument leaves the Script as it was.
            if pairs is not None:
                Descriptors(pairs)
                script.descriptors.replace(pairs)
            if new_name is not None:
                self._project.scripts.rename(script, new_name)
        if writing_direction is not None:
            script.direction = writing_direction
        return script_shape(self._project, script)

    @operation()
    def graphemes(self, script: Ref) -> list[dict]:
        """A Script's Graphemes, in order.

        :param script: The Script's name or ID.
        """
        target = self._script(script)
        return [grapheme_shape(self._project, target, grapheme) for grapheme in target.graphemes]

    @mutation
    def add_grapheme(self, script: Ref, name: str, code_point: str | None = None, source: Ref | None = None,
                     source_script: Ref | None = None) -> dict:
        """Add a Grapheme to the end of a Script.

        :param script: The Script's name or ID.
        :param name: Its name, like "ka".
        :param code_point: Its code point, like "U+0061", or the character itself. By default, the next free one in the Private Use Area.
        :param source: Its Source Grapheme, which it evolved from, by name, ID or code point, like "road".
        :param source_script: The Script the source is in, by name or ID. By default, the same Script.
        """
        target = self._script(script)
        found = self._source(target, source, source_script) if source is not None else None
        with model_errors():
            grapheme = target.add_grapheme(code_point, name.strip())
            if found is not None:
                self._project.scripts.set_source(grapheme, found)
        return grapheme_shape(self._project, target, grapheme)

    @mutation
    def set_source(self, script: Ref, grapheme: Ref, source: Ref | None, source_script: Ref | None = None) -> dict:
        """Say which Grapheme a Grapheme evolved from, its Source Grapheme, which can be in any Script. null takes it away.

        :param script: The Grapheme's Script, by name or ID.
        :param grapheme: The Grapheme's name, ID or code point.
        :param source: The Source Grapheme's name, ID or code point, or null for none.
        :param source_script: The Script the source is in, by name or ID. By default, the same Script.
        """
        target = self._script(script)
        found = self._grapheme(target, grapheme)
        found_source = self._source(target, source, source_script) if source is not None else None
        with model_errors():
            self._project.scripts.set_source(found, found_source)
        return grapheme_shape(self._project, target, found)

    @operation()
    def script_descent(self, script: Ref, grapheme: Ref) -> dict:
        """A Grapheme's Script descent: the chain of Source Graphemes it evolved from, its source first and back to the oldest,
        and the Graphemes that evolved from it, under `evolved_into`.

        :param script: The Script's name or ID.
        :param grapheme: The Grapheme's name, ID or code point.
        """
        target = self._script(script)
        found = self._grapheme(target, grapheme)
        scripts = self._project.scripts

        def shape(g: Grapheme) -> dict:
            home = scripts.script_of(g)
            return grapheme_shape(self._project, home, g) if home is not None else {"id": g.id, "name": g.name}
        return {"grapheme": shape(found), "chain": [shape(g) for g in scripts.source_chain(found)],
                "evolved_into": [shape(g) for g in scripts.evolved_into(found)]}

    @mutation
    def derive_glyph(self, script: Ref, grapheme: Ref, steps: list[str], source: Ref | None = None, source_script: Ref | None = None) -> dict:
        """Redraw a Grapheme's Glyph from its Source Grapheme's with named steps, run in order. It replaces any Glyph it had.

        The steps work on the source Glyph's pieces, its drawn shapes and pen strokes and then any Bézier contours, counted from 1:
        "drop_strokes 2" takes pieces out; "simplify 20" takes out drawn points within 20 em units of a straight line; "angular" turns
        every curve straight; "round 30" fits the drawing 30 Smoothness smoother; "rotate 90" turns it anticlockwise; "mirror" flips it
        left to right, and "mirror vertical" upside down; "scale 0.8" or "scale 1 0.8" resizes it. simplify and round need a Glyph drawn
        by hand.

        :param script: The Script's name or ID.
        :param grapheme: The Grapheme's name, ID or code point.
        :param steps: The steps, like ["simplify 20", "rotate 15"]. [] copies the source's Glyph as it is.
        :param source: Another Grapheme to derive it from, by name, ID or code point. By default, its Source Grapheme.
        :param source_script: The Script `source` is in. By default, the same Script.
        """
        target = self._script(script)
        found = self._grapheme(target, grapheme)
        if source is not None:
            found_source = self._source(target, source, source_script)
        else:
            found_source = self._project.scripts.source_of(found)
            if found_source is None:
                raise Invalid(f"{found.name} has no Source Grapheme to derive its Glyph from. Give it one with set_source, or pass source")
        with model_errors():
            derive_glyph(self._project.glyphs, found_source, found, parse_steps(steps))
        return grapheme_shape(self._project, target, found)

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
