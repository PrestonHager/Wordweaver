# test/test_out_of_date.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_fingerprint import link_inputs
from language_change import Scope
from lexicon import ConceptReference, ConceptSource, Form
from wordweaver_project import LanguageKind, Project
from wwformat import ChunkType, FileContents

class TestOutOfDate(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.descents = self.project.descents
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "a", "i", "u"])
        self.lexicon = self.proto.lexicon
        self.wolf = self.lexicon.add(Form.parse("lupu"), ["wolf"])
        self.water = self.lexicon.add(Form.parse("aku"), ["water"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def recalculated(self):
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_a_new_daughter_is_out_of_date_until_recalculated(self):
        self.assertIsNone(self.link.fingerprint)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.assertEqual(self.descents.out_of_date_links(self.daughter), [self.link])
        self.recalculated()
        self.assertIsNotNone(self.link.fingerprint)
        self.assertEqual(self.descents.out_of_date_links(self.daughter), [])

    def test_a_language_without_parents_is_never_out_of_date(self):
        self.assertFalse(self.descents.is_out_of_date(self.proto))
        self.assertFalse(self.descents.is_out_of_date(self.project.add_language("Isolate")))

    def test_parent_edits_mark_the_daughter_out_of_date(self):
        edits = {
            "form": lambda: self.lexicon.edit(self.wolf, form="lupa"),
            "gloss": lambda: self.lexicon.edit_definition(self.wolf, self.wolf.definitions[0], ["she-wolf"]),
            "new definition": lambda: self.lexicon.add_definition(self.water, ["rain"]),
            "concept reference": lambda: self.lexicon.set_concept_reference(self.water, self.water.definitions[0], ConceptReference(ConceptSource.CONCEPTICON, "948")),
            "new entry": lambda: self.lexicon.add(Form.parse("tata"), ["father"]),
            "removed entry": lambda: self.lexicon.remove(self.water),
        }
        for name, edit in edits.items():
            with self.subTest(edit=name):
                self.recalculated()
                edit()
                self.assertTrue(self.descents.is_out_of_date(self.daughter))
                self.recalculated()

    def test_edits_recalculation_ignores_dont_count(self):
        self.recalculated()
        # Recalculation doesn't read Tags or Parts of Speech, or the daughter's own Entries, so none of these matter.
        self.lexicon.tag(self.wolf, self.project.tags.add("animals"))
        self.daughter.lexicon.add(Form.parse("ka"), ["crow"])
        self.proto.inventory.set_frequency("a", 2.0)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_change_edits_mark_the_daughter_out_of_date(self):
        voicing = self.descents.add_sound_change(self.link, "p > b / V_V")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        edits = {
            "notation": lambda: self.descents.set_notation(voicing, "k > g / V_V"),
            "turned off": lambda: setattr(voicing, "enabled", False),
            "turned on": lambda: setattr(voicing, "enabled", True),
            "added": lambda: self.descents.add_sound_change(self.link, "u > o"),
            "moved": lambda: self.descents.move_change(voicing, 1),
            "Class edit": lambda: self.vowels().remove("i"),
            "removed": lambda: self.descents.remove_change(voicing),
        }
        for name, edit in edits.items():
            with self.subTest(edit=name):
                self.recalculated()
                edit()
                self.assertTrue(self.descents.is_out_of_date(self.daughter))
        # A name or a description doesn't change what it does.
        self.recalculated()
        change = self.descents.changes(self.link)[0]
        change.name = "Raising"
        change.description = "a vowel goes up"
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def vowels(self):
        return next(c for c in self.proto.classes if c.label == "V")

    def test_only_the_edited_link_is_out_of_date(self):
        other = self.project.add_language("Substrate")
        other.lexicon.add(Form.parse("ma"), ["mother"])
        self.descents.link(other, self.daughter)
        self.recalculated()
        self.lexicon.edit(self.wolf, form="lupa")
        self.assertEqual(self.descents.out_of_date_links(self.daughter), [self.link])

    def test_granddaughters_go_out_of_date_when_their_parent_is_recalculated(self):
        granddaughter = self.project.add_daughter(self.daughter, "Later")
        self.recalculated()
        self.project.recalculate(granddaughter)
        # Editing the grandparent only touches the daughter, since a granddaughter inherits from its parent as it is.
        self.lexicon.edit(self.wolf, form="lupa")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.assertFalse(self.descents.is_out_of_date(granddaughter))
        self.recalculated()
        self.assertTrue(self.descents.is_out_of_date(granddaughter))

    def test_undoing_an_edit_brings_it_back_up_to_date(self):
        self.recalculated()
        self.lexicon.edit(self.wolf, form="lupa")
        self.lexicon.edit(self.wolf, form="lupu")
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_link_inputs_list_the_changes_then_the_entries(self):
        # V is on both sides, but its Phonemes only go in once.
        self.descents.add_sound_change(self.link, "p > b / V_V")
        kinds = [part[0] for part in link_inputs(self.descents, self.link)]  # pyright: ignore[reportIndexIssue]  Every part is a tuple.
        self.assertEqual(kinds, ["change", "scope", "class", "entry", "definition", "entry", "definition"])

    def test_scope_edits_mark_the_daughter_out_of_date(self):
        voicing = self.descents.add_sound_change(self.link, "p > b / V_V")
        self.recalculated()
        self.descents.set_scope(voicing, Scope.sporadic([self.wolf]))
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.recalculated()
        self.descents.set_scope(voicing, Scope.regular(tags=[self.project.tags.add("old")]))
        self.assertTrue(self.descents.is_out_of_date(self.daughter))

    def test_with_a_filtered_scope_the_entries_tags_count(self):
        old = self.project.tags.add("old")
        voicing = self.descents.add_sound_change(self.link, "p > b / V_V")
        self.descents.set_scope(voicing, Scope.regular(tags=[old]))
        self.recalculated()
        # Now a Tag decides whether the Change gets a turn, so tagging a parent Entry counts.
        self.lexicon.tag(self.wolf, old)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        wolf = report.changed[0]
        self.assertEqual((str(report.old_form(wolf)), str(report.new_form(wolf))), ("lupu", "lubu"))
        # And it's still up to date after a round trip, since the Scope is written by IDs.
        loaded = Project.load(self.round_trip_file())
        self.assertFalse(loaded.descents.is_out_of_date(loaded.languages[1]))

    def test_report_lists_the_right_entries_with_old_and_new_forms(self):
        self.project.recalculate(self.daughter)
        wolf, water = list(self.daughter.lexicon)
        self.descents.add_sound_change(self.link, "p > b / V_V")
        self.lexicon.remove(self.water)
        father = self.lexicon.add(Form.parse("tata"), ["father"])
        self.lexicon.edit(self.wolf, form="lupi")
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.changed, (wolf,))
        self.assertEqual(report.removed, (water,))
        self.assertEqual(len(report.added), 1)
        added = report.added[0]
        self.assertEqual(added.etymons[0].earlier_entry_id, father.id)
        self.assertEqual((str(report.old_form(wolf)), str(report.new_form(wolf))), ("lupu", "lubi"))
        self.assertEqual((str(report.old_form(water)), report.new_form(water)), ("aku", None))
        self.assertEqual((report.old_form(added), str(report.new_form(added))), (None, "tata"))

    def test_a_definition_change_keeps_the_old_form_the_same(self):
        self.project.recalculate(self.daughter)
        self.lexicon.edit_definition(self.wolf, self.wolf.definitions[0], ["she-wolf"])
        report = self.project.recalculate(self.daughter)
        wolf = report.changed[0]
        self.assertEqual(report.old_form(wolf), report.new_form(wolf))

    def test_the_fingerprint_is_saved(self):
        self.recalculated()
        loaded = Project.load(self.round_trip_file())
        daughter = loaded.languages[1]
        link = loaded.descents.links_into(daughter)[0]
        self.assertEqual(link.fingerprint, self.link.fingerprint)
        self.assertFalse(loaded.descents.is_out_of_date(daughter))
        # And after a parent edit it's out of date once more.
        self.lexicon.edit(self.wolf, form="lupa")
        loaded = Project.load(self.round_trip_file())
        self.assertTrue(loaded.descents.is_out_of_date(loaded.languages[1]))

    def round_trip_file(self) -> str:
        self.project.save(self.file)
        return self.file

    def test_the_fingerprint_goes_through_patches(self):
        self.project.save(self.file)
        self.recalculated()
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file)
        self.assertFalse(loaded.descents.is_out_of_date(loaded.languages[1]))
        # Recalculating again without edits changes nothing, so it doesn't need saving.
        self.project.recalculate(self.daughter)
        self.assertFalse(self.project.is_dirty)

    def test_files_from_before_fingerprints_show_the_daughter_out_of_date(self):
        self.recalculated()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents.records(ChunkType.DESCENTS)[0].ClearField("fingerprint")
        contents.write(self.file)
        loaded = Project.load(self.file)
        daughter = loaded.languages[1]
        self.assertTrue(loaded.descents.is_out_of_date(daughter))
        # Recalculating brings it up to date without changing any Entry.
        self.assertTrue(loaded.recalculate(daughter).is_empty)
        self.assertFalse(loaded.descents.is_out_of_date(daughter))

    def test_a_garbled_fingerprint_just_shows_out_of_date(self):
        self.recalculated()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents.records(ChunkType.DESCENTS)[0].fingerprint = b"\x01\x02"
        contents.write(self.file)
        loaded = Project.load(self.file)
        self.assertTrue(loaded.descents.is_out_of_date(loaded.languages[1]))

if __name__ == "__main__":
    unittest.main()
