# test/test_syllable_sound_changes.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from phonotactics import StressRule, SyllablePart
from sound_change import NotationError, SoundChange
from sound_context import Sound
from suprasegmentals import Suprasegmentals
from syllable_context import SuprasegmentalEdit, SyllableConditions, ToneTest
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

class SyllableChangeTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "b", "d", "g", "s", "m", "n", "a", "e", "i", "o", "u"])
        self.proto.phonotactics.add_syllable_structure("(C)V(C)")
        self.proto.suprasegmentals = Suprasegmentals(stress=True, tones=["˥", "˩"], length=True)
        self.proto.phonotactics.stress_rule = StressRule.PENULTIMATE
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def add(self, *notations: str) -> list[SoundChange]:
        return [self.descents.add_sound_change(self.link, notation) for notation in notations]

    def put(self, *forms: str):
        lexicon = self.proto.lexicon
        for entry in list(lexicon):
            lexicon.remove(entry)
        for i, form in enumerate(forms):
            lexicon.add(Form.parse(form, self.proto.inventory.symbols), [f"word {i}"])

    def evolve(self, *forms: str) -> list[str]:
        # Put each Form in the parent, Recalculate, and read back what the daughter got, in the same order.
        self.put(*forms)
        self.report = self.project.recalculate(self.daughter)
        return [str(entry.form) for entry in self.daughter.lexicon]

class TestNotation(SyllableChangeTestCase):
    def test_reads_and_writes_braces(self):
        cases = {
            "k > x / {Coda}": "k > x / {Coda}",
            "k > x / _{coda}": "k > x / {Coda}",
            "k{Coda} > x": "k > x / {Coda}",
            "V > ə / {unstressed}": "V > ə / {unstressed}",
            "V > ə / {not stressed}": "V > ə / {unstressed}",
            "p > f / V_V {Onset}": "p > f / V_V {Onset}",
            "p > f / {Onset} V_V": "p > f / V_V {Onset}",
            "V > {long} / _s{Coda}": "V > {long} / _s{Coda}",
            "V > {tone ˩} / _b": "V > {tone ˩} / _b",
            "a > e {tone 55, long}": "a > e {long, tone 55}",
            "a > o / {long, stressed, Nucleus}": "a > o / {Nucleus, stressed, long}",
            "a > o / {not tone ˥}": "a > o / {not tone ˥}",
            "a > o / {toneless} {short}": "a > o / {short, toneless}",
            "V > {toneless, unstressed, short}": "V > {unstressed, short, toneless}",
            "t > d / V{stressed}_V{unstressed}": "t > d / V{stressed}_V{unstressed}",
            "∅ > e / #_s{Onset}": "∅ > e / #_s{Onset}",
        }
        for notation, written in cases.items():
            with self.subTest(notation=notation):
                change = self.descents.add_sound_change(self.link, notation)
                self.assertEqual(change.notation, written)
                self.assertEqual(self.descents.read_notation(self.link, written), change.rule)

    def test_reads_what_each_brace_means(self):
        rule = self.descents.read_notation(self.link, "V > {long} / _s{Coda}")
        self.assertEqual(rule.replacement, ())
        self.assertEqual(rule.edit, SuprasegmentalEdit(long=True))
        self.assertEqual(rule.context.after, Sound("s"))
        self.assertEqual(rule.after_conditions, SyllableConditions(part=SyllablePart.CODA))
        self.assertTrue(rule.conditions.is_empty)
        rule = self.descents.read_notation(self.link, "k > x / {Coda, not tone ˥, stressed}")
        self.assertEqual(rule.conditions, SyllableConditions(SyllablePart.CODA, True, None, "˥", ToneTest.IS_NOT))
        self.assertTrue(rule.needs_syllables)
        self.assertFalse(self.descents.read_notation(self.link, "a > o / {long}").needs_syllables)
        self.assertTrue(self.descents.read_notation(self.link, "p > b / V_V").is_plain)

    def test_bad_braces_are_reported_clearly(self):
        cases = {
            "k > x / {Coda": "A { needs a } after it",
            "k > x / Coda}": "A } needs a { before it",
            "k > x / {}": "Write a syllable position or Suprasegmental in the { }",
            "k > x / {Rhyme}": "Rhyme isn't a syllable position or Suprasegmental. Use Onset",
            "k > x / {Coda, Onset}": "The sounds that change can't be both Coda and Onset",
            "V > ə / {stressed, unstressed}": "can't be both stressed and unstressed",
            "V > ə / {tone ˥, tone ˩}": "can't be both tone ˥ and tone ˩",
            "V > ə / {tone}": "Say which tone after tone",
            "V > ə / {not}": "Say what it isn't after not",
            "V > ə / {not Coda}": "{not Coda} can't be used",
            "k > x / #{Coda}_": "# is the edge of the word, so it can't be {Coda}",
            "k > ∅ {long}": "∅ drops the sounds, so they can't get {long}",
            "k > {Coda}": "can't move sounds to another syllable position",
            "V > {not tone ˥}": "Write the tone they get",
            "∅ > e / #_s {Onset}": "∅ has no sounds to be {Onset}",
            "∅ > {long} / #_s": "Adding a sound needs the sound it adds",
            "{Coda} > x": "Write the sounds that change before the {",
        }
        for notation, message in cases.items():
            with self.subTest(notation=notation):
                with self.assertRaises(NotationError) as caught:
                    self.descents.read_notation(self.link, notation)
                self.assertIn(message, str(caught.exception))

    def test_a_suprasegmental_edit_alone_changes_something(self):
        # a > a doesn't change anything, but giving it Length does.
        self.assertEqual(self.add("a > a {long}")[0].notation, "a > a {long}")
        with self.assertRaises(NotationError):
            self.descents.read_notation(self.link, "a > a / {Coda}")

