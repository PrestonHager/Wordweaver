import os
import sys
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])


class TestClipboard(unittest.TestCase):
    """The Edit menu uses Qt's clipboard, so the window opens on a Linux machine without xclip, xsel or wl-clipboard,
    like a fresh desktop or the CI runner, where pyperclip raised while the window was being built."""

    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        clipboard = QApplication.clipboard()
        assert clipboard is not None
        self.clipboard = clipboard
        self.clipboard.clear()
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["p", "a"])
        self.window = App(self.project)

    def tearDown(self):
        self.clipboard.clear()
        self.window.project = None
        self.window.deleteLater()

    def test_the_window_opens_without_pyperclip(self):
        # pyperclip isn't a dependency any more, so nothing the window does can need a clipboard program.
        self.assertNotIn("pyperclip", sys.modules)
        self.assertIs(self.window.root.currentWidget(), self.window.workspace)

    def test_copy_puts_the_phoneme_inventory_on_the_clipboard(self):
        self.window.menu_actions["copy"].trigger()
        self.assertEqual(set(self.clipboard.text().split(", ")), {"p", "a"})

    def test_paste_is_off_while_the_clipboard_is_empty(self):
        self.assertFalse(self.window.menu_actions["paste"].isEnabled())
        self.clipboard.setText("p, a")
        self.window._update_main_view()
        self.assertTrue(self.window.menu_actions["paste"].isEnabled())


if __name__ == "__main__":
    unittest.main()
