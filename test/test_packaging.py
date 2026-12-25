# test/test_packaging.py
#
# The packaging files that link .wwproj files to the app (#348), and the check each build has to pass.
# Building the installer, AppImage and disk image is left to the Build workflow.

import base64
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

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.append(str(ROOT / "src"))

from updater_linux import signed_checksum
from updater_windows import RELAUNCH_ARGUMENTS, UPDATE_ARGUMENTS

def load_script(name: str):
    # packaging/ isn't a package, and the name `packaging` is a library's.
    spec = importlib.util.spec_from_file_location(f"wordweaver_{name}", PACKAGING / f"{name}.py")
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

class TestSigning(unittest.TestCase):
    def test_signpath_signs_the_files_the_build_makes(self):
        # SignPath refuses a file whose name, product name or version doesn't match.
        installer = (ROOT / "src" / "wordweaver.nsi").read_text(encoding="utf-8")
        self.assertIn('OutFile "dist\\Wordweaver-${VERSION}-windows-x86_64-setup.exe"', installer)
        self.assertIn('VIAddVersionKey "ProductName" "Wordweaver"', installer)
        self.assertIn('VIAddVersionKey "ProductVersion" "${VERSION}"', installer)
        app = (ROOT / "Wordweaver.spec").read_text(encoding="utf-8")
        self.assertIn("StringStruct('ProductName', 'Wordweaver')", app)
        self.assertIn("StringStruct('ProductVersion', VERSION)", app)
        namespace = "{http://signpath.io/artifact-configuration/v1}"
        for name, path in (("app", "Wordweaver.exe"), ("installer", "Wordweaver-*-windows-x86_64-setup.exe")):
            with self.subTest(name=name):
                [file] = ElementTree.parse(PACKAGING / "windows" / f"signpath-{name}.xml").getroot().iter(f"{namespace}pe-file")
                self.assertEqual((file.get("path"), file.get("product-name"), file.get("product-version")), (path, "Wordweaver", "${version}"))

    def test_unsigned_files_stay_out_of_the_release(self):
        workflow = (ROOT / ".github" / "workflows" / "python-app-build.yml").read_text(encoding="utf-8")
        names = re.findall(r"actions/upload-artifact@\S+\s+with:\s+(?:#[^\n]*\s+)*name: (\S+)", workflow)
        self.assertEqual(names, ["unsigned-app", "unsigned-installer", "wordweaver-${{"])
        self.assertIn("pattern: wordweaver-*\n", workflow)

class TestUpdates(unittest.TestCase):
    def setUp(self):
        self.make_appcast = load_script("make_appcast")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.key = Ed25519PrivateKey.from_private_bytes(b"w" * 32)
        self.version = "0.4.0-beta.2"
        self.builds = {"appcast-windows.xml": f"Wordweaver-{self.version}-windows-x86_64-setup.exe",
                       "appcast-macos.xml": f"Wordweaver-{self.version}-macos.dmg",
                       "appcast-macos-intel.xml": f"Wordweaver-{self.version}-macos-intel.dmg"}
        for name in (*self.builds.values(), f"Wordweaver-{self.version}-linux-x86_64.AppImage"):
            (self.folder / name).write_bytes(name.encode())

    def test_each_feed_has_its_signed_build(self):
        self.make_appcast.write_feeds(self.folder, self.version, "<h3>Added</h3> <p>/ʃ/ & more</p>", self.key)
        sparkle = "{http://www.andymatuschak.org/xml-namespaces/sparkle}"
        for feed, build in self.builds.items():
            with self.subTest(feed=feed):
                [item] = ElementTree.parse(self.folder / feed).getroot().iter("item")
                # Sparkle ignores what's after a dash, so it would take this for 0.4.0.
                self.assertEqual(item.findtext(f"{sparkle}version"), "0.4.0beta.2")
                self.assertEqual(item.findtext(f"{sparkle}shortVersionString"), self.version)
                self.assertEqual(item.findtext("description"), "<h3>Added</h3> <p>/ʃ/ & more</p>")
                [enclosure] = item.iter("enclosure")
                self.assertEqual(enclosure.get("url"), f"https://github.com/PrestonHager/Wordweaver/releases/download/v{self.version}/{build}")
                self.assertEqual(enclosure.get("length"), str(len(build)))
                self.key.public_key().verify(base64.b64decode(enclosure.get(f"{sparkle}edSignature") or ""), build.encode())

    def test_the_app_accepts_the_linux_signature(self):
        self.make_appcast.write_feeds(self.folder, self.version, "", self.key)
        text = (self.folder / f"Wordweaver-{self.version}-linux-x86_64.AppImage.sig").read_text(encoding="ascii")
        self.assertEqual(signed_checksum(text, self.version, self.make_appcast.public_key(self.key)), text.splitlines()[1])

    def test_a_key_the_app_doesnt_have_stops_the_release(self):
        key_file = self.folder / "key.txt"
        notes = self.folder / "notes.html"
        notes.write_text("notes", encoding="utf-8")
        with mock.patch.object(self.make_appcast, "PUBLIC_KEY_FILE", key_file), \
                mock.patch.dict("os.environ", UPDATE_SIGNING_KEY=base64.b64encode(b"w" * 32).decode()), \
                mock.patch.object(sys, "argv", ["make_appcast.py", str(self.folder), self.version, str(notes)]):
            key_file.write_text(self.make_appcast.public_key(Ed25519PrivateKey.from_private_bytes(b"x" * 32)), encoding="ascii")
            with self.assertRaises(SystemExit):
                self.make_appcast.main()
            self.assertFalse((self.folder / "appcast-windows.xml").exists())
            key_file.write_text(self.make_appcast.public_key(self.key) + "\n", encoding="ascii")
            self.make_appcast.main()
        self.assertTrue((self.folder / "appcast-windows.xml").exists())

    def test_the_installer_knows_the_arguments_the_app_gives_it(self):
        script = (ROOT / "src" / "wordweaver.nsi").read_text(encoding="utf-8")
        for argument in {*UPDATE_ARGUMENTS.split(), *RELAUNCH_ARGUMENTS.split()} - {"/S"}:
            self.assertIn(f'${{GetOptions}} $R0 "{argument}" $R1', script)

class TestSmokeTest(unittest.TestCase):
    def setUp(self):
        self.smoke_test = load_script("smoke_test")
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
