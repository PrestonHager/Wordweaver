# test/test_wwapi_cli.py

import contextlib
import io
import json
import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from test.test_wwapi_project import family  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from wwapi import cli

def run(*argv: str) -> tuple[int, str, str]:
    """Run `wwapi` with these arguments, and give back its exit code, stdout and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as exit:
            code = exit.code if isinstance(exit.code, int) else 1
    return code, out.getvalue(), err.getvalue()

class TestCli(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "family.wwproj")
        family(self.file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_an_operation_prints_its_result_as_json(self):
        code, out, _ = run(self.file, "summary")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["languages"], ["Proto-Test", "Test"])

    def test_arguments_are_options_named_after_the_parameters(self):
        code, out, _ = run(self.file, "language", "--name", "Proto-Test")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["name"], "Proto-Test")

    def test_an_error_goes_to_stderr_with_a_failing_exit_code(self):
        code, out, err = run(self.file, "language", "--name", "Klingon")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("Proto-Test", err)

    def test_operations_are_listed_in_the_help(self):
        code, out, _ = run("--help")
        self.assertEqual(code, 0)
        self.assertIn("summary", out)

    def test_save(self):
        code, out, _ = run(self.file, "save")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["saved"], self.file)

    def test_new_makes_a_project_file(self):
        file = path.join(self.temp_dir.name, "fresh.wwproj")
        code, out, _ = run("--new", "Fresh", file, "summary")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["name"], "Fresh")
        self.assertTrue(path.exists(file))

if __name__ == "__main__":
    unittest.main()
