# keyboard_editor.py
#
# The Keyboard Layout editor: a keyboard to put a Script's Graphemes on, one modifier layer at a time,
# and the buttons to export it for other systems. It sits on the Scripts page, under the Script it types.

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen
from PyQt6.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QMessageBox, QVBoxLayout,
                             QWidget)

from keyboard import KEY_ROWS, Key, KeyboardLayout, Layer
from keyboard_export import KEYBOARD_FORMATS, KeyboardFormat
from theme import theme
from widgets import Button, Card, label
from writing import Script

# How wide one key is, in pixels, and the gap between keys.
KEY_UNIT = 40
KEY_GAP = 4
# The keys that can't type a Grapheme are drawn too, so the keyboard looks like one.
# Each row lists them as (caption, width in keys) before and after its typing keys.
FRAME_KEYS: tuple[tuple[tuple[tuple[str, float], ...], tuple[tuple[str, float], ...]], ...] = (
    ((), (("Delete", 2.0),)),
    ((("Tab", 1.5),), ()),
    ((("Caps", 1.75),), (("Enter", 2.25),)),
    ((("Shift", 1.25),), (("Shift", 2.75),)),
    ((("Ctrl", 1.5), ("", 1.0), ("Alt", 1.5)), (("AltGr", 1.5), ("", 1.0), ("Ctrl", 1.5))),
)
# Keys that are wider than one key.
KEY_WIDTHS = {"BKSL": 1.5, "SPCE": 7.0}

def _font(script: Script, point_size: int) -> QFont:
    # The Script's font, so Private Use Area Graphemes show. It's the app's own if the Script doesn't pick one.
    font = QFont(script.font) if script.font else QFont()
    font.setPointSize(point_size)
    return font

class KeyCap(QAbstractButton):
    """One key on the drawn keyboard: its US label in the corner and what it types in the middle.

    A key with a Grapheme shows it in the Script's font. One without shows what it types on a US keyboard, faded.
    Keys like Tab and Shift are drawn without a key behind them, and can't be picked.
    """

    def __init__(self, key: Key | None, caption: str, width: float, parent: QWidget | None = None):
        super().__init__(parent)
        self.key = key
        self.caption = caption
        self.output = ""
        self.mapped = False
        self.output_font = QFont()
        self.setFixedSize(QSize(round(width * KEY_UNIT + (width - 1) * KEY_GAP), KEY_UNIT + 8))
        self.setCheckable(key is not None)
        self.setEnabled(key is not None)
        if key is not None:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            if key.iso_only:
                self.setToolTip("Only ISO keyboards have this key, between left Shift and Z")

    def show_output(self, output: str | None, mapped: bool, font: QFont):
        self.output = output or ""
        self.mapped = mapped
        self.output_font = font
        self.update()

    def paintEvent(self, a0: QPaintEvent | None):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self.key is None:
            background, border = theme.color("bg"), theme.color("border")
        elif self.isChecked():
            background, border = theme.color("accent_soft"), theme.color("accent")
        else:
            background = theme.color("hover") if self.underMouse() else theme.color("surface")
            border = theme.color("accent") if self.mapped else theme.color("border")
        painter.setPen(QPen(QColor(border), 1.5 if self.isChecked() or self.mapped else 1))
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(rect, 6, 6)
        # The US label, small in the top-left corner.
        small = QFont(self.font())
        small.setPointSizeF(max(small.pointSizeF() * 0.75, 7))
        painter.setFont(small)
        painter.setPen(QColor(theme.color("muted")))
        painter.drawText(rect.adjusted(5, 3, -4, -3), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, self.caption)
        # Then what it types, in the middle.
        if self.output.strip():
            painter.setFont(self.output_font if self.mapped else self.font())
            painter.setPen(QColor(theme.color("text" if self.mapped else "muted")))
            painter.drawText(rect.adjusted(2, 10, -2, 0), Qt.AlignmentFlag.AlignCenter, self.output)
        painter.end()

    def sizeHint(self) -> QSize:
        return self.size()

