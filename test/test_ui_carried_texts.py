import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication

from main import App
from texts import PunctuationToken, WordToken
from texts_page import EDITED_NOTE
from theme import theme
from wordweaver_project import LanguageKind, Project

app = QApplication.instance() or QApplication([])

class TestCarriedTextsPage(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["m", "i", "r", "a", "k", "t"])
        self.sees = self.proto.lexicon.add("mira", ["see"])
        self.cat = self.proto.lexicon.add("kat", ["cat"])
        self.story = self.proto.texts.add("Story")
        self.story.add_sentence([WordToken(self.cat.id), WordToken(self.sees.id), PunctuationToken(".")], "The cat sees.")
        self.daughter = self.project.add_daughter(self.proto, "Test")
        link = self.project.descents.links_into(self.daughter)[0]
        self.project.descents.add_sound_change(link, "a > e")
        self.window = App(self.project)
        self.page = self.window.texts_page
        self.card = self.page.text_card

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        # Really delete it now, since there's no event loop to do it, so later tests don't restyle a pile of old windows.
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

    def open_texts(self, language):
        self.window._open_page("texts", language)
        self.assertIs(self.window.pages.currentWidget(), self.page)
        self.assertIs(self.page.language, language)

    def rows(self) -> list[str]:
        return [self.card.list.item(row).text() for row in range(self.card.list.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_carry_a_text_and_read_it_in_the_daughter(self):
        self.open_texts(self.proto)
        self.assertIs(self.card.text, self.story)
        self.assertFalse(self.card.carry_box.isChecked())
        self.assertTrue(self.card.carried_note.isHidden())
        self.assertTrue(self.card.rebuild_button.isHidden())
        self.card.carry_box.setChecked(True)
        self.assertTrue(self.story.carried)
        self.window.recalculate(self.daughter)
        self.assertIn("1 carried Text rebuilt.", self.window.status_bar.currentMessage())
        self.open_texts(self.daughter)
        copy = self.daughter.texts.copy_of(self.story.id)
        self.assertIs(self.card.text, copy)
        self.assertEqual(self.card.title.text(), "Story")
        self.assertFalse(self.card.carried_note.isHidden())
        self.assertIn("Carried from Story in Proto-Test", self.card.carried_note.text())
        self.assertTrue(self.card.carry_box.isChecked())
        self.assertFalse(self.card.rebuild_button.isHidden())
        self.assertEqual(self.rows(), ["1. ket mire.\n    ‘The cat sees.’"])

    def test_edit_a_carried_sentence_and_rebuild_it(self):
        self.proto.texts.set_carried(self.story)
        self.project.recalculate(self.daughter)
        self.open_texts(self.daughter)
        self.card.pick(self.card.text.sentences[0])  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.assertFalse(self.card.rebuild_button.isEnabled())
        self.card.translation_input.setText("A cat sees.")
        self.card.update_button.click()
        self.assertIn(EDITED_NOTE, self.rows()[0])
        self.assertTrue(self.card.rebuild_button.isEnabled())
        # Recalculating keeps it.
        self.window.recalculate(self.daughter)
        self.assertIn("A cat sees.", self.rows()[0])
        self.card.pick(self.card.text.sentences[0])  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.card.rebuild_button.click()
        self.assertNotIn(EDITED_NOTE, self.rows()[0])
        self.assertFalse(self.card.rebuild_button.isEnabled())
        self.window.recalculate(self.daughter)
        self.assertIn("The cat sees.", self.rows()[0])

    def test_a_copy_whose_text_is_gone(self):
        self.proto.texts.set_carried(self.story)
        self.project.recalculate(self.daughter)
        self.proto.texts.remove(self.story)
        self.open_texts(self.daughter)
        self.assertIn("gone from its parent", self.card.carried_note.text())
        self.window.recalculate(self.daughter)
        self.assertTrue(self.card.carried_note.isHidden())
        self.assertTrue(self.card.rebuild_button.isHidden())

if __name__ == '__main__':
    unittest.main()
