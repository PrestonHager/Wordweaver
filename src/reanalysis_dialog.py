# reanalysis_dialog.py
#
# Adding or redrawing a Reanalysis: pick one of the parent's words, mark where its new Morpheme boundaries go, and say what each part is.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from descent import Descent
from ipa_input import IpaLineEdit
from lexicon import AffixType, Entry, Form, MorphemeRole
from reanalysis import (BOUNDARY, DESCRIPTION, NAME, ReanalysedPart, ReanalysisChange, breakdown_text, cut, default_parts, old_boundaries,
                        read_breakdown)
from scope_dialog import entry_text
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Project

# What a new part can be. Infixes and Circumfixes don't come out of cutting a word in pieces, so they aren't offered.
# Each is kept in the picker by its key, and a kept Morpheme by its ID.
NEW_KINDS: dict[str, tuple[str, MorphemeRole, AffixType | None]] = {
    "root": ("New Root", MorphemeRole.ROOT, None),
    "prefix": ("New prefix", MorphemeRole.AFFIX, AffixType.PREFIX),
    "suffix": ("New suffix", MorphemeRole.AFFIX, AffixType.SUFFIX),
}

def _new_key(part: ReanalysedPart) -> str:
    return next((key for key, (_, role, affix_type) in NEW_KINDS.items() if (role, affix_type) == (part.role, part.affix_type)), "root")

def old_breakdown_text(project: Project, descent: Descent, word: Entry) -> str:
    """A parent word's own breakdown, like "a + napron 'INDEF-apron'", or that it has none."""
    morphemes = project.descents.parent_of(descent).lexicon.morphemes_of(word)
    if not morphemes:
        return "It isn't built from Morphemes yet, so it counts as one Root."
    forms = f" {BOUNDARY} ".join(str(m.form) for m in morphemes)
    glosses = "-".join(m.glosses[0] if m.glosses else "?" for m in morphemes)
    return f"Built from {forms} '{glosses}'"

class PartRow:
    """The fields for one new part: what it is, and its Gloss for a new Morpheme."""

    def __init__(self, choices: list[Entry], part: ReanalysedPart, parent: QWidget):
        self.kind = QComboBox(parent)
        for key, (text, _, _) in NEW_KINDS.items():
            self.kind.addItem(text, key)
        # Then the parent's Morphemes the part can keep, the word's own first.
        for morpheme in choices:
            self.kind.addItem(f"Keep {entry_text(morpheme)}", morpheme.id)
        self.gloss = QLineEdit(parent)
        self.gloss.setPlaceholderText("Gloss, like apron")
        if part.is_new:
            self.kind.setCurrentIndex(self.kind.findData(_new_key(part)))
            self.gloss.setText("; ".join(part.glosses))
        else:
            index = self.kind.findData(part.morpheme_id)
            self.kind.setCurrentIndex(index if index >= 0 else 0)
        self.kind.currentIndexChanged.connect(self._update)
        self._update()

    def part(self) -> ReanalysedPart:
        """What the fields say the part is.

        :raises ValueError: If a new Morpheme has no Gloss.
        """
        data = self.kind.currentData()
        if isinstance(data, int):
            return ReanalysedPart.keep(data)
        _, role, affix_type = NEW_KINDS[data]
        return ReanalysedPart(None, role, affix_type, tuple(self.gloss.text().split(";")))

    def _update(self):
        # Only a new Morpheme takes a Gloss. A kept one has its own.
        self.gloss.setEnabled(not isinstance(self.kind.currentData(), int))

