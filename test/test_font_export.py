# test/test_font_export.py

import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from typing import Any

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from font_export import SPACE_WIDTH, glyph_name, postscript_name
from glyphs import Contour, Outline, Point, SegmentKind
from guide_lines import GuideLines
from wordweaver_project import Project
from writing import ComponentPlacement, FontVersion, WritingDirection, check_font_name
from wwformat import ChunkType, CorruptFileError, FileContents, pb

def box(left: int, bottom: int, right: int, top: int) -> Contour:
    return Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom)))

def shape(*contours: Contour) -> Outline:
    return Outline(tuple(contours))

# A circle-ish shape made of four cubic curves, from 100 to 500 across and 0 to 400 up.
ROUND = Outline((Contour.from_segments([
    ((300, 0), SegmentKind.CUBIC, [(410, 0), (500, 90)]),
    ((500, 200), SegmentKind.CUBIC, [(500, 310), (410, 400)]),
    ((300, 400), SegmentKind.CUBIC, [(190, 400), (100, 310)]),
    ((100, 200), SegmentKind.CUBIC, [(100, 90), (190, 0)]),
]),))

def read(data: bytes) -> TTFont:
    # Saving and loading again makes fontTools check every table.
    font = TTFont(BytesIO(data))
    out = BytesIO()
    font.save(out)
    return TTFont(BytesIO(out.getvalue()))

def area(font: TTFont, name: str) -> float:
    # AreaPen gives a negative area for clockwise contours, which is what a TrueType outside runs.
    pen = AreaPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(pen)
    return pen.value

def bounds(font: TTFont, name: str):
    pen = BoundsPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(pen)
    return pen.bounds

def cmap(font: TTFont) -> dict[int, str]:
    best = font.getBestCmap()
    assert best is not None
    return best

def table(font: TTFont, tag: str) -> Any:
    # fontTools fills in each table's fields when it reads it, so they aren't typed.
    return font[tag]

def code(grapheme) -> int:
    assert grapheme.code_point is not None
    return grapheme.code_point

def names(font: TTFont) -> dict[int, str]:
    return {record.nameID: record.toUnicode() for record in font["name"].names if record.platformID == 3}

