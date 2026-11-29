# entry_editor.py

from dataclasses import dataclass, field
from types import EllipsisType

from PyQt6.QtCore import QSize, pyqtSignal
from PyQt6.QtWidgets import (QBoxLayout, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QSpacerItem, QVBoxLayout, QWidget)

from concepticon import ConcepticonSenses, concepticon_lookup
from descent import Descents
from descent_exception import EntryContent, EntryException
from reanalysis import made_by_text
from etymon_dialog import AddEtymonDialog, borrowing_text
from intermediate_stage import IntermediateStage
from ipa_input import IpaLineEdit
from lexicon import AffixType, ConceptReference, ConceptSource, Definition, Entry, Etymon, EtymonKind, Form, FormCheck, InfixEdge, MorphemeRole, check_form
from phoneme_classes import PhonemeClass
from sense_picker import SensePicker
from senses import LinkedSense, Sense, SenseLookup, look_up_reference, lookup_for
from tag_widgets import TagPicker
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import DEFAULT_GLOSS_LANGUAGE, Language

@dataclass
class _DefinitionDraft:
    # A Definition as it's being edited, so nothing changes in the Lexicon until you press OK.
    definition: Definition | None = None
    glosses: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)
    description: str = ""
    concept_reference: ConceptReference | None = None
    # The linked sense's details, if it was picked in this editor. Saved references only keep their ID.
    sense: Sense | None = None

    def label(self, number: int) -> str:
        glosses = "; ".join(g.strip() for g in self.glosses if g.strip())
        return f"{number}. {glosses or '(no Glosses yet)'}"

    def reference_text(self, lookup: SenseLookup | None=None) -> str:
        """What the Concept Reference links to, looked up in `lookup` unless it was picked in this editor."""
        if self.concept_reference is None:
            return "None linked"
        if self.sense is not None and self.sense.reference == self.concept_reference:
            return LinkedSense(self.concept_reference, self.sense).text()
        linked = look_up_reference(self.concept_reference, lookup)
        # Concepticon retires some concepts, and a link to one won't match the concept lists anymore.
        if isinstance(lookup, ConcepticonSenses) and linked.sense is not None:
            replacement = lookup.replacement(self.concept_reference.id)
            if replacement is not None:
                return f"{linked.text()}\n{lookup.name} has replaced it with {replacement.lemmas[0]}. Link the concept again to use that one."
        return linked.text()

class FormWarnings(QWidget):
    """The Form check's warnings, shown under the Form field, with a button to add each unknown Phoneme to the Inventory."""

    phoneme_added = pyqtSignal(str)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, language: Language, parent: QWidget | None=None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.language = language
        self.check = FormCheck()
        self.add_buttons: dict[str, QPushButton] = {}
        self._text = ""
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self.hide()

    def update_form(self, text: str):
        """Check the Form text again and redraw the warnings."""
        self._text = text
        self.check = check_form(text, self.language.inventory.symbols)
        # First, clear out the old warnings.
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
                widget.deleteLater()
        self.add_buttons = {}
        # Then give each unknown Phoneme a row with its own button.
        for symbol in self.check.unknown:
            row = QWidget(self)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.addWidget(label(f"/{symbol}/ isn't in the Phoneme Inventory.", "error", row), 1)
            button = QPushButton("Add to Inventory", row)
            button.clicked.connect(lambda _checked=False, s=symbol: self.add_phoneme(s))
            row_layout.addWidget(button)
            self.add_buttons[symbol] = button
            self._layout.addWidget(row)
        # Invalid IPA can't go in the Inventory, so it just gets a note.
        for text in self.check.invalid:
            self._layout.addWidget(label(f"{text} isn't an IPA consonant or vowel.", "error", self))
        self.setVisible(not self.check.ok)

    def add_phoneme(self, symbol: str):
        # Add it the same way the Phonology page does, so it's validated and gets an ID like any other Phoneme.
        self.language.inventory.add(symbol)
        self.phoneme_added.emit(symbol)
        self.update_form(self._text)

def morpheme_notation(entry: Entry) -> str:
    """An Entry's Form written the way a Morpheme breakdown shows it, with hyphens where an Affix attaches, like -s or un-."""
    form = str(entry.form) or "?"
    match entry.affix_type:
        case AffixType.PREFIX:
            return f"{form}-"
        case AffixType.SUFFIX:
            return f"-{form}"
        case AffixType.INFIX:
            return f"<{form}>"
        case AffixType.CIRCUMFIX:
            return circumfix_notation(entry.form, entry.circumfix_split)
    return form

def circumfix_notation(form: Form, split: int | None) -> str:
    """A circumfix's two parts with a gap for what goes between them, like ge-…-t. An unsplit one says so, like get (not split)."""
    if split is None:
        return f"{form or '?'} (not split)"
    sounds = form.phonemes
    return f"{''.join(sounds[:split])}-…-{''.join(sounds[split:])}"

def breakdown_text(morphemes: list[Entry]) -> str:
    """A word's Morphemes as two lines: their Forms, then their first Glosses, like "un- + sun + -s" over "not-sun-PL".

    An infix's Gloss goes in angle brackets with no hyphen, the Leipzig way, like "sulat + <um>" over "write<AV>".
    A circumfix wraps the Morphemes listed before it, so its Gloss goes on both sides of theirs, like "spiel + ge-…-t" over "PTCP-play-PTCP".
    """
    if not morphemes:
        return ""
    forms = " + ".join(morpheme_notation(m) for m in morphemes)
    glosses = ""
    # The hyphens only go between the Morphemes that aren't infixes.
    joined = False
    for morpheme in morphemes:
        gloss = morpheme.glosses[0] if morpheme.glosses else "?"
        if morpheme.affix_type is AffixType.INFIX:
            glosses += f"<{gloss}>"
        elif morpheme.affix_type is AffixType.CIRCUMFIX:
            glosses = f"{gloss}-{glosses}-{gloss}" if joined else gloss
            joined = True
        else:
            glosses += f"-{gloss}" if joined else gloss
            joined = True
    return f"{forms}\n{glosses}"

# Goes after a Loanword that follows its source.
FOLLOWS_SOURCE_TEXT = " (follows its source)"

