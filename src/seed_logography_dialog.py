# seed_logography_dialog.py
#
# Seed from Unused Words: pick which Entries get their own new Grapheme and Entry-level rule in a logography,
# with filters by Tag and Part of Speech, and the Script they go in. See logography_seed.py.

from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLineEdit, QListWidget, QVBoxLayout, QWidget

from lexicon import Entry
from logography_seed import SeededLogogram, logogram_name, seed_candidates, seed_logography
from orthography import Orthography
from script_change import ScriptChange, change_script, graphemes_written, new_script_name
from tag_widgets import TagFilter
from tags import Tag
from widgets import label
from wordweaver_project import Language, Project

# What the Script picker holds for the Orthography's own Script, and for a new one.
THIS_SCRIPT = "this"
NEW_SCRIPT = "new"

def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"

class SeedLogographyDialog(QDialog):
    """Says how many Logograms a seed adds, with filters by Tag and Part of Speech, and seeds them on Seed.

    With the Project, it can start the logography on a new Script of its own first, so the Logograms get their own font
    and Keyboard Layout, rather than going in a Script other Orthographies write with too.
    `seeded` holds what was added, once it's accepted, and `script_change` the move to the new Script, if there was one.
    """

    def __init__(self, language: Language, orthography: Orthography, parent: QWidget | None = None, project: Project | None = None):
        super().__init__(parent)
        self.language = language
        self.orthography = orthography
        self.project = project
        self.seeded: list[SeededLogogram] = []
        self.script_change: ScriptChange | None = None
        self.setWindowTitle("Seed from Unused Words")
        layout = QVBoxLayout(self)
        how_to = label(f"Each Entry that {orthography.name} doesn't write with its own Graphemes yet gets a new Grapheme, "
                       "named after its first Gloss, and an Entry rule that writes it with that Grapheme. Draw their Glyphs afterwards. "
                       "Entries without a Form yet are left out.", "muted", self)
        how_to.setWordWrap(True)
        layout.addWidget(how_to)

        # First, the Script they go in: the Orthography's own, or a new one.
        script_row = QHBoxLayout()
        script_row.addWidget(label("Add them to", None, self))
        self.script_picker = QComboBox(self)
        self.script_picker.addItem(orthography.script.name, THIS_SCRIPT)
        if project is not None:
            self.script_picker.addItem("A new Script of its own", NEW_SCRIPT)
        self.script_picker.setToolTip("The Script the new Graphemes go in. Its font and Keyboard Layout are made from its Graphemes.")
        self.script_picker.currentIndexChanged.connect(self._update_script)
        script_row.addWidget(self.script_picker, 1)
        self.script_name_input = QLineEdit(new_script_name(project, orthography) if project is not None else "", self)
        self.script_name_input.setPlaceholderText("Name of the new Script")
        script_row.addWidget(self.script_name_input, 1)
        layout.addLayout(script_row)
        self.script_note = label(self._shared_note(), "muted", self)
        self.script_note.setWordWrap(True)
        layout.addWidget(self.script_note)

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
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        self.seed_button = self.buttons.addButton("Seed", QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.setMinimumWidth(460)
        # A Script that's shared, or has other Graphemes, would put the Logograms in a font and keyboard with them, so a new one is the start.
        if self.script_note.text():
            self.script_picker.setCurrentIndex(self.script_picker.findData(NEW_SCRIPT))
        self._update_script()
        self._update()

    def _shared_note(self) -> str:
        # Why the Orthography's Script might not be the place for its Logograms, or "" if it is.
        if self.project is None:
            return ""
        script = self.orthography.script
        others = [f"{o.name} ({language.name})" for language in self.project.languages for o in language.orthographies.using(script)
                  if o is not self.orthography]
        own = {grapheme.id for grapheme in graphemes_written(self.orthography)}
        extra = [grapheme for grapheme in script if grapheme.id not in own]
        if not others and not extra:
            return ""
        reasons = []
        if others:
            reasons.append(f"{', '.join(others)} {'writes' if len(others) == 1 else 'write'} with it too")
        if extra:
            reasons.append(f"it has {_plural(len(extra), 'other Grapheme', 'other Graphemes')}")
        return (f"{script.name} isn't only this logography's: {' and '.join(reasons)}. Its font and Keyboard Layout would mix them with the "
                f"Logograms, so a new Script of its own is picked. The Graphemes {self.orthography.name} writes with already come along.")

    def wants_new_script(self) -> bool:
        return self.script_picker.currentData() == NEW_SCRIPT

    def _update_script(self):
        self.script_name_input.setVisible(self.wants_new_script())
        self.script_note.setVisible(bool(self.script_note.text()))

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
        entries = self.candidates()
        if self.wants_new_script() and self.project is not None:
            try:
                script = self.project.scripts.add(self.script_name_input.text())
            except ValueError as e:
                self.error.setText(str(e))
                self.error.show()
                return
            self.script_change = change_script(self.project, self.orthography, script)
        self.seeded = seed_logography(self.orthography, entries)
        super().accept()

__all__ = ["SeedLogographyDialog"]
