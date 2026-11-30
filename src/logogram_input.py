# logogram_input.py
#
# The in-app input method for a logography (#309): in a text field written in a logography, typing a reading shows a popup
# of the Logograms it could be, and Space or 1 to 9 puts one in. It follows the IPA palette's popup (ipa_input.py).
# The readings, ranking and composing keys are in logogram_readings.py, so this is only the Qt side.

from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QFont, QGuiApplication, QKeyEvent
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from glyphs import Glyphs
from icons import bind_icon
from logogram_readings import PICK_KEYS, Candidate, Composition, ReadingIndex, has_input_method, is_reading_letter
from orthography import Orthography
from script_fonts import script_fonts
from scripts_page import script_font
from widgets import label
from wordweaver_project import Language

# The size Logograms are shown at in the popup.
CANDIDATE_POINT_SIZE = 20

@dataclass(frozen=True)
class InputContext:
    """What a field is written in: the Language, the logography, and the Project's Glyphs to show the Logograms with."""
    language: Language
    orthography: Orthography
    glyphs: Glyphs | None = None

def describe(candidate: Candidate) -> str:
    """What the popup says about a candidate: its first Gloss and Form, and the reading that matched if it's not one of those."""
    entry = candidate.logogram.entry
    gloss = entry.glosses[0] if entry.glosses else ""
    form = "" if entry.is_unfinished else f"/{entry.form}/"
    return "  ".join(part for part in (gloss, form, f"· {candidate.reading.key}") if part)

