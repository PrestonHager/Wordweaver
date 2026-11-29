# sound_change_builder.py
#
# A plain-language way to build a Sound Change: pick what changes, what it becomes, and what comes before and after,
# and the builder writes the target > replacement / before_after notation for you as you go, so you can learn it.
# It reads and writes the notation through parse_notation and write_notation, so what it makes is exactly what you'd type.

from collections.abc import Sequence

from PyQt6.QtCore import QSize, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QVBoxLayout, QWidget

from descent import Descent
from ipa_input import IpaLineEdit
from phoneme_classes import PhonemeClass
from sound_change import NOTHING, NotationError, SoundRule, read_conditions, read_edit, write_notation
from phonology import Phoneme
from sound_context import ANYWHERE, WORD_BOUNDARY, Context, ContextSide, Sound, WordBoundary
from syllable_context import SuprasegmentalEdit, SyllableConditions, ToneTest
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

def condition_options(parent: Language) -> list[str]:
    """What a sound or a side of the context can be asked to be, in braces (#77): a syllable position or a Suprasegmental.

    The tones are the parent's. You can also type several, separated by commas, like Coda, unstressed.
    """
    tones = [f"tone {tone}" for tone in parent.suprasegmentals.tones]
    return ["Onset", "Nucleus", "Coda", "stressed", "unstressed", "long", "short", *tones, *(f"not {tone}" for tone in tones),
            *(["toneless"] if tones else [])]

def edit_options(parent: Language) -> list[str]:
    """What the sounds can get after the >, in braces (#77): Stress, Length, or a tone. A position can't be given, only asked for."""
    tones = [f"tone {tone}" for tone in parent.suprasegmentals.tones]
    return ["long", "short", "stressed", "unstressed", *tones, *(["toneless"] if tones else [])]

def _as_sound(side: ContextSide) -> ContextSide:
    # The builder deals in free sounds, so a Phoneme is its IPA symbol.
    return Sound(side.symbol) if isinstance(side, Phoneme) else side

def describe_rule(rule: SoundRule) -> str:
    """Say what a rule does in plain words, like "/p/ becomes /b/ after a Vowel and before a Vowel"."""
    target = _describe_pieces(rule.target)
    replacement = f"/{''.join(rule.replacement)}/" if rule.replacement else ""
    gets = _describe_edit(rule.edit)
    if not rule.target:
        text = f"{replacement} is added"
    elif not rule.replacement and gets:
        # Braces with no sounds after the > keep the sounds and only change their Suprasegmentals.
        text = f"{target} {gets}"
        gets = ""
    elif not rule.replacement:
        text = f"{target} is dropped"
    else:
        text = f"{target} becomes {replacement}"
    if gets:
        text += f" and is {gets.removeprefix('is ')}" if gets.startswith("is ") else f" and {gets}"
    conditions = _describe_conditions(rule.conditions)
    if conditions:
        text += f" {conditions}"
    where = []
    if isinstance(rule.context.before, WordBoundary):
        where.append("at the start of a word")
    elif rule.context.before is not None or not rule.before_conditions.is_empty:
        where.append(f"after {_describe_side(rule.context.before, rule.before_conditions)}")
    if isinstance(rule.context.after, WordBoundary):
        where.append("at the end of a word")
    elif rule.context.after is not None or not rule.after_conditions.is_empty:
        where.append(f"before {_describe_side(rule.context.after, rule.after_conditions)}")
    text += " " + (" and ".join(where) if where else "everywhere")
    return text[0].upper() + text[1:] + "."

def _describe_conditions(conditions: SyllableConditions) -> str:
    # The braces in words, like "in a Coda, in an unstressed syllable".
    words = []
    if conditions.part is not None:
        words.append(f"in {_a(str(conditions.part))}")
    if conditions.stressed is not None:
        words.append("in a stressed syllable" if conditions.stressed else "in an unstressed syllable")
    if conditions.long is not None:
        words.append("when long" if conditions.long else "when short")
    if conditions.tone_test is ToneTest.IS:
        words.append(f"with tone {conditions.tone}")
    elif conditions.tone_test is ToneTest.IS_NOT:
        words.append(f"without tone {conditions.tone}")
    elif conditions.tone_test is ToneTest.NONE:
        words.append("without a tone")
    return ", ".join(words)

def _describe_edit(edit: SuprasegmentalEdit) -> str:
    # What the sounds get, like "is made long, gets tone ˩".
    words = []
    if edit.long is not None:
        words.append("is made long" if edit.long else "is made short")
    if edit.stressed is not None:
        words.append("takes the Stress" if edit.stressed else "loses its written Stress")
    if edit.tone:
        words.append(f"gets tone {edit.tone}")
    elif edit.toneless:
        words.append("loses its tone")
    return ", ".join(words)

def _a(name: str) -> str:
    return f"an {name}" if name[:1].lower() in "aeiou" else f"a {name}"

def _describe_side(side: ContextSide, conditions: SyllableConditions=SyllableConditions()) -> str:
    text = "anything" if side is None else _a(side.name) if isinstance(side, PhonemeClass) else f"/{side}/"
    described = _describe_conditions(conditions)
    return f"{text} ({described})" if described else text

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
        self.setLineEdit(IpaLineEdit(self))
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

