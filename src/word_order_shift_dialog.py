# word_order_shift_dialog.py
#
# Adding or editing a Word Order Shift (#124): the Word Order it shifts from and to, and the parent's Parts of Speech
# it finds a carried Sentence's verb and nouns by.

from collections.abc import Iterable

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from grammar import PartOfSpeech, WordOrder
from widgets import DialogBody, fit_to_screen, label
from word_order_shift import WordOrderShift, default_nouns, default_verbs, order_text
from wordweaver_project import Language

class WordOrderShiftDialog(QDialog):
    """Picks a Word Order Shift's Word Orders and the parent's Parts of Speech it finds verbs and nouns by.

    It doesn't change anything itself: the Sound Changes dialog reads what's picked from it. `order_there` is the Word Order
    the link has by where the Shift runs, so it starts from there and says when the order it shifts from doesn't match.
    """

    def __init__(self, parent_language: Language, order_there: WordOrder, change: WordOrderShift | None=None, parent: QWidget | None=None,
                 available: QSize | None=None, name: str="", description: str=""):
        super().__init__(parent)
        self.language = parent_language
        self.order_there = order_there
        self.setWindowTitle("Word Order Shift" if change is None else f"Word Order Shift {change.notation}")
        grammar = parent_language.grammar

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        help = label("A Syntactic Change: the usual order of subject, verb, and object changes, like SOV to SVO. "
                     "Carried Texts follow it, finding each Sentence's verb, and the nouns that head its subject and object, "
                     "by their Parts of Speech below. A Sentence it can't sort out keeps the old order.", "muted", self)
        help.setWordWrap(True)
        layout.addWidget(help)

        # The two Word Orders side by side, from and to.
        orders = QHBoxLayout()
        self.old_order = self._order_picker(change.old_order if change is not None else order_there)
        self.new_order = self._order_picker(change.new_order if change is not None else _other(order_there))
        orders.addWidget(label("From", None, self))
        orders.addWidget(self.old_order, 1)
        orders.addWidget(label("to", None, self))
        orders.addWidget(self.new_order, 1)
        layout.addLayout(orders)
        self.hint = label("", "muted", self)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        verbs = change.verbs if change is not None else default_verbs(grammar)
        nouns = change.nouns if change is not None else default_nouns(grammar)
        self.verbs = self._section(layout, "Verbs", grammar.parts_of_speech, verbs)
        self.nouns = self._section(layout, "Nouns and pronouns", grammar.parts_of_speech, nouns)
        if not grammar.parts_of_speech:
            layout.addWidget(label(f"{parent_language.name} has no Parts of Speech yet, so carried Texts keep their order.", "muted", self))

        names = QHBoxLayout()
        self.name_input = QLineEdit(change.name if change is not None else name, self)
        self.name_input.setPlaceholderText("Name, like Verb fronting")
        names.addWidget(self.name_input, 1)
        self.description_input = QLineEdit(change.description if change is not None else description, self)
        self.description_input.setPlaceholderText("Plain description, like the verb moves before the object")
        names.addWidget(self.description_input, 2)
        layout.addLayout(names)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Add" if change is None else "Save")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.old_order.currentIndexChanged.connect(self._update)
        self.new_order.currentIndexChanged.connect(self._update)
        self._update()
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    def orders(self) -> tuple[WordOrder, WordOrder]:
        """The Word Orders picked, from and to."""
        return WordOrder(self.old_order.currentData()), WordOrder(self.new_order.currentData())

    def picked_verbs(self) -> list[PartOfSpeech]:
        return self._checked(self.verbs)

    def picked_nouns(self) -> list[PartOfSpeech]:
        return self._checked(self.nouns)

    def accept(self):
        old_order, new_order = self.orders()
        if old_order is new_order:
            return
        super().accept()

    def _update(self):
        old_order, new_order = self.orders()
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(old_order is not new_order)
        if old_order is new_order:
            self.error.setText("Pick two different Word Orders.")
        else:
            self.error.setText("")
        self.error.setVisible(bool(self.error.text()))
        there = order_text(self.order_there)
        if old_order is self.order_there:
            self.hint.setText(f"By here, the Word Order is {there}, so it runs.")
        else:
            self.hint.setText(f"By here, the Word Order is {there}, not {order_text(old_order)}, so it won't do anything "
                              "unless a Change before it makes it so.")

    def _order_picker(self, current: WordOrder) -> QComboBox:
        picker = QComboBox(self)
        for order in WordOrder:
            picker.addItem(order_text(order), int(order))
        picker.setCurrentIndex(picker.findData(int(current)))
        return picker

    def _section(self, layout: QVBoxLayout, title: str, parts_of_speech: Iterable[PartOfSpeech], checked: Iterable[PartOfSpeech]) -> QListWidget:
        checked_ids = {p.id for p in checked}
        layout.addWidget(label(title.upper(), "section", self))
        checklist = QListWidget(self)
        checklist.setMaximumHeight(96)
        for part_of_speech in parts_of_speech:
            item = QListWidgetItem(part_of_speech.name)
            item.setData(Qt.ItemDataRole.UserRole, part_of_speech.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if part_of_speech.id in checked_ids else Qt.CheckState.Unchecked)
            checklist.addItem(item)
        checklist.setVisible(checklist.count() > 0)
        layout.addWidget(checklist)
        return checklist

    def _checked(self, checklist: QListWidget) -> list[PartOfSpeech]:
        grammar = self.language.grammar
        picked = []
        for i in range(checklist.count()):
            item = checklist.item(i)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                part_of_speech = grammar.get_part_of_speech(item.data(Qt.ItemDataRole.UserRole))
                if part_of_speech is not None:
                    picked.append(part_of_speech)
        return picked

def _other(order: WordOrder) -> WordOrder:
    # What a new Shift goes to: the commonest change, SOV to SVO, or else to SOV.
    return WordOrder.SVO if order is WordOrder.SOV else WordOrder.SOV

__all__ = ["WordOrderShiftDialog"]
