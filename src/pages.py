# pages.py
#
# The Welcome and Overview pages. Phonology and the Lexicon have their own files since they're bigger.

from PyQt6.QtCore import QTimer, QVariantAnimation, Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from family_graph import FamilyGraph, FamilyGraphScroll
from theme import theme
from shared_ancestor import suggestion_text
from widgets import Button, Card, FlowLayout, PageHeader, label
from wordweaver_project import Language, LanguageKind, Project

# How many symbols a Language card shows before cutting off.
PREVIEW_SYMBOLS = 18
# The room inside a Language card's border, in pixels.
CARD_PADDING = 16
# How long a card found from the family graph keeps its accent border, then how long that takes to fade, in milliseconds.
FLASH_MS = 1100
FADE_MS = 400

class WelcomePage(QWidget):
    """What you see with no Project open."""

    new_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    open_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Welcome")
        layout = QVBoxLayout(self)
        layout.addStretch(2)
        column = QVBoxLayout()
        column.setSpacing(8)
        hero = label("Wordweaver", "hero", self)
        hero.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(hero)
        tagline = label("A toolbox for building constructed languages.", "subtitle", self)
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(tagline)
        column.addSpacing(28)
        buttons = QHBoxLayout()
        buttons.setSpacing(16)
        buttons.addStretch()
        new = Button("New Project\nStart fresh with one Language", "file-plus", "big", parent=self, icon_size=26)
        new.clicked.connect(self.new_requested)
        open_ = Button("Open Project\nPick up a .wwproj file", "folder-open", "big", parent=self, icon_size=26)
        open_.clicked.connect(self.open_requested)
        for button in (new, open_):
            button.setMinimumWidth(260)
            buttons.addWidget(button)
        buttons.addStretch()
        column.addLayout(buttons)
        layout.addLayout(column)
        layout.addStretch(3)

