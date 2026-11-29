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

if __name__ == "__main__":
    unittest.main()
