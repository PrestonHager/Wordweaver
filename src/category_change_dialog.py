# category_change_dialog.py
#
# The dialogs for Category Changes (category_change.py): one that builds a Change by picking what to add or remove, so you don't need its notation,
# and one that previews what a Change does to the Grammar, since Category Changes don't touch any Entry's Form.

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
                             QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from category_change import CategoryChange, is_category_notation
from descent import Descent
from grammar_draft import GrammarDraft
from language_change import ChangeKind, LanguageDraft
from sound_change import NotationError
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Project

# What the builder can do, as (label, kind, removes), in the order the picker shows them.
OPERATIONS = [("Add a Value to a Category", ChangeKind.VALUE, False), ("Remove a Value", ChangeKind.VALUE, True),
              ("Add a Category", ChangeKind.CATEGORY, False), ("Remove a Category", ChangeKind.CATEGORY, True)]

class CategoryChangeBuilder(QDialog):
    """Builds a Category Change by picking what to add or remove, from the Grammar just before the Change's place on the link.

    It starts from `notation` when that's a Category Change, so it can edit one. `notation()` gives what was built.
    """

    def __init__(self, project: Project, link: Descent, index: int | None=None, notation: str="", parent: QWidget | None=None,
                 available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.link = link
        self.index = index
        self.grammar: GrammarDraft = project.descents.evolve_language(link, until=index).grammar
        self.setWindowTitle("Build a Category Change")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        parent_name = project.descents.parent_of(link).name
        help = label(f"Pick what the daughter gains or loses. The Categories and Values are {parent_name}'s, as the Changes before this one left them.",
                     "muted", self)
        help.setWordWrap(True)
        layout.addWidget(help)

        form = QFormLayout()
        self.operation = QComboBox(self)
        for text, _, _ in OPERATIONS:
            self.operation.addItem(text)
        self.operation.currentIndexChanged.connect(self._on_operation)
        form.addRow("What happens", self.operation)
        self.category = QComboBox(self)
        for category in self.grammar.categories:
            self.category.addItem(category.name)
        self.category.currentIndexChanged.connect(self._on_category)
        form.addRow("Category", self.category)
        self.value = QComboBox(self)
        self.value.currentIndexChanged.connect(self._update)
        form.addRow("Value", self.value)
        self.name_input = QLineEdit(self)
        self.name_input.textChanged.connect(self._update)
        form.addRow("Name", self.name_input)
        self.abbreviation_input = QLineEdit(self)
        self.abbreviation_input.setPlaceholderText("Like DU")
        self.abbreviation_input.textChanged.connect(self._update)
        form.addRow("Abbreviation", self.abbreviation_input)
        self.parts_of_speech = QListWidget(self)
        self.parts_of_speech.setMaximumHeight(100)
        for part in self.grammar.parts_of_speech:
            item = QListWidgetItem(part.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.parts_of_speech.addItem(item)
        self.parts_of_speech.itemChanged.connect(self._update)
        form.addRow("For", self.parts_of_speech)
        self.values_input = QLineEdit(self)
        self.values_input.setPlaceholderText("Like perfective (PFV), imperfective (IPFV)")
        self.values_input.textChanged.connect(self._update)
        form.addRow("Values", self.values_input)
        self.form = form
        layout.addLayout(form)
        self.notation_label = label("", "muted", self)
        self.notation_label.setWordWrap(True)
        layout.addWidget(self.notation_label)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        layout.addWidget(self.error)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self._on_category()
        self._start_from(notation)
        self._on_operation()
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    @property
    def kind(self) -> ChangeKind:
        return OPERATIONS[self.operation.currentIndex()][1]

    @property
    def removes(self) -> bool:
        return OPERATIONS[self.operation.currentIndex()][2]

    def pick_operation(self, kind: ChangeKind, removes: bool):
        """Pick what happens, like (ChangeKind.VALUE, False) to add a Value."""
        self.operation.setCurrentIndex(next(i for i, (_, k, r) in enumerate(OPERATIONS) if k is kind and r == removes))

    def notation(self) -> str:
        """The Change as notation, like +Value Number: dual (DU). It may not be readable, and `problem` says why."""
        sign = "-" if self.removes else "+"
        category = self.category.currentText()
        if self.kind is ChangeKind.CATEGORY and self.removes:
            return f"{sign}Category {category}"
        if self.kind is ChangeKind.CATEGORY:
            text = f"{sign}Category {self.name_input.text().strip()}"
            parts = [item.text() for item in self._part_items() if item.checkState() == Qt.CheckState.Checked]
            if parts:
                text += f" [{', '.join(parts)}]"
            if self.values_input.text().strip():
                text += f": {self.values_input.text().strip()}"
            return text
        if self.removes:
            return f"{sign}Value {category}: {self.value.currentText()}"
        abbreviation = self.abbreviation_input.text().strip()
        return f"{sign}Value {category}: {self.name_input.text().strip()}" + (f" ({abbreviation})" if abbreviation else "")

    def problem(self) -> str:
        """What's wrong with the Change as it's picked, or nothing."""
        try:
            self.project.descents.read_category_notation(self.link, self.notation(), self.index)
        except NotationError as e:
            return str(e)
        return ""

    def accept(self):
        if self.problem():
            self._update()
            return
        super().accept()

    def _part_items(self) -> list[QListWidgetItem]:
        return [item for row in range(self.parts_of_speech.count()) if (item := self.parts_of_speech.item(row)) is not None]

    def _start_from(self, notation: str):
        # Fill the form in from a Category Change's notation, when it can be read here.
        if not is_category_notation(notation):
            return
        try:
            edit = self.project.descents.read_category_notation(self.link, notation, self.index)
        except NotationError:
            return
        self.pick_operation(edit.kind, edit.removes)
        target = edit.target
        if target is not None:
            category = self.grammar.category(target.key) or self.grammar.category_of(target.key)
            if category is not None:
                self.category.setCurrentText(category.name)
            if edit.kind is ChangeKind.VALUE and edit.removes:
                self.value.setCurrentText(target.name)
        self.name_input.setText(edit.name)
        self.abbreviation_input.setText(edit.abbreviation)
        names = {p.name for p in edit.parts_of_speech}
        for item in self._part_items():
            item.setCheckState(Qt.CheckState.Checked if item.text() in names else Qt.CheckState.Unchecked)
        self.values_input.setText(", ".join(v.text for v in edit.values))

    def _on_operation(self):
        # Only the fields this kind of Change needs show.
        kind, removes = self.kind, self.removes
        shown = {self.category: not (kind is ChangeKind.CATEGORY and not removes), self.value: kind is ChangeKind.VALUE and removes,
                 self.name_input: not removes, self.abbreviation_input: kind is ChangeKind.VALUE and not removes,
                 self.parts_of_speech: kind is ChangeKind.CATEGORY and not removes, self.values_input: kind is ChangeKind.CATEGORY and not removes}
        for widget, visible in shown.items():
            self.form.setRowVisible(widget, visible)
        self.name_input.setPlaceholderText("Like Aspect" if kind is ChangeKind.CATEGORY else "Like dual")
        self._update()

    def _on_category(self):
        category = self.grammar.categories[self.category.currentIndex()] if 0 <= self.category.currentIndex() < len(self.grammar.categories) else None
        self.value.blockSignals(True)
        self.value.clear()
        for value in category.values if category is not None else ():
            self.value.addItem(value.name)
        self.value.blockSignals(False)
        self._update()

    def _update(self):
        problem = self.problem()
        self.notation_label.setText(f"Notation: {self.notation()}")
        self.error.setText(problem)
        self.error.setVisible(bool(problem))
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok) if hasattr(self, "buttons") else None
        if ok is not None:
            ok.setEnabled(not problem)

class GrammarPreviewDialog(QDialog):
    """Shows the Grammar just before a Change on a link and just after it, side by side, with a line on what it adds and removes.

    It's how you preview a Change that only changes the Grammar, since the Entry Preview only shows Forms. See Descents.preview_grammar.
    """

    def __init__(self, title: str, before: LanguageDraft, after: LanguageDraft, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        # The Stages dialog lists a Stage's Grammar the same way. It imports the Sound Changes page, which imports this one, so it's imported here.
        from stages_dialog import stage_grammar_rows
        self.setWindowTitle(f"Preview {title}")
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        self.summary = label(grammar_difference(before.grammar, after.grammar), None, self)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        trees = QHBoxLayout()
        self.before_tree, self.after_tree = QTreeWidget(self), QTreeWidget(self)
        for tree, heading, language in ((self.before_tree, "Before", before), (self.after_tree, "After", after)):
            tree.setHeaderLabels([heading])
            tree.setMinimumHeight(220)
            for group, lines in stage_grammar_rows(language):
                item = QTreeWidgetItem([group])
                item.addChildren([QTreeWidgetItem([line]) for line in lines])
                tree.addTopLevelItem(item)
                item.setExpanded(True)
            trees.addWidget(tree)
        layout.addLayout(trees)
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close.rejected.connect(self.reject)
        outer.addWidget(close)
        self.setMinimumWidth(520)
        fit_to_screen(self, self.body, available=available)

def grammar_difference(before: GrammarDraft, after: GrammarDraft) -> str:
    """What changed between two drafts of a Grammar, in a line, like "Adds the Value dual to Number. Drops 1 Inflection rule."."""
    parts = []
    before_categories, after_categories = {c.key: c for c in before.categories}, {c.key: c for c in after.categories}
    for key, category in after_categories.items():
        if key not in before_categories:
            parts.append(f"Adds the Category {category.name}.")
    for key, category in before_categories.items():
        if key not in after_categories:
            parts.append(f"Removes the Category {category.name}.")
            continue
        old, new = {v.key: v for v in category.values}, {v.key: v for v in after_categories[key].values}
        parts += [f"Adds the Value {v.name} to {category.name}." for k, v in new.items() if k not in old]
        parts += [f"Removes the Value {v.name} from {category.name}." for k, v in old.items() if k not in new]
    added = len({r.key for r in after.rules} - {r.key for r in before.rules})
    if added:
        # Like the fused rule a Fusion makes.
        parts.append(f"Adds {added} Inflection rule{'' if added == 1 else 's'}.")
    dropped = len({r.key for r in before.rules} - {r.key for r in after.rules})
    if dropped:
        parts.append(f"Drops {dropped} Inflection rule{'' if dropped == 1 else 's'} that marked it.")
    return " ".join(parts) or "It doesn't change the Grammar here."

def preview_category_change(project: Project, link: Descent, change: CategoryChange | str, index: int | None,
                            parent: QWidget | None=None) -> GrammarPreviewDialog:
    """A preview of a Category Change, or of notation for one, at `index` in the link's order (the end for None).

    :raises NotationError: If the notation can't be read there.
    """
    descents = project.descents
    candidate = change if isinstance(change, CategoryChange) else CategoryChange(0, descents.read_category_notation(link, change, index))
    before, after = descents.preview_grammar(link, candidate, index)
    return GrammarPreviewDialog(candidate.notation, before, after, parent)

__all__ = ["OPERATIONS", "CategoryChangeBuilder", "GrammarPreviewDialog", "grammar_difference", "preview_category_change"]
