# lexicon_page.py

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLineEdit, QListWidget, QInputDialog, QListWidgetItem, QMessageBox, QVBoxLayout, QWidget

import logging

from borrow_dialog import BorrowDialog
from calque_dialog import CalqueDialog
from concepticon import concept_lists, concepticon_lookup
from derive_dialog import DeriveDialog, derivation_text
from entry_editor import EntryEditor, etymon_text, exception_text, morpheme_notation
from grammar import InflectionClass, PartOfSpeech
from descent_exception import EntryException
from lexicon import ConceptSource, Definition, Entry, SearchField, SortOrder
from paradigm_table import ParadigmTable
from pick_form_dialog import PickFormDialog, competing_text
from reanalysis import made_by_text
from senses import LinkedSense, SenseLookup, look_up_reference
from script_text import ScriptWriter, WrittenText, WrittenTextDelegate, set_written
from tag_widgets import TagFilter, TagManager
from widgets import Button, Card, EmptyState, FlowLayout, PageHeader, label
from wordweaver_project import Language, Project

class LexiconPage(QWidget):
    """The picked Language's Entries, with buttons to add, edit, and remove them."""

    # Sent when the Entry editor adds a Phoneme to the Inventory from a Form warning.
    inventory_changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.logger = logging.getLogger(__name__ + "." + self.__class__.__name__)
        self.project: Project | None = None
        self.language: Language | None = None
        # Where linked Concepticon concepts get their names. Tests swap in a small table.
        self.concepts: SenseLookup = concepticon_lookup()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)

        # First, the header with the Tag manager and Add Entry actions.
        self.header = PageHeader("Lexicon", "", self)
        manage_tags = Button("Manage Tags", "pencil", parent=self)
        manage_tags.clicked.connect(self.manage_tags)
        self.header.add_action(manage_tags)
        # Loanwords come from another Language's Lexicon, with their Form adapted to this one.
        self.borrow_button = borrow = Button("Borrow", "import", tooltip="Borrow a word from another Language as a Loanword", parent=self)
        borrow.clicked.connect(self.borrow_entry)
        self.header.add_action(borrow)
        # Calques take another Language's word's meaning, built from this one's own Morphemes.
        self.calque_button = calque = Button("Calque", "languages", tooltip="Make a Calque: build another Language's word from this one's Morphemes", parent=self)
        calque.clicked.connect(self.calque_entry)
        self.header.add_action(calque)
        # Concept lists like the Swadesh 100 add an unfinished Entry for each concept, linked to it. The File menu has it too.
        # The header is tight on a narrow window, so the button is short like Borrow and Calque, and its full name is in the tooltip.
        self.seed_button = seed = Button("Seed…", "sprout", tooltip="Seed from Concept List: add an unfinished Entry for each concept in a list like the Swadesh 100", parent=self)
        seed.setAccessibleName("Seed from Concept List…")
        seed.clicked.connect(self.seed_from_concept_list)
        self.header.add_action(seed)
        add = Button("Add Entry", "plus", "primary", parent=self)
        add.clicked.connect(self.add_entry)
        self.header.add_action(add)
        layout.addWidget(self.header)

        # Then the Entry list in a card, with buttons for the picked Entry under it.
        self.list_card = Card(self)
        # The search box and Tag filter sit on top, so you can work on one group of words at a time.
        toolbar = QHBoxLayout()
        self.search_box = QLineEdit(self.list_card)
        self.search_box.setPlaceholderText("Search")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._update_lexicon_list)
        toolbar.addWidget(self.search_box, 1)
        self.search_field_picker = QComboBox(self.list_card)
        for field in SearchField:
            self.search_field_picker.addItem(str(field), field)
        self.search_field_picker.setCurrentIndex(list(SearchField).index(SearchField.GLOSS))
        self.search_field_picker.currentIndexChanged.connect(self._update_lexicon_list)
        toolbar.addWidget(self.search_field_picker)
        toolbar.addSpacing(8)
        toolbar.addWidget(label("Tag", "muted", self.list_card))
        self.tag_filter = TagFilter(self.list_card)
        self.tag_filter.setMinimumWidth(160)
        self.tag_filter.currentIndexChanged.connect(self._update_lexicon_list)
        toolbar.addWidget(self.tag_filter)
        toolbar.addSpacing(8)
        toolbar.addWidget(label("Sort", "muted", self.list_card))
        self.sort_picker = QComboBox(self.list_card)
        for order in SortOrder:
            self.sort_picker.addItem(str(order), order)
        self.sort_picker.currentIndexChanged.connect(self._update_lexicon_list)
        toolbar.addWidget(self.sort_picker)
        self.list_card.content.addLayout(toolbar)
        # The filters go on their own row, so the search box keeps its room. It wraps when the window is narrow.
        filter_row = QWidget(self.list_card)
        filters = FlowLayout(filter_row, spacing=14)
        # Unfinished Entries have no Form yet, like the ones seeded from a concept list.
        self.unfinished_filter = QCheckBox("Unfinished only", self.list_card)
        self.unfinished_filter.setToolTip("Only show Entries that don't have a Form yet")
        self.unfinished_filter.toggled.connect(self._update_lexicon_list)
        filters.addWidget(self.unfinished_filter)
        # This one is handy after changing a rule, to find the older Entries that don't fit anymore.
        self.breaking_filter = QCheckBox("Breaks the Phonotactics", self.list_card)
        self.breaking_filter.setToolTip("Only show Entries whose Form breaks the Phonotactics, with what they break")
        self.breaking_filter.toggled.connect(self._update_lexicon_list)
        filters.addWidget(self.breaking_filter)
        # A daughter's hand-edited inherited Entries, which Recalculation keeps as they are. Only daughters show it.
        self.exceptions_filter = QCheckBox("Exceptions only", self.list_card)
        self.exceptions_filter.setToolTip("Only show inherited Entries whose hand edits are kept as an Exception")
        self.exceptions_filter.toggled.connect(self._update_lexicon_list)
        filters.addWidget(self.exceptions_filter)
        # A daughter with two parents can get two Forms for one Entry, and waits for you to pick.
        self.competing_filter = QCheckBox("Competing Forms", self.list_card)
        self.competing_filter.setToolTip("Only show Entries whose parents give them different Forms, with no Form picked yet")
        self.competing_filter.toggled.connect(self._update_lexicon_list)
        filters.addWidget(self.competing_filter)
        # This one lets you work on all the verbs at once, say. It stays together with its label and the Inflection Class.
        grammar_filters = QWidget(filter_row)
        grammar_row = QHBoxLayout(grammar_filters)
        grammar_row.setContentsMargins(0, 0, 0, 0)
        grammar_row.addWidget(label("Part of Speech", "muted", self.list_card))
        self.part_of_speech_filter = QComboBox(self.list_card)
        self.part_of_speech_filter.setMinimumWidth(140)
        self.part_of_speech_filter.currentIndexChanged.connect(self._update_lexicon_list)
        grammar_row.addWidget(self.part_of_speech_filter)
        # Inflection Classes belong to one Part of Speech, so this one only shows once a Part of Speech is picked.
        self.inflection_class_filter = QComboBox(self.list_card)
        self.inflection_class_filter.setMinimumWidth(120)
        self.inflection_class_filter.setToolTip("Only show Entries in this Inflection Class")
        self.inflection_class_filter.currentIndexChanged.connect(self._update_lexicon_list)
        grammar_row.addWidget(self.inflection_class_filter)
        filters.addWidget(grammar_filters)
        self.list_card.content.addWidget(filter_row)
        self.lexicon_list = QListWidget(self.list_card)
        self.lexicon_list.setObjectName("EntryList")
        # Spellings are drawn with their Glyphs. Picked Entries keep the text color, like the stylesheet says.
        self.lexicon_list.setItemDelegate(WrittenTextDelegate(self.lexicon_list, "text"))
        self.lexicon_list.itemDoubleClicked.connect(self.edit_entry)
        self.lexicon_list.currentItemChanged.connect(self._update_buttons)
        self.list_card.content.addWidget(self.lexicon_list, 1)
        buttons = QHBoxLayout()
        self.edit_button = Button("Edit", "pencil", parent=self.list_card)
        self.edit_button.clicked.connect(self.edit_entry)
        buttons.addWidget(self.edit_button)
        self.remove_button = Button("Remove", "trash-2", "danger", parent=self.list_card)
        self.remove_button.clicked.connect(self.remove_entry)
        buttons.addWidget(self.remove_button)
        self.derive_button = Button("Derive…", tooltip="Make a new Entry from this one with a Derivation rule", parent=self.list_card)
        self.derive_button.clicked.connect(self.derive_entry)
        buttons.addWidget(self.derive_button)
        buttons.addStretch()
        self.list_card.content.addLayout(buttons)
        # A derived Entry says where it came from, with a button to jump to its source.
        derivation_row = QHBoxLayout()
        self.derivation_label = label("", "muted", self.list_card)
        self.derivation_label.setWordWrap(True)
        derivation_row.addWidget(self.derivation_label, 1)
        self.source_button = Button("Show Source", tooltip="Pick the Entry this one was derived from", parent=self.list_card)
        self.source_button.clicked.connect(self.show_source)
        derivation_row.addWidget(self.source_button)
        self.remove_exception_button = Button("Remove Exception", tooltip="Go back to what the Changes make the next time you Recalculate", parent=self.list_card)
        self.remove_exception_button.clicked.connect(self.remove_exception)
        derivation_row.addWidget(self.remove_exception_button)
        self.pick_form_button = Button("Pick Form…", tooltip="Pick which parent's Form this Entry keeps", parent=self.list_card)
        self.pick_form_button.clicked.connect(self.pick_form)
        derivation_row.addWidget(self.pick_form_button)
        self.list_card.content.addLayout(derivation_row)
        layout.addWidget(self.list_card, 1)

        # Under that, the picked Entry's Paradigm, worked out from the Grammar's Inflection rules.
        self.paradigm_card = Card(self)
        self.paradigm_title = label("PARADIGM", "section", self.paradigm_card)
        self.paradigm_card.content.addWidget(self.paradigm_title)
        self.paradigm_table = ParadigmTable(self.paradigm_card)
        self.paradigm_table.setMinimumHeight(90)
        self.paradigm_table.setMaximumHeight(240)
        # The notice only shows when there are no Syllable Structures to check the cells with.
        self.paradigm_card.content.addWidget(self.paradigm_table.notice)
        self.paradigm_card.content.addWidget(self.paradigm_table)
        self.paradigm_card.content.addWidget(label("Double-click a cell to give it an Irregular Form.", "muted", self.paradigm_card))
        layout.addWidget(self.paradigm_card)

        # Finally, what to show when the Lexicon is empty.
        self.empty = EmptyState("book-open", "No Entries yet",
                                "Add an Entry with its Form and Glosses to start the Lexicon.", self)
        layout.addWidget(self.empty, 1)

    def refresh(self, project: Project | None, language: Language | None):
        self.project = project
        self.language = language
        name = language.name if language is not None else ""
        self.header.subtitle.setText(f"The words in {name}. Double-click an Entry to edit it.")
        self._update_lexicon_list()

    def _update_lexicon_list(self):
        if self.project is None or self.language is None:
            return
        # First, refill the Tag filter, since Tags can change from the editor or the Tag manager.
        self.tag_filter.refresh(self.project.tags)
        tag = self.tag_filter.picked_tag(self.project.tags)
        # The Parts of Speech can change on the Grammar page or with the Language, so refill that filter too.
        grammar = self.language.grammar
        part_of_speech = self._refresh_part_of_speech_filter()
        inflection_class = self._refresh_inflection_class_filter(part_of_speech)
        # Now search inside that Tag and Part of Speech, and let the Lexicon decide the order.
        entries = self.language.lexicon.search(self.search_box.text(), self.search_field_picker.currentData(), tag=tag, sort=self.sort_picker.currentData(),
                                               part_of_speech=part_of_speech, inflection_class=inflection_class)
        # Next, keep only the unfinished Entries, if that's ticked.
        if self.unfinished_filter.isChecked():
            entries = [entry for entry in entries if entry.is_unfinished]
        # Then check every Form against the current rules, and keep only the ones that break them if that's ticked.
        breaking = {entry.id: violations for entry, violations in self.project.entries_breaking_phonotactics(self.language)}
        if self.breaking_filter.isChecked():
            entries = [entry for entry in entries if entry.id in breaking]
        # And the Entries with Exceptions, which only a daughter can have.
        descents = self.project.descents
        is_daughter = bool(descents.links_into(self.language))
        self.exceptions_filter.setVisible(is_daughter)
        excepted = {exception.entry_id: exception for exception in descents.exceptions_into(self.language)}
        if self.exceptions_filter.isChecked() and is_daughter:
            entries = [entry for entry in entries if entry.id in excepted]
        # And the ones whose parents give them different Forms, which only a daughter with two parents can have.
        has_two_parents = len(descents.links_into(self.language)) > 1
        self.competing_filter.setVisible(has_two_parents)
        unpicked = {entry.id for entry in descents.unpicked_entries(self.language)}
        if self.competing_filter.isChecked() and has_two_parents:
            entries = [entry for entry in entries if entry.id in unpicked]
        # Then show each Entry as its Form, Part of Speech, Glosses, and Tags, and keep its ID on the item to find it again.
        # With Polysemy, number each Definition so you can tell them apart.
        # Keep the picked Entry picked, so its Paradigm stays up when the Grammar changes.
        picked = self._picked_entry()
        orthographies = self.language.orthographies.by_primary()
        writer = ScriptWriter(self.project.glyphs)
        self.lexicon_list.blockSignals(True)
        self.lexicon_list.clear()
        for entry in entries:
            # A Definition linked to a concept names it after its Glosses, so you can see the link is there.
            linked = [self._linked(d) for d in entry.definitions]
            meanings = ["; ".join(d.glosses) + (f"  ⇢ {link.name}" if link is not None else "") for d, link in zip(entry.definitions, linked)]
            if len(meanings) > 1:
                meanings = [f"{number}. {meaning}" for number, meaning in enumerate(meanings, start=1)]
            form = "(no Form yet)" if entry.is_unfinished else f"/{entry.form}/"
            # Next to the Form, its spelling in each Orthography, primary first, with ? for a Phoneme no rule spells.
            # Each spelling is drawn in its Script, with its Glyphs.
            spellings = [] if entry.is_unfinished else [(orthography, orthography.spell(entry)) for orthography in orthographies]
            parts: list[str | WrittenText] = [form]
            for number, (orthography, spelling) in enumerate(spellings):
                parts += ["  ⟨" if number == 0 else " ⟨", writer.write(spelling.text(), orthography.script), "⟩"]
            entry_part_of_speech = grammar.part_of_speech_of(entry)
            part = f"  ({entry_part_of_speech.name})" if entry_part_of_speech is not None else ""
            text = f"{part}  {'  '.join(meanings)}"
            # Roots and Affixes say what they are, and a word built from Morphemes shows its breakdown.
            if entry.is_affix:
                text += f"  ({entry.affix_type}: {morpheme_notation(entry)})"
            elif entry.is_root:
                text += "  (Root)"
            elif entry.morpheme_ids:
                text += f"  = {' + '.join(morpheme_notation(m) for m in self.language.lexicon.morphemes_of(entry))}"
            # A derived Entry points back at its source.
            source = grammar.derived_from(entry)
            if source is not None:
                text += f"  ← /{source.form}/"
            tag_names = [tag.name for tag_id in entry.tag_ids if (tag := self.project.tags.get(tag_id)) is not None]
            if tag_names:
                text += f"  [{', '.join(tag_names)}]"
            # A hand-edited inherited Entry is marked, since Recalculation keeps it as it is.
            # One at an Intermediate Stage says which, since the Changes after it still run on it.
            if entry.id in excepted:
                stage = descents.exception_stage(excepted[entry.id])
                text += "  ✎ Exception" + (f" at {stage.name}" if stage is not None else "")
            # A Morpheme a Change made, like a part a Reanalysis split off, says so, since Recalculation remakes it from that Change.
            made = made_by_text(descents, entry)
            if made is not None:
                text += f"  ⟲ {made}"
            # One whose parents disagree is marked until you pick its Form.
            if entry.id in unpicked:
                text += "  ⚠ Competing Forms"
            # An Entry that breaks the rules gets them as a tooltip, and listed under it when we're filtering for them.
            violations = [violation.message for violation in breaking.get(entry.id, [])]
            if violations and self.breaking_filter.isChecked():
                text += "".join(f"\n    ⚠ {message}" for message in violations)
            item = QListWidgetItem()
            set_written(item, parts + [text])
            item.setData(Qt.ItemDataRole.UserRole, entry.id)
            # The tooltip names each Orthography, and any Phonemes it can't spell.
            tips = [f"{orthography.name}: ⟨{spelling.text()}⟩" + (f", no rule for {', '.join(spelling.missing)}" if spelling.missing else "")
                    for orthography, spelling in spellings]
            # It also says what each linked Definition links to, or why it only has the ID.
            tips += [_reference_tip(number, link, len(linked)) for number, link in enumerate(linked, start=1) if link is not None]
            if tips or violations:
                item.setToolTip("\n".join(tips + violations))
            self.lexicon_list.addItem(item)
            if entry is picked:
                self.lexicon_list.setCurrentItem(item)
        self.lexicon_list.blockSignals(False)
        # Finally, swap in the empty state if the Lexicon has nothing in it at all.
        has_entries = len(self.language.lexicon) > 0
        self.list_card.setVisible(has_entries)
        self.empty.setVisible(not has_entries)
        self._update_buttons()

    def _linked(self, definition: Definition) -> LinkedSense | None:
        # Only Concepticon is looked up here, since it's small. A wordnet takes a while to open, so those show their ID.
        reference = definition.concept_reference
        if reference is None:
            return None
        return look_up_reference(reference, self.concepts if reference.source is ConceptSource.CONCEPTICON else None)

    def _update_paradigm(self):
        # Rules can change on the Grammar page, so the Paradigm is worked out fresh each time.
        entry = self._picked_entry()
        self.paradigm_card.setVisible(entry is not None)
        if entry is None or self.language is None:
            self.paradigm_table.show_paradigm(None)
            return
        self.paradigm_title.setText(f"PARADIGM OF /{entry.form}/")
        self.paradigm_table.symbols = self.language.inventory.symbols
        self.paradigm_table.paradigm_of = self.language.paradigm
        orthographies = self.language.orthographies.by_primary()
        self.paradigm_table.orthography = orthographies[0] if orthographies else None
        self.paradigm_table.glyphs = self.project.glyphs if self.project is not None else None
        self.paradigm_table.phonotactics = self.language.phonotactics
        self.paradigm_table.show_paradigm(self.language.paradigm(entry), self.language.grammar)

    def _refresh_part_of_speech_filter(self) -> PartOfSpeech | None:
        # Refill the filter, keeping the picked one if it's still there, and return it.
        assert self.language is not None
        grammar = self.language.grammar
        picked_id = self.part_of_speech_filter.currentData()
        self.part_of_speech_filter.blockSignals(True)
        self.part_of_speech_filter.clear()
        self.part_of_speech_filter.addItem("Any", None)
        for part_of_speech in grammar.parts_of_speech:
            self.part_of_speech_filter.addItem(part_of_speech.name, part_of_speech.id)
        self.part_of_speech_filter.setCurrentIndex(max(self.part_of_speech_filter.findData(picked_id), 0) if picked_id is not None else 0)
        self.part_of_speech_filter.blockSignals(False)
        picked_id = self.part_of_speech_filter.currentData()
        return grammar.get_part_of_speech(picked_id) if picked_id is not None else None

    def _refresh_inflection_class_filter(self, part_of_speech: PartOfSpeech | None) -> InflectionClass | None:
        # Refill it with the Part of Speech's Classes, keeping the pick, and return it. It's hidden with no Part of Speech.
        assert self.language is not None
        grammar = self.language.grammar
        picked_id = self.inflection_class_filter.currentData()
        self.inflection_class_filter.blockSignals(True)
        self.inflection_class_filter.clear()
        self.inflection_class_filter.addItem("Any Class", None)
        for inflection_class in grammar.inflection_classes_for(part_of_speech) if part_of_speech is not None else []:
            self.inflection_class_filter.addItem(inflection_class.name, inflection_class.id)
        self.inflection_class_filter.setCurrentIndex(max(self.inflection_class_filter.findData(picked_id), 0) if picked_id is not None else 0)
        self.inflection_class_filter.blockSignals(False)
        self.inflection_class_filter.setVisible(part_of_speech is not None)
        picked_id = self.inflection_class_filter.currentData()
        return grammar.get_inflection_class(picked_id) if picked_id is not None else None

    def _update_buttons(self):
        picked = self.lexicon_list.currentItem() is not None
        self.edit_button.setEnabled(picked)
        self.remove_button.setEnabled(picked)
        self.derive_button.setEnabled(picked)
        self._update_derivation()
        self._update_paradigm()

    def _update_derivation(self):
        # Say where the picked Entry came from, and which Entries came from it.
        entry = self._picked_entry()
        text = ""
        if entry is not None and self.language is not None:
            # First its Etymons, like the parent Entry it was inherited from.
            lines = [etymon_text(etymon, self.project.descents if self.project is not None else None) for etymon in entry.etymons]
            exception = self._picked_exception()
            if exception is not None and self.project is not None:
                lines.append("Exception: " + exception_text(exception, self.project.descents))
            competing = competing_text(self.project.descents, entry) if self.project is not None else ""
            if competing:
                lines.append(competing)
            derived_from = derivation_text(self.language, entry)
            if derived_from:
                lines.append(derived_from)
            derivatives = self.language.grammar.derivatives_of(entry)
            if derivatives:
                lines.append(f"Derived into {', '.join(f'/{d.form}/' for d in derivatives)}")
            text = "\n".join(lines)
        self.derivation_label.setText(text)
        self.derivation_label.setVisible(bool(text))
        has_source = entry is not None and self.language is not None and self.language.grammar.derived_from(entry) is not None
        self.source_button.setVisible(has_source)
        self.remove_exception_button.setVisible(self._picked_exception() is not None)
        self.pick_form_button.setVisible(entry is not None and self.project is not None and self.project.descents.has_competing_forms(entry))

    def _pick(self, entry: Entry):
        # Pick an Entry in the list, clearing the filters if they hide it.
        for _ in range(2):
            for row in range(self.lexicon_list.count()):
                item = self.lexicon_list.item(row)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == entry.id:
                    self.lexicon_list.setCurrentItem(item)
                    return
            self.search_box.clear()
            self.tag_filter.setCurrentIndex(0)
            self.part_of_speech_filter.setCurrentIndex(0)
            self.unfinished_filter.setChecked(False)
            self.breaking_filter.setChecked(False)
            self.exceptions_filter.setChecked(False)
            self.competing_filter.setChecked(False)

    def derive_entry(self):
        entry = self._picked_entry()
        if entry is None or self.language is None:
            return
        dialog = DeriveDialog(self.language, entry, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.derived is None:
            return
        self._update_lexicon_list()
        self._pick(dialog.derived)
        self.logger.info(f"Derived Entry: {dialog.derived}")

    def borrow_entry(self):
        if self.project is None or self.language is None:
            return
        dialog = BorrowDialog(self.project, self.language, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.borrowed is None:
            return
        self._update_lexicon_list()
        self._pick(dialog.borrowed)
        self.logger.info(f"Borrowed Entry: {dialog.borrowed}")

    def calque_entry(self):
        if self.project is None or self.language is None:
            return
        dialog = CalqueDialog(self.project, self.language, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.calque is None:
            return
        self._update_lexicon_list()
        self._pick(dialog.calque)
        self.logger.info(f"Made Calque: {dialog.calque}")

    def show_source(self):
        entry = self._picked_entry()
        if entry is None or self.language is None:
            return
        source = self.language.grammar.derived_from(entry)
        if source is not None:
            self._pick(source)

    def _picked_exception(self) -> EntryException | None:
        entry = self._picked_entry()
        return self.project.descents.exception_of(entry) if entry is not None and self.project is not None else None

    def remove_exception(self):
        """Remove the picked Entry's Exception, so it goes back to what the Changes make the next time its Language is Recalculated."""
        entry = self._picked_entry()
        exception = self._picked_exception()
        if entry is None or exception is None or self.project is None or self.language is None:
            return
        question = (f"Remove the Exception on /{entry.form}/ ({'; '.join(entry.glosses)})?\n\n"
                    f"The hand edits it keeps are undone the next time you Recalculate {self.language.name}.")
        if QMessageBox.question(self, "Remove Exception", question) != QMessageBox.StandardButton.Yes:
            return
        self.project.descents.remove_exception(exception)
        self._update_lexicon_list()
        self.logger.info(f"Removed the Exception on Entry: {entry}")

    def pick_form(self):
        """Pick which of its parents' Forms the picked Entry keeps, and keep the pick as an Exception so Recalculation keeps it."""
        entry = self._picked_entry()
        if entry is None or self.project is None or not self.project.descents.has_competing_forms(entry):
            return
        dialog = PickFormDialog(self.project.descents, entry, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.form is None:
            return
        self.project.descents.pick_form(entry, dialog.form)
        # With the Competing Forms filter on, the Entry drops off the list, so you can go on to the next one.
        self._update_lexicon_list()
        self.logger.info(f"Picked the Form /{dialog.form}/ for Entry: {entry}")

    def _picked_entry(self) -> Entry | None:
        item = self.lexicon_list.currentItem()
        if item is None or self.language is None:
            return None
        return self.language.lexicon.get(item.data(Qt.ItemDataRole.UserRole))

    def add_entry(self):
        if self.project is None or self.language is None:
            return
        editor = EntryEditor(self.language, parent=self, gloss_language=self.project.gloss_language, concepts=self.concepts, descents=self.project.descents)
        accepted = editor.exec() == QDialog.DialogCode.Accepted
        # Refresh either way, since the Homophone warning can open and change another Entry.
        self._update_lexicon_list()
        self._check_inventory(editor)
        if accepted:
            self.logger.info(f"Added Entry: {editor.entry}")

    def edit_entry(self):
        entry = self._picked_entry()
        if entry is None or self.project is None or self.language is None:
            return
        editor = EntryEditor(self.language, entry, parent=self, gloss_language=self.project.gloss_language, concepts=self.concepts, descents=self.project.descents)
        editor.exec()
        self._update_lexicon_list()
        self._check_inventory(editor)

    def _check_inventory(self, editor: EntryEditor):
        # Phonemes added from the Form warnings stay even if the editor was cancelled.
        if editor.added_phonemes:
            self.logger.info(f"Added Phonemes from the Lexicon: {', '.join(editor.added_phonemes)}")
            self.inventory_changed.emit()

    def remove_entry(self):
        entry = self._picked_entry()
        if entry is None or self.language is None:
            return
        question = f"Remove /{entry.form}/ ({'; '.join(entry.glosses)})?"
        # Warn when words are built from it, since removing it takes it out of their Morphemes too.
        words = self.language.lexicon.built_from(entry)
        if words:
            names = "\n".join(f"/{w.form}/  {'; '.join(w.glosses)}" for w in words)
            question += f"\n\nThese words are built from it, and it'll be taken out of their Morphemes:\n{names}"
        # Inflection rules that attach it go with it too.
        rules = self.language.grammar.rules_attaching(entry)
        if rules:
            question += f"\n\n{len(rules)} Inflection rule{' attaches' if len(rules) == 1 else 's attach'} it, and will be removed."
        # So do the Derivation rules that attach it, and the Entries derived from it stay but lose their link.
        derivation_rules = self.language.grammar.derivation_rules_attaching(entry)
        if derivation_rules:
            question += f"\n\n{len(derivation_rules)} Derivation rule{' attaches' if len(derivation_rules) == 1 else 's attach'} it, and will be removed."
        derivatives = self.language.grammar.derivatives_of(entry)
        if derivatives:
            question += f"\n\nThese Entries were derived from it. They'll stay, but won't link back to it:\n" + \
                "\n".join(f"/{d.form}/  {'; '.join(d.glosses)}" for d in derivatives)
        # Words in Texts that use it stay in place as unknown words, so you can coin them again.
        uses = self.language.texts.using(entry)
        if uses:
            texts = list(dict.fromkeys(text.name for text, _ in uses))
            question += (f"\n\n{len(uses)} Sentence{' uses' if len(uses) == 1 else 's use'} it, in {', '.join(texts)}. "
                         "Its words there will be marked as not in the Lexicon.")
        answer = QMessageBox.question(self, "Remove Entry", question)
        if answer == QMessageBox.StandardButton.Yes:
            self.language.lexicon.remove(entry, unlink=True)
            self._update_lexicon_list()
            self.logger.info(f"Removed Entry: {entry}")

    def seed_from_concept_list(self) -> list[Entry]:
        """Pick a concept list and add an unfinished Entry for each concept that isn't linked yet. Returns the new Entries."""
        if self.project is None or self.language is None:
            return []
        try:
            lists = concept_lists()
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Couldn't Read Concept Lists", str(e))
            return []
        if not lists:
            QMessageBox.information(self, "No Concept Lists", "There aren't any concept lists to seed from.")
            return []
        # First, pick a list. The names show how many concepts are in each one.
        names = [
            f"{concept_list.name}: {concept_list.description}, {len(concept_list)} concepts"
            if concept_list.description
            else f"{concept_list.name}, {len(concept_list)} concepts"
            for concept_list in lists
        ]
        name, ok = QInputDialog.getItem(self, "Seed from Concept List",
                                        f"Add an Entry for each concept to {self.language.name}.\n"
                                        "Concepts that are already linked get skipped.", names, 0, False)
        if not ok:
            return []
        concept_list = lists[names.index(name)]
        # Then seed it, and show just the new unfinished Entries so you can start filling in Forms.
        added = self.language.lexicon.seed_from_concept_list(concept_list)
        # A list can name a concept twice, which seeds one Entry, so only the other concepts were already linked.
        concepts = len({concept.id for concept in concept_list})
        skipped = concepts - len(added)
        if added:
            self.unfinished_filter.setChecked(True)
        self._update_lexicon_list()
        if not added:
            message = f"Every concept in {concept_list.name} is already linked, so there was nothing to add."
        else:
            message = f"Added {len(added)} Entr{'y' if len(added) == 1 else 'ies'} from {concept_list.name}."
            if skipped:
                message += f" Skipped {skipped} that {'was' if skipped == 1 else 'were'} already linked."
            twice = len(concept_list) - concepts
            if twice:
                message += f" {twice} concept{' is' if twice == 1 else 's are'} in the list twice, so both words went on one Entry."
        message += f"\n\nConcepts from Concepticon ({concept_list.license}): {concept_list.attribution}"
        QMessageBox.information(self, "Seeded Lexicon", message)
        self.logger.info(f"Seeded {len(added)} Entries in \"{self.language.name}\" from {concept_list.id}")
        return added

    def manage_tags(self):
        if self.project is None:
            return
        TagManager(self.project, parent=self).exec()
        self._update_lexicon_list()

def _reference_tip(number: int, link: LinkedSense, definitions: int) -> str:
    # One line per linked Definition, numbered when there's Polysemy, like "Concept Reference: WATER (concepticon:948)".
    name = "Concept Reference" if definitions == 1 else f"Definition {number}'s Concept Reference"
    tip = f"{name}: {link.name} ({link.reference})" if link.sense is not None else f"{name}: {link.reference}"
    return f"{tip}. {link.note}" if link.note else tip

__all__ = ["LexiconPage"]
