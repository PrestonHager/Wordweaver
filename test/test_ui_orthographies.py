import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication, QMessageBox

from lexicon import Form
from main import App
from orthography import WritingSystemType
from orthography_page import REMOVED_GRAPHEME
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestOrthographyPage(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("ʃ", "a", "t", "s", "θ"):
            self.language.inventory.add(symbol)
        self.latin = self.project.scripts.add_from_preset("Latin")
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.list_card = self.page.list_card
        self.card = self.page.orthography_card

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def open_page(self):
        self.window.nav_buttons["orthographies"].click()
        self.assertIs(self.window.pages.currentWidget(), self.page)

    def add_orthography(self, name: str):
        self.list_card.name_input.setText(name)
        self.list_card.add_button.click()

    def add_rule(self, phonemes: str, graphemes: str):
        self.card.phonemes_input.setText(phonemes)
        self.card.graphemes_input.setText(graphemes)
        self.card.add_button.click()

    def lexicon_texts(self) -> list[str]:
        lexicon = self.window.lexicon_page.lexicon_list
        return [lexicon.item(row).text() for row in range(lexicon.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_page_is_in_the_sidebar_and_starts_empty(self):
        self.open_page()
        self.assertTrue(self.window.menu_actions["orthographies"].isEnabled())
        self.assertEqual(self.list_card.count.text(), "0")
        self.assertTrue(self.card.isHidden())
        self.assertFalse(self.page.empty.isHidden())
        self.assertIn("Testish", self.page.header.subtitle.text())
        self.assertEqual(self.list_card.script_picker.currentText(), "Latin")

    def test_needs_a_script(self):
        self.project.scripts.remove(self.latin)
        self.page.refresh()
        self.assertFalse(self.list_card.add_button.isEnabled())
        self.assertFalse(self.list_card.no_scripts.isHidden())

    def test_add_rename_remove_and_make_primary(self):
        self.open_page()
        self.add_orthography("Native")
        self.add_orthography("Romanization")
        orthographies = self.language.orthographies
        native, roman = orthographies.find("Native"), orthographies.find("Romanization")
        assert native is not None and roman is not None
        self.assertIs(self.list_card.picked(), roman)
        self.assertEqual(self.card.title.text(), "Romanization")
        self.assertIn("(primary)", self.list_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.list_card.primary_button.click()
        self.assertIs(orthographies.primary, roman)
        self.assertFalse(self.list_card.primary_button.isEnabled())
        # A taken name shows an error instead.
        self.add_orthography("native")
        self.assertFalse(self.list_card.error.isHidden())
        self.assertEqual(len(orthographies), 2)
        self.list_card.name_input.setText("Roman")
        self.list_card.rename_button.click()
        self.assertEqual(roman.name, "Roman")
        self.assertEqual(self.card.title.text(), "Roman")
        # An empty one goes without asking.
        self.list_card.remove_button.click()
        self.assertEqual(list(orthographies), [native])
        self.assertIs(orthographies.primary, native)
        self.assertTrue(self.card.isHidden())

    def test_removing_one_with_rules_asks_first(self):
        self.add_orthography("Native")
        self.add_rule("a", "a")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
            self.list_card.remove_button.click()
        question.assert_called_once()
        self.assertEqual(len(self.language.orthographies), 1)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.list_card.remove_button.click()
        self.assertEqual(len(self.language.orthographies), 0)

    def test_writing_system_type(self):
        self.add_orthography("Native")
        orthography = self.language.orthographies.primary
        assert orthography is not None
        self.card.type_picker.setCurrentIndex(list(WritingSystemType).index(WritingSystemType.ABJAD))
        self.assertEqual(orthography.writing_system_type, WritingSystemType.ABJAD)
        self.assertIn("abjad", self.list_card.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_add_update_move_and_remove_rules(self):
        self.add_orthography("Native")
        orthography = self.language.orthographies.primary
        assert orthography is not None
        self.add_rule("ʃ", "sh")
        self.add_rule("ts", "c")
        self.add_rule("ʔ", "")
        self.assertEqual([r.phonemes for r in orthography.rules], [("ʃ",), ("t", "s"), ("ʔ",)])
        table = self.card.table
        self.assertEqual([table.item(0, column).text() for column in range(3)],  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
                         ["/ʃ/", "sh", "latin small letter s + latin small letter h"])
        self.assertEqual(table.item(2, 1).text(), "(not written)")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Bad input shows an error and adds nothing.
        self.add_rule("", "a")
        self.assertFalse(self.card.error.isHidden())
        self.add_rule("a", "ж")
        self.assertFalse(self.card.error.isHidden())
        self.assertEqual(len(orthography), 3)
        # Picking a row fills the boxes, ready to update it.
        table.selectRow(1)
        self.assertEqual((self.card.phonemes_input.text(), self.card.graphemes_input.text()), ("ts", "c"))
        self.card.graphemes_input.setText("ts")
        self.card.update_button.click()
        self.assertTrue(self.card.error.isHidden())
        self.assertEqual(orthography.spell(Form(["t", "s"])).text(), "ts")
        # Moving it up wins ties.
        self.assertFalse(self.card.down_button.isEnabled() and table.currentRow() == 2)
        self.card.up_button.click()
        self.assertEqual(orthography.rules[0].phonemes, ("t", "s"))
        self.assertIs(self.card.picked(), orthography.rules[0])
        self.assertFalse(self.card.up_button.isEnabled())
        self.card.remove_button.click()
        self.assertEqual([r.phonemes for r in orthography.rules], [("ʃ",), ("ʔ",)])
        self.assertEqual(self.card.count.text(), "2")

    def test_gap_report(self):
        self.language.lexicon.add(Form(["ʃ", "a"]), ["fine"])
        self.language.lexicon.add(Form(["θ", "a", "k"]), ["broken"])
        self.open_page()
        self.add_orthography("Native")
        self.add_rule("ʃ", "sh")
        self.add_rule("a", "a")
        gaps = self.page.gap_card
        self.assertEqual(gaps.count.text(), "1")
        self.assertEqual(gaps.list.item(0).text(), "/θak/  ?a?    no rule for /θ/, /k/")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.add_rule("θ", "th")
        self.add_rule("k", "k")
        self.assertEqual(gaps.count.text(), "0")
        self.assertTrue(gaps.list.isHidden())
        self.assertIn("can spell every Form", gaps.summary.text())

    def test_lexicon_shows_each_spelling(self):
        self.language.lexicon.add(Form(["ʃ", "a", "θ"]), ["word"])
        native = self.language.orthographies.add("Native", self.latin)
        roman = self.language.orthographies.add("Roman", self.latin)
        for orthography, sh in ((native, "x"), (roman, "sh")):
            orthography.add_rule(["ʃ"], orthography.parse_graphemes(sh))
            orthography.add_rule(["a"], orthography.parse_graphemes("a"))
        self.language.orthographies.primary = roman
        self.page.changed.emit()
        # The primary one comes first, and a Phoneme no rule spells shows as ?.
        self.assertEqual(self.lexicon_texts()[0].split("  ")[:3], ["/ʃaθ/", "⟨sha?⟩ ⟨xa?⟩", "word"])
        tip = self.window.lexicon_page.lexicon_list.item(0).toolTip()  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIn("Roman: ⟨sha?⟩, no rule for θ", tip)
        self.assertIn("Native: ⟨xa?⟩", tip)

    def test_script_edits_reach_the_rules_and_lexicon(self):
        self.language.lexicon.add(Form(["ʃ", "a"]), ["word"])
        self.add_orthography("Native")
        self.add_rule("ʃ", "sh")
        self.add_rule("a", "a")
        # Removing a Grapheme on the Scripts page breaks the rule that writes it.
        scripts = self.window.scripts_page
        scripts.list_card.pick(self.latin)
        h = self.latin.grapheme_for(ord("h"))
        assert h is not None
        scripts.script_card.table.selectRow(self.latin.graphemes.index(h))
        scripts.script_card.remove_button.click()
        self.assertIn(REMOVED_GRAPHEME, self.card.table.item(0, 2).text())  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertIn("⟨?a⟩", self.lexicon_texts()[0])
        self.assertEqual(self.page.gap_card.count.text(), "1")
        # Removing the Script says which Orthographies go with it.
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as question:
            scripts.list_card.remove_button.click()
        self.assertIn("Native (Testish)", question.call_args.args[2])
        self.assertEqual(len(self.language.orthographies), 0)
        self.assertTrue(self.card.isHidden())
        self.assertEqual(self.lexicon_texts()[0].split("  ")[:2], ["/ʃa/", "word"])

    def test_switching_language_shows_its_orthographies(self):
        self.add_orthography("Native")
        other = self.project.add_language("Other")
        other.orthographies.add("Theirs", self.latin)
        self.window.language = other
        self.window._update_project_view()
        self.assertEqual(self.card.title.text(), "Theirs")
        self.assertIn("Other", self.page.header.subtitle.text())

    def test_saved_orthographies_show_after_opening(self):
        orthography = self.language.orthographies.add("Native", self.latin)
        orthography.add_rule(["a"], orthography.parse_graphemes("a"))
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            window = App(Project.load(file))
            try:
                page = window.orthography_page
                self.assertEqual(page.list_card.count.text(), "1")
                self.assertEqual(page.orthography_card.table.rowCount(), 1)
            finally:
                window.project = None
                window.deleteLater()
                app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

if __name__ == "__main__":
    unittest.main()
