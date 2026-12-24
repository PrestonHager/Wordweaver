# seed_text_dialog.py
#
# The dialogs for seeding a Text: pick one of the bundled texts, then pick which of its missing words to add as unfinished Entries.

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from seed_texts import SeedText
from widgets import DialogBody, fit_to_screen, label

def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"

def seed_label(seed: SeedText) -> str:
    """How a seed text shows in the picker, like "The Tower of Babel, 9 Sentences" over its description."""
    line = f"{seed.name}, {_plural(len(seed), 'Sentence')}"
    return f"{line}\n{seed.description}" if seed.description else line

class SeedTextDialog(QDialog):
    """Picks one of the bundled texts to start a Text from. Nothing changes here: the Texts page adds the Text."""

    def __init__(self, seeds: list[SeedText], parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.seeds = seeds
        self.setWindowTitle("New Text from Seed")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = label("Start a Text from a well-known passage. Each Sentence gets its English as the free translation, "
                      "with no words yet, ready for you to translate.", "muted", body)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.list = QListWidget(body)
        self.list.setObjectName("EntryList")
        self.list.setWordWrap(True)
        self.list.setMinimumHeight(260)
        for index, seed in enumerate(seeds):
            item = QListWidgetItem(seed_label(seed), self.list)
            item.setData(Qt.ItemDataRole.UserRole, index)
        self.list.currentItemChanged.connect(self._on_picked)
        self.list.itemDoubleClicked.connect(self.accept)
        layout.addWidget(self.list)
        # Where the picked one is from, and why it's free to use.
        self.source = label("", "muted", body)
        self.source.setWordWrap(True)
        self.source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.source)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText("Add Text")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(560)
        if seeds:
            self.list.setCurrentRow(0)
        self._on_picked()
        fit_to_screen(self, self.body, available=available)

    def picked(self) -> SeedText | None:
        item = self.list.currentItem()
        return self.seeds[item.data(Qt.ItemDataRole.UserRole)] if item is not None else None

    def pick(self, seed: SeedText):
        self.list.setCurrentRow(self.seeds.index(seed))

    def _on_picked(self):
        seed = self.picked()
        if seed is None:
            self.source.setText("")
        else:
            self.source.setText(f"Source: {seed.source}\n\n{seed.license}: {seed.license_note}")
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(seed is not None)

    def accept(self):
        if self.picked() is None:
            return
        super().accept()

class WordsYouNeedDialog(QDialog):
    """Lists a seeded Text's content words that have no Entry yet, ticked, so you can add them as unfinished Entries or skip it."""

    def __init__(self, text_name: str, words: list[str], parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.setWindowTitle("Words You Need")

        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = label(f"To translate {text_name}, you'll need {_plural(len(words), 'word')} that no Entry has a Gloss for yet. "
                      "Add the ticked ones as unfinished Entries, with the word as the Gloss, and fill in their Forms on the Lexicon page.",
                      "muted", body)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.list = QListWidget(body)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(220)
        for word in words:
            item = QListWidgetItem(word, self.list)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
        self.list.itemChanged.connect(self._update_ok)
        layout.addWidget(self.list)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        skip = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if skip is not None:
            skip.setText("Skip")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.setMinimumWidth(380)
        self._update_ok()
        fit_to_screen(self, self.body, available=available)

    def ticked(self) -> list[str]:
        """The words to add, in order."""
        items = (self.list.item(row) for row in range(self.list.count()))
        return [item.text() for item in items if item is not None and item.checkState() == Qt.CheckState.Checked]

    def _update_ok(self):
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is None:
            return
        count = len(self.ticked())
        ok.setText("Add 1 Entry" if count == 1 else f"Add {count} Entries")
        ok.setEnabled(count > 0)

__all__ = ["SeedTextDialog", "WordsYouNeedDialog", "seed_label"]
