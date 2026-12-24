# ipa_input.py
#
# The text field every IPA input uses, with a palette of IPA symbols to click and optional typing shortcuts (#291).

from collections.abc import Iterable

from PyQt6.QtCore import QEvent, QObject, QPoint, QSettings, Qt
from PyQt6.QtGui import QAction, QGuiApplication, QKeyEvent
from PyQt6.QtWidgets import (QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QPushButton, QTabWidget,
                             QVBoxLayout, QWidget)

from icons import bind_icon
from ipa_symbols import SECTIONS, SYMBOLS, EscapeTyper, describe
from widgets import Button, FlowLayout, label

RECENT_COUNT = 16
SYMBOL_SIZE = 32

class IpaSettings:
    """The app preferences for typing IPA: whether typing shortcuts are on, and the recently used symbols.

    They're kept with the app's other settings, like the theme, not in the Project.
    """

    def __init__(self, settings: QSettings | None = None):
        self._settings = settings

    @property
    def settings(self) -> QSettings:
        # Made the first time it's needed, so tests can swap in their own with `use` first.
        if self._settings is None:
            self._settings = QSettings("Wordweaver", "Wordweaver")
        return self._settings

    def use(self, settings: QSettings):
        self._settings = settings

    @property
    def shortcuts(self) -> bool:
        value = self.settings.value("ipa/shortcuts", False)
        # QSettings gives back strings from some formats, like ini files.
        return value is True or str(value).lower() == "true"

    @shortcuts.setter
    def shortcuts(self, on: bool):
        self.settings.setValue("ipa/shortcuts", bool(on))

    @property
    def recent(self) -> list[str]:
        value = self.settings.value("ipa/recent", [])
        if isinstance(value, str):
            value = [value] if value else []
        return [str(symbol) for symbol in (value or [])][:RECENT_COUNT]

    def add_recent(self, symbol: str):
        """Put a symbol at the front of the recently used ones."""
        recent = [symbol] + [s for s in self.recent if s != symbol]
        self.settings.setValue("ipa/recent", recent[:RECENT_COUNT])

# There's one set of IPA preferences for the whole app.
ipa_settings = IpaSettings()

def find_inventory(widget: QWidget) -> list[str]:
    """The Phonemes of the Language a field is for, found on the field or the closest widget around it that has one.

    Pages and dialogs keep their Language as `language`, and the borrowing and Sound Change dialogs as `borrower` or `daughter`.
    """
    current: QWidget | None = widget
    while current is not None:
        for name in ("language", "borrower", "daughter"):
            language = getattr(current, name, None)
            inventory = getattr(language, "inventory", None)
            if inventory is not None:
                return list(inventory.symbols)
        current = current.parentWidget()
    return []

def _qt_length(text: str) -> int:
    # Qt counts in UTF-16, where a symbol outside the BMP, like 𝼆, is two characters long. It's one to Python.
    return len(text.encode("utf-16-le", "surrogatepass")) // 2

def _from_qt(text: str, position: int) -> int:
    """Turn a position in a field's text, like its cursor's, into an index into the Python string."""
    return len(text.encode("utf-16-le", "surrogatepass")[:2 * position].decode("utf-16-le", "surrogatepass"))

