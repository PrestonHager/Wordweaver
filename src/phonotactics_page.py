# phonotactics_page.py

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QAbstractItemView, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLayout, QLineEdit, QListWidget, QListWidgetItem, QScrollArea, QSpinBox, QVBoxLayout, QWidget

from ipa_input import IpaLineEdit
from lexicon import Form
from phonotactics import LENGTH_MARK, ConstraintAtom, ConstraintMode, IPAFeature, PhonotacticConstraint, Position, StressRule, SyllablePart, SyllablePosition, SyllableStructure, parse_notation, write_notation, write_syllables
from theme import theme
from widgets import Button, Card, FlowLayout, PageHeader, label
from wordweaver_project import Language

class StructureView(QWidget):
    """Draws a Syllable Structure's positions, grouped under Onset, Nucleus, and Coda.

    Optional positions are dashed, and positions that allow Length get a ː.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(18)
        self.parts: dict[SyllablePart, list[str]] = {}

    def _clear_layout(self, layout: QLayout):
        while layout.count():
            item = layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
                widget.deleteLater()
                continue
            child_layout = item.layout()
            if child_layout is not None:
                self._clear_layout(child_layout)
                child_layout.deleteLater()

    def show_positions(self, positions: list[Position]):
        # First, clear out the last structure.
        while self.row.count():
            item = self.row.takeAt(0)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
                else:
                    layout = item.layout()
                    if layout is not None:
                        self._clear_layout(layout)
                        layout.deleteLater()
        # Then draw each part that has positions, with its name under it.
        self.parts = {}
        for part in SyllablePart:
            in_part = [p for p in positions if p.part is part]
            if not in_part:
                continue
            self.parts[part] = [f"({p.label})" if p.optional else p.label for p in in_part]
            group = QVBoxLayout()
            group.setSpacing(4)
            boxes = QHBoxLayout()
            boxes.setSpacing(4)
            for position in in_part:
                box = label(position.label + (LENGTH_MARK if position.allows_length else ""), "position", self)
                box.setProperty("optional", position.optional)
                name = position.phoneme_class.name if position.phoneme_class is not None else "no Class"
                name += ", optional" if position.optional else ""
                box.setToolTip(name + (", allows Length" if position.allows_length else ""))
                boxes.addWidget(box)
            group.addLayout(boxes)
            group.addWidget(label(str(part).upper(), "section", self))
            self.row.addLayout(group)
        self.row.addStretch()

class StructuresCard(Card):
    """Lists a Language's Syllable Structures, with a builder to add and edit them."""

    # Sent whenever a structure changes, so the Form check can run again.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None
        self.selected: SyllableStructure | None = None
        # The positions the builder allows Length on, and the labels they were picked for.
        self.long_positions: set[int] = set()
        self._long_labels: list[str] = []

        # First, the title and a short how-to.
        title_row = QHBoxLayout()
        title_row.addWidget(label("SYLLABLE STRUCTURES", "section"))
        self.count = label("0", "badge")
        title_row.addWidget(self.count)
        title_row.addStretch()
        self.content.addLayout(title_row)
        how_to = label("Write each structure like (C)V(C). Each letter is a Phoneme Class label, and parentheses make a position optional. "
                       "Put positions next to each other for a cluster, like (C)(C)V.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)

        # Then the list of structures.
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(80)
        self.list.setMaximumHeight(180)
        self.list.currentItemChanged.connect(self._on_picked)
        self.content.addWidget(self.list)

        # Now the builder: a button for each label, and the notation it writes.
        self.content.addWidget(label("BUILDER", "section", self))
        self.labels_box = QWidget(self)
        self.labels = FlowLayout(self.labels_box)
        self.content.addWidget(self.labels_box)
        notation_row = QHBoxLayout()
        self.optional = QCheckBox("Optional", self)
        self.optional.setToolTip("Add the next position in parentheses")
        notation_row.addWidget(self.optional)
        self.notation_input = QLineEdit(self)
        self.notation_input.setPlaceholderText("Notation, like (C)V(C)")
        self.notation_input.textChanged.connect(self._preview)
        self.notation_input.returnPressed.connect(self.save_structure)
        notation_row.addWidget(self.notation_input, 1)
        self.back_button = Button(icon="x", variant="ghost", tooltip="Take off the last position", parent=self)
        self.back_button.clicked.connect(self.remove_last_position)
        notation_row.addWidget(self.back_button)
        self.content.addLayout(notation_row)
        self.preview = StructureView(self)
        self.content.addWidget(self.preview)

        # Then a box for each position, to pick where long Phonemes can go.
        self.content.addWidget(label("LENGTH", "section", self))
        self.length_note = label("", "muted", self)
        self.length_note.setWordWrap(True)
        self.content.addWidget(self.length_note)
        self.length_box = QWidget(self)
        self.length_checks = FlowLayout(self.length_box)
        self.content.addWidget(self.length_box)

        # Then how often the Word Generator picks the structure.
        self.content.addWidget(label("FREQUENCY", "section", self))
        note = label("How common the structure is in generated Forms, as a weight. Blank counts as 1, so 0.05 makes it rare next to the others. "
                     "Checking a Form ignores it.", "muted", self)
        note.setWordWrap(True)
        self.content.addWidget(note)
        self.frequency_input = QLineEdit(self)
        self.frequency_input.setPlaceholderText("equal")
        self.frequency_input.setMaximumWidth(90)
        self.frequency_input.returnPressed.connect(self.save_structure)
        self.content.addWidget(self.frequency_input)

        # Finally, the buttons and a place for errors.
        buttons = QHBoxLayout()
        self.add_button = Button("Add Structure", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_structure)
        buttons.addWidget(self.add_button)
        self.save_button = Button("Save Changes", "save", parent=self)
        self.save_button.clicked.connect(self.save_structure)
        buttons.addWidget(self.save_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_structure)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        self.content.addLayout(buttons)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

    def set_language(self, language: Language | None):
        self.language = language
        self.selected = None
        self.long_positions = set()
        self.notation_input.clear()
        self.frequency_input.clear()
        self.refresh()

    def refresh(self):
        structures = self.language.phonotactics.syllable_structures if self.language is not None else []
        if self.selected not in structures:
            self.selected = None
        # First, refill the list, noting any structure that can't be used right now.
        self.list.blockSignals(True)
        self.list.clear()
        for structure in structures:
            text = structure.notation
            problem = structure.problem
            if problem is None:
                text += "    " + "  ·  ".join(f"{part}: {''.join(f'({p.label})' if p.optional else p.label for p in structure.part(part))}"
                                              for part in SyllablePart if structure.part(part))
                long = [f"({p.label})" if p.optional else p.label for p in structure.positions if p.allows_length]
                if long:
                    text += f"  ·  Length: {' '.join(long)}"
                if structure.frequency is not None:
                    text += f"  ·  Frequency: {structure.frequency:g}"
            else:
                text += f"    ⚠ {problem}"
            item = QListWidgetItem(text, self.list)
            item.setData(Qt.ItemDataRole.UserRole, structure.id)
            if structure is self.selected:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(str(len(structures)))
        # Then a builder button for every labelled Class.
        self.labels.clear()
        classes = [c for c in self.language.classes if c.label] if self.language is not None else []
        for phoneme_class in classes:
            button = Button(phoneme_class.label, parent=self.labels_box)
            symbols = " ".join(phoneme_class.symbols) or "no Phonemes yet"
            button.setToolTip(f"{phoneme_class.name}: {symbols}")
            button.clicked.connect(lambda _checked=False, l=phoneme_class.label: self.add_position(l))
            self.labels.addWidget(button)
        self._show_selected()

    def _on_picked(self, item: QListWidgetItem | None):
        if item is None or self.language is None:
            self.selected = None
        else:
            id = item.data(Qt.ItemDataRole.UserRole)
            self.selected = next((s for s in self.language.phonotactics.syllable_structures if s.id == id), None)
        self._show_error(None)
        self._show_selected()

    def _show_selected(self):
        # Load the picked structure into the builder, so it can be changed and saved.
        self.save_button.setEnabled(self.selected is not None)
        self.remove_button.setEnabled(self.selected is not None)
        self.add_button.setEnabled(self.language is not None)
        if self.selected is not None:
            # Load its Length first, so the preview keeps it for the same labels.
            self.long_positions = set(self.selected.long_positions)
            self._long_labels = [name for name, _optional in parse_notation(self.selected.notation)]
            self.notation_input.setText(self.selected.notation)
            self.frequency_input.setText("" if self.selected.frequency is None else f"{self.selected.frequency:g}")
        self._preview()

    def _preview(self):
        # Show the parts of whatever's typed, using a throwaway structure so nothing is saved.
        if self.language is None:
            self.preview.show_positions([])
            self._show_length([])
            return
        try:
            parsed = parse_notation(self.notation_input.text())
        except ValueError:
            self.preview.show_positions([])
            self._show_length([])
            return
        # Keep Length on positions that still have the same label, like editing a structure does.
        labels = [name for name, _optional in parsed]
        self.long_positions = {i for i in self.long_positions
                               if i < len(labels) and i < len(self._long_labels) and labels[i] == self._long_labels[i]}
        self._long_labels = labels
        positions = self._probe().positions
        self.preview.show_positions(positions)
        self._show_length(positions)

    def _probe(self) -> SyllableStructure:
        # A throwaway structure for what's in the builder, so nothing is saved.
        assert self.language is not None
        return SyllableStructure(0, self.language.phonotactics, self.notation_input.text(), self.long_positions)

    def _show_length(self, positions: list[Position]):
        # Make a box for each position, ticked when it allows Length.
        self.length_checks.clear()
        for index, position in enumerate(positions):
            text = f"({position.label})" if position.optional else position.label
            if position.part is not None:
                text += f" {position.part}"
            box = QCheckBox(text, self.length_box)
            box.setChecked(index in self.long_positions)
            box.setToolTip("Allow long Phonemes, like aː, in this position")
            box.toggled.connect(lambda on, index=index: self.set_length(index, on))
            self.length_checks.addWidget(box)
        self.refresh_length_note()

    def refresh_length_note(self):
        # Length is turned on and off on the Phonology page, so the page calls this when it comes up.
        uses_length = self.language is not None and self.language.phonotactics.uses_length
        self.length_box.setEnabled(uses_length)
        if self.language is not None and not uses_length:
            self.length_note.setText("This Language doesn't use Length. Turn on Length on the Phonology page to allow long Phonemes.")
        else:
            self.length_note.setText("Tick the positions that can hold a long Phoneme, like aː, then add or save the structure.")

    def set_length(self, index: int, on: bool):
        # This only changes the builder. Adding or saving the structure keeps it.
        if on:
            self.long_positions.add(index)
        else:
            self.long_positions.discard(index)
        if self.language is not None:
            self.preview.show_positions(self._probe().positions)

    def add_position(self, position_label: str):
        # The builder only ever writes notation, so it goes through the same checks as typing it.
        text = self.notation_input.text().strip()
        self.notation_input.setText(text + (f"({position_label})" if self.optional.isChecked() else position_label))

    def remove_last_position(self):
        try:
            positions = parse_notation(self.notation_input.text())
        except ValueError:
            self.notation_input.clear()
            return
        self.notation_input.setText(write_notation(positions[:-1]))

    def add_structure(self):
        if self.language is None:
            return
        try:
            frequency = self._frequency()
            structure = self.language.phonotactics.add_syllable_structure(self.notation_input.text())
        except ValueError as e:
            self._show_error(str(e))
            return
        structure.long_positions = self.long_positions
        structure.frequency = frequency
        self.selected = structure
        self._done()

    def save_structure(self):
        if self.selected is None:
            self.add_structure()
            return
        try:
            frequency = self._frequency()
            self.selected.notation = self.notation_input.text()
        except ValueError as e:
            self._show_error(str(e))
            return
        self.selected.long_positions = self.long_positions
        self.selected.frequency = frequency
        self._done()

    def _frequency(self) -> float | None:
        # Read the box before anything changes, so a mistake in it doesn't leave the structure half saved.
        text = self.frequency_input.text().strip()
        try:
            frequency = float(text) if text else None
        except ValueError:
            frequency = 0
        if frequency is not None and not 0 < frequency < float("inf"):
            raise ValueError("The Frequency has to be a positive number, or blank.")
        return frequency

    def remove_structure(self):
        if self.selected is None or self.language is None:
            return
        self.language.phonotactics.remove_syllable_structure(self.selected)
        self.selected = None
        self.long_positions = set()
        self.notation_input.clear()
        self.frequency_input.clear()
        self._done()

    def _done(self):
        self._show_error(None)
        self.refresh()
        self.changed.emit()

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

class FormCheckCard(Card):
    """Checks a typed Form against the Phonotactics and shows its syllables or what it breaks."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None
        self.content.addWidget(label("CHECK A FORM", "section"))
        row = QHBoxLayout()
        self.form_input = IpaLineEdit(self)
        self.form_input.setObjectName("IpaInput")
        self.form_input.setPlaceholderText("Type a Form in IPA, like stata")
        self.form_input.textChanged.connect(self.check)
        row.addWidget(self.form_input, 1)
        self.content.addLayout(row)
        self.syllables = label("", "ipa", self)
        self.content.addWidget(self.syllables)
        self.result = label("", "muted", self)
        self.result.setWordWrap(True)
        self.content.addWidget(self.result)

    def set_language(self, language: Language | None):
        self.language = language
        self.check()

    def check(self):
        text = self.form_input.text()
        if self.language is None or not text.strip():
            self.syllables.setText("")
            self.result.setProperty("role", "muted")
            self.result.setText("Type a Form to split it into syllables.")
        else:
            phonotactics = self.language.phonotactics
            violations = phonotactics.check(text)
            syllables = phonotactics.syllabify(text)
            # Show Stress too, when the rule says where it goes, and Length, which is part of the Form.
            # Free stress and Tone can't be known from the Form, so they're left off.
            if syllables:
                syllables = phonotactics.apply_suprasegmentals(syllables)
            self.syllables.setText(f"/{write_syllables(syllables)}/" if syllables else "")
            self.result.setProperty("role", "error" if violations else "muted")
            if violations:
                self.result.setText("\n".join(v.message for v in violations))
            else:
                self.result.setText("Fits the Phonotactics.")
            if phonotactics.uses_tone:
                self.result.setText(self.result.text() + "\nTone isn't part of a Form, so it only shows on generated Forms.")
        # The role changed, so the stylesheet has to look at the label again.
        style = self.result.style()
        if style is not None:
            style.unpolish(self.result)
            style.polish(self.result)

class StressCard(Card):
    """Picks the Language's stress rule, which says which syllable of a Form gets Stress."""

    # Sent when the rule changes, so anything showing stress marks can redraw.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None
        self.content.addWidget(label("STRESS", "section"))
        row = QHBoxLayout()
        self.rule = QComboBox(self)
        for rule, text in ((StressRule.INITIAL, "Initial (first syllable)"), (StressRule.FINAL, "Final (last syllable)"),
                           (StressRule.PENULTIMATE, "Penultimate (second to last)"),
                           (StressRule.ANTEPENULTIMATE, "Antepenultimate (third to last)"),
                           (StressRule.FREE, "Free (any one syllable)")):
            self.rule.addItem(text, rule)
        self.rule.currentIndexChanged.connect(self._on_rule)
        row.addWidget(self.rule)
        row.addStretch()
        self.content.addLayout(row)
        self.note = label("", "muted", self)
        self.note.setWordWrap(True)
        self.content.addWidget(self.note)

    def set_language(self, language: Language | None):
        self.language = language
        self.refresh()

    def refresh(self):
        # Set the box without its signal, so showing a Language doesn't count as editing it.
        self.rule.blockSignals(True)
        if self.language is not None:
            self.rule.setCurrentIndex(self.rule.findData(self.language.phonotactics.stress_rule))
        self.rule.blockSignals(False)
        self.rule.setEnabled(self.language is not None)
        if self.language is not None and not self.language.phonotactics.uses_stress:
            self.note.setText("This Language doesn't use Stress, so generated Forms get no stress marks. "
                              "Turn on Stress on the Phonology page to use this rule.")
        else:
            self.note.setText("Each generated Form gets one stressed syllable, marked with ˈ. "
                              "Forms too short for the rule are stressed on the syllable nearest to it.")

    def _on_rule(self, _index: int):
        if self.language is None:
            return
        self.language.phonotactics.stress_rule = self.rule.currentData()
        self.changed.emit()

class WordGeneratorCard(Card):
    """Generates new Forms from the Language's Syllable Structures."""

    lexicon_changed = pyqtSignal()  # pyright: ignore[reportCallIssue] PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None
        self.content.addWidget(label("WORD GENERATOR", "section"))
        self.content.addWidget(label("Make Forms that fit the Syllable Structures and Phonotactic Constraints.", "muted", self))
        options = QHBoxLayout()
        self.count = QSpinBox(self)
        self.count.setRange(1, 1000)
        self.count.setValue(20)
        self.count.setPrefix("Forms: ")
        options.addWidget(self.count)
        self.minimum = QSpinBox(self)
        self.minimum.setRange(1, 20)
        self.minimum.setValue(1)
        self.minimum.setPrefix("Min syllables: ")
        options.addWidget(self.minimum)
        self.maximum = QSpinBox(self)
        self.maximum.setRange(1, 20)
        self.maximum.setValue(3)
        self.maximum.setPrefix("Max syllables: ")
        options.addWidget(self.maximum)
        self.seed = QLineEdit(self)
        self.seed.setPlaceholderText("Seed (optional)")
        options.addWidget(self.seed, 1)
        self.generate_button = Button("Generate", "plus", "primary", parent=self)
        self.generate_button.clicked.connect(self.generate)
        options.addWidget(self.generate_button)
        self.content.addLayout(options)
        self.forms = QListWidget(self)
        self.forms.setObjectName("EntryList")
        self.forms.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.content.addWidget(self.forms)
        actions = QHBoxLayout()
        add_selected = Button("Add Selected", "plus", parent=self)
        add_selected.clicked.connect(self.add_selected)
        actions.addWidget(add_selected)
        add_all = Button("Add All", "plus", parent=self)
        add_all.clicked.connect(self.add_all)
        actions.addWidget(add_all)
        fill = Button("Fill Unfinished", "save", parent=self)
        fill.setToolTip("Fill unfinished Entries with selected Forms, or all Forms when none are selected")
        fill.clicked.connect(self.fill_unfinished)
        actions.addWidget(fill)
        actions.addStretch()
        self.content.addLayout(actions)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

    def set_language(self, language: Language | None):
        self.language = language
        self.forms.clear()
        self._show_error(None)

    def generate(self):
        if self.language is None:
            return
        try:
            seed_text = self.seed.text().strip()
            seed = int(seed_text) if seed_text else None
            batch = self.language.generate_syllables(
                self.count.value(), (self.minimum.value(), self.maximum.value()), seed
            )
        except ValueError as error:
            self.forms.clear()
            self._show_error(str(error))
            return
        self._show_error(None)
        self.forms.clear()
        # Show each Form with its syllable breaks and Stress, Tone, and Length marks, but keep the plain Form to add to the Lexicon.
        # Length is part of the Form, so its ː stays in.
        for syllables in batch:
            form = Form(symbol for syllable in syllables for symbol in syllable.symbols)
            item = QListWidgetItem(write_syllables(syllables), self.forms)
            item.setData(Qt.ItemDataRole.UserRole, form)

    def _picked_forms(self) -> list[Form]:
        items = self.forms.selectedItems()
        if not items:
            items = [item for i in range(self.forms.count()) if (item := self.forms.item(i)) is not None]
        return [form for item in items
                if (form := item.data(Qt.ItemDataRole.UserRole)) is not None]

    def add_selected(self):
        self._add_forms(self._picked_forms())

    def add_all(self):
        forms = []
        for i in range(self.forms.count()):
            item = self.forms.item(i)
            if item is not None:
                form = item.data(Qt.ItemDataRole.UserRole)
                if form is not None:
                    forms.append(form)
        self._add_forms(forms)

    def _add_forms(self, forms: list[Form]):
        if self.language is None or not forms:
            return
        self.language.lexicon.add_generated_forms(forms)
        self._remove_forms(forms)
        self.lexicon_changed.emit()

    def fill_unfinished(self):
        if self.language is None:
            return
        forms = self._picked_forms()
        if not forms:
            return
        applied = min(len(forms), len(self.language.lexicon.unfinished()))
        self.language.lexicon.fill_unfinished(forms)
        self._remove_forms(forms[:applied])
        self.lexicon_changed.emit()

    def _remove_forms(self, forms: list[Form]):
        for index in reversed(range(self.forms.count())):
            item = self.forms.item(index)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) in forms:
                self.forms.takeItem(index)

    def _show_error(self, message: str | None):
        self.error.setText(message or "")
        self.error.setVisible(message is not None)