def etymon_text(etymon: Etymon, descents: Descents | None, following: bool=True) -> str:
    """One Etymon as a line of text, like "Inherited from Proto-X: /kata/ 'dog'".

    A Loanword that follows its source says so at the end, unless `following` is off, and one whose link is gone says "(detached)".
    """
    if following and etymon.follows_source:
        return etymon_text(etymon, descents, False) + FOLLOWS_SOURCE_TEXT
    how = "Inherited from" if etymon.kind is EtymonKind.INHERITED else f"Borrowed as a {etymon.kind} from"
    if descents is None:
        return f"{how} Entry {etymon.earlier_entry_id}"
    # A detached one says so, since Recalculation doesn't follow it any more.
    detached = " (detached)" if etymon.is_detached else ""
    found = descents.earlier_entry(etymon)
    if found is None:
        # The earlier Entry was removed. For an inherited Etymon down a link, the next Recalculation will catch up.
        return f"{how} an Entry that's been removed{detached}"
    return borrowing_text(etymon.kind, *found) + detached

@dataclass
class _EtymonDraft:
    # An Etymon as it's being edited: one the Entry already has, or one added in this editor that's saved on OK.
    text: str
    etymon: Etymon | None = None
    kind: EtymonKind | None = None
    earlier: Entry | None = None
    # Whether it follows its source, as it's been ticked here, and as it was when the editor opened.
    follows: bool = False
    followed: bool = False

    @property
    def earlier_id(self) -> int | None:
        if self.etymon is not None:
            return self.etymon.earlier_entry_id
        return self.earlier.id if self.earlier is not None else None

