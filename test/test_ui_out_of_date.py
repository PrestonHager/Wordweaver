# test/test_ui_out_of_date.py

import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtWidgets import QApplication, QPushButton

from main import App
from pages import LanguageCard
from recalculation_report_dialog import RecalculationReportDialog, report_rows
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestOutOfDateUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["p", "k", "a", "u"])
        self.lexicon = self.proto.lexicon
        self.wolf = self.lexicon.add("lupu", ["wolf"])
        self.water = self.lexicon.add("aku", ["water"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.window = App(self.project)

    def tearDown(self):
        if self.window.report_dialog is not None:
            self.window.report_dialog.close()
        self.window.project = None
        self.window.deleteLater()

    def card(self, name: str) -> LanguageCard:
        layout = self.window.overview_page.cards
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        return next(card for card in widgets if isinstance(card, LanguageCard) and card.language.name == name)

    def test_the_card_shows_out_of_date_until_recalculated(self):
        card = self.card("Test")
        badge = card.out_of_date_badge
        assert badge is not None and card.recalculate_button is not None
        self.assertEqual(badge.text(), "Out of date")
        self.assertIn("Proto-Test", badge.toolTip())
        self.assertEqual(card.recalculate_button.property("variant"), "primary")
        # The parent never is.
        self.assertIsNone(self.card("Proto-Test").out_of_date_badge)
        self.window.recalculate(self.daughter)
        card = self.card("Test")
        self.assertIsNone(card.out_of_date_badge)
        assert card.recalculate_button is not None
        self.assertIsNone(card.recalculate_button.property("variant"))

    def test_a_parent_edit_shows_on_the_overview(self):
        self.window.recalculate(self.daughter)
        self.lexicon.edit(self.wolf, form="lupa")
        # Coming back to the Overview from another page redraws the cards.
        self.window._open_page("lexicon")
        self.window._open_page("overview")
        self.assertIsNotNone(self.card("Test").out_of_date_badge)

    def test_editing_the_changes_shows_on_the_overview(self):
        self.window.recalculate(self.daughter)
        self.project.descents.add_sound_change(self.link, "p > b / V_V")
        self.window._update_project_view()
        self.assertIsNotNone(self.card("Test").out_of_date_badge)

    def test_recalculating_shows_the_report(self):
        self.window.recalculate(self.daughter)
        dialog = self.window.report_dialog
        assert dialog is not None
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.summary.text(), "Recalculated Test: 2 added, 0 changed, 0 removed.")
        dialog.close()
        # A second run with nothing to do just says so in the status bar.
        self.window.report_dialog = None
        self.window.recalculate(self.daughter)
        self.assertIsNone(self.window.report_dialog)
        self.assertIn("already up to date", self.window.status_bar.currentMessage())

    def test_the_report_lists_old_and_new_forms(self):
        self.project.recalculate(self.daughter)
        self.project.descents.add_sound_change(self.link, "p > b / V_V")
        self.lexicon.remove(self.water)
        self.lexicon.add("kapa", ["cup"])
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report_rows(report), [
            ("Added", [("cup", "", "/kaba/")]),
            ("Changed", [("wolf", "/lupu/", "/lubu/")]),
            ("Removed", [("water", "/aku/", "")]),
        ])
        dialog = RecalculationReportDialog(self.daughter, report, available=QSize(1280, 800))
        tree = dialog.tree
        groups = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
        self.assertEqual([group.text(0) for group in groups if group is not None], ["Added (1)", "Changed (1)", "Removed (1)"])
        changed = groups[1]
        assert changed is not None
        row = changed.child(0)
        assert row is not None
        self.assertEqual([row.text(i) for i in range(3)], ["wolf", "/lupu/", "/lubu/"])
        dialog.deleteLater()

    def test_the_card_fits_its_buttons_and_a_long_name(self):
        # A daughter with two parents, being edited and out of date, has the most on its card. A long name wraps instead of being cut off.
        self.daughter.name = "Late Middle Testian"
        self.project.descents.link(self.project.add_language("Substrate"), self.daughter)
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                theme.mode = mode
                theme.apply(app)
                self.window._open_page("overview", self.daughter)
                self.window.show()
                app.processEvents()
                card = self.card("Late Middle Testian")
                self.assertIsNotNone(card.out_of_date_badge)
                title = card.title
                wrapped = title.fontMetrics().boundingRect(QRect(0, 0, title.contentsRect().width(), 1000), Qt.TextFlag.TextWordWrap, title.text())
                self.assertLessEqual(wrapped.width(), title.contentsRect().width())
                self.assertLessEqual(wrapped.height(), title.contentsRect().height())
                for button in card.findChildren(QPushButton):
                    if button.isVisible():
                        self.assertLessEqual(card.mapFromGlobal(button.mapToGlobal(button.rect().topRight())).x(), card.width(), button.text())
                        # Buttons with only an icon have a fixed size, smaller than their hint.
                        if button.text():
                            self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())
        self.window.hide()

if __name__ == "__main__":
    unittest.main()
