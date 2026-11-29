# sound_change_builder.py
#
# A plain-language way to build a Sound Change: pick what changes, what it becomes, and what comes before and after,
# and the builder writes the target > replacement / before_after notation for you as you go, so you can learn it.
# It reads and writes the notation through parse_notation and write_notation, so what it makes is exactly what you'd type.

from collections.abc import Sequence
from dataclasses import replace

from PyQt6.QtCore import QSize, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QVBoxLayout, QWidget

from descent import Descent
from phoneme_classes import PhonemeClass
from sound_change import NOTHING, NotationError, SoundRule, write_notation
from phonology import Phoneme
from sound_context import ANYWHERE, WORD_BOUNDARY, Context, ContextSide, Sound, WordBoundary
from widgets import Button, Chip, DialogBody, FlowLayout, fit_to_screen, label
from wordweaver_project import Language, Project

# One piece of what changes: a sound, or any sound in one of the parent's Phoneme Classes.
Piece = Sound | PhonemeClass
# An option in a picker: the text it shows, and what picking it gives.
Option = tuple[str, ContextSide]

def piece_text(piece: ContextSide) -> str:
    """How a picker shows one piece, like /p/, Vowel (V), # edge of a word, or anything."""
    if piece is None:
        return "anything"
    if isinstance(piece, WordBoundary):
        return "# edge of a word"
    if isinstance(piece, PhonemeClass):
        return f"{piece.name} ({piece.label})" if piece.label else piece.name
    return f"/{piece.symbol}/"

def class_options(parent: Language, keep: Sequence[ContextSide]=()) -> list[Option]:
    """The parent's Phoneme Classes to pick from. Default Classes with no Phonemes are left out, unless `keep` has them."""
    return [(piece_text(c), c) for c in parent.classes if c.phonemes or not c.is_default or any(c is k for k in keep)]

def sound_options(parent: Language, keep: Sequence[ContextSide]=()) -> list[Option]:
    """The parent's Phonemes to pick from, as free sounds, plus any other sound in `keep`, like one an earlier Change made."""
    sounds = [Sound(p.symbol) for p in parent.inventory]
    sounds += [k for k in map(_as_sound, keep) if isinstance(k, Sound) and k not in sounds]
    return [(piece_text(s), s) for s in sounds]

def side_options(parent: Language, keep: Sequence[ContextSide]=()) -> list[Option]:
    """What one side of the context can be: anything, the edge of a word, a Phoneme Class, or a sound.

    Add new kinds of side here, like syllable positions, and both context pickers get them.
    """
    return [("anything", None), (piece_text(WORD_BOUNDARY), WORD_BOUNDARY), *class_options(parent, keep), *sound_options(parent, keep)]

def _as_sound(side: ContextSide) -> ContextSide:
    # The builder deals in free sounds, so a Phoneme is its IPA symbol.
    return Sound(side.symbol) if isinstance(side, Phoneme) else side

def describe_rule(rule: SoundRule) -> str:
    """Say what a rule does in plain words, like "/p/ becomes /b/ after a Vowel and before a Vowel"."""
    target = _describe_pieces(rule.target)
    replacement = f"/{''.join(rule.replacement)}/" if rule.replacement else ""
    if not rule.target:
        text = f"{replacement} is added"
    elif not rule.replacement:
        text = f"{target} is dropped"
    else:
        text = f"{target} becomes {replacement}"
    where = []
    if isinstance(rule.context.before, WordBoundary):
        where.append("at the start of a word")
    elif rule.context.before is not None:
        where.append(f"after {_describe_side(rule.context.before)}")
    if isinstance(rule.context.after, WordBoundary):
        where.append("at the end of a word")
    elif rule.context.after is not None:
        where.append(f"before {_describe_side(rule.context.after)}")
    text += " " + (" and ".join(where) if where else "everywhere")
    return text[0].upper() + text[1:] + "."

def _a(name: str) -> str:
    return f"an {name}" if name[:1].lower() in "aeiou" else f"a {name}"

