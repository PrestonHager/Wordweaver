# input_method_card.py
#
# The input method of a logography, on the Orthographies page (#309): which readings each Logogram gets, your own readings,
# a box to try typing, and the exports for other apps. Only a logography shows it.

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox,
                             QTableWidget, QTableWidgetItem, QWidget)

from entry_rules_card import entry_label
from glyphs import Glyphs
from input_method_export import INPUT_METHOD_FORMATS, InputMethodFormat
from logogram_input import InputContext, LogogramInput
from logogram_readings import has_input_method, logograms, readings
from orthography import EntrySpellingRule, Orthography, WritingSystemType
from script_fonts import script_fonts, set_text_font
from script_text import ScriptWriter, WrittenTextDelegate, set_written
from scripts_page import script_font
from theme import theme
from widgets import Button, Card, label
from wordweaver_project import Language

# The size the try-it box shows Logograms at.
TRY_POINT_SIZE = 18

def readings_text(found) -> str:
    """A Logogram's readings as the table shows them, with where each one comes from, like qenga (Form), sun (Gloss)."""
    return ", ".join(f"{r.key} ({r.source.value})" for r in found)

class InputMethodCard(Card):
    """A logography's input method: the readings of its Logograms, custom readings, a box to try it, and its exports."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # The Project's Glyphs, which the page sets, so Logograms are drawn with them.
        self.glyphs: Glyphs | None = None
        self.language: Language | None = None
        self.orthography: Orthography | None = None

        title_row = QHBoxLayout()
        title_row.addWidget(label("INPUT METHOD", "section", self))
        self.count = label("0", "badge")
        self.count.setToolTip("How many Logograms can be typed by a reading")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Type a Logogram by one of its readings, then pick it from the list with Space or 1 to 9, like pinyin. "
                       "Each one is read as its Form in plain letters and its first Gloss, and you can add your own.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Which readings every Logogram gets.
        sources = QHBoxLayout()
        sources.addWidget(label("Read as", "muted", self))
        self.form_check = QCheckBox("Form", self)
        self.form_check.setToolTip("The Entry's Form in plain letters, like /ʔəŋa/ as qenga. The Keyboard Layouts guide in the docs has the whole table.")
        self.form_check.toggled.connect(self._on_form_toggled)
        sources.addWidget(self.form_check)
        self.gloss_check = QCheckBox("First Gloss", self)
        self.gloss_check.setToolTip("The Entry's first Gloss, like sun, without a leading “to” or what's in brackets")
        self.gloss_check.toggled.connect(self._on_gloss_toggled)
        sources.addWidget(self.gloss_check)
        sources.addSpacing(16)
        sources.addWidget(label("Spelling in", "muted", self))
        self.orthography_picker = QComboBox(self)
        self.orthography_picker.setToolTip("Another Orthography of the Language whose spelling of each Entry is a reading too, like a Latin one")
        self.orthography_picker.activated.connect(self._on_orthography_picked)
        sources.addWidget(self.orthography_picker, 1)
        self.content.addLayout(sources)

        # Every Logogram with its readings.
        self.table = QTableWidget(0, 3, self)
        self.table.setHorizontalHeaderLabels(["Logogram", "Entry", "Readings"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(140)
        self.table.setItemDelegate(WrittenTextDelegate(self.table))
        vertical = self.table.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_logogram_picked)
        self.content.addWidget(self.table)

        # Your own readings for the picked Logogram.
        custom = QHBoxLayout()
        self.custom_input = QLineEdit(self)
        self.custom_input.setPlaceholderText("Your own readings for the picked Logogram, separated by commas, like sol, hel")
        self.custom_input.returnPressed.connect(self.set_readings)
        custom.addWidget(self.custom_input, 1)
        self.set_button = Button("Set Readings", "pencil", tooltip="Give the picked Logogram these readings of your own", parent=self)
        self.set_button.clicked.connect(self.set_readings)
        custom.addWidget(self.set_button)
        self.content.addLayout(custom)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

        # A box to try it in.
        try_row = QHBoxLayout()
        try_row.addWidget(label("Try it", "muted", self))
        self.try_input = QLineEdit(self)
        self.try_input.setPlaceholderText("Type a reading, like sun, then Space")
        self.ime = LogogramInput(self.try_input, self.input_context)
        try_row.addWidget(self.try_input, 1)
        self.content.addLayout(try_row)

        # Last, the exports, a button per format.
        export_row = QHBoxLayout()
        self.export_buttons: dict[str, Button] = {}
        for input_format in INPUT_METHOD_FORMATS:
            button = Button(f"Export for {input_format.name}", "download", parent=self)
            button.clicked.connect(lambda _=False, f=input_format: self.export(f))
            self.export_buttons[input_format.name] = button
            export_row.addWidget(button)
        export_row.addStretch()
        self.content.addLayout(export_row)
        theme.changed.connect(self.refresh)

    def input_context(self) -> InputContext | None:
        if self.language is None or self.orthography is None:
            return None
        return InputContext(self.language, self.orthography, self.glyphs)

    def set_orthography(self, language: Language | None, orthography: Orthography | None):
        self.language = language
        self.orthography = orthography
        self.custom_input.clear()
        self.error.hide()
        self.table.clearSelection()
        if orthography is not None:
            set_text_font(self.try_input, script_fonts.with_glyphs(script_font(orthography.script, TRY_POINT_SIZE), self.glyphs, orthography.script))
        self.refresh()

    def refresh(self):
        orthography, language = self.orthography, self.language
        self.setVisible(orthography is not None and orthography.writing_system_type is WritingSystemType.LOGOGRAPHY)
        if orthography is None or language is None:
            return
        method = orthography.input_method
        for check, on in ((self.form_check, method.form_readings), (self.gloss_check, method.gloss_readings)):
            check.blockSignals(True)
            check.setChecked(on)
            check.blockSignals(False)
        self._fill_picker(language, orthography)
        self._fill_table(language, orthography)
        self.ime.refresh()
        self.try_input.setEnabled(has_input_method(orthography))
        for button in self.export_buttons.values():
            button.setEnabled(self.table.rowCount() > 0)

    def _fill_picker(self, language: Language, orthography: Orthography):
        self.orthography_picker.blockSignals(True)
        self.orthography_picker.clear()
        self.orthography_picker.addItem("No other Orthography", 0)
        for other in language.orthographies:
            if other is not orthography:
                self.orthography_picker.addItem(other.name, other.id)
        self.orthography_picker.setCurrentIndex(max(self.orthography_picker.findData(orthography.input_method.reading_orthography_id or 0), 0))
        self.orthography_picker.blockSignals(False)

    def _fill_table(self, language: Language, orthography: Orthography):
        picked = self.picked()
        found = logograms(language, orthography)
        font = script_font(orthography.script)
        writer = ScriptWriter(self.glyphs)
        self.table.blockSignals(True)
        self.table.setRowCount(len(found))
        typeable = 0
        for row, logogram in enumerate(found):
            shown = QTableWidgetItem()
            set_written(shown, (writer.write(logogram.text, orthography.script),))
            shown.setFont(font)
            shown.setData(Qt.ItemDataRole.UserRole, logogram.rule.id)
            self.table.setItem(row, 0, shown)
            self.table.setItem(row, 1, QTableWidgetItem(entry_label(logogram.entry)))
            all_readings = readings(language, orthography, logogram)
            typeable += bool(all_readings)
            item = QTableWidgetItem(readings_text(all_readings) or "No readings. Add your own below.")
            self.table.setItem(row, 2, item)
        self.table.resizeRowsToContents()
        self.table.clearSelection()
        rules = [logogram.rule for logogram in found]
        if picked is not None and picked in rules:
            self.table.selectRow(rules.index(picked))
        self.table.blockSignals(False)
        self.count.setText(str(typeable))
        self.set_button.setEnabled(self.picked() is not None)

    def picked(self) -> EntrySpellingRule | None:
        if self.orthography is None:
            return None
        rows = {index.row() for index in self.table.selectedIndexes()}
        if len(rows) != 1:
            return None
        item = self.table.item(rows.pop(), 0)
        return self.orthography.get_entry_rule(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def _on_logogram_picked(self):
        picked = self.picked()
        if picked is not None and self.orthography is not None:
            self.custom_input.setText(", ".join(self.orthography.input_method.custom_readings(picked.id)))
        self.set_button.setEnabled(picked is not None)
        self.error.hide()

    def _on_form_toggled(self, on: bool):
        if self.orthography is not None:
            self.orthography.input_method.form_readings = on
            self.refresh()
            self.changed.emit()

    def _on_gloss_toggled(self, on: bool):
        if self.orthography is not None:
            self.orthography.input_method.gloss_readings = on
            self.refresh()
            self.changed.emit()

    def _on_orthography_picked(self, _index: int):
        if self.orthography is not None:
            self.orthography.input_method.reading_orthography_id = self.orthography_picker.currentData() or None
            self.refresh()
            self.changed.emit()

    def set_readings(self):
        """Give the picked Logogram the readings in the box, replacing its own ones. An empty box takes them away."""
        picked = self.picked()
        if picked is None or self.orthography is None:
            return
        try:
            self.orthography.input_method.set_custom_readings(picked.id, self.custom_input.text().split(","))
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            return
        self.error.hide()
        self.refresh()
        self.changed.emit()

    def export(self, input_format: InputMethodFormat):
        if self.language is None or self.orthography is None:
            return
        exported = input_format.export(self.language, self.orthography)
        file, _ = QFileDialog.getSaveFileName(self, f"Export for {input_format.name}", exported.file_name,
                                              f"{input_format.name} (*{input_format.extension});;All Files (*)")
        if not file:
            return
        # Files that go with it, like fcitx5's .conf, are saved next to it.
        extra_files = [(Path(file).with_name(name), data) for name, data in exported.extra_files]
        try:
            with open(file, "wb") as f:
                f.write(exported.data)
            for extra_file, data in extra_files:
                extra_file.write_bytes(data)
        except OSError as e:
            QMessageBox.warning(self, "Couldn't Export Input Method", str(e))
            return
        saved = (f"Saved the input method of {self.orthography.name} to {file}"
                 + "".join(f", and {extra_file.name} next to it" for extra_file, _ in extra_files) + ".")
        warnings = "\n\n" + "\n".join(f"• {w}" for w in exported.warnings) if exported.warnings else ""
        QMessageBox.information(self, "Input Method Exported", f"{saved}{warnings}\n\n{exported.instructions}")

__all__ = ["InputMethodCard", "readings_text"]
