# test/test_ui_input_method.py

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from input_method_export import FCITX5
from lexicon import Form
from logography_seed import seed_candidates, seed_logography
from main import App
from orthography import WritingSystemType
from texts import WordToken
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class InputMethodTestCase(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        for symbol in ("ʔ", "ə", "ŋ", "a", "s", "o", "l", "m", "i"):
            self.language.inventory.add(symbol)
        lexicon = self.language.lexicon
        self.sun = lexicon.add(Form(["ʔ", "ə", "ŋ", "a"]), ["sun"])
        self.sunny = lexicon.add(Form(["s", "o", "l"]), ["sunny"])
        self.see = lexicon.add(Form(["m", "i"]), ["see"])
        self.glyphs = self.project.scripts.add("Glyphs")
        self.logography = self.language.orthographies.add("Glyphs", self.glyphs, WritingSystemType.LOGOGRAPHY)
        self.seeded = {s.entry.id: s for s in seed_logography(self.logography, seed_candidates(self.language, self.logography))}
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def logogram(self, entry) -> str:
        text = self.seeded[entry.id].grapheme.text
        assert text is not None
        return text

class TestTextsInputMethod(InputMethodTestCase):
    def setUp(self):
        super().setUp()
        self.text = self.language.texts.add("Story")
        self.page = self.window.texts_page
        self.card = self.page.text_card
        self.window.nav_buttons["texts"].click()
        self.page.refresh()
        self.page.list_card.pick(self.text)
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findText("Glyphs"))
        self.field = self.card.words_input
        self.ime = self.card.ime
        self.popup = self.ime.popup

    def shown(self) -> list[str]:
        # The Logograms the popup lists, in order.
        return [logogram.text() for row, _, logogram, _ in self.popup.rows if not row.isHidden()]

    def test_typing_a_reading_shows_ranked_candidates(self):
        self.assertTrue(self.ime.action.isVisible())
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertTrue(self.ime.composing)
        self.assertFalse(self.popup.isHidden())
        self.assertEqual(self.field.text(), "sun")
        self.assertEqual(self.shown(), [self.logogram(self.sun), self.logogram(self.sunny)])
        self.assertEqual(self.popup.reading.text(), "sun")
        self.assertIn("sun", self.popup.rows[0][3].text())

    def test_space_picks_and_the_word_is_read_back(self):
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(self.field, Qt.Key.Key_Space)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), self.logogram(self.sun))
        self.assertFalse(self.ime.composing)
        self.assertTrue(self.popup.isHidden())
        # Space after a picked Logogram is a space between words.
        QTest.keyClick(self.field, Qt.Key.Key_Space)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClicks(self.field, "see")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(self.field, Qt.Key.Key_1)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), f"{self.logogram(self.sun)} {self.logogram(self.see)}")
        self.card.add_button.click()
        sentence = self.text.sentences[0]
        self.assertEqual(sentence.tokens, (WordToken(self.sun.id), WordToken(self.see.id)))
        # Each pick ranks the Logogram higher next time, and is saved with the Project.
        self.assertEqual(self.logography.input_method.picks(self.seeded[self.sun.id].rule_id), 1)

    def test_a_number_picks_that_candidate(self):
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        # There's no third candidate, so 3 does nothing.
        QTest.keyClick(self.field, Qt.Key.Key_3)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), "sun")
        QTest.keyClick(self.field, Qt.Key.Key_2)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), self.logogram(self.sunny))
        # The pick moves sunny up among the ones that start with "s".
        QTest.keyClicks(self.field, "s")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.shown()[0], self.logogram(self.sunny))

    def test_arrows_move_the_highlight(self):
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(self.field, Qt.Key.Key_Down)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.ime.composition.highlighted if self.ime.composition else None, 1)
        self.assertTrue(self.popup.rows[1][0].property("highlighted"))
        QTest.keyClick(self.field, Qt.Key.Key_Space)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), self.logogram(self.sunny))

    def test_backspace_edits_the_reading(self):
        QTest.keyClicks(self.field, "seex")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.shown(), [])
        self.assertFalse(self.popup.none.isHidden())
        QTest.keyClick(self.field, Qt.Key.Key_Backspace)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), "see")
        self.assertEqual(self.shown(), [self.logogram(self.see)])
        for _ in range(3):
            QTest.keyClick(self.field, Qt.Key.Key_Backspace)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), "")
        self.assertFalse(self.ime.composing)
        self.assertTrue(self.popup.isHidden())

    def test_enter_keeps_the_letters(self):
        presses = []
        self.field.returnPressed.connect(lambda: presses.append(self.field.text()))
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(self.field, Qt.Key.Key_Return)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        # The Enter only ends the reading. The next one saves the Sentence, as usual.
        self.assertEqual(presses, [])
        self.assertEqual(self.field.text(), "sun")
        self.assertFalse(self.ime.composing)
        QTest.keyClick(self.field, Qt.Key.Key_Return)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(presses, ["sun"])

    def test_escape_drops_the_letters(self):
        self.field.setText("x ")
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(self.field, Qt.Key.Key_Escape)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), "x ")
        self.assertTrue(self.popup.isHidden())

    def test_space_without_candidates_types_a_space(self):
        QTest.keyClicks(self.field, "zz")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(self.field, Qt.Key.Key_Space)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.field.text(), "zz ")
        self.assertFalse(self.ime.composing)

    def test_it_can_be_turned_off(self):
        self.ime.action.trigger()
        self.assertFalse(self.ime.enabled)
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertFalse(self.ime.composing)
        self.assertEqual(self.field.text(), "sun")
        self.ime.action.trigger()
        self.assertTrue(self.ime.enabled)

    def test_only_logographies_have_it(self):
        latin = self.project.scripts.add_from_preset("Latin")
        self.language.orthographies.add("Romanization", latin)
        self.card.refresh()
        self.card.view_picker.setCurrentIndex(self.card.view_picker.findText("Romanization"))
        self.assertFalse(self.ime.action.isVisible())
        QTest.keyClicks(self.field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertFalse(self.ime.composing)
        self.assertEqual(self.field.text(), "sun")

class TestInputMethodCard(InputMethodTestCase):
    def setUp(self):
        super().setUp()
        self.page = self.window.orthography_page
        self.window.nav_buttons["orthographies"].click()
        self.page.list_card.pick(self.logography)
        self.card = self.page.input_method_card

    def row_of(self, entry) -> int:
        rule_id = self.seeded[entry.id].rule_id
        return next(row for row in range(self.card.table.rowCount())
                    if self.card.table.item(row, 0).data(Qt.ItemDataRole.UserRole) == rule_id)  # pyright: ignore[reportOptionalMemberAccess]  Every row has one.

    def readings_of(self, entry) -> str:
        return self.card.table.item(self.row_of(entry), 2).text()  # pyright: ignore[reportOptionalMemberAccess]  Every row has one.

    def test_only_logographies_show_it(self):
        self.assertFalse(self.card.isHidden())
        self.assertEqual(self.card.table.rowCount(), 3)
        self.assertEqual(self.card.count.text(), "3")
        self.assertEqual(self.readings_of(self.sun), "qenga (Form), sun (Gloss)")
        self.logography.writing_system_type = WritingSystemType.ALPHABET
        self.page.refresh()
        self.assertTrue(self.card.isHidden())

    def test_custom_readings(self):
        self.card.table.selectRow(self.row_of(self.sun))
        self.card.custom_input.setText("Sol, hel")
        self.card.set_button.click()
        self.assertEqual(self.logography.input_method.custom_readings(self.seeded[self.sun.id].rule_id), ("sol", "hel"))
        self.assertIn("sol (Custom), hel (Custom)", self.readings_of(self.sun))
        # Picking it again shows them, ready to change.
        self.card.table.clearSelection()
        self.card.table.selectRow(self.row_of(self.sun))
        self.assertEqual(self.card.custom_input.text(), "sol, hel")
        self.card.custom_input.setText("!!")
        self.card.set_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.assertEqual(self.logography.input_method.custom_readings(self.seeded[self.sun.id].rule_id), ("sol", "hel"))

    def test_reading_sources(self):
        self.card.gloss_check.setChecked(False)
        self.assertFalse(self.logography.input_method.gloss_readings)
        self.assertEqual(self.readings_of(self.sun), "qenga (Form)")
        latin = self.project.scripts.add_from_preset("Latin")
        roman = self.language.orthographies.add("Romanization", latin)
        for phonemes, text in (("s", "s"), ("o", "o"), ("l", "l")):
            roman.add_rule(phonemes, roman.parse_graphemes(text))
        self.card.refresh()
        self.card.orthography_picker.setCurrentIndex(self.card.orthography_picker.findText("Romanization"))
        self.card.orthography_picker.activated.emit(self.card.orthography_picker.currentIndex())
        self.assertEqual(self.logography.input_method.reading_orthography_id, roman.id)
        # sunny's spelling is the same as its Form's reading, so it's listed once.
        self.assertEqual(self.readings_of(self.sunny), "sol (Form)")

    def test_try_it(self):
        QTest.keyClicks(self.card.try_input, "see")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(self.card.try_input, Qt.Key.Key_Space)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(self.card.try_input.text(), self.logogram(self.see))

    def test_read_back_box_has_it_too(self):
        field = self.page.read_card.text_input
        QTest.keyClicks(field, "sun")  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        QTest.keyClick(field, Qt.Key.Key_Space)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, the stubs only list it for a QWindow.
        self.assertEqual(field.text(), self.logogram(self.sun))

    def test_export(self):
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "glyphs.fcitx5.txt")
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(file, "")), \
                    mock.patch.object(QMessageBox, "information") as told:
                self.card.export_buttons[FCITX5.name].click()
            self.assertTrue(Path(file).read_text(encoding="utf-8").startswith("# Made with Wordweaver."))
            self.assertTrue((Path(folder) / "glyphs.conf").exists())
            message = told.call_args.args[2]
            self.assertIn("libime_tabledict", message)
            self.assertIn("glyphs.conf next to it", message)

class TestKeyboardCardLink(InputMethodTestCase):
    def test_the_keyboard_card_points_to_the_input_method(self):
        scripts = self.window.scripts_page
        self.window.nav_buttons["scripts"].click()
        scripts.list_card.pick(self.glyphs)
        card = scripts.keyboard_card
        self.assertFalse(card.input_method_banner.isHidden())
        self.assertIn("Glyphs is a logography", card.input_method_note.text())
        self.assertIn("Open Input Method", card.input_method_note.text())
        self.assertFalse(card.input_method_button.isHidden())
        card.input_method_button.click()
        self.assertIs(self.window.pages.currentWidget(), self.window.orthography_page)
        self.assertIs(self.window.orthography_page.list_card.picked(), self.logography)
        self.assertFalse(self.window.orthography_page.input_method_card.isHidden())

    def test_other_scripts_dont(self):
        latin = self.project.scripts.add_from_preset("Latin")
        scripts = self.window.scripts_page
        scripts.set_project(self.project)
        scripts.list_card.pick(latin)
        self.assertTrue(scripts.keyboard_card.input_method_banner.isHidden())

if __name__ == '__main__':
    unittest.main()
