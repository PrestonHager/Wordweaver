# test/test_change_order.py
#
# Reordering the Sound Changes on a Descent link and turning them off and on (#75).

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from sound_change import SoundChange
from wordweaver_project import LanguageKind, Project

class ChangeOrderTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "s", "a", "e", "i", "u"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def add(self, *notations: str) -> list[SoundChange]:
        return [self.descents.add_sound_change(self.link, notation) for notation in notations]

    def evolve(self, project: Project, *forms: str) -> list[str]:
        # Put each Form in the parent, Recalculate, and read back what the daughter got, in the same order.
        parent = next(language for language in project.languages if language.name == "Proto-Test")
        daughter = next(language for language in project.languages if language.name == "Test")
        for entry in list(parent.lexicon):
            parent.lexicon.remove(entry)
        for i, form in enumerate(forms):
            parent.lexicon.add(Form.parse(form, parent.inventory.symbols), [f"word {i}"])
        project.recalculate(daughter)
        return [str(entry.form) for entry in daughter.lexicon]

    def loaded(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def loaded_changes(self, project: Project) -> list[SoundChange]:
        daughter = next(language for language in project.languages if language.name == "Test")
        changes = project.descents.changes(project.descents.links_into(daughter)[0])
        return [change for change in changes if isinstance(change, SoundChange)]

class TestReordering(ChangeOrderTestCase):
    def test_reordering_two_changes_that_feed_each_other_changes_the_result(self):
        # a > e makes the e that k > s needs, so a > e first feeds it, and k > s first misses it.
        front, palatal = self.add("a > e", "k > s / _e")
        self.assertEqual(self.evolve(self.project, "ka", "ke"), ["se", "se"])
        self.descents.move_change(palatal, 0)
        self.assertEqual(self.descents.changes(self.link), [palatal, front])
        self.assertEqual(self.evolve(self.project, "ka", "ke"), ["ke", "se"])
        # And back again.
        self.descents.move_change(front, 0)
        self.assertEqual(self.evolve(self.project, "ka", "ke"), ["se", "se"])

    def test_the_order_is_saved(self):
        first, second, third = self.add("a > e", "k > s / _e", "t > s")
        self.descents.move_change(third, 0)
        self.descents.move_change(first, 2)
        loaded = self.loaded()
        self.assertEqual([c.id for c in self.loaded_changes(loaded)], [third.id, second.id, first.id])
        # The loaded order runs the same way, so k > s comes before a > e makes its e.
        self.assertEqual(self.evolve(loaded, "ka"), ["ke"])

    def test_reordering_goes_through_patches(self):
        first, second = self.add("a > e", "k > s / _e")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.descents.move_change(second, 0)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.assertEqual([c.id for c in self.loaded_changes(Project.load(self.file))], [second.id, first.id])

    def test_moving_to_the_same_place_changes_nothing(self):
        first, second = self.add("a > e", "k > s / _e")
        self.project.save(self.file)
        self.descents.move_change(first, 0)
        self.descents.move_change(second, 5)
        self.assertEqual(self.descents.changes(self.link), [first, second])
        self.assertFalse(self.project.is_dirty)

    def test_a_change_that_stopped_counting_keeps_its_place(self):
        # The Class goes, so the middle Change stops counting. Moving the others around it leaves it where it was.
        high = self.proto.add_class("High", "H")
        high.add("i")
        first, dead, last = self.add("a > e", "t > s / _H", "k > s / _e")
        self.proto.remove_class(high)
        self.assertEqual(self.descents.changes(self.link), [first, last])
        self.descents.move_change(last, 0)
        self.assertEqual(self.descents.changes(self.link), [last, first])
        self.assertEqual(self.link._changes, [last, first, dead])

class TestTurningOff(ChangeOrderTestCase):
    def test_turned_off_changes_are_skipped_and_keep_their_place(self):
        front, palatal = self.add("a > e", "k > s / _e")
        front.enabled = False
        self.assertEqual(self.evolve(self.project, "ka", "ke"), ["ka", "se"])
        self.assertEqual(self.descents.changes(self.link), [front, palatal])
        front.enabled = True
        self.assertEqual(self.evolve(self.project, "ka", "ke"), ["se", "se"])

    def test_with_every_change_off_the_daughter_matches_the_parent(self):
        for change in self.add("a > e", "k > s / _e", "t > s"):
            change.enabled = False
        self.assertEqual(self.evolve(self.project, "kat", "pit"), ["kat", "pit"])

    def test_turned_off_changes_still_count_for_stages(self):
        # `until` counts the Changes that are off too, so a Stage stays at the same place on the link when one is turned off.
        front, _, voicing = self.add("a > e", "k > s / _e", "p > t")
        front.enabled = False
        entry = self.proto.lexicon.add(Form.parse("kap", self.proto.inventory.symbols), ["word"])
        self.assertEqual(str(self.descents.evolve(self.link, entry, until=2).form), "kap")
        self.assertEqual(str(self.descents.evolve(self.link, entry, until=3).form), "kat")
        self.assertIs(self.descents.changes(self.link)[2], voicing)

    def test_the_flag_is_saved(self):
        front, palatal = self.add("a > e", "k > s / _e")
        palatal.enabled = False
        loaded = self.loaded()
        self.assertEqual([c.enabled for c in self.loaded_changes(loaded)], [True, False])
        self.assertEqual(self.evolve(loaded, "ka"), ["ke"])

    def test_turning_off_goes_through_patches(self):
        front, _ = self.add("a > e", "k > s / _e")
        self.project.save(self.file)
        size = path.getsize(self.file)
        front.enabled = False
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        # Only the one Change went into the patch.
        self.assertLess(path.getsize(self.file) - size, 200)
        self.assertEqual([c.enabled for c in self.loaded_changes(Project.load(self.file))], [False, True])
        front.enabled = True
        self.project.save(self.file)
        self.assertEqual([c.enabled for c in self.loaded_changes(Project.load(self.file))], [True, True])
        self.assertFalse(self.project.is_dirty)

if __name__ == "__main__":
    unittest.main()
