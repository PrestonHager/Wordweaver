# test/test_ui_competing_forms.py

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QDialog

from main import App
from pick_form_dialog import PickFormDialog, competing_options, competing_text
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestCompetingFormsUI(unittest.TestCase):
    """West says /kada/ for the dog and East says /gata/, and the Creole descends from both. Both say /tak/ for the fish."""

    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        proto = self.project.add_language("Proto-Test")
        proto.inventory.set_symbols(["k", "a", "t", "d", "g"])
        proto.lexicon.add("kata", ["dog"])
        proto.lexicon.add("tak", ["fish"])
        self.descents = self.project.descents
        self.west = self.project.add_daughter(proto, "West")
        self.descents.add_sound_change(self.descents.links_into(self.west)[0], "t > d / V_V")
        self.east = self.project.add_daughter(proto, "East")
        self.descents.add_sound_change(self.descents.links_into(self.east)[0], "k > g / #_")
        self.project.recalculate(self.west)
        self.project.recalculate(self.east)
        self.creole = self.project.add_daughter(self.west, "Creole")
        self.descents.link(self.east, self.creole)
        self.project.recalculate(self.creole)
        self.dog = next(e for e in self.creole.lexicon if e.glosses == ("dog",))
        self.window = App(self.project)
        self.dialogs: list[QDialog] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()
        self.window.project = None
        self.window.deleteLater()

    def page(self):
        self.window._open_page("lexicon", self.creole)
        return self.window.lexicon_page

    def rows(self) -> list[str]:
        page = self.window.lexicon_page
        return [item.text() for item in (page.lexicon_list.item(i) for i in range(page.lexicon_list.count())) if item is not None]

    def test_options_and_text(self):
        self.assertEqual([text for _, text in competing_options(self.descents, self.dog)], ["/kada/ from West", "/gata/ from East"])
        self.assertEqual(competing_text(self.descents, self.dog),
                         "Competing Forms: /kada/ from West; /gata/ from East. None picked yet, so it has the first one.")
        fish = next(e for e in self.creole.lexicon if e.glosses == ("fish",))
        self.assertEqual(competing_text(self.descents, fish), "")

    def test_the_dialog_picks_a_form(self):
        dialog = PickFormDialog(self.descents, self.dog)
        self.dialogs.append(dialog)
        ok = dialog.buttons.button(dialog.buttons.StandardButton.Ok)
        assert ok is not None
        # Nothing's picked yet, so there's nothing to keep.
        self.assertFalse(ok.isEnabled())
        dialog.options[1][0].setChecked(True)
        self.assertTrue(ok.isEnabled())
        dialog.accept()
        self.assertEqual(str(dialog.form), "gata")
        # Opening it again shows the pick.
        self.descents.pick_form(self.dog, dialog.form)  # pyright: ignore[reportArgumentType]
        again = PickFormDialog(self.descents, self.dog)
        self.dialogs.append(again)
        self.assertEqual([button.isChecked() for button, _ in again.options], [False, True])

    def test_the_lexicon_page_flags_lists_and_picks(self):
        page = self.page()
        self.assertFalse(page.competing_filter.isHidden())
        self.assertEqual(sorted(self.rows()), ["/kada/  dog  ⚠ Competing Forms", "/tak/  fish"])
        page.competing_filter.setChecked(True)
        self.assertEqual(self.rows(), ["/kada/  dog  ⚠ Competing Forms"])
        page.lexicon_list.setCurrentRow(0)
        self.assertIn("Competing Forms: /kada/ from West; /gata/ from East.", page.derivation_label.text())
        self.assertFalse(page.pick_form_button.isHidden())

        def pick_east(dialog):
            dialog.options[1][0].setChecked(True)
            dialog.accept()
            return QDialog.DialogCode.Accepted
        with mock.patch.object(PickFormDialog, "exec", pick_east):
            page.pick_form_button.click()
        self.assertEqual(str(self.dog.form), "gata")
        exception = self.descents.exception_of(self.dog)
        assert exception is not None
        self.assertEqual(str(exception.form), "gata")
        # It's picked, so it drops off the filtered list.
        self.assertEqual(self.rows(), [])
        page.competing_filter.setChecked(False)
        self.assertIn("/gata/  dog  ✎ Exception", self.rows())
        # And Recalculating keeps it.
        self.window.recalculate(self.creole)
        self.assertEqual(str(self.dog.form), "gata")
        self.assertIn("/gata/  dog  ✎ Exception", self.rows())

    def test_cancelling_picks_nothing(self):
        page = self.page()
        page.lexicon_list.setCurrentRow(next(i for i, text in enumerate(self.rows()) if "dog" in text))
        with mock.patch.object(PickFormDialog, "exec", return_value=QDialog.DialogCode.Rejected):
            page.pick_form_button.click()
        self.assertIsNone(self.descents.exception_of(self.dog))

    def test_the_filter_and_button_only_show_with_two_parents(self):
        self.window._open_page("lexicon", self.west)
        page = self.window.lexicon_page
        self.assertTrue(page.competing_filter.isHidden())
        page.lexicon_list.setCurrentRow(0)
        self.assertTrue(page.pick_form_button.isHidden())
        # In the Creole, the fish's parents agree, so there's nothing to pick.
        page = self.page()
        page.lexicon_list.setCurrentRow(next(i for i, text in enumerate(self.rows()) if "fish" in text))
        self.assertTrue(page.pick_form_button.isHidden())

    def test_the_filters_wrap_instead_of_being_cut_off(self):
        page = self.page()
        self.window.resize(1000, 700)
        self.window.show()
        app.processEvents()
        for checkbox in (page.unfinished_filter, page.breaking_filter, page.exceptions_filter, page.competing_filter):
            self.assertGreaterEqual(checkbox.width(), checkbox.sizeHint().width(), checkbox.text())
        self.assertGreaterEqual(page.part_of_speech_filter.width(), page.part_of_speech_filter.minimumWidth())
        self.window.hide()

    def test_the_status_bar_says_how_many_to_pick(self):
        self.window.recalculate(self.creole)
        self.assertIn("1 Entry has Competing Forms to pick from.", self.window.statusBar().currentMessage())  # pyright: ignore[reportOptionalMemberAccess]

if __name__ == "__main__":
    unittest.main()
