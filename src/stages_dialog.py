# stages_dialog.py

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLineEdit, QListWidget,
                             QListWidgetItem, QMessageBox, QTableWidget, QTableWidgetItem, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                             QWidget)

from descent import Descent
from grammar import InflectionAction
from grammar_draft import RuleDraft
from icons import icon, pixmap
from intermediate_stage import IntermediateStage
from language_change import LanguageDraft
from promote import PromotionPlan, promotion_plan
from sound_changes_dialog import change_text
from theme import theme
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Language, Project

# What each row of the list is: a Stage by its ID, or a Change by its place on the link.
STAGE, CHANGE = "stage", "change"

def stage_place_text(stage: IntermediateStage) -> str:
    """Where a Stage sits, like "After 2 Changes", or "Before any Changes" at the start."""
    if stage.position == 0:
        return "Before any Changes"
    return f"After {stage.position} Change" + ("" if stage.position == 1 else "s")

def stage_icon() -> QIcon:
    """The Stage marker for a row of the list, which stays readable when the row is picked."""
    result = icon("milestone", "accent")
    result.addPixmap(pixmap("milestone", theme.colors.get("accent_text", "#ffffff")), QIcon.Mode.Selected)
    return result

def stage_grammar_rows(language: LanguageDraft) -> list[tuple[str, list[str]]]:
    """A Stage's Grammar as groups of lines, like ("Grammatical Categories", ["Number: singular (SG), plural (PL)"]).

    Inflection rules show their Affix's Form at the Stage, since the Affix is an Entry that the Changes before it shaped too.
    """
    grammar = language.grammar
    parts = {p.key: p.name for p in grammar.parts_of_speech}
    rows = [("Word Order and Morphological Type", [f"Word Order: {grammar.word_order.name}",
                                                    f"Morphological Type: {grammar.morphological_type.name.lower()}"])]
    rows.append(("Parts of Speech", [p.name for p in grammar.parts_of_speech] or ["None"]))
    categories = []
    for category in grammar.categories:
        values = ", ".join(f"{v.name} ({v.abbreviation})" if v.abbreviation else v.name for v in category.values) or "no Values"
        applies = ", ".join(parts[k] for k in category.part_of_speech_keys if k in parts)
        categories.append(f"{category.name}: {values}" + (f", for {applies}" if applies else ""))
    rows.append(("Grammatical Categories", categories or ["None"]))
    classes = []
    for inflection_class in grammar.inflection_classes:
        owner = parts.get(inflection_class.part_of_speech_key, "")
        rules = "; ".join(_stage_rule_text(rule, language) for rule in inflection_class.rules) or "no rules"
        classes.append(f"{owner} {inflection_class.name}: {rules}")
    rows.append(("Inflection Classes and rules", classes or ["None"]))
    return rows

def _stage_rule_text(rule: RuleDraft, language: LanguageDraft) -> str:
    # A rule like "plural +/i/", or "past i → a" for a Root change.
    values = ", ".join(value.name for key in rule.value_keys if (value := language.grammar.value(key)) is not None)
    if rule.action is InflectionAction.ROOT_CHANGE:
        before = rule.change_from.symbol if rule.change_from is not None else "?"
        after = rule.change_to.symbol if rule.change_to is not None else "∅"
        return f"{values} {before} → {after}"
    affix = language.entry(rule.affix_id)
    return f"{values} +/{affix.form}/" if affix is not None else f"{values} + (no Affix)"
# What to do with the Exceptions attached at a Stage that's being removed.
MOVE_TO_END, DROP = "end", "drop"

def ask_about_exceptions(parent: QWidget, stage: IntermediateStage, count: int) -> str | None:
    """Ask what to do with the `count` Exceptions attached at a Stage you're removing: MOVE_TO_END, DROP, or None to keep the Stage."""
    box = QMessageBox(QMessageBox.Icon.Question, "Remove Stage", "", QMessageBox.StandardButton.Cancel, parent)
    ones = "one Exception is" if count == 1 else f"{count} Exceptions are"
    box.setText(f"{ones[0].upper()}{ones[1:]} attached at {stage.name}. What should happen to {'it' if count == 1 else 'them'}?")
    box.setInformativeText("At the end of the link, the Changes after the Stage no longer run on the Forms they keep. "
                           "Removed ones go back to what the Changes make the next time you Recalculate.")
    move = box.addButton("Move to the End", QMessageBox.ButtonRole.AcceptRole)
    drop = box.addButton("Remove Them" if count != 1 else "Remove It", QMessageBox.ButtonRole.DestructiveRole)
    box.setDefaultButton(move)
    box.exec()
    clicked = box.clickedButton()
    box.deleteLater()
    return MOVE_TO_END if clicked is move else DROP if clicked is drop else None

