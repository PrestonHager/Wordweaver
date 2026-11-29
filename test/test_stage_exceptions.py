# test/test_stage_exceptions.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import EntryContent, EntryException
from descent_fingerprint import exception_inputs
from lexicon import Entry, Form
from test.test_inherited_paradigms import InheritedParadigmTestCase  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

class StageExceptionTestCase(unittest.TestCase):
    """Proto-Test kata "dog" and pisu "fish", and a daughter with a > e, then a Stage, then t > d / V_V."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "d", "s", "a", "e", "i", "u"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.fish = self.proto.lexicon.add("pisu", ["fish"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.daughter.inventory.set_symbols(self.proto.inventory.symbols)
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.vowel = self.descents.add_sound_change(self.link, "a > e")
        self.voicing = self.descents.add_sound_change(self.link, "t > d / V_V")
        self.stage = self.descents.add_stage(self.link, "Middle Test", 1)
        self.project.recalculate(self.daughter)

    def tearDown(self):
        self.temp_dir.cleanup()

    def form(self, text: str) -> Form:
        return Form.parse(text, self.daughter.inventory.symbols)

    def inherited(self, earlier: Entry) -> Entry:
        return next(e for e in self.daughter.lexicon if any(etymon.earlier_entry_id == earlier.id for etymon in e.etymons))

    def at_stage(self, earlier: Entry, form: str, stage=None) -> EntryException:
        return self.descents.add_exception(self.inherited(earlier), form=self.form(form), stage=stage or self.stage)

class TestStageExceptions(StageExceptionTestCase):
    def test_a_stage_exception_is_still_changed_by_a_later_change(self):
        dog = self.inherited(self.dog)
        self.assertEqual(str(dog.form), "kede")
        # At Middle Test, after a > e, the Form is kete. Keep kita there instead.
        exception = self.at_stage(self.dog, "kita")
        self.assertEqual(exception.stage_id, self.stage.id)
        self.assertIs(self.descents.exception_stage(exception), self.stage)
        report = self.project.recalculate(self.daughter)
        # t > d still runs on it after the Stage, but a > e, before the Stage, doesn't.
        self.assertEqual(str(dog.form), "kida")
        self.assertEqual(report.changed, (dog,))
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)
        # The other Entry is untouched.
        self.assertEqual(str(self.inherited(self.fish).form), "pisu")

    def test_one_at_the_end_is_not_changed(self):
        self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "kita")

    def test_a_stage_at_the_start_runs_every_change_on_it(self):
        start = self.descents.add_stage(self.link, "Early", 0)
        self.at_stage(self.dog, "tata", start)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "tede")

    def test_a_stage_after_every_change_is_like_the_end(self):
        late = self.descents.add_stage(self.link, "Late")
        self.at_stage(self.dog, "kita", late)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "kita")

    def test_turned_off_changes_after_the_stage_are_skipped(self):
        self.voicing.enabled = False
        self.at_stage(self.dog, "kita")
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "kita")

    def test_the_exception_follows_its_stage(self):
        self.at_stage(self.dog, "kata")
        # Moving the Stage before a > e makes it run on the kept Form too.
        self.descents.move_stage(self.stage, 0)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "kede")
        self.descents.move_stage(self.stage, 2)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "kata")

    def test_definitions_kept_at_a_stage_still_go_on(self):
        from descent_exception import DefinitionContent
        dog = self.inherited(self.dog)
        self.descents.add_exception(dog, definitions=[DefinitionContent(("hound",))], stage=self.stage)
        self.project.recalculate(self.daughter)
        self.assertEqual((str(dog.form), dog.glosses), ("kede", ("hound",)))

    def test_recalculated_gives_the_entry_with_its_exception(self):
        dog = self.inherited(self.dog)
        content = self.descents.recalculated(dog)
        assert content is not None
        self.assertEqual(str(content.form), "kede")
        self.at_stage(self.dog, "kita")
        # It's worked out without Recalculating, and matches what Recalculating then gives.
        content = self.descents.recalculated(dog)
        assert content is not None
        self.assertEqual(str(content.form), "kida")
        self.project.recalculate(self.daughter)
        self.assertEqual(content, EntryContent.of(dog))
        # Folding with apply on the Recalculated Entry gives the same.
        exception = self.descents.exception_of(dog)
        assert exception is not None
        self.assertEqual(exception.apply(EntryContent.of(dog)), content)
        self.descents.attach_exception(exception, None)
        self.assertEqual(str(self.descents.recalculated(dog).form), "kita")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIsNone(self.descents.recalculated(self.dog))

class TestAttachingExceptions(StageExceptionTestCase):
    def test_add_exception_keeps_its_place_unless_told(self):
        dog = self.inherited(self.dog)
        exception = self.at_stage(self.dog, "kita")
        again = self.descents.add_exception(dog, form=self.form("kiti"))
        self.assertEqual((again.id, again.stage_id), (exception.id, self.stage.id))
        at_end = self.descents.add_exception(dog, form=self.form("kiti"), stage=None)
        self.assertEqual((at_end.id, at_end.stage_id), (exception.id, None))
        self.assertIsNone(self.descents.exception_stage(at_end))

    def test_attach_exception_moves_it(self):
        exception = self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        moved = self.descents.attach_exception(exception, self.stage)
        self.assertEqual((moved.id, moved.form, moved.stage_id), (exception.id, exception.form, self.stage.id))
        self.assertIs(self.descents.exception_of(self.inherited(self.dog)), moved)
        self.assertEqual(self.descents.exceptions_at(self.stage), [moved])
        back = self.descents.attach_exception(moved, None)
        self.assertEqual(self.descents.exceptions_at(self.stage), [])
        self.assertIsNone(back.stage_id)

    def test_a_stage_on_another_link_is_refused(self):
        other = self.project.add_language("Proto-Other", LanguageKind.PROTO_LANGUAGE)
        second = self.project.add_daughter(other, "Other")
        stage = self.descents.add_stage(self.descents.links_into(second)[0], "Elsewhere")
        exception = self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        with self.assertRaises(ValueError):
            self.descents.attach_exception(exception, stage)
        with self.assertRaises(ValueError):
            self.at_stage(self.dog, "kita", stage)
        # A removed Stage is refused too.
        self.descents.remove_stage(self.stage)
        with self.assertRaises(ValueError):
            self.at_stage(self.dog, "kita", self.stage)

    def test_keep_edits_at_a_stage_compares_with_the_form_there(self):
        dog = self.inherited(self.dog)
        before = EntryContent.of(dog)
        self.daughter.lexicon.edit(dog, form=self.form("kita"))
        exception = self.descents.keep_edits(dog, before, self.stage)
        assert exception is not None
        self.assertEqual((str(exception.form), exception.stage_id), ("kita", self.stage.id))
        self.assertEqual(str(self.descents.computed(dog, self.stage).form), "kete")  # pyright: ignore[reportOptionalMemberAccess]
        # Editing it to what the Changes make at the Stage drops it.
        before = EntryContent.of(dog)
        self.daughter.lexicon.edit(dog, form=self.form("kete"))
        self.assertIsNone(self.descents.keep_edits(dog, before, self.stage))
        self.assertIsNone(self.descents.exception_of(dog))

    def test_keep_edits_without_edits_moves_an_existing_one(self):
        dog = self.inherited(self.dog)
        exception = self.descents.add_exception(dog, form=self.form("kita"))
        moved = self.descents.keep_edits(dog, EntryContent.of(dog), self.stage)
        assert moved is not None
        self.assertEqual((moved.id, moved.stage_id), (exception.id, self.stage.id))
        # Left out, it stays where it is.
        self.assertEqual(self.descents.keep_edits(dog, EntryContent.of(dog)), moved)

class TestRemovingStages(StageExceptionTestCase):
    def test_removing_a_stage_moves_its_exceptions_to_the_end(self):
        exception = self.at_stage(self.dog, "kita")
        self.descents.remove_stage(self.stage)
        [moved] = self.descents.exceptions(self.link)
        self.assertEqual((moved.id, str(moved.form), moved.stage_id), (exception.id, "kita", None))
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "kita")

    def test_removing_a_stage_can_drop_its_exceptions(self):
        self.at_stage(self.dog, "kita")
        other = self.descents.add_exception(self.inherited(self.fish), form=self.form("pisa"))
        self.descents.remove_stage(self.stage, drop_exceptions=True)
        self.assertEqual(self.descents.exceptions(self.link), [other])
        self.project.recalculate(self.daughter)
        self.assertEqual(str(self.inherited(self.dog).form), "kede")

class TestViewingStageExceptions(StageExceptionTestCase):
    def forms_at(self, stage) -> dict[str, str]:
        return {draft.earlier.glosses[0]: str(draft.form) for draft in self.descents.stage_lexicon(stage)}

    def test_the_stage_lexicon_shows_it_at_its_stage_and_later_ones(self):
        early = self.descents.add_stage(self.link, "Early", 0)
        late = self.descents.add_stage(self.link, "Late")
        self.at_stage(self.dog, "kita")
        self.assertEqual(self.forms_at(early)["dog"], "kata")
        self.assertEqual(self.forms_at(self.stage)["dog"], "kita")
        self.assertEqual(self.forms_at(late)["dog"], "kida")
        # Another Stage at the same place, before it in the order, doesn't show it yet.
        same = self.descents.add_stage(self.link, "Same", 1)
        self.descents.move_stage(self.stage, 1)
        self.assertEqual([s.name for s in self.descents.stages(self.link)], ["Early", "Same", "Middle Test", "Late"])
        self.assertEqual(self.forms_at(same)["dog"], "kete")

    def test_an_exception_at_the_end_does_not_show_at_a_stage(self):
        self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        late = self.descents.add_stage(self.link, "Late")
        self.assertEqual(self.forms_at(late)["dog"], "kede")

    def test_trace_shows_where_it_goes_on(self):
        exception = self.at_stage(self.dog, "kita")
        trace = self.descents.trace(self.link, self.dog)
        assert trace.exception is not None
        self.assertEqual((trace.exception.exception, trace.exception.stage, trace.exception.index), (exception, self.stage, 1))
        self.assertEqual((str(trace.exception.before), str(trace.exception.after)), ("kete", "kita"))
        self.assertEqual([(str(s.before), str(s.after)) for s in trace.steps], [("kata", "kete"), ("kita", "kida")])
        self.assertEqual(str(trace.end), "kida")
        self.project.recalculate(self.daughter)
        self.assertEqual(trace.end, self.inherited(self.dog).form)
        # Another Entry, or a Paradigm cell's Form, has none.
        self.assertIsNone(self.descents.trace(self.link, self.fish).exception)
        self.assertIsNone(self.descents.trace(self.link, self.dog, self.form("kata")).exception)

    def test_trace_shows_one_at_the_end(self):
        self.descents.add_exception(self.inherited(self.dog), form=self.form("gogo"))
        trace = self.descents.trace(self.link, self.dog)
        assert trace.exception is not None
        self.assertEqual((trace.exception.stage, trace.exception.index), (None, 2))
        self.assertEqual(str(trace.end), "gogo")

    def test_preview_runs_the_changes_after_the_stage_on_it(self):
        self.at_stage(self.dog, "kita")
        # A new Change on the end runs on the kept Form.
        rows = {row.entry.glosses[0]: (str(row.before), str(row.after)) for row in self.descents.preview_notation(self.link, "i > u")}
        self.assertEqual(rows, {"dog": ("kida", "kuda"), "fish": ("pisu", "pusu")})
        # One before the Stage doesn't touch it, since the kept Form replaces what it made.
        rows = {row.entry.glosses[0]: (str(row.before), str(row.after)) for row in self.descents.preview_notation(self.link, "k > p", 0)}
        self.assertEqual(rows, {})
        # One put right at the Stage goes after it, like adding it would.
        rows = {row.entry.glosses[0]: (str(row.before), str(row.after)) for row in self.descents.preview_notation(self.link, "k > p", 1)}
        self.assertEqual(rows, {"dog": ("kida", "pida")})
        # Previewing the Change after the Stage.
        rows = {row.entry.glosses[0]: (str(row.before), str(row.after)) for row in self.descents.preview_change(self.voicing)}
        self.assertEqual(rows, {"dog": ("kita", "kida")})
        rows = {row.entry.glosses[0]: (str(row.before), str(row.after)) for row in self.descents.preview_change(self.vowel)}
        self.assertEqual(rows, {})

class TestStageExceptionFingerprints(StageExceptionTestCase):
    def test_attaching_or_moving_the_stage_marks_the_daughter_out_of_date(self):
        exception = self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        exception = self.descents.attach_exception(exception, self.stage)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.descents.move_stage(self.stage, 0)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.descents.rename_stage(self.stage, "Renamed")
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_one_at_the_end_has_the_same_inputs_as_before(self):
        exception = self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        self.assertEqual(list(exception_inputs(exception)), [("exception", exception.entry_id, ("k", "i", "t", "a"), None)])

class TestStageExceptionsAndIrregularForms(InheritedParadigmTestCase):
    """A Form kept at a Stage is a hand edit too, so like one at the end it gets no Recalculated Irregular Forms (see test_descent_stack)."""

    def test_a_form_at_a_stage_inflects_by_the_daughters_rules(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        feet = self.inherited(self.foot)
        self.assertEqual(len(self.daughter.grammar.irregular_forms_of(feet)), 1)
        # At a Stage before i > ∅ / _#, the kept Form still loses its final i.
        stage = self.descents.add_stage(self.link, "Middle", 3)
        self.descents.add_exception(feet, form=Form.parse("fiti"), stage=stage)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(str(feet.form), "fit")
        self.assertEqual(len(report.irregular_removed), 1)
        self.assertEqual(self.daughter.grammar.irregular_forms_of(feet), [])
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

class TestSavingStageExceptions(StageExceptionTestCase):
    def loaded(self, project: Project) -> list[EntryException]:
        daughter = next(language for language in project.languages if language.name == "Test")
        return project.descents.exceptions_into(daughter)

    def test_round_trip(self):
        exception = self.at_stage(self.dog, "kita")
        other = self.descents.add_exception(self.inherited(self.fish), form=self.form("pisa"))
        self.project.recalculate(self.daughter)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        exceptions = self.loaded(loaded)
        self.assertEqual(exceptions, [exception, other])
        [stage] = loaded.descents.stages(loaded.descents.links_into(loaded.languages[1])[0])
        self.assertIs(loaded.descents.exception_stage(exceptions[0]), stage)
        self.assertTrue(loaded.recalculate(loaded.languages[1]).is_empty)
        self.assertFalse(loaded.descents.is_out_of_date(loaded.languages[1]))

    def test_saves_go_through_patches(self):
        exception = self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        self.project.save(self.file)
        self.descents.attach_exception(exception, self.stage)
        self.project.save(self.file)
        [loaded] = self.loaded(Project.load(self.file))
        self.assertEqual(loaded.stage_id, self.stage.id)
        self.assertFalse(self.project.is_dirty)

    def test_old_files_have_them_at_the_end(self):
        self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"))
        self.project.save(self.file)
        [record] = FileContents.read(self.file).records(ChunkType.EXCEPTIONS)
        self.assertEqual(record.stage_id, 0)
        [loaded] = self.loaded(Project.load(self.file))
        self.assertIsNone(loaded.stage_id)

    def test_a_stage_that_is_not_on_the_link_is_corrupt(self):
        self.at_stage(self.dog, "kita")
        other = self.project.add_language("Proto-Other", LanguageKind.PROTO_LANGUAGE)
        elsewhere = self.descents.add_stage(self.descents.link(other, self.project.add_language("Other")), "Elsewhere")
        self.project.save(self.file)
        for stage_id in [123_456, elsewhere.id]:
            with self.subTest(stage_id=stage_id):
                contents = FileContents.read(self.file)
                contents.records(ChunkType.EXCEPTIONS)[0].stage_id = stage_id
                bad = path.join(self.temp_dir.name, "bad.wwproj")
                contents.write(bad)
                with self.assertRaises(CorruptFileError):
                    Project.load(bad)

if __name__ == "__main__":
    unittest.main()
