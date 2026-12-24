# test/test_sound_changes.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from language_change import REGULAR, ChangeKind, Draft, LanguageChange, ScopeKind
from lexicon import Form
from sound_change import NotationError, SoundChange
from sound_context import WORD_BOUNDARY, Sound
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents, pb

class SoundChangeTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "s", "m", "a", "e", "i", "u"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def add(self, *notations: str) -> list[SoundChange]:
        return [self.descents.add_sound_change(self.link, notation) for notation in notations]

    def evolve(self, *forms: str) -> list[str]:
        # Put each Form in the parent, Recalculate, and read back what the daughter got, in the same order.
        lexicon = self.proto.lexicon
        for entry in list(lexicon):
            lexicon.remove(entry)
        for i, form in enumerate(forms):
            lexicon.add(Form.parse(form, self.proto.inventory.symbols), [f"word {i}"])
        self.project.recalculate(self.daughter)
        return [str(entry.form) for entry in self.daughter.lexicon]

class TestNotation(SoundChangeTestCase):
    def test_reads_the_usual_notation(self):
        cases = {
            "p > b / V_V": "p > b / V_V",
            "k → t͡ʃ / _i": "k > t͡ʃ / _i",
            "e -> 0 / _#": "e > ∅ / _#",
            "∅ > e / #_s": "∅ > e / #_s",
            "mp > m": "mp > m",
            "Vowel > ∅ / _#": "V > ∅ / _#",
            "VC > ∅ / _#": "VC > ∅ / _#",
        }
        for notation, written in cases.items():
            with self.subTest(notation=notation):
                change = self.descents.add_sound_change(self.link, notation)
                self.assertEqual(change.notation, written)
                # What it writes reads back the same.
                self.assertEqual(self.descents.read_notation(self.link, written), change.rule)

    def test_reads_sounds_classes_and_boundaries(self):
        rule = self.descents.read_notation(self.link, "Sk > ∅ / #_V")
        self.assertEqual(rule.target, (self.proto.get_class("Stop"), Sound("k")))
        self.assertEqual(rule.replacement, ())
        self.assertIs(rule.context.before, WORD_BOUNDARY)
        self.assertIs(rule.context.after, self.proto.get_class("Vowel"))

    def test_classes_come_from_the_parent_and_can_be_named(self):
        front = self.proto.add_class("Front vowel")
        front.add("e")
        front.add("i")
        # Only the parent's Classes count, not the daughter's.
        self.daughter.add_class("Mine", "M")
        change = self.descents.add_sound_change(self.link, "k > s / _[Front vowel]")
        self.assertIs(change.rule.context.after, front)
        # A Class with no label is written by its name, in brackets when it has a space.
        self.assertEqual(change.notation, "k > s / _[Front vowel]")
        with self.assertRaisesRegex(NotationError, "no Phoneme Class called or labelled M in Proto-Test"):
            self.descents.read_notation(self.link, "k > s / _M")

    def test_renaming_a_class_changes_the_notation(self):
        front = self.proto.add_class("Fronted", "Fr")
        change = self.descents.add_sound_change(self.link, "k > s / _Fr")
        front.label = ""
        self.assertEqual(change.notation, "k > s / _Fronted")
        front.name = "Front vowel"
        self.assertEqual(change.notation, "k > s / _[Front vowel]")

    def test_bad_notation_is_reported_clearly(self):
        cases = {
            "": "Write a Sound Change",
            "p b": "Use > once",
            "p > b > m": "Use > once",
            "p > b / V_V / #": "Use / only once",
            "> b": "before the >",
            "p >": "after the >",
            "p > b / V": "one _",
            "p > b / _V_": "one _",
            "p > b /": "Write the context",
            "p > V": "can't become a Phoneme Class",
            "# > a / _a": "# only goes in the context",
            "p > b / VV_": "can only be one sound",
            "p > b / Q_": "no Phoneme Class called or labelled Q",
            "p > b / [Nope]_": "no Phoneme Class called Nope",
            "p > b / [Vowel_": "needs a ]",
            "p > 9": "9 in what they become isn't an IPA sound",
            "p > p": "doesn't change anything",
            "∅ > ∅ / _#": "doesn't change anything",
            "∅ > e": "needs a context",
            "p∅ > b": "∅ has to stand on its own",
            "p_ > b": "_ can't go in",
        }
        for notation, message in cases.items():
            with self.subTest(notation=notation):
                with self.assertRaisesRegex(NotationError, message):
                    self.descents.add_sound_change(self.link, notation)
        self.assertEqual(self.descents.changes(self.link), [])

    def test_notation_errors_are_value_errors(self):
        self.assertTrue(issubclass(NotationError, ValueError))

