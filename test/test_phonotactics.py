# test/test_phonotactics.py

import os
from dataclasses import replace
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from phonotactics import LENGTH_MARK, STRESS_MARK, CantSyllabify, ConstraintAtom, ConstraintMode, ConstraintViolation, IPAFeature, LengthNotAllowed, StressRule, SyllablePart, SyllablePosition, tone_mark, write_syllables
from wordweaver_project import Project
from wwformat import ChunkType, FileContents, pb

class TestPhonotactics(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Test")
        self.language.inventory.set_symbols(["p", "t", "k", "s", "m", "n", "l", "a", "i", "u"])
        self.phonotactics = self.language.phonotactics

    def tearDown(self):
        self.temp_dir.cleanup()

    def split(self, form: str) -> str | None:
        syllables = self.phonotactics.syllabify(form)
        return None if syllables is None else write_syllables(syllables)

    def passes(self, form: str) -> bool:
        return self.phonotactics.check(form) == []

    def round_trip(self):
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        return Project.load(self.file).languages[0]

    def test_default_classes_have_labels(self):
        self.assertEqual(self.language.class_with_label("C").name, "Consonant")
        self.assertEqual(self.language.class_with_label("V").name, "Vowel")
        self.assertEqual(self.language.class_with_label("N").symbols, ["m", "n"])
        self.assertEqual(self.language.class_with_label("S").symbols, ["p", "t", "k"])
        self.assertIsNone(self.language.class_with_label("Q"))

    def test_any_class_can_get_a_label(self):
        liquids = self.language.add_class("Liquid", "R")
        liquids.add("l")
        self.assertIs(self.language.class_with_label("R"), liquids)
        sibilant = self.language.get_class("Sibilant")
        sibilant.label = "Z"
        self.assertIs(self.language.class_with_label("Z"), sibilant)
        # Labels are a capital letter, maybe with small letters or digits after it, and each one is used once.
        for bad in ("c", "CC", "C ", "(C)", "1", "V"):
            with self.assertRaises(ValueError):
                liquids.label = bad
        self.assertEqual(liquids.label, "R")
        liquids.label = "Lq2"
        liquids.label = ""
        self.assertEqual(liquids.label, "")
        with self.assertRaises(ValueError):
            self.language.add_class("Other", "C")

    def test_notation_is_tidied_and_split_into_parts(self):
        structure = self.phonotactics.add_syllable_structure(" (C) (C) V (C) ")
        self.assertEqual(structure.notation, "(C)(C)V(C)")
        self.assertEqual([(p.label, p.optional) for p in structure.positions], [("C", True), ("C", True), ("V", False), ("C", True)])
        self.assertEqual([p.part for p in structure.positions], [SyllablePart.ONSET, SyllablePart.ONSET, SyllablePart.NUCLEUS, SyllablePart.CODA])
        self.assertEqual(len(structure.part(SyllablePart.ONSET)), 2)
        self.assertEqual(structure.part(SyllablePart.NUCLEUS)[0].phoneme_class.name, "Vowel")
        self.assertEqual(self.phonotactics.syllable_structures, [structure])

    def test_bad_notation_is_refused(self):
        for bad in ("", "(C", "(CC)V", "C)V", "CvC", "QV", "CC", "(V)", "C?V"):
            with self.subTest(notation=bad), self.assertRaises(ValueError):
                self.phonotactics.add_syllable_structure(bad)
        self.phonotactics.add_syllable_structure("CV")
        with self.assertRaises(ValueError):
            self.phonotactics.add_syllable_structure("C V")
        self.assertEqual([s.notation for s in self.phonotactics.syllable_structures], ["CV"])

    def test_optional_positions_and_clusters(self):
        self.phonotactics.add_syllable_structure("(C)(C)V(C)")
        for form in ("a", "ta", "sta", "stat"):
            with self.subTest(form=form):
                self.assertTrue(self.passes(form))
        # Three consonants is one too many for the Onset, and two is one too many for the Coda.
        for form in ("psta", "stast", "st"):
            with self.subTest(form=form):
                self.assertFalse(self.passes(form))
        syllables = self.phonotactics.syllabify("stat")
        assert syllables is not None
        syllable = syllables[0]
        self.assertEqual((syllable.onset, syllable.nucleus, syllable.coda), (("s", "t"), ("a",), ("t",)))

    def test_positions_can_name_any_class(self):
        self.phonotactics.add_syllable_structure("(S)V(N)")
        self.assertTrue(self.passes("pan"))
        self.assertTrue(self.passes("am"))
        # /s/ isn't a stop, and /t/ isn't a nasal.
        self.assertFalse(self.passes("san"))
        self.assertFalse(self.passes("pat"))

    def test_syllabify_by_maximal_onset(self):
        self.phonotactics.add_syllable_structure("(C)(C)V(C)")
        self.assertEqual(self.split("asta"), "a.sta")
        self.assertEqual(self.split("tasta"), "ta.sta")
        # /nm/ is allowed as an Onset here, so it all goes to the second syllable.
        self.assertEqual(self.split("tanmi"), "ta.nmi")
        self.assertEqual(self.split("aia"), "a.i.a")
        # With only one Onset consonant allowed, the /s/ has to go in the Coda instead.
        only_one = self.phonotactics.syllable_structures[0]
        only_one.notation = "CV(C)"
        self.assertEqual(self.split("tasta"), "tas.ta")
        self.assertEqual(self.split("tanmi"), "tan.mi")

    def test_several_structures(self):
        self.phonotactics.add_syllable_structure("CV")
        self.phonotactics.add_syllable_structure("V(N)")
        self.assertEqual(self.split("anpa"), "an.pa")
        self.assertEqual(self.split("pama"), "pa.ma")
        self.assertFalse(self.passes("pat"))

    def test_form_that_cant_be_split(self):
        self.phonotactics.add_syllable_structure("CV")
        violations = self.phonotactics.check("pta")
        self.assertEqual(len(violations), 1)
        self.assertIsInstance(violations[0], CantSyllabify)
        self.assertIn("pta", violations[0].message)
        self.assertIsNone(self.phonotactics.syllabify("pta"))
        # A Phoneme that isn't in the inventory doesn't fit any Class either.
        self.assertIsInstance(self.phonotactics.check("ba")[0], CantSyllabify)

    def test_checking_forms_and_empty_forms(self):
        # Without any Syllable Structures, nothing can be split.
        self.assertIsInstance(self.phonotactics.check("pa")[0], CantSyllabify)
        self.phonotactics.add_syllable_structure("CV")
        self.assertTrue(self.passes("papa"))
        self.assertEqual(self.phonotactics.check(Form(["p", "a"])), [])
        # An unfinished Entry has an empty Form, and that passes.
        self.assertEqual(self.phonotactics.check(""), [])
        self.assertEqual(self.phonotactics.syllabify(Form()), [])

    def test_generate_forms_is_seeded_and_checks_constraints(self):
        self.phonotactics.add_syllable_structure("(C)V")
        first = self.project.generate_forms(self.language, 20, (1, 2), seed=42)
        second = self.project.generate_forms(self.language, 20, (1, 2), seed=42)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 20)
        self.assertTrue(all(not self.phonotactics.check(form) for form in first))

    def consonant_shares(self, seed: int) -> dict[str, float]:
        # Generate 600 four-syllable CV Forms, so we get 2400 consonant picks.
        # There are 21^4 possible Forms, so keeping them distinct barely skews the counts.
        self.phonotactics.add_syllable_structure("CV")
        forms = self.project.generate_forms(self.language, 600, (4, 4), seed=seed)
        consonants = ["p", "t", "k", "s", "m", "n", "l"]
        counts = dict.fromkeys(consonants, 0)
        for form in forms:
            for symbol in form.phonemes:
                if symbol in counts:
                    counts[symbol] += 1
        total = sum(counts.values())
        self.assertEqual(total, 2400)
        return {symbol: count / total for symbol, count in counts.items()}

    def test_frequency_skews_generated_forms(self):
        # NOTE: p should get 10/16 of the picks and the rest 1/16 each, so these bounds are loose.
        self.language.inventory.set_frequency("p", 10)
        shares = self.consonant_shares(seed=163)
        self.assertGreater(shares["p"], 0.5)
        for symbol in ["t", "k", "s", "m", "n", "l"]:
            self.assertLess(shares[symbol], 0.12, symbol)

    def test_phonemes_without_frequency_are_weighted_equally(self):
        # Each consonant should get about 1/7 of the picks, which is around 0.143.
        shares = self.consonant_shares(seed=163)
        for symbol, share in shares.items():
            self.assertGreater(share, 0.10, symbol)
            self.assertLess(share, 0.19, symbol)

    def test_blank_frequency_counts_as_one(self):
        # A Phoneme with a Frequency of 1 and one with none should come out about the same.
        self.language.inventory.set_frequency("p", 1)
        self.language.inventory.set_frequency("t", 3)
        shares = self.consonant_shares(seed=163)
        # NOTE: t should get 3/9 and every other consonant 1/9, which is around 0.111.
        self.assertGreater(shares["t"], 0.25)
        for symbol in ["p", "k", "s", "m", "n", "l"]:
            self.assertGreater(shares[symbol], 0.07, symbol)
            self.assertLess(shares[symbol], 0.16, symbol)

    def test_generation_reports_impossible_rules(self):
        self.phonotactics.add_syllable_structure("V")
        self.phonotactics.add_constraint([ConstraintAtom("V", True)])
        with self.assertRaisesRegex(ValueError, "Couldn't generate"):
            self.project.generate_forms(self.language, 1, (1, 1), seed=1, attempt_limit=3)

    def test_generation_backtracks_around_banned_phoneme(self):
        self.phonotactics.add_syllable_structure("CV")
        self.phonotactics.add_constraint([ConstraintAtom("p", False)], SyllablePart.ONSET)
        forms = self.project.generate_forms(self.language, 1, (1, 1), seed=1, attempt_limit=1)
        self.assertNotEqual(forms[0], Form(["p", "a"]))
        self.assertFalse(self.phonotactics.check(forms[0]))

    def test_edit_and_remove_structures(self):
        structure = self.phonotactics.add_syllable_structure("CV")
        structure.notation = "CVC"
        self.assertEqual(structure.notation, "CVC")
        with self.assertRaises(ValueError):
            structure.notation = "CC"
        self.assertEqual(structure.notation, "CVC")
        self.assertFalse(self.passes("pa"))
        self.phonotactics.remove_syllable_structure(structure)
        self.assertEqual(self.phonotactics.syllable_structures, [])
        with self.assertRaises(ValueError):
            self.phonotactics.remove_syllable_structure(structure)

    def test_relabelled_class_leaves_a_problem(self):
        nasal = self.language.get_class("Nasal")
        structure = self.phonotactics.add_syllable_structure("CV(N)")
        self.phonotactics.add_syllable_structure("CV")
        self.assertIsNone(structure.problem)
        nasal.label = "M"
        # The structure stays as it was written, but it can't be used until something has the label again.
        self.assertEqual(structure.notation, "CV(N)")
        problem = structure.problem
        assert problem is not None
        self.assertIn("N", problem)
        self.assertFalse(self.passes("pan"))
        self.assertTrue(self.passes("pa"))
        nasal.label = "N"
        self.assertTrue(self.passes("pan"))

    def test_round_trip(self):
        liquids = self.language.add_class("Liquid", "R")
        liquids.add("l")
        first = self.phonotactics.add_syllable_structure("(C)(C)V(C)")
        second = self.phonotactics.add_syllable_structure("CV")
        self.phonotactics.remove_syllable_structure(second)
        third = self.phonotactics.add_syllable_structure("(S)V(R)")
        self.language.get_class("Sibilant").label = "Z"
        self.language.get_class("Fricative").label = ""
        loaded = self.round_trip()
        self.assertFalse(loaded.phonotactics.constraints)
        self.assertEqual([(s.id, s.notation) for s in loaded.phonotactics.syllable_structures], [(first.id, first.notation), (third.id, third.notation)])
        self.assertEqual(loaded.class_with_label("R").symbols, ["l"])
        self.assertEqual(loaded.class_with_label("Z").name, "Sibilant")
        self.assertEqual(loaded.get_class("Fricative").label, "")
        self.assertEqual(loaded.class_with_label("C").name, "Consonant")
        syllables = loaded.phonotactics.syllabify("pal")
        assert syllables is not None
        self.assertEqual(write_syllables(syllables), "pal")
        # New IDs after loading don't clash with the loaded structures.
        self.assertGreater(loaded.phonotactics.add_syllable_structure("V").id, third.id)

    def test_round_trip_through_patches(self):
        structure = self.phonotactics.add_syllable_structure("CV")
        gone = self.phonotactics.add_syllable_structure("V")
        # Pad the file out, so the patch stays under the size where saving compacts by itself.
        for _ in range(60):
            self.project.tags.add(os.urandom(16).hex())
        self.project.save(self.file)
        with open(self.file, "rb") as f_in:
            base = f_in.read()
        # Now edit one structure, remove another, add one, and relabel a Class, then save again as a patch.
        structure.notation = "(C)V(N)"
        self.phonotactics.remove_syllable_structure(gone)
        added = self.phonotactics.add_syllable_structure("(C)(C)V")
        self.language.get_class("Nasal").label = "Nm"
        self.project.save()
        with open(self.file, "rb") as f_in:
            self.assertTrue(f_in.read().startswith(base))
        loaded = Project.load(self.file).languages[0]
        self.assertEqual([(s.id, s.notation) for s in loaded.phonotactics.syllable_structures], [(structure.id, "(C)V(N)"), (added.id, "(C)(C)V")])
        self.assertEqual(loaded.class_with_label("Nm").name, "Nasal")
        self.assertIsNotNone(loaded.phonotactics.syllable_structures[0].problem)
        self.assertEqual(self.split("sta"), "sta")

    def test_constraints_ban_phonemes_classes_and_positions(self):
        self.phonotactics.add_syllable_structure("CVC")
        stop = self.language.get_class("Stop")
        assert stop is not None
        self.language.inventory.add("ŋ")
        constraint = self.phonotactics.add_constraint(
            [ConstraintAtom("ŋ", False)], SyllablePart.ONSET)
        self.assertTrue(self.passes("pat"))
        self.assertFalse(self.passes("ŋat"))
        self.phonotactics.remove_constraint(constraint)
        self.phonotactics.add_constraint([ConstraintAtom("Stop", True)], SyllablePart.CODA, SyllablePosition.LAST)
        self.assertFalse(self.passes("pat"))
        self.assertTrue(self.passes("pam"))

    def test_constraints_can_ban_sequences_across_syllable_boundaries(self):
        self.phonotactics.add_syllable_structure("(C)V(C)")
        stop = self.language.get_class("Stop")
        assert stop is not None
        stop.label = "Sx"
        self.phonotactics.add_constraint(
            [ConstraintAtom("Sx", True), ConstraintAtom("Sx", True)], across_boundaries=True)
        self.assertFalse(self.passes("patka"))
        self.assertTrue(self.passes("pasta"))

    def test_allow_constraints_can_shape_first_and_non_first_syllables(self):
        self.phonotactics.add_syllable_structure("V")
        self.phonotactics.add_syllable_structure("CV")
        self.phonotactics.add_constraint([ConstraintAtom("V", True)], position=SyllablePosition.FIRST,
                                          mode=ConstraintMode.ALLOW)
        self.phonotactics.add_constraint([ConstraintAtom("C", True), ConstraintAtom("V", True)],
                                          position=SyllablePosition.NON_FIRST, mode=ConstraintMode.ALLOW)
        self.assertTrue(self.passes("apapa"))
        self.assertFalse(self.passes("papa"))
        self.assertFalse(self.passes("apaia"))

    def test_constraints_round_trip(self):
        self.phonotactics.add_syllable_structure("V")
        self.phonotactics.add_constraint([ConstraintAtom("V", True)], position=SyllablePosition.FIRST,
                                          mode=ConstraintMode.ALLOW)
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0].phonotactics
        self.assertEqual(len(loaded.constraints), 1)
        self.assertEqual(loaded.constraints[0].mode, ConstraintMode.ALLOW)
        self.assertEqual(loaded.constraints[0].position, SyllablePosition.FIRST)

    def test_switched_off_constraint_lets_a_form_pass(self):
        self.phonotactics.add_syllable_structure("CVC")
        constraint = self.phonotactics.add_constraint([ConstraintAtom("S", True)], SyllablePart.CODA)
        # New constraints start on.
        self.assertTrue(constraint.enabled)
        self.assertFalse(self.passes("pat"))
        # Switching it off keeps it in the list, but the check ignores it.
        constraint.enabled = False
        self.assertEqual(self.phonotactics.constraints, [constraint])
        self.assertTrue(self.passes("pat"))
        constraint.enabled = True
        self.assertFalse(self.passes("pat"))

    def test_generator_ignores_switched_off_constraints(self):
        self.phonotactics.add_syllable_structure("CV")
        self.language.inventory.set_symbols(["p", "a"])
        constraint = self.phonotactics.add_constraint([ConstraintAtom("p", False)], SyllablePart.ONSET)
        with self.assertRaisesRegex(ValueError, "Couldn't generate"):
            self.project.generate_forms(self.language, 1, (1, 1), seed=1, attempt_limit=3)
        # With the ban off, it makes the Form the ban would have stopped.
        constraint.enabled = False
        self.assertEqual(self.project.generate_forms(self.language, 1, (1, 1), seed=1), [Form(["p", "a"])])

    def test_switch_round_trips(self):
        self.phonotactics.add_syllable_structure("CVC")
        on = self.phonotactics.add_constraint([ConstraintAtom("p", False)], SyllablePart.ONSET)
        off = self.phonotactics.add_constraint([ConstraintAtom("S", True)], SyllablePart.CODA)
        off.enabled = False
        self.assertTrue(self.project.is_dirty)
        loaded = self.round_trip().phonotactics
        self.assertEqual([(c.id, c.enabled) for c in loaded.constraints], [(on.id, True), (off.id, False)])
        self.assertTrue(Project.load(self.file).languages[0].phonotactics.check("tat") == [])

    def test_switch_round_trips_through_patches(self):
        self.phonotactics.add_syllable_structure("CVC")
        first = self.phonotactics.add_constraint([ConstraintAtom("p", False)], SyllablePart.ONSET)
        second = self.phonotactics.add_constraint([ConstraintAtom("S", True)], SyllablePart.CODA)
        second.enabled = False
        # Pad the file out, so the patch stays under the size where saving compacts by itself.
        for _ in range(60):
            self.project.tags.add(os.urandom(16).hex())
        self.project.save(self.file)
        with open(self.file, "rb") as f_in:
            base = f_in.read()
        # Now flip both switches, which marks the Project dirty, then save again as a patch.
        first.enabled = False
        second.enabled = True
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        self.assertFalse(self.project.is_dirty)
        with open(self.file, "rb") as f_in:
            self.assertTrue(f_in.read().startswith(base))
        loaded = Project.load(self.file).languages[0].phonotactics
        self.assertEqual([(c.id, c.enabled) for c in loaded.constraints], [(first.id, False), (second.id, True)])

    def test_older_files_load_with_constraints_on(self):
        self.phonotactics.add_syllable_structure("CVC")
        constraint = self.phonotactics.add_constraint([ConstraintAtom("S", True)], SyllablePart.CODA)
        constraint.enabled = False
        self.project.save(self.file)
        # Write the record again the way versions before the switch did, with no disabled field.
        contents = FileContents.read(self.file)
        record = contents.records(ChunkType.PHONOTACTIC_CONSTRAINTS)[0]
        contents.add_record(ChunkType.PHONOTACTIC_CONSTRAINTS, pb.PhonotacticConstraint(
            id=record.id, language_id=record.language_id, atoms=record.atoms, atom_classes=record.atom_classes,
            part=record.part, position=record.position, across_boundaries=record.across_boundaries, mode=record.mode))
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0].phonotactics
        self.assertTrue(loaded.constraints[0].enabled)
        self.assertFalse(loaded.check("pat") == [])

    def add_nasal_place_match(self):
        # A Coda nasal has to share its place with the next Onset.
        self.phonotactics.add_syllable_structure("(C)V(C)")
        return self.phonotactics.add_match_constraint(ConstraintAtom("N", True), SyllablePart.CODA, target_part=SyllablePart.ONSET)

    def test_coda_nasal_must_match_the_next_onset_place(self):
        constraint = self.add_nasal_place_match()
        self.assertEqual(str(constraint), "Coda Nasal matches place of next Onset")
        violations = self.phonotactics.check("anpa")
        self.assertEqual(len(violations), 1)
        self.assertIsInstance(violations[0], ConstraintViolation)
        self.assertIs(violations[0].constraint, constraint)
        self.assertEqual(violations[0].syllable, 0)
        self.assertIn("Coda Nasal matches place of next Onset, in syllable 1, /an/", violations[0].message)
        self.assertTrue(self.passes("ampa"))
        self.assertTrue(self.passes("anta"))
        # Forms with no pair pass, like a nasal at the end or one that starts the next syllable.
        self.assertTrue(self.passes("pan"))
        self.assertTrue(self.passes("pana"))
        # Later syllables count too, and say where.
        self.assertIn("in syllable 2, /man/", self.phonotactics.check("pamanka")[0].message)

    def test_near_places_dont_match(self):
        # Places are compared as IPA names them, so dental /θ/ doesn't match alveolar /n/.
        self.language.inventory.add("θ")
        self.add_nasal_place_match()
        self.assertFalse(self.passes("anθa"))
        self.assertTrue(self.passes("anta"))

    def test_match_with_a_target_in_the_same_syllable(self):
        self.phonotactics.add_syllable_structure("CVC")
        constraint = self.phonotactics.add_match_constraint(
            ConstraintAtom("N", True), SyllablePart.ONSET, ConstraintAtom("S", True), SyllablePart.CODA,
            across_boundaries=False)
        self.assertEqual(str(constraint), "Onset Nasal matches place of Stop in Coda of the same syllable")
        self.assertTrue(self.passes("nat"))
        self.assertTrue(self.passes("map"))
        self.assertFalse(self.passes("nap"))
        # /l/ isn't a Stop, so there's no pair to check.
        self.assertTrue(self.passes("mal"))

    def test_match_constraints_check_their_phonemes(self):
        with self.assertRaisesRegex(ValueError, "isn't a Phoneme Class"):
            self.phonotactics.add_match_constraint(ConstraintAtom("Q", True), SyllablePart.CODA)
        with self.assertRaisesRegex(ValueError, "isn't a Phoneme in"):
            self.phonotactics.add_match_constraint(ConstraintAtom("N", True), SyllablePart.CODA, ConstraintAtom("b", False))
        self.assertEqual(self.phonotactics.constraints, [])

    def test_generator_respects_place_matching(self):
        self.language.inventory.set_symbols(["p", "m", "n", "a"])
        self.phonotactics.add_syllable_structure("CVC")
        without = self.project.generate_forms(self.language, 20, (2, 2), seed=7)
        constraint = self.phonotactics.add_match_constraint(ConstraintAtom("N", True), SyllablePart.CODA, target_part=SyllablePart.ONSET)
        # Switched off, the rule changes nothing, so a seed gives the same Forms as without it.
        constraint.enabled = False
        self.assertEqual(self.project.generate_forms(self.language, 20, (2, 2), seed=7), without)
        constraint.enabled = True
        self.assertTrue(any(self.phonotactics.check(form) for form in without))
        # Switched on, every Form it makes passes.
        forms = self.project.generate_forms(self.language, 20, (1, 3), seed=7)
        self.assertEqual(len(forms), 20)
        self.assertTrue(all(not self.phonotactics.check(form) for form in forms))
        self.assertFalse(any("np" in str(form) for form in forms))

    def test_place_matching_round_trips(self):
        self.phonotactics.add_syllable_structure("(C)V(C)")
        ban = self.phonotactics.add_constraint([ConstraintAtom("p", False)], SyllablePart.CODA)
        match = self.phonotactics.add_match_constraint(
            ConstraintAtom("n", False), SyllablePart.CODA, ConstraintAtom("S", True), SyllablePart.ONSET,
            position=SyllablePosition.FIRST)
        loaded = self.round_trip().phonotactics
        self.assertEqual([c.id for c in loaded.constraints], [ban.id, match.id])
        self.assertIsNone(loaded.constraints[0].target)
        self.assertEqual(loaded.constraints[0].mode, ConstraintMode.BAN)
        restored = loaded.constraints[1]
        self.assertEqual(restored.mode, ConstraintMode.MATCH)
        self.assertEqual((restored.atoms[0].value, restored.atoms[0].is_class, restored.part), ("n", False, SyllablePart.CODA))
        self.assertEqual((restored.target.value, restored.target.is_class, restored.target_part), ("S", True, SyllablePart.ONSET))  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual((restored.feature, restored.position, restored.across_boundaries), (IPAFeature.PLACE, SyllablePosition.FIRST, True))
        self.assertEqual(str(restored), str(match))
        self.assertFalse(loaded.check("anpa") == [])
        self.assertEqual(loaded.check("ampa"), [])

    def test_place_matching_round_trips_through_patches(self):
        self.phonotactics.add_syllable_structure("(C)V(C)")
        # Pad the file out, so the patch stays under the size where saving compacts by itself.
        for _ in range(60):
            self.project.tags.add(os.urandom(16).hex())
        self.project.save(self.file)
        with open(self.file, "rb") as f_in:
            base = f_in.read()
        # First, add the rule and save it as a patch.
        constraint = self.phonotactics.add_match_constraint(ConstraintAtom("N", True), SyllablePart.CODA, target_part=SyllablePart.ONSET)
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        with open(self.file, "rb") as f_in:
            patched = f_in.read()
        self.assertTrue(patched.startswith(base))
        loaded = Project.load(self.file).languages[0].phonotactics
        self.assertEqual(str(loaded.constraints[0]), "Coda Nasal matches place of next Onset")
        # Then change the second spot and switch it off, which needs another patch.
        constraint.target = ConstraintAtom("S", True)
        constraint.across_boundaries = False
        constraint.target_part = None
        constraint.enabled = False
        self.assertTrue(self.project.is_dirty)
        self.project.save()
        self.assertFalse(self.project.is_dirty)
        with open(self.file, "rb") as f_in:
            self.assertTrue(f_in.read().startswith(patched))
        loaded = Project.load(self.file).languages[0].phonotactics
        self.assertEqual(str(loaded.constraints[0]), "Coda Nasal matches place of Stop in the rest of the syllable")
        self.assertFalse(loaded.constraints[0].enabled)
        self.assertEqual(loaded.check("anpa"), [])

    def test_lexicon_lists_entries_that_break_place_matching(self):
        self.add_nasal_place_match()
        self.language.lexicon.add(Form.parse("anpa"), ["dog"])
        self.language.lexicon.add(Form.parse("ampa"), ["cat"])
        broken = self.breaking()
        self.assertEqual(list(broken), ["anpa"])
        self.assertIn("syllable 1, /an/", broken["anpa"][0].message)

    def breaking(self) -> dict[str, list]:
        # Map each listed Entry's Form to its violations, so the tests read easily.
        return {str(entry.form): violations for entry, violations in self.project.entries_breaking_phonotactics(self.language)}

    def test_lexicon_entries_that_break_a_constraint(self):
        self.phonotactics.add_syllable_structure("(C)V(C)")
        self.phonotactics.add_constraint([ConstraintAtom("S", True), ConstraintAtom("S", True)])
        lexicon = self.language.lexicon
        lexicon.add(Form.parse("patka"), ["dog"])
        lexicon.add(Form.parse("pasta"), ["cat"])
        broken = self.breaking()
        self.assertEqual(list(broken), ["patka"])
        violation = broken["patka"][0]
        self.assertIsInstance(violation, ConstraintViolation)
        self.assertIs(violation.constraint, self.phonotactics.constraints[0])
        # The stops sit across pat.ka, so it happened in the first syllable.
        self.assertEqual(violation.syllable, 0)
        self.assertIn("syllable 1, /pat/", violation.message)

    def test_lexicon_entries_that_cant_be_split(self):
        self.phonotactics.add_syllable_structure("CV")
        self.language.lexicon.add(Form.parse("pta"), ["bird"])
        self.language.lexicon.add(Form.parse("pa"), ["fish"])
        broken = self.breaking()
        self.assertEqual(list(broken), ["pta"])
        self.assertIsInstance(broken["pta"][0], CantSyllabify)
        self.assertIn("can't be split", broken["pta"][0].message)

    def test_passing_and_empty_forms_are_left_out(self):
        self.phonotactics.add_syllable_structure("CV")
        self.language.lexicon.add(Form.parse("papa"), ["father"])
        self.language.lexicon.add(Form(), ["mother"])
        self.assertEqual(self.breaking(), {})
        # Even with no Syllable Structures, where every Form breaks the rules, the empty one isn't listed.
        self.phonotactics.remove_syllable_structure(self.phonotactics.syllable_structures[0])
        self.assertEqual(list(self.breaking()), ["papa"])

    def test_list_follows_constraint_changes(self):
        self.phonotactics.add_syllable_structure("CVC")
        constraint = self.phonotactics.add_constraint([ConstraintAtom("S", True)], SyllablePart.CODA)
        self.language.lexicon.add(Form.parse("pat"), ["one"])
        self.language.lexicon.add(Form.parse("tapmat"), ["two"])
        self.assertEqual(list(self.breaking()), ["pat", "tapmat"])
        self.assertEqual(self.breaking()["tapmat"][0].syllable, 0)
        # Only the last syllable's Coda now, so tap.mat breaks it in its second syllable.
        constraint.position = SyllablePosition.LAST
        constraint.atoms = (ConstraintAtom("p", False),)
        self.assertEqual(self.breaking(), {})
        constraint.atoms = (ConstraintAtom("t", False),)
        self.assertEqual(list(self.breaking()), ["pat", "tapmat"])
        self.assertEqual(self.breaking()["tapmat"][0].syllable, 1)
        # Switching it off clears the list, and switching it on brings it back.
        constraint.enabled = False
        self.assertEqual(self.breaking(), {})
        constraint.enabled = True
        self.assertEqual(list(self.breaking()), ["pat", "tapmat"])
        # Then removing it clears the list.
        self.phonotactics.remove_constraint(constraint)
        self.assertEqual(self.breaking(), {})

    def test_list_follows_entry_changes(self):
        self.phonotactics.add_syllable_structure("CV")
        entry = self.language.lexicon.add(Form.parse("pa"), ["fish"])
        self.assertEqual(self.breaking(), {})
        self.language.lexicon.edit(entry, form=Form.parse("pat"))
        self.assertEqual(list(self.breaking()), ["pat"])
        self.language.lexicon.remove(entry)
        self.assertEqual(self.breaking(), {})

