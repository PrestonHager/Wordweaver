# morpheme_action_fields.py
#
# The DOES, ATTACHES, CHANGES, and WHEN fields for a rule's Morpheme action.
# The Inflection rules card and the Derivation rules card both use them, so picking an action works the same in both.

from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QVBoxLayout, QWidget

from context_picker import ContextSidePicker
from entry_editor import morpheme_notation
from grammar import DerivationRule, Grammar, InflectionAction, InflectionRule, root_change_notation
from lexicon import Entry, MorphemeRole
from sound_context import Context, check_context
from widgets import label
from wordweaver_project import Language

def action_text(grammar: Grammar, rule: InflectionRule | DerivationRule, gloss: bool=True) -> str:
    """Write a rule's Morpheme action short, like -nes  ‘NMLZ’  / Vowel _ for an Affix, or i → a / _ ŋ for a Root change."""
    if rule.is_root_change:
        return root_change_notation(rule)
    affix = grammar.affix_of(rule)
    text = morpheme_notation(affix) if affix is not None else "?"
    if gloss and affix is not None and affix.glosses:
        text += f"  ‘{affix.glosses[0]}’"
    if not rule.condition.is_empty:
        text += f"  / {rule.condition}"
    return text

def action_is_usable(grammar: Grammar, rule: InflectionRule | DerivationRule) -> bool:
    """Check a rule's Morpheme action can run, so its Phonemes and Classes are still there, and its Affix can still be attached.

    The Affix can be made a Root or a word after the rule was made, and then the rule can't be used.
    """
    return grammar.rule_is_live(rule) and (rule.is_root_change or grammar.can_attach(grammar.affix_of(rule)))

