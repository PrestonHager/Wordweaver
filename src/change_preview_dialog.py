# change_preview_dialog.py
#
# The preview and trace parts of the Sound Changes dialog: what a Change would do to every Entry on a link,
# and one Entry's Form after each Change. Neither changes the daughter. Semantic Changes show what the Entries mean, too.

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHeaderView, QTableWidget, QTableWidgetItem,
                             QVBoxLayout, QWidget)

from descent import Descent, PreviewRow, Trace
from descent_exception import DefinitionContent
from lexicon import Entry
from theme import theme
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Project

def entry_text(entry: Entry) -> str:
    """A parent Entry as a short line, like "/kata/ 'dog'"."""
    glosses = "; ".join(entry.glosses)
    return f"/{entry.form}/ '{glosses}'" if glosses else f"/{entry.form}/"

def meaning_text(definitions: tuple[DefinitionContent, ...]) -> str:
    """What Definitions say, short, like 'dog; hound' or 'dog' / 'tail' for two Definitions."""
    return " / ".join(f"'{'; '.join(d.glosses)}'" for d in definitions) or "(no Gloss)"

def _table(headers: list[str], parent: QWidget) -> QTableWidget:
    # A read-only table that fills its width, for the rows of a preview or a trace.
    table = QTableWidget(0, len(headers), parent)
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    table.setMinimumHeight(200)
    header = table.horizontalHeader()
    if header is not None:
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    vertical = table.verticalHeader()
    if vertical is not None:
        vertical.hide()
    return table

def _item(text: str, muted: bool=False) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    if muted:
        # Rows where nothing happened are quieter, so the ones that did something stand out.
        item.setForeground(QColor(theme.color("muted")))
        font = QFont(item.font())
        font.setItalic(True)
        item.setFont(font)
    return item

class _ReadOnlyDialog(QDialog):
    # A dialog with its contents in a body that scrolls on a short screen, and a Close button that always shows.

    def _finish(self, body: QWidget, available: QSize | None):
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close.rejected.connect(self.reject)
        outer.addWidget(close)
        self.setMinimumWidth(460)
        fit_to_screen(self, self.body, available=available)

class PreviewDialog(_ReadOnlyDialog):
    """Lists every parent Entry a Change would change, with the daughter's Form without it and with it.

    It only shows what Descents.preview_change or preview_notation found, so nothing is saved.
    """

    def __init__(self, project: Project, descent: Descent, notation: str, rows: list[PreviewRow], parent: QWidget | None=None,
                 available: QSize | None=None):
        super().__init__(parent)
        self.rows = rows
        parent_language = project.descents.parent_of(descent)
        daughter = project.descents.daughter_of(descent)
        self.setWindowTitle(f"Preview of {notation}")
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        total = len(parent_language.lexicon)
        changed = sum(1 for row in rows if row.form_changed or row.definitions_changed)
        # A Change that alters meanings, like a Semantic Change, shows the Definitions next to the Forms.
        meanings = any(row.definitions_changed for row in rows)
        if changed:
            summary = f"{changed} of {total} {'Entry' if total == 1 else 'Entries'} from {parent_language.name} would come out differently in {daughter.name}."
        else:
            summary = f"No Entry from {parent_language.name} would come out differently in {daughter.name}."
        # Forms the Change would have to skip are listed too, like ones it can't split into syllables (#77).
        skipped = sum(1 for row in rows if row.problem is not None)
        if skipped:
            summary += f" It would skip {skipped} {'Form' if skipped == 1 else 'Forms'}, marked (skipped). Hover over one to see why."
        self.summary = label(summary, None, self)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.help = label("Before is the Form the other Changes give, and after is the Form with this one too, which is what "
                          f"Recalculating {daughter.name} would give. Nothing is saved until you add the Change and Recalculate.", "muted", self)
        self.help.setWordWrap(True)
        layout.addWidget(self.help)

        self.table = _table(["Entry", "Before", "After"], self)
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            self.table.setItem(r, 0, _item(entry_text(row.entry)))
            before, after_text = f"/{row.before}/", f"/{row.after}/"
            if meanings:
                before += f" {meaning_text(row.before_definitions)}"
                after_text += f" {meaning_text(row.after_definitions)}"
            self.table.setItem(r, 1, _item(before))
            after = _item(after_text + ("  (skipped)" if row.problem is not None else ""))
            if row.problem is not None:
                after.setToolTip(row.problem)
            self.table.setItem(r, 2, after)
        self.table.setVisible(bool(rows))
        layout.addWidget(self.table)
        self._finish(body, available)