class BracesPicker(QComboBox):
    """Picks or types what goes in one pair of braces (#77), like Coda or tone ˥, or nothing, shown as `empty_text`.

    Typed text can hold several, separated by commas, like Coda, unstressed.
    """

    def __init__(self, empty_text: str, tooltip: str="", parent: QWidget | None=None):
        super().__init__(parent)
        self.empty_text = empty_text
        self.setEditable(True)
        self.setToolTip(tooltip)

    def set_options(self, options: list[str]):
        text = self.text()
        self.blockSignals(True)
        self.clear()
        self.addItems([self.empty_text, *options])
        self.set_text(text)
        self.blockSignals(False)

    def text(self) -> str:
        """What's in the braces, without them, or blank for nothing."""
        text = self.currentText().strip()
        return "" if text == self.empty_text else text.removeprefix("{").removesuffix("}").strip()

    def set_text(self, text: str):
        self.setCurrentText(text or self.empty_text)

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
        # Syllable positions and Suprasegmentals go in braces (#77). Each picker is next to what it's for.
        self.conditions_picker = BracesPicker("anywhere", "Only where it's in this syllable position, or has this Stress, Length, or tone", body)
        form.addRow("Only where it's…", self.conditions_picker)
        self.replacement_input = PiecesInput(project, link, "nothing, so it's dropped", classes=False, parent=body,
                                             tooltip="A sound it becomes")
        form.addRow("What does it become?", self.replacement_input)
        self.edit_picker = BracesPicker("no Stress, Length, or tone change", "Stress, Length, or a tone it gets. With nothing above, "
                                        "the sounds stay and only get this", body)
        form.addRow("What else does it get?", self.edit_picker)
        self.before_picker = PiecePicker(project, link, "What has to come right before it", body)
        self.before_conditions_picker = BracesPicker("anywhere", "Only where what comes before is in this syllable position, or has this", body)
        form.addRow("What comes before?", self._pair(self.before_picker, self.before_conditions_picker))
        self.after_picker = PiecePicker(project, link, "What has to come right after it", body)
        self.after_conditions_picker = BracesPicker("anywhere", "Only where what comes after is in this syllable position, or has this", body)
        form.addRow("What comes after?", self._pair(self.after_picker, self.after_conditions_picker))
        layout.addLayout(form)
        for pieces in (self.target_input, self.replacement_input):
            pieces.changed.connect(self._update)
            pieces.failed.connect(self._show_error)
        for picker in (self.before_picker, self.after_picker, self.conditions_picker, self.edit_picker,
                       self.before_conditions_picker, self.after_conditions_picker):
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

    def _pair(self, side: QWidget, conditions: QWidget) -> QWidget:
        # A context side and its braces, next to each other.
        row = QWidget(self)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(side, 3)
        layout.addWidget(conditions, 2)
        return row

    def set_notation(self, notation: str):
        """Show a Change's parts from its notation. Notation that can't be read starts the builder empty."""
        try:
            rule = self.project.descents.read_notation(self.link, notation) if notation.strip() else None
        except NotationError:
            rule = None
        self.set_rule(rule or SoundRule((), (), ANYWHERE))

    def set_rule(self, rule: SoundRule):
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
        conditions = condition_options(self.language)
        for picker, options, words in ((self.conditions_picker, conditions, rule.conditions.words), (self.edit_picker, edit_options(self.language), rule.edit.words),
                                       (self.before_conditions_picker, conditions, rule.before_conditions.words),
                                       (self.after_conditions_picker, conditions, rule.after_conditions.words)):
            picker.blockSignals(True)
            picker.set_options(options)
            picker.set_text(", ".join(words))
            picker.blockSignals(False)
        self._update()

    def parts(self) -> SoundRule:
        """The parts as they're picked, which may not make a Change yet, like with nothing that changes and nowhere to add it.

        :raises NotationError: If what's typed in a context picker can't be read.
        """
        sides = [_as_sound(picker.piece()) for picker in (self.before_picker, self.after_picker)]
        replacement = tuple(p.symbol for p in self.replacement_input.pieces() if isinstance(p, Sound))
        side_conditions = [read_conditions(self.before_conditions_picker.text(), "What comes before"),
                           read_conditions(self.after_conditions_picker.text(), "What comes after")]
        for side, conditions, where in zip(sides, side_conditions, ("before", "after")):
            # The notation only has braces on a side that's there, so ask for the side first.
            if side is None and not conditions.is_empty:
                raise NotationError(f"Pick what comes {where} first, then where it has to be")
        return SoundRule(tuple(self.target_input.pieces()), replacement, Context(sides[0], sides[1]),
                         read_conditions(self.conditions_picker.text(), "The sounds that change"), side_conditions[0], side_conditions[1],
                         read_edit(self.edit_picker.text()))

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

__all__ = ["BracesPicker", "PiecePicker", "PiecesInput", "SoundChangeBuilder", "class_options", "condition_options", "describe_rule",
           "edit_options", "piece_text", "side_options", "sound_options"]