class FontExportTestCase(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Elvish")
        self.glyphs = self.project.glyphs

    def export(self, script=None) -> TTFont:
        self.exported = self.project.export_font(script if script is not None else self.script)
        return read(self.exported.data)

    def drawn(self, name: str, outline: Outline, code_point=None):
        grapheme = self.script.add_grapheme(code_point, name)
        self.glyphs.set_outline(grapheme, outline)
        return grapheme

class TestCharacterMap(FontExportTestCase):
    def test_every_drawn_grapheme_is_a_glyph_on_its_code_point(self):
        stem = self.drawn("stem", shape(box(100, 0, 300, 700)))
        ring = self.drawn("hoop", shape(box(0, 0, 600, 600), box(100, 100, 500, 500)))
        latin = self.drawn("a", shape(box(50, 0, 450, 500)), "a")
        font = self.export()
        self.assertEqual(font.getGlyphOrder(), [".notdef", "space", "stem", "hoop", "a"])
        self.assertEqual(table(font, "maxp").numGlyphs, 5)
        mapping = cmap(font)
        self.assertEqual(mapping[code(stem)], "stem")
        self.assertEqual(mapping[code(ring)], "hoop")
        self.assertEqual(mapping[ord("a")], "a")
        self.assertEqual(mapping[0x20], "space")
        self.assertEqual(mapping[0xA0], "space")
        self.assertEqual(len(mapping), 5)
        # Automatic code points are in the Private Use Area.
        self.assertEqual((code(stem), code(ring)), (0xE000, 0xE001))
        self.assertEqual(self.exported.glyph_names, {stem.id: "stem", ring.id: "hoop", latin.id: "a"})
        # The post table keeps the glyph names.
        self.assertEqual(table(font, "post").formatType, 2)

    def test_graphemes_without_a_glyph_are_left_out(self):
        self.drawn("stem", shape(box(100, 0, 300, 700)))
        plain = self.script.add_grapheme("b")
        undrawn = self.script.add_grapheme(name="later")
        font = self.export()
        self.assertEqual(font.getGlyphOrder(), [".notdef", "space", "stem"])
        self.assertNotIn(ord("b"), cmap(font))
        self.assertNotIn(undrawn.code_point, cmap(font))
        self.assertEqual(self.exported.left_out, [plain, undrawn])

    def test_a_drawn_space_is_used_instead_of_the_default(self):
        self.drawn("wide space", Outline(), 0x20)
        self.glyphs.set_advance_width(self.script.graphemes[0], 400)
        font = self.export()
        self.assertEqual(font.getGlyphOrder(), [".notdef", "wide_space"])
        self.assertEqual(cmap(font), {0x20: "wide_space"})
        self.assertEqual(table(font, "hmtx")["wide_space"], (400, 0))

    def test_supplementary_private_use_code_points(self):
        self.drawn("far", shape(box(0, 0, 100, 100)), "U+F0000")
        font = self.export()
        self.assertEqual(cmap(font)[0xF0000], "far")
        self.assertIsNotNone(table(font, "cmap").getcmap(3, 10))

    def test_exporting_twice_keeps_the_code_points(self):
        stem = self.drawn("stem", shape(box(100, 0, 300, 700)))
        ring = self.drawn("hoop", shape(box(0, 0, 600, 600)))
        first = cmap(self.export())
        # A Grapheme removed in between doesn't move the others, and a new one doesn't take its code point.
        self.script.remove_grapheme(stem)
        new = self.drawn("new", shape(box(0, 0, 10, 10)))
        second = cmap(self.export())
        self.assertEqual(second[code(ring)], first[code(ring)])
        self.assertNotEqual(new.code_point, stem.code_point)
        # And after saving and loading too.
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "test.wwproj"
            self.project.save(file)
            loaded = Project.load(file)
        script = loaded.scripts.find("Elvish")
        self.assertIsNotNone(script)
        assert script is not None
        self.assertEqual(cmap(read(loaded.export_font(script).data)), second)

    def test_two_scripts_never_share_a_code_point(self):
        self.drawn("stem", shape(box(100, 0, 300, 700)))
        other = self.project.scripts.add("Dwarvish")
        rune = other.add_grapheme(name="rune")
        self.glyphs.set_outline(rune, shape(box(0, 0, 100, 100)))
        self.assertTrue(set(cmap(self.export())).isdisjoint(set(cmap(self.export(other))) - {0x20, 0xA0}))

    def test_only_scripts_in_the_project(self):
        other = Project("Other").scripts.add("Elvish")
        with self.assertRaises(ValueError):
            self.project.export_font(other)

    def test_an_empty_script_still_makes_a_font(self):
        font = self.export()
        self.assertEqual(font.getGlyphOrder(), [".notdef", "space"])
        self.assertEqual(cmap(font), {0x20: "space", 0xA0: "space"})
        self.assertEqual(table(font, "hmtx")["space"], (SPACE_WIDTH, 0))
        # .notdef is a box with a hole in it.
        self.assertEqual(table(font, "glyf")[".notdef"].numberOfContours, 2)

class TestGlyphNames(FontExportTestCase):
    def test_names_are_plain(self):
        self.assertEqual(glyph_name(self.script.add_grapheme("a")), "latin_small_letter_a")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E100", "Tëst – hoop!")), "Test_hoop")
        # Names with nothing left, or that start with a digit, are named after their code point.
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E000", "ᚠ")), "uniE000")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E001", "2nd")), "uniE001")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+F0000", "木")), "uF0000")

    def test_names_apps_would_read_as_another_character_get_their_code_point(self):
        # Apps that copy text out of a PDF read a glyph called "sun" as ☼ and "one" as 1, so a Logogram named after
        # its Gloss gets its code point in front. A Grapheme whose name is read as itself keeps it.
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E000", "sun")), "uniE000.sun")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E001", "one")), "uniE001.one")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E002", "a")), "uniE002.a")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E003", "big one")), "uniE003.big_one")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E004", "uni0041")), "uniE004.uni0041")
        self.assertEqual(glyph_name(self.script.add_grapheme("a", "a")), "a")
        self.assertEqual(glyph_name(self.script.add_grapheme("U+E005", "water")), "water")

    def test_names_are_different(self):
        self.drawn("big dog", shape(box(0, 0, 10, 10)))
        self.drawn("big-dog", shape(box(0, 0, 10, 10)))
        self.drawn("notdef", shape(box(0, 0, 10, 10)))
        self.drawn("x" * 80, shape(box(0, 0, 10, 10)))
        self.drawn("x" * 81, shape(box(0, 0, 10, 10)))
        order = self.export().getGlyphOrder()
        self.assertEqual(order[:5], [".notdef", "space", "big_dog", "big_dog.2", "notdef"])
        self.assertEqual(order[5], "x" * 63)
        self.assertEqual(order[6], "x" * 61 + ".2")
        self.assertEqual(len(set(order)), len(order))

