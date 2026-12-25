# main.py

import sys

# `--self-test` goes before the imports below, so it can report one that fails, and keep the app away from the user's files (self_test.py).
if __name__ == "__main__" and "--self-test" in sys.argv[1:]:
    from self_test import run_self_test
    sys.exit(run_self_test())

from PyQt6.QtWidgets import QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLayout, QMainWindow, QMenu, QMessageBox, QScrollArea, QStackedWidget, QStatusBar, QVBoxLayout, QWidget
from PyQt6.QtGui import QCloseEvent, QGuiApplication, QIcon
from PyQt6.QtCore import QEvent, Qt, QTimer
from datetime import datetime, timezone
from pathlib import Path
from platformdirs import user_cache_path, user_log_path
# Note: you may also need user_data_dir,
# user_log_dir, and user_runtime_dir (aka temp folder)

import argparse
import logging
import os
from collections.abc import Callable
from webbrowser import open as web_open

from about import About
from app_version import VERSION
from descriptors_card import LanguageDetailsDialog
from detach_dialog import DetachDialog
from dictionary_export_dialog import ExportDictionaryDialog
from grammar_sketch_dialog import ExportGrammarSketchDialog
from exports import export_lift
from shared_ancestor_dialog import SharedAncestorDialog
from grammar_page import GrammarPage
from icons import bind_icon, icon as make_icon
from lexicon_page import LexiconPage
from orthography import Orthography
from orthography_page import OrthographyPage
from pages import OverviewPage, WelcomePage
from phonology_page import PhonologyPage
from phonotactics_page import PhonotacticsPage
from project_settings import ProjectSettings
from recalculation_report_dialog import RecalculationReportDialog, report_summary
from sound_changes_page import SoundChangesPage
from stages_dialog import StagesDialog
from scripts_page import ScriptsPage
from texts_page import TextsPage
from theme import theme
from translator.page import TranslatorPage
from update_check import CheckFailed, GitHubReleases, ReleaseSource, UpdateAvailable, UpdateChecker, UpdateResult, check_due, update_settings
from updater import Updater, make_updater
from widgets import Button, guard_wheel, label
from texts import Text
from wordweaver_project import Language, LanguageKind, Project, ProjectFileError

# The sidebar's sections, each with its pages in order: key, label, and Lucide icon.
# Which section a page goes in is whose data it edits (ADR 0006): the Project's, the picked Language's, or the links into it.
PROJECT_NAV = [
    ("overview", "Overview", "layout-dashboard"),
    ("scripts", "Scripts", "pen-tool"),
]
LANGUAGE_NAV = [
    ("phonology", "Phonology", "audio-lines"),
    ("phonotactics", "Phonotactics", "parentheses"),
    ("lexicon", "Lexicon", "book-open"),
    ("grammar", "Grammar", "book-type"),
    ("orthographies", "Orthographies", "spell-check"),
    ("texts", "Texts", "scroll-text"),
    ("translator", "Translator", "languages"),
]
FAMILY_NAV = [
    ("sound_changes", "Sound Changes", "git-compare-arrows"),
]
# Every page, in the sidebar's order, which the View menu's shortcuts follow too.
NAV = PROJECT_NAV + LANGUAGE_NAV + FAMILY_NAV

def nav_shortcut(number: int) -> str:
    """The View menu's shortcut for the page at `number` in the sidebar, from 1: Ctrl+1 to Ctrl+9, then Ctrl+0 for the tenth."""
    return f"Ctrl+{number % 10}" if number <= 10 else ""

def open_error_text(file: str | Path, error: Exception) -> str:
    """What to tell the user when a Project file can't be opened."""
    if isinstance(error, FileNotFoundError):
        return f"{file} doesn't exist. It may have been moved, renamed or deleted."
    return f"{file} couldn't be opened. {error}"