def _describe_side(side: ContextSide) -> str:
    if isinstance(side, PhonemeClass):
        return _a(side.name)
    return f"/{side}/"

def _describe_pieces(pieces: Sequence[Piece]) -> str:
    # Sounds next to each other read as one run, like /mp/, and each Class as "a Vowel".
    words: list[str] = []
    run = ""
    for piece in pieces:
        if isinstance(piece, PhonemeClass):
            if run:
                words.append(f"/{run}/")
                run = ""
            words.append(_a(piece.name))
        else:
            run += piece.symbol
    if run:
        words.append(f"/{run}/")
    text = " then ".join(words)
    # A Class on its own reads better as "any Vowel".
    return f"any {pieces[0].name}" if len(pieces) == 1 and isinstance(pieces[0], PhonemeClass) else text

class PiecePicker(QComboBox):
    """Picks one piece from a list, or reads one typed in, like an IPA sound that isn't one of the parent's Phonemes.

    Typed text is read like the notation, so V is the Class labelled V and # is the edge of a word.
    """

    def __init__(self, project: Project, link: Descent, tooltip: str="", parent: QWidget | None=None):
        super().__init__(parent)
        self.project = project
        self.link = link
        self.setEditable(True)
        self.setObjectName("IpaInput")
        self.setToolTip(tooltip)
        # QComboBox can't compare Python objects, so they're kept in a list, in the same order as the items.
        self._pieces: list[ContextSide] = []

    def set_options(self, options: list[Option]):
        self.blockSignals(True)
        self.clear()
        self._pieces = [piece for _, piece in options]
        for text, _ in options:
            self.addItem(text)
        self.blockSignals(False)

    def set_piece(self, piece: ContextSide):
        """Pick a piece, adding it to the list if it isn't there yet, like a sound an earlier Change made."""
        piece = _as_sound(piece)
        index = next((i for i, p in enumerate(self._pieces) if p is piece or (isinstance(p, Sound) and p == piece)), -1)
        if index < 0:
            self._pieces.append(piece)
            self.addItem(piece_text(piece))
            index = len(self._pieces) - 1
        self.setCurrentIndex(index)

    def piece(self) -> ContextSide:
        """What's picked or typed in.

        :raises NotationError: If what's typed can't be read as one piece.
        """
        text = self.currentText().strip()
        found = next((p for t, p in zip((self.itemText(i) for i in range(self.count())), self._pieces) if t == text), None)
        if found is not None or text in ("", "anything"):
            return found
        pieces = self.read(text)
        if len(pieces) != 1:
            raise NotationError(f"Pick one sound or Phoneme Class at a time, not {text}")
        return pieces[0]

    def read(self, text: str) -> list[Piece | WordBoundary]:
        """Read typed text into pieces, the same way the notation reads the sounds that change.

        :raises NotationError: If it can't be read.
        """
        text = text.strip().strip("/").strip()
        if text == "#":
            return [WORD_BOUNDARY]
        if text in NOTHING:
            raise NotationError("Leave it empty for nothing")
        return list(self.project.descents.read_notation(self.link, f"{text} > ∅").target)

