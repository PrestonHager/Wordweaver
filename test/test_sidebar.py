# test/test_sidebar.py
#
# The sidebar stays readable: labels that don't fit end in "…", and its rows keep their height and scroll instead of squashing.

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QApplication, QPushButton, QScrollArea, QWidget

from main import App
from theme import theme
from wordweaver_project import LanguageKind, Project

app = QApplication.instance() or QApplication([])

def offset(widget: QWidget, ancestor: QWidget) -> QPoint:
    """Where a widget's top left corner is inside one of its ancestors."""
    return widget.mapToGlobal(QPoint()) - ancestor.mapToGlobal(QPoint())

class TestSidebar(unittest.TestCase):
    def setUp(self):
        # The theme's padding is what makes the rows tall enough to squash.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Sidebar")
        self.proto = self.project.add_language("Proto-Kelvan", LanguageKind.PROTO_LANGUAGE)
        self.daughter = self.project.add_daughter(self.proto, "West Kelvan")
        self.long = self.project.add_daughter(self.proto, "Southern Highland Kelvan")
        # West Kelvan has a parent and a daughter, so its Family section has every kind of row.
        self.project.add_daughter(self.daughter, "Coastal Creole")
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.close()
        self.window.deleteLater()

    def show(self, width: int = 1240, height: int = 800):
        self.window.resize(width, height)
        self.window.show()
        app.processEvents()

    def scroll(self) -> QScrollArea:
        scroll = self.window.findChild(QScrollArea, "SidebarScroll")
        assert scroll is not None
        return scroll

    def family_rows(self) -> list[QPushButton]:
        rows = [button for button in self.window.family_section.findChildren(QPushButton) if button.isVisible()]
        return sorted(rows, key=lambda button: offset(button, self.window.family_section).y())

    def test_a_label_that_does_not_fit_ends_in_an_ellipsis(self):
        self.window.language_picker.setCurrentIndex(0)
        self.show()
        button = next(row for row in self.family_rows() if "Southern" in row.toolTip())
        self.assertTrue(button.text().endswith("…"))
        self.assertIn("Changes into Southern Highland Kelvan", button.toolTip())
        # It stays inside the sidebar, so nothing is cut off at its edge.
        viewport = self.scroll().viewport()
        assert viewport is not None
        self.assertLessEqual(offset(button, viewport).x() + button.width(), viewport.width())
        # A label that fits is left as it is.
        self.assertFalse(self.window.nav_buttons["overview"].text().endswith("…"))

    def check_rows_keep_their_height(self):
        rows = self.family_rows()
        self.assertGreater(len(rows), 1)
        bottom = None
        for row in rows:
            top = offset(row, self.window.family_section).y()
            self.assertGreaterEqual(row.height(), row.sizeHint().height(), row.text())
            if bottom is not None:
                self.assertGreaterEqual(top, bottom, row.text())
            bottom = top + row.height()

    def test_family_rows_on_the_sound_changes_page_do_not_squash(self):
        # An out-of-date Language with a daughter has the most in its Family section:
        # the badge, its parents, Sound Changes, Intermediate Stages, and the Changes into its daughter.
        # The Family section fills in after the window is up, like when you pick another Language.
        self.show()
        self.window._open_page("sound_changes", self.daughter)
        app.processEvents()
        self.assertTrue(self.window.family_status.isVisible())
        self.check_rows_keep_their_height()

    def test_a_short_window_scrolls_the_sections(self):
        self.show(900, 600)
        self.window._open_page("sound_changes", self.daughter)
        app.processEvents()
        self.check_rows_keep_their_height()
        bar = self.scroll().verticalScrollBar()
        assert bar is not None
        self.assertGreater(bar.maximum(), 0)

if __name__ == "__main__":
    unittest.main()
