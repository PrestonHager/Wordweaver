# widgets.py
#
# Small building blocks every page shares, so the app looks the same everywhere.

from collections.abc import Callable

from PyQt6.QtCore import QEvent, QMargins, QObject, QPoint, QPointF, QRect, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QFont, QFontMetrics, QGuiApplication, QResizeEvent, QWheelEvent
from PyQt6.QtWidgets import (QAbstractSlider, QAbstractSpinBox, QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton,
                             QScrollArea, QScrollBar, QSizePolicy, QVBoxLayout, QWidget)

from icons import bind_icon

# Which theme color an icon gets on each kind of button.
ICON_COLORS: dict[str | None, tuple[str, str | None]] = {
    "primary": ("accent_text", None),
    "nav": ("muted", "accent"),
    "danger": ("danger", None),
    "dashed": ("muted", None),
    "tool": ("text", "accent"),
}

def label(text: str, role: str | None = None, parent: QWidget | None = None) -> QLabel:
    # Make a label with one of the stylesheet's roles, like "title" or "muted".
    result = QLabel(text, parent)
    if role is not None:
        result.setProperty("role", role)
    return result

class Button(QPushButton):
    """A push button with an optional Lucide icon and a style variant.

    Variants are "primary", "ghost", "danger", "nav", "big", "dashed", "tool" (a plain button that shows when it's checked), or None for a plain button.
    """

    def __init__(self, text: str = "", icon: str | None = None, variant: str | None = None,
                 tooltip: str | None = None, parent: QWidget | None = None, icon_size: int = 18,
                 icon_color: str | None = None):
        super().__init__(text, parent)
        if variant is not None:
            self.setProperty("variant", variant)
        if tooltip:
            self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if icon is not None:
            color, checked = ICON_COLORS.get(variant, ("text", None))
            color = icon_color or color
            bind_icon(self, icon, color, checked, icon_size)
            self.setIconSize(QSize(icon_size, icon_size))
        # Icon-only buttons are square.
        if icon is not None and not text:
            self.setFixedSize(32, 32)
        # Sidebar buttons take the sidebar's width and end in "…" when their text doesn't fit, with all of it in the tooltip.
        self._full_text = text
        self._tooltip = tooltip or ""
        self._elides = variant == "nav"
        if self._elides:
            self.setSizePolicy(QSizePolicy.Policy.Ignored, self.sizePolicy().verticalPolicy())

    def setText(self, text: str | None):
        self._full_text = text or ""
        super().setText(text)
        self._elide()

    def setToolTip(self, a0: str | None):
        self._tooltip = a0 or ""
        super().setToolTip(a0)

    def full_text(self) -> str:
        """The button's text, even when it's cut off with "…"."""
        return self._full_text

    def resizeEvent(self, e: QResizeEvent | None):
        super().resizeEvent(e)
        self._elide()

    def _elide(self):
        if not getattr(self, "_elides", False):
            return
        # Measured bold, since the checked button is, so it fits checked or not.
        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold)
        metrics = QFontMetrics(font)
        # Everything but the text, like the icon and the padding, is what the hint has on top of the text.
        QPushButton.setText(self, self._full_text)
        extra = super().sizeHint().width() - self.fontMetrics().horizontalAdvance(self._full_text)
        shown = metrics.elidedText(self._full_text, Qt.TextElideMode.ElideRight, max(self.width() - extra, 0))
        QPushButton.setText(self, shown)
        if shown == self._full_text or self._full_text in self._tooltip:
            QPushButton.setToolTip(self, self._tooltip)
        else:
            QPushButton.setToolTip(self, self._full_text + ("\n" + self._tooltip if self._tooltip else ""))

class Card(QFrame):
    """A rounded panel on the surface color."""

    def __init__(self, parent: QWidget | None = None, padding: int = 16, spacing: int = 12):
        super().__init__(parent)
        self.setProperty("card", True)
        self.content = QVBoxLayout(self)
        self.content.setContentsMargins(padding, padding, padding, padding)
        self.content.setSpacing(spacing)

class PageHeader(QWidget):
    """A page title with a subtitle under it and actions on the right."""

    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = label(title, "title")
        self.subtitle = label(subtitle, "subtitle")
        self.subtitle.setWordWrap(True)
        text.addWidget(self.title)
        text.addWidget(self.subtitle)
        layout.addLayout(text, 1)
        self.action_row = QHBoxLayout()
        self.action_row.setSpacing(6)
        layout.addLayout(self.action_row)

    def add_action(self, widget: QWidget):
        self.action_row.addWidget(widget, 0, Qt.AlignmentFlag.AlignTop)