class App(QMainWindow):
    def __init__(self, project: Project | None=None):
        super().__init__()

        # Setup the logger
        self.logger = logging.getLogger(__name__ + "." + self.__class__.__name__)

        # Set class defaults
        self.project = project
        # The Language being edited, picked from the sidebar.
        self.language: Language | None = None
        # The message about a Project file that couldn't be opened, while it's shown.
        self.open_error_box: QMessageBox | None = None
        # A file to open once the dialog that's open now closes.
        self._file_after_dialog: str | None = None

        # Construct GUI
        self.logger.debug("Constructing GUI")
        # Scrolling a page over a dropdown scrolls the page, everywhere in the app.
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        guard_wheel(app)
        self.setWindowTitle("Wordweaver")
        self.resize(1240, 800)
        self.setMinimumSize(900, 600)

        # The window holds two things: the welcome page with no Project, and the workspace with one.
        self.root = QStackedWidget(self)
        self.setCentralWidget(self.root)
        self.welcome = WelcomePage(self.root)
        self.welcome.new_requested.connect(self.new_project)
        self.welcome.open_requested.connect(self.open_project)
        self.root.addWidget(self.welcome)

        self.workspace = QWidget(self.root)
        workspace_layout = QHBoxLayout(self.workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)
        workspace_layout.addWidget(self._build_sidebar(self.workspace))
        self.pages = QStackedWidget(self.workspace)
        workspace_layout.addWidget(self.pages, 1)
        self.root.addWidget(self.workspace)

        # Now the pages the sidebar switches between.
        self.overview_page = OverviewPage(self.pages)
        self.overview_page.add_requested.connect(self.add_language)
        self.overview_page.rename_project_requested.connect(self.rename_project)
        self.overview_page.phonology_requested.connect(lambda language: self._open_page("phonology", language))
        self.overview_page.rename_requested.connect(self.rename_language)
        self.overview_page.details_requested.connect(self.edit_language_details)
        self.overview_page.remove_requested.connect(self.remove_language)
        self.overview_page.kind_changed.connect(self._on_kind_changed)
        self.overview_page.daughter_requested.connect(self.add_daughter)
        self.overview_page.parent_requested.connect(self.add_parent)
        self.overview_page.recalculate_requested.connect(self.recalculate)
        self.overview_page.changes_requested.connect(self.edit_sound_changes)
        self.overview_page.language_picked.connect(lambda language: self._open_page("lexicon", language))
        # The last Recalculation's report, while it's open.
        self.report_dialog: RecalculationReportDialog | None = None
        self.overview_page.stages_requested.connect(self.edit_stages)
        self.overview_page.detach_requested.connect(self.detach)
        self.overview_page.ancestor_requested.connect(self.add_shared_ancestor)
        self.phonology_page = PhonologyPage(self.pages)
        self.phonology_page.changed.connect(self._on_inventory_changed)
        self.phonotactics_page = PhonotacticsPage(self.pages)
        self.phonotactics_page.lexicon_changed.connect(self._refresh_lexicon)
        self.phonotactics_page.rules_changed.connect(self._refresh_lexicon)
        self.lexicon_page = LexiconPage(self.pages)
        self.lexicon_page.inventory_changed.connect(self._on_lexicon_inventory_changed)
        self.grammar_page = GrammarPage(self.pages)
        self.grammar_page.changed.connect(self._refresh_lexicon)
        # Scripts belong to the Project, so this page doesn't follow the Language picker.
        self.scripts_page = ScriptsPage(self.pages)
        # Orthographies write with the Scripts, and the Lexicon shows their spellings, so both follow Script edits.
        self.scripts_page.changed.connect(self._on_scripts_changed)
        self.scripts_page.open_input_method.connect(self.open_input_method)
        self.orthography_page = OrthographyPage(self.pages)
        self.orthography_page.changed.connect(self._refresh_lexicon)
        # Coining a word in a Text adds an Entry, so the Lexicon follows Text edits.
        self.texts_page = TextsPage(self.pages)
        self.texts_page.changed.connect(self._refresh_lexicon)
        # The Changes on the links into the picked Language. Editing them makes it out of date, and only Recalculating applies them.
        self.sound_changes_page = SoundChangesPage(parent=self.pages)
        self.sound_changes_page.changed.connect(self._update_family_section)
        self.sound_changes_page.recalculate_requested.connect(self.recalculate)
        # The Translator is a sub-project (ADR 0007). Filling a Lexical Gap adds an Entry, and adding Sentences changes a Text.
        self.translator_page = TranslatorPage(self.pages)
        self.translator_page.changed.connect(self._refresh_lexicon)
        self.translator_page.text_requested.connect(self._open_text)
        self.page_widgets = {"overview": self.overview_page, "phonology": self.phonology_page, "phonotactics": self.phonotactics_page, "lexicon": self.lexicon_page,
                             "grammar": self.grammar_page, "scripts": self.scripts_page,
                             "orthographies": self.orthography_page, "texts": self.texts_page,
                             "translator": self.translator_page, "sound_changes": self.sound_changes_page}
        for page in self.page_widgets.values():
            self.pages.addWidget(page)

        self._build_menus()
        self.status_bar = QStatusBar(self)
        self.status_bar.setSizeGripEnabled(False)
        self.setStatusBar(self.status_bar)
        self._build_update_check()
        self._open_page("overview")
        self._update_main_view()

    def _refresh_lexicon(self):
        # The Lexicon page checks Forms against the Phonotactics, so it's redrawn when Entries or rules change.
        # Texts show inflected and spelled Forms, so they follow the same changes.
        if self.project is not None and self.language is not None:
            self.lexicon_page.refresh(self.project, self.language)
            self.texts_page.refresh()

    def _on_scripts_changed(self):
        self.orthography_page.refresh()
        self._refresh_lexicon()

    def _build_sidebar(self, parent: QWidget) -> QWidget:
        sidebar = QWidget(parent)
        sidebar.setObjectName("Sidebar")
        sidebar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        sidebar.setFixedWidth(232)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 18, 14, 14)
        layout.setSpacing(4)

        # First, the app and Project names at the top.
        app_name = label("Wordweaver", None, sidebar)
        app_name.setObjectName("AppName")
        layout.addWidget(app_name)
        self.sidebar_project = label("", "muted", sidebar)
        layout.addWidget(self.sidebar_project)
        layout.addSpacing(18)

        # The sections can be taller than a short window, so they scroll.
        scroll = QScrollArea(sidebar)
        scroll.setObjectName("SidebarScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sections = QWidget(scroll)
        sections.setObjectName("SidebarSections")
        scroll.setWidget(sections)
        column = QVBoxLayout(sections)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        # Never shorter than its rows need, so a section that appears in a full sidebar makes it scroll instead of squashing the rows.
        column.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        layout.addWidget(scroll, 1)
        # Only one page button is checked at a time, across every section.
        self.nav = QButtonGroup(sidebar)
        self.nav.setExclusive(True)
        self.nav_buttons = {}

        # First, the Project section: what every Language shares.
        column.addWidget(label("PROJECT", "section", sections))
        self._add_nav_buttons(column, sections, PROJECT_NAV)
        settings = Button("Project Settings…", "settings", "nav", tooltip="Settings for the whole Project, like the Gloss Language", parent=sections)
        settings.clicked.connect(self.edit_project_settings)
        column.addWidget(settings)
        column.addSpacing(18)

        # Then the Language section, headed by the picker, with a button to add another.
        language_header = QHBoxLayout()
        language_header.addWidget(label("LANGUAGE", "section", sections), 1)
        add = Button(icon="plus", variant="ghost", tooltip="Add Language", parent=sections)
        add.clicked.connect(self.add_language)
        language_header.addWidget(add)
        column.addLayout(language_header)
        self.language_picker = QComboBox(sections)
        self.language_picker.setToolTip("The Language these pages edit")
        self.language_picker.currentIndexChanged.connect(self._on_language_picked)
        column.addWidget(self.language_picker)
        column.addSpacing(4)
        self._add_nav_buttons(column, sections, LANGUAGE_NAV)

        # Last, the Family section, only for a Language with parents or daughters (see `_update_family_section`).
        self.family_section = QWidget(sections)
        family = QVBoxLayout(self.family_section)
        family.setContentsMargins(0, 18, 0, 0)
        family.setSpacing(4)
        family_header = QHBoxLayout()
        family_header.addWidget(label("FAMILY", "section", self.family_section), 1)
        self.family_status = label("Out of date", "badge", self.family_section)
        self.family_status.setProperty("tone", "warning")
        family_header.addWidget(self.family_status)
        family.addLayout(family_header)
        self.family_parents = label("", "muted", self.family_section)
        self.family_parents.setWordWrap(True)
        family.addWidget(self.family_parents)
        self._add_nav_buttons(family, self.family_section, FAMILY_NAV)
        self.stages_button = Button("Intermediate Stages…", "milestone", "nav", parent=self.family_section,
                                    tooltip="Name points between its Changes and see the Lexicon there")
        self.stages_button.clicked.connect(lambda: self.edit_stages())
        family.addWidget(self.stages_button)
        # A parent's daughters, each a button to the Changes into it.
        self.family_daughters = QVBoxLayout()
        self.family_daughters.setSpacing(4)
        family.addLayout(self.family_daughters)
        column.addWidget(self.family_section)
        column.addStretch()

        # Finally, the theme toggle and About at the bottom.
        bottom = QHBoxLayout()
        self.theme_button = Button(variant="ghost", parent=sidebar)
        self.theme_button.setFixedSize(32, 32)
        self.theme_button.clicked.connect(self.toggle_theme)
        bottom.addWidget(self.theme_button)
        about = Button(icon="info", variant="ghost", tooltip="About Wordweaver", parent=sidebar)
        about.clicked.connect(self.open_about)
        bottom.addWidget(about)
        bottom.addStretch()
        layout.addLayout(bottom)
        theme.changed.connect(self._update_theme_button)
        self._update_theme_button()
        return sidebar

    def _add_nav_buttons(self, layout: QVBoxLayout, parent: QWidget, pages: list[tuple[str, str, str]]):
        # One checkable button per page, which opens it.
        for key, text, icon_name in pages:
            button = Button(text, icon_name, "nav", parent=parent)
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, k=key: self._open_page(k))
            self.nav.addButton(button)
            self.nav_buttons[key] = button
            layout.addWidget(button)

    def _update_family_section(self):
        """Show the Family section for a Language with parents or daughters, with whether it's out of date."""
        project, language = self.project, self.language
        descents = project.descents if project is not None else None
        links = descents.links_into(language) if descents is not None and language is not None else []
        daughters = descents.daughters(language) if descents is not None and language is not None else []
        self.family_section.setVisible(bool(links or daughters))
        self.menu_actions["sound_changes"].setEnabled(bool(links))
        for widget in (self.nav_buttons["sound_changes"], self.stages_button):
            widget.setVisible(bool(links))
        if descents is not None and language is not None and links:
            self.family_parents.setText("Descends from " + ", ".join(descents.parent_of(link).name for link in links))
            out_of_date = descents.out_of_date_links(language)
            self.family_status.setVisible(bool(out_of_date))
            self.family_status.setToolTip("Changed since it was last Recalculated: " + ", ".join(descents.parent_of(link).name for link in out_of_date))
        else:
            self.family_parents.setText("")
            self.family_status.setVisible(False)
        self.family_parents.setVisible(bool(links))
        # A parent's daughters each get a button to the Changes into them, which switches to that daughter.
        while self.family_daughters.count():
            item = self.family_daughters.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                # Hide it now, since it's only deleted once control gets back to the event loop.
                widget.hide()
                widget.deleteLater()
        for daughter in daughters:
            button = Button(f"Changes into {daughter.name}", "git-branch", "nav", parent=self.family_section,
                            tooltip=f"Edit the Sound Changes into {daughter.name}, which switches to it")
            button.clicked.connect(lambda _checked=False, d=daughter: self.edit_sound_changes(d))
            self.family_daughters.addWidget(button)
        # The Sound Changes page has nothing to show for a Language without parents, so go back to the Overview.
        if not links and self.pages.currentWidget() is self.sound_changes_page:
            self._open_page("overview")

    def _build_menus(self):
        self.logger.debug("Creating menubar and actions")
        menubar = self.menuBar()
        # QMainWindow makes a menu bar the first time you ask, so this is never None.
        assert menubar is not None
        self.menu_actions = {}

        # Each entry is the key, label, icon, shortcut, and slot. None makes a separator.
        self.file_menu = QMenu("&File", self)
        for entry in (
            ("new", "&New Project", "file-plus", "Ctrl+N", self.new_project),
            ("open", "&Open Project", "folder-open", "Ctrl+O", self.open_project),
            ("close", "&Close Project", "x", "Ctrl+W", self.close_project),
            None,
            ("save", "&Save Project", "save", "Ctrl+S", self.save),
            ("save_as", "S&ave Project As", "save-all", "Ctrl+Shift+S", self.save_as),
            ("compact", "Co&mpact Project File", None, "", self.compact),
            ("export_csv", "&Export Lexicon to CSV…", None, "", self.export_lexicon_csv),
            ("export_lift", "Export Lexicon to &LIFT…", None, "", self.export_lexicon_lift),
            ("export_dictionary", "Export &Dictionary as PDF…", None, "", self.export_dictionary_pdf),
            ("export_grammar_sketch", "Export &Grammar Sketch as PDF…", None, "", self.export_grammar_sketch_pdf),
            ("seed", "Seed from &Concept List…", None, "", self.seed_from_concept_list),
            ("settings", "Project Se&ttings…", None, "", self.edit_project_settings),
            None,
            ("exit", "&Exit", "log-out", "Alt+F4", self.close),
        ):
            if entry is None:
                self.file_menu.addSeparator()
            else:
                self.menu_actions[entry[0]] = self._action(self.file_menu, *entry[1:])
        menubar.addMenu(self.file_menu)

        self.edit_menu = QMenu("&Edit", self)
        self.menu_actions["copy"] = self._action(self.edit_menu, "&Copy Phoneme Inventory", "copy", "Ctrl+Shift+C", self.copy)
        self.menu_actions["paste"] = self._action(self.edit_menu, "&Paste", "clipboard-paste", "Ctrl+V", self.paste)
        # TODO: implement undo and redo
        menubar.addMenu(self.edit_menu)

        self.view_menu = QMenu("&View", self)
        for number, (key, text, icon_name) in enumerate(NAV, start=1):
            self.menu_actions[key] = self._action(self.view_menu, f"&{text}", icon_name, nav_shortcut(number), lambda _=False, k=key: self._open_page(k))
        self.view_menu.addSeparator()
        self.menu_actions["theme"] = self._action(self.view_menu, "Toggle &Dark Mode", "moon", "Ctrl+Shift+L", self.toggle_theme)
        menubar.addMenu(self.view_menu)

        self.help_menu = QMenu("&Help", self)
        self.menu_actions["check_updates"] = self._action(self.help_menu, "Check for &Updates", "refresh-cw", "", self.check_for_updates)
        automatic = self._action(self.help_menu, "Check for Updates &Automatically", None, "", self._set_automatic_updates)
        automatic.setCheckable(True)
        automatic.setChecked(update_settings.enabled)
        self.menu_actions["auto_updates"] = automatic
        # This one is only there when this copy of the app can update itself (see _use_updater).
        install = self._action(self.help_menu, "&Install Updates Automatically", None, "", self._set_install_updates)
        install.setCheckable(True)
        install.setChecked(update_settings.install)
        self.menu_actions["install_updates"] = install
        pre_releases = self._action(self.help_menu, "Include &Pre-releases", None, "", self._set_pre_releases)
        pre_releases.setCheckable(True)
        pre_releases.setChecked(update_settings.pre_releases)
        self.menu_actions["pre_releases"] = pre_releases
        self.help_menu.addSeparator()
        self.menu_actions["about"] = self._action(self.help_menu, "A&bout", "info", "F1", self.open_about)
        menubar.addMenu(self.help_menu)

    def _action(self, menu: QMenu, text: str, icon_name: str | None, shortcut: str, slot):
        action = menu.addAction(text)
        assert action is not None
        if icon_name is not None:
            bind_icon(action, icon_name, "muted", size=16)
        action.setShortcut(shortcut)
        action.triggered.connect(slot)
        return action

    def _update_main_view(self):
        # First, turn the menu actions on or off for whether a Project is open.
        has_project = self.project is not None
        for key in ("close", "save", "save_as", "compact", "export_csv", "export_lift", "export_dictionary", "export_grammar_sketch", "seed", "settings", "copy", "overview", "phonology", "phonotactics", "lexicon", "grammar", "scripts", "orthographies", "texts", "translator"):
            self.menu_actions[key].setEnabled(has_project)
        # Qt's clipboard works everywhere Qt does. pyperclip needed xclip, xsel or wl-clipboard on Linux, and raised without them.
        clipboard = QGuiApplication.clipboard()
        self.menu_actions["paste"].setEnabled(has_project and clipboard is not None and clipboard.text() != "")
        # Then show the welcome page or the workspace.
        if not has_project:
            self.language = None
            self._update_family_section()
            self.root.setCurrentWidget(self.welcome)
            self.setWindowTitle("Wordweaver")
            return
        self.root.setCurrentWidget(self.workspace)
        self._update_project_view()

    def _update_project_view(self):
        if self.project is None:
            self.language = None
            return
        self.setWindowTitle(f"{self.project.name} - Wordweaver")
        self.sidebar_project.setText(self.project.name)
        # First, make sure there's a Language to edit, and that the picked one is still in the Project.
        if not self.project.languages:
            self.project.add_language(self.project.name)
        if self.language not in self.project.languages:
            self.language = self.project.languages[0]
        # Now refill the picker without its signal firing halfway through.
        self.language_picker.blockSignals(True)
        self.language_picker.clear()
        for language in self.project.languages:
            self.language_picker.addItem(language.name, language.id)
        self.language_picker.setCurrentIndex(self.project.languages.index(self.language))
        self.language_picker.blockSignals(False)
        # Finally, refresh the pages for the picked Language.
        self.overview_page.refresh(self.project, self.language)
        self.phonology_page.set_language(self.language)
        self.phonotactics_page.set_language(self.language)
        self.lexicon_page.refresh(self.project, self.language)
        self.grammar_page.set_language(self.language, self.project)
        # The Scripts page only starts over when a different Project opens, so switching Language keeps the picked Script.
        if self.scripts_page.project is not self.project:
            self.scripts_page.set_project(self.project)
        self.orthography_page.set_language(self.project, self.language)
        self.texts_page.set_language(self.project, self.language)
        self.translator_page.set_language(self.project, self.language)
        self.sound_changes_page.set_language(self.project, self.language)
        self._update_family_section()

    def _open_page(self, key: str, language: Language | None = None):
        # Switch Language first if a card asked for a different one.
        if language is not None and language is not self.language:
            self.language = language
            self._update_project_view()
        # The Overview shows which daughters are out of date, which edits on the other pages can change.
        elif key == "overview" and self.project is not None:
            self.overview_page.refresh(self.project, self.language)
        # Seeding and drawing Logograms on the Orthographies page adds Graphemes and Glyphs to a Script, so the Scripts page catches up.
        if key == "scripts":
            self.scripts_page.refresh()
        self.pages.setCurrentWidget(self.page_widgets[key])
        self.nav_buttons[key].setChecked(True)

    def _open_text(self, text: Text):
        # Show a Text on the Texts page, like one the Translator just added Sentences to.
        self._open_page("texts")
        self.texts_page.list_card.pick(text)

    def open_input_method(self, language: Language, orthography: Orthography):
        """Go to a logography's input method on the Orthographies page, switching to its Language."""
        self._open_page("orthographies", language)
        self.orthography_page.show_input_method(orthography)

    def _on_language_picked(self, index: int):
        if self.project is None or index < 0:
            return
        self.language = self.project.languages[index]
        self._update_project_view()

    def _on_kind_changed(self, language: Language, kind: LanguageKind):
        language.kind = kind

    def _on_inventory_changed(self):
        # The Overview cards show the inventory, so keep them current.
        if self.project is not None:
            self.overview_page.refresh(self.project, self.language)
        # Phoneme Classes feed the Syllable Structures, so the Lexicon's Form checks can change too.
        self._refresh_lexicon()

    def _on_lexicon_inventory_changed(self):
        # The Lexicon added a Phoneme, so the Phonology page needs redrawing as well as the cards.
        self.phonology_page.refresh()
        self._on_inventory_changed()

    def _update_theme_button(self):
        # Show the mode you'd switch to, like most apps do.
        dark = theme.is_dark
        self.theme_button.setIcon(make_icon("sun" if dark else "moon"))
        self.theme_button.setToolTip("Switch to light mode" if dark else "Switch to dark mode")

    def toggle_theme(self):
        theme.toggle(QApplication.instance())

    def add_language(self):
        if self.project is None:
            return
        name, ok = QInputDialog.getText(self, "Add Language", "Enter a name for the new Language:")
        if ok and name:
            self.language = self.project.add_language(name)
            self._update_project_view()
            self.logger.info(f"Added Language: {name}")

    def add_daughter(self, parent: Language | None = None):
        parent = parent or self.language
        if self.project is None or parent is None:
            return
        name, ok = QInputDialog.getText(self, "Add Daughter Language", f"Enter a name for the new Language that descends from {parent.name}:")
        if ok and name:
            self.language = self.project.add_daughter(parent, name)
            self._update_project_view()
            self.logger.info(f"Added Language {name}, descending from {parent.name}")

    def add_parent(self, daughter: Language | None = None):
        daughter = daughter or self.language
        if self.project is None or daughter is None:
            return
        choices = self.project.descents.possible_parents(daughter)
        if not choices:
            QMessageBox.information(self, "No Parent to Add", f"Every other Language already descends from {daughter.name}, or is already its parent.")
            return
        name, ok = QInputDialog.getItem(self, "Add Parent Language", f"Pick a Language that {daughter.name} descends from:", [c.name for c in choices], 0, False)
        if ok:
            # Names don't have to be unique, so two with the same name give the first one.
            self.project.descents.link(choices[[c.name for c in choices].index(name)], daughter)
            self._update_project_view()

    def recalculate(self, daughter: Language | None = None):
        daughter = daughter or self.language
        if self.project is None or daughter is None:
            return
        report = self.project.recalculate(daughter)
        self._update_project_view()
        message = report_summary(daughter, report)
        self.status_bar.showMessage(message, 8000)
        self.logger.info(message)
        # Show what changed, without waiting on it, so you can look at the Lexicon next to it.
        if not report.is_empty:
            self.report_dialog = RecalculationReportDialog(daughter, report, self)
            self.report_dialog.open()
        if report.problems:
            self._show_change_problems(daughter, report.problems)

    def _show_change_problems(self, daughter: Language, problems):
        # Say which Forms a Change had to skip, like ones it couldn't split into syllables, instead of skipping them quietly.
        count = len(problems)
        box = QMessageBox(QMessageBox.Icon.Warning, "Some Changes Skipped Forms",
                          f"{count} {'time' if count == 1 else 'times'}, a Sound Change into {daughter.name} couldn't run on a Form, so it was left "
                          "as the Changes before it made it. The details say which.", QMessageBox.StandardButton.Ok, self)
        box.setDetailedText("\n".join(problem.message for problem in problems))
        for problem in problems:
            self.logger.warning(problem.message)
        # It doesn't block, so the Lexicon can still be looked at with it open.
        self.change_problems = box
        box.open()

    def edit_sound_changes(self, daughter: Language | None = None):
        # The Sound Changes are a page now, so this switches to the daughter and opens it.
        daughter = daughter or self.language
        if self.project is None or daughter is None or not self.project.descents.links_into(daughter):
            return
        self._open_page("sound_changes", daughter)

    def edit_stages(self, daughter: Language | None = None):
        daughter = daughter or self.language
        if self.project is None or daughter is None or not self.project.descents.links_into(daughter):
            return
        dialog = StagesDialog(self.project, daughter, self)
        dialog.exec()
        for language in dialog.promoted:
            parent = self.project.descents.parents(language)
            message = (f"Promoted {language.name} to a Language between {parent[0].name if parent else 'its parent'} and {daughter.name}. "
                       f"Recalculate {daughter.name}: its Forms come out the same.")
            self.status_bar.showMessage(message, 8000)
            self.logger.info(message)
        dialog.deleteLater()
        self._update_project_view()

    def detach(self, daughter: Language | None = None):
        # Ask first, since it can't be undone, and say what it'll do.
        daughter = daughter or self.language
        if self.project is None or daughter is None or not self.project.descents.links_into(daughter):
            return
        dialog = DetachDialog(self.project, daughter, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        descent = dialog.descent
        dialog.deleteLater()
        if not accepted or descent is None:
            return
        parent = self.project.descents.parent_of(descent)
        report = self.project.descents.detach(descent)
        message = f"Detached {daughter.name} from {parent.name}: {len(report.ordinary)} inherited " + ("Entry is" if len(report.ordinary) == 1 else "Entries are") + " ordinary now."
        self.status_bar.showMessage(message, 8000)
        self.logger.info(message)
        self._update_project_view()

    def add_shared_ancestor(self, parent: Language | None = None):
        # Show the suggested shared ancestor for some of a Language's daughters, and only add it once the user accepts.
        parent = parent or self.language
        if self.project is None or parent is None or not self.project.shared_ancestors(parent):
            return
        dialog = SharedAncestorDialog(self.project, parent, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        suggestion, name = dialog.suggestion, dialog.name
        dialog.deleteLater()
        if not accepted or suggestion is None or not name:
            return
        try:
            ancestor = self.project.add_shared_ancestor(suggestion, name)
        except ValueError as e:
            QMessageBox.warning(self, "Shared Ancestor", f"Couldn't add {name}: {e}")
            return
        daughters = [self.project.descents.daughter_of(link).name for link in suggestion.links]
        message = (f"Added {ancestor.name} between {parent.name} and {', '.join(daughters)}. "
                   f"Recalculate {'them' if len(daughters) > 1 else daughters[0]}: their Forms come out the same.")
        self.status_bar.showMessage(message, 8000)
        self.logger.info(message)
        self._update_project_view()

    def rename_language(self, language: Language | None = None):
        language = language or self.language
        if language is None:
            return
        name, ok = QInputDialog.getText(self, "Rename Language", "Enter a new name for the Language:", text=language.name)
        if ok and name:
            language.name = name
            self._update_project_view()

    def edit_language_details(self, language: Language | None = None):
        language = language or self.language
        if language is None:
            return
        if LanguageDetailsDialog(language, self).exec() == QDialog.DialogCode.Accepted:
            self._update_project_view()

    def remove_language(self, language: Language | None = None):
        language = language or self.language
        if self.project is None or language is None:
            return
        if len(self.project.languages) == 1:
            QMessageBox.information(self, "Can't Remove Language", "A Project needs at least one Language.")
            return
        answer = QMessageBox.question(self, "Remove Language", f"Remove {language.name} and everything in it?")
        if answer == QMessageBox.StandardButton.Yes:
            self.project.remove_language(language)
            self.logger.info(f"Removed Language: {language.name}")
            if language is self.language:
                self.language = None
            self._update_project_view()

    def rename_project(self):
        if self.project is None:
            return
        name, ok = QInputDialog.getText(self, "Rename Project", "Enter a new name for the Project:", text=self.project.name)
        if ok and name:
            self.project.name = name
            self._update_project_view()

    def new_project(self):
        # If there is an unsaved project, then prompt the user to save it
        if not self.prompt_save():
            return
        # Prompt the user for a project name
        name, ok = QInputDialog.getText(self,
                                        "New Project",
                                        "Enter a name for the new project:",
                                        text="Untitled Project")
        if ok and name:
            try:
                self.project = Project.load(Path(__file__).parent.joinpath(Path("default.wwproj")).absolute())
            except (FileNotFoundError, ProjectFileError) as e:
                self.logger.warning(f"Couldn't load the default project ({e}); creating new empty project.")
                self.project = Project(name)
            self.project.name = name
            self.project.file = None
            self._open_page("overview")
            self._update_main_view()
            self.logger.info(f"Created new project: {name}")

    def open_project(self):
        # If there is an unsaved project, then prompt the user to save it
        if self.project is not None:
            if not self.prompt_save():
                return
        # Ask for a file and load it
        dialog = QFileDialog(self)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        dialog.setNameFilters(("Wordweaver Project (*.wwproj)", "All Files (*)"))
        if dialog.exec() == QFileDialog.DialogCode.Accepted:
            project = self._load_project(dialog.selectedFiles()[0])
            if project is not None:
                self._show_project(project)

    def open_project_file(self, file: str):
        """Open a Project file the system handed to the running app, like one double-clicked in Finder on macOS."""
        # A dialog may be editing the open Project, so wait until it's closed.
        if QApplication.activeModalWidget() is not None:
            if self._file_after_dialog is None:
                QTimer.singleShot(250, self._open_waiting_file)
            self._file_after_dialog = file
            return
        self.raise_()
        self.activateWindow()
        if self.project is not None and self.project.file is not None and _same_file(self.project.file, file):
            return
        # Load it before asking about unsaved changes, so a file that can't be opened doesn't ask.
        project = self._load_project(file)
        if project is not None and self.prompt_save():
            self._show_project(project)

    def _open_waiting_file(self):
        file, self._file_after_dialog = self._file_after_dialog, None
        if file is not None:
            self.open_project_file(file)

    def _load_project(self, file: str) -> Project | None:
        # Load a Project, or say why it can't be opened.
        try:
            return Project.load(file)
        except (OSError, ProjectFileError) as e:
            self.logger.warning(f"Couldn't open project: {e}")
            self.show_open_error(open_error_text(file, e))
            return None

    def _show_project(self, project: Project):
        self.project = project
        self.language = None
        self._open_page("overview")
        self._update_main_view()
        self.logger.info(f"Opened project: {project.name}")

    def show_open_error(self, message: str):
        """Say why a Project file couldn't be opened, without blocking, so the app still starts behind it."""
        box = QMessageBox(QMessageBox.Icon.Warning, "Couldn't Open Project", message, QMessageBox.StandardButton.Ok, self)
        # Show a file name as it is, even if it looks like HTML.
        box.setTextFormat(Qt.TextFormat.PlainText)
        self.open_error_box = box
        box.open()

    def close_project(self):
        # If there is an unsaved project, then prompt the user to save it
        if self.project is not None:
            if not self.prompt_save():
                return
        self.project = None
        self._update_main_view()
        self.logger.info("Closed current project")

    def prompt_save(self) -> bool:
        if self.project is None or not self.project.is_dirty:
            return True
        answer = QMessageBox.warning(
            self,
            "Unsaved Changes",
            f"\"{self.project.name}\" has unsaved changes.",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Discard:
            return True
        try:
            self.save()
        except (OSError, ValueError) as e:
            self.logger.warning(f"Couldn't save project: {e}")
            QMessageBox.warning(self, "Couldn't Save Project", str(e))
            return False
        return not self.project.is_dirty

    def save(self):
        # See if the project has a file associated with it
        if self.project is not None:
            if self.project.file is not None:
                self.project.save()
                self.status_bar.showMessage(f"Saved to {self.project.file}", 4000)
                self.logger.info(f"Saved project \"{self.project.name}\" to {self.project.file}")
            else:
                # if it doesn't, use the save as dialog.
                self.save_as()

    def compact(self):
        # Compacting writes the whole Project to its file, so a Project without a file needs Save As first.
        if self.project is None:
            return
        if self.project.file is None:
            self.save_as()
            return
        try:
            self.project.compact()
        except OSError as e:
            self.logger.warning(f"Couldn't compact project: {e}")
            QMessageBox.warning(self, "Couldn't Compact Project", str(e))
            return
        self.status_bar.showMessage(f"Compacted {self.project.file}", 4000)
        self.logger.info(f"Compacted project \"{self.project.name}\" at {self.project.file}")

    def save_as(self):
        # Ask the user for a file name to save the project to
        dialog = QFileDialog(self)
        dialog.selectFile(f"{self.project.name}.wwproj" if self.project is not None else "Untitled Project.wwproj")
        dialog.setFileMode(QFileDialog.FileMode.AnyFile)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix("wwproj")
        dialog.setNameFilters(("Wordweaver Project (*.wwproj)", "All Files (*)"))
        if dialog.exec() == QFileDialog.DialogCode.Accepted and self.project is not None:
            self.project.file = dialog.selectedFiles()[0]
            self.project.save()
            self.status_bar.showMessage(f"Saved to {self.project.file}", 4000)
            self.logger.info(f"Saved project \"{self.project.name}\" to {self.project.file} and updated project file location.")

    def _ask_export_file(self, file_name: str, suffix: str, name_filter: str) -> str | None:
        # Ask where to save an export, starting from `file_name`. None means the user cancelled.
        dialog = QFileDialog(self)
        dialog.selectFile(file_name)
        dialog.setFileMode(QFileDialog.FileMode.AnyFile)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix(suffix)
        dialog.setNameFilters((name_filter, "All Files (*)"))
        if dialog.exec() != QFileDialog.DialogCode.Accepted:
            return None
        return dialog.selectedFiles()[0]

    def export_lexicon_csv(self):
        if self.project is None or self.language is None:
            return
        # Ask where to save the current Language's Lexicon.
        file = self._ask_export_file(f"{self.language.name} Lexicon.csv", "csv", "CSV File (*.csv)")
        if file is None:
            return
        # The text already starts with a byte order mark, so plain UTF-8 keeps it, and newline="" keeps the CSV's line endings.
        try:
            with open(file, "w", encoding="utf-8", newline="") as f:
                f.write(self.project.export_lexicon_csv(self.language))
        except OSError as e:
            QMessageBox.warning(self, "Couldn't Export Lexicon", str(e))
            return
        self.status_bar.showMessage(f"Exported the Lexicon to {file}", 4000)
        self.logger.info(f"Exported the Lexicon of \"{self.language.name}\" to {file}")

    def export_lexicon_lift(self):
        if self.project is None or self.language is None:
            return
        # Ask where to save the current Language's Lexicon, for SIL FieldWorks and other LIFT tools.
        file = self._ask_export_file(f"{self.language.name}.lift", "lift", "LIFT Lexicon (*.lift)")
        if file is None:
            return
        try:
            export_lift(self.project, self.language, file)
        except OSError as e:
            QMessageBox.warning(self, "Couldn't Export Lexicon", str(e))
            return
        self.status_bar.showMessage(f"Exported the Lexicon to {file}", 4000)
        self.logger.info(f"Exported the Lexicon of \"{self.language.name}\" to {file} as LIFT")

    def export_dictionary_pdf(self):
        if self.project is None or self.language is None:
            return
        # The dialog asks for the title page's description, then where to save the PDF.
        dialog = ExportDictionaryDialog(self.project, self.language, self)
        dialog.exec()
        if dialog.file is None:
            return
        self.status_bar.showMessage(f"Exported the dictionary to {dialog.file}", 4000)
        self.logger.info(f"Exported the dictionary of \"{self.language.name}\" to {dialog.file}")

    def export_grammar_sketch_pdf(self):
        if self.project is None or self.language is None:
            return
        # The dialog asks which sections to include and their notes, then where to save the PDF.
        dialog = ExportGrammarSketchDialog(self.project, self.language, self)
        dialog.exec()
        if dialog.file is None:
            return
        self.status_bar.showMessage(f"Exported the Grammar Sketch to {dialog.file}", 4000)
        self.logger.info(f"Exported the Grammar Sketch of \"{self.language.name}\" to {dialog.file}")

    def seed_from_concept_list(self):
        # The Lexicon page has the same action as a button, so this opens the page and seeds from there.
        if self.project is None or self.language is None:
            return
        self._open_page("lexicon")
        self.lexicon_page.refresh(self.project, self.language)
        self.lexicon_page.seed_from_concept_list()

    def edit_project_settings(self):
        if self.project is None:
            return
        if ProjectSettings(self.project, parent=self).exec() == QDialog.DialogCode.Accepted:
            self.logger.info(f"Set the Gloss Language of \"{self.project.name}\" to {self.project.gloss_language}")

    def open_about(self):
        if not hasattr(self, "about_window"):
            self.about_window = About(self)
            self.logger.debug("Created about window")
        self.about_window.show()
        self.about_window.activateWindow()
        self.about_window.closeEvent = self._close_about_window

    def _build_update_check(self):
        # The update check (ADR 0012). The window never checks by itself: main() starts the startup check, so tests that build
        # the window never reach the network. Tests swap `release_source` for a fake.
        self.release_source: ReleaseSource = GitHubReleases(VERSION)
        self.update_checker = UpdateChecker(self)
        self.update_checker.finished.connect(self._update_checked)
        self._report_update_check = False
        # A newer version's notice stays in the status bar's right corner. Clicking it offers to install it, or opens the release page.
        self.update_notice = Button("A new version is available", "download", "ghost", "", self.status_bar, icon_size=16)
        self.update_notice.clicked.connect(self._open_update)
        self.update_notice.hide()
        # The newer version that was found, if one was.
        self._update: UpdateAvailable | None = None
        # Whether the user chose to lose their changes for an update, so closing the window doesn't ask again.
        self._discard_for_update = False
        self._closing_for_update = False
        self.status_bar.addPermanentWidget(self.update_notice)
        # What installs updates (ADR 0014), or None when this copy can't, like one run from source.
        self.updater: Updater | None = None
        self._use_updater(make_updater(self._can_quit_for_update, self))

    def _use_updater(self, updater: Updater | None):
        self.updater = updater
        self.menu_actions["install_updates"].setVisible(updater is not None)
        if updater is not None:
            updater.skipped.connect(self._skip_update)
            updater.waiting.connect(self._update_waiting)
            updater.ready.connect(self._update_ready)
            updater.install_changed.connect(self._set_install_updates)
            updater.failed.connect(self._update_failed)
            updater.quit_requested.connect(self._close_for_update)

    def check_for_updates_on_startup(self):
        """Check quietly for a newer version, if it's turned on and it's been a day. Only a newer version shows anything."""
        now = datetime.now(timezone.utc)
        if not update_settings.enabled or not check_due(update_settings.last_checked, now):
            return
        if self.update_checker.start(self.release_source, VERSION, update_settings.pre_releases):
            update_settings.last_checked = now
            self.logger.info("Checking GitHub for a newer version")

    def check_for_updates(self):
        """Help > Check for Updates: check now, and always say what was found."""
        self._report_update_check = True
        if self.update_checker.start(self.release_source, VERSION, update_settings.pre_releases):
            update_settings.last_checked = datetime.now(timezone.utc)
        self.status_bar.showMessage("Checking for updates…", 4000)

    def _set_automatic_updates(self, on: bool):
        update_settings.enabled = on

    def _set_install_updates(self, on: bool):
        update_settings.install = on
        self.menu_actions["install_updates"].setChecked(on)

    def _set_pre_releases(self, on: bool):
        update_settings.pre_releases = on

    def _update_checked(self, result: UpdateResult):
        report, self._report_update_check = self._report_update_check, False
        if isinstance(result, CheckFailed):
            self.logger.info(f"Couldn't check for updates: {result.reason}")
        if isinstance(result, UpdateAvailable) and (report or result.version != update_settings.skipped):
            self._update = result
            updater = self._updater_for(result)
            self.update_notice.setText(f"Wordweaver {result.version} is available")
            self.update_notice.setToolTip("See what's new and install it" if updater is not None else "Open the release page to download it")
            self.update_notice.show()
            if updater is not None:
                self.status_bar.clearMessage()
                updater.offer(result, asked=report, automatic=update_settings.install and not report)
                return
        if not report:
            return
        self.status_bar.clearMessage()
        box = QMessageBox(self)
        box.setWindowTitle("Check for Updates")
        if isinstance(result, UpdateAvailable):
            box.setIcon(QMessageBox.Icon.Information)
            box.setText(f"Wordweaver {result.version} is available. You have {VERSION}.")
            download = box.addButton("Open Release Page", QMessageBox.ButtonRole.AcceptRole)
            box.addButton(QMessageBox.StandardButton.Close)
            box.exec()
            if box.clickedButton() is download:
                self._open_update_page()
        elif isinstance(result, CheckFailed):
            box.setIcon(QMessageBox.Icon.Warning)
            box.setText(f"Couldn't check for updates. {result.reason}")
            box.exec()
        else:
            box.setIcon(QMessageBox.Icon.Information)
            box.setText(f"You're on the latest version, {VERSION}.")
            box.exec()

    def _updater_for(self, update: UpdateAvailable) -> Updater | None:
        """What can install `update`, or None if it has to be downloaded from its page."""
        return self.updater if self.updater is not None and self.updater.can_install(update) else None

    def _open_update(self):
        if self._update is None:
            return
        updater = self._updater_for(self._update)
        if updater is not None:
            updater.offer(self._update, asked=True, automatic=False)
        else:
            self._open_update_page()

    def _open_update_page(self):
        if self._update is not None:
            web_open(self._update.html_url)

    def _skip_update(self, version: str):
        update_settings.skipped = version
        self.update_notice.hide()

    def _update_waiting(self, version: str):
        self.update_notice.setText(f"Wordweaver {version} installs when you quit")
        self.update_notice.setToolTip("It's downloaded. Quit Wordweaver to install it")
        self.update_notice.show()

    def _update_ready(self, version: str):
        self._update_waiting(version)
        box = QMessageBox(self)
        box.setWindowTitle("Update Wordweaver")
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(f"Wordweaver {version} is ready to install.")
        box.setInformativeText("Restart now, or keep working and it installs when you quit.")
        restart = box.addButton("Restart Now", QMessageBox.ButtonRole.AcceptRole)
        # The default, so typing when this comes up doesn't close the app.
        box.setDefaultButton(box.addButton("When I Quit", QMessageBox.ButtonRole.RejectRole))
        box.exec()
        if box.clickedButton() is restart and self.updater is not None:
            self.updater.install_now()

    def _update_failed(self, reason: str, asked: bool):
        self.logger.warning(f"Couldn't install the update: {reason}")
        if not asked:
            return
        box = QMessageBox(self)
        box.setWindowTitle("Update Wordweaver")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(f"Couldn't install the update. {reason}")
        box.setInformativeText("You can download it yourself from the release page.")
        page = box.addButton("Open Release Page", QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton() is page:
            self._open_update_page()

    def _can_quit_for_update(self) -> bool:
        can_quit = self.prompt_save()
        # Still unsaved, so they picked Discard.
        self._discard_for_update = can_quit and self.project is not None and self.project.is_dirty
        return can_quit

    def _close_for_update(self):
        # _can_quit_for_update has asked about unsaved changes. Windows may have taken a while to start the installer since then,
        # so closeEvent asks about any newer ones, unless they picked Discard.
        self._closing_for_update = True
        self.close()

    def copy(self):
        # Copy the current Language's Phoneme Inventory.
        self.phonology_page.copy()
        self.status_bar.showMessage("Copied the Phoneme Inventory", 3000)

    def paste(self):
        # TODO: paste a Phoneme Inventory copied with Copy. Until then Paste does nothing (see CHANGELOG.md's known limitations).
        pass

    def undo(self):
        pass

    def redo(self):
        pass

    def _close_about_window(self, a0: QCloseEvent | None) -> None:
        delattr(self, "about_window")
        return super().closeEvent(a0)

    def closeEvent(self, a0: QCloseEvent | None) -> None:
        # If there is an unsaved project, then prompt the user to save it, unless they've just discarded it for an update.
        discarded = self._closing_for_update and self._discard_for_update
        self._closing_for_update = False
        if self.project is not None:
            if not discarded and not self.prompt_save():
                if a0 is not None:
                    a0.ignore()
                return
            # Save the window metadata for later
            with open(user_cache_path("Wordweaver", False, ensure_exists=True).joinpath(Path(".editor")), "w", encoding="utf-8") as f_out:
                f_out.write(f"{self.project.file}")
            self.logger.info("Saved project file location to cache file.")
        else:
            # Remove the cache file if there is no project
            if user_cache_path("Wordweaver", False).joinpath(Path(".editor")).exists():
                self.logger.info("Removing cache file.")
                user_cache_path("Wordweaver", False).joinpath(Path(".editor")).unlink()
        # A thread still analyzing text for the Translator would crash the app if it were deleted while running.
        self.translator_page.wait()
        self.update_checker.wait()
        # Last, since this can start the new version, which opens the Project saved above.
        if self.updater is not None:
            self.updater.finish()
        return super().closeEvent(a0)

class WordweaverApplication(QApplication):
    """The app, which on macOS is also told about the Project files you double-click in Finder. Windows and Linux pass them as arguments."""

    def __init__(self, argv: list[str]):
        super().__init__(argv)
        # A file that came before there was a window to open it.
        self.waiting_file: str | None = None
        # Opens a file in the window, once there is one.
        self.open_file: Callable[[str], None] | None = None

    def event(self, a0: QEvent | None) -> bool:
        if a0 is None or a0.type() != QEvent.Type.FileOpen:
            return super().event(a0)
        # It's a QFileOpenEvent, which the stubs don't know from its type.
        file = a0.file()  # pyright: ignore[reportAttributeAccessIssue]
        if not file:
            return False
        if self.open_file is None:
            self.waiting_file = file
        else:
            self.open_file(file)
        return True

def _same_file(first: str | Path, second: str | Path) -> bool:
    try:
        return os.path.samefile(first, second)
    except OSError:
        return False

def parse_arguments(argv: list[str] | None=None) -> argparse.Namespace:
    # Without abbreviations, since `--self-test` is looked for by its whole name at the top of this file.
    parser = argparse.ArgumentParser(description="Wordweaver: A complete toolbox for all things conlang.", allow_abbrev=False)
    parser.add_argument("-v", "--verbose", action="store", help="Enable verbose logging", default="WARNING", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
    parser.add_argument("--self-test", action="store_true", help="Check that this copy of Wordweaver has everything it needs, without opening a window, and exit with 0 or 1")
    parser.add_argument("project", nargs="?", help="A Project file (.wwproj) to open instead of the last one you had open")
    return parser.parse_args(argv)

def _last_project_file() -> str | None:
    # closeEvent leaves the open Project's file name here.
    cache = user_cache_path("Wordweaver", False).joinpath(".editor")
    try:
        # Version 0.1.0 and before used the system's encoding, so a name from one may come out wrong, and then its file isn't found.
        return cache.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None

def startup_project(file: str | None) -> tuple[Project | None, str | None]:
    """The Project to start with, and a message for the user if `file` couldn't be opened.

    That's the Project in `file`, or the last one that was open if there's no `file` or it can't be opened.
    """
    logger = logging.getLogger(__name__)
    error = None
    if file is not None:
        path = os.path.abspath(file)
        try:
            return Project.load(path), None
        except (OSError, ProjectFileError) as e:
            logger.warning(f"Couldn't open project: {e}")
            error = open_error_text(path, e)
    last = _last_project_file()
    if last is None:
        return None, error
    # Old pre-v1 project files can't be opened anymore, so those fail here too.
    try:
        project = Project.load(last)
        logger.info("Successfully loaded project from cache file.")
        return project, error
    except (OSError, ProjectFileError) as e:
        logger.info(f"Failed to load project from cache file: {e}")
        return None, error

def main():
    # Parse command line arguments
    args = parse_arguments()
    if args.self_test:
        # Only the `wordweaver` command gets here. Everything is already imported, and the self test needs a process where it isn't.
        import subprocess
        sys.exit(subprocess.call([sys.executable, __file__, "--self-test"]))
    # Setup logging defaults
    logging.basicConfig(filename=user_log_path("Wordweaver", False, ensure_exists=True).joinpath(Path("wordweaver.log")), encoding="utf-8", level=args.verbose, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    logger = logging.getLogger(__name__)
    basedir = Path(__file__).parent
    # Set the application ID for Windows
    try:
        from ctypes import windll  # pyright: ignore[reportAttributeAccessIssue]  ctypes only has windll on Windows.
        logger.debug("Setting application ID for Windows")
        myappid = 'com.prestonhager.wordweaver'
        windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
    except ImportError:
        pass
    # Create an application and run it
    logger.debug("Create application")
    if "QT_QPA_FONTDIR" not in os.environ and sys.platform == "win32":
        windows_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        if windows_fonts.is_dir():
            os.environ["QT_QPA_FONTDIR"] = str(windows_fonts)
    app = WordweaverApplication(sys.argv)
    icon = QIcon()
    icon.addFile(str(basedir.joinpath(Path("icons/wordweaver.ico")).absolute()))
    app.setWindowIcon(icon)
    # Apply the theme before building any widgets, so their icons get the right colors.
    theme.apply(app)
    theme.follow_system(app)
    if sys.platform == "darwin":
        # Double-clicking a Project in Finder starts the app, then sends the file, so take it before opening the last Project instead.
        app.processEvents()
    project, open_error = startup_project(args.project or app.waiting_file)
    window = App(project)
    app.open_file = window.open_project_file
    window.show()
    if open_error is not None:
        window.show_open_error(open_error)
    window.check_for_updates_on_startup()
    logger.debug("Running application")
    app.exec()

if __name__ == "__main__":
    main()
