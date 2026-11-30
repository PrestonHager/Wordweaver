# test/test_ui_sidebar.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

from main import FAMILY_NAV, LANGUAGE_NAV, NAV, PROJECT_NAV, App
from project_settings import ProjectSettings
from stages_dialog import StagesDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSidebarUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t"])
        self.proto.lexicon.add("kata", ["dog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.isolate = self.project.add_language("Isolate")
        self.window = App(self.project)
        self.window.language_picker.setCurrentIndex(0)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def visible(self, widget) -> bool:
        return widget.isVisibleTo(self.window.family_section.parentWidget())

    def pick(self, name: str):
        self.window.language_picker.setCurrentIndex(self.window.language_picker.findText(name))

    def daughter_buttons(self) -> list[QPushButton]:
        layout = self.window.family_daughters
        return [w for w in (layout.itemAt(i).widget() for i in range(layout.count())) if isinstance(w, QPushButton)]  # pyright: ignore[reportOptionalMemberAccess]

    def test_the_sections_and_their_pages(self):
        sidebar = self.window.findChild(QWidget, "Sidebar")
        assert sidebar is not None
        sections = [w.text() for w in sidebar.findChildren(QLabel) if w.property("role") == "section"]
        self.assertEqual(sections, ["PROJECT", "LANGUAGE", "FAMILY"])
        self.assertEqual([key for key, _, _ in PROJECT_NAV], ["overview", "scripts"])
        self.assertEqual([key for key, _, _ in LANGUAGE_NAV], ["phonology", "phonotactics", "lexicon", "grammar", "orthographies", "texts", "translator"])
        self.assertEqual([key for key, _, _ in FAMILY_NAV], ["sound_changes"])
        # Every page has a button and a View menu item, in the sidebar's order.
        self.assertEqual(set(self.window.nav_buttons), {key for key, _, _ in NAV})
        self.assertEqual(self.window.menu_actions["scripts"].shortcut().toString(), "Ctrl+2")
        self.assertEqual(self.window.menu_actions["translator"].shortcut().toString(), "Ctrl+9")
        # The tenth page gets Ctrl+0, since there's no Ctrl+10.
        self.assertEqual(self.window.menu_actions["sound_changes"].shortcut().toString(), "Ctrl+0")

    def test_the_picker_heads_the_language_section(self):
        self.assertEqual(self.window.language_picker.currentText(), "Proto-Test")
        self.pick("Test")
        self.assertIs(self.window.language, self.daughter)
        self.assertEqual(self.window.lexicon_page.language, self.daughter)

    def test_project_settings_opens_from_the_project_section(self):
        settings = next(b for b in self.window.findChildren(QPushButton) if b.text() == "Project Settings…")
        with mock.patch.object(ProjectSettings, "exec", return_value=0) as exec_:
            settings.click()
        exec_.assert_called_once()

    def test_family_shows_for_a_language_with_parents_or_daughters(self):
        window = self.window
        # A parent gets its daughters, each a button to the Changes into it, but no Sound Changes of its own.
        self.assertTrue(self.visible(window.family_section))
        self.assertFalse(self.visible(window.nav_buttons["sound_changes"]))
        self.assertFalse(window.menu_actions["sound_changes"].isEnabled())
        self.assertEqual([b.text() for b in self.daughter_buttons()], ["Changes into Test"])
        # A daughter gets its Sound Changes and Stages, and says which Languages it descends from.
        self.pick("Test")
        self.assertTrue(self.visible(window.family_section))
        self.assertTrue(self.visible(window.nav_buttons["sound_changes"]))
        self.assertTrue(self.visible(window.stages_button))
        self.assertTrue(window.menu_actions["sound_changes"].isEnabled())
        self.assertEqual(window.family_parents.text(), "Descends from Proto-Test")
        self.assertEqual(self.daughter_buttons(), [])
        # A Language outside the family has no Family section.
        self.pick("Isolate")
        self.assertFalse(self.visible(window.family_section))
        self.assertFalse(window.menu_actions["sound_changes"].isEnabled())

    def test_the_family_section_says_when_the_language_is_out_of_date(self):
        self.pick("Test")
        self.window.recalculate(self.daughter)
        if self.window.report_dialog is not None:
            self.window.report_dialog.close()
        self.assertFalse(self.visible(self.window.family_status))
        self.window.nav_buttons["sound_changes"].click()
        page = self.window.sound_changes_page
        page.notation_input.setText("t > d / V_V")
        page.add_button.click()
        self.assertTrue(self.visible(self.window.family_status))
        self.assertIn("Proto-Test", self.window.family_status.toolTip())

    def test_a_daughter_button_opens_the_changes_into_it(self):
        self.daughter_buttons()[0].click()
        self.assertIs(self.window.language, self.daughter)
        self.assertIs(self.window.pages.currentWidget(), self.window.sound_changes_page)
        self.assertIs(self.window.sound_changes_page.link, self.link)

    def test_switching_language_keeps_the_page_where_it_can(self):
        window = self.window
        window.nav_buttons["lexicon"].click()
        self.pick("Test")
        self.assertIs(window.pages.currentWidget(), window.lexicon_page)
        self.assertTrue(window.nav_buttons["lexicon"].isChecked())
        # The Sound Changes page follows the picker to another daughter.
        other = self.project.add_daughter(self.proto, "Other")
        self.project.descents.add_sound_change(self.project.descents.links_into(other)[0], "k > g")
        window._update_project_view()
        window.nav_buttons["sound_changes"].click()
        self.pick("Other")
        self.assertIs(window.pages.currentWidget(), window.sound_changes_page)
        self.assertEqual(window.sound_changes_page.list.count(), 1)
        # A Language without parents has no Changes, so it goes back to the Overview.
        self.pick("Isolate")
        self.assertIs(window.pages.currentWidget(), window.overview_page)
        self.assertTrue(window.nav_buttons["overview"].isChecked())

    def test_stages_open_from_the_family_section(self):
        self.pick("Test")
        with mock.patch.object(StagesDialog, "exec", return_value=0) as exec_:
            self.window.stages_button.click()
        exec_.assert_called_once()

    def test_closing_the_project_turns_sound_changes_off(self):
        self.pick("Test")
        self.assertTrue(self.window.menu_actions["sound_changes"].isEnabled())
        self.window.project = None
        self.window._update_main_view()
        self.assertFalse(self.window.menu_actions["sound_changes"].isEnabled())

if __name__ == "__main__":
    unittest.main()
