# keyboard_editor.py
#
# The Keyboard Layout editor: a keyboard to put a Script's Graphemes on, one modifier layer at a time,
# and the buttons to export it for other systems. It sits on the Scripts page, under the Script it types.

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen, QShowEvent
from PyQt6.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QMessageBox, QVBoxLayout,
                             QWidget)

from keyboard import KEY_ROWS, KEYS, Key, KeyboardLayout, Layer
from keyboard_export import KEYBOARD_FORMATS, KeyboardFormat
from keyboard_suggestion import fill_suggested
from orthography import WritingSystemType
from script_fonts import script_fonts, set_text_font
from script_text import ScriptWriter, TextLayout, WrittenText
from theme import theme
from widgets import Button, Card, label
from writing import Script

if TYPE_CHECKING:
    from orthography import Orthography
    from wordweaver_project import Language, Project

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
# How many Graphemes a Keyboard Layout can type without dead keys: every key on every layer.
KEY_SPOTS = len(KEYS) * len(Layer)

def _font(script: Script, point_size: int) -> QFont:
    # The Script's font, so Private Use Area Graphemes show. It's the app's own if the Script doesn't pick one.
    font = QFont(script.font) if script.font else QFont()
    font.setPointSize(point_size)
    return font

class KeyCap(QAbstractButton):
    """One key on the drawn keyboard: its US label in the corner and what it types in the middle.

    A key with a Grapheme shows it in the Script's font, or drawn from its Glyph if it has one (#133).
    One without shows what it types on a US keyboard, faded.
    A dead key has a dot in its top-right corner. Keys like Tab and Shift are drawn without a key behind them, and can't be picked.
    """

    def __init__(self, key: Key | None, caption: str, width: float, parent: QWidget | None = None):
        super().__init__(parent)
        self.key = key
        self.caption = caption
        self.output = ""
        self.mapped = False
        self.dead = False
        self.output_font = QFont()
        # What a mapped key types, written with the Script's Glyphs, if any of them are drawn.
        self.written: WrittenText | None = None
        self.setFixedSize(QSize(round(width * KEY_UNIT + (width - 1) * KEY_GAP), KEY_UNIT + 8))
        self.setCheckable(key is not None)
        self.setEnabled(key is not None)
        if key is not None:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            if key.iso_only:
                self.setToolTip("Only ISO keyboards have this key, between left Shift and Z")

    def show_output(self, output: str | None, mapped: bool, font: QFont, dead: bool = False, written: WrittenText | None = None):
        self.output = output or ""
        self.mapped = mapped
        self.dead = dead
        self.output_font = font
        self.written = written if mapped and written is not None and written.has_glyphs else None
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
        if self.dead:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.color("accent")))
            painter.drawEllipse(QRectF(rect.right() - 10, rect.top() + 5, 5, 5))
        # Then what it types, in the middle.
        if self.written is not None:
            TextLayout((self.written,), self.output_font).paint(
                painter, rect.adjusted(2, 10, -2, 0), QColor(theme.color("text")), Qt.AlignmentFlag.AlignCenter)
        elif self.output.strip():
            painter.setFont(self.output_font if self.mapped else self.font())
            painter.setPen(QColor(theme.color("text" if self.mapped else "muted")))
            painter.drawText(rect.adjusted(2, 10, -2, 0), Qt.AlignmentFlag.AlignCenter, self.output)
        painter.end()

    def sizeHint(self) -> QSize:
        return self.size()

