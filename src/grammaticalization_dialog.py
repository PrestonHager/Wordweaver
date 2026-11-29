# grammaticalization_dialog.py
#
# The dialogs for Grammaticalization (grammaticalization.py, #119): one that builds the Change by picking the word, how its Affix attaches,
# and the Value it marks, so you don't need its notation, and a preview of what it does to the Grammar, since it doesn't change any word's Form.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout, QWidget

from category_change_dialog import GrammarPreviewDialog, grammar_difference
from descent import Descent
from grammar_draft import GrammarDraft
from grammaticalization import SIDES, GrammaticalizationChange, is_grammaticalization_notation
from ipa_input import IpaLineEdit
from language_change import LanguageDraft
from lexicon import AffixType, Entry
from sound_change import NotationError
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Project

# The Value picker's last item, for a Value the Change adds.
NEW_VALUE = "New Value…"

def word_text(entry: Entry) -> str:
    """A word as the notation names it, like ɡoɪŋ ‘go’."""
    return f"{entry.form} ‘{entry.glosses[0]}’" if entry.glosses else str(entry.form)

class GrammaticalizationBuilder(QDialog):
    """Builds a Grammaticalization by picking the parent's word, how its Affix attaches, its shape, and the Value it marks.

    The Categories and Values are the Grammar just before the Change's place on the link. It starts from `notation` when that's a Grammaticalization,
    so it can edit one, keeping any other Values it marks. `notation()` gives what was built.
    """

    def __init__(self, project: Project, link: Descent, index: int | None=None, notation: str="", parent: QWidget | None=None,
                 available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.link = link
        self.index = index
        self.grammar: GrammarDraft = project.descents.evolve_language(link, until=index).grammar
        self.parent_language = project.descents.parent_of(link)
        # Values after the first one, from the notation it started from, which the form doesn't show but keeps.
        self.more_marks: list[str] = []
        self.setWindowTitle("Build a Grammaticalization")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        help = label(f"Pick one of {self.parent_language.name}'s words to wear down into an Affix, and the Value the Affix marks. "
                     "The word stays too, and the daughter gets the Affix and a rule that attaches it.", "muted", self)
        help.setWordWrap(True)
        layout.addWidget(help)

        form = QFormLayout()
        self.word = QComboBox(self)
        self.words = [e for e in self.parent_language.lexicon if e.form.phonemes and not e.is_affix]
        for entry in self.words:
            self.word.addItem(word_text(entry))
        self.word.currentIndexChanged.connect(self._update)
        form.addRow("Word", self.word)
        self.side = QComboBox(self)
        for side in SIDES:
            self.side.addItem(side.name.lower())
        self.side.setCurrentIndex(SIDES.index(AffixType.SUFFIX))
        self.side.currentIndexChanged.connect(self._update)
        form.addRow("Attaches as a", self.side)
        self.shape_input = IpaLineEdit(self)
        self.shape_input.setObjectName("IpaInput")
        self.shape_input.setPlaceholderText("Blank keeps the word's Form, or a shape like nə")
        self.shape_input.textChanged.connect(self._update)
        form.addRow("Shape", self.shape_input)
        self.category = QComboBox(self)
        for category in self.grammar.categories:
            self.category.addItem(category.name)
        self.category.currentIndexChanged.connect(self._on_category)
        form.addRow("Category", self.category)
        self.value = QComboBox(self)
        self.value.currentIndexChanged.connect(self._on_value)
        form.addRow("Marks", self.value)
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Like future")
        self.name_input.textChanged.connect(self._update)
        form.addRow("New Value", self.name_input)
        self.abbreviation_input = QLineEdit(self)
        self.abbreviation_input.setPlaceholderText("Like FUT")
        self.abbreviation_input.textChanged.connect(self._update)
        form.addRow("Abbreviation", self.abbreviation_input)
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
        self._on_value()
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    @property
    def is_new_value(self) -> bool:
        return self.value.currentText() == NEW_VALUE

    def notation(self) -> str:
        """The Change as notation, like Grammaticalize ɡoɪŋ ‘go’ > suffix = Tense: future. It may not be readable, and `problem` says why."""
        index = self.word.currentIndex()
        word = word_text(self.words[index]) if 0 <= index < len(self.words) else ""
        shape = self.shape_input.text().strip()
        how = self.side.currentText() + (f" /{shape}/" if shape else "")
        if self.is_new_value:
            abbreviation = self.abbreviation_input.text().strip()
            value = f"+{self.name_input.text().strip()}" + (f" ({abbreviation})" if abbreviation else "")
        else:
            value = self.value.currentText()
        marks = [f"{self.category.currentText()}: {value}", *self.more_marks]
        return f"Grammaticalize {word} > {how} = {', '.join(marks)}"

    def problem(self) -> str:
        """What's wrong with the Change as it's picked, or nothing."""
        if not self.words:
            return f"{self.parent_language.name} has no words to turn into an Affix"
        try:
            self.project.descents.read_grammaticalization_notation(self.link, self.notation(), self.index)
        except NotationError as e:
            return str(e)
        return ""

    def accept(self):
        if self.problem():
            self._update()
            return
        super().accept()

    def _start_from(self, notation: str):
        # Fill the form in from a Grammaticalization's notation, when it can be read here.
        if not is_grammaticalization_notation(notation):
            return
        try:
            edit = self.project.descents.read_grammaticalization_notation(self.link, notation, self.index)
        except NotationError:
            return
        if edit.source in self.words:
            self.word.setCurrentIndex(self.words.index(edit.source))
        self.side.setCurrentIndex(SIDES.index(edit.affix_type))
        self.shape_input.setText(str(edit.shape) if edit.shape is not None else "")
        first, *rest = edit.marks
        self.more_marks = [mark.text for mark in rest]
        if first.new is not None:
            self.category.setCurrentText(first.target.name)
            self.value.setCurrentText(NEW_VALUE)
            self.name_input.setText(first.new.name)
            self.abbreviation_input.setText(first.new.abbreviation)
        else:
            self.category.setCurrentText(first.target.category_name)
            self.value.setCurrentText(first.target.name)

    def _on_category(self):
        index = self.category.currentIndex()
        category = self.grammar.categories[index] if 0 <= index < len(self.grammar.categories) else None
        self.value.blockSignals(True)
        self.value.clear()
        for value in category.values if category is not None else ():
            self.value.addItem(value.name)
        self.value.addItem(NEW_VALUE)
        self.value.blockSignals(False)
        self._on_value()

    def _on_value(self):
        # The new Value's name and abbreviation only show when the Affix marks a new one.
        for widget in (self.name_input, self.abbreviation_input):
            self.form.setRowVisible(widget, self.is_new_value)
        self._update()

    def _update(self):
        problem = self.problem()
        self.notation_label.setText(f"Notation: {self.notation()}")
        self.error.setText(problem)
        self.error.setVisible(bool(problem))
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok) if hasattr(self, "buttons") else None
        if ok is not None:
            ok.setEnabled(not problem)