class PiecesInput(QWidget):
    """A row of pieces, like the sounds that change, shown as chips you can remove, with a picker to add more.

    Empty means nothing, which is shown as `empty_text`.
    """

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    failed = pyqtSignal(str)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, project: Project, link: Descent, empty_text: str, classes: bool=True, tooltip: str="",
                 parent: QWidget | None=None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.empty_text = empty_text
        self.classes = classes
        self._pieces: list[Piece] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.chips_box = QWidget(self)
        self.chips = FlowLayout(self.chips_box)
        layout.addWidget(self.chips_box)
        row = QHBoxLayout()
        self.picker = PiecePicker(project, link, tooltip, self)
        self.picker.lineEdit().returnPressed.connect(self.add_picked)  # pyright: ignore[reportOptionalMemberAccess]
        row.addWidget(self.picker, 1)
        self.add_button = Button("Add", "plus", parent=self, tooltip="Add the picked sound to the end")
        self.add_button.clicked.connect(self.add_picked)
        row.addWidget(self.add_button)
        self.clear_button = Button(icon="x", tooltip=f"Clear it, so it's {empty_text}", parent=self)
        self.clear_button.clicked.connect(lambda: self.set_pieces([]))
        row.addWidget(self.clear_button)
        layout.addLayout(row)
        self._show()

    def set_options(self, parent: Language, keep: Sequence[Piece]=()):
        options = class_options(parent, keep) if self.classes else []
        self.picker.set_options(options + sound_options(parent, keep))

    def pieces(self) -> list[Piece]:
        return list(self._pieces)

    def set_pieces(self, pieces: Sequence[Piece]):
        self._pieces = list(pieces)
        self._show()
        self.changed.emit()

    def add(self, piece: Piece):
        self.set_pieces([*self._pieces, piece])

    def remove(self, index: int):
        self.set_pieces(self._pieces[:index] + self._pieces[index + 1:])

    def add_picked(self):
        """Add what's picked or typed in the picker, which can be several sounds, like mp."""
        try:
            text = self.picker.currentText().strip()
            index = self.picker.findText(text)
            found = self.picker._pieces[index] if index >= 0 else None
            pieces = [found] if found is not None else self.picker.read(text) if text else []
        except NotationError as e:
            self.failed.emit(str(e))
            return
        if any(isinstance(p, WordBoundary) for p in pieces):
            self.failed.emit("# only goes before or after, in what comes around the change")
            return
        if not self.classes and any(isinstance(p, PhonemeClass) for p in pieces):
            self.failed.emit("Sounds can't become a Phoneme Class yet. Pick the sounds they become")
            return
        self.set_pieces([*self._pieces, *(p for p in pieces if isinstance(p, (Sound, PhonemeClass)))])

    def _show(self):
        # Hide the old chips too, since they're only deleted once Qt gets back to its event loop.
        for i in range(self.chips.count()):
            item = self.chips.itemAt(i)
            if item is not None and item.widget() is not None:
                item.widget().hide()  # pyright: ignore[reportOptionalMemberAccess]
        self.chips.clear()
        if not self._pieces:
            self.chips.addWidget(label(self.empty_text, "muted", self.chips_box))
        for i, piece in enumerate(self._pieces):
            chip = Chip(piece_text(piece), parent=self.chips_box)
            chip.removed.connect(lambda _, i=i: self.remove(i))
            self.chips.addWidget(chip)
        self.clear_button.setEnabled(bool(self._pieces))

