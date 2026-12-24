# test/test_intermediate_stages.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from intermediate_stage import IntermediateStage
from lexicon import Form
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents, pb

class StageTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "s", "m", "a", "e", "i", "u", "o"])
        for form, gloss in [("lupu", "wolf"), ("vita", "life"), ("amiku", "friend"), ("kuppa", "cup")]:
            self.proto.lexicon.add(Form.parse(form, ["l", "v"] + self.proto.inventory.symbols), [gloss])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def add(self, *notations: str):
        return [self.descents.add_sound_change(self.link, notation) for notation in notations]

    def forms_at(self, stage: IntermediateStage) -> dict[str, str]:
        return {draft.earlier.glosses[0]: str(draft.form) for draft in self.descents.stage_lexicon(stage)}

    def notations_before(self, stage: IntermediateStage) -> list[str]:
        return [change.notation for change in self.descents.changes_before(stage)]

class TestEditingStages(StageTestCase):
    def test_add_rename_move_and_remove(self):
        self.add("u > o", "p > b / V_V", "t > d / V_V")
        stage = self.descents.add_stage(self.link, "  Middle   Proto-Test ", 1)
        self.assertEqual((stage.name, stage.position), ("Middle Proto-Test", 1))
        self.assertEqual(self.descents.stages(self.link), [stage])
        self.assertIs(self.descents.descent_of_stage(stage), self.link)
        self.assertEqual(self.notations_before(stage), ["u > o"])
        self.assertEqual([c.notation for c in self.descents.changes_after(stage)], ["p > b / V_V", "t > d / V_V"])
        # Renaming and moving keep its ID.
        id = stage.id
        self.descents.rename_stage(stage, "Old Test")
        self.descents.move_stage(stage, 2)
        self.assertEqual((stage.id, stage.name, stage.position), (id, "Old Test", 2))
        self.descents.remove_stage(stage)
        self.assertEqual(self.descents.stages(self.link), [])
        # The Changes are left alone.
        self.assertEqual(len(self.descents.changes(self.link)), 3)

    def test_new_stages_go_at_the_end_and_positions_stay_on_the_link(self):
        self.add("u > o", "p > b / V_V")
        self.assertEqual(self.descents.add_stage(self.link, "End").position, 2)
        self.assertEqual(self.descents.add_stage(self.link, "Far", 99).position, 2)
        self.assertEqual(self.descents.add_stage(self.link, "Before", -3).position, 0)
        stage = self.descents.add_stage(self.link, "Moved", 1)
        self.descents.move_stage(stage, 10)
        self.assertEqual(stage.position, 2)

    def test_stages_are_kept_in_order(self):
        self.add("u > o", "p > b / V_V", "t > d / V_V")
        late = self.descents.add_stage(self.link, "Late", 3)
        early = self.descents.add_stage(self.link, "Early", 0)
        middle = self.descents.add_stage(self.link, "Middle", 2)
        also_middle = self.descents.add_stage(self.link, "Also middle", 2)
        self.assertEqual(self.descents.stages(self.link), [early, middle, also_middle, late])
        self.descents.move_stage(early, 3)
        self.assertEqual(self.descents.stages(self.link), [middle, also_middle, late, early])

    def test_blank_names_are_refused(self):
        stage = self.descents.add_stage(self.link, "Middle")
        for name in ["", "   "]:
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.descents.add_stage(self.link, name)
                with self.assertRaises(ValueError):
                    self.descents.rename_stage(stage, name)
        self.assertEqual(stage.name, "Middle")
        self.assertEqual(len(self.descents.stages(self.link)), 1)

    def test_stable_ids(self):
        stages = [self.descents.add_stage(self.link, name) for name in ["A", "B", "C"]]
        self.assertEqual(len({stage.id for stage in stages}), 3)
        self.descents.remove_stage(stages[1])
        new = self.descents.add_stage(self.link, "D")
        self.assertNotIn(new.id, [stage.id for stage in stages])
        # Stage IDs don't collide with any other record's.
        self.assertNotIn(new.id, [self.link.id] + [entry.id for entry in self.proto.lexicon])

    def test_stages_on_other_projects_links_are_refused(self):
        other = Project("Other")
        language = other.add_language("Proto")
        link = other.descents.links_into(other.add_daughter(language, "Daughter"))[0]
        foreign = other.descents.add_stage(link, "Middle")
        with self.assertRaises(ValueError):
            self.descents.add_stage(link, "Middle")
        for edit in [lambda: self.descents.rename_stage(foreign, "X"), lambda: self.descents.move_stage(foreign, 0),
                     lambda: self.descents.remove_stage(foreign), lambda: self.descents.stage_lexicon(foreign)]:
            with self.assertRaises(ValueError):
                edit()

    def test_removing_the_link_removes_its_stages(self):
        self.descents.add_stage(self.link, "Middle")
        self.project.remove_language(self.proto)
        self.assertEqual(len(self.descents), 0)

