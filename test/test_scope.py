# test/test_scope.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar_exception import GrammarContent
from language_change import REGULAR, Scope, ScopeKind
from lexicon import Entry
from sound_change import SoundChange
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

class ScopeTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["b", "r", "i", "d", "t", "a", "k", "s"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("noun")
        self.verb = grammar.add_part_of_speech("verb")
        self.weak = grammar.default_inflection_class(self.verb)
        self.strong = grammar.add_inflection_class(self.verb, "strong")
        self.old = self.project.tags.add("old")
        self.rare = self.project.tags.add("rare")
        lexicon = self.proto.lexicon
        # Every word has an i, so a Regular i > e hits them all.
        self.brid = lexicon.add("brid", ["bird"])
        self.tita = self.word("tita", ["teat"], self.noun, tags=[self.old])
        self.kitas = self.word("kitas", ["sing"], self.verb, self.strong, tags=[self.rare])
        self.sita = self.word("sita", ["sit"], self.verb, tags=[self.old])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def word(self, form: str, glosses: list[str], part_of_speech=None, inflection_class=None, tags=()) -> Entry:
        entry = self.proto.lexicon.add(form, glosses)
        if part_of_speech is not None:
            self.proto.grammar.set_part_of_speech(entry, part_of_speech)
        if inflection_class is not None:
            self.proto.grammar.set_inflection_class(entry, inflection_class)
        for tag in tags:
            self.proto.lexicon.tag(entry, tag)
        return entry

    def forms(self) -> list[str]:
        # Recalculate, and give the daughter's Forms in the parent's order.
        self.project.recalculate(self.daughter)
        return [str(entry.form) for entry in self.daughter.lexicon]

    def scoped(self, notation: str, scope: Scope) -> SoundChange:
        change = self.descents.add_sound_change(self.link, notation)
        self.descents.set_scope(change, scope)
        return change

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestScopes(ScopeTestCase):
    def test_new_changes_are_regular(self):
        change = self.descents.add_sound_change(self.link, "i > e")
        self.assertIs(change.scope, REGULAR)
        self.assertIs(change.scope.kind, ScopeKind.REGULAR)
        self.assertFalse(change.scope.is_filtered)
        self.assertEqual(self.forms(), ["bred", "teta", "ketas", "seta"])

    def test_a_sporadic_change_only_hits_its_entries(self):
        # brid > bird is metathesis in one word, not a sound law.
        self.scoped("r > ir / b_i", Scope.sporadic([self.brid]))
        self.scoped("i > ∅ / r_d", Scope.sporadic([self.brid]))
        self.scoped("i > e / s_t", Scope.sporadic([self.sita.id]))
        self.assertEqual(self.forms(), ["bird", "tita", "kitas", "seta"])

    def test_a_sporadic_change_with_no_entries_hits_nothing(self):
        self.scoped("i > e", Scope.sporadic([]))
        self.assertEqual(self.forms(), ["brid", "tita", "kitas", "sita"])

    def test_part_of_speech_filters(self):
        self.scoped("i > e", Scope.regular(parts_of_speech=[self.verb]))
        self.assertEqual(self.forms(), ["brid", "tita", "ketas", "seta"])

    def test_inflection_class_filters(self):
        # sita is in the verbs' default Class without picking it, so it counts as weak.
        change = self.scoped("i > e", Scope.regular(inflection_classes=[self.strong]))
        self.assertEqual(self.forms(), ["brid", "tita", "ketas", "sita"])
        self.descents.set_scope(change, Scope.regular(inflection_classes=[self.weak]))
        self.assertEqual(self.forms(), ["brid", "tita", "kitas", "seta"])

    def test_tag_filters(self):
        self.scoped("i > e", Scope.regular(tags=[self.old]))
        self.assertEqual(self.forms(), ["brid", "teta", "kitas", "seta"])

    def test_values_in_one_filter_are_alternatives(self):
        self.scoped("i > e", Scope.regular(parts_of_speech=[self.noun, self.verb]))
        self.assertEqual(self.forms(), ["brid", "teta", "ketas", "seta"])

    def test_filters_combine(self):
        # Verbs tagged old: only sita.
        self.scoped("i > e", Scope.regular(parts_of_speech=[self.verb], tags=[self.old]))
        self.assertEqual(self.forms(), ["brid", "tita", "kitas", "seta"])

    def test_filters_limit_a_sporadic_change_too(self):
        self.scoped("i > e", Scope.sporadic([self.brid, self.tita, self.kitas], parts_of_speech=[self.verb]))
        self.assertEqual(self.forms(), ["brid", "tita", "ketas", "sita"])

    def test_scopes_check_the_parent_entry(self):
        # The daughter's Grammar has no noun any more, so its Entries have no Part of Speech, but the parent's do.
        # Removing the inherited ones is kept as Grammar Exceptions, so Recalculating doesn't bring them back (ADR 0005).
        before = GrammarContent.of(self.daughter.grammar)
        for part_of_speech in list(self.daughter.grammar.parts_of_speech):
            self.daughter.grammar.remove_part_of_speech(part_of_speech)
        self.descents.keep_grammar_edits(self.daughter, before)
        self.scoped("i > e", Scope.regular(parts_of_speech=[self.noun]))
        self.forms()
        self.assertTrue(all(entry.part_of_speech_id is None for entry in self.daughter.lexicon))
        self.assertEqual(str(self.daughter.lexicon.search("teat")[0].form), "teta")

    def test_evolve_checks_the_scope(self):
        self.scoped("i > e", Scope.sporadic([self.brid]))
        self.assertEqual(str(self.descents.evolve(self.link, self.brid).form), "bred")
        self.assertEqual(str(self.descents.evolve(self.link, self.tita).form), "tita")

    def test_changing_the_scope_changes_the_next_recalculation(self):
        change = self.scoped("i > e", Scope.sporadic([self.brid]))
        self.assertEqual(self.forms(), ["bred", "tita", "kitas", "sita"])
        self.descents.set_scope(change, REGULAR)
        self.assertEqual(self.forms(), ["bred", "teta", "ketas", "seta"])

    def test_a_regular_scope_cannot_pick_entries(self):
        with self.assertRaises(ValueError):
            Scope(ScopeKind.REGULAR, frozenset([self.brid.id]))

    def test_scopes_must_point_into_the_parent(self):
        change = self.descents.add_sound_change(self.link, "i > e")
        own = self.daughter.lexicon.add("mine", ["mine"])
        other = self.project.add_language("Other")
        other_pos = other.grammar.add_part_of_speech("verb")
        other_project_tag = Project("Elsewhere").tags.add("old")
        bad = [
            Scope.sporadic([own]),
            Scope.sporadic([123_456]),
            Scope.regular(parts_of_speech=[other_pos]),
            Scope.regular(inflection_classes=[other.grammar.default_inflection_class(other_pos)]),
            Scope.regular(tags=[other_project_tag]),
        ]
        for scope in bad:
            with self.subTest(scope=scope):
                with self.assertRaises(ValueError):
                    self.descents.set_scope(change, scope)
                self.assertIs(change.scope, REGULAR)

    def test_removed_entries_drop_out_of_a_sporadic_scope(self):
        change = self.scoped("i > e", Scope.sporadic([self.brid, self.tita]))
        self.proto.lexicon.remove(self.brid)
        self.assertEqual(self.descents.changes(self.link), [change])
        self.assertEqual(change.scope.live_entry_ids(self.proto), [self.tita.id])
        loaded = self.round_trip()
        [loaded_change] = loaded.descents.changes(loaded.descents.links_into(loaded.languages[1])[0])
        self.assertEqual(loaded_change.scope.entry_ids, {self.tita.id})

    def test_removed_filter_values_drop_out(self):
        self.scoped("i > e", Scope.regular(parts_of_speech=[self.noun, self.verb], tags=[self.old, self.rare]))
        self.proto.grammar.remove_part_of_speech(self.noun)
        self.project.tags.remove(self.rare)
        self.assertEqual(self.forms(), ["brid", "tita", "kitas", "seta"])
        loaded = self.round_trip()
        [change] = loaded.descents.changes(loaded.descents.links_into(loaded.languages[1])[0])
        self.assertEqual([p.name for p in change.scope.parts_of_speech], ["verb"])
        self.assertEqual([t.name for t in change.scope.tags], ["old"])

    def test_a_filter_that_lost_every_value_stops_counting(self):
        # It would match nothing now, and saved without its values it would match everything, so it's dropped instead.
        self.scoped("i > e", Scope.regular(inflection_classes=[self.strong]))
        kept = self.scoped("a > o", Scope.regular(tags=[self.old]))
        self.proto.grammar.remove_inflection_class(self.strong)
        self.assertEqual(self.descents.changes(self.link), [kept])
        self.assertEqual(self.forms(), ["brid", "tito", "kitas", "sito"])
        loaded = self.round_trip()
        self.assertEqual([c.notation for c in loaded.descents.changes(loaded.descents.links_into(loaded.languages[1])[0])], ["a > o"])

class TestScopeFiles(ScopeTestCase):
    def build(self) -> list[SoundChange]:
        return [
            self.descents.add_sound_change(self.link, "i > e"),
            self.scoped("r > ir / b_i", Scope.sporadic([self.brid, self.sita], tags=[self.old])),
            self.scoped("a > o", Scope.regular(parts_of_speech=[self.verb], inflection_classes=[self.strong, self.weak], tags=[self.old, self.rare])),
        ]

    def describe(self, scope: Scope) -> tuple:
        return (scope.kind, sorted(scope.entry_ids), sorted(p.id for p in scope.parts_of_speech), sorted(c.id for c in scope.inflection_classes),
                sorted(t.id for t in scope.tags))

    def loaded_changes(self, project: Project) -> list[SoundChange]:
        daughter = next(language for language in project.languages if language.name == "Test")
        return project.descents.changes(project.descents.links_into(daughter)[0])  # pyright: ignore[reportReturnType]

    def test_round_trip(self):
        changes = self.build()
        loaded = self.round_trip()
        loaded_changes = self.loaded_changes(loaded)
        self.assertEqual([self.describe(c.scope) for c in loaded_changes], [self.describe(c.scope) for c in changes])
        self.assertIs(loaded_changes[0].scope, REGULAR)
        # The filters are the loaded Project's own Parts of Speech, Classes, and Tags.
        parent = loaded.languages[0]
        self.assertEqual(loaded_changes[2].scope.parts_of_speech, {parent.grammar.find_part_of_speech("verb")})
        self.assertTrue(loaded_changes[2].scope.tags <= set(loaded.tags))
        # And they still work.
        self.project.recalculate(self.daughter)
        loaded.recalculate(loaded.languages[1])
        self.assertEqual([str(e.form) for e in loaded.languages[1].lexicon], [str(e.form) for e in self.daughter.lexicon])

    def test_scope_edits_go_through_patches(self):
        change = self.build()[0]
        self.project.save(self.file)
        size = path.getsize(self.file)
        self.descents.set_scope(change, Scope.sporadic([self.tita]))
        self.project.save(self.file)
        self.assertGreater(path.getsize(self.file), size)
        self.assertLess(path.getsize(self.file) - size, 200)
        self.assertEqual(self.loaded_changes(Project.load(self.file))[0].scope.entry_ids, {self.tita.id})

    def save_with_record(self, index: int=0, **fields) -> str:
        # Take the saved Changes, and change one record by hand.
        contents = FileContents.read(self.file)
        record = sorted(contents.records(ChunkType.LANGUAGE_CHANGES), key=lambda r: r.position)[index]
        for key, value in fields.items():
            if isinstance(value, list):
                del getattr(record, key)[:]
                getattr(record, key).extend(value)
            else:
                setattr(record, key, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_corrupt_scopes(self):
        self.build()
        own = self.daughter.lexicon.add("mine", ["mine"])
        # The daughter has its own copy of the parent's Parts of Speech (#82), which aren't the parent's.
        other_pos = self.daughter.grammar.add_part_of_speech("adverb")
        self.project.save(self.file)
        cases = [
            (1, {"scope_entry_ids": [own.id]}),
            (1, {"scope_entry_ids": [123_456]}),
            (0, {"scope_entry_ids": [self.brid.id]}),
            (2, {"scope_part_of_speech_ids": [other_pos.id]}),
            (2, {"scope_inflection_class_ids": [self.daughter.grammar.default_inflection_class(other_pos).id]}),
            (2, {"scope_tag_ids": [123_456]}),
        ]
        for index, fields in cases:
            with self.subTest(fields=fields):
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with_record(index, **fields))

    def test_unknown_scope_kinds_are_regular_with_their_filters(self):
        self.build()
        self.project.save(self.file)
        changes = self.loaded_changes(Project.load(self.save_with_record(1, scope=42)))
        self.assertIs(changes[1].scope.kind, ScopeKind.REGULAR)
        self.assertEqual(changes[1].scope.entry_ids, frozenset())
        self.assertEqual([t.name for t in changes[1].scope.tags], ["old"])

    def test_old_files_have_regular_changes(self):
        self.descents.add_sound_change(self.link, "i > e")
        self.project.save(self.file)
        # A file from before Scopes had filters has none of the new fields, which is the same as this one with them blank.
        record = FileContents.read(self.file).records(ChunkType.LANGUAGE_CHANGES)[0]
        self.assertEqual(list(record.scope_entry_ids) + list(record.scope_part_of_speech_ids), [])
        self.assertIs(self.loaded_changes(Project.load(self.file))[0].scope, REGULAR)

if __name__ == "__main__":
    unittest.main()
