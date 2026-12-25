# test/test_self_test.py
#
# `--self-test` (#348): the release builds run it to check they have every module and data file.
# It changes platformdirs and Qt for its whole process, so these run it in one of its own.

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.append(str(SRC))

from self_test import ON_DEMAND_MODULES

# Runs first in the process: anything that reaches for the network, or for the user's folders or settings, fails and is named at the end.
GUARD = """
import atexit, os, sys
import platformdirs
from PyQt6 import QtCore
found = []
def watch(event, args):
    if event in ("socket.connect", "socket.getaddrinfo") or event == "open" and any(str(args[0]).startswith(d) for d in folders):
        found.append(f"{event} {args[0]!r} {args[1:]}")
        raise RuntimeError(found[-1])
folders = [str(getattr(platformdirs, f"user_{name}_path")("Wordweaver", False)) for name in ("cache", "log", "data")]
sys.path.insert(0, SRC)
sys.addaudithook(watch)
"""

def run_python(code: str, *args: str) -> subprocess.CompletedProcess:
    env = {name: value for name, value in os.environ.items() if name != "QT_QPA_PLATFORM"}
    return subprocess.run([sys.executable, "-c", code, *args], capture_output=True, text=True, timeout=300, env=env, cwd=ROOT)

class TestSelfTest(unittest.TestCase):
    def test_it_passes_without_the_network_or_the_users_files(self):
        done = run_python(f"SRC = {str(SRC)!r}\n" + GUARD + """
import runpy
sys.argv = ["main.py", "--self-test"]
try:
    runpy.run_path(os.path.join(SRC, "main.py"), run_name="__main__")
except SystemExit as e:
    code = e.code
from PyQt6.QtWidgets import QApplication
print("PLATFORM", QApplication.platformName(), "VISIBLE", [w for w in QApplication.topLevelWidgets() if w.isVisible()])
print("SETTINGS", QtCore.QSettings.__name__)
print("FOUND", found)
sys.exit(code)
""")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(done.stdout.count("ok: "), 5, done.stdout)
        self.assertIn("PLATFORM offscreen VISIBLE []", done.stdout)
        self.assertIn("SETTINGS TemporarySettings", done.stdout)
        self.assertIn("FOUND []", done.stdout)

    def run_without(self, module: str, *args: str) -> subprocess.CompletedProcess:
        # Run it with a module missing, like a build that left it out.
        return run_python(f"SRC = {str(SRC)!r}\n" + GUARD + f"""
import runpy
sys.modules[{module!r}] = None
sys.argv = ["main.py", "--self-test"]
runpy.run_path(os.path.join(SRC, "main.py"), run_name="__main__")
""", *args)

    def test_a_missing_on_demand_module_fails(self):
        done = self.run_without("reportlab.platypus")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("FAILED to export a font and PDFs", done.stdout)
        # The other checks still ran.
        self.assertIn("ok: open the default Project", done.stdout)

    def test_a_missing_module_that_main_imports_fails_without_an_unhandled_error(self):
        # An unhandled error would open a dialog in a windowed Windows build, and wait there.
        done = self.run_without("lexicon_page")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("FAILED to open the default Project", done.stdout)
        self.assertEqual(done.stderr, "")

    def test_it_covers_the_specs_hidden_imports(self):
        # The spec only lists modules by name that are loaded on demand, so the self test should load each of them.
        spec = (ROOT / "Wordweaver.spec").read_text(encoding="utf-8")
        names = [name for line in spec.splitlines() if line.startswith("hiddenimports") for name in re.findall(r"'([\w.]+)'", line.split(" + ")[0])]
        self.assertIn("font_export", names)
        self.assertLessEqual(set(names), set(ON_DEMAND_MODULES))

if __name__ == "__main__":
    unittest.main()