class LanguageCard(Card):
    """One Language on the Overview, with its kind, a preview of its sounds, and actions."""

    def __init__(self, language: Language, current: bool, page: "OverviewPage", parents: list[Language] | None=None,
                 out_of_date: list[Language] | None=None, lenders: list[Language] | None=None, follows: bool=False,
                 shared: list[str] | None=None):
        """
        :param out_of_date: list[Language] | None: The parents whose links changed since the Language was last Recalculated.
        :param lenders: list[Language] | None: The Languages whose Entries changed under its Loanwords that follow their source.
        :param follows: bool: Whether any of its Loanwords follow their source, so it can be Recalculated without parents.
        :param shared: list[str] | None: Its suggested shared ancestors, in words, like "Alpha and Beta start with the same 2 Changes".
        """
        super().__init__(page, padding=CARD_PADDING, spacing=10)
        self.language = language
        self.setObjectName("LanguageCard")
        self.setFixedWidth(300)
        # Whether it's flashing to show where it is (see `flash`).
        self.flashing = False
        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._fade = QVariantAnimation(self)
        self._fade.setDuration(FADE_MS)
        self._fade.valueChanged.connect(self._set_border)
        self._fade.finished.connect(self._end_flash)
        self._hold.timeout.connect(self._start_fade)
        # First the name, with a badge on the one being edited.
        # A long name wraps, so the badges next to it don't cut it off.
        top = QHBoxLayout()
        self.title = label(language.name, "cardTitle")
        self.title.setWordWrap(True)
        top.addWidget(self.title, 1)
        if current:
            top.addWidget(label("Editing", "badge"), 0, Qt.AlignmentFlag.AlignTop)
        # A daughter whose parents or Changes moved on since it was last Recalculated says so, naming those parents.
        # A followed Loanword's source that changed shows on the same badge, with its own line in the tooltip.
        out_of_date = out_of_date or []
        lenders = lenders or []
        self.out_of_date_badge = None
        if out_of_date or lenders:
            self.out_of_date_badge = label("Out of date", "badge")
            self.out_of_date_badge.setProperty("tone", "warning")
            lines = ["Changed since it was last Recalculated: " + ", ".join(parent.name for parent in out_of_date)] if out_of_date else []
            if lenders:
                lines.append("Loanwords that follow their source changed in: " + ", ".join(lender.name for lender in lenders))
            self.out_of_date_badge.setToolTip("\n".join(lines))
            top.addWidget(self.out_of_date_badge, 0, Qt.AlignmentFlag.AlignTop)
        self.content.addLayout(top)
        # Then the Language Kind picker.
        kind = QComboBox(self)
        for k in LanguageKind:
            kind.addItem(str(k))
        kind.setCurrentIndex(list(LanguageKind).index(language.kind))
        kind.currentIndexChanged.connect(lambda i: page.kind_changed.emit(language, list(LanguageKind)[i]))
        self.content.addWidget(kind)
        # Then the Languages it descends from, if any, with a button to Recalculate from them.
        parents = parents or []
        self.descent_label = None
        self.recalculate_button = None
        if parents or follows:
            descent = QHBoxLayout()
            text = "Descends from " + ", ".join(parent.name for parent in parents) if parents else "Has Loanwords that follow their source"
            self.descent_label = label(text, "muted")
            self.descent_label.setWordWrap(True)
            descent.addWidget(self.descent_label, 1)
            # It stands out when there's something to catch up on.
            self.recalculate_button = Button("Recalculate", "refresh-cw", "primary" if out_of_date or lenders else None, parent=self,
                                             tooltip="Rebuild its inherited Entries from its parents" if parents else
                                             "Update its Loanwords that follow their source")
            self.recalculate_button.clicked.connect(lambda: page.recalculate_requested.emit(language))
            descent.addWidget(self.recalculate_button)
            self.content.addLayout(descent)
        # Now a peek at the Phoneme Inventory.
        symbols = language.inventory.symbols
        count = f"{len(symbols)} Phoneme" + ("" if len(symbols) == 1 else "s")
        self.content.addWidget(label(count, "muted"))
        preview = " ".join(symbols[:PREVIEW_SYMBOLS]) + (" …" if len(symbols) > PREVIEW_SYMBOLS else "")
        sounds = label(preview or "No sounds yet", "ipa" if symbols else "muted")
        sounds.setWordWrap(True)
        self.content.addWidget(sounds)
        self.content.addStretch()
        # Then the family actions, on their own row so the others keep their room.
        family = QHBoxLayout()
        daughter = Button("Daughter", "git-branch", variant="ghost", tooltip="Add a daughter Language that descends from this one", parent=self)
        daughter.clicked.connect(lambda: page.daughter_requested.emit(language))
        family.addWidget(daughter)
        parent = Button("Parent", "git-merge", variant="ghost", tooltip="Add another Language this one descends from", parent=self)
        parent.clicked.connect(lambda: page.parent_requested.emit(language))
        family.addWidget(parent)
        family.addStretch()
        # When some of its daughters start with the same Changes, it suggests a shared ancestor for them.
        # It's only an icon, so the row keeps its room at 300px, and the tooltip says which daughters.
        self.ancestor_button = None
        if shared:
            self.ancestor_button = Button(icon="git-fork", variant="ghost", parent=self,
                                          tooltip="Suggested shared ancestor: " + "; ".join(shared) + ". Click to see the Changes.")
            self.ancestor_button.clicked.connect(lambda: page.ancestor_requested.emit(language))
            family.addWidget(self.ancestor_button)
        self.content.addLayout(family)
        # A daughter's Sound Changes and Intermediate Stages are on the links into it, so only daughters get these,
        # on a row of their own so the family row keeps its room.
        self.changes_button = None
        self.stages_button = None
        self.detach_button = None
        if parents:
            links = QHBoxLayout()
            self.changes_button = Button("Changes", "git-compare-arrows", variant="ghost", tooltip="Open the Sound Changes from its parents", parent=self)
            self.changes_button.clicked.connect(lambda: page.changes_requested.emit(language))
            links.addWidget(self.changes_button)
            self.stages_button = Button("Stages", "milestone", variant="ghost", tooltip="Name points between its Changes and see the Lexicon there", parent=self)
            self.stages_button.clicked.connect(lambda: page.stages_requested.emit(language))
            links.addWidget(self.stages_button)
            links.addStretch()
            # Detaching only has an icon, so the row keeps room for the other two at 300px.
            self.detach_button = Button(icon="unlink", variant="ghost", tooltip="Detach from a parent, so its inherited Entries become ordinary ones", parent=self)
            self.detach_button.clicked.connect(lambda: page.detach_requested.emit(language))
            links.addWidget(self.detach_button)
            self.content.addLayout(links)
        # Finally the actions.
        actions = QHBoxLayout()
        phonology = Button("Phonology", "audio-lines", parent=self)
        phonology.clicked.connect(lambda: page.phonology_requested.emit(language))
        actions.addWidget(phonology)
        actions.addStretch()
        self.details_button = Button(icon="info", variant="ghost", tooltip="Edit its description and Descriptors, like Era or Region", parent=self)
        self.details_button.clicked.connect(lambda: page.details_requested.emit(language))
        actions.addWidget(self.details_button)
        rename = Button(icon="pencil", variant="ghost", tooltip="Rename Language", parent=self)
        rename.clicked.connect(lambda: page.rename_requested.emit(language))
        actions.addWidget(rename)
        remove = Button(icon="trash-2", variant="danger", tooltip="Remove Language", parent=self)
        remove.clicked.connect(lambda: page.remove_requested.emit(language))
        actions.addWidget(remove)
        self.content.addLayout(actions)

    def flash(self):
        """Give the card an accent border for a moment, then fade it back, to show where it is."""
        self._fade.stop()
        self.flashing = True
        self._set_border(QColor(theme.color("accent")))
        self._hold.start(FLASH_MS)

    def _start_fade(self):
        self._fade.setStartValue(QColor(theme.color("accent")))
        self._fade.setEndValue(QColor(theme.color("border")))
        self._fade.start()

    def _set_border(self, color: QColor):
        # The colors come from the theme, but a fade needs every step in between, so it's styled here and not in theme.py.
        # The border is 1px thicker than a card's, so the padding is 1px thinner and the contents don't move.
        self.setStyleSheet(f"QFrame#LanguageCard {{ border: 2px solid {QColor(color).name()}; }}")
        self.content.setContentsMargins(*[CARD_PADDING - 1] * 4)

    def _end_flash(self):
        self.flashing = False
        self.setStyleSheet("")
        self.content.setContentsMargins(*[CARD_PADDING] * 4)

