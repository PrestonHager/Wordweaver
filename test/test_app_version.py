# test/test_app_version.py
#
# The About dialog, the MCP server and LIFT exports all give the version in the repository's VERSION file.

import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.append(str(SRC))

from PyQt6.QtWidgets import QApplication, QLabel, QMainWindow

import wwapi
from about import About
from app_version import VERSION, read_version
from exports import export_lift
from wordweaver_project import Project
from wwapi.mcp_server import Server

EXPECTED = (ROOT / "VERSION").read_text(encoding="utf-8").strip()

class TestReadVersion(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.modules = self.root / "src"
        self.modules.mkdir()

    def test_from_source_the_file_is_one_folder_up(self):
        (self.root / "VERSION").write_text("1.2.3\n", encoding="utf-8")
        self.assertEqual(read_version(self.modules), "1.2.3")

    def test_installed_the_file_is_next_to_the_modules(self):
        # That one wins, since the folder above an installed app isn't ours.
        (self.modules / "VERSION").write_text("1.2.3\n", encoding="utf-8")
        (self.root / "VERSION").write_text("9.9.9\n", encoding="utf-8")
        self.assertEqual(read_version(self.modules), "1.2.3")

    def test_a_missing_file_is_named_in_the_error(self):
        with self.assertRaisesRegex(FileNotFoundError, "VERSION"):
            read_version(self.modules)

class TestVersionShown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_version_is_the_repositorys(self):
        self.assertEqual(VERSION, EXPECTED)

    def test_about_dialog(self):
        window = QMainWindow()
        self.addCleanup(window.deleteLater)
        self.assertIn(f"Version {EXPECTED}", [found.text() for found in About(window).findChildren(QLabel)])

    def test_mcp_server_info(self):
        response = Server(wwapi.new("Test Project")).handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert response is not None
        self.assertEqual(response["result"]["serverInfo"]["version"], EXPECTED)

    def test_lift_producer(self):
        project = Project("Test Project")
        root = ET.fromstring(export_lift(project, project.add_language("Testish")))
        self.assertEqual(root.get("producer"), f"Wordweaver {EXPECTED}")

    def test_reading_the_version_doesnt_load_qt(self):
        # The wwapi command and MCP server start without Qt's widgets.
        code = "import sys, app_version; sys.exit(any(name.startswith('PyQt6') for name in sys.modules))"
        self.assertEqual(subprocess.run([sys.executable, "-c", code], env=dict(os.environ, PYTHONPATH=str(SRC))).returncode, 0)

if __name__ == '__main__':
    unittest.main()
