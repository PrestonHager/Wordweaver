# test/test_family_graph.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QColor, QHelpEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QScrollArea, QToolTip, QWidget

from family_graph import MIN_NODE_WIDTH, NODE_WIDTH, FamilyGraph, crossings, family_layout
from main import App
from pages import LanguageCard
from theme import theme
from wordweaver_project import LanguageKind, Project

app = QApplication.instance() or QApplication([])

def click(widget: QWidget, point: QPoint):
    # The stubs only list QTest.mouseClick for a QWindow, but it takes a QWidget too.
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)  # pyright: ignore[reportArgumentType, reportCallIssue]  PyQt6 stub bug.

def double_click(widget: QWidget, point: QPoint):
    # Qt sends a press and release, then a double-click and release, the way a real double-click comes in.
    click(widget, point)
    QTest.mouseDClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)  # pyright: ignore[reportArgumentType, reportCallIssue]  PyQt6 stub bug.

def wait_for_single_click():
    # A click only counts as a single click once a double-click can't follow it.
    interval = QApplication.doubleClickInterval()
    QTest.qWait(interval + 50)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs list qWait as a method.

class TestFamilyLayout(unittest.TestCase):
    def test_no_links_puts_every_language_in_one_row(self):
        layout = family_layout([1, 2, 3], [])
        self.assertEqual(layout.generations, ((1, 2, 3),))
        self.assertEqual(layout.links, ())

    def test_daughters_go_a_row_below_their_parent(self):
        layout = family_layout([1, 2, 3, 4], [(1, 2), (1, 3), (2, 4)])
        self.assertEqual(layout.generations, ((1,), (2, 3), (4,)))
        self.assertEqual(layout.position(4), (2, 0))

    def test_a_language_with_two_parents_appears_once_below_both(self):
        # A Proto-Language with two daughters, and a creole of both, plus a granddaughter of the first.
        layout = family_layout([1, 2, 3, 4, 5], [(1, 2), (1, 3), (2, 5), (3, 4), (2, 4)])
        flat = [id for row in layout.generations for id in row]
        self.assertEqual(sorted(flat), [1, 2, 3, 4, 5])
        self.assertEqual(layout.position(4)[0], 2)
        self.assertEqual(len(layout.links), 5)

    def test_a_parent_from_a_lower_row_pushes_the_daughter_down(self):
        # 4 descends from 1 directly and from 3, a granddaughter of 1, so it goes below 3.
        layout = family_layout([1, 2, 3, 4], [(1, 2), (2, 3), (1, 4), (3, 4)])
        self.assertEqual([[id for id in row if id >= 0] for row in layout.generations], [[1], [2], [3], [4]])
        # The link from 1 to 4 skips two rows, so it gets a waypoint in each, and goes between the boxes there.
        self.assertEqual(layout.waypoints, ((), (), (-1, -2), ()))
        self.assertEqual(layout.position(-1)[0], 1)
        self.assertEqual(layout.position(-2)[0], 2)
        self.assertEqual(len(layout.segments()), 6)
        self.assertEqual(crossings(layout), 0)

    def test_rows_are_ordered_to_avoid_crossings(self):
        # In Project order the daughters cross their parents' links: 3 belongs under 2, and 4 and 5 under 1.
        links = [(1, 4), (1, 5), (2, 3)]
        layout = family_layout([1, 2, 3, 4, 5], links)
        self.assertEqual(crossings(layout), 0)
        self.assertEqual(layout.generations[1], (4, 5, 3))

    def test_a_link_that_skips_a_row_goes_around_the_boxes_in_it(self):
        # 2 and 3 are daughters of 1, 4 is 2's daughter, and 5 descends from 3 and 4, so 3 to 5 skips 4's row.
        layout = family_layout([1, 2, 3, 4, 5], [(1, 2), (1, 3), (2, 4), (3, 5), (4, 5)])
        self.assertEqual(layout.generations[2], (4, -1))
        self.assertEqual(crossings(layout), 0)

    def test_unknown_languages_in_links_are_ignored(self):
        layout = family_layout([1, 2], [(1, 2), (1, 9)])
        self.assertEqual(layout.links, ((1, 2),))