class OverviewPage(QWidget):
    """The Project at a glance: every Language as a card."""

    add_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    rename_project_requested = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    phonology_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    rename_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent to edit a Language's description and Descriptors.
    details_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    remove_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    kind_changed = pyqtSignal(object, object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    daughter_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    parent_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    recalculate_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    changes_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent when a Language is clicked in the family graph, to edit it.
    language_picked = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    stages_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    detach_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent to see the shared ancestors suggested for a Language's daughters.
    ancestor_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.page_scroll = scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)
        body = QWidget(scroll)
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(20)

        self.header = PageHeader("Untitled Project", "", body)
        rename = Button("Rename", "pencil", parent=body)
        rename.clicked.connect(self.rename_project_requested)
        self.header.add_action(rename)
        add = Button("Add Language", "plus", "primary", parent=body)
        add.clicked.connect(self.add_requested)
        self.header.add_action(add)
        layout.addWidget(self.header)

        layout.addWidget(label("LANGUAGES", "section"))
        self.cards_box = QWidget(body)
        self.cards = FlowLayout(self.cards_box, spacing=16)
        layout.addWidget(self.cards_box)

        # Then the family graph, only once some Language descends from another.
        self.family_section = QWidget(body)
        family = QVBoxLayout(self.family_section)
        family.setContentsMargins(0, 0, 0, 0)
        family.setSpacing(8)
        family.addWidget(label("FAMILY", "section"))
        hint = label("How the Languages descend from each other. Click a Language to find its card, double-click to edit it.", "muted")
        hint.setWordWrap(True)
        family.addWidget(hint)
        card = Card(self.family_section, padding=20)
        self.family_graph = FamilyGraph(card)
        self.family_graph.language_picked.connect(self.language_picked)
        self.family_graph.language_found.connect(self.find_card)
        # The graph fits the card's width, and only it scrolls sideways when the window is too narrow for it.
        self.family_scroll = FamilyGraphScroll(self.family_graph, card)
        card.content.addWidget(self.family_scroll)
        family.addWidget(card)
        layout.addWidget(self.family_section)
        # The boxes show each Language Kind, which the cards change in place.
        self.kind_changed.connect(lambda *_: self.family_graph.update())
        layout.addStretch()

    def find_card(self, language: Language):
        """Scroll to a Language's card and flash it."""
        for i in range(self.cards.count()):
            item = self.cards.itemAt(i)
            card = item.widget() if item is not None else None
            if isinstance(card, LanguageCard) and card.language is language:
                self.page_scroll.ensureWidgetVisible(card, 0, 24)
                card.flash()
                return

    def refresh(self, project: Project, current: Language | None):
        self.header.title.setText(project.name)
        count = len(project.languages)
        self.header.subtitle.setText(f"{count} Language" + ("" if count == 1 else "s") + " in this Project.")
        self.cards.clear()
        for language in project.languages:
            descents = project.descents
            out_of_date = [descents.parent_of(descent) for descent in descents.out_of_date_links(language)]
            shared = [suggestion_text(descents, s) for s in project.shared_ancestors(language)]
            self.cards.addWidget(LanguageCard(language, language is current, self, descents.parents(language), out_of_date,
                                              descents.out_of_date_lenders(language), descents.follows_any_source(language), shared))
        # The last card is a big dashed button for adding another Language.
        add = Button("Add a Language", "plus", "dashed", parent=self.cards_box)
        add.setFixedSize(300, 200)
        add.clicked.connect(self.add_requested)
        self.cards.addWidget(add)
        self.family_graph.set_project(project, current)
        self.family_scroll.recenter()
        self.family_section.setVisible(len(project.descents) > 0)

__all__ = ["WelcomePage", "OverviewPage"]