class MorphemeActionFields(QWidget):
    """Picks what a rule does: attach an Affix, or change a sound in the Root, and the condition it needs.

    Only the picked action's fields show.
    """

    def __init__(self, parent: QWidget | None=None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.language: Language | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # First, what the rule does.
        layout.addWidget(label("DOES", "section", self))
        self.action_picker = QComboBox(self)
        self.action_picker.addItem("Attach an Affix", int(InflectionAction.AFFIX))
        self.action_picker.addItem("Change a sound in the Root", int(InflectionAction.ROOT_CHANGE))
        self.action_picker.currentIndexChanged.connect(self._show_action_fields)
        layout.addWidget(self.action_picker)

        # Then the Affix it attaches.
        self.attaches_label = label("ATTACHES", "section", self)
        layout.addWidget(self.attaches_label)
        self.affix_picker = QComboBox(self)
        layout.addWidget(self.affix_picker)
        self.no_affixes = label("Make an Affix Entry in the Lexicon first.", "muted", self)
        self.no_affixes.setWordWrap(True)
        layout.addWidget(self.no_affixes)

        # Or the change, which reads X → Y, with the WHEN row under it as the A_B.
        self.changes_label = label("CHANGES", "section", self)
        layout.addWidget(self.changes_label)
        self.change_row = QWidget(self)
        row = QHBoxLayout(self.change_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.change_from_picker = QComboBox(self.change_row)
        self.change_from_picker.setToolTip("The sound in the Root that changes")
        row.addWidget(self.change_from_picker, 1)
        row.addWidget(label("→", parent=self.change_row))
        self.change_to_picker = QComboBox(self.change_row)
        self.change_to_picker.setToolTip("What it turns into, or nothing to drop it")
        row.addWidget(self.change_to_picker, 1)
        layout.addWidget(self.change_row)
        self.no_phonemes = label("Add Phonemes to the Phoneme Inventory first.", "muted", self)
        self.no_phonemes.setWordWrap(True)
        layout.addWidget(self.no_phonemes)

        # Finally, the condition, which reads before _ after, where the _ is the Affix, like Vowel _ for after a vowel.
        layout.addWidget(label("WHEN", "section", self))
        row = QHBoxLayout()
        self.before_picker = ContextSidePicker("What comes before the Affix", self)
        row.addWidget(self.before_picker, 1)
        row.addWidget(label("_", parent=self))
        self.after_picker = ContextSidePicker("What comes after the Affix", self)
        row.addWidget(self.after_picker, 1)
        layout.addLayout(row)
        hint = label("The _ is where the Affix goes, or the sound that changes. For an infix it's the spot in the Root it goes into. "
                     "For a circumfix, what comes before is the end its back part goes after, and what comes after is the start its front part goes before. "
                     "Leave both on anything to always use it.", "muted", self)
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def set_language(self, language: Language | None):
        self.language = language

    def refresh(self, rule: InflectionRule | DerivationRule | None):
        """Refill the choices from the Language, and show the rule's action. With no rule, keep what was picked."""
        self._refresh_affixes(rule)
        self._refresh_change(rule)
        self.before_picker.set_language(self.language)
        self.after_picker.set_language(self.language)
        if rule is not None:
            self.before_picker.set_side(rule.condition.before)
            self.after_picker.set_side(rule.condition.after)
            self.action_picker.setCurrentIndex(self.action_picker.findData(int(rule.action)))
        self._show_action_fields()

    def picked_action(self) -> InflectionAction:
        return InflectionAction(self.action_picker.currentData())

    def is_root_change(self) -> bool:
        return self.picked_action() is InflectionAction.ROOT_CHANGE

    def picked_affix(self) -> Entry | None:
        id = self.affix_picker.currentData()
        return self.language.lexicon.get(id) if self.language is not None and id is not None else None

    def picked_change(self) -> tuple[str | None, str | None]:
        # Y of "" is nothing, which deletes the sound.
        return self.change_from_picker.currentData(), self.change_to_picker.currentData() or None

    def picked_condition(self) -> Context:
        return Context(self.before_picker.side(), self.after_picker.side())

    def problem(self) -> str | None:
        """Say what's missing from the picked action, so a card can stop before it changes anything. None means it's fine."""
        if not self.is_root_change():
            return "Pick an Affix to attach." if self.picked_affix() is None else None
        change_from, change_to = self.picked_change()
        if change_from is None:
            return "Pick the sound to change."
        # The Grammar refuses X → X too, but we check here so the rest of the rule isn't changed first.
        if change_from == change_to:
            return f"/{change_from}/ → /{change_to}/ doesn't change anything"
        return None

    def checked_condition(self) -> Context:
        """The picked condition, checked against the Language.

        :raises ValueError: If a Phoneme or Class isn't in the Language.
        """
        assert self.language is not None
        return check_context(self.picked_condition(), self.language.inventory, self.language.classes)

    def save_to(self, rule: InflectionRule | DerivationRule):
        """Give a rule the picked action and condition. Check problem() first.

        :raises ValueError: If the Grammar refuses them.
        """
        assert self.language is not None
        grammar = self.language.grammar
        condition = self.checked_condition()
        if self.is_root_change():
            change_from, change_to = self.picked_change()
            assert change_from is not None
            grammar.set_root_change(rule, change_from, change_to)
        else:
            affix = self.picked_affix()
            assert affix is not None
            grammar.set_affix(rule, affix)
        grammar.set_condition(rule, condition)

    def _refresh_affixes(self, rule: InflectionRule | DerivationRule | None):
        # Fill in the Affixes a rule can attach, picking the rule's one.
        picked = rule.affix_id if rule is not None and not rule.is_root_change else self.affix_picker.currentData()
        self.affix_picker.clear()
        if self.language is not None:
            for affix in self.language.lexicon.with_role(MorphemeRole.AFFIX):
                if self.language.grammar.can_attach(affix):
                    gloss = f"  ‘{affix.glosses[0]}’" if affix.glosses else ""
                    # An infix says where it goes too, since the same <um> could go in two places.
                    where = self.language.grammar.infix_position_text(affix)
                    self.affix_picker.addItem(f"{morpheme_notation(affix)}{gloss}{f'  {where}' if where else ''}", affix.id)
        self.affix_picker.setCurrentIndex(max(self.affix_picker.findData(picked), 0))

    def _refresh_change(self, rule: InflectionRule | DerivationRule | None):
        # Refill the X and Y pickers from the Phoneme Inventory, keeping what was picked.
        phonemes = list(self.language.inventory) if self.language is not None else []
        if rule is not None and rule.is_root_change:
            picked_from = rule.change_from.symbol if rule.change_from is not None else None
            picked_to = rule.change_to.symbol if rule.change_to is not None else ""
        else:
            picked_from, picked_to = self.change_from_picker.currentData(), self.change_to_picker.currentData()
        self.change_from_picker.clear()
        self.change_to_picker.clear()
        # Y can be nothing, which deletes the sound. Its data is "" so it isn't mixed up with no pick at all.
        self.change_to_picker.addItem("∅ nothing", "")
        for phoneme in phonemes:
            self.change_from_picker.addItem(f"/{phoneme.symbol}/", phoneme.symbol)
            self.change_to_picker.addItem(f"/{phoneme.symbol}/", phoneme.symbol)
        self.change_from_picker.setCurrentIndex(max(self.change_from_picker.findData(picked_from), 0))
        # A new pick for Y starts on the second Phoneme, so X → Y changes something.
        to_index = self.change_to_picker.findData(picked_to)
        self.change_to_picker.setCurrentIndex(to_index if to_index >= 0 else min(2, self.change_to_picker.count() - 1))

    def _show_action_fields(self):
        root_change = self.is_root_change()
        has_affixes = self.affix_picker.count() > 0
        self.attaches_label.setVisible(not root_change)
        self.affix_picker.setVisible(not root_change and has_affixes)
        self.no_affixes.setVisible(not root_change and not has_affixes)
        has_phonemes = self.change_from_picker.count() > 0
        self.changes_label.setVisible(root_change)
        self.change_row.setVisible(root_change and has_phonemes)
        self.no_phonemes.setVisible(root_change and not has_phonemes)

__all__ = ["MorphemeActionFields", "action_is_usable", "action_text"]