class KeyboardLayoutCard(Card):
    """A Script's Keyboard Layout: pick a layer and a key, put a Grapheme on it, and export it."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.script: Script | None = None
        self.layer = Layer.BASE

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        title_row.addWidget(label("KEYBOARD LAYOUT", "section", self))
        self.count = label("0", "badge")
        self.count.setToolTip("How many keys are mapped, on every layer")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Pick a layer and a key, then pick the Grapheme it types. Keys you don't map keep typing "
                       "what they do on a US keyboard, and type nothing with AltGr.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Then the name it's installed under, and the layers.
        name_row = QHBoxLayout()
        name_row.addWidget(label("Name", "muted", self))
        self.name_input = QLineEdit(self)
        self.name_input.setToolTip("The name it shows under once it's installed. Leave it empty to use the Script's name.")
        self.name_input.editingFinished.connect(self._on_name_edited)
        name_row.addWidget(self.name_input, 1)
        name_row.addSpacing(16)
        name_row.addWidget(label("Layer", "muted", self))
        self.layer_group = QButtonGroup(self)
        self.layer_group.setExclusive(True)
        self.layer_buttons: dict[Layer, Button] = {}
        for layer in Layer:
            button = Button(str(layer), parent=self)
            button.setCheckable(True)
            button.setProperty("variant", "nav")
            button.setChecked(layer is self.layer)
            button.clicked.connect(lambda _=False, layer=layer: self.set_layer(layer))
            self.layer_group.addButton(button)
            self.layer_buttons[layer] = button
            name_row.addWidget(button)
        self.content.addLayout(name_row)

        # Now the keyboard, a row at a time.
        self.keyboard = QWidget(self)
        rows = QVBoxLayout(self.keyboard)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(KEY_GAP)
        self.key_group = QButtonGroup(self)
        self.key_group.setExclusive(True)
        self.key_caps: dict[str, KeyCap] = {}
        for keys, (before, after) in zip(KEY_ROWS, FRAME_KEYS):
            row = QHBoxLayout()
            row.setSpacing(KEY_GAP)
            for caption, width in before:
                row.addWidget(KeyCap(None, caption, width, self.keyboard))
            for key in keys:
                cap = KeyCap(key, key.label, KEY_WIDTHS.get(key.name, 1.0), self.keyboard)
                cap.clicked.connect(lambda _=False, key=key: self.pick_key(key))
                self.key_group.addButton(cap)
                self.key_caps[key.name] = cap
                row.addWidget(cap)
            for caption, width in after:
                row.addWidget(KeyCap(None, caption, width, self.keyboard))
            row.addStretch()
            rows.addLayout(row)
        self.content.addWidget(self.keyboard)

        # And what the picked key types.
        picked_row = QHBoxLayout()
        self.picked_label = label("Pick a key", "muted", self)
        picked_row.addWidget(self.picked_label)
        self.grapheme_picker = QComboBox(self)
        self.grapheme_picker.setMinimumWidth(220)
        self.grapheme_picker.activated.connect(self._on_grapheme_picked)
        picked_row.addWidget(self.grapheme_picker, 1)
        self.clear_button = Button("Clear Key", "x", tooltip="Make this key type what it does on a US keyboard again", parent=self)
        self.clear_button.clicked.connect(self.clear_key)
        picked_row.addWidget(self.clear_button)
        self.content.addLayout(picked_row)

        # Last, the exports. Each format gets a button.
        export_row = QHBoxLayout()
        self.export_buttons: dict[str, Button] = {}
        for keyboard_format in KEYBOARD_FORMATS:
            button = Button(f"Export for {keyboard_format.name}", "download", parent=self)
            button.clicked.connect(lambda _=False, f=keyboard_format: self.export(f))
            self.export_buttons[keyboard_format.extension] = button
            export_row.addWidget(button)
        export_row.addStretch()
        self.content.addLayout(export_row)
        theme.changed.connect(self.refresh)

    @property
    def keyboard_layout(self) -> KeyboardLayout | None:
        return self.script.keyboard_layout if self.script is not None else None

    def picked_key(self) -> Key | None:
        cap = self.key_group.checkedButton()
        return cap.key if isinstance(cap, KeyCap) else None

    def set_script(self, script: Script | None):
        # A different Script starts on the base layer with no key picked.
        if script is not self.script:
            self.script = script
            self._uncheck_keys()
            self.set_layer(Layer.BASE)
        self.refresh()

    def set_layer(self, layer: Layer):
        self.layer = Layer(layer)
        self.layer_buttons[self.layer].setChecked(True)
        self.refresh()

    def pick_key(self, key: Key | None):
        if key is None:
            self._uncheck_keys()
        else:
            self.key_caps[key.name].setChecked(True)
        self._fill_picker()

    def _uncheck_keys(self):
        # An exclusive group won't let its last button go, so it's let go of for a moment.
        self.key_group.setExclusive(False)
        for cap in self.key_caps.values():
            cap.setChecked(False)
        self.key_group.setExclusive(True)

    def refresh(self):
        layout = self.keyboard_layout
        if layout is None or self.script is None:
            return
        self.name_input.setText(layout.custom_name)
        self.name_input.setPlaceholderText(self.script.name)
        self.count.setText(str(len(layout)))
        font = _font(self.script, 15)
        for name, cap in self.key_caps.items():
            grapheme = layout.grapheme_at(name, self.layer)
            cap.show_output(layout.output(name, self.layer), grapheme is not None, font)
            cap.setToolTip(f"{grapheme.name}, {grapheme.notation}" if grapheme is not None else
                           ("Only ISO keyboards have this key, between left Shift and Z" if cap.key is not None and cap.key.iso_only else ""))
        for button in self.export_buttons.values():
            button.setEnabled(len(layout) > 0)
        self._fill_picker()

    def _fill_picker(self):
        layout, key = self.keyboard_layout, self.picked_key()
        self.grapheme_picker.blockSignals(True)
        self.grapheme_picker.clear()
        self.grapheme_picker.setEnabled(layout is not None and key is not None)
        self.clear_button.setEnabled(False)
        if layout is None or key is None or self.script is None:
            self.picked_label.setText("Pick a key")
            self.grapheme_picker.blockSignals(False)
            return
        self.picked_label.setText(f"{key.label} on {self.layer}")
        fallback = key.us_output(self.layer)
        self.grapheme_picker.addItem(f"Nothing, so it types {fallback!r}" if fallback and fallback.strip() else
                                     ("Nothing, so it types a space" if fallback else "Nothing"), None)
        for grapheme in self.script:
            self.grapheme_picker.addItem(f"{grapheme.text or ''}    {grapheme.name}  {grapheme.notation}", grapheme.id)
        current = layout.grapheme_at(key, self.layer)
        self.grapheme_picker.setCurrentIndex(max(self.grapheme_picker.findData(current.id), 0) if current is not None else 0)
        self.clear_button.setEnabled(current is not None)
        self.grapheme_picker.blockSignals(False)

    def _on_grapheme_picked(self, index: int):
        layout, key = self.keyboard_layout, self.picked_key()
        if layout is None or key is None or self.script is None or index < 0:
            return
        grapheme_id = self.grapheme_picker.itemData(index)
        grapheme = self.script.get_grapheme(grapheme_id) if grapheme_id is not None else None
        if grapheme is layout.grapheme_at(key, self.layer):
            return
        if grapheme is None:
            layout.unmap(key, self.layer)
        else:
            layout.map(key, self.layer, grapheme)
        self.refresh()
        self.changed.emit()

    def clear_key(self):
        layout, key = self.keyboard_layout, self.picked_key()
        if layout is None or key is None or layout.grapheme_at(key, self.layer) is None:
            return
        layout.unmap(key, self.layer)
        self.refresh()
        self.changed.emit()

    def _on_name_edited(self):
        layout = self.keyboard_layout
        if layout is None or self.name_input.text().strip() == layout.custom_name:
            return
        layout.name = self.name_input.text()
        self.refresh()
        self.changed.emit()

    def export(self, keyboard_format: KeyboardFormat):
        layout = self.keyboard_layout
        if layout is None:
            return
        exported = keyboard_format.export(layout)
        file, _ = QFileDialog.getSaveFileName(self, f"Export for {keyboard_format.name}", exported.file_name,
                                              f"{keyboard_format.name} (*{keyboard_format.extension});;All Files (*)")
        if not file:
            return
        try:
            with open(file, "wb") as f:
                f.write(exported.data)
        except OSError as e:
            QMessageBox.warning(self, "Couldn't Export Keyboard Layout", str(e))
            return
        QMessageBox.information(self, "Keyboard Layout Exported", f"Saved {layout.name} to {file}.\n\n{exported.instructions}")

__all__ = ["KeyCap", "KeyboardLayoutCard"]