class TestSyllablePositions(SyllableChangeTestCase):
    def test_a_coda_only_change(self):
        # Stops become fricatives in a Coda, but stay in an Onset.
        self.add("k > x / {Coda}", "t > s / {Coda}")
        self.assertEqual(self.evolve("pak", "kap", "takta", "aktak", "patpat"), ["pax", "kap", "taxta", "axtax", "paspas"])
        self.assertEqual(self.report.problems, ())

    def test_an_onset_only_change(self):
        self.add("p > f / {Onset}")
        self.assertEqual(self.evolve("papa", "apta", "pap"), ["fafa", "apta", "fap"])

    def test_context_sides_can_have_a_position(self):
        # n assimilates to a following k only when that k ends the syllable too.
        self.add("a > e / _k{Coda}")
        self.assertEqual(self.evolve("pak", "paka", "pakta"), ["pek", "paka", "pekta"])

    def test_syllables_use_maximal_onset(self):
        # With (C)V(C), a lone consonant between vowels starts the next syllable, so it isn't a Coda.
        self.add("t > ʔ / {Coda}")
        self.assertEqual(self.evolve("ata", "atta"), ["ata", "aʔta"])

    def test_sounds_an_earlier_change_made_still_fit_the_syllables(self):
        # ɛ and x aren't in the parent, but the default Classes still count them, so the Form can be split.
        self.add("e > ɛ", "k > x / {Coda}", "x > h / {Coda}")
        self.assertEqual(self.evolve("pek"), ["pɛh"])
        self.assertEqual(self.report.problems, ())

class TestStress(SyllableChangeTestCase):
    def test_an_unstressed_vowel_change(self):
        # The parent stresses the penultimate syllable, so the other vowels reduce.
        self.add("V > ə / {unstressed}")
        self.assertEqual(self.evolve("patata", "tapa", "pa"), ["pətatə", "tapə", "pa"])

    def test_a_written_stress_mark_wins_over_the_rule(self):
        self.add("V > ə / {unstressed}")
        self.assertEqual(self.evolve("ˈpatata", "paˈtata"), ["ˈpatətə", "pəˈtatə"])

    def test_other_stress_rules(self):
        self.add("V > ə / {unstressed}")
        self.proto.phonotactics.stress_rule = StressRule.INITIAL
        self.assertEqual(self.evolve("patata"), ["patətə"])
        self.proto.phonotactics.stress_rule = StressRule.FINAL
        self.assertEqual(self.evolve("patata"), ["pətəta"])

    def test_stress_that_cant_be_known_matches_neither_way(self):
        self.add("a > e / {unstressed}", "o > u / {stressed}")
        self.proto.phonotactics.stress_rule = StressRule.FREE
        self.assertEqual(self.evolve("pata", "poto"), ["pata", "poto"])
        self.proto.suprasegmentals = Suprasegmentals(stress=False)
        self.assertEqual(self.evolve("pata", "poto", "ˈpota"), ["pata", "poto", "ˈpute"])

    def test_stress_can_move(self):
        # Stress moves onto a syllable with a Coda, and the old mark goes.
        self.add("V > {stressed} / _C{Coda}")
        self.assertEqual(self.evolve("patak", "ˈpatak", "pata"), ["paˈtak", "paˈtak", "pata"])

    def test_a_written_stress_can_be_taken_off(self):
        self.add("V > {unstressed} / _k")
        self.assertEqual(self.evolve("paˈtak"), ["patak"])

    def test_stress_marks_are_stepped_over(self):
        # A plain Change still sees the sounds on both sides of a ˈ next to each other.
        self.add("t > d / V_V")
        self.assertEqual(self.evolve("aˈta"), ["aˈda"])

