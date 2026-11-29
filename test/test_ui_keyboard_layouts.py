import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from keyboard import Layer, key
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestKeyboardLayoutEditor(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Tengwar")
        self.tinco = self.script.add_grapheme(name="tinco")
        self.parma = self.script.add_grapheme(name="parma")
        self.window = App(self.project)
        self.page = self.window.scripts_page
        self.card = self.page.keyboard_card
        self.window.nav_buttons["scripts"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        self.temp_dir.cleanup()

    def put(self, key_name: str, grapheme):
        # Click a key, then pick a Grapheme for it, like the user would.
        self.card.key_caps[key_name].click()
        index = self.card.grapheme_picker.findData(grapheme.id if grapheme is not None else None)
        self.assertGreaterEqual(index, 0)
        self.card.grapheme_picker.setCurrentIndex(index)
        self.card.grapheme_picker.activated.emit(index)

    def test_card_shows_the_picked_scripts_layout(self):
        self.assertIs(self.card.script, self.script)
        self.assertFalse(self.card.isHidden())
        self.assertEqual(self.card.count.text(), "0")
        self.assertEqual(self.card.name_input.placeholderText(), "Tengwar")
        # Every key in the shared model is drawn, and unmapped ones show what a US keyboard types.
        self.assertEqual(len(self.card.key_caps), 49)
        self.assertEqual((self.card.key_caps["AD01"].output, self.card.key_caps["AD01"].mapped), ("q", False))
        self.assertFalse(self.card.grapheme_picker.isEnabled())
        self.assertFalse(self.card.export_buttons[".keylayout"].isEnabled())
        # Without a Script, there's nothing to show.
        self.page.list_card.pick(None)
        self.assertTrue(self.card.isHidden())

    def test_keys_draw_drawn_graphemes_from_their_glyphs(self):
        # A drawn Grapheme's key shows its Glyph (#133), and an undrawn one shows its code point as text.
        from PyQt6.QtGui import QColor
        from glyphs import Contour, Outline, Point
        from script_text import DrawnGlyph
        self.put("AD01", self.tinco)
        self.put("AD02", self.parma)
        self.assertIsNone(self.card.key_caps["AD01"].written)
        square = Outline((Contour((Point(0, 0), Point(1000, 0), Point(1000, 800), Point(0, 800))),))
        self.project.glyphs.set_outline(self.tinco, square)
        self.page.script_card.changed.emit()
        cap = self.card.key_caps["AD01"]
        assert cap.written is not None
        self.assertIsInstance(cap.written.runs[0], DrawnGlyph)
        self.assertIsNone(self.card.key_caps["AD02"].written)
        # It's painted as a solid block in the text colour, in the middle of the key.
        image = cap.grab().toImage()
        center = image.pixelColor(image.width() // 2, image.height() // 2 + 4)
        self.assertEqual(center.name(), QColor(theme.color("text")).name())

    def test_map_keys_on_every_layer(self):
        self.put("AD01", self.tinco)
        self.assertIs(self.script.keyboard_layout.grapheme_at("AD01", Layer.BASE), self.tinco)
        self.assertEqual((self.card.key_caps["AD01"].output, self.card.key_caps["AD01"].mapped), ("", True))
        self.assertEqual(self.card.picked_label.text(), "Q on Base")
        self.assertTrue(self.card.clear_button.isEnabled())
        for layer, grapheme in ((Layer.SHIFT, self.parma), (Layer.ALTGR, self.tinco), (Layer.SHIFT_ALTGR, self.parma)):
            with self.subTest(layer=layer):
                self.card.layer_buttons[layer].click()
                self.assertIs(self.card.layer, layer)
                # The picked key stays picked, and shows what it types on this layer.
                self.assertIs(self.card.picked_key(), key("AD01"))
                self.assertEqual(self.card.grapheme_picker.currentData(), None)
                self.put("AD01", grapheme)
                self.assertIs(self.script.keyboard_layout.grapheme_at("AD01", layer), grapheme)
        self.assertEqual(self.card.count.text(), "4")
        self.card.layer_buttons[Layer.BASE].click()
        self.assertEqual(self.card.key_caps["AD01"].output, "")
        self.assertEqual(self.card.grapheme_picker.currentData(), self.tinco.id)
        # Picking nothing, or Clear Key, goes back to US QWERTY.
        self.put("AD01", None)
        self.assertIsNone(self.script.keyboard_layout.grapheme_at("AD01", Layer.BASE))
        self.card.layer_buttons[Layer.SHIFT].click()
        self.card.clear_button.click()
        self.assertIsNone(self.script.keyboard_layout.grapheme_at("AD01", Layer.SHIFT))
        self.assertEqual(self.card.key_caps["AD01"].output, "Q")
        self.assertFalse(self.card.clear_button.isEnabled())

    def test_edits_mark_the_project_changed(self):
        file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project.save(file)
        changed = mock.Mock()
        self.page.changed.connect(changed)
        self.put("AC01", self.parma)
        changed.assert_called()
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        loaded = Project.load(file)
        self.assertEqual(loaded.scripts.get(self.script.id).keyboard_layout.grapheme_at("AC01", Layer.BASE).id, self.parma.id)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_name(self):
        self.card.name_input.setText("Tengwar Mode")
        self.card.name_input.editingFinished.emit()
        self.assertEqual(self.script.keyboard_layout.name, "Tengwar Mode")
        self.card.name_input.setText("")
        self.card.name_input.editingFinished.emit()
        self.assertEqual(self.script.keyboard_layout.name, "Tengwar")

    def test_removing_a_grapheme_clears_its_keys(self):
        self.put("AD01", self.tinco)
        self.page.script_card.table.selectRow(0)
        self.page.script_card.remove_button.click()
        self.assertTrue(self.script.keyboard_layout.is_empty)
        self.assertEqual((self.card.key_caps["AD01"].output, self.card.count.text()), ("q", "0"))
        # And the picker only offers the Graphemes left.
        self.assertEqual(self.card.grapheme_picker.findData(self.tinco.id), -1)

    def test_switching_script_starts_fresh(self):
        self.put("AD01", self.tinco)
        self.card.layer_buttons[Layer.ALTGR].click()
        other = self.project.scripts.add("Runes")
        self.page.list_card.refresh()
        self.page.list_card.pick(other)
        self.assertIs(self.card.script, other)
        self.assertIs(self.card.layer, Layer.BASE)
        self.assertIsNone(self.card.picked_key())
        self.assertEqual(self.card.key_caps["AD01"].output, "q")

    def tengwar_orthography(self):
        # An Orthography for the Script, writing /t/ with tinco and /p/ with parma.
        orthography = self.project.languages[0].orthographies.add("Tengwar Mode", self.script)
        orthography.add_rule(["t"], [self.tinco])
        orthography.add_rule(["p"], [self.parma])
        return orthography

    def test_suggest_from_an_orthography(self):
        self.tengwar_orthography()
        # The picker finds Orthographies added since the page was built, and offers the Graphemes alone last.
        self.card.refresh()
        self.assertEqual([self.card.orthography_picker.itemText(n) for n in range(self.card.orthography_picker.count())],
                         ["Tengwar Mode (Testish)", "The Graphemes alone"])
        self.assertEqual(self.card.orthography_picker.currentIndex(), 0)
        # Picking the Graphemes alone sticks when the card's redrawn.
        self.card.orthography_picker.setCurrentIndex(1)
        self.card.orthography_picker.activated.emit(1)
        self.card.refresh()
        self.assertEqual(self.card.orthography_picker.currentIndex(), 1)
        self.card.orthography_picker.setCurrentIndex(0)
        self.card.orthography_picker.activated.emit(0)
        changed = mock.Mock()
        self.page.changed.connect(changed)
        with mock.patch.object(self.card, "ask_keep_or_replace") as ask:
            self.card.suggest_button.click()
        # An empty layout doesn't need asking.
        ask.assert_not_called()
        changed.assert_called()
        layout = self.script.keyboard_layout
        self.assertIs(layout.grapheme_at("AD05", Layer.BASE), self.tinco)
        self.assertIs(layout.grapheme_at("AD10", Layer.BASE), self.parma)
        self.assertEqual(self.card.count.text(), "2")
        self.assertEqual((self.card.key_caps["AD05"].mapped, self.card.suggest_status.text()), (True, "Suggested 2 keys."))
        self.assertFalse(self.card.suggest_status.isHidden())

    def test_suggest_asks_before_touching_mapped_keys(self):
        self.tengwar_orthography()
        self.card.refresh()
        self.put("AD05", self.parma)
        layout = self.script.keyboard_layout
        # Cancel leaves everything as it was.
        with mock.patch.object(self.card, "ask_keep_or_replace", return_value=None) as ask:
            self.card.suggest_button.click()
        ask.assert_called_once()
        self.assertEqual([(m.key.name, m.grapheme) for m in layout], [("AD05", self.parma)])
        # Keep fills in the free keys around it. Parma has a key, so only tinco is suggested, on Shift+T.
        with mock.patch.object(self.card, "ask_keep_or_replace", return_value="keep"):
            self.card.suggest_button.click()
        self.assertIs(layout.grapheme_at("AD05", Layer.BASE), self.parma)
        self.assertIs(layout.grapheme_at("AD05", Layer.SHIFT), self.tinco)
        self.assertEqual(self.card.suggest_status.text(), "Suggested 1 key.")
        with mock.patch.object(self.card, "ask_keep_or_replace", return_value="keep"):
            self.card.suggest_button.click()
        self.assertEqual(self.card.suggest_status.text(), "Every Grapheme already has a key.")
        # Replace starts over.
        with mock.patch.object(self.card, "ask_keep_or_replace", return_value="replace"):
            self.card.suggest_button.click()
        self.assertEqual([(m.key.name, m.layer, m.grapheme) for m in layout],
                         [("AD05", Layer.BASE, self.tinco), ("AD10", Layer.BASE, self.parma)])

    def test_suggest_from_the_graphemes_alone(self):
        # Without an Orthography, tinco and parma go by their names.
        self.assertEqual(self.card.orthography_picker.count(), 1)
        self.card.suggest_button.click()
        layout = self.script.keyboard_layout
        self.assertIs(layout.grapheme_at("AD05", Layer.BASE), self.tinco)
        self.assertIs(layout.grapheme_at("AD10", Layer.BASE), self.parma)

    def test_keep_or_replace_dialog(self):
        # The real dialog, answered by clicking its buttons.
        from PyQt6.QtWidgets import QAbstractButton

        def answer(text):
            def exec_(box):
                button = next(b for b in box.buttons() if b.text() == text or (text == "Cancel" and box.buttonRole(b) == QMessageBox.ButtonRole.RejectRole))
                assert isinstance(button, QAbstractButton)
                button.click()
                return 0
            return exec_
        for text, expected in (("Keep My Keys", "keep"), ("Replace All", "replace"), ("Cancel", None)):
            with self.subTest(text=text), mock.patch.object(QMessageBox, "exec", answer(text)):
                self.assertEqual(self.card.ask_keep_or_replace(), expected)

    def test_export_keylayout_with_instructions(self):
        self.put("AD01", self.tinco)
        file = os.path.join(self.temp_dir.name, "Tengwar.keylayout")
        button = self.card.export_buttons[".keylayout"]
        self.assertTrue(button.isEnabled())
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(file, "")) as ask, \
                mock.patch.object(QMessageBox, "information") as information:
            button.click()
        # It suggests the file name, saves the file, and says how to install it.
        self.assertEqual(ask.call_args.args[2], "Tengwar.keylayout")
        self.assertIn(b'<key code="12" output="&#xE000;"/>', Path(file).read_bytes())
        message = information.call_args.args[2]
        self.assertIn(file, message)
        self.assertIn("~/Library/Keyboard Layouts", message)
        # Cancelling saves nothing.
        os.remove(file)
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=("", "")), \
                mock.patch.object(QMessageBox, "information") as information:
            button.click()
        self.assertFalse(os.path.exists(file))
        information.assert_not_called()

    def test_export_klc_and_xkb(self):
        self.put("AD01", self.tinco)
        self.assertEqual(list(self.card.export_buttons), [".klc", ".keylayout", ""])
        cases = ((".klc", "Tengwar.klc", "\ufeff".encode("utf-16-le") + "KBD".encode("utf-16-le"), "Keyboard Layout Creator"),
                 ("", "tengwar", b"// Made with Wordweaver.", "setxkbmap tengwar"))
        for extension, file_name, start, instruction in cases:
            with self.subTest(file_name=file_name):
                button = self.card.export_buttons[extension]
                self.assertTrue(button.isEnabled())
                file = os.path.join(self.temp_dir.name, file_name)
                with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(file, "")) as ask, \
                        mock.patch.object(QMessageBox, "information") as information:
                    button.click()
                self.assertEqual(ask.call_args.args[2], file_name)
                self.assertTrue(Path(file).read_bytes().startswith(start))
                self.assertIn(instruction, information.call_args.args[2])

    def test_make_a_dead_key_and_set_following_keys(self):
        calma = self.script.add_grapheme(name="calma")
        self.card.refresh()
        layout = self.script.keyboard_layout
        # Nothing's picked, so a key can't be made dead yet.
        self.assertFalse(self.card.dead_button.isEnabled())
        self.assertFalse(self.card.following_button.isEnabled())
        self.put("AC01", self.tinco)
        self.assertTrue(self.card.dead_button.isEnabled())
        self.assertFalse(self.card.following_button.isEnabled())
        self.card.dead_button.click()
        self.assertTrue(layout.is_dead("AC01", Layer.BASE))
        self.assertTrue(self.card.key_caps["AC01"].dead)
        self.assertIn("dead key", self.card.key_caps["AC01"].toolTip())
        self.assertTrue(self.project.is_dirty)
        # Following Keys shows what keys type after it. Q has nothing set yet, so it types both.
        self.card.following_button.click()
        self.assertEqual(self.card.dead_spot, (key("AC01"), Layer.BASE))
        self.assertFalse(self.card.dead_banner.isHidden())
        self.assertIn("after the dead key A on Base", self.card.dead_label.text())
        self.assertTrue(self.card.dead_button.isHidden())
        self.assertIsNone(self.card.picked_key())
        self.card.key_caps["AD01"].click()
        self.assertEqual(self.card.picked_label.text(), "After A, Q on Base")
        self.assertEqual(self.card.grapheme_picker.itemText(0), "Nothing, so it types tinco, then 'q'")
        self.put("AD01", calma)
        self.assertIs(layout.dead_key("AC01", Layer.BASE).result("AD01", Layer.BASE), calma)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        cap = self.card.key_caps["AD01"]
        self.assertEqual((cap.output, cap.mapped), (calma.text, True))
        # Layers work for following keys too, and keys that type nothing can't follow it.
        self.card.set_layer(Layer.SHIFT)
        self.put("AD02", self.parma)
        self.assertIs(layout.dead_key("AC01", Layer.BASE).result("AD02", Layer.SHIFT), self.parma)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.card.set_layer(Layer.ALTGR)
        self.card.key_caps["AD03"].click()
        self.assertFalse(self.card.grapheme_picker.isEnabled())
        # Clear Key takes a result away.
        self.card.set_layer(Layer.SHIFT)
        self.card.key_caps["AD02"].click()
        self.assertTrue(self.card.clear_button.isEnabled())
        self.card.clear_button.click()
        self.assertIsNone(layout.dead_key("AC01", Layer.BASE).result("AD02", Layer.SHIFT))  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Done goes back, with the dead key picked again on its own layer.
        self.card.done_button.click()
        self.assertIsNone(self.card.dead_spot)
        self.assertTrue(self.card.dead_banner.isHidden())
        self.assertEqual((self.card.picked_key(), self.card.layer), (key("AC01"), Layer.BASE))
        # The keyboard shows what keys type on their own again.
        self.assertEqual(self.card.key_caps["AD01"].output, "q")
        # Unpressing Dead Key makes it a normal key again.
        self.assertTrue(self.card.dead_button.isChecked())
        self.card.dead_button.click()
        self.assertFalse(layout.is_dead("AC01", Layer.BASE))
        self.assertFalse(self.card.key_caps["AC01"].dead)

    def test_keys_that_type_nothing_cant_be_dead(self):
        self.card.set_layer(Layer.ALTGR)
        self.card.key_caps["AD01"].click()
        self.assertFalse(self.card.dead_button.isEnabled())

    def test_following_keys_close_when_the_dead_key_goes(self):
        self.card.set_layer(Layer.ALTGR)
        self.put("AD01", self.tinco)
        self.card.dead_button.click()
        self.card.following_button.click()
        self.assertIsNotNone(self.card.dead_spot)
        # Removing its Grapheme leaves it typing nothing on AltGr, so it stops being dead.
        self.script.remove_grapheme(self.tinco)
        self.card.refresh()
        self.assertIsNone(self.card.dead_spot)
        self.assertTrue(self.card.dead_banner.isHidden())

    def test_export_xkb_with_dead_keys_saves_the_xcompose_too(self):
        self.put("AC01", self.tinco)
        self.card.dead_button.click()
        self.card.following_button.click()
        self.put("AD01", self.parma)
        file = os.path.join(self.temp_dir.name, "tengwar")
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(file, "")), \
                mock.patch.object(QMessageBox, "information") as information:
            self.card.export_buttons[""].click()
        compose = Path(self.temp_dir.name, "tengwar.XCompose").read_text(encoding="utf-8")
        self.assertIn('<UE000> <U0071> : "\ue001"', compose)
        self.assertIn("tengwar.XCompose next to it", information.call_args.args[2])
        # Windows can't use characters past U+FFFF in dead keys, and says so.
        far = self.script.add_grapheme(0xF0000, "far")
        self.script.keyboard_layout.set_dead_result("AC01", Layer.BASE, "AD02", Layer.BASE, far)
        file = os.path.join(self.temp_dir.name, "Tengwar.klc")
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(file, "")), \
                mock.patch.object(QMessageBox, "information") as information:
            self.card.export_buttons[".klc"].click()
        self.assertIn("can't be exported for this system", information.call_args.args[2])
        self.assertIn("W on Base after the dead key A on Base was left out", information.call_args.args[2])

if __name__ == "__main__":
    unittest.main()