class SoundChangeBuilder(QDialog):
    """Builds a Sound Change for a link from plain questions, and shows the notation it's making as you go.

    Open it with a Change's notation to see that Change's parts. `notation()` is what it made, ready for the Sound Changes dialog.
    """

    def __init__(self, project: Project, link: Descent, notation: str="", parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.link = link
        self.language = project.descents.parent_of(link)
        # The rule it started from, whose syllable positions and Suprasegmentals it keeps (see set_rule).
        self._kept: SoundRule | None = None
        self.setWindowTitle("Build a Sound Change")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = label(f"Answer each question and the builder writes the Change for you. Classes are {self.language.name}'s. "
                      "Pick from the lists, or type an IPA sound and press Add.", "muted", body)
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        self.target_input = PiecesInput(project, link, "nothing, so a new sound is added", parent=body,
                                        tooltip="A sound or Phoneme Class that changes")
        form.addRow("What changes?", self.target_input)
        self.replacement_input = PiecesInput(project, link, "nothing, so it's dropped", classes=False, parent=body,
                                             tooltip="A sound it becomes")
        form.addRow("What does it become?", self.replacement_input)
        self.before_picker = PiecePicker(project, link, "What has to come right before it", body)
        form.addRow("What comes before?", self.before_picker)
        self.after_picker = PiecePicker(project, link, "What has to come right after it", body)
        form.addRow("What comes after?", self.after_picker)
        layout.addLayout(form)
        for pieces in (self.target_input, self.replacement_input):
            pieces.changed.connect(self._update)
            pieces.failed.connect(self._show_error)
        for picker in (self.before_picker, self.after_picker):
            picker.currentTextChanged.connect(self._update)

        # What it's making, in notation and in words, so you can learn one from the other.
        layout.addWidget(label("NOTATION", "section", body))
        self.notation_label = label("", "ipa", body)
        layout.addWidget(self.notation_label)
        self.description_label = label("", "muted", body)
        self.description_label.setWordWrap(True)
        layout.addWidget(self.description_label)
        self.error = label("", "error", body)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)

        self.set_notation(notation)
        self.setMinimumWidth(460)
        fit_to_screen(self, self.body, available=available)

    def set_notation(self, notation: str):
        """Show a Change's parts from its notation. Notation that can't be read starts the builder empty."""
        try:
            rule = self.project.descents.read_notation(self.link, notation) if notation.strip() else None
        except NotationError:
            rule = None
        self.set_rule(rule or SoundRule((), (), ANYWHERE))

    def set_rule(self, rule: SoundRule):
        # The builder doesn't ask about syllable positions or Suprasegmentals yet, so it keeps the rule's braces as they are.
        self._kept = rule
        context = (rule.context.before, rule.context.after)
        replacement = [Sound(s) for s in rule.replacement]
        self.target_input.set_options(self.language, rule.target)
        self.replacement_input.set_options(self.language, replacement)
        for picker, side in zip((self.before_picker, self.after_picker), context):
            picker.blockSignals(True)
            picker.set_options(side_options(self.language, context))
            picker.set_piece(side)
            picker.blockSignals(False)
        for pieces, parts in ((self.target_input, rule.target), (self.replacement_input, replacement)):
            pieces.blockSignals(True)
            pieces.set_pieces(parts)
            pieces.blockSignals(False)
        self._update()

    def parts(self) -> SoundRule:
        """The parts as they're picked, which may not make a Change yet, like with nothing that changes and nowhere to add it.

        :raises NotationError: If what's typed in a context picker can't be read.
        """
        sides = [_as_sound(picker.piece()) for picker in (self.before_picker, self.after_picker)]
        replacement = tuple(p.symbol for p in self.replacement_input.pieces() if isinstance(p, Sound))
        built = SoundRule(tuple(self.target_input.pieces()), replacement, Context(sides[0], sides[1]))
        kept = self._kept
        if kept is None:
            return built
        return replace(built, conditions=kept.conditions, before_conditions=kept.before_conditions, after_conditions=kept.after_conditions,
                       edit=kept.edit)

    def notation(self) -> str:
        """The notation for the parts, like p > b / V_V, whether or not it makes a Change yet."""
        try:
            return write_notation(self.parts())
        except NotationError:
            return ""

    def rule(self) -> SoundRule | None:
        """The Sound Change the parts make, read back from the notation, or None if they don't make one yet."""
        try:
            return self.project.descents.read_notation(self.link, write_notation(self.parts()))
        except NotationError:
            return None

    def _update(self):
        # Write the notation as it stands and say what's wrong with it, if anything.
        try:
            notation = write_notation(self.parts())
            rule = self.project.descents.read_notation(self.link, notation)
        except NotationError as e:
            self.notation_label.setText(self.notation())
            self.description_label.setText("")
            self._show_error(str(e))
            self._set_ok(False)
            return
        self.notation_label.setText(notation)
        self.description_label.setText(describe_rule(rule))
        self._show_error("")
        self._set_ok(True)

    def _set_ok(self, ok: bool):
        button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if button is not None:
            button.setEnabled(ok)

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["PiecePicker", "PiecesInput", "SoundChangeBuilder", "class_options", "describe_rule", "piece_text", "side_options",
           "sound_options"]