class TestTone(SyllableChangeTestCase):
    def test_tonogenesis(self):
        # A vowel before a voiced stop gets a low tone, then the stops lose their voicing, so the tone is all that's left of it.
        self.add("V > {tone ˩} / _b{Onset}", "V > {tone ˩} / _d{Onset}", "b > p", "d > t")
        self.assertEqual(self.evolve("aba", "ada", "apa", "kab"), ["a˩pa", "a˩ta", "apa", "kap"])

    def test_letter_tones_go_after_the_syllable(self):
        self.add("V > {tone ˥} / _C{Coda}")
        self.assertEqual(self.evolve("pakta"), ["pak˥ta"])

    def test_diacritic_tones_go_on_the_vowel(self):
        self.add("V > {tone ́} / _C{Coda}")
        self.assertEqual(self.evolve("patak"), ["paták"])

    def test_named_tones_are_written_raised(self):
        self.add("V > {tone high} / _C{Coda}")
        self.assertEqual(self.evolve("pak"), ["pak⁽ʰⁱᵍʰ⁾"])

    def test_a_context_can_require_or_exclude_a_tone(self):
        self.add("a > o / {tone ˥}", "e > i / {not tone ˥}", "u > o / {toneless}")
        self.assertEqual(self.evolve("pa˥ta˩", "pe˥te˩", "pu˥tu"), ["po˥ta˩", "pe˥ti˩", "pu˥to"])

    def test_tones_written_in_other_ways_match(self):
        self.add("a > o / {tone 55}", "e > i / {tone high}")
        self.assertEqual(self.evolve("pa⁵⁵ta", "pe⁽ʰⁱᵍʰ⁾te"), ["po⁵⁵ta", "pi⁽ʰⁱᵍʰ⁾te"])

    def test_a_tone_diacritic_stays_on_the_changed_vowel(self):
        # á is matched as a, and keeps its tone when it becomes e.
        self.add("a > e")
        self.assertEqual(self.evolve("pák", "pak"), ["pék", "pek"])

    def test_naming_the_toned_sound_replaces_its_tone(self):
        self.add("á > a")
        self.assertEqual(self.evolve("pák"), ["pak"])

    def test_tones_can_be_taken_away(self):
        self.add("V > {toneless}")
        self.assertEqual(self.evolve("pa˥ka˩", "pák"), ["paka", "pak"])

    def test_changing_a_tone_replaces_the_old_one(self):
        self.add("V > {tone ˩} / {tone ˥}")
        # A tone mark typed inside the syllable still counts, and the new one goes after the syllable.
        self.assertEqual(self.evolve("pa˥ka˩", "pa˥k", "pák"), ["pa˩ka˩", "pak˩", "pák"])

class TestLength(SyllableChangeTestCase):
    def test_compensatory_lengthening(self):
        # The vowel before a Coda s gets long, then the s is lost.
        self.add("V > {long} / _s{Coda}", "s > ∅ / {Coda}")
        self.assertEqual(self.evolve("pasta", "masa", "kas"), ["paːta", "masa", "kaː"])

    def test_a_context_can_require_or_exclude_length(self):
        # Length is part of the Form, so it doesn't need syllables.
        self.add("a > o / {long}", "e > i / {short}")
        self.assertEqual(self.evolve("paːta", "peːte"), ["poːta", "peːti"])

    def test_length_can_be_taken_away(self):
        self.add("V > {short}")
        self.assertEqual(self.evolve("paːt", "pat"), ["pat", "pat"])

    def test_length_checks_dont_need_syllables(self):
        # The parent has no Syllable Structures, but a Length-only Change still runs.
        self.proto.phonotactics.remove_syllable_structure(self.proto.phonotactics.syllable_structures[0])
        self.add("a > o / {long}")
        self.assertEqual(self.evolve("paːta"), ["poːta"])
        self.assertEqual(self.report.problems, ())

