# scope_dialog.py
#
# Picking which Entries a Language Change applies to: Regular or Sporadic, and filters by Part of Speech, Inflection Class, and Tag.

from collections.abc import Iterable

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QButtonGroup, QDialog, QDialogButtonBox, QLineEdit, QListWidget, QListWidgetItem, QRadioButton, QVBoxLayout, QWidget

from grammar import InflectionClass
from language_change import Scope, ScopeKind
from lexicon import Entry
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language

def _names(items: Iterable[object]) -> str:
    return ", ".join(str(item) for item in items)

def scope_text(scope: Scope, parent: Language) -> str:
    """A Scope as a short line, like "Sporadic: 2 Entries · verb · tagged old", counting only what's still in the parent."""
    if scope.kind is ScopeKind.SPORADIC:
        count = len(scope.live_entry_ids(parent))
        parts = [f"Sporadic: {count} {'Entry' if count == 1 else 'Entries'}"]
    else:
        parts = ["Regular"]
    if scope.parts_of_speech:
        parts.append(_names(scope.live_parts_of_speech(parent)))
    if scope.inflection_classes:
        parts.append(_names(_class_text(c, parent) for c in scope.live_inflection_classes(parent)))
    if scope.tags:
        parts.append(f"tagged {_names(scope.live_tags(parent))}")
    return " · ".join(parts)

def _class_text(inflection_class: InflectionClass, parent: Language) -> str:
    # Classes are named within their Part of Speech, so say which one, like "verb: strong".
    part_of_speech = parent.grammar.get_part_of_speech(inflection_class.part_of_speech_id)
    return f"{part_of_speech}: {inflection_class}" if part_of_speech is not None else str(inflection_class)

def entry_text(entry: Entry) -> str:
    """A parent Entry as a line in the picker, like "/kata/ 'dog'"."""
    return f"/{entry.form}/ '{'; '.join(entry.glosses)}'"

class ScopeDialog(QDialog):
    """Picks a Change's Scope from the parent Language's Entries, Parts of Speech, and Inflection Classes, and the Project's Tags.

    It doesn't change anything itself. `scope()` gives what's picked, for Descents.set_scope.
    """

    def __init__(self, parent_language: Language, scope: Scope, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.language = parent_language
        self.setWindowTitle("Scope")
        grammar = parent_language.grammar

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, Regular or Sporadic.
        self.regular_button = QRadioButton("Regular: every Entry the Change matches, like a sound law", self)
        self.sporadic_button = QRadioButton("Sporadic: only the Entries picked below, for one-offs", self)
        group = QButtonGroup(self)
        group.addButton(self.regular_button)
        group.addButton(self.sporadic_button)
        (self.sporadic_button if scope.kind is ScopeKind.SPORADIC else self.regular_button).setChecked(True)
        self.sporadic_button.toggled.connect(self._update_entries)
        layout.addWidget(self.regular_button)
        layout.addWidget(self.sporadic_button)

        # Then the parent's Entries, for a Sporadic Change, with a search box since a Lexicon can be long.
        self.search = QLineEdit(self)
        self.search.setPlaceholderText(f"Search {parent_language.name}'s Entries")
        self.search.textChanged.connect(self._filter_entries)
        layout.addWidget(self.search)
        self.entries = self._checklist([(entry_text(e), e.id) for e in parent_language.lexicon], scope.entry_ids, 160)
        layout.addWidget(self.entries)

        # Then the filters, which work with either kind.
        filters = label("Only Entries with… (leave a list unticked to not filter by it, and an Entry has to pass every list that's ticked)", "muted", self)
        filters.setWordWrap(True)
        layout.addWidget(filters)
        picked = {p.id for p in scope.parts_of_speech}
        self.parts_of_speech = self._section(layout, "Parts of Speech", [(str(p), p.id) for p in grammar.parts_of_speech], picked,
                                             f"{parent_language.name} has no Parts of Speech yet.")
        picked = {c.id for c in scope.inflection_classes}
        self.inflection_classes = self._section(layout, "Inflection Classes",
                                                [(_class_text(c, parent_language), c.id) for p in grammar.parts_of_speech for c in grammar.inflection_classes_for(p)], picked,
                                                f"{parent_language.name} has no Inflection Classes yet.")
        tags = parent_language.lexicon.tags
        picked = {t.id for t in scope.tags}
        self.tags = self._section(layout, "Tags", [(t.name, t.id) for t in sorted(tags or [], key=lambda t: t.name.casefold())], picked,
                                  "The Project has no Tags yet.")

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self._update_entries()
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    def scope(self) -> Scope:
        """The Scope that's picked."""
        grammar = self.language.grammar
        tags = self.language.lexicon.tags
        parts_of_speech = [p for p in (grammar.get_part_of_speech(id) for id in self._checked(self.parts_of_speech)) if p is not None]
        inflection_classes = [c for c in (grammar.get_inflection_class(id) for id in self._checked(self.inflection_classes)) if c is not None]
        picked_tags = [t for t in (tags.get(id) for id in self._checked(self.tags)) if t is not None] if tags is not None else []
        if self.sporadic_button.isChecked():
            return Scope.sporadic(self._checked(self.entries), parts_of_speech, inflection_classes, picked_tags)
        return Scope.regular(parts_of_speech, inflection_classes, picked_tags)

    def _section(self, layout: QVBoxLayout, title: str, items: list[tuple[str, int]], checked: Iterable[int], empty: str) -> QListWidget:
        layout.addWidget(label(title.upper(), "section", self))
        checklist = self._checklist(items, checked, 96)
        layout.addWidget(checklist)
        if not items:
            checklist.hide()
            layout.addWidget(label(empty, "muted", self))
        return checklist

    def _checklist(self, items: list[tuple[str, int]], checked: Iterable[int], height: int) -> QListWidget:
        checked = set(checked)
        checklist = QListWidget(self)
        checklist.setMaximumHeight(height)
        for text, id in items:
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if id in checked else Qt.CheckState.Unchecked)
            checklist.addItem(item)
        return checklist

    def _checked(self, checklist: QListWidget) -> list[int]:
        items = (checklist.item(i) for i in range(checklist.count()))
        return [item.data(Qt.ItemDataRole.UserRole) for item in items if item is not None and item.checkState() == Qt.CheckState.Checked]

    def _update_entries(self):
        # Entries can only be picked for a Sporadic Change, but the picks stay put in case you switch back.
        sporadic = self.sporadic_button.isChecked()
        self.search.setEnabled(sporadic)
        self.entries.setEnabled(sporadic)

    def _filter_entries(self, text: str):
        text = text.strip().casefold()
        for i in range(self.entries.count()):
            item = self.entries.item(i)
            if item is not None:
                item.setHidden(bool(text) and text not in item.text().casefold())

__all__ = ["ScopeDialog", "entry_text", "scope_text"]