class CandidatePopup(QFrame):
    """The list of candidates for what's being typed, numbered 1 to 9, under the field's cursor. It never takes the focus."""

    def __init__(self, parent: QWidget):
        super().__init__(parent, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setObjectName("CandidatePopup")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(2)
        self.reading = label("", "muted", self)
        layout.addWidget(self.reading)
        self.rows: list[tuple[QWidget, QLabel, QLabel, QLabel]] = []
        for number in range(1, PICK_KEYS + 1):
            row = QWidget(self)
            row.setObjectName("CandidateRow")
            line = QHBoxLayout(row)
            line.setContentsMargins(6, 2, 6, 2)
            line.setSpacing(8)
            key = label(str(number), "muted", row)
            logogram = QLabel(row)
            detail = label("", "muted", row)
            line.addWidget(key)
            line.addWidget(logogram)
            line.addWidget(detail, 1)
            layout.addWidget(row)
            self.rows.append((row, key, logogram, detail))
        self.more = label("", "muted", self)
        layout.addWidget(self.more)
        self.none = label("No Logogram has this reading. Enter keeps the letters.", "muted", self)
        layout.addWidget(self.none)

    def show_candidates(self, typed: str, candidates: list[Candidate], highlighted: int, font: QFont, field: QLineEdit):
        """Show a page of candidates, the one with the highlighted candidate, under the field's cursor."""
        self.reading.setText(typed)
        start = highlighted // PICK_KEYS * PICK_KEYS
        page = candidates[start:start + PICK_KEYS]
        for place, (row, _, logogram, detail) in enumerate(self.rows):
            row.setVisible(place < len(page))
            if place >= len(page):
                continue
            candidate = page[place]
            logogram.setFont(font)
            logogram.setText(candidate.logogram.text)
            detail.setText(describe(candidate))
            row.setProperty("highlighted", start + place == highlighted)
            style = row.style()
            if style is not None:
                style.unpolish(row)
                style.polish(row)
        hidden = len(candidates) - start - len(page)
        self.more.setText(f"and {hidden} more, ↓ to see them" if hidden > 0 else "")
        self.more.setVisible(hidden > 0)
        self.none.setVisible(not candidates)
        self.adjustSize()
        below = field.mapToGlobal(field.cursorRect().bottomLeft() + QPoint(0, 6))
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

class LogogramInput(QObject):
    """Gives a line edit the logography input method, while the field is written in a logography with Logograms.

    `source` says what the field is written in now, or None when it isn't a logography, so the method follows the page.
    A button on the field turns it off and on, for typing plain letters.
    """

    # A Logogram was put in. Picks rank the candidates, and they're saved with the Project.
    picked = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, field: QLineEdit, source: Callable[[], InputContext | None]):
        super().__init__(field)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.field = field
        self.source = source
        self.enabled = True
        self.composition: Composition | None = None
        self.context: InputContext | None = None
        # Where the reading being typed starts in the field.
        self.start = 0
        self.popup = CandidatePopup(field.window() or field)
        self.action = QAction(field)
        self.action.setCheckable(True)
        self.action.setChecked(True)
        bind_icon(self.action, "languages", "muted", checked="accent", size=16)
        self.action.toggled.connect(self.set_enabled)
        field.addAction(self.action, QLineEdit.ActionPosition.TrailingPosition)
        field.installEventFilter(self)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.refresh()

    @property
    def active(self) -> bool:
        """Whether typed letters go to the input method now."""
        context = self.source()
        return self.enabled and context is not None and has_input_method(context.orthography)

    @property
    def composing(self) -> bool:
        return self.composition is not None and self.composition.active

    def refresh(self):
        """Show the button only while the field is written in a logography, like after the page picks another Orthography."""
        context = self.source()
        self.action.setVisible(context is not None and has_input_method(context.orthography))
        self._update_tooltip()
        if self.composing and (context is None or self.context is None or context.orthography is not self.context.orthography):
            self.keep()

    def set_enabled(self, on: bool):
        self.enabled = on
        if not on and self.composing:
            self.keep()
        self._update_tooltip()

    def _update_tooltip(self):
        self.action.setToolTip("Typing a reading shows its Logograms. Click to type plain letters" if self.enabled
                               else "Typing plain letters. Click to type Logograms by their readings")

    def _begin(self) -> bool:
        context = self.source()
        if context is None or not has_input_method(context.orthography):
            return False
        self.context = context
        self.composition = Composition(ReadingIndex(context.language, context.orthography))
        if self.field.hasSelectedText():
            self.field.del_()
        self.start = self.field.cursorPosition()
        return True

    def _font(self) -> QFont:
        assert self.context is not None
        script = self.context.orthography.script
        return script_fonts.with_glyphs(script_font(script, CANDIDATE_POINT_SIZE), self.context.glyphs, script)

    def _show(self):
        composition = self.composition
        if composition is None or not composition.active:
            self.popup.hide()
            return
        self.popup.show_candidates(composition.typed, composition.candidates, composition.highlighted, self._font(), self.field)

    def _replace(self, text: str):
        # Put `text` where the reading is, through the field, so Undo works like it does for typing.
        assert self.composition is not None
        self.field.setSelection(self.start, self._typed_length)
        self.field.insert(text)

    @property
    def _typed_length(self) -> int:
        return len(self.composition.typed) if self.composition is not None else 0

    def type_letter(self, letter: str):
        """Add a typed letter to the reading, starting one if none is being typed, and show the candidates."""
        if self.composing and self.field.cursorPosition() != self.start + self._typed_length:
            # The cursor moved away, like with a click, so the old reading is done.
            self.keep()
        if not self.composing and not self._begin():
            self.field.insert(letter)
            return
        assert self.composition is not None
        self.field.insert(letter)
        self.composition.type(letter)
        self._show()

    def backspace(self):
        assert self.composition is not None
        self.field.setSelection(self.start + self._typed_length - 1, 1)
        self.field.del_()
        self.composition.backspace()
        self._show()

    def pick(self, number: int | None = None) -> bool:
        """Put in candidate `number` of the shown page, from 1, or the highlighted one. Gives whether there was one."""
        composition = self.composition
        if composition is None or not composition.active:
            return False
        if number is not None:
            number += composition.highlighted // PICK_KEYS * PICK_KEYS
        length = self._typed_length
        text = composition.pick(number)
        if text is None:
            return False
        self.field.setSelection(self.start, length)
        self.field.insert(text)
        self.popup.hide()
        self.picked.emit()
        return True

    def keep(self):
        """Stop composing and leave the typed letters in the field."""
        if self.composition is not None:
            self.composition.keep()
        self.popup.hide()

    def drop(self):
        """Stop composing and take the typed letters out."""
        if self.composition is not None and self.composition.active:
            self._replace("")
            self.composition.reset()
        self.popup.hide()

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if a0 is not self.field or a1 is None:
            return False
        if a1.type() == QEvent.Type.FocusOut:
            if self.composing:
                self.keep()
            return False
        if a1.type() != QEvent.Type.KeyPress or not isinstance(a1, QKeyEvent):
            return False
        modifiers = a1.modifiers() & ~(Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.KeypadModifier)
        if modifiers != Qt.KeyboardModifier.NoModifier or not self.active:
            if self.composing:
                self.keep()
            return False
        key, text = a1.key(), a1.text()
        if is_reading_letter(text):
            self.type_letter(text)
            return True
        if not self.composing:
            return False
        assert self.composition is not None
        if key == Qt.Key.Key_Backspace:
            self.backspace()
        elif key == Qt.Key.Key_Space:
            if not self.pick():
                # Nothing to pick, so the letters stay and the space is typed after them.
                self.keep()
                return False
        elif text in "123456789" and len(text) == 1:
            self.pick(int(text))
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.keep()
        elif key == Qt.Key.Key_Escape:
            self.drop()
        elif key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self.composition.move(1 if key == Qt.Key.Key_Down else -1)
            self._show()
        else:
            # Any other key, like punctuation or an arrow, ends the reading and does what it usually does.
            self.keep()
            return False
        return True

__all__ = ["CandidatePopup", "InputContext", "LogogramInput", "describe"]