class KeyboardLayoutCard(Card):
    """A Script's Keyboard Layout: pick a layer and a key, put a Grapheme on it, and export it.

    A picked key can be made a dead key. Then Following Keys turns the keyboard into what each key types right after it,
    until Done turns it back. Suggest Layout fills in the free keys from one of the Orthographies that write with the Script.
    """

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Open Input Method was clicked, for this Language and logography.
    open_input_method = pyqtSignal(object, object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.script: Script | None = None
        # The Project, to find the Orthographies a suggestion can come from.
        self.project: "Project | None" = None
        self.layer = Layer.BASE
        # The dead key whose following keys the keyboard shows, or None when it shows what keys type on their own.
        self.dead_spot: tuple[Key, Layer] | None = None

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
        # A logography has far more Logograms than there are keys, so it says what types them instead,
        # with a button to its input method when it has one (#309).
        self.input_method_banner = QWidget(self)
        input_row = QHBoxLayout(self.input_method_banner)
        input_row.setContentsMargins(0, 0, 0, 0)
        self.input_method_note = label("", "muted", self.input_method_banner)
        self.input_method_note.setWordWrap(True)
        input_row.addWidget(self.input_method_note, 1)
        self.input_method_button = Button("Open Input Method", "languages", tooltip="Go to the readings of its Logograms, and their exports",
                                          parent=self.input_method_banner)
        self.input_method_button.clicked.connect(self._open_input_method)
        input_row.addWidget(self.input_method_button)
        self.input_method_banner.setVisible(False)
        self.content.addWidget(self.input_method_banner)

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

        # A suggested start, from an Orthography that writes with the Script, or from the Graphemes alone.
        suggest_row = QHBoxLayout()
        suggest_row.addWidget(label("Suggest from", "muted", self))
        self.orthography_picker = QComboBox(self)
        self.orthography_picker.setToolTip("The Orthography whose Spelling Rules and Lexicon spellings the suggestion goes by")
        # What the user picked, kept while the list is filled again. None means they haven't picked, so it's the first one.
        self.suggest_choice: object = None
        self.orthography_picker.activated.connect(lambda _: setattr(self, "suggest_choice", self.orthography_picker.currentData()))
        suggest_row.addWidget(self.orthography_picker, 1)
        self.suggest_button = Button("Suggest Layout", "wand-sparkles", parent=self,
                                     tooltip="Put each Grapheme on the key it looks or sounds like, with the most common ones "
                                             "on the base layer. Keys you've mapped are kept unless you say to replace them.")
        self.suggest_button.clicked.connect(self.suggest)
        suggest_row.addWidget(self.suggest_button)
        self.content.addLayout(suggest_row)
        self.suggest_status = label("", "muted", self)
        self.suggest_status.setWordWrap(True)
        self.suggest_status.setVisible(False)
        self.content.addWidget(self.suggest_status)

        # While a dead key's following keys are shown, a line says so, with a button to go back.
        self.dead_banner = QWidget(self)
        banner_row = QHBoxLayout(self.dead_banner)
        banner_row.setContentsMargins(0, 0, 0, 0)
        self.dead_label = label("", "muted", self.dead_banner)
        self.dead_label.setWordWrap(True)
        banner_row.addWidget(self.dead_label, 1)
        self.done_button = Button("Done", "check", tooltip="Go back to what keys type on their own", parent=self.dead_banner)
        self.done_button.clicked.connect(self.stop_following_keys)
        banner_row.addWidget(self.done_button)
        self.dead_banner.setVisible(False)
        self.content.addWidget(self.dead_banner)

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
        self.dead_button = Button("Dead Key", parent=self)
        self.dead_button.setCheckable(True)
        # Like the layer buttons, so it shows when it's on.
        self.dead_button.setProperty("variant", "nav")
        self.dead_button.setToolTip("A dead key types nothing at first. The key after it types something else, "
                                    "or, if it has nothing set, both keys type what they usually do.")
        self.dead_button.clicked.connect(self._on_dead_toggled)
        picked_row.addWidget(self.dead_button)
        self.following_button = Button("Following Keys", "keyboard", tooltip="Set what keys type right after this dead key", parent=self)
        self.following_button.clicked.connect(self.show_following_keys)
        picked_row.addWidget(self.following_button)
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

    def showEvent(self, a0: QShowEvent | None):
        # Orthographies can change on their own page, so the ones to suggest from are looked up again each time it shows.
        super().showEvent(a0)
        self.refresh()

    def set_project(self, project: "Project | None"):
        self.project = project
        self.refresh()

    def set_script(self, script: Script | None):
        # A different Script starts on the base layer with no key picked.
        if script is not self.script:
            self.script = script
            self.suggest_status.setVisible(False)
            self.suggest_choice = None
            self.dead_spot = None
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

    def show_following_keys(self):
        """Show what each key types right after the picked dead key, so they can be set."""
        layout, key = self.keyboard_layout, self.picked_key()
        if layout is None or key is None or not layout.is_dead(key, self.layer):
            return
        self.dead_spot = (key, self.layer)
        self._uncheck_keys()
        self.refresh()

    def stop_following_keys(self):
        """Go back to what keys type on their own, with the dead key picked again."""
        spot, self.dead_spot = self.dead_spot, None
        if spot is not None:
            self.key_caps[spot[0].name].setChecked(True)
            self.set_layer(spot[1])
        self.refresh()

    def logographies(self) -> list[tuple["Language", "Orthography"]]:
        """The logographies written with the Script that have an input method, as (Language, Orthography)."""
        from logogram_readings import has_input_method
        if self.project is None or self.script is None:
            return []
        return [(language, orthography) for language in self.project.languages for orthography in language.orthographies.using(self.script)
                if has_input_method(orthography)]

    def _open_input_method(self):
        found = self.logographies()
        if found:
            self.open_input_method.emit(*found[0])

    def refresh(self):
        layout = self.keyboard_layout
        if layout is None or self.script is None:
            return
        # A dead key that stopped being one, like when its Grapheme was removed, has no following keys to show.
        if self.dead_spot is not None and not layout.is_dead(*self.dead_spot):
            self.dead_spot = None
        self.name_input.setText(layout.custom_name)
        self.name_input.setPlaceholderText(self.script.name)
        self.count.setText(str(len(layout)))
        font = _font(self.script, 15)
        # Drawn Graphemes show their Glyphs on the keys.
        writer = ScriptWriter(self.project.glyphs if self.project is not None else None)
        dead = layout.dead_key(*self.dead_spot) if self.dead_spot is not None else None
        self.dead_banner.setVisible(dead is not None)
        if dead is not None:
            self.dead_label.setText(f"Showing what keys type after the dead key {dead.key.label} on {dead.layer}. "
                                    "Pick a key and what it types after it.")
        for name, cap in self.key_caps.items():
            if dead is not None:
                result = dead.result(name, self.layer)
                output = result.text if result is not None else layout.output(name, self.layer)
                cap.show_output(output, result is not None, font, (cap.key, self.layer) == self.dead_spot,
                                writer.write(output, self.script) if output else None)
                cap.setToolTip(f"After the dead key: {result.name}, {result.notation}" if result is not None else "")
                continue
            grapheme = layout.grapheme_at(name, self.layer)
            is_dead = layout.is_dead(name, self.layer)
            output = layout.output(name, self.layer)
            cap.show_output(output, grapheme is not None, font, is_dead, writer.write(output, self.script) if output else None)
            tip = f"{grapheme.name}, {grapheme.notation}" if grapheme is not None else \
                ("Only ISO keyboards have this key, between left Shift and Z" if cap.key is not None and cap.key.iso_only else "")
            cap.setToolTip(f"{tip} (dead key)".strip() if is_dead else tip)
        for button in self.export_buttons.values():
            button.setEnabled(len(layout) > 0 or bool(layout.dead_keys()))
        self.suggest_button.setEnabled(len(self.script) > 0 and dead is None)
        note = self.input_method_text()
        self.input_method_note.setText(note)
        self.input_method_note.setVisible(bool(note))
        self.input_method_banner.setVisible(bool(note))
        self.input_method_button.setVisible(bool(self.logographies()))
        self._fill_orthography_picker()
        self._fill_picker()

    def input_method_text(self) -> str:
        """What the card says when the Script has more to type than a keyboard has keys, like a logography, or "" if it doesn't."""
        if self.script is None:
            return ""
        logographies = [o.name for _, o in self.suggestion_sources() if o.writing_system_type is WritingSystemType.LOGOGRAPHY]
        count = len(self.script)
        if not logographies and count <= KEY_SPOTS:
            return ""
        what = (f"{', '.join(logographies)} {'is a logography' if len(logographies) == 1 else 'are logographies'}" if logographies
                else f"{self.script.name} has {count} Graphemes")
        open_it = " Open Input Method to set their readings and export it for other apps." if self.logographies() else ""
        return (f"{what}, and a Keyboard Layout only has {KEY_SPOTS} keys across its layers. A logography is typed with an input method, "
                f"which finds a Logogram by its reading.{open_it} Use this layout for what you type often, like punctuation, and export the font "
                "so the Logograms show.")

    def suggestion_sources(self) -> list[tuple["Language", "Orthography"]]:
        """The Orthographies that write with the Script, each with its Language, primary ones first."""
        if self.project is None or self.script is None:
            return []
        return [(language, o) for language in self.project.languages for o in language.orthographies.by_primary() if o.script is self.script]

    def _fill_orthography_picker(self):
        # Keep what the user picked if it's still there. Otherwise the first one is picked, which is the primary Orthography if there is one.
        picked = self.suggest_choice
        self.orthography_picker.blockSignals(True)
        self.orthography_picker.clear()
        for language, orthography in self.suggestion_sources():
            self.orthography_picker.addItem(f"{orthography.name} ({language.name})", (language.id, orthography.id))
        self.orthography_picker.addItem("The Graphemes alone", "graphemes")
        index = self.orthography_picker.findData(picked) if picked is not None else 0
        self.orthography_picker.setCurrentIndex(max(index, 0))
        self.orthography_picker.blockSignals(False)

    def ask_keep_or_replace(self) -> str | None:
        """Ask what to do with the keys already mapped: "keep" them, "replace" them, or None to cancel."""
        box = QMessageBox(QMessageBox.Icon.Question, "Suggest Layout",
                          "This Keyboard Layout already has keys. Keep them and fill in the free keys, "
                          "or replace every key, and dead key, with the suggestion?", parent=self)
        keep = box.addButton("Keep My Keys", QMessageBox.ButtonRole.AcceptRole)
        replace = box.addButton("Replace All", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(keep)
        box.exec()
        clicked = box.clickedButton()
        return "keep" if clicked is keep else "replace" if clicked is replace else None

    def suggest(self):
        """Fill in the layout with a suggestion from the picked Orthography, asking first if keys are already mapped."""
        layout = self.keyboard_layout
        if layout is None or self.script is None:
            return
        replace = False
        if len(layout) > 0 or layout.dead_keys():
            answer = self.ask_keep_or_replace()
            if answer is None:
                return
            replace = answer == "replace"
        source = next(((language, o) for language, o in self.suggestion_sources()
                       if (language.id, o.id) == self.orthography_picker.currentData()), None)
        if source is not None:
            language, orthography = source
            suggestion = language.suggest_keyboard_layout(orthography, replace)
        else:
            suggestion = fill_suggested(layout, replace=replace)
        if len(suggestion) == 0 and not suggestion.unplaced:
            status = "Every Grapheme already has a key."
        else:
            status = f"Suggested {len(suggestion)} {'key' if len(suggestion) == 1 else 'keys'}."
        if suggestion.unplaced:
            names = ", ".join(g.name for g in suggestion.unplaced)
            status += f" There wasn't room for {len(suggestion.unplaced)} more: {names}."
        self.suggest_status.setText(status)
        self.suggest_status.setVisible(True)
        self.refresh()
        self.changed.emit()

    def _fill_picker(self):
        layout, key = self.keyboard_layout, self.picked_key()
        self.grapheme_picker.blockSignals(True)
        self.grapheme_picker.clear()
        self.grapheme_picker.setEnabled(layout is not None and key is not None)
        self.clear_button.setEnabled(False)
        following = self.dead_spot is not None
        self.dead_button.setVisible(not following)
        self.following_button.setVisible(not following)
        self.dead_button.setEnabled(False)
        self.dead_button.setChecked(False)
        self.following_button.setEnabled(False)
        if layout is None or key is None or self.script is None:
            self.picked_label.setText("Pick a key")
            self.grapheme_picker.blockSignals(False)
            return
        if self.dead_spot is not None:
            self._fill_following_picker(layout, key)
            self.grapheme_picker.blockSignals(False)
            return
        is_dead = layout.is_dead(key, self.layer)
        self.dead_button.setChecked(is_dead)
        self.dead_button.setEnabled(is_dead or bool(layout.output(key, self.layer)))
        self.following_button.setEnabled(is_dead)
        self.picked_label.setText(f"{key.label} on {self.layer}")
        fallback = key.us_output(self.layer)
        self.grapheme_picker.addItem(f"Nothing, so it types {fallback!r}" if fallback and fallback.strip() else
                                     ("Nothing, so it types a space" if fallback else "Nothing"), None)
        # A combo box can only show text, so drawn Graphemes come from the Glyphs loaded as a font.
        set_text_font(self.grapheme_picker, script_fonts.with_glyphs(QFont(self.grapheme_picker.font()), self.project.glyphs if self.project is not None else None, self.script))
        for grapheme in self.script:
            self.grapheme_picker.addItem(f"{grapheme.text or ''}    {grapheme.name}  {grapheme.notation}", grapheme.id)
        current = layout.grapheme_at(key, self.layer)
        self.grapheme_picker.setCurrentIndex(max(self.grapheme_picker.findData(current.id), 0) if current is not None else 0)
        self.clear_button.setEnabled(current is not None)
        self.grapheme_picker.blockSignals(False)

    def _fill_following_picker(self, layout: KeyboardLayout, key: Key):
        # What a following key types after the dead key: nothing set, so both type their own, or a Grapheme.
        assert self.script is not None and self.dead_spot is not None
        self.picked_label.setText(f"After {self.dead_spot[0].label}, {key.label} on {self.layer}")
        follower = layout.output(key, self.layer)

        def describe(spot_key: Key, layer: Layer) -> str:
            # A Grapheme by its name, since its character may not show in the list's font, and anything else as it is.
            grapheme = layout.grapheme_at(spot_key, layer)
            return grapheme.name if grapheme is not None else repr(layout.output(spot_key, layer) or "")
        self.grapheme_picker.addItem(f"Nothing, so it types {describe(*self.dead_spot)}, then {describe(key, self.layer)}"
                                     if follower else "Nothing", None)
        for grapheme in self.script:
            self.grapheme_picker.addItem(f"{grapheme.text or ''}    {grapheme.name}  {grapheme.notation}", grapheme.id)
        dead = layout.dead_key(*self.dead_spot)
        current = dead.result(key, self.layer) if dead is not None else None
        self.grapheme_picker.setCurrentIndex(max(self.grapheme_picker.findData(current.id), 0) if current is not None else 0)
        # A key that types nothing can't be pressed after a dead key in any format.
        self.grapheme_picker.setEnabled(bool(follower) or current is not None)
        self.grapheme_picker.setToolTip("" if follower else "This key types nothing on this layer, so it can't follow a dead key")
        self.clear_button.setEnabled(current is not None)

    def _on_dead_toggled(self, checked: bool):
        layout, key = self.keyboard_layout, self.picked_key()
        if layout is None or key is None or layout.is_dead(key, self.layer) == checked:
            return
        try:
            layout.set_dead(key, self.layer, checked)
        except ValueError as e:
            QMessageBox.warning(self, "Couldn't Make a Dead Key", str(e))
        self.refresh()
        self.changed.emit()

    def _on_grapheme_picked(self, index: int):
        layout, key = self.keyboard_layout, self.picked_key()
        if layout is None or key is None or self.script is None or index < 0:
            return
        grapheme_id = self.grapheme_picker.itemData(index)
        grapheme = self.script.get_grapheme(grapheme_id) if grapheme_id is not None else None
        if self.dead_spot is not None:
            dead = layout.dead_key(*self.dead_spot)
            if dead is None or grapheme is dead.result(key, self.layer):
                return
            layout.set_dead_result(*self.dead_spot, key, self.layer, grapheme)
            self.refresh()
            self.changed.emit()
            return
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
        if layout is None or key is None:
            return
        if self.dead_spot is not None:
            dead = layout.dead_key(*self.dead_spot)
            if dead is None or dead.result(key, self.layer) is None:
                return
            layout.set_dead_result(*self.dead_spot, key, self.layer, None)
            self.refresh()
            self.changed.emit()
            return
        if layout.grapheme_at(key, self.layer) is None:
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
        # Files that go with it, like Linux's dead keys, are saved next to it.
        extra_files = [(Path(file).with_name(name), data) for name, data in exported.extra_files]
        try:
            with open(file, "wb") as f:
                f.write(exported.data)
            for extra_file, data in extra_files:
                extra_file.write_bytes(data)
        except OSError as e:
            QMessageBox.warning(self, "Couldn't Export Keyboard Layout", str(e))
            return
        saved = f"Saved {layout.name} to {file}" + "".join(f", and {extra_file.name} next to it" for extra_file, _ in extra_files) + "."
        warnings = ("\n\nSome of it can't be exported for this system:\n" + "\n".join(f"• {w}" for w in exported.warnings)
                    if exported.warnings else "")
        QMessageBox.information(self, "Keyboard Layout Exported", f"{saved}{warnings}\n\n{exported.instructions}")

__all__ = ["KeyCap", "KeyboardLayoutCard"]
