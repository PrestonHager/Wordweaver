# script_change_dialog.py
#
# Move to Script: make an Orthography write with another of the Project's Scripts, or a new one of its own, and bring the
# Graphemes it writes with, and their Glyphs, along. See script_change.py.

from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from orthography import Orthography
from script_change import ScriptChange, change_script, new_script_name, plan_script_change
from widgets import label
from wordweaver_project import Project
from writing import Script

# What the Script picker holds for "a new Script of its own".
NEW_SCRIPT = "new"
# How many names the summary lists before it says how many more.
SHOWN_NAMES = 6

def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"

def _names(names: list[str]) -> str:
    shown = ", ".join(names[:SHOWN_NAMES])
    return shown + (f" and {len(names) - SHOWN_NAMES} more" if len(names) > SHOWN_NAMES else "")

def describe_change(change: ScriptChange, target_name: str) -> str:
    """What a Script change does, in a sentence or two, like "Moves 300 Graphemes with their Glyphs to Glyphs."."""
    if not change.count:
        return f"{change.orthography.name} doesn't write with any Graphemes yet, so it just starts writing with {target_name}."
    parts = []
    if change.moved:
        parts.append(f"Moves {_plural(len(change.moved), 'Grapheme', 'Graphemes')} with their Glyphs to {target_name}.")
    if change.copied:
        copied = f"Copies {_plural(len(change.copied), 'Grapheme', 'Graphemes')} with their Glyphs to {target_name}"
        if change.kept_for:
            reasons = sorted({reason for reasons in change.kept_for.values() for reason in reasons})
            copied += f", since {_names(reasons)} still {'uses' if len(reasons) == 1 else 'use'} them in {change.source.name}"
        parts.append(copied + ".")
    if change.matched:
        parts.append(f"Writes {_plural(len(change.matched), 'Grapheme', 'Graphemes')} with the ones {target_name} has already, "
                     f"like {change.matched[0][1].name}.")
    return " ".join(parts) + " The Entry rules and Spelling Rules keep writing the same Graphemes."

class ScriptChangeDialog(QDialog):
    """Picks the Script an Orthography moves to, and whether its Graphemes are moved or copied, then moves it on Move.

    `change` holds what was done, once it's accepted.
    """

    def __init__(self, project: Project, orthography: Orthography, parent: QWidget | None = None):
        super().__init__(parent)
        self.project = project
        self.orthography = orthography
        self.change: ScriptChange | None = None
        self.setWindowTitle("Move to Script")
        layout = QVBoxLayout(self)
        how_to = label(f"{orthography.name} writes with {orthography.script.name}. Move it to another Script, like one of its own, "
                       "so that Script's font and Keyboard Layout have its Graphemes. The Graphemes it writes with come along, "
                       "with their Glyphs and code points, so text you've typed keeps working.", "muted", self)
        how_to.setWordWrap(True)
        layout.addWidget(how_to)

        row = QHBoxLayout()
        row.addWidget(label("Move to", None, self))
        self.script_picker = QComboBox(self)
        for script in project.scripts:
            if script is not orthography.script:
                self.script_picker.addItem(script.name, script.id)
        self.script_picker.addItem("A new Script", NEW_SCRIPT)
        self.script_picker.currentIndexChanged.connect(self._update)
        row.addWidget(self.script_picker, 1)
        self.name_input = QLineEdit(new_script_name(project, orthography), self)
        self.name_input.setPlaceholderText("Name of the new Script")
        self.name_input.textChanged.connect(self._update)
        row.addWidget(self.name_input, 1)
        layout.addLayout(row)
        self.copy_box = QCheckBox("Copy them, and leave the originals where they are", self)
        self.copy_box.setToolTip("Graphemes another Orthography writes with are always copied")
        self.copy_box.toggled.connect(self._update)
        layout.addWidget(self.copy_box)

        self.summary = label("", None, self)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        self.move_button = self.buttons.addButton("Move", QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.setMinimumWidth(480)
        # A new Script is the likely pick, since that's how a logography gets a font and keyboard of its own.
        self.script_picker.setCurrentIndex(self.script_picker.findData(NEW_SCRIPT))
        self._update()

    def picked_script(self) -> Script | None:
        """The Script picked to move to, or None for a new one."""
        data = self.script_picker.currentData()
        return None if data == NEW_SCRIPT else self.project.scripts.get(data)

    def plan(self) -> ScriptChange:
        """What Move would do with the choices as they are."""
        return plan_script_change(self.project, self.orthography, self.picked_script(), self.copy_box.isChecked())

    def _update(self):
        new = self.picked_script() is None
        self.name_input.setVisible(new)
        name = (self.name_input.text().strip() if new else self.script_picker.currentText()) or "the new Script"
        self.summary.setText(describe_change(self.plan(), name))
        self.error.hide()

    def accept(self):
        target = self.picked_script()
        if target is None:
            try:
                target = self.project.scripts.add(self.name_input.text())
            except ValueError as e:
                self.error.setText(str(e))
                self.error.show()
                return
        self.change = change_script(self.project, self.orthography, target, self.copy_box.isChecked())
        super().accept()

__all__ = ["NEW_SCRIPT", "ScriptChangeDialog", "describe_change"]