class TestEditingChanges(SoundChangeTestCase):
    def test_changes_are_general_language_changes(self):
        change = self.descents.add_sound_change(self.link, "p > b / V_V", "Lenition", "  a sound softens between vowels ")
        self.assertIsInstance(change, LanguageChange)
        self.assertIs(change.kind, ChangeKind.SOUND)
        self.assertIs(change.scope, REGULAR)
        self.assertIs(change.scope.kind, ScopeKind.REGULAR)
        self.assertTrue(change.enabled)
        self.assertEqual(change.name, "Lenition")
        self.assertEqual(change.description, "a sound softens between vowels")
        self.assertIs(self.descents.descent_of(change), self.link)

    def test_changes_stay_in_order_with_stable_ids(self):
        first, second = self.add("p > b", "t > d")
        third = self.descents.add_sound_change(self.link, "k > g", index=0)
        self.assertEqual(self.descents.changes(self.link), [third, first, second])
        self.assertEqual(len({first.id, second.id, third.id}), 3)
        self.descents.move_change(third, 2)
        self.assertEqual(self.descents.changes(self.link), [first, second, third])
        self.descents.move_change(second, -5)
        self.assertEqual(self.descents.changes(self.link), [second, first, third])

    def test_edit_keeps_the_id_and_place(self):
        first, second = self.add("p > b", "t > d")
        second.name = "Voicing"
        second.enabled = False
        self.descents.set_notation(second, "t > d / V_V")
        self.assertEqual(self.descents.changes(self.link), [first, second])
        self.assertEqual(second.notation, "t > d / V_V")
        self.assertEqual((second.name, second.enabled), ("Voicing", False))

    def test_bad_edit_leaves_the_change_alone(self):
        change, = self.add("p > b")
        with self.assertRaises(NotationError):
            self.descents.set_notation(change, "p >")
        self.assertEqual(change.notation, "p > b")

    def test_remove(self):
        first, second = self.add("p > b", "t > d")
        self.descents.remove_change(first)
        self.assertEqual(self.descents.changes(self.link), [second])
        with self.assertRaises(ValueError):
            self.descents.remove_change(first)

    def test_changes_on_other_projects_links_are_refused(self):
        other = Project("Other")
        parent = other.add_language("Parent")
        link = other.descents.links_into(other.add_daughter(parent, "Daughter"))[0]
        with self.assertRaises(ValueError):
            self.descents.add_sound_change(link, "p > b")

    def test_a_change_whose_class_is_removed_stops_counting(self):
        nasal = self.proto.add_class("Nasals", "Nn")
        nasal.add("m")
        keep, _ = self.add("p > b", "Nn > ∅ / _#")
        self.proto.remove_class(nasal)
        self.assertEqual(self.descents.changes(self.link), [keep])
        self.assertEqual(self.evolve("pam"), ["bam"])
        loaded = self.round_trip()
        self.assertEqual([c.notation for c in loaded.descents.changes(loaded.descents.links_into(loaded.languages[1])[0])], ["p > b"])

    def test_removing_the_link_removes_its_changes(self):
        self.add("p > b")
        self.project.remove_language(self.proto)
        self.assertEqual(len(self.descents), 0)

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestRunningChanges(SoundChangeTestCase):
    def test_recalculation_runs_the_changes(self):
        self.add("p > b / V_V")
        self.assertEqual(self.evolve("apa", "pat", "tap"), ["aba", "pat", "tap"])

    def test_every_match_changes_at_once(self):
        self.add("a > e")
        self.assertEqual(self.evolve("katapa"), ["ketepe"])

    def test_a_change_cannot_feed_itself(self):
        # Matches are found in the Form as it was, so the new i doesn't set up another change.
        self.add("a > i / i_")
        self.assertEqual(self.evolve("iaa"), ["iia"])

    def test_feeding_order_matters(self):
        # a > e makes the e that k > s needs, so in this order it feeds it.
        self.add("a > e", "k > s / _e")
        self.assertEqual(self.evolve("ka"), ["se"])
        self.reorder()
        self.assertEqual(self.evolve("ka"), ["ke"])

    def test_bleeding_order_matters(self):
        # Dropping the last i takes away the i that k > s needs, so in this order it bleeds it.
        self.add("i > ∅ / _#", "k > s / _i")
        self.assertEqual(self.evolve("aki"), ["ak"])
        self.reorder()
        self.assertEqual(self.evolve("aki"), ["as"])

    def reorder(self):
        first = self.descents.changes(self.link)[0]
        self.descents.move_change(first, 1)

    def test_class_contexts(self):
        self.add("t > s / _Close")
        self.assertEqual(self.evolve("ti", "tu", "ta"), ["si", "su", "ta"])

    def test_hand_made_class_contexts(self):
        high = self.proto.add_class("High", "H")
        high.add("i")
        self.add("t > s / _H")
        self.assertEqual(self.evolve("ti", "tu"), ["si", "tu"])

    def test_class_targets(self):
        self.add("S > ∅ / _#")
        self.assertEqual(self.evolve("apat", "asak", "pas"), ["apa", "asa", "pas"])

    def test_word_boundaries(self):
        self.add("∅ > e / #_s", "a > ∅ / _#")
        self.assertEqual(self.evolve("sta", "pasta"), ["est", "past"])

    def test_sounds_made_by_an_earlier_change_are_in_default_classes(self):
        # ɛ isn't in the parent's Phoneme Inventory, but it's a vowel, so the next Change sees it as one.
        self.add("e > ɛ", "p > b / V_V")
        self.assertEqual(self.evolve("epe"), ["ɛbɛ"])

    def test_turned_off_changes_are_skipped(self):
        first, _ = self.add("p > b", "b > v")
        first.enabled = False
        self.assertEqual(self.evolve("pa"), ["pa"])
        first.enabled = True
        self.assertEqual(self.evolve("pa"), ["va"])

    def test_recalculating_after_an_edit_changes_the_same_entries(self):
        change, = self.add("p > b")
        self.evolve("pa")
        entry = list(self.daughter.lexicon)[0]
        self.descents.set_notation(change, "p > f")
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.changed, (entry,))
        self.assertEqual(str(entry.form), "fa")

    def test_evolve_runs_part_of_the_link(self):
        self.add("p > b", "b > v")
        entry = self.proto.lexicon.add(Form.parse("pa"), ["word"])
        self.assertEqual(str(self.descents.evolve(self.link, entry).form), "va")
        self.assertEqual(str(self.descents.evolve(self.link, entry, until=1).form), "ba")
        self.assertEqual(str(self.descents.evolve(self.link, entry, Form.parse("apu")).form), "avu")
        draft = self.descents.evolve(self.link, entry, until=0)
        self.assertEqual(draft, Draft(entry, entry.form))
        # Evolving doesn't touch the daughter.
        self.assertEqual(len(self.daughter.lexicon), 0)

    def test_affricates_stay_in_one_piece(self):
        self.proto.inventory.add("t͡s")
        self.add("t͡s > s")
        self.assertEqual(self.evolve("t͡sat"), ["sat"])

