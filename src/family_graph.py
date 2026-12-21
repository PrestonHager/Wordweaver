# family_graph.py
#
# The family graph on the Overview: every Language in the Project, with each Descent link drawn from parent to daughter.
# The layout is plain Python so it can be tested without Qt; FamilyGraph draws it.

from collections.abc import Iterable
from dataclasses import dataclass

from PyQt6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QPainterPath, QPen, QPolygonF, QResizeEvent
from PyQt6.QtWidgets import QApplication, QFrame, QScrollArea, QSizePolicy, QToolTip, QWidget

from descent import Descent
from theme import theme
from wordweaver_project import Language, Project

# How big each Language's box is, and the room between boxes, in pixels.
# Boxes shrink toward MIN_NODE_WIDTH to fit the graph in the room it has.
NODE_WIDTH = 180
MIN_NODE_WIDTH = 130
NODE_HEIGHT = 56
COLUMN_GAP = 28
ROW_GAP = 64
# How far apart the ends of the links leaving or reaching one box are.
PORT_SPREAD = 16
# How wide the gap is that a link leaves when it passes through a row it skips.
WAYPOINT_WIDTH = 16
ARROW_SIZE = 6
# How many times the ordering sweeps down and up the generations to untangle links.
SWEEPS = 4

@dataclass(frozen=True)
class FamilyLayout:
    """Where each Language goes in the family graph.

    `generations` has one list of IDs per row, top first.
    A Language with no parents is in the top row, and every other Language is one row below its lowest parent,
    so a Language with several parents appears once, under all of them.
    A link that skips rows passes through a waypoint in each row it skips, so it goes between the boxes there instead of behind one.
    Waypoints have negative IDs, and Languages are never negative.
    `links` has the (parent ID, daughter ID) of each Descent link, in the order they were made,
    and `waypoints` has each link's waypoints, top first, in the same order.
    """
    generations: tuple[tuple[int, ...], ...] = ()
    links: tuple[tuple[int, int], ...] = ()
    waypoints: tuple[tuple[int, ...], ...] = ()

    def position(self, id: int) -> tuple[int, int]:
        """The row and the place in that row of a Language or waypoint."""
        for row, ids in enumerate(self.generations):
            if id in ids:
                return row, ids.index(id)
        raise KeyError(id)

    def segments(self) -> list[tuple[int, int]]:
        """Each piece of each link between neighboring rows, as (upper ID, lower ID)."""
        result = []
        for (parent, daughter), waypoints in zip(self.links, self.waypoints):
            chain = [parent, *waypoints, daughter]
            result.extend(zip(chain, chain[1:]))
        return result

def family_layout(language_ids: Iterable[int], links: Iterable[tuple[int, int]]) -> FamilyLayout:
    """Lay out Languages in rows by generation, ordered to keep links from crossing where it can.

    :param language_ids: Every Language in the Project, in Project order. Each one is in the layout once.
    :param links: The (parent ID, daughter ID) of each Descent link. Descents never make a loop.
    """
    ids = list(language_ids)
    links = [(parent, daughter) for parent, daughter in links if parent in ids and daughter in ids]
    # First, the generation of each Language: one more than its lowest parent's.
    parents_of: dict[int, list[int]] = {id: [] for id in ids}
    for parent, daughter in links:
        parents_of[daughter].append(parent)
    generation: dict[int, int] = {}
    def find(id: int) -> int:
        if id not in generation:
            generation[id] = 1 + max((find(parent) for parent in parents_of[id]), default=-1)
        return generation[id]
    for id in ids:
        find(id)
    rows: list[list[int]] = [[] for _ in range(max(generation.values(), default=-1) + 1)]
    for id in ids:
        rows[generation[id]].append(id)
    # Then give each link that skips rows a waypoint in every row it skips.
    waypoints: list[tuple[int, ...]] = []
    for parent, daughter in links:
        points = []
        for row in range(generation[parent] + 1, generation[daughter]):
            point = -1 - sum(len(w) for w in waypoints) - len(points)
            rows[row].append(point)
            points.append(point)
        waypoints.append(tuple(points))
    above: dict[int, list[int]] = {id: [] for row in rows for id in row}
    below: dict[int, list[int]] = {id: [] for row in rows for id in row}
    for upper, lower in FamilyLayout(links=tuple(links), waypoints=tuple(waypoints)).segments():
        above[lower].append(upper)
        below[upper].append(lower)
    # Finally, sort each row by where its neighbors in the row above (going down) or below (going up) sit, the usual barycenter method.
    def centers(row: list[int]) -> dict[int, float]:
        # Rows are centered under each other, so a place is measured from the middle of its row.
        return {id: i - (len(row) - 1) / 2 for i, id in enumerate(row)}
    def reorder(row: list[int], neighbors: dict[int, list[int]], placed: dict[int, float]) -> list[int]:
        here = centers(row)
        def key(id: int) -> float:
            near = [placed[n] for n in neighbors[id] if n in placed]
            return sum(near) / len(near) if near else here[id]
        # Python's sort is stable, so ties keep their order.
        return sorted(row, key=key)
    for _ in range(SWEEPS):
        for i in range(1, len(rows)):
            rows[i] = reorder(rows[i], above, centers(rows[i - 1]))
        for i in range(len(rows) - 2, -1, -1):
            rows[i] = reorder(rows[i], below, centers(rows[i + 1]))
    return FamilyLayout(tuple(tuple(row) for row in rows), tuple(links), tuple(waypoints))

