# seed_logography_dialog.py
#
# Seed from Unused Words: pick which Entries get their own new Grapheme and Entry-level rule in a logography,
# with filters by Tag and Part of Speech. See logography_seed.py.

from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QListWidget, QVBoxLayout, QWidget

from lexicon import Entry
from logography_seed import SeededLogogram, logogram_name, seed_candidates, seed_logography
from orthography import Orthography
from tag_widgets import TagFilter
from tags import Tag
from widgets import label
from wordweaver_project import Language

def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"

class SeedLogographyDialog(QDialog):
    """Says how many Logograms a seed adds, with filters by Tag and Part of Speech, and seeds them on Seed.

    `seeded` holds what was added, once it's accepted.
    """

    def __init__(self, language: Language, orthography: Orthography, parent: QWidget | None = None):
        super().__init__(parent)
        self.language = language
        self.orthography = orthography
        self.seeded: list[SeededLogogram] = []
        self.setWindowTitle("Seed from Unused Words")
        layout = QVBoxLayout(self)
        how_to = label(f"Each Entry that {orthography.name} doesn't write with its own Graphemes yet gets a new Grapheme in {orthography.script.name}, "
                       "named after its first Gloss, and an Entry rule that writes it with that Grapheme. Draw their Glyphs afterwards. "
                       "Entries without a Form yet are left out.", "muted", self)
        how_to.setWordWrap(True)
        layout.addWidget(how_to)

        # First, the filters.
        filters = QHBoxLayout()
        filters.addWidget(label("Tag", None, self))
        self.tag_filter = TagFilter(self)
        tags = language.lexicon.tags
        if tags is not None:
            self.tag_filter.refresh(tags)
        self.tag_filter.currentIndexChanged.connect(self._update)
        filters.addWidget(self.tag_filter, 1)
        filters.addSpacing(12)
        filters.addWidget(label("Part of Speech", None, self))
        self.part_of_speech_filter = QComboBox(self)
        self.part_of_speech_filter.addItem("Any", None)
        for part_of_speech in language.grammar.parts_of_speech:
            self.part_of_speech_filter.addItem(part_of_speech.name, part_of_speech.id)
        self.part_of_speech_filter.currentIndexChanged.connect(self._update)
        filters.addWidget(self.part_of_speech_filter, 1)
        layout.addLayout(filters)

        # Then what'll be added, and the buttons.
        self.summary = label("", None, self)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.list = QListWidget(self)
        self.list.setMinimumHeight(160)
        layout.addWidget(self.list, 1)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        self.seed_button = self.buttons.addButton("Seed", QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.setMinimumWidth(460)
        self._update()

    def picked_tag(self) -> Tag | None:
        tags = self.language.lexicon.tags
        return self.tag_filter.picked_tag(tags) if tags is not None else None

    def candidates(self) -> list[Entry]:
        """The Entries Seed would add a Logogram for, with the filters as they're set."""
        return seed_candidates(self.language, self.orthography, self.picked_tag(), self.part_of_speech_filter.currentData())

    def _update(self):
        entries = self.candidates()
        self.list.clear()
        for entry in entries:
            self.list.addItem(f"{logogram_name(entry)}    /{entry.form}/")
        if entries:
            self.summary.setText(f"Adds {_plural(len(entries), 'Grapheme', 'Graphemes')} and {_plural(len(entries), 'Entry rule', 'Entry rules')}.")
        else:
            self.summary.setText("Every Entry that fits the filters already has an Entry rule here.")
        if self.seed_button is not None:
            self.seed_button.setEnabled(bool(entries))

    def accept(self):
        self.seeded = seed_logography(self.orthography, self.candidates())
        super().accept()

__all__ = ["SeedLogographyDialog"]
