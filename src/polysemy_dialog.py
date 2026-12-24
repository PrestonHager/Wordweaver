# polysemy_dialog.py
#
# The editors for the two Semantic Changes for Polysemy (polysemy.py), opened from the Sound Changes page's Semantic menu:
# a split, where you pick a Polysemous Entry and which new Entry each of its Definitions goes to, and a merger, where you pick two Definitions.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView, QSpinBox,
                             QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from change_preview_dialog import PreviewDialog
from descent import Descent
from descent_exception import DefinitionContent
from language_change import REGULAR, ChangeKind, LanguageChange
from lexicon import Entry
from polysemy import MERGER_NAME, SPLIT_NAME, SemanticMerger, SemanticSplit, check_merger, kind_description
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Project

# What the Definition picker calls staying with the Entry that's split.
STAYS = "Stays"

def polysemy_text(kind: ChangeKind) -> str:
    """A split's or merger's technical name and plain description, like "Semantic merger: two of a word's meanings become one"."""
    name = SPLIT_NAME if kind is ChangeKind.SEMANTIC_SPLIT else MERGER_NAME
    description = kind_description(kind)
    return f"{name}: {description}" if description else name

def _definition_text(definition: DefinitionContent) -> str:
    return "; ".join(definition.glosses) or "(no Gloss)"