class TestLatinToSpanish(unittest.TestCase):
    """The textbook case: Latin intervocalic voiceless stops voice in Spanish, but its double stops only lose their length.

    Voicing has to come before degemination, or degemination would feed it and give *koba for copa.
    The vowel change u > o (from Latin's short u) comes first, and the final -m of the accusative is left off.
    """

    LEXICON = {"lupu": "lobo", "vita": "vida", "amiku": "amigo", "kuppa": "kopa", "bukka": "boka"}

    def setUp(self):
        self.project = Project("Romance")
        self.latin = self.project.add_language("Latin")
        self.latin.inventory.set_symbols(["p", "t", "k", "b", "d", "g", "m", "l", "r", "s", "v", "a", "e", "i", "o", "u"])
        for form in self.LEXICON:
            self.latin.lexicon.add(Form.parse(form), [form])
        self.spanish = self.project.add_daughter(self.latin, "Spanish")
        self.link = self.project.descents.links_into(self.spanish)[0]
        for notation, name, description in (
                ("u > o", "Vowel lowering", "short u becomes o"),
                ("p > b / V_V", "Lenition", "p softens to b between vowels"),
                ("t > d / V_V", "Lenition", "t softens to d between vowels"),
                ("k > g / V_V", "Lenition", "k softens to g between vowels"),
                ("pp > p", "Degemination", "a double p becomes single"),
                ("kk > k", "Degemination", "a double k becomes single")):
            self.project.descents.add_sound_change(self.link, notation, name, description)

    def spanish_forms(self) -> dict[str, str]:
        self.project.recalculate(self.spanish)
        return {entry.glosses[0]: str(entry.form) for entry in self.spanish.lexicon}

    def test_lenition_then_degemination(self):
        self.assertEqual(self.spanish_forms(), self.LEXICON)

    def test_degemination_first_feeds_lenition(self):
        changes = self.project.descents.changes(self.link)
        for change in changes[4:]:
            self.project.descents.move_change(change, 1)
        forms = self.spanish_forms()
        self.assertEqual((forms["kuppa"], forms["bukka"]), ("koba", "boga"))

    def test_round_trip_gives_the_same_daughter(self):
        with tempfile.TemporaryDirectory() as folder:
            file = path.join(folder, "romance.wwproj")
            self.project.save(file)
            loaded = Project.load(file)
        spanish = loaded.languages[1]
        link = loaded.descents.links_into(spanish)[0]
        self.assertEqual([(c.notation, c.name, c.description) for c in loaded.descents.changes(link)],
                         [(c.notation, c.name, c.description) for c in self.project.descents.changes(self.link)])
        loaded.recalculate(spanish)
        self.assertEqual({e.glosses[0]: str(e.form) for e in spanish.lexicon}, self.LEXICON)