class TestFormsThatCantBeSplit(SyllableChangeTestCase):
    def test_they_are_reported_and_left_alone(self):
        change = self.add("k > x / {Coda}")[0]
        self.assertEqual(self.evolve("kkak", "pak"), ["kkak", "pax"])
        self.assertEqual(len(self.report.problems), 1)
        problem = self.report.problems[0]
        self.assertIs(problem.change, change)
        # The entry is the parent Entry the inherited one comes from.
        self.assertIn(problem.entry, list(self.proto.lexicon))
        self.assertEqual(str(problem.entry.form), "kkak")
        self.assertEqual(problem.message,
                         "/kkak/ can't be split into syllables that fit the parent's Syllable Structures, so k > x / {Coda} skipped it")

    def test_later_changes_still_run(self):
        self.add("k > x / {Coda}", "a > e")
        self.assertEqual(self.evolve("kkak"), ["kkek"])
        self.assertEqual(len(self.report.problems), 1)

    def test_forms_the_change_cant_touch_arent_reported(self):
        # There's no k, so it doesn't matter that /sta/ can't be split.
        self.add("k > x / {Coda}")
        self.assertEqual(self.evolve("sta"), ["sta"])
        self.assertEqual(self.report.problems, ())

    def test_no_syllable_structures(self):
        self.proto.phonotactics.remove_syllable_structure(self.proto.phonotactics.syllable_structures[0])
        self.add("k > x / {Coda}")
        self.assertEqual(self.evolve("pak"), ["pak"])
        self.assertIn("since the parent has no Syllable Structures that can be used", self.report.problems[0].message)

    def test_evolve_carries_the_problems(self):
        change = self.add("k > x / {Coda}")[0]
        self.put("kkak")
        draft = self.descents.evolve(self.link, next(iter(self.proto.lexicon)))
        self.assertEqual([p.change for p in draft.problems], [change])
        # The report is still empty, since nothing in the daughter changed the second time.
        self.project.recalculate(self.daughter)
        report = self.project.recalculate(self.daughter)
        self.assertTrue(report.is_empty)
        self.assertEqual(len(report.problems), 1)

class TestPlainChangesAreUnchanged(SyllableChangeTestCase):
    def test_plain_changes_dont_need_syllables(self):
        # A Form that can't be split doesn't stop a Change without positions or Suprasegmentals.
        self.add("k > x")
        self.assertEqual(self.evolve("kkak"), ["xxax"])
        self.assertEqual(self.report.problems, ())

    def test_syllabify_can_let_in_new_sounds(self):
        phonotactics = self.proto.phonotactics
        self.assertIsNone(phonotactics.syllabify(("p", "ɛ", "x")))
        from phoneme_classes import PhonemeClass
        syllables = phonotactics.syllabify(("p", "ɛ", "x"), PhonemeClass.covers)
        assert syllables is not None
        self.assertEqual(syllables[0].coda, ("x",))