class TestStress(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Test")
        self.language.inventory.set_symbols(["p", "t", "k", "a", "i", "u"])
        self.language.suprasegmentals.stress = True
        self.phonotactics = self.language.phonotactics
        self.phonotactics.add_syllable_structure("CV")

    def tearDown(self):
        self.temp_dir.cleanup()

    def stressed(self, rule: StressRule, form: str) -> int | None:
        # Get the index of the stressed syllable in a Form under a rule.
        self.phonotactics.stress_rule = rule
        syllables = self.phonotactics.apply_suprasegmentals(self.phonotactics.syllabify(form))
        marked = [i for i, syllable in enumerate(syllables) if syllable.stressed]
        self.assertLessEqual(len(marked), 1)
        return marked[0] if marked else None

    def generate(self, rule: StressRule, syllables: tuple[int, int] = (1, 5), seed: int = 7, count: int = 40):
        self.phonotactics.stress_rule = rule
        return self.project.generate_syllables(self.language, count, syllables, seed=seed)

    def test_stress_placement_for_each_rule(self):
        cases = {
            StressRule.INITIAL: 0,
            StressRule.FINAL: 3,
            StressRule.PENULTIMATE: 2,
            StressRule.ANTEPENULTIMATE: 1,
        }
        for rule, index in cases.items():
            with self.subTest(rule=rule):
                self.assertEqual(self.stressed(rule, "patikupa"), index)

    def test_generated_forms_follow_each_rule(self):
        for rule in (StressRule.INITIAL, StressRule.FINAL, StressRule.PENULTIMATE, StressRule.ANTEPENULTIMATE):
            with self.subTest(rule=rule):
                for syllables in self.generate(rule):
                    count = len(syllables)
                    expected = max(0, min({StressRule.INITIAL: 0, StressRule.FINAL: count - 1,
                                           StressRule.PENULTIMATE: count - 2, StressRule.ANTEPENULTIMATE: count - 3}[rule], count - 1))
                    self.assertEqual([i for i, s in enumerate(syllables) if s.stressed], [expected])

    def test_short_forms_get_the_nearest_syllable(self):
        self.assertEqual(self.stressed(StressRule.ANTEPENULTIMATE, "pati"), 0)
        self.assertEqual(self.stressed(StressRule.PENULTIMATE, "pati"), 0)
        self.assertEqual(self.stressed(StressRule.FINAL, "pati"), 1)

    def test_one_syllable_forms_are_stressed_under_every_rule(self):
        for rule in StressRule:
            with self.subTest(rule=rule):
                # CV with three consonants and three vowels only makes nine one-syllable Forms.
                for syllables in self.generate(rule, (1, 1), count=9):
                    self.assertEqual(len(syllables), 1)
                    self.assertTrue(syllables[0].stressed)
                    self.assertTrue(write_syllables(syllables).startswith(STRESS_MARK))

    def test_free_stress_puts_one_stressed_syllable_anywhere(self):
        batch = self.generate(StressRule.FREE, (3, 3))
        places = set()
        for syllables in batch:
            marked = [i for i, s in enumerate(syllables) if s.stressed]
            self.assertEqual(len(marked), 1)
            places.add(marked[0])
        # Over a big batch, every syllable should get stressed sometimes.
        self.assertEqual(places, {0, 1, 2})

    def test_free_stress_is_repeatable_with_a_seed(self):
        first = [write_syllables(s) for s in self.generate(StressRule.FREE, seed=3)]
        second = [write_syllables(s) for s in self.generate(StressRule.FREE, seed=3)]
        self.assertEqual(first, second)

    def test_stress_marks_are_written(self):
        self.phonotactics.stress_rule = StressRule.PENULTIMATE
        syllables = self.phonotactics.apply_suprasegmentals(self.phonotactics.syllabify("patiku"))
        self.assertEqual(write_syllables(syllables), "paˈti.ku")
        self.phonotactics.stress_rule = StressRule.INITIAL
        syllables = self.phonotactics.apply_suprasegmentals(self.phonotactics.syllabify("patiku"))
        self.assertEqual(write_syllables(syllables), "ˈpa.ti.ku")
        # Syllables straight from syllabify don't carry Stress yet.
        self.assertEqual(write_syllables(self.phonotactics.syllabify("patiku")), "pa.ti.ku")

    def test_no_marks_without_stress(self):
        self.language.suprasegmentals.stress = False
        for rule in StressRule:
            with self.subTest(rule=rule):
                for syllables in self.generate(rule):
                    self.assertFalse(any(s.stressed for s in syllables))
                    self.assertNotIn(STRESS_MARK, write_syllables(syllables))

    def test_stress_doesnt_change_the_forms(self):
        # The same seed gives the same Forms with or without Stress, and they still pass the check.
        self.language.suprasegmentals.stress = False
        plain = self.project.generate_forms(self.language, 20, (1, 3), seed=5)
        self.language.suprasegmentals.stress = True
        self.phonotactics.stress_rule = StressRule.FINAL
        stressed = self.project.generate_forms(self.language, 20, (1, 3), seed=5)
        self.assertEqual(plain, stressed)
        self.assertTrue(all(not self.phonotactics.check(form) for form in stressed))

    def test_stress_rule_round_trips(self):
        for rule in StressRule:
            with self.subTest(rule=rule):
                self.phonotactics.stress_rule = rule
                self.project.save(self.file)
                loaded = Project.load(self.file).languages[0]
                self.assertEqual(loaded.phonotactics.stress_rule, rule)
                self.assertTrue(loaded.phonotactics.uses_stress)
        # A change to the rule alone is a change to save.
        self.phonotactics.stress_rule = StressRule.INITIAL
        self.assertTrue(self.project.is_dirty)

    def test_suprasegmentals_stay_linked_to_the_phonotactics(self):
        # Loading swaps in new Suprasegmentals, so the Phonotactics have to see them.
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0]
        self.assertIs(loaded.phonotactics.suprasegmentals, loaded.suprasegmentals)
        loaded.suprasegmentals.stress = False
        self.assertFalse(loaded.phonotactics.uses_stress)

    def test_new_languages_default_to_initial_stress(self):
        other = self.project.add_language("Other")
        self.assertEqual(other.phonotactics.stress_rule, StressRule.INITIAL)
        self.assertFalse(other.phonotactics.uses_stress)