class ConstraintsCard(Card):
    """Builds Phonotactic Constraints from Phonemes and Phoneme Classes."""

    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.language: Language | None = None
        self.atoms: list[ConstraintAtom] = []
        # The sequences a limit constraint allows, once its own sequence is set. None means that hasn't happened yet.
        self.limited: list[ConstraintAtom] | None = None
        self.allowed: list[list[ConstraintAtom]] = []
        title = QHBoxLayout()
        title.addWidget(label("PHONOTACTIC CONSTRAINTS", "section"))
        self.count = label("0", "badge")
        title.addWidget(self.count)
        title.addStretch()
        self.content.addLayout(title)
        how_to = label("Ban a Phoneme or Class in a Syllable Part, or add several atoms to ban a sequence. "
                       "Sequences may cross syllable boundaries. Match a feature to make one spot share its place with a later one, "
                       "like a Coda nasal and the next Onset, or be the same Phoneme. Limit a sequence to a list to allow only some pairs, "
                       "like the diphthongs ai̯ and ei̯. Untick a constraint to switch it off without removing it.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        self.list = QListWidget(self)
        self.list.setObjectName("EntryList")
        self.list.setMinimumHeight(60)
        self.list.setMaximumHeight(150)
        self.list.currentItemChanged.connect(lambda _current, _previous: self.remove_button.setEnabled(self.list.currentItem() is not None))
        self.list.itemChanged.connect(self.switch_constraint)
        self.content.addWidget(self.list)
        theme.changed.connect(self._style_items)
        self.content.addWidget(label("ADD PHONEME OR CLASS", "section", self))
        self.labels_box = QWidget(self)
        self.labels = FlowLayout(self.labels_box)
        self.content.addWidget(self.labels_box)
        self.sequence = label("No atoms selected", "ipa", self)
        self.content.addWidget(self.sequence)
        scope = QHBoxLayout()
        self.part = QComboBox(self)
        self.part.addItem("Anywhere", None)
        for value in SyllablePart:
            self.part.addItem(str(value), value)
        scope.addWidget(self.part)
        self.position = QComboBox(self)
        for value, text in ((SyllablePosition.ANY, "Any syllable"), (SyllablePosition.FIRST, "First syllable"),
                            (SyllablePosition.MIDDLE, "Middle syllable"), (SyllablePosition.LAST, "Last syllable"),
                            (SyllablePosition.ONLY, "Only syllable"), (SyllablePosition.NON_FIRST, "Non-first syllables"),
                            (SyllablePosition.NON_LAST, "Non-last syllables")):
            self.position.addItem(text, value)
        scope.addWidget(self.position)
        self.mode = QComboBox(self)
        self.mode.addItem("Ban sequence", ConstraintMode.BAN)
        self.mode.addItem("Only allow sequence", ConstraintMode.ALLOW)
        self.mode.addItem("Match a feature", ConstraintMode.MATCH)
        self.mode.addItem("Limit sequence to a list", ConstraintMode.LIMIT)
        scope.addWidget(self.mode)
        self.across = QCheckBox("Across syllable boundaries", self)
        self.across.setChecked(True)
        scope.addWidget(self.across)
        self.content.addLayout(scope)
        # A match constraint needs a second spot and a feature, so these only show for that mode.
        self.match_box = QWidget(self)
        match_row = QHBoxLayout(self.match_box)
        match_row.setContentsMargins(0, 0, 0, 0)
        match_row.addWidget(label("MATCHES", "section", self.match_box))
        self.feature = QComboBox(self.match_box)
        for value in IPAFeature:
            text = str(value)
            self.feature.addItem(text[:1].upper() + text[1:], value)
        match_row.addWidget(self.feature)
        match_row.addWidget(label("of", "muted", self.match_box))
        self.target = QComboBox(self.match_box)
        match_row.addWidget(self.target)
        self.target_part = QComboBox(self.match_box)
        self.target_part.addItem("Anywhere", None)
        for value in SyllablePart:
            self.target_part.addItem(str(value), value)
        self.target_part.setCurrentIndex(self.target_part.findData(SyllablePart.ONSET))
        match_row.addWidget(self.target_part)
        match_row.addStretch()
        self.content.addWidget(self.match_box)
        # A limit constraint needs its list, which is picked with the same buttons as the sequence.
        self.limit_box = QWidget(self)
        limit_row = QHBoxLayout(self.limit_box)
        limit_row.setContentsMargins(0, 0, 0, 0)
        self.limit_note = label("", "muted", self.limit_box)
        self.limit_note.setWordWrap(True)
        limit_row.addWidget(self.limit_note, 1)
        self.limit_button = Button("Set Sequence", "plus", parent=self.limit_box)
        self.limit_button.clicked.connect(self.add_limit_step)
        limit_row.addWidget(self.limit_button)
        self.content.addWidget(self.limit_box)
        self.mode.currentIndexChanged.connect(self._show_mode)
        self._show_mode()
        buttons = QHBoxLayout()
        self.add_button = Button("Add Constraint", "plus", "primary", parent=self)
        self.add_button.clicked.connect(self.add_constraint)
        buttons.addWidget(self.add_button)
        self.clear_button = Button("Clear Sequence", "x", parent=self)
        self.clear_button.clicked.connect(self.clear_sequence)
        buttons.addWidget(self.clear_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self)
        self.remove_button.clicked.connect(self.remove_constraint)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        self.content.addLayout(buttons)
        self.error = label("", "error", self)
        self.error.setWordWrap(True)
        self.error.hide()
        self.content.addWidget(self.error)

    def set_language(self, language: Language | None):
        self.language = language
        self.clear_sequence()
        self.refresh()

    def refresh(self):
        # Block itemChanged while we fill the list, so setting the boxes doesn't count as switching.
        self.list.blockSignals(True)
        self.list.clear()
        constraints = self.language.phonotactics.constraints if self.language is not None else []
        for constraint in constraints:
            item = QListWidgetItem(self.list)
            item.setData(Qt.ItemDataRole.UserRole, constraint.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            self._style_item(item, constraint)
        self.list.blockSignals(False)
        self.count.setText(str(len(constraints)))
        self.remove_button.setEnabled(self.list.currentItem() is not None)
        self.labels.clear()
        # Fill the second spot's choices, keeping the one that was picked if it's still there.
        # The data is "class:" or "phoneme:" and then the value, since Qt can't compare Python tuples.
        picked = self.target.currentData()
        self.target.clear()
        self.target.addItem("Any Phoneme", "")
        if self.language is None:
            return
        for phoneme_class in self.language.classes:
            self.target.addItem(phoneme_class.name, f"class:{phoneme_class.label or phoneme_class.name}")
        for symbol in self.language.inventory.symbols:
            self.target.addItem(symbol, f"phoneme:{symbol}")
        self.target.setCurrentIndex(max(0, self.target.findData(picked or "")))
        for phoneme_class in self.language.classes:
            value = phoneme_class.label or phoneme_class.name
            button = Button(value, parent=self.labels_box)
            button.setToolTip(f"Class: {phoneme_class.name}")
            button.clicked.connect(lambda _checked=False, value=value: self.add_atom(value, True))
            self.labels.addWidget(button)
        for symbol in self.language.inventory.symbols:
            button = Button(symbol, parent=self.labels_box)
            button.setToolTip("Phoneme")
            button.clicked.connect(lambda _checked=False, value=symbol: self.add_atom(value, False))
            self.labels.addWidget(button)

    def switch_constraint(self, item: QListWidgetItem):
        # The box is the switch, so ticking it turns the constraint on and unticking turns it off.
        constraint = self._constraint_for(item)
        if constraint is None:
            return
        enabled = item.checkState() == Qt.CheckState.Checked
        if enabled == constraint.enabled:
            return
        constraint.enabled = enabled
        self.list.blockSignals(True)
        self._style_item(item, constraint)
        self.list.blockSignals(False)
        self.changed.emit()

    def _constraint_for(self, item: QListWidgetItem) -> PhonotacticConstraint | None:
        if self.language is None:
            return None
        constraint_id = item.data(Qt.ItemDataRole.UserRole)
        return next((c for c in self.language.phonotactics.constraints if c.id == constraint_id), None)

    def _style_item(self, item: QListWidgetItem, constraint: PhonotacticConstraint):
        # Off constraints are greyed out and say so, so you can spot them at a glance.
        item.setCheckState(Qt.CheckState.Checked if constraint.enabled else Qt.CheckState.Unchecked)
        if constraint.enabled:
            item.setText(str(constraint))
            item.setForeground(QColor(theme.color("text")))
            item.setToolTip("On. Untick to switch it off.")
        else:
            item.setText(f"{constraint} (off)")
            item.setForeground(QColor(theme.color("muted")))
            item.setToolTip("Off, so the Form check, the Word Generator, and the Lexicon ignore it. Tick to switch it back on.")

    def _style_items(self):
        # The theme changed, so recolor the items to match.
        self.list.blockSignals(True)
        for row in range(self.list.count()):
            item = self.list.item(row)
            constraint = self._constraint_for(item) if item is not None else None
            if item is not None and constraint is not None:
                self._style_item(item, constraint)
        self.list.blockSignals(False)

    def add_atom(self, value: str, is_class: bool):
        self.atoms.append(ConstraintAtom(value, is_class))
        self._show_sequence()

    def clear_sequence(self):
        self.atoms = []
        self.limited = None
        self.allowed = []
        self._show_sequence()

    def _show_sequence(self):
        def write(atoms: list[ConstraintAtom]) -> str:
            return " ".join(str(atom) for atom in atoms)
        if self.limited is None:
            self.sequence.setText(write(self.atoms) or "No atoms selected")
            self.limit_note.setText("Pick the sequence to limit, like V G, then set it.")
            self.limit_button.setText("Set Sequence")
        else:
            choices = [write(choice) for choice in self.allowed] + ([write(self.atoms)] if self.atoms else [])
            self.sequence.setText(f"{write(self.limited)} only as {', '.join(choices) or '…'}")
            self.limit_note.setText("Now pick each sequence to allow, like a i̯, and add it to the list.")
            self.limit_button.setText("Allow This")

    def add_limit_step(self):
        # The first step keeps the sequence, and each one after that allows what's picked.
        if not self.atoms:
            return
        if self.limited is None:
            self.limited = self.atoms
        else:
            self.allowed.append(self.atoms)
        self.atoms = []
        self._show_sequence()

    def add_constraint(self):
        if self.language is None:
            return
        try:
            if self.mode.currentData() is ConstraintMode.MATCH:
                self._add_match()
            elif self.mode.currentData() is ConstraintMode.LIMIT:
                self._add_limit()
            else:
                self.language.phonotactics.add_constraint(
                    self.atoms, self.part.currentData(), self.position.currentData(), self.across.isChecked(), self.mode.currentData())
        except ValueError as e:
            self.error.setText(str(e))
            self.error.show()
            return
        self.error.hide()
        self.clear_sequence()
        self.refresh()
        self.changed.emit()

    def _add_match(self):
        # The picked atom is the first spot, and the second spot comes from the match row.
        assert self.language is not None
        if len(self.atoms) != 1:
            raise ValueError("Pick one Phoneme or Class for the first spot, like N for a Coda nasal")
        kind, _, value = (self.target.currentData() or "").partition(":")
        target = ConstraintAtom(value, kind == "class") if value else None
        self.language.phonotactics.add_match_constraint(
            self.atoms[0], self.part.currentData(), target, self.target_part.currentData(),
            self.feature.currentData(), self.position.currentData(), self.across.isChecked())

    def _add_limit(self):
        assert self.language is not None
        if self.limited is None:
            raise ValueError("Set the sequence first, then add each one to allow")
        # Count what's picked but not added to the list yet, since it shows in the list too.
        allowed = self.allowed + ([self.atoms] if self.atoms else [])
        self.language.phonotactics.add_limit_constraint(
            self.limited, allowed, self.part.currentData(), self.position.currentData(), self.across.isChecked())

    def _show_mode(self):
        # In a match, the boundary box says whether the second spot is in the next syllable.
        matching = self.mode.currentData() is ConstraintMode.MATCH
        limiting = self.mode.currentData() is ConstraintMode.LIMIT
        self.match_box.setVisible(matching)
        self.limit_box.setVisible(limiting)
        # Only a limit has steps, so leaving it puts its sequence back.
        if not limiting and self.limited is not None:
            self.atoms = self.limited
            self.limited = None
            self.allowed = []
        self._show_sequence()
        self.across.setText("In the next syllable" if matching else "Across syllable boundaries")

    def remove_constraint(self):
        item = self.list.currentItem()
        if item is None or self.language is None:
            return
        constraint = self._constraint_for(item)
        if constraint is not None:
            self.language.phonotactics.remove_constraint(constraint)
        self.refresh()
        self.changed.emit()

class PhonotacticsPage(QWidget):
    """Edit one Language's Phonotactics and check Forms against them."""

    lexicon_changed = pyqtSignal()  # pyright: ignore[reportCallIssue] PyQt6 stub bug, see pyproject.
    # Sent when a Syllable Structure or Phonotactic Constraint changes, so the Lexicon can check its Entries again.
    rules_changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.language: Language | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        body = QWidget(scroll)
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)

        self.header = PageHeader("Phonotactics", "", body)
        layout.addWidget(self.header)
        self.structures_card = StructuresCard(body)
        layout.addWidget(self.structures_card)
        self.constraints_card = ConstraintsCard(body)
        layout.addWidget(self.constraints_card)
        self.stress_card = StressCard(body)
        layout.addWidget(self.stress_card)
        self.check_card = FormCheckCard(body)
        self.structures_card.changed.connect(self.check_card.check)
        self.constraints_card.changed.connect(self.check_card.check)
        self.stress_card.changed.connect(self.check_card.check)
        self.structures_card.changed.connect(self.rules_changed)
        self.constraints_card.changed.connect(self.rules_changed)
        layout.addWidget(self.check_card)
        self.generator_card = WordGeneratorCard(body)
        self.generator_card.lexicon_changed.connect(self.lexicon_changed)
        layout.addWidget(self.generator_card)
        layout.addStretch()

    def set_language(self, language: Language | None):
        self.language = language
        self.header.subtitle.setText(f"How the Phonemes of {language.name} combine into syllables." if language is not None else "")
        self.structures_card.set_language(language)
        self.constraints_card.set_language(language)
        self.stress_card.set_language(language)
        self.check_card.set_language(language)
        self.generator_card.set_language(language)

    def showEvent(self, event):
        # Stress and Length are turned on and off on the Phonology page, so check them again whenever this page comes up.
        super().showEvent(event)
        self.stress_card.refresh()
        self.structures_card.refresh_length_note()
        self.check_card.check()

    def refresh(self):
        # Classes and the inventory live on the Phonology page, so redraw anything that uses them.
        self.structures_card.refresh()
        self.constraints_card.refresh()
        self.stress_card.refresh()
        self.check_card.check()
        self.generator_card.set_language(self.language)

__all__ = ["ConstraintsCard", "FormCheckCard", "PhonotacticsPage", "StressCard", "StructureView", "WordGeneratorCard"]
