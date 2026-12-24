# test/test_wheel.py
#
# Scrolling a page over a dropdown, number box, or slider scrolls the page and leaves the control alone,
# unless you clicked into the control first.

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QApplication, QComboBox, QDialog, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget

from main import App
from wordweaver_project import LanguageKind, Project

app = QApplication.instance() or QApplication([])

def wheel(widget: QWidget, down: bool = True):
    """Turn the mouse wheel one notch over the middle of a widget, the way Qt delivers it."""
    center = QPointF(widget.rect().center())
    delta = QPoint(0, -120 if down else 120)
    event = QWheelEvent(center, QPointF(widget.mapToGlobal(center.toPoint())), QPoint(), delta,
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(widget, event)

class TestWheelOverControls(unittest.TestCase):
    def setUp(self):
        self.project = Project("Wheel")
        proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        for name in ("One", "Two", "Three", "Four", "Five", "Six"):
            self.project.add_daughter(proto, name)
        self.window = App(self.project)
        self.window.resize(1240, 800)
        self.window.show()
        app.processEvents()
        page = self.window.overview_page
        self.scroll = page.findChild(QScrollArea)
        self.kind = page.cards_box.findChildren(QComboBox)[0]

    def tearDown(self):
        self.window.project = None
        self.window.close()
        self.window.deleteLater()

    def test_wheel_over_a_dropdown_scrolls_the_page_instead(self):
        bar = self.scroll.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        index = self.kind.currentIndex()
        wheel(self.kind)
        self.assertEqual(self.kind.currentIndex(), index)
        self.assertGreater(bar.value(), 0)
        self.assertFalse(self.kind.hasFocus())

    def test_wheel_changes_a_dropdown_once_it_has_focus(self):
        self.window.activateWindow()
        self.kind.setFocus()
        app.processEvents()
        index = self.kind.currentIndex()
        wheel(self.kind)
        self.assertNotEqual(self.kind.currentIndex(), index)

class TestWheelInDialogs(unittest.TestCase):
    def setUp(self):
        # A dialog made after startup, with a page that scrolls, like the editors.
        self.window = App(Project("Wheel"))
        self.dialog = QDialog()
        layout = QVBoxLayout(self.dialog)
        self.scroll = QScrollArea(self.dialog)
        layout.addWidget(self.scroll)
        body = QWidget()
        column = QVBoxLayout(body)
        self.spin = QSpinBox(body)
        self.spin.setValue(5)
        self.slider = QSlider(Qt.Orientation.Horizontal, body)
        self.slider.setValue(50)
        column.addWidget(self.spin)
        column.addWidget(self.slider)
        column.addSpacing(2000)
        self.scroll.setWidget(body)
        self.dialog.resize(300, 300)
        self.dialog.show()
        app.processEvents()

    def tearDown(self):
        self.dialog.close()
        self.dialog.deleteLater()
        self.window.deleteLater()

    def test_number_boxes_and_sliders_leave_the_wheel_to_the_page(self):
        wheel(self.spin)
        wheel(self.slider)
        self.assertEqual(self.spin.value(), 5)
        self.assertEqual(self.slider.value(), 50)
        self.assertGreater(self.scroll.verticalScrollBar().value(), 0)

if __name__ == "__main__":
    unittest.main()
