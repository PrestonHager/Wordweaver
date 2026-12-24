# test/test_packaging.py
#
# The packaging files that link .wwproj files to the app (#348), and the check each build has to pass.
# Building the installer, AppImage and disk image is left to the Build workflow.

import importlib.util
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"
MIME_TYPE = "application/x-wordweaver-project"

def load_smoke_test():
    # packaging/ isn't a package, and the name `packaging` is a library's.
    spec = importlib.util.spec_from_file_location("wordweaver_smoke_test", PACKAGING / "smoke_test.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class TestFileType(unittest.TestCase):
    def test_linux_opens_the_mime_type_with_the_app(self):
        lines = (PACKAGING / "linux" / "com.prestonhager.wordweaver.desktop").read_text(encoding="utf-8").splitlines()
        self.assertIn("Exec=Wordweaver %f", lines)
        self.assertIn(f"MimeType={MIME_TYPE};", lines)
        mime = ElementTree.parse(PACKAGING / "linux" / "com.prestonhager.wordweaver.xml").getroot()
        namespace = "{http://www.freedesktop.org/standards/shared-mime-info}"
        found = mime.find(f"{namespace}mime-type")
        assert found is not None
        self.assertEqual(found.get("type"), MIME_TYPE)
        self.assertEqual([glob.get("pattern") for glob in found.iter(f"{namespace}glob")], ["*.wwproj"])

    def test_macos_uses_the_same_mime_type(self):
        self.assertIn(f"'public.mime-type': ['{MIME_TYPE}']", (ROOT / "Wordweaver.spec").read_text(encoding="utf-8"))

    def test_the_windows_uninstaller_only_removes_its_own_file_type(self):
        script = (ROOT / "src" / "wordweaver.nsi").read_text(encoding="utf-8")
        install, uninstall = script.split('Section "Uninstall"')
        self.assertIn('\'"$INSTDIR\\Wordweaver.exe" "%1"\'', install)
        # The extension's own keys only go when nothing else is in them, and its default program only when that's Wordweaver.
        deletes = [line.strip() for line in uninstall.splitlines() if "DeleteRegKey" in line and ".wwproj" in line]
        self.assertEqual(len(deletes), 2)
        for line in deletes:
            self.assertTrue(line.startswith("DeleteRegKey /ifempty "), line)
        self.assertRegex(uninstall, re.compile(r'StrCmp \$0 "\$\{PROGID\}" 0 \+2\s+DeleteRegValue HKLM "Software\\Classes\\\.wwproj" ""'))

class TestSmokeTest(unittest.TestCase):
    def setUp(self):
        self.smoke_test = load_smoke_test()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = Path(folder.name) / "app.py"

    def run_with(self, code: str) -> list[str]:
        self.app.write_text(code, encoding="utf-8")
        return self.smoke_test.run([sys.executable, str(self.app)], None)

    def test_it_runs_the_self_test(self):
        self.assertEqual(self.run_with("import sys\nsys.exit(0 if sys.argv[1:] == ['--self-test'] else 3)"), [])

    def test_a_failed_self_test_is_a_problem_with_its_output(self):
        problems = self.run_with("print('FAILED to export')\nraise SystemExit(1)")
        self.assertEqual(len(problems), 1)
        self.assertIn("exited with 1", problems[0])
        self.assertIn("FAILED to export", problems[0])

    def test_one_that_never_exits_is_a_problem(self):
        with mock.patch.object(self.smoke_test, "SELF_TEST_SECONDS", 3):
            problems = self.run_with("import time\ntime.sleep(60)")
        self.assertEqual(len(problems), 1)
        self.assertIn("didn't exit", problems[0])

if __name__ == "__main__":
    unittest.main()
