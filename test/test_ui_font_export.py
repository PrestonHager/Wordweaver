# test/test_ui_font_export.py

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QPointF, QSize
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QImage, QPainter, QRawFont
from PyQt6.QtWidgets import QApplication, QDialogButtonBox

from font_export_dialog import ExportFontDialog
from glyphs import Contour, Outline, Point
from main import App
from theme import theme
from wordweaver_project import Project
from writing import FontVersion

app = QApplication.instance() or QApplication([])

def box(left: int, bottom: int, right: int, top: int) -> Outline:
    return Outline((Contour((Point(left, bottom), Point(left, top), Point(right, top), Point(right, bottom))),))

def ink_pixels(image: QImage) -> int:
    return sum(1 for y in range(image.height()) for x in range(image.width()) if image.pixelColor(x, y).lightness() < 128)

class TestExportedFontInQt(unittest.TestCase):
    """The exported font can be loaded and drawn by Qt, like any app would."""

    def test_qt_loads_and_draws_it(self):
        project = Project("Test Project")
        script = project.scripts.add("Qtish")
        script.export_font_name = "Wordweaver Qt Test"
        tall = script.add_grapheme(name="tall")
        project.glyphs.set_outline(tall, box(100, 0, 500, 700))
        project.glyphs.set_advance_width(tall, 600)
        empty = script.add_grapheme(name="empty")
        assert tall.code_point is not None and empty.code_point is not None
        exported = project.export_font(script)

        font_id = QFontDatabase.addApplicationFontFromData(exported.data)
        self.assertNotEqual(font_id, -1)
        try:
            self.assertIn("Wordweaver Qt Test", QFontDatabase.applicationFontFamilies(font_id))
            raw = QRawFont(exported.data, 100)
            self.assertTrue(raw.isValid())
            self.assertEqual(raw.familyName(), "Wordweaver Qt Test")
            self.assertTrue(raw.supportsCharacter(tall.code_point))
            self.assertFalse(raw.supportsCharacter(empty.code_point))
            # 100 pixels to the em, so the advance is 60 pixels.
            indexes = raw.glyphIndexesForString(chr(tall.code_point))
            self.assertAlmostEqual(raw.advancesForGlyphIndexes(indexes)[0].x(), 60, delta=0.5)

            font = QFont("Wordweaver Qt Test")
            font.setPixelSize(100)
            self.assertTrue(QFontMetrics(font).inFontUcs4(tall.code_point))
            image = QImage(QSize(120, 120), QImage.Format.Format_RGB32)
            image.fill(QColor("white"))
            painter = QPainter(image)
            painter.setFont(font)
            painter.setPen(QColor("black"))
            painter.drawText(QPointF(0, 100), chr(tall.code_point))
            painter.end()
            # The box is 40 by 70 pixels, so about 2800 are inked.
            self.assertAlmostEqual(ink_pixels(image), 40 * 70, delta=300)
        finally:
            QFontDatabase.removeApplicationFont(font_id)