def crossings(layout: FamilyLayout) -> int:
    """How many pairs of link pieces between neighboring rows cross."""
    spans = []
    for upper, lower in layout.segments():
        (row, a), (_, b) = layout.position(upper), layout.position(lower)
        width_a, width_b = len(layout.generations[row]), len(layout.generations[row + 1])
        spans.append((row, a - (width_a - 1) / 2, b - (width_b - 1) / 2))
    count = 0
    for i, (row, a, b) in enumerate(spans):
        for other_row, c, d in spans[i + 1:]:
            if row == other_row and (a - c) * (b - d) < 0:
                count += 1
    return count

def _row_width(row: tuple[int, ...], node_width: int) -> int:
    # How wide a row is with boxes `node_width` wide. Waypoints only need room for a line to pass.
    return sum(node_width if id >= 0 else WAYPOINT_WIDTH for id in row) + max(len(row) - 1, 0) * COLUMN_GAP

class FamilyGraph(QWidget):
    """Draws a Project's Languages as a family tree, or a graph when a Language has several parents.

    Each box shows a Language's name and Language Kind, and arrows run from parent to daughter.
    Clicking a box marks it and its links, and sends `language_found` to find its card.
    Clicking empty space clears the mark. Double-clicking a box sends `language_picked`, to edit that Language.
    """

    language_picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    language_found = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("FamilyGraph")
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._project: Project | None = None
        self._current: Language | None = None
        self._layout = FamilyLayout()
        self._rects: dict[int, QRectF] = {}
        self._routes: dict[tuple[int, int], tuple[int, ...]] = {}
        self._hovered: int | None = None
        self._pressed: int | None = None
        self._pressing = False
        self._marked: int | None = None
        # A click waits to see whether it's the start of a double-click, so a double-click doesn't find the card too.
        self._single_click = QTimer(self)
        self._single_click.setSingleShot(True)
        self._single_click.timeout.connect(self._clicked)
        self._clicked_id: int | None = None
        self._node_width = NODE_WIDTH
        theme.changed.connect(self.update)

    @property
    def graph_layout(self) -> FamilyLayout:
        """The rows the graph is drawn in."""
        return self._layout

    def set_project(self, project: Project, current: Language | None = None):
        """Lay out the Project's Languages again, marking `current` as the one being edited."""
        self._project = project
        self._current = current
        self._layout = family_layout((language.id for language in project.languages),
                                     ((descent.parent_id, descent.daughter_id) for descent in project.descents))
        self._routes = dict(zip(self._layout.links, self._layout.waypoints))
        self._hovered = self._pressed = None
        if self._marked is not None and self._language(self._marked) is None:
            self._marked = None
        self._place()

    @property
    def marked(self) -> Language | None:
        """The Language last clicked, if it's still marked."""
        return self._language(self._marked) if self._marked is not None else None

    def fit_width(self, width: int):
        """Make the boxes as wide as they can be, up to NODE_WIDTH, with the widest row still fitting in `width` pixels.

        They don't shrink below MIN_NODE_WIDTH, so a graph too wide even then is wider than `width`.
        """
        node_width = NODE_WIDTH
        for row in self._layout.generations:
            nodes = sum(1 for id in row if id >= 0)
            if nodes:
                # The room left for boxes is what the row would take with boxes of no width.
                node_width = min(node_width, int(width - 4 - _row_width(row, 0)) // nodes)
        node_width = max(node_width, MIN_NODE_WIDTH)
        if node_width != self._node_width:
            self._node_width = node_width
            self._place()

    def _place(self):
        # Each row is centered on the widest one.
        def width_of(row: tuple[int, ...]) -> float:
            return _row_width(row, self._node_width)
        width = max((width_of(row) for row in self._layout.generations), default=0)
        self._rects = {}
        for r, row in enumerate(self._layout.generations):
            left = (width - width_of(row)) / 2
            for id in row:
                size = self._node_width if id >= 0 else WAYPOINT_WIDTH
                self._rects[id] = QRectF(left, r * (NODE_HEIGHT + ROW_GAP), size, NODE_HEIGHT)
                left += size + COLUMN_GAP
        rows = len(self._layout.generations)
        height = rows * NODE_HEIGHT + max(rows - 1, 0) * ROW_GAP
        # Leave a pixel or two so the box outlines aren't clipped.
        self.setFixedSize(QSize(int(width) + 4, int(height) + 4))
        self.update()

    def node_rect(self, language: Language) -> QRectF:
        """Where a Language's box is drawn, in this widget's coordinates."""
        return self._rects[language.id].translated(2, 2)

    def language_at(self, point: QPointF) -> Language | None:
        """The Language whose box is under a point, if any."""
        if self._project is None:
            return None
        for language in self._project.languages:
            if language.id in self._rects and self.node_rect(language).contains(point):
                return language
        return None

    def _language(self, id: int) -> Language | None:
        if self._project is None:
            return None
        return next((language for language in self._project.languages if language.id == id), None)

    # Mouse handling: hovering shows which box you're on, and a click on a box picks it.

    def mouseMoveEvent(self, a0: QMouseEvent | None):
        if a0 is None:
            return
        language = self.language_at(a0.position())
        hovered = language.id if language is not None else None
        if hovered != self._hovered:
            self._hovered = hovered
            self.setCursor(Qt.CursorShape.PointingHandCursor if language is not None else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, a0: QEvent | None):
        if self._hovered is not None:
            self._hovered = None
            self.unsetCursor()
            self.update()
        super().leaveEvent(a0)

    def mousePressEvent(self, a0: QMouseEvent | None):
        if a0 is None or a0.button() != Qt.MouseButton.LeftButton:
            return
        language = self.language_at(a0.position())
        self._pressed = language.id if language is not None else None
        self._pressing = True

    def mouseReleaseEvent(self, a0: QMouseEvent | None):
        if a0 is None or a0.button() != Qt.MouseButton.LeftButton or not self._pressing:
            return
        language = self.language_at(a0.position())
        pressed, self._pressed, self._pressing = self._pressed, None, False
        # Only a press and release in the same place counts, so dragging off a box, or onto one, cancels.
        if language is not None and language.id == pressed:
            self._clicked_id = language.id
            self._single_click.start(QApplication.doubleClickInterval())
        elif language is None and pressed is None and self._marked is not None:
            self._marked = None
            self.update()

    def mouseDoubleClickEvent(self, a0: QMouseEvent | None):
        if a0 is None or a0.button() != Qt.MouseButton.LeftButton:
            return
        # The first click of it is still waiting, so it never finds the card.
        waiting = self._single_click.isActive()
        self._single_click.stop()
        language = self.language_at(a0.position())
        # Both clicks have to be on the same box, so one that lands on its neighbor edits nothing.
        if language is not None and waiting and language.id == self._clicked_id:
            self.language_picked.emit(language)

    def _clicked(self):
        language = self._language(self._clicked_id) if self._clicked_id is not None else None
        if language is not None:
            self._marked = language.id
            self.update()
            self.language_found.emit(language)

    def event(self, a0: QEvent | None) -> bool:
        # Each box's tooltip says where the Language came from.
        if a0 is not None and a0.type() == QEvent.Type.ToolTip and self._project is not None:
            language = self.language_at(QPointF(a0.pos()))  # pyright: ignore[reportAttributeAccessIssue]  It's a QHelpEvent.
            if language is None:
                QToolTip.hideText()
            else:
                QToolTip.showText(a0.globalPos(), self.tooltip(language), self)  # pyright: ignore[reportAttributeAccessIssue]
            return True
        return super().event(a0)

    def tooltip(self, language: Language) -> str:
        """The text shown when hovering over a Language's box."""
        assert self._project is not None
        lines = [f"{language.name} ({language.kind})"]
        parents = self._project.descents.parents(language)
        if parents:
            lines.append("Descends from " + ", ".join(parent.name for parent in parents))
        lines.append("Click to find its card, double-click to edit it")
        return "\n".join(lines)

    # Drawing: the links first, so the boxes sit on top of them.

    def paintEvent(self, a0):
        del a0
        if self._project is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._paint_links(painter)
        for language in self._project.languages:
            if language.id in self._rects:
                self._paint_node(painter, language)
        painter.end()

    def _paint_links(self, painter: QPainter):
        assert self._project is not None
        muted, accent = QColor(theme.color("muted")), QColor(theme.color("accent"))
        descents = list(self._project.descents)
        # The marked Language's links are drawn last, so they sit on top of the others.
        def is_marked(d: Descent) -> bool:
            return self._marked in (d.parent_id, d.daughter_id)
        for descent in sorted(descents, key=is_marked):
            parent, daughter = self._language(descent.parent_id), self._language(descent.daughter_id)
            if parent is None or daughter is None:
                continue
            color = accent if is_marked(descent) else muted
            painter.setPen(QPen(color, 2.5 if is_marked(descent) else 1.5))
            # Spread the ends out when a box has several links, so they don't sit on top of each other.
            start = self._port(self.node_rect(parent), descent, [d for d in descents if d.parent_id == parent.id], bottom=True)
            end = self._port(self.node_rect(daughter), descent, [d for d in descents if d.daughter_id == daughter.id], bottom=False)
            # A link that skips rows runs straight down through its gap in each of them.
            points = [start]
            for waypoint in self._routes.get((parent.id, daughter.id), ()):
                rect = self._rects[waypoint].translated(2, 2)
                points += [QPointF(rect.center().x(), rect.top()), QPointF(rect.center().x(), rect.bottom())]
            points.append(QPointF(end.x(), end.y() - ARROW_SIZE))
            path = QPainterPath(start)
            for i in range(0, len(points) - 1, 2):
                top, bottom = points[i], points[i + 1]
                if i:
                    path.lineTo(top)
                bend = max((bottom.y() - top.y()) / 2, ROW_GAP / 3)
                path.cubicTo(QPointF(top.x(), top.y() + bend), QPointF(bottom.x(), bottom.y() - bend), bottom)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
            # The arrowhead points down into the daughter.
            painter.setBrush(color)
            painter.drawPolygon(QPolygonF([QPointF(end.x() - ARROW_SIZE, end.y() - ARROW_SIZE), QPointF(end.x() + ARROW_SIZE, end.y() - ARROW_SIZE), end]))

    def _port(self, rect: QRectF, descent: Descent, siblings: list[Descent], bottom: bool) -> QPointF:
        # Order a box's links by where they go next, so the lines fan out without crossing.
        def next_x(d: Descent) -> float:
            route = self._routes.get((d.parent_id, d.daughter_id), ())
            if bottom:
                next_id = route[0] if route else d.daughter_id
            else:
                next_id = route[-1] if route else d.parent_id
            other = self._rects.get(next_id)
            return other.center().x() if other is not None else 0.0
        siblings = sorted(siblings, key=next_x)
        offset = (siblings.index(descent) - (len(siblings) - 1) / 2) * PORT_SPREAD
        return QPointF(rect.center().x() + offset, rect.bottom() if bottom else rect.top())

    def _paint_node(self, painter: QPainter, language: Language):
        rect = self.node_rect(language)
        current = language is self._current
        hovered = language.id == self._hovered
        fill = theme.color("accent_soft" if current else "surface")
        # The marked box gets a thicker outline, which stands apart from the filled box of the one being edited.
        if language.id == self._marked:
            pen = QPen(QColor(theme.color("accent")), 3)
        elif current:
            pen = QPen(QColor(theme.color("accent")), 2)
        elif hovered:
            pen = QPen(QColor(theme.color("accent")), 1.5)
        else:
            pen = QPen(QColor(theme.color("border")), 1)
        painter.setPen(pen)
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(rect, 10, 10)
        # The name on top, then the Language Kind under it, both cut short if they don't fit.
        text_rect = rect.adjusted(12, 8, -12, -8)
        name_font = QFont(self.font())
        name_font.setPixelSize(14)
        name_font.setWeight(QFont.Weight.DemiBold)
        kind_font = QFont(self.font())
        kind_font.setPixelSize(12)
        name = QFontMetrics(name_font).elidedText(language.name, Qt.TextElideMode.ElideRight, int(text_rect.width()))
        kind = QFontMetrics(kind_font).elidedText(str(language.kind), Qt.TextElideMode.ElideRight, int(text_rect.width()))
        half = text_rect.height() / 2
        painter.setFont(name_font)
        painter.setPen(QColor(theme.color("accent" if current else "text")))
        painter.drawText(QRectF(text_rect.left(), text_rect.top(), text_rect.width(), half), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, name)
        painter.setFont(kind_font)
        painter.setPen(QColor(theme.color("muted")))
        painter.drawText(QRectF(text_rect.left(), text_rect.top() + half + 2, text_rect.width(), half - 2), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, kind)

class FamilyGraphScroll(QScrollArea):
    """Holds a FamilyGraph, fits it to its own width, and scrolls it sideways only when it can't fit.

    It's only as tall as the graph, plus the scroll bar when there is one, so the page scrolls up and down and this never does.
    """

    def __init__(self, graph: FamilyGraph, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.graph = graph
        self.setWidget(graph)
        self.setWidgetResizable(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # A graph that scrolls starts in the middle, where the oldest Languages usually are, instead of at its left edge.
        # It stays centered as the window resizes until you scroll it, and only a new layout centers it again.
        self._recenter = True
        bar = self.horizontalScrollBar()
        assert bar is not None
        bar.rangeChanged.connect(self._center)
        # Once you scroll it yourself, it stays where you put it.
        bar.actionTriggered.connect(self._stop_centering)

    def recenter(self):
        """Fit the graph again after its Languages change, scrolled back to the middle."""
        self._recenter = True
        self.fit()

    def _center(self, _minimum: int, maximum: int):
        bar = self.horizontalScrollBar()
        if self._recenter and bar is not None:
            bar.setValue(maximum // 2)

    def _stop_centering(self, _action: int):
        self._recenter = False

    def fit(self):
        """Fit the graph to the width there is, after its Languages change or this resizes."""
        viewport, bar = self.viewport(), self.horizontalScrollBar()
        assert viewport is not None and bar is not None
        self.graph.fit_width(viewport.width())
        scrolls = self.graph.width() > viewport.width()
        self.setFixedHeight(self.graph.height() + (bar.sizeHint().height() if scrolls else 0))

    def resizeEvent(self, a0: QResizeEvent | None):
        super().resizeEvent(a0)
        self.fit()

__all__ = ["FamilyGraph", "FamilyGraphScroll", "FamilyLayout", "family_layout", "crossings"]