class TraceDialog(_ReadOnlyDialog):
    """Steps one of a link's parent Entries through its enabled Changes, showing its Form after each one.

    Pick the Entry at the top. Changes that didn't touch it are shown muted. Nothing is saved.
    If the Entry it gives the daughter has an Exception that keeps the Form, a row shows where that goes on, at a Stage or at the end.
    """

    def __init__(self, project: Project, descent: Descent, entry: Entry | None=None, parent: QWidget | None=None,
                 available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.descent = descent
        self.trace: Trace | None = None
        parent_language = project.descents.parent_of(descent)
        self.daughter = project.descents.daughter_of(descent)
        self.entries = list(parent_language.lexicon)
        self.setWindowTitle(f"Trace from {parent_language.name} to {self.daughter.name}")
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, which Entry to follow.
        self.entry_picker = QComboBox(self)
        for e in self.entries:
            self.entry_picker.addItem(entry_text(e), e.id)
        self.entry_picker.currentIndexChanged.connect(self._show)
        layout.addWidget(self.entry_picker)
        self.empty = label(f"{parent_language.name} has no Entries to trace yet.", "muted", self)
        self.empty.setVisible(not self.entries)
        layout.addWidget(self.empty)

        # Then its Form after each Change, from the top, and what it means when a Change on the link alters meanings.
        self.table = _table(["Change", "Form", "Meaning"], self)
        header = self.table.horizontalHeader()
        if header is not None:
            # The Change and its name get the room, and the Form takes what it needs.
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setVisible(bool(self.entries))
        layout.addWidget(self.table)
        self.outcome = label("", None, self)
        self.outcome.setWordWrap(True)
        layout.addWidget(self.outcome)

        if entry is not None and entry in self.entries:
            self.entry_picker.setCurrentIndex(self.entries.index(entry))
        self._show()
        self._finish(body, available)

    @property
    def entry(self) -> Entry | None:
        """The Entry being traced."""
        index = self.entry_picker.currentIndex()
        return self.entries[index] if 0 <= index < len(self.entries) else None

    def _show(self):
        entry = self.entry
        if entry is None:
            self.trace = None
            self.table.setRowCount(0)
            self.outcome.setText("")
            return
        self.trace = trace = self.project.descents.trace(self.descent, entry)
        kept = trace.exception
        meanings = any(step.definitions_changed for step in trace.steps)
        self.table.setColumnHidden(2, not meanings)
        self.table.setRowCount(len(trace.steps) + 1 + (kept is not None))
        self.table.setItem(0, 0, _item("Start"))
        self.table.setItem(0, 1, _item(f"/{trace.start}/"))
        self.table.setItem(0, 2, _item(meaning_text(trace.start_definitions)))
        r = 1
        for index, step in enumerate([*trace.steps, None]):
            # The inherited Entry's Exception puts its kept Form on where it's attached, and the Changes after it run on that.
            if kept is not None and kept.index == index:
                where = f"at {kept.stage.name}" if kept.stage is not None else "at the end"
                self.table.setItem(r, 0, _item(f"✎ Exception {where}"))
                form = _item(f"/{kept.after}/")
                form.setToolTip(f"Your hand edit, in place of /{kept.before}/")
                self.table.setItem(r, 1, form)
                r += 1
            if step is None:
                break
            about = ": ".join(part for part in (step.change.name, step.change.description) if part)
            muted = not step.changed
            change = _item(f"{step.change.notation}   {about}" if about else step.change.notation, muted)
            form = _item(f"/{step.after}/", muted)
            if step.problem is not None:
                form.setToolTip(step.problem)
            elif muted:
                form.setToolTip("This Change didn't touch it")
            self.table.setItem(r, 0, change)
            self.table.setItem(r, 1, form)
            self.table.setItem(r, 2, _item(meaning_text(step.after_definitions), not step.definitions_changed))
            r += 1
        because = " with its Exception" if kept is not None else ""
        if not trace.steps and kept is None:
            self.outcome.setText(f"There are no Changes turned on yet, so it stays /{trace.end}/ in {self.daughter.name}.")
        else:
            self.outcome.setText(f"Recalculating gives /{trace.end}/ in {self.daughter.name}{because}.")
            if meanings:
                self.outcome.setText(self.outcome.text() + f" It means {meaning_text(trace.end_definitions)} there, unless an Exception keeps its Definitions.")
        # Say which Changes had to skip it, the same as Recalculating would report.
        if trace.problems:
            self.outcome.setText(self.outcome.text() + " " + " ".join(trace.problems))

    def meanings(self) -> list[str]:
        """The meaning shown in each row that has one, from the start down. Handy for tests."""
        items = (self.table.item(r, 2) for r in range(self.table.rowCount()))
        return [item.text() for item in items if item is not None]

    def forms(self) -> list[str]:
        """The Form shown in each row, from the start down. Handy for tests."""
        items = (self.table.item(r, 1) for r in range(self.table.rowCount()))
        return [item.text() for item in items if item is not None]

__all__ = ["PreviewDialog", "TraceDialog", "entry_text", "meaning_text"]
