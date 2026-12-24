# scripts_page.py
#
# The Scripts page: the Project's Scripts and their Descriptors, their Graphemes, the Components Graphemes are built from,
# and the Source Graphemes they evolved from.
# Scripts belong to the Project, not one Language.

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QFontDatabase, QIcon
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem,
                             QMessageBox, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from composed_glyph_editor import ComposedGlyphEditor
from descriptors_card import DescriptorsCard
from font_export_dialog import ExportFontDialog
from freehand_editor import FreehandGlyphEditor
from glyph_editor import glyph_pixmap
from glyph_run import GlyphRunView, drawn_glyphs
from keyboard_editor import KeyboardLayoutCard
from script_descent_card import SourceCard
from script_fonts import script_fonts, set_text_font
from theme import theme
from widgets import Button, Card, EmptyState, PageHeader, label
from wordweaver_project import Project
from writing import PRESETS, ComponentPlacement, ComponentRole, Grapheme, Script, WritingDirection

# What a Grapheme without a code point shows instead of itself.
NOT_DISPLAYABLE = "—"
NOT_DISPLAYABLE_TIP = "Not displayable yet. Give this Grapheme a code point, or draw its Glyph."
GLYPH_TIP = "Drawn from its Glyph. Double-click it, or click Draw Glyph, to change it."
COMPOSED_TIP = "Built from its Components' Glyphs, so it changes when they do. Double-click it, or click Draw Glyph, to move and scale them."
# How big Graphemes are drawn in the table and the preview.
GRAPHEME_POINT_SIZE = 18
# How big a Glyph's em square is drawn in the table, in pixels.
GLYPH_ICON_SIZE = 32
# A Script with more Graphemes than this, like a logography, gets a box to find them by.
SEARCH_THRESHOLD = 40

def script_font(script: Script, point_size: int = GRAPHEME_POINT_SIZE) -> QFont:
    """The font a Script's Graphemes are shown in, which is the app's own if it doesn't pick one."""
    font = QFont(script.font) if script.font else QFont()
    font.setPointSize(point_size)
    return font

def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"

def font_text(grapheme: Grapheme) -> str | None:
    """The Grapheme as text in its Script's font, or None if it's drawn from its Glyph instead or can't be shown.

    A Glyph wins over a code point, and a drawn Grapheme's automatic Private Use code point is rarely in the font.
    """
    return None if grapheme.has_glyph else grapheme.text

def grapheme_label(grapheme: Grapheme) -> str:
    """A Grapheme as it's shown in lists: itself, if it can be shown as text, then its name."""
    if grapheme.has_glyph:
        return grapheme.name
    return f"{grapheme.text}  {grapheme.name}" if grapheme.text is not None else f"{NOT_DISPLAYABLE}  {grapheme.name}"

def _names(graphemes: list[Grapheme]) -> str:
    # List each Grapheme once, like "林  grove, 森  forest".
    return ", ".join(dict.fromkeys(grapheme_label(g) for g in graphemes))

