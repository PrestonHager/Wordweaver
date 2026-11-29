# undo_history.py
#
# Undo and redo for the Glyph editors.
# UndoHistory is a stack of snapshots of whatever an editor edits, without any Qt, so it's easy to test.
# UndoControls is the Undo and Redo buttons and their shortcuts, which record and restore an editor's snapshots.
#
# Snapshots, rather than QUndoStack commands, because every drawing is already made of frozen values (Contour, Point,
# FreehandDrawing, Component), so a snapshot is cheap and shares everything that didn't change. Commands would need an
# inverse for every editing move, and refitting freehand shapes and strokes has no simple one.

from collections.abc import Callable
from typing import Generic, TypeVar

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PyQt6.QtWidgets import QAbstractSpinBox, QBoxLayout, QWidget

from widgets import Button

State = TypeVar("State")

class UndoHistory(Generic[State]):
    """The states an editor has been in, oldest first, and which one it's in now.

    Record the state after every change. Recording the state it's already in does nothing, so it's safe to record too often.
    Recording after an undo throws away the states that could have been redone.
    """

    def __init__(self, start: State):
        self._states: list[State] = [start]
        self._index = 0

    @property
    def current(self) -> State:
        return self._states[self._index]

    def record(self, state: State) -> bool:
        """Record the state after a change.

        :returns: Whether it was a change, and so a new step to undo.
        """
        if state == self.current:
            return False
        del self._states[self._index + 1:]
        self._states.append(state)
        self._index += 1
        return True

    @property
    def can_undo(self) -> bool:
        return self._index > 0

    @property
    def can_redo(self) -> bool:
        return self._index < len(self._states) - 1

    def undo(self) -> State:
        """Step back, and give the state to go back to.

        :raises IndexError: If there's nothing to undo.
        """
        if not self.can_undo:
            raise IndexError("Nothing to undo")
        self._index -= 1
        return self.current

    def redo(self) -> State:
        """Step forward again, and give the state to go to.

        :raises IndexError: If there's nothing to redo.
        """
        if not self.can_redo:
            raise IndexError("Nothing to redo")
        self._index += 1
        return self.current

# The keys, on every platform: Ctrl+Z undoes, and both Ctrl+Shift+Z and Ctrl+Y redo.
UNDO_KEYS = (QKeySequence("Ctrl+Z"),)
REDO_KEYS = (QKeySequence("Ctrl+Shift+Z"), QKeySequence("Ctrl+Y"))

class UndoControls(QObject):
    """The Undo and Redo buttons for an editor, with Ctrl+Z, Ctrl+Shift+Z and Ctrl+Y, and the history behind them.

    The editor calls record after every change, except partway through a drag, so a drag is one step.
    The first state recorded is the one undoing goes back to.
    """

    def __init__(self, capture: Callable[[], object], restore: Callable[[object], None], parent: QWidget):
        """:param capture: Gives the editor's state now. States are compared with ==, so they should be frozen values.
        :param restore: Puts the editor back in a state capture gave, and shows it.
        """
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self._capture = capture
        self._restore = restore
        self.history: UndoHistory[object] | None = None
        self.undo_button = Button(icon="undo-2", tooltip="Undo (Ctrl+Z)", parent=parent)
        self.redo_button = Button(icon="redo-2", tooltip="Redo (Ctrl+Shift+Z or Ctrl+Y)", parent=parent)
        self.undo_button.clicked.connect(self.undo)
        self.redo_button.clicked.connect(self.redo)
        for keys, slot in ((UNDO_KEYS, self.undo), (REDO_KEYS, self.redo)):
            for key in keys:
                QShortcut(key, parent).activated.connect(slot)
        self._refresh()

    def add_to(self, layout: QBoxLayout):
        """Put the buttons in an editor's toolbar."""
        layout.addWidget(self.undo_button)
        layout.addWidget(self.redo_button)

    def take_keys_from_fields(self, widget: QWidget):
        """Have the keys undo the editor even while one of the widget's number boxes has the focus.
        Otherwise a number box takes Ctrl+Z for itself and only undoes its own typing."""
        for box in widget.findChildren(QAbstractSpinBox):
            box.installEventFilter(self)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        # Eating the override, without accepting it, lets the shortcut have the key.
        if isinstance(a1, QKeyEvent) and a1.type() == QEvent.Type.ShortcutOverride:
            pressed = QKeySequence(a1.keyCombination())
            if any(pressed.matches(key) == QKeySequence.SequenceMatch.ExactMatch for key in UNDO_KEYS + REDO_KEYS):
                return True
        return super().eventFilter(a0, a1)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def record(self):
        """Record the editor's state after a change."""
        state = self._capture()
        if self.history is None:
            self.history = UndoHistory(state)
        else:
            self.history.record(state)
        self._refresh()

    def undo(self):
        if self.history is not None and self.history.can_undo:
            self._restore(self.history.undo())
        self._refresh()

    def redo(self):
        if self.history is not None and self.history.can_redo:
            self._restore(self.history.redo())
        self._refresh()

    def _refresh(self):
        self.undo_button.setEnabled(self.history is not None and self.history.can_undo)
        self.redo_button.setEnabled(self.history is not None and self.history.can_redo)

__all__ = ["REDO_KEYS", "UNDO_KEYS", "UndoControls", "UndoHistory"]