class SymbolButton(QPushButton):
    """One symbol to click in the palette."""

    def __init__(self, symbol: str, text: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("Phoneme")
        self.symbol = symbol
        self.setMinimumSize(SYMBOL_SIZE, SYMBOL_SIZE)
        self.setFixedHeight(SYMBOL_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Clicking it mustn't take the focus away from the field.
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(describe(symbol))

class IpaPalette(QFrame):
    """A small window of IPA symbols that inserts the one you click into a field, at its cursor.

    It shows the Language's Phonemes first, then the ones you used recently, then the whole IPA in tabs.
    It closes after one symbol, or stays open while it's pinned. Each window has one, shared by its IPA fields.
    """

    def __init__(self, parent: QWidget):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setObjectName("IpaPalette")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.target: QLineEdit | None = None
        self.inventory_buttons: list[SymbolButton] = []
        self.recent_buttons: list[SymbolButton] = []
        self.buttons: dict[str, SymbolButton] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(6)

        # First, the Language's own Phonemes, with the pin and close buttons on the right.
        top = QHBoxLayout()
        top.addWidget(label("PHONEMES", "section", self))
        top.addStretch()
        self.pin = Button(icon="pin", variant="tool", tooltip="Keep the palette open while you type", parent=self, icon_size=16)
        self.pin.setCheckable(True)
        self.pin.setFixedSize(28, 28)
        self.pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        top.addWidget(self.pin)
        close = Button(icon="x", variant="ghost", tooltip="Close", parent=self, icon_size=16)
        close.setFixedSize(28, 28)
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.clicked.connect(self.hide)
        top.addWidget(close)
        layout.addLayout(top)
        self.inventory_row, self.inventory_layout = self._row()
        layout.addWidget(self.inventory_row)
        self.no_inventory = label("No Phonemes yet. Add them on the Phonology page.", "muted", self)
        layout.addWidget(self.no_inventory)

        # Then the ones you've used lately.
        self.recent_title = label("RECENT", "section", self)
        layout.addWidget(self.recent_title)
        self.recent_row, self.recent_layout = self._row()
        layout.addWidget(self.recent_row)

        # Then every IPA symbol, a tab for each part of the chart.
        self.tabs = QTabWidget(self)
        self.tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        tab_bar = self.tabs.tabBar()
        if tab_bar is not None:
            tab_bar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for title, groups in SECTIONS:
            self.tabs.addTab(self._section(groups), title)
        layout.addWidget(self.tabs)

        # Last, the switch for typing shortcuts.
        self.shortcuts = QCheckBox("Typing shortcuts, like \\? for ʔ and \\@ for ə", self)
        self.shortcuts.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.shortcuts.setToolTip("Type a backslash and an X-SAMPA or Z-SAMPA code to get an IPA symbol. "
                                  "If the code has a backslash, type two in front instead, so ?\\ is \\\\?.\n"
                                  "Hover over a symbol to see its shortcut.")
        self.shortcuts.toggled.connect(self._set_shortcuts)
        layout.addWidget(self.shortcuts)
        self.setFixedWidth(600)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    @classmethod
    def for_field(cls, field: QLineEdit) -> "IpaPalette":
        """The palette of the window a field is in, made the first time a field there asks for it."""
        window = field.window() or field
        palette = window.findChild(IpaPalette, options=Qt.FindChildOption.FindDirectChildrenOnly)
        if palette is None:
            palette = IpaPalette(window)
        return palette

    def _row(self) -> tuple[QWidget, FlowLayout]:
        row = QWidget(self)
        flow = FlowLayout(row, spacing=4)
        return row, flow

    def _section(self, groups) -> QWidget:
        page = QWidget(self)
        grid = QGridLayout(page)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        for i, (name, symbols) in enumerate(groups):
            title = label(name, "axis", page)
            grid.addWidget(title, i, 0, Qt.AlignmentFlag.AlignTop)
            row = QWidget(page)
            flow = FlowLayout(row, spacing=4)
            for item in symbols:
                button = self._button(item.symbol, item.label, row)
                self.buttons.setdefault(item.symbol, button)
                flow.addWidget(button)
            grid.addWidget(row, i, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(len(groups), 1)
        return page

    def _button(self, symbol: str, text: str, parent: QWidget) -> SymbolButton:
        button = SymbolButton(symbol, text, parent)
        button.clicked.connect(lambda: self.insert(symbol))
        return button

    def _fill(self, flow: FlowLayout, row: QWidget, symbols: Iterable[str]) -> list[SymbolButton]:
        flow.clear()
        buttons = []
        for symbol in symbols:
            item = SYMBOLS.get(symbol)
            button = self._button(symbol, item.label if item is not None else symbol, row)
            flow.addWidget(button)
            buttons.append(button)
        row.setVisible(bool(buttons))
        return buttons

    def refresh(self):
        """Show the target field's Phonemes and the recently used symbols."""
        inventory = find_inventory(self.target) if self.target is not None else []
        self.inventory_buttons = self._fill(self.inventory_layout, self.inventory_row, inventory)
        self.no_inventory.setVisible(not inventory)
        self.recent_buttons = self._fill(self.recent_layout, self.recent_row, ipa_settings.recent)
        self.recent_title.setVisible(bool(self.recent_buttons))
        self.shortcuts.blockSignals(True)
        self.shortcuts.setChecked(ipa_settings.shortcuts)
        self.shortcuts.blockSignals(False)

    def open_for(self, field: QLineEdit):
        """Show the palette under a field, or over it if there isn't room below."""
        self.target = field
        self.refresh()
        self.adjustSize()
        below = field.mapToGlobal(QPoint(0, field.height() + 4))
        screen = field.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            room = screen.availableGeometry()
            x = max(room.left(), min(below.x(), room.right() - self.width()))
            y = below.y()
            if y + self.height() > room.bottom():
                y = max(room.top(), field.mapToGlobal(QPoint(0, 0)).y() - self.height() - 4)
            below = QPoint(x, y)
        self.move(below)
        self.show()
        self.raise_()
        field.setFocus()

    def retarget(self, field: QLineEdit):
        """Send symbols to another field in the same window, like when you click into it while the palette is pinned."""
        if field is not self.target:
            self.target = field
            if self.isVisible():
                self.refresh()

    def insert(self, symbol: str):
        """Put a symbol into the field at its cursor, replacing what's selected, and keep typing there."""
        field = self.target
        if field is None:
            return
        try:
            field.insert(symbol)
            field.setFocus()
        except RuntimeError:
            # The field was deleted, like when its dialog closed.
            self.target = None
            self.hide()
            return
        ipa_settings.add_recent(symbol)
        if self.pin.isChecked():
            self.recent_buttons = self._fill(self.recent_layout, self.recent_row, ipa_settings.recent)
            self.recent_title.setVisible(True)
        else:
            self.hide()

    def _set_shortcuts(self, on: bool):
        ipa_settings.shortcuts = on
        if self.target is not None:
            self.target.setFocus()

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        # Clicking anywhere but the palette or its field closes it, unless it's pinned.
        if (a1 is not None and a1.type() == QEvent.Type.MouseButtonPress and self.isVisible() and not self.pin.isChecked()
                and isinstance(a0, QWidget) and a0.window() is not self):
            target = self.target
            if target is None or (a0 is not target and not target.isAncestorOf(a0)):  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
                self.hide()
        return False

class IpaInput(QObject):
    """Gives a line edit the palette button and the typing shortcuts. IpaLineEdit uses it, and so can any QLineEdit."""

    def __init__(self, field: QLineEdit):
        super().__init__(field)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.field = field
        self.typer = EscapeTyper()
        self._text = field.text()
        # The text of the key being pressed, so we only convert what's typed, not what Undo or Paste puts back.
        self._key = ""
        self._converting = False
        self.action = QAction(field)
        bind_icon(self.action, "omega", "muted", size=16)
        self.action.setToolTip("Insert an IPA symbol")
        self.action.triggered.connect(self.toggle_palette)
        field.addAction(self.action, QLineEdit.ActionPosition.TrailingPosition)
        field.textEdited.connect(self._edited)
        field.textChanged.connect(self._changed)
        field.installEventFilter(self)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def palette(self) -> IpaPalette:
        return IpaPalette.for_field(self.field)

    def toggle_palette(self):
        palette = self.palette()
        if palette.isVisible() and palette.target is self.field:
            palette.hide()
        else:
            palette.open_for(self.field)

    def _changed(self, text: str):
        # Read the field rather than `text`: when we swap in a symbol, the signal for what was typed comes after it, with the old text.
        if not self._converting:
            self._text = self.field.text()

    def _edited(self, text: str):
        # Only a single typed character can finish a shortcut, so pasting, deleting, or undoing leaves the text alone.
        old, self._text = self._text, text
        if self._converting:
            return
        key, self._key = self._key, ""
        cursor = _from_qt(text, self.field.cursorPosition())
        if not ipa_settings.shortcuts or len(text) != len(old) + 1 or len(key) != 1 or text[cursor - 1:cursor] != key:
            self.typer.reset()
            return
        change = self.typer.typed(text, cursor)
        if change is None:
            return
        start, end, replacement = change
        # Swap it in through the field, so Undo turns the symbol back into what you typed.
        self._converting = True
        try:
            self.field.setSelection(_qt_length(text[:start]), _qt_length(text[start:end]))
            self.field.insert(replacement)
        finally:
            self._converting = False
        self._text = self.field.text()

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if a0 is self.field and a1 is not None:
            if a1.type() == QEvent.Type.KeyPress and isinstance(a1, QKeyEvent):
                self._key = a1.text()
            if a1.type() == QEvent.Type.FocusIn:
                # A pinned palette follows you to the next IPA field in the window.
                palette = self.field.window().findChild(IpaPalette, options=Qt.FindChildOption.FindDirectChildrenOnly)
                if palette is not None and palette.isVisible():
                    palette.retarget(self.field)
            elif a1.type() == QEvent.Type.KeyPress and isinstance(a1, QKeyEvent) and a1.key() == Qt.Key.Key_Escape:
                # Escape closes the palette first, before it closes the dialog.
                palette = self.field.window().findChild(IpaPalette, options=Qt.FindChildOption.FindDirectChildrenOnly)
                if palette is not None and palette.isVisible():
                    palette.hide()
                    return True
        return False

class IpaLineEdit(QLineEdit):
    """A text field for IPA, like a Form: the IPA font, a button that opens the symbol palette, and typing shortcuts when they're on.

    The palette shows the Phonemes of the Language the field is for, found from the widgets around it (see `find_inventory`).
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("IpaInput")
        self.ipa = IpaInput(self)

__all__ = ["IpaLineEdit", "IpaInput", "IpaPalette", "IpaSettings", "SymbolButton", "find_inventory", "ipa_settings"]