class ScriptListCard(Card):
    """Lists the Project's Scripts, with a box to add, rename, and remove them, and the presets to start one from."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with the picked Script, or None.
    script_picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.project: Project | None = None

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        title_row.addWidget(label("SCRIPTS", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("A Script is a set of Graphemes that any Language in the Project can write with. "
                       "Start from a Unicode script like Latin, or make your own.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Then the list.
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(200)
        self.list.currentItemChanged.connect(self._on_picked)
        self.content.addWidget(self.list)

        # Now the name box and the buttons.
        row = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like Runes")
        self.name_input.returnPressed.connect(self.add_script)
        row.addWidget(self.name_input, 1)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_script)
        row.addWidget(self.add_button)
        self.rename_button = Button("Rename", "pencil", parent=self)
        self.rename_button.clicked.connect(self.rename_script)
        row.addWidget(self.rename_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_script)
        row.addWidget(self.remove_button)
        self.content.addLayout(row)

        # And the presets. The name box names the new Script, or it takes the preset's name.
        preset_row = QHBoxLayout()
        preset_row.addWidget(label("Start from", "muted", self))
        self.preset_picker = QComboBox(self)
        for name in PRESETS:
            self.preset_picker.addItem(name)
        preset_row.addWidget(self.preset_picker)
        self.preset_button = Button("Add from Preset", "plus", parent=self)
        self.preset_button.clicked.connect(self.add_from_preset)
        preset_row.addWidget(self.preset_button)
        preset_row.addStretch()
        self.content.addLayout(preset_row)

        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

    def set_project(self, project: Project | None):
        self.project = project
        self.name_input.clear()
        self.error.hide()
        self.list.setCurrentItem(None)
        self.refresh()

    def refresh(self):
        scripts = list(self.project.scripts) if self.project is not None else []
        picked = self.picked()
        self.list.blockSignals(True)
        self.list.clear()
        for script in scripts:
            item = QListWidgetItem(f"{script.name}    {_plural(len(script), 'Grapheme')}", self.list)
            item.setData(Qt.ItemDataRole.UserRole, script.id)
            if script is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(scripts)))
        self._update_buttons()

    def picked(self) -> Script | None:
        item = self.list.currentItem()
        if item is None or self.project is None:
            return None
        return self.project.scripts.get(item.data(Qt.ItemDataRole.UserRole))

    def pick(self, script: Script | None):
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item is not None and script is not None and item.data(Qt.ItemDataRole.UserRole) == script.id:
                self.list.setCurrentItem(item)
                return
        self.list.setCurrentItem(None)

    def _on_picked(self):
        # Put the picked name in the box, so it's ready to rename.
        picked = self.picked()
        if picked is not None:
            self.name_input.setText(picked.name)
        self._update_buttons()
        self.script_picked.emit(picked)

    def _update_buttons(self):
        picked = self.picked() is not None
        self.rename_button.setEnabled(picked)
        self.remove_button.setEnabled(picked)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _added(self, script: Script):
        self._show_error(None)
        self.name_input.clear()
        self.refresh()
        self.pick(script)
        self.changed.emit()

    def add_script(self):
        if self.project is None:
            return
        try:
            script = self.project.scripts.add(self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._added(script)

    def add_from_preset(self):
        if self.project is None:
            return
        # The name box only names it when it isn't just the picked Script's name sitting there.
        picked = self.picked()
        name = self.name_input.text().strip()
        if not name or (picked is not None and name == picked.name):
            name = None
        try:
            script = self.project.scripts.add_from_preset(self.preset_picker.currentText(), name)
        except ValueError as e:
            self._show_error(f"{e}. Type a new name in the box first.")
            return
        self._added(script)

    def rename_script(self):
        picked = self.picked()
        if picked is None or self.project is None:
            return
        try:
            self.project.scripts.rename(picked, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def remove_script(self):
        picked = self.picked()
        if picked is None or self.project is None:
            return
        # The Orthographies that write with it go too, so say which.
        using = [f"{o.name} ({language.name})" for language in self.project.languages for o in language.orthographies.using(picked)]
        if len(picked) or using:
            question = f"Remove {picked.name} and its {_plural(len(picked), 'Grapheme')}?"
            if using:
                question += f"\n\nThese Orthographies write with it and will be removed too: {', '.join(using)}."
            answer = QMessageBox.question(self, "Remove Script", question)
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.project.scripts.remove(picked)
        self._show_error(None)
        self.name_input.clear()
        self.list.setCurrentItem(None)
        self.refresh()
        self.changed.emit()

class ScriptCard(Card):
    """One Script's writing direction, font, and Graphemes, and a button to export it as a font."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with the picked Grapheme, or None.
    grapheme_picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.script: Script | None = None
        # The Project holds the Glyphs, so the card needs it to draw them.
        self.project: Project | None = None

        self.title = label("", "cardTitle", self)
        self.content.addWidget(self.title)

        # First, how the Script is laid out and shown.
        settings = QHBoxLayout()
        settings.addWidget(label("Direction", "muted", self))
        self.direction_picker = QComboBox(self)
        for direction in WritingDirection:
            self.direction_picker.addItem(str(direction), int(direction))
        self.direction_picker.currentIndexChanged.connect(self._on_direction_picked)
        settings.addWidget(self.direction_picker)
        settings.addSpacing(16)
        settings.addWidget(label("Font", "muted", self))
        self.font_picker = QComboBox(self)
        self.font_picker.setToolTip("The font the Graphemes are shown in. Pick one with your Private Use Area characters in it.")
        self.font_picker.currentIndexChanged.connect(self._on_font_picked)
        settings.addWidget(self.font_picker, 1)
        settings.addSpacing(16)
        self.export_button = Button("Export Font", "download", parent=self)
        self.export_button.clicked.connect(self.export_font)
        settings.addWidget(self.export_button)
        self.content.addLayout(settings)

        # Then every Grapheme strung together, laid out in the Script's direction.
        self.content.addWidget(label("PREVIEW", "section", self))
        self.preview = label("", None, self)
        self.preview.setWordWrap(True)
        self.preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.content.addWidget(self.preview)
        # And the drawn Glyphs strung together, spaced by their widths.
        self.glyph_preview = GlyphRunView(40, self)
        self.glyph_preview.setToolTip("The Graphemes you've drawn, spaced by their Glyphs' widths and side bearings")
        self.content.addWidget(self.glyph_preview)

        # Now the Graphemes.
        grapheme_title = QHBoxLayout()
        grapheme_title.addWidget(label("GRAPHEMES", "section", self))
        self.count = label("0", "badge")
        grapheme_title.addWidget(self.count)
        grapheme_title.addStretch()
        self.search_input = QLineEdit(self)
        self.search_input.setPlaceholderText("Find by name, code point, or character")
        self.search_input.setToolTip("Show only the Graphemes whose name, code point, or character has this in it, like a Logogram's Gloss")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumWidth(240)
        self.search_input.textChanged.connect(self._apply_search)
        grapheme_title.addWidget(self.search_input)
        self.content.addLayout(grapheme_title)
        self.table = QTableWidget(0, 4, self)
        self.table.setHorizontalHeaderLabels(["Grapheme", "Name", "Code point", "Built from"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(220)
        self.table.setIconSize(QSize(GLYPH_ICON_SIZE, GLYPH_ICON_SIZE))
        self.table.cellDoubleClicked.connect(lambda row, column: self.edit_glyph())
        vertical = self.table.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_grapheme_picked)
        self.content.addWidget(self.table)

        # And the boxes and buttons to add and change them.
        row = QHBoxLayout()
        self.code_point_input = QLineEdit(self)
        self.code_point_input.setPlaceholderText("Code point, like U+E000, or the character")
        self.code_point_input.returnPressed.connect(self.add_grapheme)
        row.addWidget(self.code_point_input, 1)
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name (optional with a code point)")
        self.name_input.returnPressed.connect(self.add_grapheme)
        row.addWidget(self.name_input, 1)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_grapheme)
        row.addWidget(self.add_button)
        self.update_button = Button("Update", "pencil", tooltip="Give the picked Grapheme this name and code point", parent=self)
        self.update_button.clicked.connect(self.update_grapheme)
        row.addWidget(self.update_button)
        self.glyph_button = Button("Draw Glyph", "pen-tool", tooltip="Draw the picked Grapheme's shape with Bézier tools", parent=self)
        self.glyph_button.clicked.connect(self.edit_glyph)
        row.addWidget(self.glyph_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_grapheme)
        row.addWidget(self.remove_button)
        self.content.addLayout(row)
        hint = label("Leave the code point empty for a symbol of your own, and draw its Glyph. It gets the next free Private Use Area "
                     "code point, which never changes, so text you've typed keeps working.", "muted", self)
        hint.setWordWrap(True)
        self.content.addWidget(hint)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)
        theme.changed.connect(self.refresh)

    def set_script(self, script: Script | None):
        if script is not self.script:
            self.search_input.clear()
        self.script = script
        self.code_point_input.clear()
        self.name_input.clear()
        self.error.hide()
        self.table.clearSelection()
        self.refresh()

    def refresh(self):
        script = self.script
        if script is None:
            return
        self.title.setText(script.name)
        self.direction_picker.blockSignals(True)
        self.direction_picker.setCurrentIndex(list(WritingDirection).index(script.direction))
        self.direction_picker.blockSignals(False)
        self._fill_fonts(script)
        # The preview runs the way the Script does. Top to bottom puts each Grapheme on its own line.
        font = script_font(script)
        self.preview.setFont(font)
        # Drawn Graphemes are left out, since the Glyph preview below shows them and their automatic
        # Private Use code points are rarely in the font.
        text = script.text([g for g in script.graphemes if not g.has_glyph])
        if script.direction is WritingDirection.TOP_TO_BOTTOM:
            text = "\n".join(text)
        self.preview.setText(text or "No Graphemes to show yet")
        right_to_left = script.direction is WritingDirection.RIGHT_TO_LEFT
        self.preview.setLayoutDirection(Qt.LayoutDirection.RightToLeft if right_to_left else Qt.LayoutDirection.LeftToRight)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignRight if right_to_left else Qt.AlignmentFlag.AlignLeft)
        glyphs = drawn_glyphs(self.project.glyphs, script) if self.project is not None else []
        self.glyph_preview.set_glyphs([(glyph.outline, glyph.advance_width) for glyph in glyphs], script.direction, script.guide_lines)
        self.glyph_preview.setVisible(bool(glyphs))
        # With only drawn Graphemes, the drawn preview is all there is to show.
        self.preview.setVisible(bool(text) or not glyphs)
        # A font needs something drawn to be worth exporting.
        self.export_button.setEnabled(bool(glyphs))
        self.export_button.setToolTip("Export the Script's Glyphs as an OpenType font you can install and use in other apps" if glyphs
                                      else "Draw a Glyph first, then you can export the Script as a font")
        self._fill_table(script, font)

    def _fill_fonts(self, script: Script):
        self.font_picker.blockSignals(True)
        self.font_picker.clear()
        self.font_picker.addItem("App font", "")
        families = QFontDatabase.families()
        # A font that isn't on this computer is kept, so opening the Project somewhere else doesn't lose it.
        if script.font and script.font not in families:
            self.font_picker.addItem(f"{script.font} (not installed)", script.font)
        for family in families:
            self.font_picker.addItem(family, family)
        self.font_picker.setCurrentIndex(max(self.font_picker.findData(script.font), 0))
        self.font_picker.blockSignals(False)

    def _fill_table(self, script: Script, font: QFont):
        picked = self.picked()
        muted = QBrush(QColor(theme.color("muted")))
        self.table.blockSignals(True)
        self.table.setRowCount(len(script))
        glyphs = self.project.glyphs if self.project is not None else None
        for row, grapheme in enumerate(script):
            # A Grapheme with a Glyph is drawn from it, even if it has a code point too.
            outline = glyphs.outline(grapheme) if glyphs is not None else None
            if outline is not None:
                shown = QTableWidgetItem("")
                icon = QIcon(glyph_pixmap(outline, GLYPH_ICON_SIZE))
                # The picked row is the accent color, so the Glyph switches to the text that goes on it.
                icon.addPixmap(glyph_pixmap(outline, GLYPH_ICON_SIZE, "accent_text"), QIcon.Mode.Selected)
                shown.setIcon(icon)
                composed = grapheme.is_composed and glyphs is not None and not glyphs.has_override(grapheme)
                shown.setToolTip(COMPOSED_TIP if composed else GLYPH_TIP)
            else:
                shown = QTableWidgetItem(grapheme.text if grapheme.text is not None else NOT_DISPLAYABLE)
                shown.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if grapheme.text is not None:
                    shown.setFont(font)
                else:
                    shown.setForeground(muted)
                    shown.setToolTip(NOT_DISPLAYABLE_TIP)
            shown.setData(Qt.ItemDataRole.UserRole, grapheme.id)
            self.table.setItem(row, 0, shown)
            self.table.setItem(row, 1, QTableWidgetItem(grapheme.name))
            if grapheme.code_point is not None:
                code = QTableWidgetItem(grapheme.notation + ("  Private Use" if grapheme.is_private_use else ""))
            else:
                code = QTableWidgetItem("none" if grapheme.is_displayable else "none, not displayable")
                code.setForeground(muted)
                code.setToolTip(GLYPH_TIP if grapheme.is_displayable else NOT_DISPLAYABLE_TIP)
            self.table.setItem(row, 2, code)
            # Each Component as it's shown, or its name if it can't be.
            parts = script.component_graphemes(grapheme)
            built = QTableWidgetItem(" + ".join(font_text(g) or g.name for g in parts))
            built.setFont(font)
            built.setToolTip(", ".join(g.name for g in parts))
            self.table.setItem(row, 3, built)
        self.table.resizeRowsToContents()
        self.table.clearSelection()
        if picked is not None and picked in script.graphemes:
            self.table.selectRow(script.graphemes.index(picked))
        self.table.blockSignals(False)
        self.search_input.setVisible(len(script) > SEARCH_THRESHOLD or bool(self.search_input.text()))
        self._apply_search()
        self._update_buttons()

    def matches(self, grapheme: Grapheme, text: str) -> bool:
        """Whether a Grapheme fits what's typed in the search box: its name has it in it, or its code point, or it's the character."""
        text = text.strip()
        if not text:
            return True
        folded = text.casefold()
        return (folded in grapheme.name.casefold() or (bool(grapheme.notation) and folded in grapheme.notation.casefold())
                or text == grapheme.text)

    def _apply_search(self):
        # Hide the rows that don't fit the search, and say how many do.
        script = self.script
        if script is None:
            return
        text = self.search_input.text()
        shown = 0
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            grapheme = script.get_grapheme(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None
            fits = grapheme is not None and self.matches(grapheme, text)
            self.table.setRowHidden(row, not fits)
            shown += fits
        self.count.setText(f"{shown} of {len(script)}" if text.strip() else str(len(script)))

    def picked(self) -> Grapheme | None:
        if self.script is None:
            return None
        rows = {index.row() for index in self.table.selectedIndexes()}
        if len(rows) != 1:
            return None
        item = self.table.item(rows.pop(), 0)
        return self.script.get_grapheme(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def _on_grapheme_picked(self):
        # Fill the boxes with the picked Grapheme, so it's ready to change.
        picked = self.picked()
        if picked is not None:
            self.code_point_input.setText(picked.notation)
            self.name_input.setText(picked.name)
        self._update_buttons()
        self.grapheme_picked.emit(picked)

    def _update_buttons(self):
        picked = self.picked()
        self.update_button.setEnabled(picked is not None)
        self.remove_button.setEnabled(picked is not None)
        self.glyph_button.setEnabled(picked is not None and self.project is not None)
        # A composed Grapheme opens the composed Glyph editor, where its Components are moved and scaled.
        composed = picked is not None and picked.is_composed
        self.glyph_button.setText("Compose Glyph" if composed else "Draw Glyph")
        self.glyph_button.setToolTip("Move and scale the Components the picked Grapheme's Glyph is built from" if composed
                                     else "Draw the picked Grapheme's shape with Bézier tools")

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _on_direction_picked(self, index: int):
        if self.script is None or index < 0:
            return
        self.script.direction = WritingDirection(self.direction_picker.itemData(index))
        self.refresh()
        self.changed.emit()

    def _on_font_picked(self, index: int):
        if self.script is None or index < 0:
            return
        self.script.font = self.font_picker.itemData(index)
        self.refresh()
        self.changed.emit()

    def _code_point(self) -> str | None:
        text = self.code_point_input.text().strip()
        return text or None

    def add_grapheme(self):
        if self.script is None:
            return
        try:
            self.script.add_grapheme(self._code_point(), self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.code_point_input.clear()
        self.name_input.clear()
        self.table.clearSelection()
        self.refresh()
        self.table.scrollToBottom()
        self.changed.emit()
        self.code_point_input.setFocus()

    def update_grapheme(self):
        picked = self.picked()
        if picked is None or self.script is None:
            return
        old = (picked.name, picked.code_point)
        try:
            # Check the name first, so a bad one doesn't leave the code point changed.
            name = self.name_input.text().strip()
            if not name:
                raise ValueError("A Grapheme needs a name")
            self.script.set_code_point(picked, self._code_point())
            self.script.rename_grapheme(picked, name)
        except ValueError as e:
            self._show_error(str(e))
            return
        self._show_error(None)
        self.refresh()
        if (picked.name, picked.code_point) != old:
            self.changed.emit()

    def edit_glyph(self):
        """Open the picked Grapheme's Glyph in the Glyph editor, or in the composed Glyph editor if it's built from Components."""
        picked = self.picked()
        if picked is None or self.project is None:
            return
        if picked.is_composed:
            result = ComposedGlyphEditor(self.project, picked, self).exec()
            if result == QDialog.DialogCode.Rejected:
                return
            # Drawing by hand saves the composed editor's changes first, so they're kept whatever the Glyph editor does.
            if result == ComposedGlyphEditor.DRAW_BY_HAND:
                FreehandGlyphEditor(self.project, picked, self).exec()
            self.refresh()
            self.changed.emit()
            return
        editor = FreehandGlyphEditor(self.project, picked, self)
        if editor.exec() != QDialog.DialogCode.Accepted:
            return
        self.refresh()
        self.changed.emit()

    def export_font(self):
        """Open the Export Font dialog, which keeps the font's name and version on the Script."""
        if self.script is None or self.project is None:
            return
        dialog = ExportFontDialog(self.project, self.script, self)
        dialog.exec()
        if dialog.exported is not None:
            self.changed.emit()

    def remove_grapheme(self):
        picked = self.picked()
        if picked is None or self.script is None:
            return
        # Graphemes built from it would lose a Component, so say which ones first.
        users = self.script.graphemes_using(picked)
        if users:
            answer = QMessageBox.question(self, "Remove Grapheme",
                                          f"{picked.name} is a Component of {_plural(len(users), 'Grapheme')}: {_names(users)}. "
                                          "Remove it, and take it off them?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.script.remove_grapheme(picked)
        self._show_error(None)
        self.code_point_input.clear()
        self.name_input.clear()
        self.table.clearSelection()
        self.refresh()
        self.changed.emit()

class ComponentsCard(Card):
    """The Components the picked Grapheme is built from, and the Graphemes it's a Component of."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # For drawing Components that have a Glyph.
        self.project: Project | None = None
        self.script: Script | None = None
        self.grapheme: Grapheme | None = None

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        self.title = label("COMPONENTS", "section", self)
        title_row.addWidget(self.title)
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Build this Grapheme from others in the Script, like a radical in a Chinese character, "
                       "a jamo in a Hangul block, or a vowel mark in an abugida. "
                       "A Semantic Component hints at meaning, and a Phonetic Component hints at sound.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Then its Components, in order.
        self.table = QTableWidget(0, 4, self)
        self.table.setHorizontalHeaderLabels(["Component", "Name", "Role", "Placement"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(140)
        vertical = self.table.verticalHeader()
        if vertical is not None:
            vertical.hide()
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_component_picked)
        self.content.addWidget(self.table)

        # Now the pickers and buttons to add and change them.
        row = QHBoxLayout()
        self.part_picker = QComboBox(self)
        self.part_picker.setToolTip("The Grapheme to use as a Component")
        # Long Grapheme names shouldn't make the page wider than the window.
        self.part_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.part_picker.setMinimumContentsLength(16)
        row.addWidget(self.part_picker, 1)
        self.role_picker = QComboBox(self)
        for role in ComponentRole:
            self.role_picker.addItem(str(role), int(role))
        row.addWidget(self.role_picker)
        self.placement_picker = QComboBox(self)
        self.placement_picker.setToolTip("Where it sits in the Grapheme")
        for placement in ComponentPlacement:
            self.placement_picker.addItem(str(placement), int(placement))
        row.addWidget(self.placement_picker)
        self.add_button = Button("Add", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_component)
        row.addWidget(self.add_button)
        self.content.addLayout(row)
        # The picked Component's buttons go on their own row, so the card fits a narrow window.
        row = QHBoxLayout()
        self.update_button = Button("Update", "pencil", tooltip="Give the picked Component this role and placement", parent=self)
        self.update_button.clicked.connect(self.update_component)
        row.addWidget(self.update_button)
        self.up_button = Button(icon="arrow-up", tooltip="Move this Component earlier", parent=self)
        self.up_button.clicked.connect(lambda: self.move_component(-1))
        row.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Move this Component later", parent=self)
        self.down_button.clicked.connect(lambda: self.move_component(1))
        row.addWidget(self.down_button)
        row.addStretch()
        self.remove_button = Button("Remove", "trash-2", "danger", tooltip="Take this Component off. The Grapheme stays in the Script.", parent=self)
        self.remove_button.clicked.connect(self.remove_component)
        row.addWidget(self.remove_button)
        self.content.addLayout(row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

        # How its Glyph is built from them.
        self.glyph_note = label("", "muted", self)
        self.glyph_note.setWordWrap(True)
        self.content.addWidget(self.glyph_note)

        # And its family: the Graphemes it's a Component of.
        self.used_in = label("", "muted", self)
        self.used_in.setWordWrap(True)
        self.content.addWidget(self.used_in)

    def set_grapheme(self, script: Script | None, grapheme: Grapheme | None):
        self.script = script
        self.grapheme = grapheme
        self.error.hide()
        self.table.clearSelection()
        self.refresh()

    def refresh(self):
        script, grapheme = self.script, self.grapheme
        if script is None or grapheme is None or grapheme not in script.graphemes:
            return
        self.title.setText(f"COMPONENTS OF {grapheme.name.upper()}")
        font = script_font(script)
        self._fill_parts(script, grapheme)
        picked = self.picked_index()
        self.table.blockSignals(True)
        self.table.setRowCount(len(grapheme.components))
        for row, (component, part) in enumerate(zip(grapheme.components, script.component_graphemes(grapheme))):
            text = font_text(part)
            outline = self.project.glyphs.outline(part) if self.project is not None else None
            if outline is not None:
                # Drawn like in the Grapheme table, since its Glyph wins over its code point.
                shown = QTableWidgetItem("")
                icon = QIcon(glyph_pixmap(outline, GLYPH_ICON_SIZE))
                icon.addPixmap(glyph_pixmap(outline, GLYPH_ICON_SIZE, "accent_text"), QIcon.Mode.Selected)
                shown.setIcon(icon)
            else:
                shown = QTableWidgetItem(text if text is not None else NOT_DISPLAYABLE)
            shown.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if text is not None:
                shown.setFont(font)
            elif outline is None:
                shown.setToolTip(NOT_DISPLAYABLE_TIP)
            self.table.setItem(row, 0, shown)
            self.table.setItem(row, 1, QTableWidgetItem(part.name))
            self.table.setItem(row, 2, QTableWidgetItem(str(component.role)))
            self.table.setItem(row, 3, QTableWidgetItem(str(component.placement)))
        self.table.resizeRowsToContents()
        self.table.clearSelection()
        if picked is not None and picked < len(grapheme.components):
            self.table.selectRow(picked)
        self.table.blockSignals(False)
        self.count.setText(str(len(grapheme.components)))
        self.glyph_note.setText(self._glyph_note(grapheme))
        self.glyph_note.setVisible(grapheme.is_composed)
        users = script.graphemes_using(grapheme)
        self.used_in.setText(f"Used in {_names(users)}." if users else "Not a Component of any other Grapheme yet.")
        self._update_buttons()

    def _glyph_note(self, grapheme: Grapheme) -> str:
        # Whether its Glyph is built from its Components' Glyphs yet, and what's left to draw.
        if self.project is None or not grapheme.is_composed:
            return ""
        glyphs = self.project.glyphs
        if glyphs.has_override(grapheme):
            return "Its Glyph is drawn by hand, so it doesn't follow these Components. Clear it in Compose Glyph to build it from them again."
        missing = glyphs.composition(grapheme).missing
        if missing:
            return f"Its Glyph is built from these Components' Glyphs once they're all drawn. Still to draw: {_names(missing)}."
        return "Its Glyph is built from these Components' Glyphs, and changes when they do. Use Compose Glyph to move and scale them."

    def _fill_parts(self, script: Script, grapheme: Grapheme):
        # Every Grapheme in the Script except the ones that would make a loop.
        current = self.part_picker.currentData()
        self.part_picker.blockSignals(True)
        self.part_picker.clear()
        # Shown in the Script's font, at the picker's own size.
        font = QFont(self.font())
        if script.font:
            font.setFamily(script.font)
        # A combo box can only show text, so drawn Graphemes come from the Glyphs loaded as a font, when there are any.
        glyph_font = script_fonts.with_glyphs(font, self.project.glyphs if self.project is not None else None, script)
        set_text_font(self.part_picker, glyph_font)
        for part in script:
            if part is not grapheme and not script.contains(part, grapheme):
                shown = f"{part.text}  {part.name}" if glyph_font is not font and part.has_glyph else grapheme_label(part)
                self.part_picker.addItem(shown, part.id)
        self.part_picker.setCurrentIndex(max(self.part_picker.findData(current), 0))
        self.part_picker.blockSignals(False)

    def picked_index(self) -> int | None:
        rows = {index.row() for index in self.table.selectedIndexes()}
        return rows.pop() if len(rows) == 1 else None

    def _on_component_picked(self):
        # Set the pickers to the picked Component, so it's ready to change.
        index = self.picked_index()
        if index is not None and self.grapheme is not None:
            component = self.grapheme.components[index]
            self.role_picker.setCurrentIndex(self.role_picker.findData(int(component.role)))
            self.placement_picker.setCurrentIndex(self.placement_picker.findData(int(component.placement)))
        self._update_buttons()

    def _update_buttons(self):
        index = self.picked_index()
        count = len(self.grapheme.components) if self.grapheme is not None else 0
        self.add_button.setEnabled(self.part_picker.count() > 0)
        self.update_button.setEnabled(index is not None)
        self.remove_button.setEnabled(index is not None)
        self.up_button.setEnabled(index is not None and index > 0)
        self.down_button.setEnabled(index is not None and index < count - 1)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

    def _changed(self):
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def add_component(self):
        script, grapheme = self.script, self.grapheme
        if script is None or grapheme is None:
            return
        part = script.get_grapheme(self.part_picker.currentData())
        if part is None:
            return
        try:
            script.add_component(grapheme, part, ComponentRole(self.role_picker.currentData()),
                                 ComponentPlacement(self.placement_picker.currentData()))
        except ValueError as e:
            self._show_error(str(e))
            return
        self.table.clearSelection()
        self._changed()

    def update_component(self):
        index = self.picked_index()
        if self.script is None or self.grapheme is None or index is None:
            return
        old = self.grapheme.components[index]
        new = self.script.change_component(self.grapheme, index, ComponentRole(self.role_picker.currentData()),
                                           ComponentPlacement(self.placement_picker.currentData()))
        if new != old:
            self._changed()

    def move_component(self, step: int):
        index = self.picked_index()
        if self.script is None or self.grapheme is None or index is None:
            return
        new_index = index + step
        if not 0 <= new_index < len(self.grapheme.components):
            return
        self.script.move_component(self.grapheme, index, new_index)
        self.table.blockSignals(True)
        self.table.selectRow(new_index)
        self.table.blockSignals(False)
        self._changed()

    def remove_component(self):
        index = self.picked_index()
        if self.script is None or self.grapheme is None or index is None:
            return
        self.script.remove_component(self.grapheme, index)
        self.table.clearSelection()
        self._changed()

class ScriptsPage(QWidget):
    """Edit the Project's Scripts and their Graphemes."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.project: Project | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        body = QWidget(scroll)
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)

        self.header = PageHeader("Scripts", "", body)
        layout.addWidget(self.header)
        self.list_card = ScriptListCard(body)
        self.list_card.changed.connect(self._on_list_changed)
        self.list_card.script_picked.connect(self._show_script)
        layout.addWidget(self.list_card)
        self.script_card = ScriptCard(body)
        self.script_card.changed.connect(self._on_script_changed)
        self.script_card.grapheme_picked.connect(self._show_grapheme)
        layout.addWidget(self.script_card)
        self.components_card = ComponentsCard(body)
        self.components_card.changed.connect(self._on_components_changed)
        layout.addWidget(self.components_card)
        self.source_card = SourceCard(body)
        self.source_card.changed.connect(self._on_source_changed)
        layout.addWidget(self.source_card)
        self.descriptors_card = DescriptorsCard(body, "Add your own details about the Script, like Era for when it was used, "
                                                      "or Region, each with a name and a value. Generated docs show them in this order.")
        self.descriptors_card.changed.connect(self.changed.emit)
        layout.addWidget(self.descriptors_card)
        self.keyboard_card = KeyboardLayoutCard(body)
        self.keyboard_card.changed.connect(self.changed.emit)
        self.open_input_method = self.keyboard_card.open_input_method
        layout.addWidget(self.keyboard_card)
        self.empty = EmptyState("pen-tool", "Pick a Script", "Pick a Script above to see its Graphemes, or add one.", body)
        layout.addWidget(self.empty)
        layout.addStretch()
        self._show_script(None)

    def set_project(self, project: Project | None):
        self.project = project
        self.script_card.project = project
        self.components_card.project = project
        self.list_card.set_project(project)
        self.keyboard_card.set_project(project)
        self._update_header()
        # Start on the first Script, so there's something to look at.
        scripts = list(project.scripts) if project is not None else []
        self.list_card.pick(scripts[0] if scripts else None)
        self._show_script(self.list_card.picked())

    def refresh(self):
        """Redraw the Scripts, keeping the picked one, after their Graphemes or Glyphs changed on another page, like seeding a logography."""
        self.list_card.refresh()
        self._update_header()
        picked = self.list_card.picked()
        if picked is not self.script_card.script:
            self._show_script(picked)
            return
        self.script_card.refresh()
        self.keyboard_card.refresh()
        self._show_grapheme(self.script_card.picked())

    def _update_header(self):
        count = len(self.project.scripts) if self.project is not None else 0
        self.header.subtitle.setText(f"{_plural(count, 'Script')} in this Project. Any of its Languages can write with them.")

    def _show_script(self, script: Script | None):
        self.script_card.set_script(script)
        self.script_card.setVisible(script is not None)
        self.keyboard_card.set_script(script)
        self.keyboard_card.setVisible(script is not None)
        self.descriptors_card.set_descriptors(script.descriptors if script is not None else None)
        self.descriptors_card.setVisible(script is not None)
        self.empty.setVisible(script is None)
        self._show_grapheme(self.script_card.picked())

    def _show_grapheme(self, grapheme: Grapheme | None):
        # The Components card is only for a picked Grapheme.
        self.components_card.set_grapheme(self.script_card.script, grapheme)
        self.components_card.setVisible(self.script_card.script is not None and grapheme is not None)
        self.source_card.set_grapheme(self.project, grapheme)
        self.source_card.setVisible(self.script_card.script is not None and grapheme is not None)

    def _on_list_changed(self):
        self._update_header()
        # The picked Script may have been renamed or removed.
        self._show_script(self.list_card.picked())
        self.changed.emit()

    def _on_script_changed(self):
        # The list shows how many Graphemes each Script has, the picked Grapheme may have been renamed, and the keyboard shows them.
        self.list_card.refresh()
        self.components_card.refresh()
        self.keyboard_card.refresh()
        self.changed.emit()

    def _on_source_changed(self):
        # Deriving a Glyph redraws the picked Grapheme in the table.
        self.script_card.refresh()
        self.components_card.refresh()
        self.changed.emit()

    def _on_components_changed(self):
        # The Grapheme table shows what each one is built from.
        self.script_card.refresh()
        self.changed.emit()

__all__ = ["ComponentsCard", "ScriptCard", "ScriptListCard", "ScriptsPage", "script_font"]