class TestExportFontButton(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Elvish")
        self.stem = self.script.add_grapheme(name="stem")
        self.window = App(self.project)
        self.page = self.window.scripts_page
        self.card = self.page.script_card
        self.window.nav_buttons["scripts"].click()
        self.folder = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.folder.cleanup()
        self.window.project = None
        self.window.deleteLater()

    def draw_stem(self):
        self.project.glyphs.set_outline(self.stem, box(100, 0, 300, 700))
        self.card.refresh()

    def dialog(self) -> ExportFontDialog:
        dialog = ExportFontDialog(self.project, self.script, self.card, QSize(1600, 1000))
        self.addCleanup(dialog.deleteLater)
        return dialog

    def click_export(self, dialog: ExportFontDialog, file: str | None):
        with mock.patch.object(dialog, "choose_file", return_value=file) as choose:
            button = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
            self.assertIsNotNone(button)
            button.click()
        return choose

    def test_the_button_needs_a_glyph(self):
        self.assertFalse(self.card.export_button.isEnabled())
        self.assertIn("Draw a Glyph first", self.card.export_button.toolTip())
        self.draw_stem()
        self.assertTrue(self.card.export_button.isEnabled())
        self.assertEqual(self.card.export_button.text(), "Export Font")

    def test_exporting_with_a_name_and_version(self):
        self.draw_stem()
        self.script.add_grapheme("b")
        dialog = self.dialog()
        self.assertEqual(dialog.name_input.text(), "")
        self.assertEqual(dialog.name_input.placeholderText(), "Elvish")
        self.assertEqual(dialog.version_input.text(), "1.000")
        self.assertIn("1 Glyph will go in the font", dialog.summary.text())
        self.assertFalse(dialog.left_out_note.isHidden())
        self.assertIn("latin small letter b", dialog.left_out_note.text())

        dialog.name_input.setText("Tengwar")
        dialog.version_input.setText("1.2")
        file = str(Path(self.folder.name) / "Tengwar.ttf")
        choose = self.click_export(dialog, file)
        choose.assert_called_once_with("Tengwar-Regular.ttf")
        # The name and version stay on the Script for next time.
        self.assertEqual(self.script.export_font_name, "Tengwar")
        self.assertEqual(self.script.export_font_version, FontVersion(1, 200))
        self.assertTrue(Path(file).exists())
        instructions = Path(self.folder.name) / "Tengwar - How to install.txt"
        self.assertIn("right-click Tengwar.ttf", instructions.read_text(encoding="utf-8"))
        # The dialog now says where it went and how to install it, and its button closes it.
        self.assertTrue(dialog.form.isHidden())
        self.assertIn("Tengwar 1.200", dialog.saved_note.text())
        self.assertIn("Linux:", dialog.instructions.text())
        self.assertEqual(dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).text(), "Close")
        self.assertTrue(dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel).isHidden())
        dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).click()
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)

    def test_a_bad_version_is_refused(self):
        self.draw_stem()
        dialog = self.dialog()
        dialog.version_input.setText("one")
        choose = self.click_export(dialog, str(Path(self.folder.name) / "x.ttf"))
        choose.assert_not_called()
        self.assertFalse(dialog.error.isHidden())
        self.assertIn("isn't a font version", dialog.error.text())
        self.assertEqual(self.script.export_font_version, FontVersion())

    def test_cancelling_the_file_changes_nothing(self):
        self.draw_stem()
        dialog = self.dialog()
        dialog.name_input.setText("Tengwar")
        self.click_export(dialog, None)
        self.assertEqual(self.script.export_font_name, "")
        self.assertIsNone(dialog.exported)
        self.assertFalse(dialog.form.isHidden())

    def test_a_file_that_cant_be_written(self):
        self.draw_stem()
        dialog = self.dialog()
        dialog.version_input.setText("2")
        self.click_export(dialog, str(Path(self.folder.name) / "missing" / "x.ttf"))
        self.assertIn("Couldn't save the font", dialog.error.text())
        self.assertEqual(self.script.export_font_version, FontVersion())

    def test_the_button_opens_the_dialog_and_marks_the_project_changed(self):
        self.draw_stem()
        file = str(Path(self.folder.name) / "Elvish.ttf")
        changed = mock.Mock()
        self.page.changed.connect(changed)

        def run(dialog: ExportFontDialog) -> int:
            dialog.version_input.setText("1.001")
            with mock.patch.object(dialog, "choose_file", return_value=file):
                dialog.export()
            dialog.export()
            return dialog.result()
        with mock.patch.object(ExportFontDialog, "exec", new=run):
            self.card.export_button.click()
        self.assertTrue(Path(file).exists())
        self.assertEqual(self.script.export_font_version, FontVersion(1, 1))
        changed.assert_called()

    def test_dark_mode(self):
        theme.mode = "dark"
        theme.apply(app)
        try:
            self.draw_stem()
            dialog = self.dialog()
            dialog.show()
            app.processEvents()
            self.assertGreaterEqual(dialog.width(), 420)
            self.assertNotEqual(dialog.palette().color(dialog.backgroundRole()).lightness(), 255)
        finally:
            theme.mode = "light"
            theme.apply(app)

if __name__ == "__main__":
    unittest.main()