class TestMetrics(FontExportTestCase):
    def test_advance_widths_and_side_bearings(self):
        stem = self.drawn("stem", shape(box(100, 0, 300, 700)))
        self.glyphs.set_advance_width(stem, 450)
        self.drawn("round", ROUND)
        font = self.export()
        self.assertEqual(table(font, "hmtx")["stem"], (450, 100))
        self.assertEqual(table(font, "hmtx")["round"][0], 1000)
        # The left side bearing is where the exported glyph starts, which is the curve itself, not its handles.
        glyph = table(font, "glyf")["round"]
        self.assertEqual(table(font, "hmtx")["round"][1], glyph.xMin)
        ink = ROUND.ink_bounds()
        assert ink is not None
        for exported, drawn in zip((glyph.xMin, glyph.yMin, glyph.xMax, glyph.yMax), ink):
            self.assertLessEqual(abs(exported - drawn), 1)

    def test_cubic_curves_become_quadratic(self):
        self.drawn("round", ROUND)
        font = self.export()
        glyph = table(font, "glyf")["round"]
        # TrueType has no cubic points, so there are off-curve (quadratic) points instead, and the area stays close.
        self.assertTrue(any(not flag & 1 for flag in glyph.flags))
        cubic_area = abs(area(font, "round"))
        self.assertAlmostEqual(cubic_area, 125_600, delta=1500)

    def test_guide_lines_are_the_vertical_metrics(self):
        self.script.guide_lines = GuideLines(x_height=450, cap_height=680, ascender=760, descender=-240)
        self.drawn("tall", shape(box(0, -300, 100, 900)))
        font = self.export()
        os2, hhea, head = table(font, "OS/2"), table(font, "hhea"), table(font, "head")
        self.assertEqual(head.unitsPerEm, 1000)
        self.assertEqual((os2.sxHeight, os2.sCapHeight), (450, 680))
        self.assertEqual((os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap), (760, -240, 0))
        self.assertEqual((hhea.ascent, hhea.descent, hhea.lineGap), (760, -240, 0))
        # Windows cuts glyphs off past these, so they reach the tallest and lowest glyphs.
        self.assertEqual((os2.usWinAscent, os2.usWinDescent), (900, 300))
        self.assertTrue(os2.fsSelection & (1 << 7))
        self.assertGreaterEqual(os2.version, 4)
        self.assertEqual(os2.usFirstCharIndex, 0x20)
        self.assertEqual(os2.usLastCharIndex, 0xE000)
        # Private Use Area is in the Unicode ranges.
        self.assertIn(60, os2.getUnicodeRanges())

    def test_top_to_bottom_scripts_get_vertical_metrics(self):
        self.drawn("stem", shape(box(100, 0, 300, 700)))
        self.assertNotIn("vmtx", self.export())
        self.script.direction = WritingDirection.TOP_TO_BOTTOM
        font = self.export()
        self.assertEqual(table(font, "vmtx")["stem"], (1000, 100))
        self.assertIn("vhea", font)