def _count(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"

def promotion_text(stage: IntermediateStage, plan: PromotionPlan) -> str:
    """What promoting a Stage does, for asking first."""
    parent, daughter = plan.parent.name, plan.daughter.name
    text = (f"{stage.name} becomes a Language between {parent} and {daughter}, with {parent}'s Lexicon as it is at the Stage. "
            f"The {_count(plan.before, 'Change', 'Changes')} before it go on the link from {parent} to {stage.name}, "
            f"and the {_count(plan.after, 'Change', 'Changes')} after it on the link from {stage.name} to {daughter}, in the same order.")
    if plan.moved:
        text += f" {_count(plan.moved, 'Exception', 'Exceptions')} at or before the Stage move into {stage.name} as hand edits."
    return text + f" {daughter} then shows out of date. Recalculating it gives the same Forms."

def ask_to_promote(parent: QWidget, stage: IntermediateStage, plan: PromotionPlan) -> bool:
    """Ask before promoting a Stage to a Language, saying what it does. True to go ahead."""
    box = QMessageBox(QMessageBox.Icon.Question, "Promote Stage", f"Promote {stage.name} to a Language?", QMessageBox.StandardButton.Cancel, parent)
    box.setInformativeText(promotion_text(stage, plan))
    promote = box.addButton("Promote", QMessageBox.ButtonRole.AcceptRole)
    box.setDefaultButton(promote)
    box.exec()
    clicked = box.clickedButton()
    box.deleteLater()
    return clicked is promote

class StagesDialog(QDialog):
    """Lists the Intermediate Stages on the links into a daughter Language, between its Changes, and shows the Lexicon and Grammar at each.

    You can add, rename, move, and remove Stages. Edits go straight into the Project.
    Nothing about a Stage is stored but its name and place, so its Lexicon and Grammar are worked out from the parent each time it's picked.
    """

    def __init__(self, project: Project, daughter: Language, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.daughter = daughter
        self.links = project.descents.links_into(daughter)
        self.selected: IntermediateStage | None = None
        # The Languages made by promoting Stages, so the window can say so when this closes.
        self.promoted: list[Language] = []
        self.setWindowTitle(f"Stages into {daughter.name}")

        # The fields go in a body that scrolls on a short screen, so the buttons below it always show.
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, which parent's link, when there's more than one.
        self.link_picker = QComboBox(self)
        for descent in self.links:
            self.link_picker.addItem(f"From {project.descents.parent_of(descent).name}", descent.id)
        self.link_picker.setVisible(len(self.links) > 1)
        self.link_picker.currentIndexChanged.connect(self._on_link_picked)
        layout.addWidget(self.link_picker)
        self.help = label("", "muted", self)
        self.help.setWordWrap(True)
        layout.addWidget(self.help)

        # Then the link from top to bottom: its Changes in order, with the Stages between them.
        self.list = QListWidget(self)
        self.list.setMinimumHeight(140)
        self.list.currentItemChanged.connect(self._on_picked)
        layout.addWidget(self.list)

        # Now the name, and the buttons for the Stage.
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Stage name, like Middle Proto-Test")
        self.name_input.returnPressed.connect(self.save_stage)
        layout.addWidget(self.name_input)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        buttons = QHBoxLayout()
        self.add_button = Button("Add Stage", "plus", "primary", tooltip="Add a Stage after the picked Change, or at the end", parent=self)
        self.add_button.clicked.connect(self.add_stage)
        buttons.addWidget(self.add_button)
        self.save_button = Button("Rename", "save", tooltip="Give the picked Stage this name", parent=self)
        self.save_button.clicked.connect(self.save_stage)
        buttons.addWidget(self.save_button)
        self.up_button = Button(icon="arrow-up", variant="ghost", tooltip="Move the Stage before the Change above it", parent=self)
        self.up_button.clicked.connect(lambda: self.move_stage(-1))
        buttons.addWidget(self.up_button)
        self.down_button = Button(icon="arrow-down", variant="ghost", tooltip="Move the Stage after the Change below it", parent=self)
        self.down_button.clicked.connect(lambda: self.move_stage(1))
        buttons.addWidget(self.down_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_stage)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        # Last, the picked Stage's Lexicon: each parent Entry's Form, and what it was at the Stage.
        # The Stage can become a full Language with that Lexicon, so the button for that goes next to it.
        title_row = QHBoxLayout()
        self.lexicon_title = label("", "muted", self)
        self.lexicon_title.setWordWrap(True)
        title_row.addWidget(self.lexicon_title, 1)
        self.promote_button = Button("Promote", "git-commit-vertical", tooltip="Turn the picked Stage into a full Language, "
                                     "splitting the link in two there", parent=self)
        self.promote_button.clicked.connect(self.promote_stage)
        title_row.addWidget(self.promote_button, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(title_row)
        self.table = QTableWidget(self)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setMinimumHeight(160)
        header = self.table.horizontalHeader()
        assert header is not None
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vertical = self.table.verticalHeader()
        assert vertical is not None
        vertical.hide()
        # The Grammar at the Stage goes on a tab next to the Lexicon, since it's worked out the same way.
        self.grammar_tree = QTreeWidget(self)
        self.grammar_tree.setHeaderHidden(True)
        self.grammar_tree.setRootIsDecorated(False)
        self.grammar_tree.setMinimumHeight(160)
        self.tabs = QTabWidget(self)
        self.tabs.addTab(self.table, "Lexicon")
        self.tabs.addTab(self.grammar_tree, "Grammar")
        layout.addWidget(self.tabs)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close.rejected.connect(self.reject)
        outer.addWidget(close)
        self._on_link_picked()
        self.name_input.setFocus()
        self.setMinimumWidth(480)
        fit_to_screen(self, self.body, available=available)

    @property
    def link(self) -> Descent | None:
        """The link whose Stages are showing."""
        index = self.link_picker.currentIndex()
        return self.links[index] if 0 <= index < len(self.links) else None

    def stages(self) -> list[IntermediateStage]:
        link = self.link
        return self.project.descents.stages(link) if link is not None else []

    def add_stage(self):
        """Add a Stage with the typed name, after the picked Change, at the picked Stage's place, or at the end."""
        link = self.link
        if link is None:
            return
        item = self.list.currentItem()
        position = None
        if item is not None:
            kind, value = item.data(Qt.ItemDataRole.UserRole)
            position = value + 1 if kind == CHANGE else (self.selected.position if self.selected is not None else None)
        try:
            stage = self.project.descents.add_stage(link, self.name_input.text(), position)
        except ValueError as e:
            self._show_error(str(e))
            return
        self._refresh(stage)

    def save_stage(self):
        """Rename the picked Stage, or add a new one if none is picked."""
        stage = self.selected
        if stage is None:
            self.add_stage()
            return
        try:
            self.project.descents.rename_stage(stage, self.name_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        self._refresh(stage)

    def move_stage(self, by: int):
        """Move the picked Stage past one Change, up (-1) or down (1)."""
        stage = self.selected
        if stage is None:
            return
        self.project.descents.move_stage(stage, stage.position + by)
        self._refresh(stage)

    def remove_stage(self):
        """Remove the picked Stage. If Exceptions are attached at it, ask whether they move to the end of the link or go too."""
        stage = self.selected
        if stage is None:
            return
        attached = self.project.descents.exceptions_at(stage)
        drop = False
        if attached:
            answer = ask_about_exceptions(self, stage, len(attached))
            if answer is None:
                return
            drop = answer == DROP
        self.project.descents.remove_stage(stage, drop_exceptions=drop)
        self._refresh(None)

    def promote_stage(self):
        """Promote the picked Stage to a full Language between the parent and the daughter, after asking first."""
        stage = self.selected
        if stage is None:
            return
        if not ask_to_promote(self, stage, promotion_plan(self.project.descents, stage)):
            return
        try:
            language = self.project.promote_stage(stage)
        except ValueError as e:
            self._show_error(str(e))
            return
        self.promoted.append(language)
        # The link now starts at the new Language, so its name in the picker changes.
        for index, descent in enumerate(self.links):
            self.link_picker.setItemText(index, f"From {self.project.descents.parent_of(descent).name}")
        self._on_link_picked()

    def _on_link_picked(self):
        link = self.link
        if link is not None:
            parent = self.project.descents.parent_of(link)
            self.help.setText(f"A Stage is a named point between the Changes, like Middle {parent.name}. "
                              f"Pick one to see {parent.name}'s Entries and Grammar as they were there, after the Changes above it. "
                              "Only its name and place are kept, so it always shows the Changes as they are now.")
        self._refresh(None)

    def _refresh(self, picked: IntermediateStage | None):
        # Refill the list from top to bottom, keeping `picked` selected, and show its Lexicon.
        link = self.link
        changes = self.project.descents.changes(link) if link is not None else []
        stages = self.stages()
        bold = QFont(self.list.font())
        bold.setBold(True)
        self.list.blockSignals(True)
        self.list.clear()
        for position in range(len(changes) + 1):
            for stage in (s for s in stages if min(s.position, len(changes)) == position):
                item = QListWidgetItem(stage_icon(), stage.name)
                item.setFont(bold)
                item.setData(Qt.ItemDataRole.UserRole, (STAGE, stage.id))
                self.list.addItem(item)
                if stage is picked:
                    self.list.setCurrentItem(item)
            if position < len(changes):
                item = QListWidgetItem(f"{position + 1}.  {change_text(changes[position])}")
                item.setData(Qt.ItemDataRole.UserRole, (CHANGE, position))
                self.list.addItem(item)
        self.list.blockSignals(False)
        self._pick(picked)

    def _on_picked(self, item: QListWidgetItem | None):
        stage = None
        if item is not None:
            kind, value = item.data(Qt.ItemDataRole.UserRole)
            if kind == STAGE:
                stage = next((s for s in self.stages() if s.id == value), None)
        self._pick(stage)

    def _pick(self, stage: IntermediateStage | None):
        self.selected = stage
        self.name_input.setText(stage.name if stage is not None else "")
        self.save_button.setEnabled(stage is not None)
        self.remove_button.setEnabled(stage is not None)
        self.promote_button.setEnabled(stage is not None)
        count = len(self.project.descents.changes(self.link)) if self.link is not None else 0
        self.up_button.setEnabled(stage is not None and stage.position > 0)
        self.down_button.setEnabled(stage is not None and stage.position < count)
        self._show_error("")
        self._show_lexicon(stage)

    def _show_lexicon(self, stage: IntermediateStage | None):
        # Show each parent Entry's Form next to what it was at the Stage. Nothing's stored, so it's worked out each time.
        self.table.clear()
        link = self.link
        self.grammar_tree.clear()
        if stage is None or link is None:
            self.lexicon_title.setText("Pick a Stage to see the Lexicon and Grammar as they were there.")
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            return
        parent = self.project.descents.parent_of(link)
        language = self.project.descents.stage_language(stage)
        # The Entries a split made by then come after the parent's, each with the Definitions it took (polysemy.py).
        drafts = (*language.entries, *language.made)
        self.lexicon_title.setText(f"{parent.name}'s Lexicon and Grammar at {stage.name}, {stage_place_text(stage).lower()}:")
        for name, lines in stage_grammar_rows(language):
            group = QTreeWidgetItem(self.grammar_tree, [name])
            group.setFont(0, self._bold())
            for line in lines:
                QTreeWidgetItem(group, [line])
            group.setExpanded(True)
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Gloss", parent.name, stage.name])
        self.table.setRowCount(len(drafts))
        kept = self._kept_here(link, stage)
        for row, draft in enumerate(drafts):
            # The Glosses are the ones at the Stage, so a Semantic Change before it shows, with what they were in the parent.
            glosses = ", ".join(g for d in draft.definitions for g in d.glosses) or "(no Gloss)"
            before = ", ".join(draft.earlier.glosses) or "(no Gloss)"
            gloss_item = QTableWidgetItem(glosses if glosses == before else f"{glosses}  (was {before})")
            if draft.made_by is not None:
                gloss_item.setToolTip(f"Split off from /{draft.earlier.form}/ before {stage.name}, as an Entry of its own.")
            elif glosses != before:
                gloss_item.setToolTip(f"A Semantic Change before {stage.name} changed what it means. In {parent.name} it's {before}.")
            self.table.setItem(row, 0, gloss_item)
            self.table.setItem(row, 1, QTableWidgetItem(f"/{draft.earlier.form}/" if draft.earlier.form else "(no Form yet)"))
            item = QTableWidgetItem(f"/{draft.form}/" if draft.form else "(no Form yet)")
            # A Form kept by an Exception at this Stage or an earlier one is marked, since the Changes didn't make it.
            if draft.earlier.id in kept:
                item.setText(item.text() + "  ✎")
                item.setToolTip(f"Kept by an Exception at {kept[draft.earlier.id]}")
            self.table.setItem(row, 2, item)

    def _kept_here(self, link: Descent, stage: IntermediateStage) -> dict[int, str]:
        # The parent Entries whose Form an Exception keeps at this Stage or one before it, with that Stage's name.
        descents = self.project.descents
        stages = descents.stages(link)
        kept = {}
        for exception in descents.exceptions(link):
            at = descents.exception_stage(exception)
            if exception.form is None or at is None or stages.index(at) > stages.index(stage):
                continue
            for etymon in descents.entry_of(exception).etymons:
                if etymon.descent_id == link.id:
                    kept[etymon.earlier_entry_id] = at.name
        return kept

    def _bold(self) -> QFont:
        font = QFont(self.grammar_tree.font())
        font.setBold(True)
        return font

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["DROP", "MOVE_TO_END", "StagesDialog", "ask_about_exceptions", "ask_to_promote", "promotion_text", "stage_grammar_rows",
           "stage_place_text"]
