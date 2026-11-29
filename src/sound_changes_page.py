# sound_changes_page.py
#
# The Sound Changes page, in the sidebar's Family section: the Language Changes on the Descent links into the picked Language.

from collections.abc import Sequence

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QDropEvent
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFrame, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                             QScrollArea, QVBoxLayout, QWidget)

from analogy import Analogy, InflectionClassMerge
from class_change_dialog import ClassChangeDialog

from category_change import CategoryChange, is_category_notation
from category_change_dialog import CategoryChangeBuilder, GrammarPreviewDialog, preview_category_change
from change_preview_dialog import PreviewDialog, TraceDialog
from descent import Descent
from grammar import InflectionClass
from ipa_input import IpaLineEdit
from language_change import REGULAR, ChangeKind, LanguageChange, Scope
from fusion import FusionChange
from fusion_dialog import FUSION_DESCRIPTION, FUSION_NAME, FusionDialog
from grammaticalization import GrammaticalizationChange, is_grammaticalization_notation
from grammaticalization_dialog import GrammaticalizationBuilder, preview_grammaticalization
from reanalysis import ReanalysisChange
from reanalysis_dialog import ReanalysisDialog
from scope_dialog import ScopeDialog, scope_text
from polysemy import SemanticMerger, SemanticSplit
from polysemy_dialog import MergerDialog, SplitDialog, polysemy_text
from semantic_change import SemanticChange, SemanticKind
from semantic_change_dialog import SemanticChangeDialog, kind_text
from sound_change import NotationError, SoundChange
from sound_change_builder import SoundChangeBuilder
from theme import theme
from sound_change_catalog import (ANALOGY, FILLED_IN, FUSION, GRAMMATICALIZATION, LEVELING, POLYSEMY_KINDS, REANALYSIS, SEMANTIC, SEMANTIC_SPLIT,
                                  WORD_ORDER_SHIFT, CatalogEntry, catalog)
from sound_change_catalog_dialog import SoundChangeCatalogDialog
from widgets import Button, Card, EmptyState, PageHeader, label
from word_order_shift import WordOrderShift, add_word_order_shift, set_word_order_shift, word_order_before
from word_order_shift_dialog import WordOrderShiftDialog
from wordweaver_project import Language, Project

# The kinds of Change written in the notation box: Sound Changes, Category Changes like +Value Number: dual (DU),
# and Grammaticalizations like Grammaticalize ɡoɪŋ > suffix = Tense: +future (FUT).
# Every other kind shows its notation but can't be retyped. Save keeps only its name and description, and Build becomes Edit,
# which opens its own editor, one of EDITED_KINDS. A Leveling has nothing to edit but its Scope, so Build is off for it.
NOTATION_KINDS = (SoundChange, CategoryChange, GrammaticalizationChange)
# The Semantic Changes, splits, and mergers, which are added from the Semantic Change menu and edited in their own editor.
SEMANTIC_TYPES = (SemanticChange, SemanticSplit, SemanticMerger)
# A Category Change or a Grammaticalization is typed, but its builder is its editor too.
EDITED_KINDS = (CategoryChange, *SEMANTIC_TYPES, Analogy, InflectionClassMerge, ReanalysisChange, FusionChange, GrammaticalizationChange,
                WordOrderShift)
# Kinds that only change the Grammar, so Preview shows the Grammar before and after them. Other kinds preview the Entries they change.
GRAMMAR_ONLY = (CategoryChange, FusionChange)
PREVIEWED = (*SEMANTIC_TYPES, ReanalysisChange, *GRAMMAR_ONLY)
# The catalog's kinds the Add menu lists after Category and Semantic Changes, which it has its own items for.
MENU_KINDS = (LEVELING, ANALOGY, ChangeKind.INFLECTION_CLASS_MERGE, REANALYSIS, FUSION, GRAMMATICALIZATION, WORD_ORDER_SHIFT)

def change_text(change: LanguageChange, parent: Language | None=None) -> str:
    """One Change as a line in a list, like "p > b / V_V   Lenition: a sound softens", with "(off)" when it's turned off.

    Given the link's parent, it also shows a Scope that isn't plain Regular, like "[Sporadic: 2 Entries · verb]".
    """
    text = change.notation
    about = ": ".join(part for part in (change.name, change.description) if part)
    if about:
        text += f"   {about}"
    if parent is not None and change.scope != REGULAR:
        text += f"   [{scope_text(change.scope, parent)}]"
    if not change.enabled:
        text += "   (off)"
    return text

class ChangeList(QListWidget):
    """A list of Changes you can drag into a new order. It says when a drag has moved one, so the page can save the new order."""

    dropped = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None=None):
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def dropEvent(self, event: QDropEvent | None):
        super().dropEvent(event)
        self.dropped.emit()

    def ids(self) -> list[int]:
        """The IDs of the Changes, in the order the list shows them."""
        items = (self.item(row) for row in range(self.count()))
        return [item.data(Qt.ItemDataRole.UserRole) for item in items if item is not None]


