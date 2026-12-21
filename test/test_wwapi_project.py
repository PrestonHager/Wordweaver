# test/test_wwapi_project.py

import json
import os
import sys
import tempfile
import time
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from lexicon import Form
from wordweaver_project import LanguageKind, Project
from wwapi import Ambiguous, Conflict, Invalid, NotFound, WWError

def family(file: str) -> Project:
    """A small family saved to `file`: Proto-Test with two Entries, and a daughter Test."""
    project = Project("Family")
    proto = project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
    proto.description = "The ancestor"
    proto.inventory.set_symbols(["k", "t", "a", "i"])
    proto.lexicon.add(Form.parse("kata"), ["dog"])
    proto.lexicon.add(Form.parse("ti"), ["water"])
    project.add_daughter(proto, "Test")
    project.save(file)
    return project

def touch_later(file: str):
    # Make sure the file looks changed on disk, even on file systems with coarse timestamps.
    stat = os.stat(file)
    os.utime(file, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))

class TestProject(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "family.wwproj")
        family(self.file)
        self.ww = wwapi.open(self.file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_summary_lists_languages_links_and_out_of_date_ones(self):
        summary = self.ww.summary()
        self.assertEqual(summary["name"], "Family")
        self.assertEqual(summary["languages"], ["Proto-Test", "Test"])
        self.assertEqual(summary["links"], [{"parent": "Proto-Test", "daughter": "Test"}])
        self.assertEqual(summary["scripts"], [])
        # The daughter has never been Recalculated.
        self.assertEqual(summary["out_of_date"], ["Test"])
        json.dumps(summary)

    def test_language_gives_its_settings_as_plain_data(self):
        proto = self.ww.language("Proto-Test")
        self.assertEqual(proto["name"], "Proto-Test")
        self.assertEqual(proto["kind"], "proto-language")
        self.assertEqual(proto["description"], "The ancestor")
        self.assertEqual(proto["parents"], [])
        self.assertEqual(proto["daughters"], ["Test"])
        self.assertFalse(proto["out_of_date"])
        self.assertEqual(proto["phonemes"], ["k", "t", "a", "i"])
        self.assertEqual(proto["entries"], 2)
        self.assertEqual(proto["orthographies"], [])
        self.assertIsNone(proto["stress"])
        self.assertIsInstance(proto["id"], int)
        json.dumps(proto)

    def test_a_language_can_be_named_by_id(self):
        proto = self.ww.language("Proto-Test")
        self.assertEqual(self.ww.language(proto["id"])["name"], "Proto-Test")
        self.assertEqual(self.ww.language(str(proto["id"]))["name"], "Proto-Test")

    def test_languages_lists_every_language(self):
        self.assertEqual([language["name"] for language in self.ww.languages()], ["Proto-Test", "Test"])

    def test_a_name_that_matches_nothing_lists_the_candidates(self):
        with self.assertRaises(NotFound) as caught:
            self.ww.language("Klingon")
        self.assertIn("Proto-Test", str(caught.exception))
        self.assertIn("Test", str(caught.exception))
        self.assertIsInstance(caught.exception, WWError)

    def test_a_name_that_matches_several_lists_them(self):
        project = Project.load(self.file)
        project.add_language("Test")
        project.save()
        self.ww.reload()
        with self.assertRaises(Ambiguous) as caught:
            self.ww.language("Test")
        self.assertIn("Test", str(caught.exception))

    def test_names_ignore_case_when_nothing_matches_exactly(self):
        self.assertEqual(self.ww.language("proto-test")["name"], "Proto-Test")

    def test_save_and_reopen_keeps_the_project(self):
        self.ww.save()
        self.assertEqual(wwapi.open(self.file).summary()["languages"], ["Proto-Test", "Test"])

    def test_save_refuses_when_the_file_changed_on_disk(self):
        other = Project.load(self.file)
        other.add_language("Saved by the app")
        other.save()
        touch_later(self.file)
        with self.assertRaises(Conflict):
            self.ww.save()
        # Nothing was lost: the app's save is still there.
        self.assertIn("Saved by the app", [language.name for language in Project.load(self.file).languages])

    def test_force_saves_over_a_changed_file(self):
        other = Project.load(self.file)
        other.add_language("Saved by the app")
        other.save()
        touch_later(self.file)
        self.ww.save(force=True)
        self.assertNotIn("Saved by the app", [language.name for language in Project.load(self.file).languages])

    def test_reload_picks_up_the_new_file(self):
        other = Project.load(self.file)
        other.add_language("Saved by the app")
        other.save()
        touch_later(self.file)
        self.ww.reload()
        self.assertIn("Saved by the app", self.ww.summary()["languages"])
        # After a reload the new file is the one we opened, so saving works again.
        self.ww.save()

    def test_open_a_missing_file_is_not_found(self):
        with self.assertRaises(NotFound):
            wwapi.open(path.join(self.temp_dir.name, "missing.wwproj"))

    def test_open_a_file_that_isnt_a_project_is_invalid(self):
        junk = path.join(self.temp_dir.name, "junk.wwproj")
        with open(junk, "wb") as file:
            file.write(b"not a project")
        with self.assertRaises(Invalid):
            wwapi.open(junk)

    def test_new_makes_an_empty_project_that_saves_to_a_path(self):
        file = path.join(self.temp_dir.name, "new.wwproj")
        ww = wwapi.new("Fresh", file)
        self.assertEqual(ww.summary()["languages"], [])
        ww.save()
        self.assertEqual(wwapi.open(file).summary()["name"], "Fresh")

    def test_new_without_a_path_cant_save(self):
        with self.assertRaises(Invalid):
            wwapi.new("Fresh").save()

    def test_new_refuses_to_overwrite_a_file(self):
        with self.assertRaises(Conflict):
            wwapi.new("Fresh", self.file)

if __name__ == "__main__":
    unittest.main()
