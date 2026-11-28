# paradigm_table.py

import itertools

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem, QWidget

from entry_editor import morpheme_notation
from grammar import Grammar, Paradigm, ParadigmCell, root_change_notation
from theme import theme

class ParadigmTable(QTableWidget):
    """Shows an Entry's Paradigm as a table, read-only.

    The last Category's Values go across the top, and every combination of the others goes down the side.
    With one Category it's a single row, and with none it's a single cell.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        header = self.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.paradigm: Paradigm | None = None
        self._grammar: Grammar | None = None
        theme.changed.connect(self._retheme)

    def show_paradigm(self, paradigm: Paradigm | None, grammar: Grammar | None = None):
        self.paradigm = paradigm
        self._grammar = grammar
        self.clear()
        if paradigm is None:
            self.setRowCount(0)
            self.setColumnCount(0)
            return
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
        for r, row in enumerate(rows):
            for c, column in enumerate(columns or [None]):
                values = list(row) + ([column] if column is not None else [])
                cell = paradigm.cell(values)
                item = QTableWidgetItem(f"/{cell.form}/" if cell.form else "(no Form yet)")
                tooltip = self._tooltip(cell, grammar)
                if tooltip:
                    item.setToolTip(tooltip)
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

    def _mark_violations(self, item: QTableWidgetItem, cell: ParadigmCell):
        # A Form that breaks the Phonotactics is only a warning, so it gets the warning colors and the reasons in its tooltip.
        if not cell.violations:
            return
        item.setForeground(QColor(theme.color("warning")))
        item.setBackground(QColor(theme.color("warning_soft")))
        reasons = "\n".join(f"⚠ {violation.message}" for violation in cell.violations)
        item.setToolTip("\n".join(filter(None, [item.toolTip(), reasons])))

    def _retheme(self):
        # The warning colors are set on each item, so we redraw the table when the theme flips.
        self.show_paradigm(self.paradigm, self._grammar)

__all__ = ["ParadigmTable"]