class TestToneAndLength(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Test")
        self.language.inventory.set_symbols(["p", "t", "k", "a", "i", "u"])
        self.phonotactics = self.language.phonotactics
        self.structure = self.phonotactics.add_syllable_structure("(C)V(C)")

    def tearDown(self):
        self.temp_dir.cleanup()

    def generate(self, seed: int = 7, count: int = 40):
        return self.project.generate_syllables(self.language, count, (1, 3), seed=seed)

    def test_every_generated_syllable_gets_a_tone(self):
        tones = ["high", "mid", "low"]
        self.language.suprasegmentals.tones = tones
        used = set()
        for syllables in self.generate():
            for syllable in syllables:
                self.assertIn(syllable.tone, tones)
                used.add(syllable.tone)
        # Over a big batch, every tone should show up.
        self.assertEqual(used, set(tones))

    def test_tones_repeat_with_a_seed(self):
        self.language.suprasegmentals.tones = ["˥", "˩", "˧˥"]
        first = [write_syllables(s) for s in self.generate(seed=3)]
        second = [write_syllables(s) for s in self.generate(seed=3)]
        self.assertEqual(first, second)

    def test_tone_marks_are_written(self):
        syllables = self.phonotactics.syllabify("patik")
        # IPA tone letters go after the syllable as they are.
        marked = [replace(s, tone=tone) for s, tone in zip(syllables, ["˥", "˧˥"])]
        self.assertEqual(write_syllables(marked), "pa˥.tik˧˥")
        # Tone numbers are raised, and other names are a raised tag.
        self.assertEqual(tone_mark("55"), "⁵⁵")
        self.assertEqual(tone_mark("high"), "⁽ʰⁱᵍʰ⁾")
        # A tone diacritic goes on the vowel, not after the Coda.
        acute = chr(0x301)
        self.assertEqual(str(replace(syllables[1], tone=acute)), "ti" + acute + "k")
        # Stress still comes first.
        self.assertEqual(str(replace(syllables[0], tone="˥", stressed=True)), "ˈpa˥")

    def test_length_only_in_allowed_positions(self):
        self.language.suprasegmentals.length = True
        # Only the Nucleus V allows Length.
        self.structure.long_positions = {1}
        long_seen = 0
        for syllables in self.generate(count=60):
            for syllable in syllables:
                for i in syllable.long:
                    long_seen += 1
                    self.assertEqual(syllable.parts[i], SyllablePart.NUCLEUS)
            form = Form(symbol for syllable in syllables for symbol in syllable.symbols)
            self.assertEqual(self.phonotactics.check(form), [])
        self.assertGreater(long_seen, 0)
        # The Forms carry the ː, so the Lexicon gets long Phonemes too.
        forms = self.project.generate_forms(self.language, 60, (1, 3), seed=7)
        self.assertTrue(any(LENGTH_MARK in str(form) for form in forms))

    def test_no_length_without_allowed_positions(self):
        self.language.suprasegmentals.length = True
        for syllables in self.generate():
            self.assertFalse(any(syllable.long for syllable in syllables))
            self.assertNotIn(LENGTH_MARK, write_syllables(syllables))

    def test_check_flags_a_disallowed_long_phoneme(self):
        self.language.suprasegmentals.length = True
        self.structure.long_positions = {1}
        self.assertEqual(self.phonotactics.check("taːpi"), [])
        self.assertEqual(write_syllables(self.phonotactics.syllabify("taːpi")), "taː.pi")
        # The tː starts the second syllable, by maximal Onset, and the Onset doesn't allow Length.
        violations = self.phonotactics.check("patːi")
        self.assertEqual(len(violations), 1)
        self.assertIsInstance(violations[0], LengthNotAllowed)
        self.assertEqual(violations[0].syllable, 1)
        self.assertIn("/tː/", violations[0].message)
        self.assertIn("doesn't allow Length", violations[0].message)

    def test_check_flags_any_length_when_the_language_doesnt_use_it(self):
        self.structure.long_positions = {1}
        violations = self.phonotactics.check("taːpi")
        self.assertEqual(len(violations), 1)
        self.assertIsInstance(violations[0], LengthNotAllowed)
        self.assertIn("doesn't use Length", violations[0].message)

    def test_check_prefers_a_structure_that_allows_length(self):
        self.language.suprasegmentals.length = True
        long = self.phonotactics.add_syllable_structure("CV")
        long.long_positions = {1}
        self.assertEqual(self.phonotactics.check("taː"), [])

    def test_no_marks_without_tone_or_length(self):
        for syllables in self.generate():
            for syllable in syllables:
                self.assertIsNone(syllable.tone)
                self.assertEqual(syllable.long, ())
            self.assertNotIn(LENGTH_MARK, write_syllables(syllables))
            self.assertNotIn("⁽", write_syllables(syllables))

    def test_tone_and_length_settings_dont_change_plain_forms(self):
        # Allowed positions do nothing while the Language doesn't use Length, so the Forms stay the same.
        plain = self.project.generate_forms(self.language, 20, (1, 3), seed=5)
        self.structure.long_positions = {0, 1, 2}
        self.assertEqual(self.project.generate_forms(self.language, 20, (1, 3), seed=5), plain)

    def test_editing_notation_keeps_length_on_matching_positions(self):
        self.structure.long_positions = {1, 2}
        self.structure.notation = "(C)V"
        self.assertEqual(self.structure.long_positions, {1})
        with self.assertRaises(ValueError):
            self.structure.long_positions = {5}

    def test_length_round_trips(self):
        self.language.suprasegmentals.length = True
        self.structure.long_positions = {1, 2}
        plain = self.phonotactics.add_syllable_structure("CV")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file).languages[0]
        self.assertEqual([s.long_positions for s in loaded.phonotactics.syllable_structures], [{1, 2}, frozenset()])
        self.assertTrue(loaded.phonotactics.uses_length)
        # A change to Length alone is a change to save.
        plain.long_positions = {1}
        self.assertTrue(self.project.is_dirty)

    def test_length_round_trips_through_patches(self):
        self.language.suprasegmentals.length = True
        other = self.phonotactics.add_syllable_structure("CV")
        # Pad the file out, so the patch stays under the size where saving compacts by itself.
        for _ in range(60):
            self.project.tags.add(os.urandom(16).hex())
        self.project.save(self.file)
        with open(self.file, "rb") as f_in:
            base = f_in.read()
        # Now allow Length on one structure and take it off another, then save again as a patch.
        self.structure.long_positions = {1}
        other.long_positions = {0, 1}
        self.project.save()
        other.long_positions = set()
        self.project.save()
        with open(self.file, "rb") as f_in:
            self.assertTrue(f_in.read().startswith(base))
        loaded = Project.load(self.file).languages[0]
        self.assertEqual([s.long_positions for s in loaded.phonotactics.syllable_structures], [{1}, frozenset()])
        self.assertEqual(loaded.phonotactics.check("taː"), [])

if __name__ == "__main__":
    unittest.main()