class TestSavingChanges(SoundChangeTestCase):
    def build(self) -> list[SoundChange]:
        front = self.proto.add_class("Front vowel")
        front.add("e")
        changes = [self.descents.add_sound_change(self.link, "p > b / V_V", "Lenition", "a sound softens"),
                   self.descents.add_sound_change(self.link, "k > t͡ʃ / _[Front vowel]"),
                   self.descents.add_sound_change(self.link, "∅ > e / #_s"),
                   self.descents.add_sound_change(self.link, "VC > ∅ / _#")]
        changes[2].enabled = False
        self.descents.move_change(changes[3], 0)
        return changes

    def loaded_changes(self, project: Project) -> list[SoundChange]:
        daughter = next(language for language in project.languages if language.name == "Test")
        changes = project.descents.changes(project.descents.links_into(daughter)[0])
        return [change for change in changes if isinstance(change, SoundChange)]

    def test_round_trip_keeps_ids_order_and_everything_else(self):
        self.build()
        changes = self.descents.changes(self.link)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        self.assertEqual([(c.id, c.kind, c.notation, c.name, c.description, c.enabled, c.scope) for c in self.loaded_changes(loaded)],
                         [(c.id, c.kind, c.notation, c.name, c.description, c.enabled, c.scope) for c in changes])
        # The Classes are the loaded parent's own.
        loaded_parent = loaded.languages[0]
        rule = self.loaded_changes(loaded)[2].rule
        self.assertIs(rule.context.after, loaded_parent.get_class("Front vowel"))
        # New IDs don't collide with the loaded ones.
        link = loaded.descents.links_into(loaded.languages[1])[0]
        self.assertNotIn(loaded.descents.add_sound_change(link, "m > n").id, [c.id for c in changes])

    def test_saves_go_through_patches(self):
        change = self.build()[0]
        self.project.save(self.file)
        size = path.getsize(self.file)
        self.descents.set_notation(change, "t > d / V_V")
        self.project.save(self.file)
        # Only the one Change went into the patch, not the whole file again.
        self.assertGreater(path.getsize(self.file), size)
        self.assertLess(path.getsize(self.file) - size, 200)
        self.assertEqual(self.loaded_changes(Project.load(self.file))[1].notation, "t > d / V_V")
        self.assertEqual(self.loaded_changes(Project.load(self.file))[1].id, change.id)
        self.descents.remove_change(change)
        self.project.save(self.file)
        self.assertEqual(len(self.loaded_changes(Project.load(self.file))), 3)
        self.assertFalse(self.project.is_dirty)

    def test_files_without_changes_load_with_none(self):
        self.project.save(self.file)
        self.assertEqual(FileContents.read(self.file).records(ChunkType.LANGUAGE_CHANGES), [])
        self.assertEqual(self.loaded_changes(Project.load(self.file)), [])

    def save_with_record(self, index: int=0, **fields) -> str:
        # Take the saved Changes, and change one record by hand.
        contents = FileContents.read(self.file)
        record = sorted(contents.records(ChunkType.LANGUAGE_CHANGES), key=lambda r: r.position)[index]
        for key, value in fields.items():
            if isinstance(value, pb.ContextSide):
                getattr(record, key).CopyFrom(value)
            elif isinstance(value, list):
                del getattr(record, key)[:]
                getattr(record, key).extend(value)
            else:
                setattr(record, key, value)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_corrupt_changes(self):
        self.build()
        self.project.save(self.file)
        other_class = self.daughter.add_class("Elsewhere")
        self.project.save(self.file)
        a = self.proto.inventory.get("a")
        assert a is not None
        cases = [
            {"descent_id": 123_456},
            {"before": pb.ContextSide(kind=pb.CONTEXT_PHONEME_CLASS, id=other_class.id)},
            {"after": pb.ContextSide(kind=pb.CONTEXT_PHONEME, id=a.id)},
            {"before": pb.ContextSide(kind=pb.CONTEXT_SOUND, symbol=0)},
            {"target": [pb.ContextSide(kind=pb.CONTEXT_WORD_BOUNDARY)]},
            {"target": [], "replacement": []},
            {"replacement": [0]},
        ]
        for fields in cases:
            with self.subTest(fields=fields):
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with_record(**fields))

    def test_unknown_kinds_from_newer_versions(self):
        self.build()
        self.project.save(self.file)
        # An unknown Change kind is dropped, and an unknown Scope is read as Regular.
        self.assertEqual(len(self.loaded_changes(Project.load(self.save_with_record(kind=42)))), 3)
        self.assertIs(self.loaded_changes(Project.load(self.save_with_record(scope=42)))[0].scope, REGULAR)
        # A context kind this version doesn't know means nothing in particular.
        unknown = pb.ContextSide.FromString(bytes([8, 42]))
        loaded = self.loaded_changes(Project.load(self.save_with_record(1, before=unknown)))
        self.assertEqual(loaded[1].notation, "p > b / _V")

if __name__ == "__main__":
    unittest.main()