class TestSaving(SyllableChangeTestCase):
    def build(self) -> list[SoundChange]:
        return self.add("k > x / {Coda, not tone ˥}", "V > {long} / _s{Coda}", "V > {tone ˩, unstressed} / _b", "t > d / V{stressed}_V{short}",
                        "a > e {toneless}", "p > b")

    def loaded(self, file: str) -> list[SoundChange]:
        project = Project.load(file)
        daughter = next(language for language in project.languages if language.name == "Test")
        return [c for c in project.descents.changes(project.descents.links_into(daughter)[0]) if isinstance(c, SoundChange)]

    def test_round_trip(self):
        changes = self.build()
        self.project.save(self.file)
        loaded = self.loaded(self.file)
        self.assertEqual([c.notation for c in loaded], [c.notation for c in changes])
        self.assertEqual([(c.rule.conditions, c.rule.before_conditions, c.rule.after_conditions, c.rule.edit) for c in loaded],
                         [(c.rule.conditions, c.rule.before_conditions, c.rule.after_conditions, c.rule.edit) for c in changes])
        # Loaded rules split Forms with the loaded parent's Phonotactics.
        project = Project.load(self.file)
        first = project.descents.changes(project.descents.links_into(project.languages[1])[0])[0]
        assert isinstance(first, SoundChange)
        self.assertIs(first.rule.phonotactics, project.languages[0].phonotactics)
        self.put("pak")
        self.project.save(self.file)
        project = Project.load(self.file)
        project.recalculate(project.languages[1])
        # k > x in the Coda, a > e, then p > b.
        self.assertEqual([str(e.form) for e in project.languages[1].lexicon], ["bex"])

    def test_plain_changes_save_as_before(self):
        self.add("p > b / V_V")
        self.project.save(self.file)
        record = FileContents.read(self.file).records(ChunkType.LANGUAGE_CHANGES)[0]
        self.assertFalse(record.HasField("target_conditions"))
        self.assertFalse(record.HasField("suprasegmentals"))
        self.assertFalse(record.before.HasField("conditions"))

    def test_saves_go_through_patches(self):
        change = self.build()[0]
        self.project.save(self.file)
        self.descents.set_notation(change, "k > x / {Onset}")
        self.project.save(self.file)
        self.assertEqual(self.loaded(self.file)[0].notation, "k > x / {Onset}")
        self.assertFalse(self.project.is_dirty)

    def save_with(self, index: int, edit) -> str:
        contents = FileContents.read(self.file)
        record = sorted(contents.records(ChunkType.LANGUAGE_CHANGES), key=lambda r: r.position)[index]
        edit(record, contents.strings)
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_corrupt_records(self):
        self.build()
        self.add("∅ > e / #_s")
        self.project.save(self.file)

        def blank_tone(record, strings):
            record.target_conditions.tone = 0

        def both_tones(record, strings):
            record.suprasegmentals.tone = record.target_conditions.tone or 1

        def conditions_on_epenthesis(record, strings):
            record.target_conditions.part = 1

        def conditions_on_a_boundary(record, strings):
            record.before.conditions.part = 1

        def conditions_on_nothing(record, strings):
            record.after.conditions.part = 1

        cases = [(0, blank_tone), (4, both_tones), (6, conditions_on_epenthesis), (6, conditions_on_a_boundary), (0, conditions_on_nothing)]
        for index, edit in cases:
            with self.subTest(edit=edit.__name__):
                with self.assertRaises(CorruptFileError):
                    Project.load(self.save_with(index, edit))

    def test_unknown_values_from_newer_versions(self):
        self.build()
        self.project.save(self.file)

        def unknown(record, strings):
            record.target_conditions.part = 9
            record.target_conditions.tone_test = 9  # pyright: ignore[reportAttributeAccessIssue]  A value from a newer version.
            record.target_conditions.stress = 9  # pyright: ignore[reportAttributeAccessIssue]

        # They mean anywhere, any tone, and either, so the Change is plain.
        self.assertEqual(self.loaded(self.save_with(0, unknown))[0].notation, "k > x")

class TestOldFiles(unittest.TestCase):
    def test_changes_saved_before_braces_load_plain(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            file = path.join(temp_dir, "old.wwproj")
            project = Project("Family")
            proto = project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
            proto.inventory.set_symbols(["p", "b", "a"])
            daughter = project.add_daughter(proto, "Test")
            project.descents.add_sound_change(project.descents.links_into(daughter)[0], "p > b / V_V")
            project.save(file)
            # A file from before this version has none of the new fields.
            contents = FileContents.read(file)
            for record in contents.records(ChunkType.LANGUAGE_CHANGES):
                record.ClearField("target_conditions")
                record.ClearField("suprasegmentals")
            contents.write(file)
            loaded = Project.load(file)
            change = loaded.descents.changes(loaded.descents.links_into(loaded.languages[1])[0])[0]
            self.assertTrue(change.rule.is_plain)  # pyright: ignore[reportAttributeAccessIssue]  It's a Sound Change.
            self.assertEqual(change.notation, "p > b / V_V")

if __name__ == "__main__":
    unittest.main()
