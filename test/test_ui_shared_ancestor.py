# test/test_ui_shared_ancestor.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QDialog, QPushButton

from main import App
from pages import LanguageCard
from shared_ancestor_dialog import SharedAncestorDialog, ancestor_text
from sound_change import SoundChange
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestSharedAncestorUI(unittest.TestCase):
    """Proto-Test's daughters Alpha and Beta both start with t > d / V_V and a > e, then Alpha has k > g and Beta has d > ð."""

    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "d", "g", "e", "ð"])
        self.proto.lexicon.add("kata", ["dog"])
        self.descents = self.project.descents
        self.alpha = self.daughter("Alpha", "k > g")
        self.beta = self.daughter("Beta", "d > ð")
        self.window = App(self.project)
        self.window._open_page("overview", self.proto)
        self.dialogs: list[SharedAncestorDialog] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()
        self.window.project = None
        self.window.deleteLater()

    def daughter(self, name: str, own: str):
        language = self.project.add_daughter(self.proto, name)
        link = self.descents.links_into(language)[0]
        for notation in ("t > d / V_V", "a > e", own):
            self.descents.add_sound_change(link, notation)
        self.project.recalculate(language)
        return language

    def cards(self) -> dict[str, LanguageCard]:
        layout = self.window.overview_page.cards
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        return {card.language.name: card for card in widgets if isinstance(card, LanguageCard)}

    def dialog(self) -> SharedAncestorDialog:
        dialog = SharedAncestorDialog(self.project, self.proto)
        self.dialogs.append(dialog)
        return dialog

    def test_only_the_parent_suggests_it(self):
        cards = self.cards()
        button = cards["Proto-Test"].ancestor_button
        assert button is not None
        self.assertEqual(button.toolTip(), "Suggested shared ancestor: Alpha and Beta start with the same 2 Changes. Click to see the Changes.")
        self.assertIsNone(cards["Alpha"].ancestor_button)
        self.assertIsNone(cards["Beta"].ancestor_button)

    def test_the_dialog_shows_the_shared_changes(self):
        dialog = self.dialog()
        self.assertTrue(dialog.picker.isHidden())
        self.assertEqual(dialog.heading.text(), "Alpha and Beta start with the same 2 Changes from Proto-Test:")
        self.assertEqual([dialog.changes.item(i).text() for i in range(dialog.changes.count())], ["t > d / V_V", "a > e"])  # type: ignore[union-attr]
        self.assertEqual(dialog.name, "Proto-Alpha-Beta")
        self.assertEqual(dialog.text.text(), ancestor_text(self.project, dialog.suggestion, "Proto-Alpha-Beta"))  # type: ignore[arg-type]
        self.assertIn("Proto-Alpha-Beta goes between Proto-Test and Alpha and Beta.", dialog.text.text())
        # It needs a name.
        dialog.name_edit.setText("  ")
        self.assertFalse(dialog.accept_button.isEnabled())
        dialog.name_edit.setText("Common")
        self.assertTrue(dialog.accept_button.isEnabled())
        self.assertIn("Common goes between", dialog.text.text())

    def test_it_picks_between_suggestions(self):
        gamma = self.project.add_daughter(self.proto, "Gamma")
        self.descents.add_sound_change(self.descents.links_into(gamma)[0], "t > d / V_V")
        dialog = self.dialog()
        self.assertFalse(dialog.picker.isHidden())
        self.assertEqual([dialog.picker.itemText(i) for i in range(dialog.picker.count())],
                         ["Alpha and Beta start with the same 2 Changes", "Alpha, Beta and Gamma start with the same Change"])
        dialog.picker.setCurrentIndex(1)
        self.assertEqual(dialog.changes.count(), 1)
        self.assertEqual(dialog.name, "Proto-Alpha-Beta-Gamma")
        self.assertEqual(dialog.suggestion, self.project.shared_ancestors(self.proto)[1])

    def test_nothing_changes_until_it_is_accepted(self):
        button = self.cards()["Proto-Test"].ancestor_button
        assert button is not None
        with mock.patch("main.SharedAncestorDialog.exec", return_value=QDialog.DialogCode.Rejected) as exec_:
            button.click()
        exec_.assert_called_once()
        self.assertEqual(len(self.project.languages), 3)
        forms = {language.name: [str(e.form) for e in language.lexicon] for language in (self.alpha, self.beta)}
        with mock.patch("main.SharedAncestorDialog.exec", return_value=QDialog.DialogCode.Accepted):
            button.click()
        [ancestor] = self.project.languages[3:]
        self.assertEqual(ancestor.name, "Proto-Alpha-Beta")
        self.assertEqual(self.descents.parents(self.alpha), [ancestor])
        self.assertEqual(self.descents.parents(self.beta), [ancestor])
        self.assertIn("Added Proto-Alpha-Beta between Proto-Test and Alpha, Beta.", self.window.status_bar.currentMessage())
        # The cards show the new family: no suggestion left, and the daughters are out of date until they're Recalculated.
        cards = self.cards()
        self.assertIsNone(cards["Proto-Test"].ancestor_button)
        self.assertIsNotNone(cards["Alpha"].out_of_date_badge)
        for language in (self.alpha, self.beta):
            self.project.recalculate(language)
        self.assertEqual({language.name: [str(e.form) for e in language.lexicon] for language in (self.alpha, self.beta)}, forms)

    def test_a_suggestion_that_no_longer_holds_says_so(self):
        dialog = SharedAncestorDialog(self.project, self.proto)
        suggestion = dialog.suggestion
        dialog.deleteLater()
        assert suggestion is not None
        # Something else changed Beta's Changes while the dialog was open.
        def accept(this):
            change = self.descents.changes(self.descents.links_into(self.beta)[0])[1]
            assert isinstance(change, SoundChange)
            self.descents.set_notation(change, "a > o")
            return QDialog.DialogCode.Accepted
        with mock.patch.object(SharedAncestorDialog, "exec", accept), mock.patch("main.QMessageBox.warning") as warning:
            self.window.overview_page.ancestor_requested.emit(self.proto)
        warning.assert_called_once()
        self.assertEqual(len(self.project.languages), 3)

    def test_the_card_and_dialog_fit(self):
        self.proto.name = "Late Middle Proto-Testian"
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                theme.mode = mode
                theme.apply(app)
                self.window._open_page("overview", self.proto)
                self.window.show()
                app.processEvents()
                card = self.cards()["Late Middle Proto-Testian"]
                self.assertIsNotNone(card.ancestor_button)
                for button in card.findChildren(QPushButton):
                    if button.isVisible():
                        self.assertLessEqual(card.mapFromGlobal(button.mapToGlobal(button.rect().topRight())).x(), card.width(), button.text())
                        if button.text():
                            self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())
                self.window.hide()
                dialog = self.dialog()
                dialog.resize(dialog.minimumWidth(), dialog.height())
                dialog.show()
                app.processEvents()
                for button in dialog.findChildren(QPushButton):
                    if button.isVisible():
                        self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())
                        right = button.mapToGlobal(button.rect().topRight()).x()
                        self.assertLessEqual(right, dialog.mapToGlobal(dialog.rect().topRight()).x(), f"{button.text()} in {mode}")
                dialog.hide()

if __name__ == "__main__":
    unittest.main()
