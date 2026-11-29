# test/test_ui_sound_changes.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from main import App
from pages import LanguageCard
from sound_changes_page import SoundChangesPage, change_text
from theme import theme
from lexicon import Form
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSoundChangesUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p"])
        self.proto.lexicon.add("kata", ["dog"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.pages: list[SoundChangesPage] = []

    def tearDown(self):
        for page in self.pages:
            page.deleteLater()

    def page(self) -> SoundChangesPage:
        page = SoundChangesPage(self.project, self.daughter)
        self.pages.append(page)
        return page

    def notations(self, page: SoundChangesPage) -> list[str]:
        return [item.text() for item in (page.list.item(i) for i in range(page.list.count())) if item is not None]

    def test_add_edit_and_remove(self):
        page = self.page()
        page.notation_input.setText("t > d / V_V")
        page.name_input.setText("Lenition")
        page.description_input.setText("a sound softens")
        page.add_button.click()
        [change] = self.project.descents.changes(self.link)
        self.assertEqual((change.notation, change.name, change.description), ("t > d / V_V", "Lenition", "a sound softens"))
        self.assertEqual(self.notations(page), ["t > d / V_V   Lenition: a sound softens"])
        # The new Change is picked, so saving edits it in place.
        page.notation_input.setText("t > s / V_V")
        page.save_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [change])
        self.assertEqual(change.notation, "t > s / V_V")
        page.remove_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [])
        self.assertEqual(page.list.count(), 0)
        self.assertFalse(page.remove_button.isEnabled())

    def test_bad_notation_is_reported_as_you_type(self):
        page = self.page()
        page.notation_input.setText("t >")
        self.assertTrue(page.error.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertIn("after the >", page.error.text())
        page.add_button.click()
        self.assertEqual(self.project.descents.changes(self.link), [])
        page.notation_input.setText("t > d")
        self.assertFalse(page.error.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.

    def test_picking_a_change_fills_the_form(self):
        first = self.project.descents.add_sound_change(self.link, "p > b", "Voicing")
        self.project.descents.add_sound_change(self.link, "k > g")
        page = self.page()
        self.assertEqual(self.notations(page), ["p > b   Voicing", "k > g"])
        page.list.setCurrentRow(0)
        self.assertIs(page.selected, first)
        self.assertEqual((page.notation_input.text(), page.name_input.text()), ("p > b", "Voicing"))

    def test_turned_off_changes_say_so(self):
        change = self.project.descents.add_sound_change(self.link, "p > b")
        change.enabled = False
        self.assertEqual(change_text(change), "p > b   (off)")

    def test_two_parents_pick_the_link(self):
        other = self.project.add_language("Substrate")
        other.inventory.set_symbols(["m", "a"])
        second = self.project.descents.link(other, self.daughter)
        self.project.descents.add_sound_change(second, "m > n")
        page = self.page()
        self.assertTrue(page.link_picker.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertEqual(page.list.count(), 0)
        page.link_picker.setCurrentIndex(1)
        self.assertIs(page.link, second)
        self.assertEqual(self.notations(page), ["m > n"])
        self.assertIn("Substrate's", page.help.text())

    def test_the_daughters_card_opens_the_page_and_recalculate_there_runs_the_changes(self):
        window = App(self.project)
        try:
            layout = window.overview_page.cards
            cards = {card.language.name: card for card in (layout.itemAt(i).widget() for i in range(layout.count())) if isinstance(card, LanguageCard)}  # pyright: ignore[reportOptionalMemberAccess]
            self.assertIsNone(cards["Proto-Test"].changes_button)
            self.assertIsNotNone(cards["Test"].changes_button)
            # The card switches to the daughter and opens its Sound Changes page, instead of a dialog.
            window.overview_page.changes_requested.emit(self.daughter)
            page = window.sound_changes_page
            self.assertIs(window.language, self.daughter)
            self.assertIs(window.pages.currentWidget(), page)
            self.assertTrue(window.nav_buttons["sound_changes"].isChecked())
            page.notation_input.setText("t > d / V_V")
            page.add_button.click()
            # Edits go into the Project right away, but only Recalculate changes the daughter, and the sidebar says it's out of date.
            self.assertEqual([str(e.form) for e in self.daughter.lexicon], [])
            self.assertTrue(window.family_status.isVisibleTo(window.family_section))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
            page.recalculate_button.click()
            self.assertEqual([str(e.form) for e in self.daughter.lexicon], ["kada"])
            self.assertFalse(window.family_status.isVisibleTo(window.family_section))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
            # The Lexicon and the page are refreshed, and the page keeps the picked Change.
            self.assertEqual([str(e.form) for e in window.lexicon_page.language.lexicon], ["kada"])  # pyright: ignore[reportOptionalMemberAccess]
            self.assertEqual(page.selected, self.project.descents.changes(self.link)[0])
            if window.report_dialog is not None:
                window.report_dialog.close()
        finally:
            window.project = None
            window.deleteLater()

    def test_the_page_is_empty_for_a_language_without_parents(self):
        page = SoundChangesPage(self.project, self.proto)
        self.pages.append(page)
        self.assertTrue(page.empty.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertFalse(page.card.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertFalse(page.recalculate_button.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        # Switching it to the daughter shows its Changes.
        self.project.descents.add_sound_change(self.link, "p > b")
        page.set_language(self.project, self.daughter)
        self.assertTrue(page.card.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertEqual(self.notations(page), ["p > b"])
        self.assertIn("Proto-Test into Test", page.header.subtitle.text())

    def test_recalculating_reports_forms_that_cant_be_split(self):
        self.proto.phonotactics.add_syllable_structure("(C)V(C)")
        self.project.descents.add_sound_change(self.project.descents.links_into(self.daughter)[0], "t > d / {Coda}")
        self.proto.lexicon.add(Form.parse("ttat", self.proto.inventory.symbols), ["clump"])
        window = App(self.project)
        try:
            window.recalculate(self.daughter)
            self.assertIn("Some Changes skipped 1 Form.", window.status_bar.currentMessage())
            box = window.change_problems
            self.assertTrue(box.isVisible())
            self.assertIn("/ttat/ can't be split into syllables", box.detailedText())
            box.close()
        finally:
            window.project = None
            window.deleteLater()

    def test_help_mentions_braces(self):
        self.assertIn("{Coda}", self.page().help.text())

if __name__ == "__main__":
    unittest.main()