class _PolysemyDialog(QDialog):
    # What the split and merger editors share: the help line, Preview, the error line, and OK and Cancel around a form.

    def __init__(self, project: Project, descent: Descent, change: LanguageChange | None, index: int | None, title: str, help: str,
                 parent: QWidget | None):
        super().__init__(parent)
        self.project = project
        self.descent = descent
        self.change = change
        self.index = index
        self.setWindowTitle(title)
        self.content = QWidget(self)
        self.layout_ = QVBoxLayout(self.content)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.help = label(help, "muted", self)
        self.help.setWordWrap(True)
        self.layout_.addWidget(self.help)

    def _finish(self, available: QSize | None):
        # Put Preview, the error line, and the buttons under the form the dialog added.
        preview_row = QHBoxLayout()
        preview_row.addStretch()
        self.preview_button = Button("Preview", "eye", "ghost", tooltip="See which Entries would mean something new", parent=self)
        self.preview_button.clicked.connect(self.preview)
        preview_row.addWidget(self.preview_button)
        self.layout_.addLayout(preview_row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.layout_.addWidget(self.error)
        outer = QVBoxLayout(self)
        self.body = DialogBody(self.content, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(460)
        fit_to_screen(self, self.body, available=available)

    def candidate(self) -> LanguageChange:
        raise NotImplementedError

    def preview(self):
        """Show what the Change in the form would do to every Entry, in place of the one being edited or as a new one."""
        try:
            candidate = self.candidate()
        except ValueError as e:
            self._show_error(str(e))
            return
        descents = self.project.descents
        if self.change is not None:
            rows = descents.preview_change(self.change, candidate=candidate)
        else:
            rows = descents.preview_new_change(self.descent, candidate, self.index)
        PreviewDialog(self.project, self.descent, f"{candidate.name or self.windowTitle()} {candidate.notation}", rows, self).exec()

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

class SplitDialog(_PolysemyDialog):
    """Adds a Semantic split to a link, or edits one: pick a Polysemous Entry of the parent's, then which new Entry each Definition goes to.

    The Definitions are the ones the Entry has where the split goes, after the Changes before it. A Definition left on "Stays" stays
    with the Entry, which keeps its ID. OK saves it into the Project and keeps it in `change`.
    """

    def __init__(self, project: Project, descent: Descent, change: SemanticSplit | None=None, index: int | None=None,
                 parent: QWidget | None=None, available: QSize | None=None):
        parent_language = project.descents.parent_of(descent)
        daughter = project.descents.daughter_of(descent)
        super().__init__(project, descent, change, index, "Edit Semantic split" if change is not None else "Add Semantic split",
                         f"A Semantic split gives some of the meanings of a word from {parent_language.name} their own Entries in {daughter.name}, "
                         "with the same Form, so they can go their own ways. The word keeps the Definitions that stay, and its ID.", parent)
        live = project.descents.changes(descent)
        # Where the Change goes: its own place, or the end for a new one.
        self._at = live.index(change) if change is not None and change in live else index
        form = QFormLayout()
        self.entry_picker = QComboBox(self)
        self.entry_picker.setToolTip("Only Entries with two Definitions or more where the split goes can be split")
        self.entries: list[Entry] = []
        for entry in parent_language.lexicon:
            definitions = project.descents.split_definitions(descent, entry, self._at)
            if len(definitions) > 1 or (change is not None and entry.id == change.entry_id):
                self.entries.append(entry)
                self.entry_picker.addItem(f"/{entry.form}/  {' | '.join(_definition_text(d) for d in definitions)}", entry.id)
        self.entry_picker.currentIndexChanged.connect(self._fill_definitions)
        form.addRow("Entry", self.entry_picker)
        self.layout_.addLayout(form)
        self.table = QTableWidget(0, 2, self)
        self.table.setHorizontalHeaderLabels(["Definition", "Goes to"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)  # pyright: ignore[reportOptionalMemberAccess]
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # pyright: ignore[reportOptionalMemberAccess]
        self.table.setMinimumHeight(120)
        self.layout_.addWidget(self.table)
        self.empty = label(f"No Entry in {parent_language.name} has two Definitions or more here, so there's nothing to split.", "muted", self)
        self.empty.setWordWrap(True)
        self.empty.setVisible(not self.entries)
        self.layout_.addWidget(self.empty)
        self.pickers: list[QComboBox] = []
        if change is not None and change.entry_id in [e.id for e in self.entries]:
            self.entry_picker.setCurrentIndex([e.id for e in self.entries].index(change.entry_id))
        self._fill_definitions()
        if change is not None:
            for number, group in enumerate(change.groups, start=1):
                for position in group:
                    if position < len(self.pickers):
                        self.pickers[position].setCurrentIndex(number)
        self._finish(available)

    @property
    def entry(self) -> Entry | None:
        index = self.entry_picker.currentIndex()
        return self.entries[index] if 0 <= index < len(self.entries) else None

    def goes_to(self, position: int, number: int):
        """Send a Definition, by position from 0, to new Entry `number` (from 1), or back to the Entry with 0."""
        self.pickers[position].setCurrentIndex(number)

    def groups(self) -> list[list[int]]:
        """The Definitions each new Entry takes, numbered in order, leaving out numbers no Definition was sent to."""
        by_number: dict[int, list[int]] = {}
        for position, picker in enumerate(self.pickers):
            if picker.currentIndex() > 0:
                by_number.setdefault(picker.currentIndex(), []).append(position)
        return [by_number[number] for number in sorted(by_number)]

    def candidate(self) -> SemanticSplit:
        """The split the form describes, not on any link, for previewing and checking.

        :raises ValueError: If no Entry is picked, or the groups don't fit its Definitions.
        """
        entry = self.entry
        if entry is None:
            raise ValueError("Pick an Entry with two Definitions or more to split")
        groups = self.groups()
        if not groups:
            raise ValueError("Send at least one Definition to a new Entry")
        id, scope = (self.change.id, self.change.scope) if self.change is not None else (0, REGULAR)
        name = self.change.name if self.change is not None else SPLIT_NAME
        candidate = SemanticSplit(id, entry.id, groups, name, scope=scope)
        self.project.descents.check_split(self.descent, entry, candidate, self._at)
        return candidate

    def accept(self):
        """Save the form into the split, or add it to the link, and close. If something's wrong, say so and stay open."""
        try:
            candidate = self.candidate()
            entry = self.entry
            assert entry is not None
            if self.change is None:
                self.change = self.project.descents.add_split(self.descent, entry, candidate.groups, index=self.index)
            else:
                assert isinstance(self.change, SemanticSplit)
                self.project.descents.set_split(self.change, candidate.groups, entry)
        except ValueError as e:
            self._show_error(str(e))
            return
        super().accept()

    def _fill_definitions(self):
        # One row per Definition of the picked Entry where the split goes, each with where it goes.
        entry = self.entry
        definitions = self.project.descents.split_definitions(self.descent, entry, self._at) if entry is not None else ()
        self.table.setRowCount(len(definitions))
        self.pickers = []
        for row, definition in enumerate(definitions):
            self.table.setItem(row, 0, QTableWidgetItem(f"{row + 1}. {_definition_text(definition)}"))
            picker = QComboBox(self.table)
            picker.addItems([STAYS, *(f"New Entry {n}" for n in range(1, len(definitions)))])
            picker.currentIndexChanged.connect(lambda: self._show_error("") if hasattr(self, "error") else None)
            self.table.setCellWidget(row, 1, picker)
            self.pickers.append(picker)
        # By default the last Definition splits off, which is the usual case of a word with two meanings.
        if len(self.pickers) > 1:
            self.pickers[-1].setCurrentIndex(1)

class MergerDialog(_PolysemyDialog):
    """Adds a Semantic merger to a link, or edits one: pick the two Definitions, by number, that become one.

    The Scope is picked on the Sound Changes page, like for any Change, so a new one starts Regular, and Entries with fewer Definitions are left alone.
    OK saves it into the Project and keeps it in `change`.
    """

    def __init__(self, project: Project, descent: Descent, change: SemanticMerger | None=None, index: int | None=None,
                 parent: QWidget | None=None, available: QSize | None=None):
        daughter = project.descents.daughter_of(descent)
        super().__init__(project, descent, change, index, "Edit Semantic merger" if change is not None else "Add Semantic merger",
                         f"A Semantic merger makes two of a word's Definitions one in {daughter.name}, with both of their Glosses. "
                         "Entries with fewer Definitions are left alone. Pick its Scope in the Changes list, like Sporadic for one word.", parent)
        form = QFormLayout()
        self.first_input = QSpinBox(self)
        self.first_input.setRange(1, 99)
        self.first_input.setPrefix("Definition ")
        form.addRow("Merges", self.first_input)
        self.second_input = QSpinBox(self)
        self.second_input.setRange(1, 99)
        self.second_input.setPrefix("Definition ")
        self.second_input.setValue(2)
        form.addRow("Into it", self.second_input)
        self.layout_.addLayout(form)
        if change is not None:
            self.first_input.setValue(change.first + 1)
            self.second_input.setValue(change.second + 1)
        self._finish(available)

    def candidate(self) -> SemanticMerger:
        """The merger the form describes, not on any link.

        :raises ValueError: If the second Definition doesn't come after the first.
        """
        first, second = self.first_input.value() - 1, self.second_input.value() - 1
        check_merger(first, second)
        id, scope = (self.change.id, self.change.scope) if self.change is not None else (0, REGULAR)
        name = self.change.name if self.change is not None else MERGER_NAME
        return SemanticMerger(id, first, second, name, scope=scope)

    def accept(self):
        """Save the form into the merger, or add it to the link, and close. If something's wrong, say so and stay open."""
        try:
            candidate = self.candidate()
            if self.change is None:
                self.change = self.project.descents.add_merger(self.descent, candidate.first, candidate.second, index=self.index)
            else:
                assert isinstance(self.change, SemanticMerger)
                self.project.descents.set_merger(self.change, candidate.first, candidate.second)
        except ValueError as e:
            self._show_error(str(e))
            return
        super().accept()

__all__ = ["MergerDialog", "STAYS", "SplitDialog", "polysemy_text"]
