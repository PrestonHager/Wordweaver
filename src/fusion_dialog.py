# fusion_dialog.py

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout, QWidget

from descent import Descent
from fusion import FUSABLE, FusionChange, affix_text, fusion_problem
from ipa_input import IpaLineEdit
from lexicon import Entry
from widgets import Button, DialogBody, fit_to_screen, label
from wordweaver_project import Project

# The technical name and plain description, as the catalog has them.
FUSION_NAME = "Fusion"
FUSION_DESCRIPTION = "two Affixes used together merge into one"

def affix_label(entry: Entry) -> str:
    """An Affix in a picker, like "-ta  PST"."""
    gloss = entry.glosses[0] if entry.glosses else ""
    return f"{affix_text(entry.form, entry.affix_type)}  {gloss}".strip()

class FusionDialog(QDialog):
    """Picks the two Affixes a Fusion merges, in the order they're written in a word, and optionally the fused Affix's Form and Gloss.

    It starts from `change` when editing one, or else from the first pair of Affixes the parent's Inflection rules use together.
    OK only closes it when the Affixes can fuse. The Sound Changes dialog reads the picks and saves them.
    """

    def __init__(self, project: Project, link: Descent, change: FusionChange | None=None, parent: QWidget | None=None,
                 available: QSize | None=None):
        super().__init__(parent)
        self.project = project
        self.link = link
        descents = project.descents
        parent_language = descents.parent_of(link)
        self.setWindowTitle(f"{FUSION_NAME}: {FUSION_DESCRIPTION}")
        # Only prefixes and suffixes can fuse.
        self.affixes = [e for e in parent_language.lexicon if e.is_affix and e.affix_type in FUSABLE]
        self.candidates = descents.fusion_candidates(link)

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        help = label(f"{FUSION_NAME}: {FUSION_DESCRIPTION}. Pick two of {parent_language.name}'s Affixes, in the order they're written in a word, "
                     "like -ta then -pi in kata-ta-pi. Where an Inflection Class uses them together, the daughter gets one Affix, like -tapi, "
                     "with one rule that marks both their Values, like PST.PL. Each of them keeps marking the cells without the other's Value.",
                     "muted", self)
        help.setWordWrap(True)
        layout.addWidget(help)

        form = QFormLayout()
        # The pairs the Inflection rules use together come first, so the usual pick is one click.
        self.pair_picker = QComboBox(self)
        for first, second in self.candidates:
            self.pair_picker.addItem(f"{affix_text(first.form, first.affix_type)} + {affix_text(second.form, second.affix_type)}")
        self.pair_picker.addItem("Other Affixes")
        self.pair_picker.currentIndexChanged.connect(self._on_pair_picked)
        form.addRow("Used together", self.pair_picker)
        self.first_picker = self._affix_picker()
        form.addRow("First Affix", self.first_picker)
        self.second_picker = self._affix_picker()
        form.addRow("Second Affix", self.second_picker)
        self.form_input = IpaLineEdit(self)
        self.form_input.setObjectName("IpaInput")
        self.form_input.setPlaceholderText("Blank joins their Forms, like tapi")
        form.addRow("Fused Form", self.form_input)
        self.gloss_input = QLineEdit(self)
        self.gloss_input.setPlaceholderText("Blank uses their Values, like PST.PL")
        form.addRow("Gloss", self.gloss_input)
        layout.addLayout(form)
        self.hint = label("", "muted", self)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        self.first_picker.currentIndexChanged.connect(self._check)
        self.second_picker.currentIndexChanged.connect(self._check)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        self.ok_button = Button("Save" if change is not None else "Add", "save" if change is not None else "plus", "primary", parent=self)
        self.buttons.addButton(self.ok_button, QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)

        if change is not None:
            self.pick(change.first, change.second)
            self.form_input.setText("".join(change.form.phonemes) if change.form is not None else "")
            self.gloss_input.setText(change.gloss)
        else:
            self._on_pair_picked()
        self._check()
        self.setMinimumWidth(420)
        fit_to_screen(self, self.body, available=available)

    def _affix_picker(self) -> QComboBox:
        picker = QComboBox(self)
        for entry in self.affixes:
            picker.addItem(affix_label(entry), entry.id)
        return picker

    @property
    def first(self) -> Entry | None:
        index = self.first_picker.currentIndex()
        return self.affixes[index] if 0 <= index < len(self.affixes) else None

    @property
    def second(self) -> Entry | None:
        index = self.second_picker.currentIndex()
        return self.affixes[index] if 0 <= index < len(self.affixes) else None

    @property
    def form_text(self) -> str:
        return self.form_input.text().strip()

    @property
    def gloss(self) -> str:
        return self.gloss_input.text().strip()

    def pick(self, first: Entry, second: Entry):
        """Pick two Affixes, and the pair they make if the Inflection rules use them together."""
        pair = (first, second)
        self.pair_picker.blockSignals(True)
        self.pair_picker.setCurrentIndex(self.candidates.index(pair) if pair in self.candidates else len(self.candidates))
        self.pair_picker.blockSignals(False)
        for picker, entry in ((self.first_picker, first), (self.second_picker, second)):
            if entry in self.affixes:
                picker.setCurrentIndex(self.affixes.index(entry))
        self._check()

    def problem(self) -> str | None:
        """Why the picks can't be saved, or None if they can."""
        first, second = self.first, self.second
        if first is None or second is None:
            return f"{self.project.descents.parent_of(self.link).name} needs two prefixes or two suffixes to fuse"
        return fusion_problem(first, second)

    def accept(self):
        problem = self.problem()
        if problem is not None:
            self._show_error(problem)
            return
        super().accept()

    def _on_pair_picked(self):
        index = self.pair_picker.currentIndex()
        if 0 <= index < len(self.candidates):
            self.pick(*self.candidates[index])
        elif len(self.affixes) > 1 and self.first_picker.currentIndex() == self.second_picker.currentIndex():
            self.second_picker.setCurrentIndex(1)

    def _check(self):
        # Say what's wrong, and point out a pair that nothing uses together, since then nothing will fuse.
        first, second = self.first, self.second
        problem = self.problem()
        self._show_error(problem or "")
        self.ok_button.setEnabled(problem is None)
        if problem is None and (second, first) in self.candidates:
            self.hint.setText("Words write these the other way round, so the joined Form won't sound like the words do now.")
        elif problem is None and (first, second) not in self.candidates:
            self.hint.setText("No Inflection Class uses these two together yet, so Recalculation won't fuse anything until one does.")
        else:
            self.hint.setText("")
        self.hint.setVisible(bool(self.hint.text()))
        self.pair_picker.blockSignals(True)
        self.pair_picker.setCurrentIndex(next((i for i, pair in enumerate(self.candidates) if pair == (first, second)), len(self.candidates)))
        self.pair_picker.blockSignals(False)

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.setVisible(bool(message))

__all__ = ["FUSION_DESCRIPTION", "FUSION_NAME", "FusionDialog", "affix_label"]