class TestNames(FontExportTestCase):
    def test_named_after_the_script_by_default(self):
        font = self.export()
        self.assertEqual(names(font)[1], "Elvish")
        self.assertEqual(names(font)[2], "Regular")
        self.assertEqual(names(font)[4], "Elvish Regular")
        self.assertEqual(names(font)[5], "Version 1.000")
        self.assertEqual(names(font)[6], "Elvish-Regular")
        self.assertAlmostEqual(table(font, "head").fontRevision, 1.0, places=3)
        self.assertEqual(self.exported.file_name, "Elvish-Regular.ttf")
        self.assertEqual((self.exported.family, self.exported.version), ("Elvish", "1.000"))

    def test_the_name_and_version_set_on_the_script(self):
        self.script.export_font_name = "  Tengwar   Sans "
        self.script.export_font_version = FontVersion.parse("2.05")
        font = self.export()
        self.assertEqual(names(font)[1], "Tengwar Sans")
        self.assertEqual(names(font)[3], "2.050;TengwarSans-Regular")
        self.assertEqual(names(font)[5], "Version 2.050")
        self.assertEqual(names(font)[6], "TengwarSans-Regular")
        self.assertAlmostEqual(table(font, "head").fontRevision, 2.05, places=3)
        # Renaming the Script doesn't change a name that was set.
        self.project.scripts.rename(self.script, "Quenya")
        self.assertEqual(names(self.export())[1], "Tengwar Sans")

    def test_names_in_other_scripts(self):
        script = self.project.scripts.add("Ελληνικά")
        font = self.export(script)
        self.assertEqual(names(font)[1], "Ελληνικά")
        self.assertEqual(names(font)[6], f"WordweaverScript{script.id}-Regular")
        self.assertEqual(postscript_name("Élfric's Hand", script), "ElfricsHand-Regular")

class TestOverlaps(FontExportTestCase):
    """A Glyph fills with the even-odd rule and a font with the nonzero one, so overlaps are removed on export."""

    def test_holes_and_overlaps_fill_like_in_the_app(self):
        # A ring drawn with both contours running the same way is still a ring.
        self.drawn("hoop", shape(box(0, 0, 600, 600), box(100, 100, 500, 500)))
        # Two boxes that cross leave a hole where they overlap, like the app shows them.
        self.drawn("cross", shape(box(0, 0, 200, 200), box(100, 100, 300, 300)))
        font = self.export()
        self.assertAlmostEqual(area(font, "hoop"), -(600 * 600 - 400 * 400))
        self.assertAlmostEqual(area(font, "cross"), -(2 * 200 * 200 - 2 * 100 * 100))
        # The hole is its own counterclockwise contour, and nothing overlaps any more.
        self.assertEqual(table(font, "glyf")["hoop"].numberOfContours, 2)

    def test_contours_are_clockwise_outside(self):
        counterclockwise = Contour((Point(0, 0), Point(100, 0), Point(100, 100), Point(0, 100)))
        self.drawn("ccw", shape(counterclockwise))
        self.assertAlmostEqual(area(self.export(), "ccw"), -10_000)