class Chip(QFrame):
    """A small rounded tag with a remove button, used for Phonemes in an inventory."""

    removed = pyqtSignal(str)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, text: str, tooltip: str = "", parent: QWidget | None = None, detail: str = ""):
        super().__init__(parent)
        self.setObjectName("Chip")
        self.setFixedHeight(28)
        self.text = text
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 2, 4, 2)
        layout.setSpacing(2)
        layout.addWidget(QLabel(text, self))
        # Extra text after the main text, like a Phoneme's Allophones. It isn't part of what `removed` sends.
        if detail:
            detail_label = QLabel(detail, self)
            detail_label.setObjectName("ChipDetail")
            layout.addWidget(detail_label)
        if tooltip:
            self.setToolTip(tooltip)
        remove = Button(icon="x", tooltip=f"Remove {text}", parent=self, icon_size=14)
        remove.setFixedSize(20, 20)
        remove.clicked.connect(lambda: self.removed.emit(self.text))
        layout.addWidget(remove)

class FlowLayout(QLayout):
    """Lays widgets out left to right and wraps them onto new rows, like words in a paragraph."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6):
        super().__init__(parent)
        self._items = []
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._arrange(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._arrange(rect, move=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def clear(self):
        # Remove and delete every widget in the layout.
        while self._items:
            item = self._items.pop()
            if item.widget() is not None:
                item.widget().deleteLater()

    def _arrange(self, rect: QRect, move: bool) -> int:
        # Walk the items, starting a new row whenever the next one won't fit.
        x, y, row_height = rect.x(), rect.y(), 0
        gap = self.spacing()
        for item in self._items:
            hint = item.sizeHint()
            # An item that wraps text, like a card with a long title, needs its height at the width it actually gets.
            if item.hasHeightForWidth():
                hint.setHeight(max(hint.height(), item.heightForWidth(hint.width())))
            if x + hint.width() > rect.right() and row_height > 0:
                x = rect.x()
                y += row_height + gap
                row_height = 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + gap
            row_height = max(row_height, hint.height())
        return y + row_height - rect.y()

class EmptyState(QWidget):
    """A centered message for a page with nothing on it yet."""

    def __init__(self, icon_name: str, title: str, text: str, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        layout = QVBoxLayout(self)
        layout.addStretch()
        badge = Button(icon=icon_name, variant="ghost", parent=self, icon_size=40, icon_color="muted")
        badge.setFixedSize(72, 72)
        badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignHCenter)
        heading = label(title, "cardTitle", self)
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)
        body = label(text, "muted", self)
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.setWordWrap(True)
        body.setMaximumWidth(420)
        layout.addWidget(body, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()

def hline(parent: QWidget | None = None) -> QFrame:
    # A thin divider line.
    line = QFrame(parent)
    line.setFixedHeight(1)
    line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    line.setProperty("card", True)
    return line

class DialogBody(QScrollArea):
    """Holds a dialog's fields and scrolls them up and down once they're taller than `max_height`.

    It asks for the fields' full size, so a dialog with room to spare looks the same as without it.
    Keep the dialog's buttons outside of it so they always show. See `fit_to_screen`.
    """

    def __init__(self, body: QWidget, parent: QWidget | None = None):
        super().__init__(parent)
        self.max_height: int | None = None
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidget(body)
        self._update_scroll_bar()

    def set_max_height(self, height: int | None):
        self.max_height = height
        self._update_scroll_bar()
        self.updateGeometry()

    def is_capped(self) -> bool:
        """Whether the fields are taller than `max_height`, so they scroll."""
        return self.max_height is not None and self._full_size().height() > self.max_height

    def _update_scroll_bar(self):
        # NOTE: with word wrapped labels in the body, QScrollArea scrolls whenever it's shorter than the body's
        # preferred height, even when everything fits at its minimum. So we only let it scroll once it's capped.
        policy = Qt.ScrollBarPolicy.ScrollBarAsNeeded if self.is_capped() else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        if self.verticalScrollBarPolicy() != policy:
            self.setVerticalScrollBarPolicy(policy)

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        # The scroll area already watches the body, but it doesn't pass on size changes, so the dialog wouldn't grow.
        if a0 is self.widget() and a1 is not None and a1.type() == QEvent.Type.LayoutRequest:
            self._update_scroll_bar()
            self.updateGeometry()
        return super().eventFilter(a0, a1)

    def _scroll_bar_width(self) -> int:
        scroll_bar = self.verticalScrollBar()
        return scroll_bar.sizeHint().width() if scroll_bar is not None else 0

    def _full_size(self) -> QSize:
        # The body's size with nothing scrolled.
        body = self.widget()
        if body is None:
            return QSize()
        hint = body.sizeHint()
        # Word wrapped labels can need more height than the hint says at that width.
        if body.hasHeightForWidth():
            hint.setHeight(max(hint.height(), body.heightForWidth(hint.width())))
        return hint

    def sizeHint(self) -> QSize:
        if self.widget() is None:
            return super().sizeHint()
        hint = self._full_size()
        # Past the cap it scrolls, so it needs room for the scroll bar too.
        if self.max_height is not None and hint.height() > self.max_height:
            return QSize(hint.width() + self._scroll_bar_width(), self.max_height)
        return hint

    def minimumSizeHint(self) -> QSize:
        body = self.widget()
        if body is None:
            return super().minimumSizeHint()
        # Leave room for the scroll bar only when it can show, so a dialog that fits keeps its old width.
        minimum = body.minimumSizeHint()
        if not self.is_capped():
            return minimum
        return QSize(minimum.width() + self._scroll_bar_width(), min(minimum.height(), self.max_height or 0))

def available_size(widget: QWidget, margin: int = 32) -> QSize:
    """The room on the screen the widget's parent window is on, minus a margin on each side."""
    parent = widget.parentWidget()
    window = parent.window() if parent is not None else widget
    screen = (window.screen() if window is not None else None) or QGuiApplication.primaryScreen()
    if screen is None:
        return QSize(1280, 800)
    return screen.availableGeometry().size().shrunkBy(QMargins(margin, margin, margin, margin))