class EtymonFields(QWidget):
    """The Entry editor's list of Etymons, with their kinds, and buttons to add and remove Borrowings.

    An Entry can have several, like a compound with one for each word it came from.
    Inherited Etymons come from Recalculation, so they can't be removed here.
    A Loanword can be ticked to follow its source, so Recalculating updates the Entry from it. Only one Etymon can be ticked.
    Like the rest of the editor, nothing changes until EntryEditor.accept calls `apply`.
    Without the Project's Descent links, the Etymons are only shown.
    """

    def __init__(self, language: Language, entry: Entry | None, descents: Descents | None, parent: QWidget | None=None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.language = language
        self.descents = descents
        self.entry = entry
        self._drafts = [_EtymonDraft(etymon_text(e, descents, False), e, follows=e.follows_source, followed=e.follows_source)
                        for e in entry.etymons] if entry is not None else []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.etymon_list = QListWidget(self)
        self.etymon_list.setMaximumHeight(90)
        self.etymon_list.currentRowChanged.connect(self._update_buttons)
        layout.addWidget(self.etymon_list)
        self.empty_label = label("None, so it's a Coinage.", "muted", self)
        layout.addWidget(self.empty_label)
        buttons = QHBoxLayout()
        self.add_button = QPushButton("Add Etymon…", self)
        self.add_button.setToolTip("Say this Entry also came from a word in another Language, like each half of a compound")
        self.add_button.clicked.connect(self.add_etymon)
        buttons.addWidget(self.add_button)
        self.remove_button = QPushButton("Remove", self)
        self.remove_button.clicked.connect(self.remove_etymon)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.follow_box = QCheckBox("Follow source", self)
        self.follow_box.toggled.connect(self._follow_toggled)
        layout.addWidget(self.follow_box)
        self.add_button.setVisible(descents is not None)
        self.remove_button.setVisible(descents is not None)
        self.follow_box.setVisible(descents is not None)
        self._refresh_list(0)

    def texts(self) -> list[str]:
        """Each Etymon as it's listed, in order."""
        return [self._text(draft) for draft in self._drafts]

    def _text(self, draft: _EtymonDraft) -> str:
        return draft.text + (FOLLOWS_SOURCE_TEXT if draft.follows else "")

    def add_etymon(self):
        if self.descents is None:
            return
        # An Entry can only come from the same word once.
        exclude = {draft.earlier_id for draft in self._drafts if draft.earlier_id is not None}
        dialog = AddEtymonDialog(self.descents.lenders(self.language), exclude, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._add(dialog.kind, dialog.earlier, dialog.language)

    def _add(self, kind: EtymonKind | None, earlier: Entry | None, language: Language | None):
        if kind is None or earlier is None or language is None:
            return
        self._drafts.append(_EtymonDraft(borrowing_text(kind, language, earlier), kind=kind, earlier=earlier))
        self._refresh_list(len(self._drafts) - 1)

    def remove_etymon(self):
        row = self.etymon_list.currentRow()
        if 0 <= row < len(self._drafts) and self._can_remove(self._drafts[row]):
            del self._drafts[row]
            self._refresh_list(min(row, len(self._drafts) - 1))

    def apply(self, entry: Entry):
        """Make the Entry's Etymons match the list: remove the ones taken off, then add the new ones after the rest."""
        if self.descents is None:
            return
        # By ID, since turning "follow source" off for a hand edit (see Descents.keep_borrowing_edits) swaps in a new Etymon.
        kept = {draft.etymon.id for draft in self._drafts if draft.etymon is not None}
        for etymon in entry.etymons:
            if etymon.id not in kept:
                self.descents.remove_etymon(entry, etymon)
        for draft in self._drafts:
            if draft.etymon is None and draft.kind is not None and draft.earlier is not None:
                draft.etymon = self.descents.add_etymon(entry, draft.earlier, draft.kind)
        # Then only what was ticked or unticked here, so a hand edit that stopped following isn't undone. Offs first, since an on turns off the rest.
        for follows in (False, True):
            for draft in self._drafts:
                if draft.etymon is not None and draft.follows == follows and draft.follows != draft.followed:
                    current = next((e for e in entry.etymons if e.id == draft.etymon.id), None)
                    if current is not None and current.follows_source != follows:
                        draft.etymon = self.descents.set_follows_source(entry, current, follows)

    def _can_remove(self, draft: _EtymonDraft) -> bool:
        # A detached inherited Etymon can go too, since no link would bring it back.
        return draft.etymon is None or draft.etymon.kind is not EtymonKind.INHERITED or draft.etymon.is_detached

    def _follow_problem(self, draft: _EtymonDraft) -> str | None:
        # Why the Etymon can't follow its source, or None if it can. One added here isn't in the Project yet, so it's checked by hand.
        if self.descents is not None and draft.etymon is not None and self.entry is not None:
            return self.descents.follow_problem(self.entry, draft.etymon)
        if draft.kind is not EtymonKind.LOANWORD:
            return "Only a Loanword can follow its source"
        if self.entry is not None and self.entry.is_inherited:
            return "An inherited Entry comes from its parent, so it can't follow a Borrowing's source too"
        return None

    def _follow_toggled(self, follows: bool):
        row = self.etymon_list.currentRow()
        if not 0 <= row < len(self._drafts) or self._drafts[row].follows == follows:
            return
        # An Entry follows one source at most.
        for i, draft in enumerate(self._drafts):
            draft.follows = follows if i == row else draft.follows and not follows
        self._refresh_list(row)

    def _update_buttons(self, row: int):
        draft = self._drafts[row] if 0 <= row < len(self._drafts) else None
        self.remove_button.setEnabled(draft is not None and self._can_remove(draft))
        self.remove_button.setToolTip("Inherited Etymons come from Recalculating, so they stay" if draft is not None and not self._can_remove(draft) else "")
        # Turning it off is always fine, so a ticked one can be unticked even when it couldn't be ticked again.
        problem = self._follow_problem(draft) if draft is not None else "Pick a Loanword to follow its source"
        self.follow_box.blockSignals(True)
        self.follow_box.setChecked(draft is not None and draft.follows)
        self.follow_box.blockSignals(False)
        self.follow_box.setEnabled(draft is not None and (draft.follows or problem is None))
        self.follow_box.setToolTip(problem + "." if problem is not None and not (draft is not None and draft.follows) else
                                   "Recalculating this Language updates the Entry from this source, adapting its Form again. "
                                   "Editing the Form or Definitions by hand stops that")

    def _refresh_list(self, row: int):
        self.etymon_list.clear()
        for draft in self._drafts:
            self.etymon_list.addItem(self._text(draft))
        self.etymon_list.setVisible(bool(self._drafts))
        self.empty_label.setVisible(not self._drafts)
        self.etymon_list.setCurrentRow(row)
        self._update_buttons(self.etymon_list.currentRow())

def exception_text(exception: EntryException, descents: Descents) -> str:
    """What an Exception keeps, and where, like "keeps the Form /gada/ (the Changes make /kada/) and the Definitions".

    One at an Intermediate Stage says so, like "keeps the Form /gita/ at Middle Test (the Changes make /keta/ there)".
    """
    stage = descents.exception_stage(exception)
    kept = []
    if exception.form is not None:
        computed = descents.computed(descents.entry_of(exception), stage)
        where = "" if stage is None else f" at {stage.name}"
        there = "" if stage is None else " there"
        made = f" (the Changes make /{computed.form}/{there})" if computed is not None and computed.form != exception.form else ""
        kept.append(f"the Form /{exception.form}/{where}{made}")
    if exception.definitions is not None:
        kept.append("the Definitions" + (f" at {stage.name}" if stage is not None and exception.form is None else ""))
    return f"keeps {' and '.join(kept)}"

def morpheme_item_text(entry: Entry) -> str:
    kind = str(entry.affix_type) if entry.affix_type is not None else str(entry.morpheme_role)
    return f"{morpheme_notation(entry)}  {'; '.join(entry.glosses)}  ({kind})"

class MorphemePicker(QDialog):
    """Lists a Lexicon's Roots and Affixes so you can pick one to build a word from."""

    def __init__(self, choices: list[Entry], parent: QWidget | None=None):
        super().__init__(parent)
        self.choices = choices
        self.picked: Entry | None = None
        self.setWindowTitle("Add Morpheme")

        layout = QVBoxLayout(self)
        self.filter_input = QLineEdit(self)
        self.filter_input.setPlaceholderText("Filter by Form or Gloss")
        self.filter_input.textChanged.connect(self._update_list)
        layout.addWidget(self.filter_input)
        self.choice_list = QListWidget(self)
        self.choice_list.itemDoubleClicked.connect(self.accept)
        layout.addWidget(self.choice_list)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._update_list()

    def _update_list(self):
        text = self.filter_input.text().strip().casefold()
        self.choice_list.clear()
        self._shown = [e for e in self.choices if not text or text in morpheme_item_text(e).casefold()]
        for entry in self._shown:
            self.choice_list.addItem(morpheme_item_text(entry))
        self.choice_list.setCurrentRow(0)

    def accept(self):
        row = self.choice_list.currentRow()
        if not 0 <= row < len(self._shown):
            return
        self.picked = self._shown[row]
        super().accept()

class MorphemeFields(QWidget):
    """The Entry editor's Morpheme role, the Affix Type, where an infix goes or a circumfix splits, and for a word the Morphemes it's built from.

    Like the rest of the editor, nothing here changes the Lexicon. EntryEditor.accept writes it all at once.
    """

    def __init__(self, language: Language, entry: Entry | None=None, parent: QWidget | None=None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.language = language
        self.entry = entry
        self._morphemes = language.lexicon.morphemes_of(entry) if entry is not None else []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        role_row = QHBoxLayout()
        self.role_picker = QComboBox(self)
        for role in MorphemeRole:
            self.role_picker.addItem(str(role), role)
        role_row.addWidget(self.role_picker)
        self.affix_type_picker = QComboBox(self)
        self.affix_type_picker.setToolTip("How the Affix attaches to a Root")
        for affix_type in AffixType:
            self.affix_type_picker.addItem(str(affix_type), affix_type)
        role_row.addWidget(self.affix_type_picker)
        role_row.addStretch()
        layout.addLayout(role_row)

        # An infix also says where it goes into the Root, like after the first Consonant, so this part only shows for one.
        self.infix_row = QWidget(self)
        infix_layout = QHBoxLayout(self.infix_row)
        infix_layout.setContentsMargins(0, 0, 0, 0)
        infix_layout.addWidget(label("Goes", "muted", self.infix_row))
        self.infix_edge_picker = QComboBox(self.infix_row)
        self.infix_edge_picker.setToolTip("Which side of which matching sound in the Root the infix goes on")
        for edge in InfixEdge:
            self.infix_edge_picker.addItem(str(edge), edge)
        infix_layout.addWidget(self.infix_edge_picker)
        self.infix_class_picker = QComboBox(self.infix_row)
        self.infix_class_picker.setToolTip("The Phoneme Class of the sound the infix goes next to")
        for phoneme_class in language.classes:
            self.infix_class_picker.addItem(phoneme_class.name, phoneme_class.id)
        infix_layout.addWidget(self.infix_class_picker)
        infix_layout.addStretch()
        layout.addWidget(self.infix_row)

        # A circumfix says where its Form splits into a front and back part, like /get/ as ge-…-t, so this part only shows for one.
        # The choices come from the Form, so the editor hands it over with update_form whenever it changes.
        self.circumfix_row = QWidget(self)
        circumfix_layout = QVBoxLayout(self.circumfix_row)
        circumfix_layout.setContentsMargins(0, 0, 0, 0)
        split_row = QHBoxLayout()
        split_row.addWidget(label("Splits as", "muted", self.circumfix_row))
        self.circumfix_split_picker = QComboBox(self.circumfix_row)
        self.circumfix_split_picker.setToolTip("The front part goes before the Form it attaches to, and the back part after it")
        split_row.addWidget(self.circumfix_split_picker)
        split_row.addStretch()
        circumfix_layout.addLayout(split_row)
        self.circumfix_hint = label("", "muted", self.circumfix_row)
        self.circumfix_hint.setWordWrap(True)
        circumfix_layout.addWidget(self.circumfix_hint)
        layout.addWidget(self.circumfix_row)

        # Only a word is built from Morphemes, so this part hides for Roots and Affixes.
        self.built_from = QWidget(self)
        built_layout = QVBoxLayout(self.built_from)
        built_layout.setContentsMargins(0, 0, 0, 0)
        built_layout.addWidget(label("Built from these Morphemes, in order. Leave it empty for a word that isn't broken down.", "muted", self.built_from))
        self.morpheme_list = QListWidget(self.built_from)
        self.morpheme_list.setMaximumHeight(110)
        built_layout.addWidget(self.morpheme_list)
        morpheme_buttons = QHBoxLayout()
        for text, slot in (("Add Morpheme…", self.add_morpheme), ("Remove", self.remove_morpheme),
                           ("Move Up", lambda: self.move_morpheme(-1)), ("Move Down", lambda: self.move_morpheme(1))):
            button = QPushButton(text, self.built_from)
            button.clicked.connect(slot)
            morpheme_buttons.addWidget(button)
        built_layout.addLayout(morpheme_buttons)
        self.breakdown_label = label("", None, self.built_from)
        self.breakdown_label.setWordWrap(True)
        built_layout.addWidget(self.breakdown_label)
        layout.addWidget(self.built_from)

        # Now load the Entry's role, if there is one, then hook up the pickers so the right parts show.
        if entry is not None:
            self.role_picker.setCurrentIndex(self.role_picker.findData(entry.morpheme_role))
            if entry.affix_type is not None:
                self.affix_type_picker.setCurrentIndex(self.affix_type_picker.findData(entry.affix_type))
        else:
            self.affix_type_picker.setCurrentIndex(self.affix_type_picker.findData(AffixType.SUFFIX))
        # A new infix starts after the first Consonant, the first default Class, which covers things like Tagalog <um>.
        position = entry.infix_position if entry is not None else None
        if position is not None:
            self.infix_edge_picker.setCurrentIndex(self.infix_edge_picker.findData(position.edge))
            self.infix_class_picker.setCurrentIndex(max(self.infix_class_picker.findData(position.phoneme_class_id), 0))
        # A circumfix starts on its own split, or not split, like one from a file made before circumfixes had parts.
        self._form = Form()
        self._picked_split = entry.circumfix_split if entry is not None else None
        self.update_form(str(entry.form) if entry is not None else "")
        self.circumfix_split_picker.currentIndexChanged.connect(self._on_split_picked)
        self.role_picker.currentIndexChanged.connect(self._update_visibility)
        self.affix_type_picker.currentIndexChanged.connect(self._update_visibility)
        self._update_visibility()
        self._refresh_list(0)

    def role(self) -> MorphemeRole:
        return self.role_picker.currentData()

    def affix_type(self) -> AffixType | None:
        return self.affix_type_picker.currentData() if self.role() is MorphemeRole.AFFIX else None

    def infix_position(self) -> tuple[InfixEdge, PhonemeClass] | None:
        """The picked Infix Position, or None if the Entry isn't going to be an infix."""
        if self.affix_type() is not AffixType.INFIX:
            return None
        phoneme_class = next((c for c in self.language.classes if c.id == self.infix_class_picker.currentData()), None)
        return (self.infix_edge_picker.currentData(), phoneme_class) if phoneme_class is not None else None

    def circumfix_split(self) -> int | None:
        """The picked circumfix split, or None if the Entry isn't going to be a circumfix or isn't split."""
        if self.affix_type() is not AffixType.CIRCUMFIX:
            return None
        return self.circumfix_split_picker.currentData()

    def update_form(self, text: str):
        """Offer every way to split the Form being typed, keeping the picked split if it still fits."""
        self._form = Form.parse(text, self.language.inventory.symbols)
        sounds = len(self._form.phonemes)
        picker = self.circumfix_split_picker
        picker.blockSignals(True)
        picker.clear()
        picker.addItem("(not split)", None)
        for split in range(1, sounds):
            picker.addItem(circumfix_notation(self._form, split), split)
        picker.setCurrentIndex(max(picker.findData(self._picked_split), 0) if self._picked_split is not None else 0)
        picker.blockSignals(False)
        self._update_circumfix_hint()

    def _on_split_picked(self):
        self._picked_split = self.circumfix_split_picker.currentData()
        self._update_circumfix_hint()

    def _update_circumfix_hint(self):
        # An unsplit circumfix is flagged, since no rule can attach it until it's split.
        if len(self._form.phonemes) < 2:
            text = "A circumfix needs at least two sounds, one for each part."
        elif self.circumfix_split_picker.currentData() is None:
            text = "Pick where the Form splits. Rules can't attach a circumfix until it's split."
        else:
            text = "The front part goes before the Form it attaches to, and the back part after it."
        self.circumfix_hint.setText(text)

    def morphemes(self) -> list[Entry]:
        """The picked Morphemes, or none if the Entry isn't going to be a word."""
        if self.role() is not MorphemeRole.WORD:
            return []
        # Skip any that stopped being a Root or Affix while the editor was open, like from the Homophone warning.
        return [m for m in self._morphemes if m in self.language.lexicon and m.is_morpheme]

    def choices(self) -> list[Entry]:
        """Every Root and Affix you can add, which is all of them except this Entry."""
        return [e for e in self.language.lexicon.with_role() if e is not self.entry]

    def add_morpheme(self):
        picker = MorphemePicker(self.choices(), self)
        if picker.exec() == QDialog.DialogCode.Accepted and picker.picked is not None:
            self._morphemes.append(picker.picked)
            self._refresh_list(len(self._morphemes) - 1)

    def remove_morpheme(self):
        row = self.morpheme_list.currentRow()
        if 0 <= row < len(self._morphemes):
            del self._morphemes[row]
            self._refresh_list(min(row, len(self._morphemes) - 1))

    def move_morpheme(self, step: int):
        row = self.morpheme_list.currentRow()
        if not (0 <= row < len(self._morphemes) and 0 <= row + step < len(self._morphemes)):
            return
        self._morphemes[row], self._morphemes[row + step] = self._morphemes[row + step], self._morphemes[row]
        self._refresh_list(row + step)

    def _update_visibility(self):
        role = self.role()
        self.affix_type_picker.setVisible(role is MorphemeRole.AFFIX)
        self.infix_row.setVisible(self.affix_type() is AffixType.INFIX)
        self.circumfix_row.setVisible(self.affix_type() is AffixType.CIRCUMFIX)
        self.built_from.setVisible(role is MorphemeRole.WORD)

    def _refresh_list(self, row: int):
        self.morpheme_list.clear()
        for morpheme in self._morphemes:
            self.morpheme_list.addItem(morpheme_item_text(morpheme))
        self.morpheme_list.setCurrentRow(row)
        self.breakdown_label.setText(breakdown_text(self._morphemes))
        self.breakdown_label.setVisible(bool(self._morphemes))

class EntryEditor(QDialog):
    """A dialog for adding a new Entry to a Language's Lexicon, or editing one that's already there.

    The Form is checked against the Phoneme Inventory as you type. It only warns, so the Entry can always be saved.
    """

    def __init__(self, language: Language, entry: Entry | None=None, parent: QWidget | None=None,
                 gloss_language: str=DEFAULT_GLOSS_LANGUAGE, senses: SenseLookup | None=None, concepts: SenseLookup | None=None,
                 available: QSize | None=None, descents: Descents | None=None):
        """
        :param gloss_language: str: The Project's Gloss Language, which picks the dictionary to search.
        :param senses: SenseLookup | None: The dictionary to search, instead of the one for the Gloss Language.
        :param concepts: SenseLookup | None: The Concepticon lookup to search, instead of the app's own.
        :param available: QSize | None: The room to fit the dialog into, instead of the screen it's on.
        :param descents: Descents | None: The Project's Descent links, to look up where the Entry came from.
        """
        super().__init__(parent)
        self.language = language
        self.entry = entry
        self.gloss_language = gloss_language
        self._senses = senses
        self._concepts = concepts
        self.descents = descents
        self.setWindowTitle("Edit Entry" if entry is not None else "Add Entry")
        if entry is None:
            self._drafts = [_DefinitionDraft()]
        else:
            self._drafts = [_DefinitionDraft(d, list(d.glosses), list(d.terms), d.description, d.concept_reference) for d in entry.definitions]
        self._current = -1
        # Phonemes added to the Inventory from the Form warnings, so the page can refresh anything showing it.
        self.added_phonemes: list[str] = []

        # The fields go in a body that scrolls on a short screen, with the Entry's fields and the Definitions as two columns.
        # They're stacked unless the dialog is too tall, see _set_wide.
        body = QWidget(self)
        self.columns = QBoxLayout(QBoxLayout.Direction.TopToBottom, body)
        self.columns.setContentsMargins(0, 0, 0, 0)
        layout = QVBoxLayout()
        self.columns.addLayout(layout)
        definitions = self._definitions_column = QVBoxLayout()
        self.columns.addLayout(definitions)
        form_layout = QFormLayout()
        self.form_input = IpaLineEdit(self)
        self.form_input.setPlaceholderText("IPA, like kata")
        form_layout.addRow("Form:", self.form_input)
        self.form_warnings = FormWarnings(language, self)
        self.form_warnings.phoneme_added.connect(self.added_phonemes.append)
        self.form_input.textChanged.connect(self.form_warnings.update_form)
        form_layout.addRow("", self.form_warnings)
        # The Part of Speech comes from the Language's Grammar, and the first choice leaves it empty.
        self.part_of_speech_picker = QComboBox(self)
        self.part_of_speech_picker.addItem("(none)", None)
        for part_of_speech in language.grammar.parts_of_speech:
            self.part_of_speech_picker.addItem(part_of_speech.name, part_of_speech.id)
        if entry is not None and entry.part_of_speech_id is not None:
            self.part_of_speech_picker.setCurrentIndex(max(self.part_of_speech_picker.findData(entry.part_of_speech_id), 0))
        self.part_of_speech_picker.setToolTip("Add Parts of Speech on the Grammar page")
        form_layout.addRow("Part of Speech:", self.part_of_speech_picker)
        # The Inflection Class picks from the chosen Part of Speech's Classes, so it fills in again when that changes.
        self.inflection_class_picker = QComboBox(self)
        self.inflection_class_picker.setToolTip("Add Inflection Classes on the Grammar page")
        self.part_of_speech_picker.currentIndexChanged.connect(self._refresh_inflection_classes)
        self._refresh_inflection_classes()
        form_layout.addRow("Inflection Class:", self.inflection_class_picker)
        # Tags go with the whole Entry, not one Definition, so they sit up here by the Form.
        # They're kept in their own widget, since they belong to the Project and not the Entry.
        self.tag_picker = None
        if language.lexicon.tags is not None:
            self.tag_picker = TagPicker(language.lexicon.tags, entry, self)
            form_layout.addRow("Tags:", self.tag_picker)
        self.morpheme_fields = MorphemeFields(language, entry, self)
        self.form_input.textChanged.connect(self.morpheme_fields.update_form)
        form_layout.addRow("Morpheme:", self.morpheme_fields)
        # Where the Entry came from. Borrowings can be added and removed, but Recalculation sets the inherited ones.
        # Without the Descent links there's nothing to add from, so a Coinage doesn't get the row at all then.
        self.etymon_fields = EtymonFields(language, entry, descents, self)
        if descents is not None or (entry is not None and entry.etymons):
            form_layout.addRow("Etymons:", self.etymon_fields)
        else:
            self.etymon_fields.hide()
        # An inherited Entry's hand edits are kept as an Exception, so say so, and what it keeps already.
        self.exception_label = None
        if entry is not None and descents is not None and entry.is_inherited:
            exception = descents.exception_of(entry)
            text = ("It " + exception_text(exception, descents) + ". New edits to the Form and Definitions are kept in it too, and you can remove it on the Lexicon page." if exception is not None else
                    "Your edits to the Form and Definitions are kept as an Exception, so Recalculating doesn't undo them.")
            self.exception_label = label(text, "muted", self)
            self.exception_label.setWordWrap(True)
            form_layout.addRow("Exception:", self.exception_label)
        # A Morpheme a Change made, like a part a Reanalysis split off, is remade by Recalculation, so say where its Form and Glosses come from.
        made = made_by_text(descents, entry) if entry is not None and descents is not None else None
        if made is not None:
            made_label = label(f"It was {made}, so Recalculating remakes its Form, Glosses, and role from that Change. "
                               "Edit the Change to change them. Its other fields stay as you set them.", "muted", self)
            made_label.setWordWrap(True)
            form_layout.addRow("Made by:", made_label)
        # With Intermediate Stages on the link, the Exception can go at one of them instead of the end.
        # Then the Form here is the Form at that Stage, and the Changes after it still run on it when you Recalculate.
        self.stage_picker = None
        link = descents.exception_link(entry) if entry is not None and descents is not None else None
        if link is not None and descents is not None and descents.stages(link):
            exception = descents.exception_of(entry) if entry is not None else None
            current = descents.exception_stage(exception) if exception is not None else None
            self.stage_picker = QComboBox(self)
            self.stage_picker.addItem("The end of the link", None)
            for stage in descents.stages(link):
                self.stage_picker.addItem(f"At {stage.name}", stage.id)
                if stage is current:
                    self.stage_picker.setCurrentIndex(self.stage_picker.count() - 1)
            self.stage_picker.setToolTip("At a Stage, the Form you keep is the Form there, and the Changes after the Stage still run on it")
            form_layout.addRow("Keep it at:", self.stage_picker)
        layout.addLayout(form_layout)
        # This only stretches when the columns are side by side, so the Entry's fields stay at the top.
        self._column_end = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        layout.addItem(self._column_end)

        # First, the list of Definitions with buttons to add, remove, and reorder them.
        self.definition_list = QListWidget(self)
        self.definition_list.currentRowChanged.connect(self._on_definition_picked)
        definitions.addWidget(self.definition_list)
        definition_buttons = QHBoxLayout()
        for text, slot in (("Add Definition", self._add_definition), ("Remove Definition", self._remove_definition),
                           ("Move Up", lambda: self._move_definition(-1)), ("Move Down", lambda: self._move_definition(1))):
            button = QPushButton(text, self)
            button.clicked.connect(slot)
            definition_buttons.addWidget(button)
        definitions.addLayout(definition_buttons)

        # Then the fields for the picked Definition.
        definition_layout = QFormLayout()
        self.glosses_input = QPlainTextEdit(self)
        self.glosses_input.setPlaceholderText("One Gloss per line")
        self.glosses_input.textChanged.connect(self._on_glosses_changed)
        definition_layout.addRow("Glosses:", self.glosses_input)
        self.terms_input = QPlainTextEdit(self)
        self.terms_input.setPlaceholderText("Optional, one technical term per line")
        definition_layout.addRow("Technical terms:", self.terms_input)
        self.description_input = QPlainTextEdit(self)
        self.description_input.setPlaceholderText("Optional, describe the meaning in your own words")
        definition_layout.addRow("Description:", self.description_input)
        # The Concept Reference is optional, so it's just a label with buttons to link or unlink a sense under it.
        # The label names the sense with its definition, which can be long, so it wraps to the column instead of widening the dialog.
        self.reference_label = QLabel(self)
        self.reference_label.setWordWrap(True)
        self.reference_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        definition_layout.addRow("Concept Reference:", self.reference_label)
        reference_row = QHBoxLayout()
        reference_row.addStretch(1)
        self.link_button = QPushButton("Link Sense…", self)
        self.link_button.clicked.connect(self.link_sense)
        reference_row.addWidget(self.link_button)
        # Concepticon works in any Gloss Language, so it gets its own button instead of a source picker.
        self.link_concept_button = QPushButton("Link Concept…", self)
        self.link_concept_button.setToolTip("Link a Concepticon concept, like the ones in the Swadesh 100")
        self.link_concept_button.clicked.connect(self.link_concept)
        reference_row.addWidget(self.link_concept_button)
        self.unlink_button = QPushButton("Unlink", self)
        self.unlink_button.clicked.connect(self.unlink_sense)
        reference_row.addWidget(self.unlink_button)
        definition_layout.addRow("", reference_row)
        definitions.addLayout(definition_layout)

        # The buttons stay outside the body, so they show even when it scrolls.
        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)

        if entry is not None:
            self.form_input.setText(str(entry.form))
        self.form_warnings.update_form(self.form_input.text())
        self._refresh_list(0)
        fit_to_screen(self, self.body, self._set_wide, available)

    def _set_wide(self, wide: bool):
        # Put the Definitions beside the Entry's fields instead of under them, for screens that are short but wide.
        self.columns.setDirection(QBoxLayout.Direction.LeftToRight if wide else QBoxLayout.Direction.TopToBottom)
        # The gap is a margin, since the columns' spacing would carry into every layout inside them.
        self._definitions_column.setContentsMargins(12 if wide else 0, 0, 0, 0)
        self._column_end.changeSize(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding if wide else QSizePolicy.Policy.Fixed)
        self.columns.invalidate()

    def _refresh_list(self, row: int):
        # Rebuild the list. Callers save the fields first, since the drafts may have moved since.
        self._current = -1
        self.definition_list.blockSignals(True)
        self.definition_list.clear()
        for number, draft in enumerate(self._drafts, start=1):
            self.definition_list.addItem(draft.label(number))
        # Adding items can pick a row without a signal, so load the fields by hand.
        self.definition_list.setCurrentRow(row)
        self.definition_list.blockSignals(False)
        self._on_definition_picked(row)

    def _refresh_inflection_classes(self):
        # First, work out which Class to pick: the one picked already, then the Entry's own, then the default.
        grammar = self.language.grammar
        part_of_speech_id = self.part_of_speech_picker.currentData()
        part_of_speech = grammar.get_part_of_speech(part_of_speech_id) if part_of_speech_id is not None else None
        picked_id = self.inflection_class_picker.currentData()
        if picked_id is None and self.entry is not None:
            picked_id = self.entry.inflection_class_id
        # Then fill in the Part of Speech's Classes, default first.
        self.inflection_class_picker.clear()
        classes = grammar.inflection_classes_for(part_of_speech) if part_of_speech is not None else []
        for inflection_class in classes:
            self.inflection_class_picker.addItem(inflection_class.name, inflection_class.id)
        if not classes:
            self.inflection_class_picker.addItem("(none)", None)
        self.inflection_class_picker.setCurrentIndex(max(self.inflection_class_picker.findData(picked_id), 0))
        # There's only something to pick when the Part of Speech has more than its default.
        self.inflection_class_picker.setEnabled(len(classes) > 1)

    def _store_fields(self):
        # Copy what's in the fields back into the draft they were showing.
        if not 0 <= self._current < len(self._drafts):
            return
        draft = self._drafts[self._current]
        draft.glosses = self.glosses_input.toPlainText().splitlines()
        draft.terms = self.terms_input.toPlainText().splitlines()
        draft.description = self.description_input.toPlainText()

    def _on_definition_picked(self, row: int):
        self._store_fields()
        self._current = row
        if not 0 <= row < len(self._drafts):
            return
        draft = self._drafts[row]
        self.glosses_input.blockSignals(True)
        self.glosses_input.setPlainText("\n".join(draft.glosses))
        self.glosses_input.blockSignals(False)
        self.terms_input.setPlainText("\n".join(draft.terms))
        self.description_input.setPlainText(draft.description)
        self._show_reference()

    def _show_reference(self):
        if not 0 <= self._current < len(self._drafts):
            return
        draft = self._drafts[self._current]
        reference = draft.concept_reference
        self.reference_label.setText(draft.reference_text(self._lookup_for(reference) if reference is not None else None))
        self.unlink_button.setEnabled(reference is not None)

    def _lookup(self) -> SenseLookup | None:
        # Getting the lookup doesn't load any data, that waits for the first search.
        return self._senses if self._senses is not None else lookup_for(self.gloss_language)

    def _concept_lookup(self) -> SenseLookup:
        return self._concepts if self._concepts is not None else concepticon_lookup()

    def _lookup_for(self, reference: ConceptReference) -> SenseLookup | None:
        # The dictionary to name a linked sense from. A wordnet for another Gloss Language just shows the ID.
        if reference.source is ConceptSource.CONCEPTICON:
            return self._concept_lookup()
        return self._lookup()

    def link_sense(self):
        if not 0 <= self._current < len(self._drafts):
            return
        lookup = self._lookup()
        if lookup is None:
            QMessageBox.information(self, "No Dictionary Yet",
                                    f"There's no wordnet to search for the Gloss Language \"{self.gloss_language}\" yet.\n"
                                    "You can still write the Definition without linking a sense, "
                                    "or pick a language with a wordnet in Project Settings.")
            return
        self._link_from(lookup)

    def link_concept(self):
        if not 0 <= self._current < len(self._drafts):
            return
        self._link_from(self._concept_lookup())

    def _link_from(self, lookup: SenseLookup):
        self._store_fields()
        draft = self._drafts[self._current]
        # Start the search with the first Gloss, since that's usually the word you'd look up.
        first_gloss = next((g.strip() for g in draft.glosses if g.strip()), "")
        picker = SensePicker(lookup, first_gloss, self)
        if first_gloss:
            picker.search()
        if picker.exec() == QDialog.DialogCode.Accepted and picker.sense is not None:
            draft.concept_reference = picker.sense.reference
            draft.sense = picker.sense
            self._show_reference()

    def unlink_sense(self):
        if not 0 <= self._current < len(self._drafts):
            return
        draft = self._drafts[self._current]
        draft.concept_reference = None
        draft.sense = None
        self._show_reference()

    def _on_glosses_changed(self):
        # Keep the list label in step with the Glosses as you type.
        if 0 <= self._current < len(self._drafts):
            self._store_fields()
            item = self.definition_list.item(self._current)
            if item is not None:
                item.setText(self._drafts[self._current].label(self._current + 1))

    def _add_definition(self):
        self._store_fields()
        self._drafts.append(_DefinitionDraft())
        self._refresh_list(len(self._drafts) - 1)
        self.glosses_input.setFocus()

    def _remove_definition(self):
        # Every Entry needs a Definition, so the last one stays.
        if len(self._drafts) == 1:
            QMessageBox.information(self, "Can't Remove Definition", "An Entry needs at least one Definition.")
            return
        row = self._current
        self._current = -1
        del self._drafts[row]
        self._refresh_list(min(row, len(self._drafts) - 1))

    def _move_definition(self, step: int):
        row = self._current
        if not 0 <= row + step < len(self._drafts):
            return
        self._store_fields()
        self._drafts[row], self._drafts[row + step] = self._drafts[row + step], self._drafts[row]
        self._refresh_list(row + step)

    def accept(self):
        self._store_fields()
        # First, check every Definition has a Gloss, so a bad one doesn't leave the Entry half saved.
        for number, draft in enumerate(self._drafts, start=1):
            if not any(g.strip() for g in draft.glosses):
                QMessageBox.warning(self, "Can't Save Entry", f"Definition {number} needs at least one Gloss.")
                self.definition_list.setCurrentRow(number - 1)
                return
        # Now split the Form using the Language's Phonemes, so multi-letter ones stay whole.
        form = Form.parse(self.form_input.text(), self.language.inventory.symbols)
        lexicon = self.language.lexicon
        # A Root or Affix that other words are built from can't become a word, or they'd lose a piece.
        role = self.morpheme_fields.role()
        if self.entry is not None and role is MorphemeRole.WORD and not self.entry.is_word:
            words = lexicon.built_from(self.entry)
            if words:
                names = "\n".join(f"/{w.form}/  {'; '.join(w.glosses)}" for w in words)
                QMessageBox.warning(self, "Can't Make It a Word",
                                    f"These words are built from this {self.entry.morpheme_role}, so it has to stay a Root or Affix:\n{names}")
                return
        # Next, check for Homophones, which you can still save anyway.
        if not self._check_homophones(form):
            return
        # Then write the drafts into the Lexicon, adding new Definitions before removing old ones so one is always left.
        # What the Entry had first, so an inherited Entry's hand edits can be kept as an Exception at the end.
        before = EntryContent.of(self.entry) if self.entry is not None else None
        if self.entry is None:
            first = self._drafts[0]
            self.entry = lexicon.add(form, first.glosses, first.terms, first.description)
            first.definition = self.entry.definitions[0]
        else:
            lexicon.edit(self.entry, form=form)
        kept: list[Definition] = []
        for draft in self._drafts:
            if draft.definition is None:
                draft.definition = lexicon.add_definition(self.entry, draft.glosses, draft.terms, draft.description)
            else:
                lexicon.edit_definition(self.entry, draft.definition, draft.glosses, draft.terms, draft.description)
            if draft.concept_reference is None:
                lexicon.clear_concept_reference(self.entry, draft.definition)
            else:
                lexicon.set_concept_reference(self.entry, draft.definition, draft.concept_reference)
            kept.append(draft.definition)
        for definition in self.entry.definitions:
            if all(definition is not k for k in kept):
                lexicon.remove_definition(self.entry, definition)
        # After that, put the Definitions in the order they're listed.
        for index, definition in enumerate(kept):
            lexicon.move_definition(self.entry, definition, index)
        # Then set the Morpheme role. A word gets its role before its Morphemes, and anything else drops its Morphemes first.
        if role is MorphemeRole.WORD:
            lexicon.set_morpheme_role(self.entry, role)
            lexicon.set_morphemes(self.entry, self.morpheme_fields.morphemes())
        else:
            if self.entry.is_word:
                lexicon.set_morphemes(self.entry, [])
            lexicon.set_morpheme_role(self.entry, role, self.morpheme_fields.affix_type())
        grammar = self.language.grammar
        # An infix also gets its position. Anything else already dropped it with its role.
        infix_position = self.morpheme_fields.infix_position()
        if infix_position is not None:
            grammar.set_infix_position(self.entry, *infix_position)
        # And a circumfix gets its split, which the picker only offers where it leaves a sound in each part.
        if self.entry.affix_type is AffixType.CIRCUMFIX:
            lexicon.set_circumfix_split(self.entry, self.morpheme_fields.circumfix_split())
        # Then set the Part of Speech, and finally put on just the checked Tags.
        part_of_speech_id = self.part_of_speech_picker.currentData()
        grammar.set_part_of_speech(self.entry, grammar.get_part_of_speech(part_of_speech_id) if part_of_speech_id is not None else None)
        # The Class goes after the Part of Speech, since a new Part of Speech puts it back on the default.
        inflection_class_id = self.inflection_class_picker.currentData()
        inflection_class = grammar.get_inflection_class(inflection_class_id) if inflection_class_id is not None else None
        if self.entry.part_of_speech_id is not None:
            grammar.set_inflection_class(self.entry, inflection_class)
        if self.tag_picker is not None:
            self.tag_picker.apply(lexicon, self.entry)
        # A hand edit to a Loanword that follows its source stops it following, unless it was ticked here (see EtymonFields.apply).
        if before is not None and self.descents is not None:
            self.descents.keep_borrowing_edits(self.entry, before)
        self.etymon_fields.apply(self.entry)
        if before is not None and self.descents is not None:
            self.descents.keep_edits(self.entry, before, self._picked_stage())
        super().accept()

    def _picked_stage(self) -> "IntermediateStage | None | EllipsisType":
        # Where the Stage picker says the Exception goes, or ... to leave it where it is when there's no picker.
        if self.stage_picker is None or self.descents is None or self.entry is None:
            return ...
        link = self.descents.exception_link(self.entry)
        stage_id = self.stage_picker.currentData()
        return next((s for s in self.descents.stages(link) if s.id == stage_id), None) if link is not None else ...

    def _check_homophones(self, form: Form) -> bool:
        # Only warn when the Form is new, so editing a known Homophone's Glosses doesn't nag every time.
        if self.entry is not None and self.entry.form == form:
            return True
        matches = self.language.lexicon.homophones_of(form, exclude=self.entry)
        if not matches:
            return True
        warning = HomophoneWarning(form, matches, self)
        if warning.exec() == QDialog.DialogCode.Accepted:
            return True
        # Open the picked match in its own editor, then come back here so you can decide again.
        if warning.opened is not None:
            editor = EntryEditor(self.language, warning.opened, parent=self, gloss_language=self.gloss_language, senses=self._senses, concepts=self._concepts,
                                 descents=self.descents)
            editor.form_warnings.phoneme_added.connect(self.added_phonemes.append)
            editor.exec()
            # The other editor may have added Phonemes, so check this Form again.
            self.form_warnings.update_form(self.form_input.text())
        return False

class HomophoneWarning(QDialog):
    """Lists the Entries that already have a Form, so you can open one or save a Homophone anyway."""

    def __init__(self, form: Form, matches: list[Entry], parent: QWidget | None=None):
        super().__init__(parent)
        self.matches = matches
        self.opened: Entry | None = None
        self.setWindowTitle("Homophone")

        layout = QVBoxLayout(self)
        count = "An Entry already has" if len(matches) == 1 else f"{len(matches)} Entries already have"
        layout.addWidget(QLabel(f"{count} the Form /{form}/.\nOpen one to add a Definition to it, or save a separate Homophone anyway.", self))
        self.match_list = QListWidget(self)
        for entry in matches:
            self.match_list.addItem(f"/{entry.form}/  {'; '.join(entry.glosses)}")
        self.match_list.setCurrentRow(0)
        self.match_list.itemDoubleClicked.connect(self.open_match)
        layout.addWidget(self.match_list)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        open_button = QPushButton("Open Entry", self)
        open_button.clicked.connect(self.open_match)
        buttons.addButton(open_button, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.addButton("Save Anyway", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def open_match(self):
        self.opened = self.matches[max(self.match_list.currentRow(), 0)]
        self.reject()

__all__ = ["FOLLOWS_SOURCE_TEXT", "EntryEditor", "EtymonFields", "FormWarnings", "HomophoneWarning", "MorphemeFields", "MorphemePicker", "breakdown_text", "circumfix_notation",
           "etymon_text", "exception_text", "morpheme_item_text", "morpheme_notation"]