class TestComposedGlyphs(FontExportTestCase):
    def setUp(self):
        super().setUp()
        self.stem = self.drawn("stem", shape(box(400, 0, 600, 800)))
        self.bar = self.drawn("beam", shape(box(0, 300, 1000, 500)))
        self.cross = self.script.add_grapheme(name="cross")
        self.script.add_component(self.cross, self.stem, placement=ComponentPlacement.OVER)
        self.script.add_component(self.cross, self.bar, placement=ComponentPlacement.OVER)

    def test_composed_graphemes_are_their_own_glyphs(self):
        font = self.export()
        self.assertEqual(font.getGlyphOrder(), [".notdef", "space", "stem", "beam", "cross"])
        self.assertEqual(cmap(font)[code(self.cross)], "cross")
        # A plain glyph, not a composite pointing at the others.
        self.assertFalse(table(font, "glyf")["cross"].isComposite())
        self.assertEqual(bounds(font, "cross"), (0, 0, 1000, 800))

    def test_overlapping_components_are_filled_where_they_cross(self):
        # In the app the crossing would be a hole, but in the font the Components are joined.
        font = self.export()
        self.assertAlmostEqual(area(font, "cross"), -(200 * 800 + 1000 * 200 - 200 * 200))
        self.assertEqual(table(font, "glyf")["cross"].numberOfContours, 1)

    def test_holes_inside_a_component_are_kept(self):
        ring = self.drawn("hoop", shape(box(0, 0, 600, 600), box(100, 100, 500, 500)))
        dotted = self.script.add_grapheme(name="dotted hoop")
        self.script.add_component(dotted, ring, placement=ComponentPlacement.OVER)
        self.script.add_component(dotted, self.drawn("dot", shape(box(250, 250, 350, 350))), placement=ComponentPlacement.OVER)
        self.assertAlmostEqual(area(self.export(), "dotted_hoop"), -(600 * 600 - 400 * 400 + 100 * 100))

    def test_composed_glyphs_follow_their_components(self):
        self.glyphs.set_outline(self.stem, shape(box(450, 0, 550, 700)))
        self.assertEqual(bounds(self.export(), "cross"), (0, 0, 1000, 700))

    def test_nested_and_placed_components(self):
        # 林 is two 木 side by side, and 森 is one 木 above a 林, so 森 is three of them.
        tree = self.drawn("tree", shape(box(0, -200, 1000, 800)))
        grove = self.script.add_grapheme(name="grove")
        self.script.add_component(grove, tree, placement=ComponentPlacement.LEFT)
        self.script.add_component(grove, tree, placement=ComponentPlacement.RIGHT)
        forest = self.script.add_grapheme(name="forest")
        self.script.add_component(forest, tree, placement=ComponentPlacement.ABOVE)
        self.script.add_component(forest, grove, placement=ComponentPlacement.BELOW)
        font = self.export()
        # Each part fills its cell, so they all touch and join into one full em box.
        self.assertEqual(bounds(font, "grove"), (0, -200, 1000, 800))
        self.assertEqual(bounds(font, "forest"), (0, -200, 1000, 800))
        self.assertAlmostEqual(area(font, "forest"), -1000 * 1000)
        composed = self.glyphs.outline(forest)
        self.assertIsNotNone(composed)
        self.assertEqual(bounds(font, "forest"), composed.ink_bounds())

    def test_a_hand_drawn_override_is_exported_as_drawn(self):
        self.glyphs.set_outline(self.cross, shape(box(0, 0, 100, 100)))
        self.assertEqual(bounds(self.export(), "cross"), (0, 0, 100, 100))

    def test_a_composed_grapheme_waits_for_its_components(self):
        self.script.add_component(self.cross, self.script.add_grapheme(name="undrawn"), placement=ComponentPlacement.OVER)
        font = self.export()
        self.assertNotIn("cross", font.getGlyphOrder())
        self.assertIn(self.cross, self.exported.left_out)

class TestInstructions(FontExportTestCase):
    def test_instructions(self):
        self.drawn("stem", shape(box(100, 0, 300, 700)))
        self.drawn("hoop", shape(box(0, 0, 600, 600)))
        self.export()
        text = self.exported.instructions
        self.assertTrue(text.startswith("Elvish 1.000\n"))
        for line in ("Windows: right-click Elvish-Regular.ttf", "macOS:", "Linux: copy Elvish-Regular.ttf into ~/.local/share/fonts",
                     "U+E000 to U+E001", "keeps its code point"):
            self.assertIn(line, text)
        self.assertNotIn("right to left", text)

    def test_right_to_left_and_top_to_bottom(self):
        self.script.direction = WritingDirection.RIGHT_TO_LEFT
        self.drawn("stem", shape(box(100, 0, 300, 700)))
        font = self.export()
        self.assertIn("right to left", self.exported.instructions)
        # The glyphs are the same either way. Apps lay them out right to left.
        self.assertEqual(table(font, "hmtx")["stem"], (1000, 100))
        self.script.direction = WritingDirection.TOP_TO_BOTTOM
        self.export()
        self.assertIn("vertical", self.exported.instructions)

    def test_writing_the_files(self):
        self.drawn("stem", shape(box(100, 0, 300, 700)))
        self.export()
        with tempfile.TemporaryDirectory() as folder:
            font_path, instructions_path = self.exported.write(Path(folder) / "My Font.ttf")
            self.assertEqual(font_path.read_bytes(), self.exported.data)
            self.assertEqual(instructions_path.name, "My Font - How to install.txt")
            text = instructions_path.read_text(encoding="utf-8")
            # The instructions name the file it was saved as.
            self.assertIn("right-click My Font.ttf", text)
            self.assertNotIn("Elvish-Regular.ttf", text)
            self.assertEqual(cmap(read(font_path.read_bytes()))[0xE000], "stem")

