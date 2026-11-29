# derive_dialog.py

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLineEdit, QVBoxLayout, QWidget

from entry_editor import breakdown_text
from grammar import DerivationRule
from lexicon import Entry
from morpheme_action_fields import action_text
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language

def derivation_text(language: Language, entry: Entry) -> str:
    """Say where a derived Entry came from, like "Derived from /kajnd/ ‘kind’ by adjective → noun -nes". Blank if it wasn't derived."""
    grammar = language.grammar
    source = grammar.derived_from(entry)
    rule = grammar.derivation_rule_of(entry)
    if source is None and rule is None:
        # Either it was never derived, or both its source and rule are gone, so there's nothing left to show.
        return ""
    if source is not None:
        gloss = f" ‘{source.glosses[0]}’" if source.glosses else ""
        text = f"Derived from /{source.form}/{gloss}"
    else:
        text = "Derived from a removed Entry"
    if rule is not None:
        text += f" by {rule_text(language, rule)}"
    return text

def rule_text(language: Language, rule: DerivationRule) -> str:
    """A Derivation rule written out short, like "adjective → noun -nes", or "verb → noun i → o" for a Root change."""
    grammar = language.grammar
    return f"{grammar.source_of(rule).name} → {grammar.target_of(rule).name} {action_text(grammar, rule, gloss=False)}"

class DeriveDialog(QDialog):
    """Picks a Derivation rule for an Entry and shows the new Entry it'd make, then makes it."""

    def __init__(self, language: Language, entry: Entry, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.language = language
        self.entry = entry
        self.derived: Entry | None = None
        self.setWindowTitle("Derive")

        # The fields go in a body that scrolls on a short screen, so the buttons below it always show.
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, the rule picker, with the rules that take this Entry's Part of Speech.
        layout.addWidget(label(f"Derive a new Entry from /{entry.form}/.", None, self))
        grammar = language.grammar
        self.rules = grammar.derivation_rules_for(grammar.part_of_speech_of(entry))
        self.rule_picker = QComboBox(self)
        for rule in self.rules:
            self.rule_picker.addItem(rule_text(language, rule), rule.id)
        layout.addWidget(self.rule_picker)
        self.no_rules = label("No Derivation rules take this Entry's Part of Speech. Add one on the Grammar page.", "muted", self)
        self.no_rules.setWordWrap(True)
        layout.addWidget(self.no_rules)

        # Then what the new Entry would look like.
        self.preview = label("", None, self)
        self.preview.setWordWrap(True)
        layout.addWidget(self.preview)
        self.note = label("", "muted", self)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

        # Then its Glosses, which can be left blank and filled in later.
        layout.addWidget(label("Glosses", "muted", self))
        self.glosses_input = QLineEdit(self)
        self.glosses_input.setPlaceholderText("Separate Glosses with commas, or leave it blank")
        layout.addWidget(self.glosses_input)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)

        # Finally, the buttons.
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Derive")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        # The preview needs the buttons, so we only hook up the picker now.
        self.rule_picker.currentIndexChanged.connect(self._update_preview)
        self._update_preview()
        self.setMinimumWidth(380)
        fit_to_screen(self, self.body, available=available)

    def picked(self) -> DerivationRule | None:
        id = self.rule_picker.currentData()
        return next((r for r in self.rules if r.id == id), None)

    def _update_preview(self):
        rule = self.picked()
        self.rule_picker.setVisible(bool(self.rules))
        self.no_rules.setVisible(not self.rules)
        self.preview.setText("")
        self.note.setText("")
        self.note.hide()
        self._set_can_derive(False)
        if rule is None:
            return
        grammar = self.language.grammar
        try:
            form = grammar.derived_form(self.entry, rule)
        except ValueError as e:
            self.preview.setText(str(e))
            return
        self._set_can_derive(True)
        # Show the new Form and the Morpheme breakdown it'll get, the same way the Entry editor does.
        morphemes = grammar.derived_morphemes(self.entry, rule)
        text = f"/{form}/  ({grammar.target_of(rule).name})"
        if morphemes:
            text += f"\n{breakdown_text(morphemes)}"
        else:
            self.note.setText(f"/{self.entry.form}/ is a plain word, so the new Entry won't have a Morpheme breakdown. "
                              "Make it a Root first to get one.")
            self.note.show()
        self.preview.setText(text)

    def _set_can_derive(self, enabled: bool):
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(enabled)

    def accept(self):
        rule = self.picked()
        if rule is None:
            return
        glosses = [g for g in self.glosses_input.text().split(",") if g.strip()]
        try:
            self.derived = self.language.grammar.derive(self.entry, rule, glosses or None)
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            return
        super().accept()

__all__ = ["DeriveDialog", "derivation_text", "rule_text"]