class SoundChangesPage(QWidget):
    """Lists the Language Changes on the links into a daughter Language and lets you add, edit, remove, reorder, and turn them off.

    Edits go straight into the Project, like on every other page (ADR 0004). The daughter's Forms only change when it's Recalculated,
    which the page's Recalculate button asks the window for, so there's one place that applies Changes (ADR 0006).
    """

    # Sent after any edit to the Changes, so the window can say the daughter is out of date.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with the daughter to Recalculate it from its parents.
    recalculate_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, project: Project | None=None, daughter: Language | None=None, parent: QWidget | None=None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self._project: Project | None = None
        self._daughter: Language | None = None
        self.links: list[Descent] = []
        self.selected: LanguageChange | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        page_body = QWidget(scroll)
        scroll.setWidget(page_body)
        page_layout = QVBoxLayout(page_body)
        page_layout.setContentsMargins(32, 28, 32, 32)
        page_layout.setSpacing(16)

        # The header names the daughter, with Recalculate on the right, since that's what makes the Changes so.
        self.header = PageHeader("Sound Changes", "", page_body)
        self.recalculate_button = Button("Recalculate", "refresh-cw", "primary", parent=page_body,
                                         tooltip="Rebuild its inherited Entries from its parents with these Changes")
        self.recalculate_button.clicked.connect(self._on_recalculate)
        self.header.add_action(self.recalculate_button)
        page_layout.addWidget(self.header)
        # A Language that doesn't descend from another has no Changes to show.
        self.empty = EmptyState("git-compare-arrows", "No parent Language",
                                "Sound Changes are on the links into a daughter. Add a parent from the Overview to start.", page_body)
        page_layout.addWidget(self.empty)

        # The fields go on one card.
        self.card = Card(page_body)
        page_layout.addWidget(self.card)
        page_layout.addStretch()
        layout = self.card.content

        # First, which parent's link, when there's more than one.
        self.link_picker = QComboBox(self)
        self.link_picker.currentIndexChanged.connect(self._on_link_picked)
        layout.addWidget(self.link_picker)
        self.help = label("", "muted", self)
        self.help.setWordWrap(True)
        layout.addWidget(self.help)

        # Then the Changes, in the order they run. Drag one to move it, and untick it to turn it off.
        self.list = ChangeList(self)
        self.list.setMinimumHeight(140)
        self.list.currentItemChanged.connect(self._on_picked)
        self.list.itemChanged.connect(self._on_switched)
        self.list.dropped.connect(self._on_dropped)
        # A Change that isn't written in notation, like a Fusion or a Reanalysis, has its own editor, which a double-click opens.
        self.list.itemDoubleClicked.connect(self._on_double_clicked)
        theme.changed.connect(self._style_items)
        # The buttons for the picked Change sit next to the list, so the rows under it stay narrow enough for a small window.
        list_row = QHBoxLayout()
        list_row.addWidget(self.list, 1)
        picked_column = QVBoxLayout()
        self.up_button = Button(icon="arrow-up", tooltip="Run this Change earlier", parent=self)
        self.up_button.clicked.connect(lambda: self.move_change(-1))
        picked_column.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", tooltip="Run this Change later", parent=self)
        self.down_button.clicked.connect(lambda: self.move_change(1))
        picked_column.addWidget(self.down_button)
        self.remove_button = Button(icon="trash-2", variant="danger", tooltip="Remove this Change", parent=self)
        self.remove_button.clicked.connect(self.remove_change)
        picked_column.addWidget(self.remove_button)
        picked_column.addStretch()
        list_row.addLayout(picked_column)
        layout.addLayout(list_row)

        # Now the form: the notation, then the technical name and plain description.
        self.notation_input = IpaLineEdit(self)
        self.notation_input.setObjectName("IpaInput")
        self.notation_input.setPlaceholderText("Like p > b / V_V")
        self.notation_input.textChanged.connect(self._check_notation)
        self.notation_input.returnPressed.connect(self.save_change)
        # Build fills in the notation by asking plain questions, so it sits next to it, which keeps the button row narrow.
        notation_row = QHBoxLayout()
        notation_row.addWidget(self.notation_input, 1)
        self.builder_button = Button("Build", "wand-sparkles", tooltip="Build a Change by answering plain questions, no notation needed",
                                     parent=self)
        self.builder_button.clicked.connect(self.open_builder)
        notation_row.addWidget(self.builder_button)
        # Kinds that aren't typed in notation are added from one menu next to it, where the notation box can give up the room:
        # a Category Change from its builder, a Semantic Change of each named kind, and the kinds that have their own editor.
        self.add_menu_button = Button("Add", "list-plus", parent=self)
        self.add_menu_button.setToolTip("Add a Change that isn't written in notation, like a Category Change or Broadening")
        self.add_menu = QMenu(self.add_menu_button)
        self.category_action = self.add_menu.addAction("Category Change…")
        if self.category_action is not None:
            self.category_action.setToolTip("Add or remove a Grammatical Category or Value, no notation needed")
            self.category_action.triggered.connect(self.open_category_builder)
        # Each Semantic kind shows its technical name next to its plain description.
        self.semantic_menu = self.add_menu.addMenu("Semantic Change")
        assert self.semantic_menu is not None
        for kind in SemanticKind:
            action = self.semantic_menu.addAction(kind_text(kind))
            if action is not None:
                action.triggered.connect(lambda checked=False, kind=kind: self.add_semantic(kind))
        # Then the two for Polysemy, which split a word's meanings into separate Entries or merge two of them (polysemy.py).
        self.semantic_menu.addSeparator()
        for change_kind in POLYSEMY_KINDS:
            action = self.semantic_menu.addAction(f"{polysemy_text(change_kind)}…")
            if action is not None:
                action.triggered.connect(lambda checked=False, change_kind=change_kind: self.add_polysemy(change_kind))
        self.add_menu.addSeparator()
        for entry in catalog(None):
            if entry.kind in MENU_KINDS:
                action = self.add_menu.addAction(f"{entry.name}…" if entry.kind in FILLED_IN else entry.name)
                if action is not None:
                    action.setToolTip(entry.description)
                    action.triggered.connect(lambda checked=False, entry=entry: self.add_from_catalog(entry))
        self.add_menu_button.setMenu(self.add_menu)
        notation_row.addWidget(self.add_menu_button)
        layout.addLayout(notation_row)
        names = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Name, like Lenition")
        names.addWidget(self.name_input, 1)
        self.description_input = QLineEdit(self)
        self.description_input.setPlaceholderText("Plain description, like a sound softens")
        names.addWidget(self.description_input, 2)
        layout.addLayout(names)
        # The Scope is picked in its own dialog, and saved as soon as it's picked.
        # Preview and Trace only look, so they sit with it, apart from the buttons that edit, which keeps both rows narrow.
        scope_row = QHBoxLayout()
        self.scope_label = label("", "muted", self)
        self.scope_label.setWordWrap(True)
        scope_row.addWidget(self.scope_label, 1)
        self.scope_button = Button("Scope", "funnel", "ghost", tooltip="Pick which Entries the Change applies to", parent=self)
        self.scope_button.clicked.connect(self.edit_scope)
        scope_row.addWidget(self.scope_button)
        self.preview_button = Button("Preview", "eye", "ghost", tooltip="See what the Change in the form would do to every Entry", parent=self)
        self.preview_button.clicked.connect(self.preview)
        scope_row.addWidget(self.preview_button)
        self.trace_button = Button("Trace", "history", "ghost", tooltip="Step one Entry through the Changes", parent=self)
        self.trace_button.clicked.connect(self.trace)
        scope_row.addWidget(self.trace_button)
        layout.addLayout(scope_row)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)

        # Then the buttons for the Change.
        buttons = QHBoxLayout()
        self.add_button = Button("Add Change", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_change)
        buttons.addWidget(self.add_button)
        self.catalog_button = Button("From Catalog", "book-open", parent=self)
        self.catalog_button.setToolTip("Pick a common kind of change, like Lenition, Leveling, Analogy, or Fusion, and adjust its template")
        self.catalog_button.clicked.connect(self.open_catalog)
        buttons.addWidget(self.catalog_button)
        self.save_button = Button("Save Changes", "save", parent=self)
        self.save_button.clicked.connect(self.save_change)
        buttons.addWidget(self.save_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.set_language(project, daughter)

    def set_language(self, project: Project | None, daughter: Language | None):
        """Show the Changes on the links into `daughter`, keeping the picked link and Change when it's the same daughter."""
        same = project is self._project and daughter is self._daughter
        link, selected = (self.link, self.selected) if same else (None, None)
        self._project = project
        self._daughter = daughter
        self.links = project.descents.links_into(daughter) if project is not None and daughter is not None else []
        self.link_picker.blockSignals(True)
        self.link_picker.clear()
        for descent in self.links:
            self.link_picker.addItem(f"From {self._parent_of(descent).name}", descent.id)
        if link in self.links:
            self.link_picker.setCurrentIndex(self.links.index(link))
        self.link_picker.blockSignals(False)
        self.link_picker.setVisible(len(self.links) > 1)
        self.card.setVisible(bool(self.links))
        self.empty.setVisible(not self.links)
        self.recalculate_button.setVisible(bool(self.links))
        if daughter is None:
            self.header.subtitle.setText("")
        elif self.links:
            parents = ", ".join(self._parent_of(descent).name for descent in self.links)
            self.header.subtitle.setText(f"The Changes from {parents} into {daughter.name}, in the order they run.")
        else:
            self.header.subtitle.setText(f"{daughter.name} doesn't descend from another Language.")
        self._on_link_picked()
        if selected is not None and selected in self.changes():
            self._refresh(selected)

    @property
    def project(self) -> Project:
        # Only asked for once there's a link to edit, which needs a Project.
        assert self._project is not None
        return self._project

    @property
    def daughter(self) -> Language:
        assert self._daughter is not None
        return self._daughter

    def _parent_of(self, descent: Descent) -> Language:
        return self.project.descents.parent_of(descent)

    def _on_recalculate(self):
        if self._daughter is not None:
            self.recalculate_requested.emit(self._daughter)

    @property
    def link(self) -> Descent | None:
        """The link whose Changes are showing."""
        index = self.link_picker.currentIndex()
        return self.links[index] if 0 <= index < len(self.links) else None

    def changes(self) -> list[LanguageChange]:
        link = self.link
        return self.project.descents.changes(link) if link is not None else []

    def add_change(self):
        link = self.link
        if link is None:
            return
        try:
            if is_grammaticalization_notation(self.notation_input.text()):
                change = self.project.descents.add_grammaticalization(link, self.notation_input.text(), self.name_input.text(),
                                                                      self.description_input.text())
            elif is_category_notation(self.notation_input.text()):
                change = self.project.descents.add_category_change(link, self.notation_input.text(), self.name_input.text(),
                                                                   self.description_input.text())
            else:
                change = self.project.descents.add_sound_change(link, self.notation_input.text(), self.name_input.text(),
                                                                self.description_input.text())
        except NotationError as e:
            self._show_error(str(e))
            return
        self._refresh(change)

    def open_catalog(self):
        """Pick a kind of change from the catalog and add its template. Picking a Fusion asks which Affixes it merges."""
        dialog = SoundChangeCatalogDialog(self, catalog(None))
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.picked is not None:
            self.add_from_catalog(dialog.picked)
        dialog.deleteLater()

    def add_from_catalog(self, entry: CatalogEntry):
        """Add a catalog entry's template Changes to the link, with its name and description, and pick the first one to edit.

        If the template can't be read for this parent, like when it has no Class labelled V, nothing's added.
        The template goes in the form instead, with what's wrong, so you can fix it and add it yourself.
        A kind that's filled in by its own dialog, like a Fusion or a Semantic Change, opens it, and isn't added if that's cancelled.
        """
        # A kind that's filled in by its own dialog opens it.
        if entry.kind == FUSION:
            self.open_fusion(name=entry.name, description=entry.description)
            return
        if entry.kind == REANALYSIS:
            self.edit_reanalysis(new=True)
            return
        if entry.kind == WORD_ORDER_SHIFT:
            self.open_word_order(name=entry.name, description=entry.description)
            return
        if entry.kind == GRAMMATICALIZATION:
            self.open_grammaticalization_builder(new=True, name=entry.name, description=entry.description)
            return
        link = self.link
        if link is None:
            return
        if entry.kind == SEMANTIC and entry.semantic_kind is not None:
            self.add_semantic(entry.semantic_kind)
            return
        if entry.kind in POLYSEMY_KINDS:
            self.add_polysemy(entry.kind)
            return
        if entry.needs_classes:
            kind = ChangeKind.ANALOGY if entry.kind == ANALOGY else ChangeKind.INFLECTION_CLASS_MERGE
            dialog = ClassChangeDialog(self.project.descents.parent_of(link), kind, parent=self, entry=entry)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.add_class_change(entry, dialog.classes(), dialog.name(), dialog.description())
            return
        try:
            added = entry.add_to(self.project.descents, link)
        except NotationError as e:
            self._refresh(None)
            self.notation_input.setText(entry.changes[0])
            self.name_input.setText(entry.name)
            self.description_input.setText(entry.description)
            self._show_error(str(e))
            return
        self._refresh(added[0])

    # Analogy and Inflection Class Merge.

    def add_class_change(self, entry: CatalogEntry, classes: Sequence[InflectionClass], name: str | None=None,
                         description: str | None=None) -> LanguageChange | None:
        """Add an Analogy or Inflection Class Merge from its catalog entry, with the picked Classes, and pick it, so its Scope is next.

        It takes the entry's name and description unless others are given. Says what's wrong instead if the Classes can't be used.
        """
        link = self.link
        if link is None:
            return None
        try:
            [change] = entry.add_to(self.project.descents, link, classes=classes)
        except ValueError as e:
            self._show_error(str(e))
            return None
        if name is not None:
            change.name = name
        if description is not None:
            change.description = description
        self._refresh(change)
        return change

    def edit_class_change(self, change: LanguageChange | None):
        """Pick other Classes for an Analogy or Inflection Class Merge, and its name and description. Other kinds are edited in the form."""
        link = self.link
        if link is None or not isinstance(change, (Analogy, InflectionClassMerge)):
            return
        dialog = ClassChangeDialog(self.project.descents.parent_of(link), change.kind, change, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        model, merged, into = dialog.model(), dialog.merged(), dialog.into()
        if isinstance(change, Analogy) and model is not None:
            self.project.descents.set_analogy_model(change, model)
        elif isinstance(change, InflectionClassMerge) and merged is not None and into is not None:
            self.project.descents.set_class_merge(change, merged, into)
        change.name = dialog.name()
        change.description = dialog.description()
        self._refresh(change)
    def semantic_dialog(self, change: SemanticChange | None=None, kind: SemanticKind=SemanticKind.BROADENING) -> SemanticChangeDialog | None:
        """The editor for a Semantic Change on the link, or for a new one of `kind`, which goes on the end. None if there's no link."""
        link = self.link
        if link is None:
            return None
        return SemanticChangeDialog(self.project, link, change, kind, parent=self)

    def add_semantic(self, kind: SemanticKind):
        """Write a new Semantic Change of a kind in its editor, and add it to the link if it's OK'd."""
        dialog = self.semantic_dialog(kind=kind)
        if dialog is not None and dialog.exec() == QDialog.DialogCode.Accepted and dialog.change is not None:
            self._refresh(dialog.change)

    def edit_semantic(self):
        """Open the picked Semantic Change in its editor, and save it if it's OK'd."""
        change = self.selected
        if not isinstance(change, SemanticChange):
            return
        dialog = self.semantic_dialog(change)
        if dialog is not None and dialog.exec() == QDialog.DialogCode.Accepted:
            self._refresh(change)

    # The Semantic split and merger (polysemy.py).

    def polysemy_dialog(self, kind: ChangeKind, change: SemanticSplit | SemanticMerger | None=None) -> SplitDialog | MergerDialog | None:
        """The editor for a split or merger on the link, or for a new one of `kind`, which goes on the end. None if there's no link."""
        link = self.link
        if link is None:
            return None
        if kind == SEMANTIC_SPLIT:
            return SplitDialog(self.project, link, change if isinstance(change, SemanticSplit) else None, parent=self)
        return MergerDialog(self.project, link, change if isinstance(change, SemanticMerger) else None, parent=self)

    def add_polysemy(self, kind: ChangeKind):
        """Pick the Definitions of a new split or merger in its editor, and add it to the link if it's OK'd."""
        dialog = self.polysemy_dialog(kind)
        if dialog is not None and dialog.exec() == QDialog.DialogCode.Accepted and dialog.change is not None:
            self._refresh(dialog.change)

    def edit_polysemy(self):
        """Open the picked split or merger in its editor, and save it if it's OK'd."""
        change = self.selected
        if not isinstance(change, (SemanticSplit, SemanticMerger)):
            return
        dialog = self.polysemy_dialog(change.kind, change)
        if dialog is not None and dialog.exec() == QDialog.DialogCode.Accepted:
            self._refresh(change)

    def save_change(self):
        """Save the form into the picked Change, or add a new one if none is picked."""
        change = self.selected
        if change is not None and not isinstance(change, NOTATION_KINDS):
            # Other kinds, like a Leveling or a Semantic Change, aren't typed, so only the name and description are saved here.
            # Their own editor changes the rest.
            self._save_names(change)
            return
        if not isinstance(change, NOTATION_KINDS):
            self.add_change()
            return
        text = self.notation_input.text()
        try:
            # A Change keeps its kind, so a Sound Change can't be rewritten as a Category Change, or the other way around.
            if (isinstance(change, CategoryChange) != is_category_notation(text)
                    or isinstance(change, GrammaticalizationChange) != is_grammaticalization_notation(text)):
                raise NotationError("A Change keeps its kind. Remove it and add the new one instead")
            if isinstance(change, GrammaticalizationChange):
                self.project.descents.set_grammaticalization_notation(change, text)
            elif isinstance(change, CategoryChange):
                self.project.descents.set_category_notation(change, text)
            else:
                self.project.descents.set_notation(change, text)
        except NotationError as e:
            self._show_error(str(e))
            return
        change.name = self.name_input.text()
        change.description = self.description_input.text()
        self._refresh(change)

    def _save_names(self, change: LanguageChange):
        change.name = self.name_input.text()
        change.description = self.description_input.text()
        self._refresh(change)

    def edit_scope(self):
        """Open the Scope dialog for the picked Change, and save the Scope if it's OK'd."""
        change, link = self.selected, self.link
        if change is None or link is None:
            return
        dialog = ScopeDialog(self.project.descents.parent_of(link), change.scope, self)
        if dialog.exec() == ScopeDialog.DialogCode.Accepted:
            self.set_scope(dialog.scope())

    def set_scope(self, scope: Scope):
        """Give the picked Change a new Scope."""
        if self.selected is None:
            return
        self.project.descents.set_scope(self.selected, scope)
        self._refresh(self.selected)

    def edit_reanalysis(self, new: bool=False):
        """Open the Reanalysis editor for the picked Reanalysis, or for a new one with `new`, which goes on the end of the link."""
        link = self.link
        change = self.selected if isinstance(self.selected, ReanalysisChange) and not new else None
        if link is None or (change is None and not new):
            return
        dialog = ReanalysisDialog(self.project, link, change, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._refresh(dialog.change)
        dialog.deleteLater()

    def open_builder(self):
        """Build a Change in plain language, starting from the picked Change or what's in the notation box, and save it.

        A picked Reanalysis opens its own editor instead.
        """
        link = self.link
        if link is None:
            return
        if self.edit_selected():
            return
        builder = SoundChangeBuilder(self.project, link, self.notation_input.text(), self)
        if builder.exec() == QDialog.DialogCode.Accepted and builder.rule() is not None:
            self.notation_input.setText(builder.notation())
            self.save_change()
        builder.deleteLater()

    def open_category_builder(self):
        """Build a Category Change by picking what to add or remove, starting from the picked one or the notation box, and save it."""
        link = self.link
        if link is None:
            return
        builder = CategoryChangeBuilder(self.project, link, self._place(), self.notation_input.text(), self)
        if builder.exec() == QDialog.DialogCode.Accepted:
            self.notation_input.setText(builder.notation())
            if isinstance(self.selected, CategoryChange):
                self.save_change()
            else:
                self.add_change()
        builder.deleteLater()

    def open_grammaticalization_builder(self, new: bool=False, name: str="", description: str=""):
        """Build a Grammaticalization by picking the word and what its Affix marks (#119), and save it.

        It edits the picked one, or with `new` adds one on the end with `name` and `description`, like the catalog's.
        """
        link = self.link
        if link is None:
            return
        editing = isinstance(self.selected, GrammaticalizationChange) and not new
        start = self.notation_input.text() if editing or is_grammaticalization_notation(self.notation_input.text()) else ""
        builder = GrammaticalizationBuilder(self.project, link, self._place() if editing else None, start, self)
        if builder.exec() == QDialog.DialogCode.Accepted:
            if editing:
                self.notation_input.setText(builder.notation())
                self.save_change()
            else:
                try:
                    change = self.project.descents.add_grammaticalization(link, builder.notation(), name, description)
                except NotationError as e:
                    self._show_error(str(e))
                else:
                    self._refresh(change)
        builder.deleteLater()

    def _place(self) -> int | None:
        # Where Category and Grammaticalization notation is read: at the picked Change of that kind, or the end for a new one.
        changes = self.changes()
        grammatical = isinstance(self.selected, (CategoryChange, GrammaticalizationChange))
        return changes.index(self.selected) if grammatical and self.selected in changes else None

    def remove_change(self):
        if self.selected is None:
            return
        self.project.descents.remove_change(self.selected)
        self._refresh(None)

    def move_change(self, step: int):
        """Move the picked Change `step` places, so -1 runs it one Change earlier."""
        change = self.selected
        if change is None:
            return
        index = self.changes().index(change) + step
        if index < 0:
            return
        self.project.descents.move_change(change, index)
        self._refresh(change)

    def _on_switched(self, item: QListWidgetItem):
        # The box is the switch, so ticking it turns the Change on and unticking turns it off.
        change = self._change_for(item)
        if change is None:
            return
        enabled = item.checkState() == Qt.CheckState.Checked
        if enabled == change.enabled:
            return
        change.enabled = enabled
        self.list.blockSignals(True)
        self._style_item(item, change)
        self.list.blockSignals(False)
        self.changed.emit()

    def _on_dropped(self):
        # A drag moved a Change in the list, so put the link's Changes in the order the list shows now.
        changes = {change.id: change for change in self.changes()}
        for index, id in enumerate(self.list.ids()):
            change = changes.get(id)
            if change is not None:
                self.project.descents.move_change(change, index)
        # The dragged Change is the list's current one, so it stays picked.
        self._refresh(self._change_for(self.list.currentItem()) or self.selected)
    def preview(self):
        """Show what the notation in the form would do to every Entry: as an edit to the picked Change, or as a new one on the end."""
        link = self.link
        text = self.notation_input.text()
        if link is None:
            return
        change = self.selected
        if change is not None and not isinstance(change, NOTATION_KINDS):
            self._preview_selected(link, change)
            return
        if not text.strip():
            self._show_error("Write a Change to preview, like p > b / V_V")
            return
        if is_grammaticalization_notation(text):
            # A Grammaticalization makes an Affix and a rule, so its preview is the Grammar before and after it too.
            try:
                preview_grammaticalization(self.project, link, text, self._place(), self).exec()
            except NotationError as e:
                self._show_error(str(e))
            return
        if is_category_notation(text):
            # A Category Change only changes the Grammar, so its preview is the Grammar before and after it.
            try:
                preview_category_change(self.project, link, text, self._place(), self).exec()
            except NotationError as e:
                self._show_error(str(e))
            return
        try:
            if isinstance(self.selected, SoundChange):
                rows = self.project.descents.preview_change(self.selected, text)
            else:
                rows = self.project.descents.preview_notation(link, text)
        except NotationError as e:
            self._show_error(str(e))
            return
        PreviewDialog(self.project, link, text.strip(), rows, self).exec()

    def _preview_selected(self, link: Descent, change: LanguageChange):
        # A picked Change that isn't typed is previewed as it is. One that only changes the Grammar, like a Fusion, shows the Grammar
        # before and after it (Descents.preview_grammar), and every other kind the Entries it changes (Descents.preview_change),
        # like a Semantic Change's new meanings, or the words a Reanalysis would have to skip.
        descents = self.project.descents
        if isinstance(change, GRAMMAR_ONLY):
            changes = self.changes()
            before, after = descents.preview_grammar(link, change, changes.index(change) if change in changes else None)
            GrammarPreviewDialog(change.notation, before, after, self).exec()
            return
        if isinstance(change, SemanticChange):
            title = f"{change.semantic_kind.title} {change.notation}"
        elif isinstance(change, (SemanticSplit, SemanticMerger)):
            title = f"{change.name or polysemy_text(change.kind)} {change.notation}"
        else:
            title = change.notation
        PreviewDialog(self.project, link, title, descents.preview_change(change), self).exec()

    def trace(self):
        """Step one of the parent's Entries through the link's Changes."""
        link = self.link
        if link is not None:
            TraceDialog(self.project, link, parent=self).exec()

    def _on_link_picked(self):
        link = self.link
        if link is not None:
            parent = self.project.descents.parent_of(link)
            self.help.setText(f"Write each one like p > b / V_V. Classes like V and C are {parent.name}'s, # is the edge of a word, "
                              "and ∅ (or 0) is nothing. Braces name syllable positions and Suprasegmentals, like k > x / {Coda}, "
                              "V > ə / {unstressed}, or V > {tone ˩} / _b. They run from top to bottom, each on what the ones before it made. "
                              "Add has the kinds that aren't typed: Category Changes, which add or remove a Grammatical Category or Value, "
                              "like +Value Number: dual (DU), and Semantic Changes, which give words new meanings, like Broadening. "
                              "A Grammaticalization turns a word into an Affix, like Grammaticalize ɡoɪŋ > suffix = Tense: +future (FUT). "
                              "Drag a Change to run it earlier or later, and untick it to turn it off without removing it. "
                              "Leveling, from the catalog, makes the Irregular Forms the Changes before it made regular again. "
                              "Analogy and Inflection Class Merge, from the catalog too, move words between Inflection Classes. "
                              "Double-click one to pick other Classes. "
                              f"Preview or Trace to see what they would do, and Recalculate, at the top, to make it so in {self.daughter.name}.")
        self._refresh(None)

    def _refresh(self, picked: LanguageChange | None):
        # Refill the list, keeping `picked` selected, and clear the form when nothing is.
        self.list.blockSignals(True)
        self.list.clear()
        for change in self.changes():
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, change.id)
            # Items can be dragged, but not dropped onto, so a drop always lands between two Changes.
            item.setFlags((item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsDragEnabled) & ~Qt.ItemFlag.ItemIsDropEnabled)
            self._style_item(item, change)
            self.list.addItem(item)
            if change is picked:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self._pick(picked)
        # Every edit ends up here, so the window hears about all of them. Picking another link sends it too, which does no harm.
        self.changed.emit()

    def _style_item(self, item: QListWidgetItem, change: LanguageChange):
        # Changes that are off are greyed out and say so, so you can spot them at a glance. Any Scope that isn't plain Regular shows too.
        link = self.link
        item.setText(change_text(change, self.project.descents.parent_of(link) if link is not None else None))
        item.setCheckState(Qt.CheckState.Checked if change.enabled else Qt.CheckState.Unchecked)
        item.setForeground(QColor(theme.color("text" if change.enabled else "muted")))
        item.setToolTip("On. Untick to turn it off. Drag it to run it earlier or later." if change.enabled else
                        "Off, so Recalculation skips it. Tick to turn it back on.")

    def _style_items(self):
        # The theme changed, so recolor the items to match.
        self.list.blockSignals(True)
        for row in range(self.list.count()):
            item = self.list.item(row)
            change = self._change_for(item) if item is not None else None
            if item is not None and change is not None:
                self._style_item(item, change)
        self.list.blockSignals(False)

    def _change_for(self, item: QListWidgetItem | None) -> LanguageChange | None:
        id = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return next((c for c in self.changes() if c.id == id), None)

    def _on_picked(self, item: QListWidgetItem | None):
        self._pick(self._change_for(item))

    def _pick(self, change: LanguageChange | None):
        self.selected = change
        self.notation_input.blockSignals(True)
        self.notation_input.setText(change.notation if change is not None else "")
        self.notation_input.blockSignals(False)
        self.name_input.setText(change.name if change is not None else "")
        self.description_input.setText(change.description if change is not None else "")
        self.save_button.setEnabled(change is not None)
        # Sound and Category Changes are written in notation. Other kinds, like a Leveling, show theirs but can't be rewritten.
        written = change is None or isinstance(change, NOTATION_KINDS)
        self.notation_input.setReadOnly(not written)
        # Preview shows the Entries before and after a Change, or the Grammar for one that only changes the Grammar.
        # Kinds that only change Paradigms, like a Leveling, have nothing either one shows.
        self.preview_button.setEnabled(written or isinstance(change, PREVIEWED))
        self._pick_kind(change, written)
        self.remove_button.setEnabled(change is not None)
        changes = self.changes()
        index = changes.index(change) if change in changes else -1
        self.up_button.setEnabled(index > 0)
        self.down_button.setEnabled(0 <= index < len(changes) - 1)
        # A merge takes its whole Class, and a Category Change only changes the Grammar, so neither has Entries to pick.
        # A Syntactic Change, like a Word Order Shift, changes the whole Language, so it has no Scope (see LanguageChange.has_scope).
        self.scope_button.setEnabled(change is not None and change.has_scope
                                     and not isinstance(change, (InflectionClassMerge, CategoryChange, GrammaticalizationChange)))
        link = self.link
        if change is not None and not change.has_scope:
            self.scope_label.setText("Scope: the whole Language. It reorders every carried Sentence it can.")
        elif isinstance(change, GrammaticalizationChange):
            carries = link is not None and self.project.descents.grammar_link(self.daughter) is link
            self.scope_label.setText("Scope: the word it turns into an Affix." if carries else
                                     f"Scope: the word it turns into an Affix. Only {self.daughter.name}'s first link carries its Grammar, "
                                     "so no rule attaches the Affix here.")
        elif isinstance(change, CategoryChange):
            carries = link is not None and self.project.descents.grammar_link(self.daughter) is link
            self.scope_label.setText("Scope: the whole Grammar." if carries else
                                     f"Only {self.daughter.name}'s first link carries its Grammar, so this Change does nothing here.")
        elif change is not None and link is not None:
            self.scope_label.setText(f"Scope: {scope_text(change.scope, self.project.descents.parent_of(link))}")
        else:
            self.scope_label.setText("Scope: Regular. Add the Change first to pick its Scope.")
        self._show_error("")

    # Fusion (#123). Its Affixes are picked in FusionDialog, so the notation box only shows it, and Build becomes Edit.

    def open_fusion(self, change: FusionChange | None=None, name: str=FUSION_NAME, description: str=FUSION_DESCRIPTION):
        """Add a Fusion, or edit the picked one, in the Fusion dialog, and pick it."""
        link = self.link
        if link is None:
            return
        dialog = FusionDialog(self.project, link, change, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.first is not None and dialog.second is not None:
            descents = self.project.descents
            if change is None:
                change = descents.add_fusion(link, dialog.first, dialog.second, name, description, form=dialog.form_text, gloss=dialog.gloss)
            else:
                descents.set_fusion(change, dialog.first, dialog.second, dialog.form_text, dialog.gloss)
            self._refresh(change)
        dialog.deleteLater()

    # Word Order Shift (#124). Its Word Orders and Parts of Speech are picked in WordOrderShiftDialog.

    def open_word_order(self, change: WordOrderShift | None=None, name: str="", description: str=""):
        """Add a Word Order Shift on the end, or edit `change`, in the Word Order Shift dialog, and pick it."""
        link = self.link
        if link is None:
            return
        descents = self.project.descents
        index = self.changes().index(change) if change is not None else None
        dialog = WordOrderShiftDialog(descents.parent_of(link), word_order_before(descents, link, index), change, self, name=name, description=description)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            old_order, new_order = dialog.orders()
            try:
                if change is None:
                    change = add_word_order_shift(descents, link, old_order, new_order, dialog.picked_verbs(), dialog.picked_nouns(),
                                                  dialog.name_input.text(), dialog.description_input.text())
                else:
                    set_word_order_shift(descents, change, old_order, new_order, dialog.picked_verbs(), dialog.picked_nouns())
                    change.name, change.description = dialog.name_input.text(), dialog.description_input.text()
            except ValueError as e:
                self._show_error(str(e))
            else:
                self._refresh(change)
        dialog.deleteLater()

    def _on_double_clicked(self, item: QListWidgetItem):
        # Kinds that have their own dialog open it.
        change = self._change_for(item)
        if change is not self.selected:
            self._pick(change)
        self.edit_selected()

    def edit_selected(self) -> bool:
        """Open the picked Change's own editor, for a kind that isn't written in notation, and say whether it has one."""
        change = self.selected
        if isinstance(change, FusionChange):
            self.open_fusion(change)
        elif isinstance(change, ReanalysisChange):
            self.edit_reanalysis()
        elif isinstance(change, (Analogy, InflectionClassMerge)):
            self.edit_class_change(change)
        elif isinstance(change, SemanticChange):
            self.edit_semantic()
        elif isinstance(change, (SemanticSplit, SemanticMerger)):
            self.edit_polysemy()
        elif isinstance(change, CategoryChange):
            self.open_category_builder()
        elif isinstance(change, WordOrderShift):
            self.open_word_order(change)
        elif isinstance(change, GrammaticalizationChange):
            self.open_grammaticalization_builder()
        else:
            return False
        return True

    def _pick_kind(self, change: LanguageChange | None, written: bool):
        # A kind with its own editor, like a Fusion or a Reanalysis, can't be typed, so Build becomes Edit and opens it.
        # A Leveling has no editor, so Build is off for it.
        edits = isinstance(change, EDITED_KINDS)
        self.builder_button.setEnabled(written or edits)
        self.builder_button.setText("Edit" if edits else "Build")
        self.builder_button.setToolTip("Open this Change's own editor" if edits else "Build a Change by answering plain questions, no notation needed")

    def _check_notation(self, text: str):
        # Say what's wrong as it's typed, but not while the box is still empty.
        link = self.link
        if link is None or not text.strip() or (self.selected is not None and not isinstance(self.selected, NOTATION_KINDS)):
            self._show_error("")
            return
        try:
            if is_grammaticalization_notation(text):
                self.project.descents.read_grammaticalization_notation(link, text, self._place())
            elif is_category_notation(text):
                self.project.descents.read_category_notation(link, text, self._place())
            else:
                self.project.descents.read_notation(link, text)
        except NotationError as e:
            self._show_error(str(e))
            return
        self._show_error("")

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["ChangeList", "SoundChangesPage", "change_text"]