class TestFontSettings(unittest.TestCase):
    """The exported font's name and version are kept on the Script and saved with the Project."""

    def test_versions(self):
        self.assertEqual(str(FontVersion()), "1.000")
        self.assertEqual(FontVersion.parse("1"), FontVersion(1, 0))
        self.assertEqual(FontVersion.parse("1.2"), FontVersion(1, 200))
        self.assertEqual(FontVersion.parse(" 1.002 "), FontVersion(1, 2))
        self.assertEqual(FontVersion.parse("Version 3.25"), FontVersion(3, 250))
        self.assertEqual(FontVersion.parse("v0.1"), FontVersion(0, 100))
        self.assertLess(FontVersion(1, 2), FontVersion(1, 10))
        for bad in ("", "one", "1.0001", "-1", "1.2.3", "40000"):
            with self.assertRaises(ValueError, msg=bad):
                FontVersion.parse(bad)
        with self.assertRaises(ValueError):
            FontVersion(1, 1000)

    def test_names(self):
        self.assertEqual(check_font_name("  My   Font "), "My Font")
        self.assertEqual(check_font_name(""), "")
        with self.assertRaises(ValueError):
            check_font_name("x" * 64)
        with self.assertRaises(ValueError):
            check_font_name("a​b")
        script = Project("Test").scripts.add("Elvish")
        self.assertEqual(script.export_font_family, "Elvish")
        script.export_font_name = "Tengwar"
        self.assertEqual(script.export_font_family, "Tengwar")
        with self.assertRaises(TypeError):
            script.export_font_version = "1.0"  # pyright: ignore[reportAttributeAccessIssue]

    def test_round_trip(self):
        project = Project("Test Project")
        script = project.scripts.add("Elvish")
        plain = project.scripts.add("Plain")
        script.export_font_name = "Tengwar"
        script.export_font_version = FontVersion(2, 3)
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "test.wwproj"
            project.save(file)
            loaded = Project.load(file)
            self.assertFalse(loaded.is_dirty)
            elvish = loaded.scripts.find("Elvish")
            self.assertEqual((elvish.export_font_name, elvish.export_font_version), ("Tengwar", FontVersion(2, 3)))
            self.assertEqual((loaded.scripts.find("Plain").export_font_name, loaded.scripts.find("Plain").export_font_version), ("", FontVersion()))
            # A Script that never set them saves no font fields, so it's the same bytes as before.
            record = next(r for r in FileContents.read(file).records(ChunkType.SCRIPTS) if r.id == plain.id)
            self.assertEqual(record.ByteSize(), pb.Script(id=record.id, name=record.name).ByteSize())
            # Changing the version is a change to save, and a patch save keeps it.
            elvish.export_font_version = FontVersion(2, 4)
            self.assertTrue(loaded.is_dirty)
            loaded.save()
            self.assertEqual(Project.load(file).scripts.find("Elvish").export_font_version, FontVersion(2, 4))

    def test_a_bad_version_in_the_file(self):
        project = Project("Test Project")
        script = project.scripts.add("Elvish")
        script.export_font_version = FontVersion(2, 3)
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "test.wwproj"
            project.save(file)
            contents = FileContents.read(file)
            contents._records[ChunkType.SCRIPTS][script.id].export_font_version_minor = 5000  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf message.
            contents.write(file)
            with self.assertRaises(CorruptFileError):
                Project.load(file)

if __name__ == "__main__":
    unittest.main()