def fit_to_screen(dialog: QWidget, body: DialogBody, widen: Callable[[bool], None] | None = None,
                  available: QSize | None = None):
    """Size a dialog so it fits on its screen.

    If it's too tall, it first calls `widen(True)` to try a wider layout, and keeps it if that's shorter and still fits across.
    Whatever's still too tall scrolls inside `body`.
    Pass `available` to fit it into some other size instead of the screen, like in tests.
    """
    available = available if available is not None else available_size(dialog)
    dialog.ensurePolished()

    def measure() -> QSize:
        # The layouts keep old sizes around until the dialog is shown, so we clear them out to measure it now.
        for widget in dialog.findChildren(QWidget):
            widget.updateGeometry()
        for layout in dialog.findChildren(QLayout):
            layout.invalidate()
        return dialog.sizeHint()

    # First, see how big the dialog wants to be with nothing scrolling.
    body.set_max_height(None)
    size = measure()
    # Then try the wide layout, but only keep it if it helps.
    if widen is not None and size.height() > available.height():
        widen(True)
        wide = measure()
        if wide.height() < size.height() and wide.width() <= available.width():
            size = wide
        else:
            widen(False)
            size = measure()
    # Finally, cap the body so the rest of the dialog, like its buttons, always fits on screen.
    rest = size.height() - body.sizeHint().height()
    body.set_max_height(max(available.height() - rest, 0))
    dialog.resize(measure().boundedTo(available))

class WheelGuard(QObject):
    """Leaves the mouse wheel to the page under dropdowns, number boxes, and sliders until you click into them.

    Without it, scrolling a page past one of them turns its value, and you can't tell what it was.
    """

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if not isinstance(a0, QWidget) or a1 is None or not _takes_the_wheel(a0):
            return False
        if a1.type() == QEvent.Type.Polish and a0.focusPolicy() == Qt.FocusPolicy.WheelFocus:
            # Qt focuses a WheelFocus widget before the wheel reaches it, so the wheel alone would never pass by.
            a0.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        elif isinstance(a1, QWheelEvent) and not a0.hasFocus():
            _pass_up(a0, a1)
            # Accepted, so Qt doesn't pass a real wheel up a second time on its own.
            a1.accept()
            return True
        return False

def _pass_up(widget: QWidget, event: QWheelEvent):
    # Hand the wheel to each parent in turn until one takes it, like the page's scroll area.
    # Qt does this itself only for a real wheel, so doing it here works the same for every one.
    position = event.position()
    parent = widget.parentWidget()
    while parent is not None:
        position = QPointF(widget.mapToParent(position.toPoint()))
        moved = QWheelEvent(position, event.globalPosition(), event.pixelDelta(), event.angleDelta(), event.buttons(),
                            event.modifiers(), event.phase(), event.inverted())
        QApplication.sendEvent(parent, moved)
        if moved.isAccepted() or parent.isWindow():
            break
        widget, parent = parent, parent.parentWidget()

def _takes_the_wheel(widget: QWidget) -> bool:
    # Scroll bars are sliders too, but turning them is the scrolling.
    return isinstance(widget, (QComboBox, QAbstractSpinBox, QAbstractSlider)) and not isinstance(widget, QScrollBar)

def guard_wheel(app: QApplication):
    """Give the whole app the WheelGuard, once."""
    if app.findChild(WheelGuard) is None:
        app.installEventFilter(WheelGuard(app))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

__all__ = ["Button", "Card", "Chip", "DialogBody", "EmptyState", "FlowLayout", "PageHeader", "available_size", "fit_to_screen",
           "guard_wheel", "label", "hline", "WheelGuard"]
