# test/test_descriptors.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descriptors import Descriptor, Descriptors
from wordweaver_project import Project

class TestDescriptors(unittest.TestCase):
    def setUp(self):
        self.descriptors = Descriptors()

    def test_add_them_in_order(self):
        self.descriptors.add("Era", "Bronze Age")
        self.descriptors.add("Region", "The coast")
        self.descriptors.add("Speakers", index=0)
        self.assertEqual(list(self.descriptors), [Descriptor("Speakers", ""), Descriptor("Era", "Bronze Age"), Descriptor("Region", "The coast")])
        self.assertEqual(len(self.descriptors), 3)
        self.assertEqual(self.descriptors.value("era"), "Bronze Age")
        self.assertIsNone(self.descriptors.value("Script"))

    def test_names_are_trimmed_and_must_be_new_and_not_blank(self):
        self.descriptors.add("  Era ", " Bronze Age ")
        self.assertEqual(self.descriptors[0], Descriptor("Era", "Bronze Age"))
        with self.assertRaises(ValueError):
            self.descriptors.add("era")
        with self.assertRaises(ValueError):
            self.descriptors.add("  ")

    def test_any_name_will_do_even_description(self):
        # A descriptor named Description is the user's own, apart from the Language's main description.
        self.descriptors.add("Description", "Spoken by fishers")
        self.assertEqual(self.descriptors.value("Description"), "Spoken by fishers")

    def test_rename_and_edit(self):
        self.descriptors.add("Era", "Bronze Age")
        self.descriptors.add("Region")
        self.descriptors.set(0, name="Period")
        self.descriptors.set(1, value="Islands")
        self.assertEqual(list(self.descriptors), [Descriptor("Period", "Bronze Age"), Descriptor("Region", "Islands")])
        # Renaming to its own name in another case is fine, but not to another descriptor's name.
        self.descriptors.set(0, name="period")
        with self.assertRaises(ValueError):
            self.descriptors.set(0, name="Region")
        with self.assertRaises(IndexError):
            self.descriptors.set(5, value="x")

    def test_move_and_remove(self):
        for name in ("A", "B", "C"):
            self.descriptors.add(name)
        self.descriptors.move(0, 2)
        self.assertEqual(self.descriptors.names, ["B", "C", "A"])
        self.descriptors.move(2, -4)
        self.assertEqual(self.descriptors.names, ["A", "B", "C"])
        self.assertEqual(self.descriptors.remove(1), Descriptor("B", ""))
        self.assertEqual(self.descriptors.names, ["A", "C"])

    def test_replace_them_all(self):
        self.descriptors.add("Old")
        self.descriptors.replace([("Era", "Iron Age"), ("Region", "")])
        self.assertEqual(self.descriptors.names, ["Era", "Region"])
        with self.assertRaises(ValueError):
            self.descriptors.replace([("Era", ""), ("era", "")])
        # A failed replace changes nothing.
        self.assertEqual(self.descriptors.names, ["Era", "Region"])

class TestSavingDescriptors(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_languages_and_scripts_keep_their_descriptors(self):
        project = Project("World")
        sea = project.add_language("Sea")
        sea.description = "Spoken on the coast"
        sea.descriptors.add("Era", "Bronze Age")
        sea.descriptors.add("Region", "The coast")
        runes = project.scripts.add("Runes")
        runes.descriptors.add("Era", "Iron Age")
        project.save(self.file)
        loaded = Project.load(self.file)
        language = loaded.languages[0]
        self.assertEqual(language.description, "Spoken on the coast")
        self.assertEqual(list(language.descriptors), [Descriptor("Era", "Bronze Age"), Descriptor("Region", "The coast")])
        self.assertEqual(list(list(loaded.scripts)[0].descriptors), [Descriptor("Era", "Iron Age")])

    def test_an_edit_is_saved_as_a_patch(self):
        project = Project("World")
        sea = project.add_language("Sea")
        project.save(self.file)
        sea.descriptors.add("Era", "Bronze Age")
        project.scripts.add("Runes").descriptors.add("Region", "North")
        project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual(loaded.languages[0].descriptors.value("Era"), "Bronze Age")
        self.assertEqual(list(loaded.scripts)[0].descriptors.value("Region"), "North")

if __name__ == '__main__':
    unittest.main()
