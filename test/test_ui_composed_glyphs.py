# test/test_ui_composed_glyphs.py

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QApplication, QDialog

from composed_glyph_editor import ComposedGlyphEditor
from glyph_editor import GlyphEditor
from glyphs import Contour, Outline, Point
from main import App
from scripts_page import COMPOSED_TIP
from theme import theme
from wordweaver_project import Project
from writing import FULL_SCALE, ComponentPlacement

app = QApplication.instance() or QApplication([])

def box(left: int, bottom: int, right: int, top: int) -> Outline:
    return Outline((Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom))),))

def mouse(kind, canvas, x: int, y: int) -> QMouseEvent:
    held = Qt.MouseButton.NoButton if kind is QMouseEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
    return QMouseEvent(kind, canvas.to_widget(x, y), canvas.to_widget(x, y), Qt.MouseButton.LeftButton, held, Qt.KeyboardModifier.NoModifier)

class TestComposedGlyphEditor(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Hanzi")
        self.tree, self.grove, self.big = self.script.add_graphemes([ord(c) for c in "木林大"])
        self.script.add_component(self.grove, self.tree, placement=ComponentPlacement.LEFT)
        self.script.add_component(self.grove, self.tree, placement=ComponentPlacement.RIGHT)
        self.glyphs = self.project.glyphs
        self.glyphs.set_outline(self.tree, box(0, -200, 1000, 800))

    def editor(self) -> ComposedGlyphEditor:
        editor = ComposedGlyphEditor(self.project, self.grove)
        editor.resize(800, 600)
        editor.show()
        app.processEvents()
        return editor

    def first_bounds(self, editor: ComposedGlyphEditor):
        part = editor.composition().parts[0]
        assert part.outline is not None
        return part.outline.ink_bounds()

    def test_opens_on_the_first_component(self):
        editor = self.editor()
        self.assertEqual(editor.picked_index(), 0)
        self.assertEqual(editor.list.count(), 2)
        # 木 is drawn, so it goes by its name.
        self.assertEqual(editor.list.item(0).text(), f"{self.tree.name}, left")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.assertTrue(editor.x_input.isEnabled())
        self.assertFalse(editor.reset_button.isEnabled())
        self.assertFalse(editor.follow_button.isEnabled())
        self.assertEqual(editor.canvas.drawing.outline(), self.glyphs.outline(self.grove))
        editor.close()

    def test_move_and_scale_then_save(self):
        editor = self.editor()
        editor.x_input.setValue(40)
        editor.height_scale.setValue(50)
        self.assertEqual(self.first_bounds(editor), (40, 50, 540, 550))
        self.assertTrue(editor.reset_button.isEnabled())
        # Nothing's in the Project until Save.
        self.assertEqual(self.grove.components[0].offset, (0, 0))
        editor.accept()
        self.assertEqual(self.grove.components[0].offset, (40, 0))
        self.assertEqual(self.grove.components[0].scale, (FULL_SCALE, FULL_SCALE // 2))
        self.assertEqual(self.glyphs.composition(self.grove).parts[0].outline.ink_bounds(), (40, 50, 540, 550))  # pyright: ignore[reportOptionalMemberAccess]

    def test_cancel_throws_changes_away(self):
        editor = self.editor()
        editor.y_input.setValue(-30)
        editor.width_input.setValue(1200)
        editor.reject()
        self.assertEqual(self.grove.components[0].offset, (0, 0))
        self.assertIsNone(self.grove._glyph)

    def test_drag_a_component(self):
        editor = self.editor()
        canvas = editor.canvas
        # Pick the right-hand one by clicking it, then drag it left and up.
        canvas.mousePressEvent(mouse(QMouseEvent.Type.MouseButtonPress, canvas, 750, 300))
        self.assertEqual(editor.picked_index(), 1)
        self.assertEqual(editor.list.currentRow(), 1)
        canvas.mouseMoveEvent(mouse(QMouseEvent.Type.MouseMove, canvas, 650, 400))
        canvas.mouseReleaseEvent(mouse(QMouseEvent.Type.MouseButtonRelease, canvas, 650, 400))
        dx, dy = editor.components[1].offset
        # The mouse lands on whole pixels, so it's close to 100 each way.
        self.assertAlmostEqual(dx, -100, delta=5)
        self.assertAlmostEqual(dy, 100, delta=5)
        self.assertEqual((editor.x_input.value(), editor.y_input.value()), (dx, dy))
        # Reset puts it back.
        editor.reset()
        self.assertFalse(editor.components[1].is_adjusted)
        # Clicking empty space picks nothing.
        canvas.mousePressEvent(mouse(QMouseEvent.Type.MouseButtonPress, canvas, 500, 1000))
        self.assertIsNone(editor.picked_index())
        self.assertFalse(editor.x_input.isEnabled())
        editor.close()

    def test_width(self):
        editor = self.editor()
        editor.width_input.setValue(1100)
        self.assertEqual(editor.canvas.advance_width, 1100)
        editor.accept()
        self.assertEqual(self.glyphs.get(self.grove).advance_width, 1100)  # pyright: ignore[reportOptionalMemberAccess]

    def test_missing_components(self):
        self.script.add_component(self.grove, self.big, placement=ComponentPlacement.BELOW)
        editor = self.editor()
        self.assertIn("大", editor.status.text())
        self.assertIn("not drawn yet", editor.list.item(2).text())  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.assertFalse(editor.width_input.isEnabled())
        # The missing one can still be picked by its spot, and moved.
        canvas = editor.canvas
        canvas.mousePressEvent(mouse(QMouseEvent.Type.MouseButtonPress, canvas, 500, 0))
        self.assertEqual(editor.picked_index(), 2)
        editor.close()

    def test_override_and_follow_components(self):
        drawn = box(100, 100, 200, 200)
        self.glyphs.set_outline(self.grove, drawn)
        editor = self.editor()
        self.assertTrue(editor.follow_button.isEnabled())
        self.assertFalse(editor.x_input.isEnabled())
        self.assertEqual(editor.canvas.override, drawn)
        self.assertIn("drawn by hand", editor.override_note.text())
        editor.follow_components()
        self.assertIsNone(editor.canvas.override)
        self.assertTrue(editor.x_input.isEnabled())
        # It's only cleared on Save.
        self.assertTrue(self.glyphs.has_override(self.grove))
        editor.accept()
        self.assertFalse(self.glyphs.has_override(self.grove))

    def test_draw_by_hand_saves_first(self):
        editor = self.editor()
        editor.x_input.setValue(10)
        editor.draw_by_hand()
        self.assertEqual(editor.result(), ComposedGlyphEditor.DRAW_BY_HAND)
        self.assertEqual(self.grove.components[0].offset, (10, 0))

class TestScriptsPageWithComposedGlyphs(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Hanzi")
        self.tree, self.grove = self.script.add_graphemes([ord(c) for c in "木林"])
        self.script.add_component(self.grove, self.tree, placement=ComponentPlacement.LEFT)
        self.script.add_component(self.grove, self.tree, placement=ComponentPlacement.RIGHT)
        self.glyphs = self.project.glyphs

    def tearDown(self):
        self.temp_dir.cleanup()

    def open(self, mode: str = "light") -> App:
        theme.mode = mode
        theme.apply(app)
        window = App(self.project)
        window.nav_buttons["scripts"].click()
        return window

    def close(self, window: App):
        window.project = None
        window.deleteLater()

    def test_composed_glyph_shows_once_its_components_are_drawn(self):
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                self.glyphs.remove(self.tree)
                window = self.open(mode)
                card = window.scripts_page.script_card
                # Before 木 is drawn, 林 shows from its code point, and the Components card says what's left to draw.
                self.assertEqual(card.table.item(1, 0).text(), "林")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                card.table.selectRow(1)
                components = window.scripts_page.components_card
                self.assertIn("Still to draw: 木", components.glyph_note.text())
                self.assertEqual(card.glyph_button.text(), "Compose Glyph")
                # Drawing 木 in the Glyph editor draws 林 too.
                card.table.selectRow(0)
                self.assertEqual(card.glyph_button.text(), "Draw Glyph")

                def draw(editor):
                    editor.drawing.contours = list(box(0, -200, 1000, 800).contours)
                    editor.accept()
                    return QDialog.DialogCode.Accepted

                with mock.patch.object(GlyphEditor, "exec", new=draw):
                    card.glyph_button.click()
                item = card.table.item(1, 0)
                assert item is not None
                self.assertEqual(item.text(), "")
                self.assertFalse(item.icon().isNull())
                self.assertEqual(item.toolTip(), COMPOSED_TIP)
                self.assertEqual(len(card.glyph_preview._glyphs), 2)
                self.assertEqual(card.glyph_preview._glyphs[1][0], self.glyphs.outline(self.grove))
                card.table.selectRow(1)
                self.assertIn("changes when they do", components.glyph_note.text())
                # Changing 木 again changes 林 in the preview.
                self.glyphs.set_outline(self.tree, box(0, 0, 500, 500))
                card.refresh()
                self.assertEqual(card.glyph_preview._glyphs[1][0], self.glyphs.outline(self.grove))
                self.assertEqual(len(self.glyphs.outline(self.grove).contours), 2)  # pyright: ignore[reportOptionalMemberAccess]
                self.close(window)

    def test_compose_glyph_opens_the_composed_editor(self):
        self.glyphs.set_outline(self.tree, box(0, -200, 1000, 800))
        window = self.open()
        card = window.scripts_page.script_card
        card.table.selectRow(1)
        opened = []

        def compose(editor):
            opened.append(editor)
            editor.x_input.setValue(25)
            editor.accept()
            return QDialog.DialogCode.Accepted

        with mock.patch.object(ComposedGlyphEditor, "exec", new=compose):
            card.glyph_button.click()
        self.assertIsInstance(opened[0], ComposedGlyphEditor)
        self.assertEqual(self.grove.components[0].offset, (25, 0))
        self.assertTrue(self.project.is_dirty)
        self.close(window)

    def test_draw_an_override_then_clear_it(self):
        self.glyphs.set_outline(self.tree, box(0, -200, 1000, 800))
        window = self.open()
        card = window.scripts_page.script_card
        card.table.selectRow(1)
        drawn = box(100, 100, 300, 300)
        opened = []

        def draw_by_hand(editor):
            editor.draw_by_hand()
            return editor.result()

        def draw(editor):
            opened.append(editor)
            # The Glyph editor starts from the composed Glyph.
            self.assertEqual(editor.drawing.outline(), self.glyphs.outline(self.grove))
            editor.drawing.contours = list(drawn.contours)
            editor.accept()
            return QDialog.DialogCode.Accepted

        with mock.patch.object(ComposedGlyphEditor, "exec", new=draw_by_hand), mock.patch.object(GlyphEditor, "exec", new=draw):
            card.glyph_button.click()
        self.assertEqual(len(opened), 1)
        self.assertTrue(self.glyphs.has_override(self.grove))
        self.assertEqual(self.glyphs.outline(self.grove), drawn)
        self.assertNotEqual(card.table.item(1, 0).toolTip(), COMPOSED_TIP)  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.assertIn("drawn by hand", window.scripts_page.components_card.glyph_note.text())

        # Saved and opened again, it's still an override, and clearing it brings composition back.
        file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project.save(file)
        self.close(window)
        self.project = Project.load(file)
        self.glyphs = self.project.glyphs
        window = self.open()
        card = window.scripts_page.script_card
        card.table.selectRow(1)
        grove = self.project.scripts.grapheme(self.grove.id)
        assert grove is not None
        self.assertTrue(self.glyphs.has_override(grove))

        def follow(editor):
            editor.follow_components()
            editor.accept()
            return QDialog.DialogCode.Accepted

        with mock.patch.object(ComposedGlyphEditor, "exec", new=follow):
            card.glyph_button.click()
        self.assertFalse(self.glyphs.has_override(grove))
        self.assertEqual(card.table.item(1, 0).toolTip(), COMPOSED_TIP)  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
        self.close(window)

if __name__ == "__main__":
    unittest.main()