class TestStagesKeepTheirPlace(StageTestCase):
    def test_reordering_changes_around_a_stage_keeps_its_place(self):
        first, second, third = self.add("u > o", "p > b / V_V", "t > d / V_V")
        stage = self.descents.add_stage(self.link, "Middle", 2)
        # Swapping the two Changes before it, or moving one past it, leaves it after the same number of Changes.
        self.descents.move_change(second, 0)
        self.assertEqual(stage.position, 2)
        self.assertEqual(self.notations_before(stage), ["p > b / V_V", "u > o"])
        self.descents.move_change(third, 0)
        self.assertEqual(stage.position, 2)
        self.assertEqual(self.notations_before(stage), ["t > d / V_V", "p > b / V_V"])
        self.descents.move_change(third, 2)
        self.assertEqual(self.notations_before(stage), ["p > b / V_V", "u > o"])
        self.assertEqual(self.descents.changes(self.link), [second, first, third])

    def test_adding_or_removing_a_change_before_a_stage_moves_it_along(self):
        first, second = self.add("u > o", "p > b / V_V")
        stage = self.descents.add_stage(self.link, "Middle", 1)
        start = self.descents.add_stage(self.link, "Start", 0)
        # A Change put before the Stage keeps the same Changes before it, plus the new one.
        added = self.descents.add_sound_change(self.link, "k > g / V_V", index=0)
        self.assertEqual((start.position, stage.position), (0, 2))
        self.assertEqual(self.notations_before(stage), ["k > g / V_V", "u > o"])
        # One put right where the Stage is, or after it, goes after it.
        self.descents.add_sound_change(self.link, "t > d / V_V", index=2)
        self.descents.add_sound_change(self.link, "s > z")
        self.assertEqual(stage.position, 2)
        self.assertEqual(self.notations_before(stage), ["k > g / V_V", "u > o"])
        # Removing one before it pulls it back, and removing one after it doesn't.
        self.descents.remove_change(added)
        self.assertEqual(stage.position, 1)
        self.descents.remove_change(second)
        self.assertEqual(self.notations_before(stage), ["u > o"])
        self.descents.remove_change(first)
        self.assertEqual((start.position, stage.position), (0, 0))

    def test_editing_a_change_keeps_the_stage(self):
        [change] = self.add("u > o")
        stage = self.descents.add_stage(self.link, "Middle", 1)
        self.descents.set_notation(change, "u > e")
        change.enabled = False
        self.assertEqual(stage.position, 1)
        self.assertEqual(self.notations_before(stage), ["u > e"])

class TestViewingStages(StageTestCase):
    def test_a_stage_shows_the_lexicon_after_the_changes_before_it(self):
        self.add("u > o", "p > b / V_V", "t > d / V_V", "k > g / V_V", "pp > p")
        start = self.descents.add_stage(self.link, "Start", 0)
        middle = self.descents.add_stage(self.link, "Middle", 1)
        late = self.descents.add_stage(self.link, "Late", 4)
        end = self.descents.add_stage(self.link, "End")
        self.assertEqual(self.forms_at(start), {"wolf": "lupu", "life": "vita", "friend": "amiku", "cup": "kuppa"})
        self.assertEqual(self.forms_at(middle), {"wolf": "lopo", "life": "vita", "friend": "amiko", "cup": "koppa"})
        self.assertEqual(self.forms_at(late), {"wolf": "lobo", "life": "vida", "friend": "amigo", "cup": "koppa"})
        # At the end, it's what Recalculation gives the daughter.
        self.project.recalculate(self.daughter)
        self.assertEqual(self.forms_at(end), {entry.glosses[0]: str(entry.form) for entry in self.daughter.lexicon})
        # It's in the parent's Lexicon order, with the parent Entries themselves.
        self.assertEqual([draft.earlier for draft in self.descents.stage_lexicon(middle)], list(self.proto.lexicon))

    def test_a_stage_view_matches_tracing_each_entry_up_to_it(self):
        changes = self.add("u > o", "p > b / V_V", "t > d / V_V", "k > g / V_V", "pp > p")
        changes[2].enabled = False
        for position in range(len(changes) + 1):
            stage = self.descents.add_stage(self.link, f"After {position}", position)
            with self.subTest(position=position):
                # Trace each Entry by running the Changes before the Stage one at a time.
                for draft in self.descents.stage_lexicon(stage):
                    traced = self.descents.evolve(self.link, draft.earlier, until=0)
                    for change in self.descents.changes_before(stage):
                        if change.enabled:
                            traced = change.run(traced)
                    self.assertEqual(draft.form, traced.form)
                    self.assertEqual(draft, self.descents.evolve(self.link, draft.earlier, until=position))

    def test_viewing_a_stage_changes_nothing(self):
        self.add("u > o")
        self.project.recalculate(self.daughter)
        self.project.save(self.file)
        stage = self.descents.add_stage(self.link, "Start", 0)
        before = [str(entry.form) for entry in self.daughter.lexicon]
        self.descents.stage_lexicon(stage)
        self.assertEqual([str(entry.form) for entry in self.daughter.lexicon], before)
        self.assertEqual([str(entry.form) for entry in self.proto.lexicon], ["lupu", "vita", "amiku", "kuppa"])

    def test_the_view_follows_the_parent(self):
        self.add("u > o")
        stage = self.descents.add_stage(self.link, "Middle")
        self.proto.lexicon.add(Form.parse("tu", self.proto.inventory.symbols), ["you"])
        self.assertEqual(self.forms_at(stage)["you"], "to")