class ReanalysisDialog(QDialog):
    """Adds a Reanalysis to a link, or redraws one, by picking a word, typing it with + where the new boundaries go, and saying what each part is.

    The Form shown is the word's Form where the Change goes on the link, which is what the boundaries are drawn on.
    It changes the Project when it's OK'd: `change` is the Reanalysis it added or redrew.
    """

    def __init__(self, project: Project, descent: Descent, change: ReanalysisChange | None=None, parent: QWidget | None=None,
                 available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.descent = descent
        self.change = change
        self.parent_language = project.descents.parent_of(descent)
        self.rows: list[PartRow] = []
        # The parts of the Change being redrawn, while its boundaries are the ones in the box.
        self._kept: tuple[ReanalysedPart, ...] | None = None
        self.setWindowTitle("Reanalysis")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        help = label("Reanalysis redraws a word's Morpheme boundaries, like a napron becoming an apron. The word's Form stays the same. "
                     f"Type it with {BOUNDARY} where each new boundary goes, then say what each part is. A part that isn't one of "
                     f"{self.parent_language.name}'s Morphemes becomes a new one in the daughter.", "muted", self)
        help.setWordWrap(True)
        layout.addWidget(help)

        form = QFormLayout()
        self.word_picker = QComboBox(self)
        self.words = [entry for entry in self.parent_language.lexicon if entry.is_word and entry.form]
        for word in self.words:
            self.word_picker.addItem(entry_text(word), word.id)
        if change is not None:
            self.word_picker.setCurrentIndex(max(0, self.word_picker.findData(change.entry_id)))
        self.word_picker.currentIndexChanged.connect(self._on_word_picked)
        form.addRow("Word:", self.word_picker)
        self.old_label = label("", "muted", self)
        self.old_label.setWordWrap(True)
        form.addRow("Now:", self.old_label)
        self.breakdown_input = IpaLineEdit(self)
        self.breakdown_input.setObjectName("IpaInput")
        self.breakdown_input.setPlaceholderText(f"Like an{BOUNDARY}apron")
        self.breakdown_input.textChanged.connect(self._on_breakdown_changed)
        form.addRow("New breakdown:", self.breakdown_input)
        layout.addLayout(form)

        # One row per part, rebuilt whenever the boundaries move.
        self.parts_widget = QWidget(self)
        self.parts_layout = QGridLayout(self.parts_widget)
        self.parts_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.parts_widget)

        names = QHBoxLayout()
        self.name_input = QLineEdit(change.name if change is not None else NAME, self)
        self.name_input.setPlaceholderText("Name, like Reanalysis")
        names.addWidget(self.name_input, 1)
        self.description_input = QLineEdit(change.description if change is not None else DESCRIPTION, self)
        self.description_input.setPlaceholderText("Plain description")
        self.description_input.setCursorPosition(0)
        names.addWidget(self.description_input, 2)
        layout.addLayout(names)
        self.error = label("", "error", self)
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
        self._on_word_picked(keep=change)
        self.setMinimumWidth(460)
        fit_to_screen(self, self.body, available=available)

    @property
    def word(self) -> Entry | None:
        index = self.word_picker.currentIndex()
        return self.words[index] if 0 <= index < len(self.words) else None

    def form(self) -> Form | None:
        """The picked word's Form where the Change goes, which the boundaries are drawn on."""
        word = self.word
        if word is None:
            return None
        descents = self.project.descents
        live = descents.changes(self.descent)
        return descents.reanalysis_form(self.descent, word, live.index(self.change) if self.change in live else None)

    def boundaries(self) -> tuple[int, ...]:
        """The boundaries typed in the breakdown box.

        :raises ValueError: If they don't fit the word. The message says what's wrong.
        """
        form = self.form()
        if form is None:
            raise ValueError(f"{self.parent_language.name} has no words to redraw")
        return read_breakdown(self.breakdown_input.text(), form, self.parent_language.inventory.symbols)

    def parts(self) -> list[ReanalysedPart]:
        return [row.part() for row in self.rows]

    def accept(self):
        word = self.word
        try:
            boundaries = self.boundaries()
            parts = self.parts()
            if word is None:
                raise ValueError(f"{self.parent_language.name} has no words to redraw")
            descents = self.project.descents
            if self.change is None:
                self.change = descents.add_reanalysis(self.descent, word, boundaries, parts)
            else:
                descents.set_reanalysis(self.change, boundaries, parts, word)
        except ValueError as e:
            self._show_error(str(e))
            return
        self.change.name = self.name_input.text()
        self.change.description = self.description_input.text()
        super().accept()

    def _on_word_picked(self, *_, keep: ReanalysisChange | None=None):
        # Show the word's breakdown now, and start the new one from it, or from the Change being redrawn.
        word, form = self.word, self.form()
        lexicon = self.parent_language.lexicon
        if word is None or form is None:
            self.old_label.setText(f"{self.parent_language.name} has no words to redraw yet.")
            self.breakdown_input.setEnabled(False)
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)  # pyright: ignore[reportOptionalMemberAccess]  It's added above.
            return
        self.old_label.setText(f"{old_breakdown_text(self.project, self.descent, word)}, /{form}/ here.")
        start = keep.boundaries if keep is not None and keep.entry_id == word.id and len(keep.form) == len(form) else old_boundaries(lexicon, word, form)
        self._kept = keep.parts if keep is not None and keep.entry_id == word.id else None
        self.breakdown_input.setText(breakdown_text(form, start))
        self._on_breakdown_changed()

    def _on_breakdown_changed(self, *_):
        # Rebuild a row for each part, filled in with a guess at what it is, or with what the Change being redrawn says.
        word, form = self.word, self.form()
        if word is None or form is None:
            return
        try:
            boundaries = self.boundaries()
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error("")
        lexicon = self.parent_language.lexicon
        guesses = default_parts(lexicon, word, form, boundaries)
        kept = self._kept
        if kept is not None and len(kept) == len(guesses) and self.change is not None and self.change.boundaries == boundaries:
            guesses = list(kept)
        while self.parts_layout.count():
            item = self.parts_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                # Off the dialog at once, since deleteLater waits for the event loop.
                widget.setParent(None)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
                widget.deleteLater()
        own = lexicon.morphemes_of(word)
        choices = list(dict.fromkeys([*own, *lexicon.with_role()]))
        self.rows = []
        for i, (segment, guess) in enumerate(zip(cut(form, boundaries), guesses)):
            row = PartRow(choices, guess, self.parts_widget)
            self.parts_layout.addWidget(label(f"/{segment}/", None, self.parts_widget), i, 0)
            self.parts_layout.addWidget(row.kind, i, 1)
            self.parts_layout.addWidget(row.gloss, i, 2)
            self.rows.append(row)

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["NEW_KINDS", "PartRow", "ReanalysisDialog", "old_breakdown_text"]