def grammaticalization_summary(change: GrammaticalizationChange, before: LanguageDraft, after: LanguageDraft) -> str:
    """What a Grammaticalization does at its place, in a line, like "Makes the suffix /kot/ ‘future’ from kot ‘go’. Adds 1 Inflection rule …"."""
    made = after.made_entry(change.made_by)
    if made is None:
        return f"{word_text(change.source)} isn't there by then, so it doesn't make an Affix."
    side = change.edit.affix_type.name.lower()
    parts = [f"Makes the {side} /{made.form}/ ‘{'; '.join(made.earlier.glosses)}’ from the word {word_text(change.source)}, which stays too."]
    difference = grammar_difference(before.grammar, after.grammar)
    if not difference.startswith("It doesn't"):
        parts.append(difference)
    added = len({r.key for r in after.grammar.rules} - {r.key for r in before.grammar.rules})
    if added:
        parts.append(f"Adds {added} Inflection rule{'' if added == 1 else 's'} that attach{'es' if added == 1 else ''} it.")
    else:
        parts.append("Adds no Inflection rule here, so no Paradigm uses it.")
    return " ".join(parts)

def preview_grammaticalization(project: Project, link: Descent, change: GrammaticalizationChange | str, index: int | None,
                               parent: QWidget | None=None) -> GrammarPreviewDialog:
    """A preview of a Grammaticalization, or of notation for one, at `index` in the link's order (the end for None).

    :raises NotationError: If the notation can't be read there.
    """
    descents = project.descents
    # A Change that isn't on the link yet has no ID. -1 is never handed out, so its Affix can't be mistaken for an Entry.
    candidate = change if isinstance(change, GrammaticalizationChange) else GrammaticalizationChange(
        -1, descents.read_grammaticalization_notation(link, change, index))
    before, after = descents.preview_grammar(link, candidate, index)
    dialog = GrammarPreviewDialog(candidate.notation, before, after, parent)
    dialog.summary.setText(grammaticalization_summary(candidate, before, after))
    return dialog

__all__ = ["NEW_VALUE", "GrammaticalizationBuilder", "grammaticalization_summary", "preview_grammaticalization", "word_text"]