class TestFamilyGraph(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.west = self.project.add_daughter(self.proto, "West")
        self.east = self.project.add_daughter(self.proto, "East")
        self.creole = self.project.add_language("Creole", LanguageKind.CREOLE)
        self.project.descents.link(self.west, self.creole)
        self.project.descents.link(self.east, self.creole)
        self.graph = FamilyGraph()
        self.graph.set_project(self.project, self.west)

    def tearDown(self):
        self.graph.deleteLater()

    def test_every_language_has_one_box_and_every_link_is_drawn(self):
        self.assertEqual(len(self.graph.graph_layout.links), 4)
        rects = [self.graph.node_rect(language) for language in self.project.languages]
        # No two boxes overlap, and all of them fit in the widget.
        for i, rect in enumerate(rects):
            self.assertTrue(self.graph.rect().toRectF().contains(rect))
            for other in rects[i + 1:]:
                self.assertFalse(rect.intersects(other))
        # The creole sits below both its parents.
        creole = self.graph.node_rect(self.creole)
        self.assertGreater(creole.top(), self.graph.node_rect(self.west).bottom())
        self.assertGreater(creole.top(), self.graph.node_rect(self.east).bottom())

    def test_double_clicking_a_box_picks_its_language(self):
        picked, found = [], []
        self.graph.language_picked.connect(picked.append)
        self.graph.language_found.connect(found.append)
        center = self.graph.node_rect(self.east).center().toPoint()
        double_click(self.graph, center)
        wait_for_single_click()
        self.assertEqual(picked, [self.east])
        self.assertEqual(found, [])
        # Double-clicking between the boxes picks nothing.
        double_click(self.graph, QPoint(1, self.graph.height() - 1))
        wait_for_single_click()
        self.assertEqual(picked, [self.east])

    def test_a_double_click_across_two_boxes_picks_nothing(self):
        picked = []
        self.graph.language_picked.connect(picked.append)
        click(self.graph, self.graph.node_rect(self.east).center().toPoint())
        QTest.mouseDClick(self.graph, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.graph.node_rect(self.west).center().toPoint())  # pyright: ignore[reportArgumentType, reportCallIssue]  PyQt6 stub bug.
        self.assertEqual(picked, [])

    def test_clicking_a_box_finds_its_language(self):
        found = []
        self.graph.language_found.connect(found.append)
        click(self.graph, self.graph.node_rect(self.east).center().toPoint())
        wait_for_single_click()
        self.assertEqual(found, [self.east])
        self.assertIs(self.graph.marked, self.east)

    def test_tooltip_gives_the_kind_and_parents(self):
        self.assertEqual(self.graph.tooltip(self.creole), "Creole (Creole)\nDescends from West, East\nClick to find its card, double-click to edit it")
        self.assertEqual(self.graph.tooltip(self.proto), "Proto-Test (Proto-Language)\nClick to find its card, double-click to edit it")
        # Hovering over a box shows it.
        self.graph.show()
        point = self.graph.node_rect(self.creole).center().toPoint()
        self.assertTrue(self.graph.event(QHelpEvent(QEvent.Type.ToolTip, point, self.graph.mapToGlobal(point))))
        self.assertEqual(QToolTip.text(), self.graph.tooltip(self.creole))

    def test_draws_in_light_and_dark(self):
        for mode in ("light", "dark"):
            theme.mode = mode
            theme.apply(app)
            image = self.graph.grab().toImage()
            # The current Language's box is filled with the soft accent, so it stands out in both themes.
            center = self.graph.node_rect(self.west).center().toPoint()
            center.setY(center.y() + 20)
            self.assertEqual(image.pixelColor(center * image.devicePixelRatio()).name(), QColor(theme.color("accent_soft")).name())
            other = self.graph.node_rect(self.east).center().toPoint()
            other.setY(other.y() + 20)
            self.assertEqual(image.pixelColor(other * image.devicePixelRatio()).name(), QColor(theme.color("surface")).name())

class TestFamilyGraphFits(unittest.TestCase):
    """The graph fits the width it has, and only it scrolls sideways when it can't."""

    def setUp(self):
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.close()
        self.window.deleteLater()

    def show(self, daughters: int, width: int) -> list:
        languages = [self.project.add_daughter(self.proto, f"Daughter {i}") for i in range(daughters)]
        self.window._update_project_view()
        self.window.resize(width, 800)
        self.window.show()
        app.processEvents()
        return languages

    def page_scroll(self) -> QScrollArea:
        scroll = self.window.overview_page.findChild(QScrollArea)
        assert scroll is not None
        return scroll

    def test_five_daughters_fit_the_default_window(self):
        languages = self.show(5, 1240)
        page = self.window.overview_page
        self.assertEqual(self.page_scroll().horizontalScrollBar().maximum(), 0)
        self.assertEqual(page.family_scroll.horizontalScrollBar().maximum(), 0)
        width = page.family_graph.node_rect(languages[0]).width()
        self.assertLess(width, NODE_WIDTH)
        self.assertGreaterEqual(width, MIN_NODE_WIDTH)
        # The cards wrap to the page's width, so the header's buttons aren't cut off.
        self.assertLessEqual(page.cards_box.width(), self.page_scroll().viewport().width())

    def test_a_narrow_window_scrolls_only_the_graph(self):
        languages = self.show(8, 900)
        page = self.window.overview_page
        self.assertEqual(self.page_scroll().horizontalScrollBar().maximum(), 0)
        self.assertGreater(page.family_scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(page.family_graph.node_rect(languages[0]).width(), MIN_NODE_WIDTH)
        # The graph's card keeps room for the whole graph and its scroll bar, so nothing is cut off at the bottom.
        self.assertGreaterEqual(page.family_scroll.viewport().height(), page.family_graph.height())
        # It starts in the middle, so the Proto-Language on top is in view.
        bar = page.family_scroll.horizontalScrollBar()
        self.assertEqual(bar.value(), bar.maximum() // 2)
        # Once you scroll it, resizing keeps it where you put it.
        bar.triggerAction(bar.SliderAction.SliderToMinimum)
        self.window.resize(920, 800)
        app.processEvents()
        self.assertEqual(bar.value(), 0)

    def test_a_wide_window_gives_the_boxes_their_full_width(self):
        languages = self.show(5, 1800)
        self.assertEqual(self.window.overview_page.family_graph.node_rect(languages[0]).width(), NODE_WIDTH)

class TestFamilyGraphOnOverview(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def test_family_shows_once_a_language_has_a_parent(self):
        page = self.window.overview_page
        self.assertTrue(page.family_section.isHidden())
        daughter = self.project.add_daughter(self.proto, "Test")
        self.window._update_project_view()
        self.assertFalse(page.family_section.isHidden())
        self.assertEqual(page.family_graph.graph_layout.generations, ((self.proto.id,), (daughter.id,)))

    def test_double_clicking_a_language_opens_it_for_editing(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.window._update_project_view()
        graph = self.window.overview_page.family_graph
        found = []
        graph.language_found.connect(found.append)
        double_click(graph, graph.node_rect(daughter).center().toPoint())
        wait_for_single_click()
        self.assertIs(self.window.language, daughter)
        self.assertIs(self.window.pages.currentWidget(), self.window.lexicon_page)
        self.assertEqual(self.window.language_picker.currentText(), "Test")
        # A double-click only edits it, so it doesn't look for its card too.
        self.assertEqual(found, [])

    def card(self, language):
        return next(card for card in self.window.overview_page.cards_box.findChildren(LanguageCard) if card.language is language)

    def test_clicking_a_language_finds_its_card(self):
        daughters = [self.project.add_daughter(self.proto, f"Daughter {i}") for i in range(6)]
        self.window._update_project_view()
        self.window.resize(1240, 800)
        self.window.show()
        app.processEvents()
        page = self.window.overview_page
        scroll = page.findChild(QScrollArea)
        assert scroll is not None
        # Start at the bottom, where the graph is, so the first card is out of view.
        bar = scroll.verticalScrollBar()
        assert bar is not None
        bar.setValue(bar.maximum())
        app.processEvents()
        graph = page.family_graph
        first = daughters[0]
        title = self.card(first).title.geometry()
        click(graph, graph.node_rect(first).center().toPoint())
        wait_for_single_click()
        # It stays on the Overview, scrolled to the card, which flashes.
        self.assertIs(self.window.pages.currentWidget(), page)
        card = self.card(first)
        viewport = scroll.viewport()
        assert viewport is not None
        top = card.mapToGlobal(QPoint()).y() - viewport.mapToGlobal(QPoint()).y()
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(top + card.height(), viewport.height())
        self.assertTrue(card.flashing)
        self.assertIs(graph.marked, first)
        # The thicker border doesn't move what's inside.
        self.assertEqual(card.title.geometry(), title)
        # The flash is gone after a moment, and the mark stays.
        QTest.qWait(2200)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs list qWait as a method.
        self.assertFalse(card.flashing)
        self.assertIs(graph.marked, first)

    def test_the_mark_moves_or_clears_with_the_next_click(self):
        first, second = self.project.add_daughter(self.proto, "First"), self.project.add_daughter(self.proto, "Second")
        self.window._update_project_view()
        graph = self.window.overview_page.family_graph
        click(graph, graph.node_rect(first).center().toPoint())
        wait_for_single_click()
        click(graph, graph.node_rect(second).center().toPoint())
        wait_for_single_click()
        self.assertIs(graph.marked, second)
        # Empty space, between the rows, clears it.
        click(graph, QPoint(2, graph.node_rect(second).top().__int__() - 10))
        wait_for_single_click()
        self.assertIsNone(graph.marked)

    def test_dragging_off_a_box_does_nothing(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.window._update_project_view()
        graph = self.window.overview_page.family_graph
        QTest.mousePress(graph, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, graph.node_rect(daughter).center().toPoint())  # pyright: ignore[reportArgumentType, reportCallIssue]  PyQt6 stub bug.
        QTest.mouseRelease(graph, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(1, 1))  # pyright: ignore[reportArgumentType, reportCallIssue]  PyQt6 stub bug.
        wait_for_single_click()
        self.assertIsNone(graph.marked)
        self.assertFalse(self.card(daughter).flashing)

    def test_kind_changes_show_in_the_graph(self):
        daughter = self.project.add_daughter(self.proto, "Test")
        self.window._update_project_view()
        self.window.overview_page.kind_changed.emit(daughter, LanguageKind.DIALECT)
        self.assertEqual(daughter.kind, LanguageKind.DIALECT)
        self.assertIn("(Dialect)", self.window.overview_page.family_graph.tooltip(daughter))

if __name__ == "__main__":
    unittest.main()