class TestSavingStages(StageTestCase):
    def build(self) -> list[IntermediateStage]:
        self.add("u > o", "p > b / V_V", "t > d / V_V")
        return [self.descents.add_stage(self.link, "Early", 0), self.descents.add_stage(self.link, "Middle Proto-Test", 1),
                self.descents.add_stage(self.link, "Also middle", 1), self.descents.add_stage(self.link, "Late")]

    def loaded_stages(self, project: Project) -> list[IntermediateStage]:
        daughter = next(language for language in project.languages if language.name == "Test")
        return project.descents.stages(project.descents.links_into(daughter)[0])

    def test_round_trip_keeps_ids_names_and_places(self):
        stages = self.build()
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual([(s.id, s.name, s.position) for s in self.loaded_stages(loaded)], [(s.id, s.name, s.position) for s in stages])
        middle = self.loaded_stages(loaded)[1]
        self.assertEqual([str(d.form) for d in loaded.descents.stage_lexicon(middle)], ["lopo", "vita", "amiko", "koppa"])
        # New IDs don't collide with the loaded ones.
        link = loaded.descents.links_into(loaded.languages[1])[0]
        self.assertNotIn(loaded.descents.add_stage(link, "New").id, [s.id for s in stages])

    def test_only_the_name_and_place_are_saved(self):
        self.build()
        self.project.save(self.file)
        [record] = [r for r in FileContents.read(self.file).records(ChunkType.INTERMEDIATE_STAGES) if r.position == 0]
        self.assertEqual({field.name for field, _ in record.ListFields()}, {"id", "descent_id", "name"})
        self.assertEqual(len(FileContents.read(self.file).records(ChunkType.INTERMEDIATE_STAGES)), 4)

    def test_saves_go_through_patches(self):
        stage = self.build()[1]
        self.project.save(self.file)
        size = path.getsize(self.file)
        self.descents.rename_stage(stage, "Old Test")
        self.project.save(self.file)
        self.assertGreater(path.getsize(self.file), size)
        self.assertLess(path.getsize(self.file) - size, 120)
        self.assertEqual(self.loaded_stages(Project.load(self.file))[1].name, "Old Test")
        self.descents.remove_stage(stage)
        self.project.save(self.file)
        self.assertEqual(len(self.loaded_stages(Project.load(self.file))), 3)
        # Adding a Change before a Stage moves it, and that's saved too.
        self.descents.add_sound_change(self.link, "k > g", index=0)
        self.project.save(self.file)
        self.assertEqual([s.position for s in self.loaded_stages(Project.load(self.file))], [0, 2, 4])
        self.assertFalse(self.project.is_dirty)

    def test_files_without_stages_load_with_none(self):
        self.project.save(self.file)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.INTERMEDIATE_STAGES), [])
        self.assertEqual(self.loaded_stages(Project.load(self.file)), [])

    def save_with(self, change_stage: dict | None=None, change_change: dict | None=None) -> str:
        # Take the saved file, and change one Stage record or one Change record by hand.
        contents = FileContents.read(self.file)
        for table, fields in [(ChunkType.INTERMEDIATE_STAGES, change_stage), (ChunkType.LANGUAGE_CHANGES, change_change)]:
            if fields:
                record = sorted(contents.records(table), key=lambda r: r.position)[0]
                for key, value in fields.items():
                    setattr(record, key, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_corrupt_stages(self):
        self.build()
        self.project.save(self.file)
        for fields in [{"descent_id": 123_456}, {"name": 0}]:
            with self.subTest(fields=fields):
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with(fields))

    def test_a_place_past_the_last_change_is_moved_to_the_end(self):
        self.build()
        self.project.save(self.file)
        loaded = Project.load(self.save_with({"position": 40}))
        self.assertEqual([s.position for s in self.loaded_stages(loaded)], [1, 1, 3, 3])

    def test_changes_from_newer_versions_that_are_dropped_dont_count(self):
        self.build()
        self.project.save(self.file)
        # The first Change is a kind this version doesn't know, so it's dropped, and the Stages after it stay after the same Changes.
        loaded = Project.load(self.save_with(change_change={"kind": 42}))
        stages = self.loaded_stages(loaded)
        self.assertEqual([(s.name, s.position) for s in stages], [("Early", 0), ("Middle Proto-Test", 0), ("Also middle", 0), ("Late", 2)])
        self.assertEqual([c.notation for c in loaded.descents.changes_after(stages[1])], ["p > b / V_V", "t > d / V_V"])

    def test_the_stage_table_is_critical(self):
        # Odd chunk types are critical, so an older version refuses the file rather than losing the Stages.
        self.assertEqual(ChunkType.INTERMEDIATE_STAGES % 2, 1)
        self.assertIsInstance(pb.IntermediateStage(), pb.IntermediateStage)

if __name__ == "__main__":
    unittest.main()
