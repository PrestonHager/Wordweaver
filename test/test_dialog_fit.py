# test/test_dialog_fit.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import QScreen
from PyQt6.QtWidgets import QApplication, QBoxLayout

from entry_editor import EntryEditor
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestEntryEditorFitsScreen(unittest.TestCase):
    def setUp(self):
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["t", "a"])
        self.editors: list[EntryEditor] = []

    def tearDown(self):
        for editor in self.editors:
            editor.close()
            editor.deleteLater()

    def editor(self, available: QSize | None) -> EntryEditor:
        editor = EntryEditor(self.language, available=available)
        self.editors.append(editor)
        editor.show()
        app.processEvents()
        return editor

    def natural_size(self) -> QSize:
        # The size it wants with all the room in the world, which is how it looked before it had to fit.
        return self.editor(QSize(100000, 100000)).size()

    def assert_fits(self, editor: EntryEditor, available: QSize):
        self.assertLessEqual(editor.width(), available.width())
        self.assertLessEqual(editor.height(), available.height())
        # The OK and Cancel buttons sit outside the scrolling body, inside the dialog.
        self.assertTrue(editor.buttons.isVisible())
        self.assertNotEqual(editor.body.widget().findChild(type(editor.buttons)), editor.buttons)
        self.assertTrue(editor.rect().contains(editor.buttons.geometry()))
        self.assertLessEqual(editor.body.geometry().bottom(), editor.buttons.geometry().top())

    def test_roomy_screen_looks_the_same(self):
        editor = self.editor(QSize(100000, 100000))
        self.assertEqual(editor.columns.direction(), QBoxLayout.Direction.TopToBottom)
        self.assertFalse(editor.body.is_capped())
        self.assertFalse(editor.body.verticalScrollBar().isVisible())
        self.assertEqual(editor.size(), editor.sizeHint())

    def test_short_wide_screen_uses_two_columns(self):
        natural = self.natural_size()
        available = QSize(100000, natural.height() - 1)
        editor = self.editor(available)
        self.assertEqual(editor.columns.direction(), QBoxLayout.Direction.LeftToRight)
        self.assertGreater(editor.width(), natural.width())
        self.assertLess(editor.height(), natural.height())
        self.assert_fits(editor, available)

    def test_short_narrow_screen_scrolls(self):
        natural = self.natural_size()
        available = QSize(natural.width() + 40, natural.height() // 2)
        editor = self.editor(available)
        # There's no room for two columns, so it stays stacked and scrolls instead.
        self.assertEqual(editor.columns.direction(), QBoxLayout.Direction.TopToBottom)
        self.assertTrue(editor.body.is_capped())
        self.assert_fits(editor, available)
        scroll_bar = editor.body.verticalScrollBar()
        self.assertTrue(scroll_bar.isVisible())
        self.assertGreater(scroll_bar.maximum(), 0)
        self.assertEqual(editor.body.horizontalScrollBarPolicy(), Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # You can scroll down to the last field.
        editor.body.ensureWidgetVisible(editor.unlink_button)
        self.assertGreater(scroll_bar.value(), 0)

    def test_fits_the_screen_its_parent_is_on(self):
        # Fake a short screen, then let the editor find its own room. It's wide since offscreen fonts make the dialog wide.
        with mock.patch.object(QScreen, "availableGeometry", return_value=QRect(0, 0, 3000, 400)):
            editor = self.editor(None)
        # It leaves a margin around the edge, too.
        self.assert_fits(editor, QSize(3000, 400 - 2 * 32))
        self.assertTrue(editor.body.is_capped())

    def test_growing_content_scrolls_instead_of_growing_past_the_screen(self):
        natural = self.natural_size()
        available = QSize(natural.width() + 40, natural.height())
        editor = self.editor(available)
        self.assertFalse(editor.body.is_capped())
        # The Form warning adds a row, which pushes it past the room it has.
        editor.form_input.setText("kkkk")
        app.processEvents()
        self.assertTrue(editor.form_warnings.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertTrue(editor.body.is_capped())
        self.assertLessEqual(editor.minimumSizeHint().height(), available.height())

if __name__ == "__main__":
    unittest.main()
