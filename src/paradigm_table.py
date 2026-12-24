# paradigm_table.py

import itertools
from collections.abc import Callable, Iterable

from PyQt6.QtCore import QPoint, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout, QHeaderView,
                             QLineEdit, QMenu, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from entry_editor import morpheme_notation
from grammar import Grammar, IrregularOrigin, Paradigm, ParadigmCell, root_change_notation
from glyphs import Glyphs
from icons import icon, pixmap
from ipa_input import IpaLineEdit
from lexicon import Entry, Form
from orthography import Orthography
from phonotactics import Phonotactics
from script_text import ScriptWriter, WrittenTextDelegate, set_written
from theme import theme
from widgets import Button, DialogBody, fit_to_screen, label

class ParadigmTable(QTableWidget):
    """Shows an Entry's Paradigm as a table.

    The last Category's Values go across the top, and every combination of the others goes down the side.
    With one Category it's a single row, and with none it's a single cell.
    Double-click a cell, or right-click it, to give it an Irregular Form or clear one. Irregular cells are highlighted,
    and cells that break the Phonotactics get a warning icon, plus the warning colors if they're regular.
    When the Language has no usable Syllable Structures, every Form would break them, so the cells aren't warned
    and `notice` says why instead. Put `notice` above the table wherever it's shown.
    With an Orthography, each Form is spelled next to it, drawn with the Script's Glyphs.
    """

    # Sent when an Irregular Form is set or cleared from the table.
    irregular_form_changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        header = self.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.paradigm: Paradigm | None = None
        self.grammar: Grammar | None = None
        # The Language's Phoneme symbols, so a typed Irregular Form splits into the same Phonemes as its Entries.
        self.symbols: Iterable[str] = ()
        # How to work the Paradigm out again after an Irregular Form changes. The Lexicon page sets it to Language.paradigm,
        # so the cells get their Phonotactics check too.
        self.paradigm_of: Callable[[Entry], Paradigm] | None = None
        # The Orthography to spell the cells in, which the Lexicon page sets to the Language's primary one, and the Glyphs to draw them with.
        self.orthography: Orthography | None = None
        self.glyphs: Glyphs | None = None
        self.setItemDelegate(WrittenTextDelegate(self))
        # The Language's Phonotactics, so we can tell when there are no Syllable Structures to check the Forms with.
        self.phonotactics: Phonotactics | None = None
        self.notice = ParadigmNotice("This Language has no usable Syllable Structures yet, so these Forms aren't checked against the "
                                     "Phonotactics.", parent)
        self.notice.hide()
        self.cellDoubleClicked.connect(self.edit_cell)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu)
        theme.changed.connect(self._retheme)

    def show_paradigm(self, paradigm: Paradigm | None, grammar: Grammar | None = None):
        self.paradigm = paradigm
        self.grammar = grammar
        self.clear()
        if paradigm is None:
            self.setRowCount(0)
            self.setColumnCount(0)
            self.notice.hide()
            return
        # Without usable Syllable Structures every cell breaks the Phonotactics, so one notice says so instead.
        unchecked = self.phonotactics is not None and not self.phonotactics.usable_syllable_structures
        self.notice.setVisible(unchecked)
        # First, work out the rows and columns from the Categories.
        categories = paradigm.categories
        if categories:
            columns = list(categories[-1].values)
            rows = list(itertools.product(*(c.values for c in categories[:-1])))
        else:
            columns = []
            rows = [()]
        self.setColumnCount(max(len(columns), 1))
        self.setRowCount(len(rows))
        self.setHorizontalHeaderLabels([v.name for v in columns] if columns else ["Form"])
        self.setVerticalHeaderLabels([" · ".join(v.name for v in row) or str(paradigm.entry.form) for row in rows])
        # Then fill in each cell's Form, with the rules that built it as a tooltip.
        writer = ScriptWriter(self.glyphs)
        for r, row in enumerate(rows):
            for c, column in enumerate(columns or [None]):
                values = list(row) + ([column] if column is not None else [])
                cell = paradigm.cell(values)
                item = QTableWidgetItem(f"/{cell.form}/" if cell.form else "(no Form yet)")
                if cell.form and self.orthography is not None:
                    # The Entry's own Form is spelled as the Entry, so its Entry Rule is used.
                    entry = paradigm.entry
                    spelling = self.orthography.spell(entry if cell.form == entry.form else cell.form)
                    set_written(item, (f"/{cell.form}/  ⟨", writer.write(spelling.text(), self.orthography.script), "⟩"))
                tooltip = self._tooltip(cell, grammar)
                if tooltip:
                    item.setToolTip(tooltip)
                item.setData(Qt.ItemDataRole.UserRole, cell.value_ids)
                self._mark_irregular(item, cell, grammar)
                if not unchecked:
                    self._mark_violations(item, cell)
                self.setItem(r, c, item)
        self.resizeRowsToContents()

    def _tooltip(self, cell: ParadigmCell, grammar: Grammar | None) -> str:
        if grammar is None or not cell.rules:
            return ""
        # A Root change shows as i → a, and an Affix as -d.
        steps = []
        for rule in cell.rules:
            affix = grammar.affix_of(rule)
            if rule.is_root_change:
                steps.append(root_change_notation(rule))
            elif affix is not None:
                steps.append(morpheme_notation(affix))
        return "Built with " + " + ".join(steps)

    def _mark_irregular(self, item: QTableWidgetItem, cell: ParadigmCell, grammar: Grammar | None):
        # Irregular cells get the soft accent behind them, and say where they came from and what they replace.
        if not cell.is_irregular:
            return
        item.setBackground(QColor(theme.color("accent_soft")))
        item.setForeground(QColor(theme.color("accent")))
        font = QFont(item.font())
        font.setItalic(True)
        item.setFont(font)
        item.setToolTip(irregular_description(cell, grammar))

    def cell_at(self, row: int, column: int) -> ParadigmCell | None:
        """Get the Paradigm cell shown at a row and column, or None if there isn't one."""
        item = self.item(row, column)
        if item is None or self.paradigm is None:
            return None
        return self.paradigm.cell(item.data(Qt.ItemDataRole.UserRole))

    def edit_cell(self, row: int, column: int):
        """Open the Irregular Form dialog for a cell, and show the Paradigm again if it changed."""
        cell = self.cell_at(row, column)
        if cell is None or self.paradigm is None or self.grammar is None:
            return
        dialog = IrregularFormDialog(self.grammar, self.paradigm.entry, cell, self.symbols, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._changed()

    def clear_cell(self, row: int, column: int):
        """Clear a cell's Irregular Form, so it goes back to the regular form."""
        cell = self.cell_at(row, column)
        if cell is None or self.paradigm is None or self.grammar is None or not cell.is_irregular:
            return
        self.grammar.clear_irregular_form(self.paradigm.entry, cell.value_ids)
        self._changed()

    def _show_menu(self, position: QPoint):
        item = self.itemAt(position)
        if item is None or self.grammar is None:
            return
        row, column = item.row(), item.column()
        cell = self.cell_at(row, column)
        menu = QMenu(self)
        menu.addAction("Edit Irregular Form…" if cell is not None and cell.is_irregular else "Set Irregular Form…", lambda: self.edit_cell(row, column))
        clear = menu.addAction("Clear Irregular Form", lambda: self.clear_cell(row, column))
        assert clear is not None
        clear.setEnabled(cell is not None and cell.is_irregular)
        viewport = self.viewport()
        assert viewport is not None
        menu.exec(viewport.mapToGlobal(position))

    def _mark_violations(self, item: QTableWidgetItem, cell: ParadigmCell):
        # A Form that breaks the Phonotactics is only a warning, so it gets a warning icon and the reasons in its tooltip.
        if not cell.violations:
            return
        item.setIcon(icon("triangle-alert", "warning", size=14))
        # An irregular cell keeps its own highlight, so it still reads as irregular. Only regular ones get the warning colors.
        if not cell.is_irregular:
            item.setForeground(QColor(theme.color("warning")))
            item.setBackground(QColor(theme.color("warning_soft")))
        reasons = "\n".join(f"⚠ {violation.message}" for violation in cell.violations)
        item.setToolTip("\n".join(filter(None, [item.toolTip(), reasons])))

    def _changed(self):
        # Work the Paradigm out again, so the cell shows its new Form.
        assert self.paradigm is not None and self.grammar is not None
        paradigm_of = self.paradigm_of or self.grammar.paradigm
        self.show_paradigm(paradigm_of(self.paradigm.entry), self.grammar)
        self.irregular_form_changed.emit()

    def _retheme(self):
        # The highlights come from the theme and are set on each item, so we redraw the table when the theme flips.
        self.show_paradigm(self.paradigm, self.grammar)

class ParadigmNotice(QFrame):
    """A warning strip with an icon, shown above the Paradigm table."""

    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Notice")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)
        self.icon = label("", None, self)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        self.text = label(text, None, self)
        self.text.setWordWrap(True)
        layout.addWidget(self.text, 1)
        self._retheme()
        theme.changed.connect(self._retheme)

    def _retheme(self):
        # The icon is a picture, so it gets tinted again when the theme flips. The stylesheet does the rest.
        self.icon.setPixmap(pixmap("triangle-alert", theme.color("warning"), 16))

def irregular_description(cell: ParadigmCell, grammar: Grammar | None) -> str:
    """Say where an irregular cell's Form came from and what it replaces, like "Suppletion from /wɛn/, instead of /goʊd/"."""
    irregular = cell.irregular
    if irregular is None:
        return ""
    root = grammar.suppletion_root_of(irregular) if grammar is not None else None
    if root is not None:
        origin = f"Suppletion from /{root.form}/"
    elif irregular.origin is IrregularOrigin.RECALCULATION:
        origin = "Irregular Form, from Recalculating"
    else:
        origin = "Irregular Form, made by hand"
    regular = f", instead of /{cell.regular_form}/" if cell.regular_form else ""
    return origin + regular

class IrregularFormDialog(QDialog):
    """Sets or clears the Irregular Form of one Paradigm cell, optionally as Suppletion from another Root."""

    def __init__(self, grammar: Grammar, entry: Entry, cell: ParadigmCell, symbols: Iterable[str]=(), parent: QWidget | None = None,
                 available: QSize | None=None):
        super().__init__(parent)
        self.grammar = grammar
        self.entry = entry
        self.cell = cell
        self.symbols = list(symbols)
        names = " · ".join(v.name for v in cell.values) or "the only cell"
        self.setWindowTitle(f"Irregular Form of /{entry.form}/")
        # The fields go in a body that scrolls on a short screen, so the buttons below it always show.
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(label(f"Irregular Form for {names}", "cardTitle", self))
        regular = cell.regular_form if cell.is_irregular else cell.form
        layout.addWidget(label(f"The rules make /{regular}/." if regular else "The rules don't make a Form here yet.", "muted", self))

        # First, the Form, and whether it's Suppletion from another Root.
        form_layout = QFormLayout()
        self.form_input = IpaLineEdit(self)
        self.form_input.setObjectName("IpaInput")
        self.form_input.setPlaceholderText("IPA, like wɛnt")
        if cell.is_irregular:
            self.form_input.setText(str(cell.form))
        form_layout.addRow("Form:", self.form_input)
        self.suppletion_box = QCheckBox("Suppletion from another Root", self)
        form_layout.addRow("", self.suppletion_box)
        self.root_picker = QComboBox(self)
        self.roots = {root.id: root for root in grammar.suppletion_roots_for(entry)}
        for root in self.roots.values():
            glosses = "; ".join(root.glosses)
            self.root_picker.addItem(f"/{root.form}/  {glosses}".rstrip(), root.id)
        form_layout.addRow("Root:", self.root_picker)
        layout.addLayout(form_layout)
        if cell.suppletion_root_id is not None:
            self.suppletion_box.setChecked(True)
            self.root_picker.setCurrentIndex(max(self.root_picker.findData(cell.suppletion_root_id), 0))
        # Without any other Roots, there's nothing to pick from.
        if self.root_picker.count() == 0:
            self.suppletion_box.setEnabled(False)
            self.suppletion_box.setToolTip("Make another Entry a Root to use it for Suppletion")
        self.suppletion_box.toggled.connect(self.root_picker.setEnabled)
        self.root_picker.setEnabled(self.suppletion_box.isChecked())

        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)

        # Then the buttons. Clear only shows on a cell that's already irregular.
        self.buttons = buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        self.clear_button = Button("Clear", "x", "danger", "Go back to the regular form", parent=self)
        self.clear_button.clicked.connect(self.clear)
        buttons.addButton(self.clear_button, QDialogButtonBox.ButtonRole.DestructiveRole)
        # NOTE: adding it to the box shows it, so it's hidden after.
        self.clear_button.setVisible(cell.is_irregular)
        outer.addWidget(buttons)

        # Finally, keep it on the screen, scrolling the body if it has to.
        self.setMinimumWidth(380)
        fit_to_screen(self, self.body, available=available)

    def save(self):
        """Set the cell's Irregular Form from the fields, or show what's wrong and stay open."""
        root = None
        if self.suppletion_box.isChecked():
            root = self.roots.get(self.root_picker.currentData())
        try:
            self.grammar.set_irregular_form(self.entry, self.cell.value_ids, Form.parse(self.form_input.text(), self.symbols), root)
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            return
        self.accept()

    def clear(self):
        """Clear the cell's Irregular Form, so it goes back to the regular form."""
        self.grammar.clear_irregular_form(self.entry, self.cell.value_ids)
        self.accept()

__all__ = ["IrregularFormDialog", "ParadigmNotice", "ParadigmTable", "irregular_description"]
