# test/test_phonotactics.py

import os
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import Form
from phonotactics import CantSyllabify, ConstraintAtom, ConstraintMode, ConstraintViolation, IPAFeature, SyllablePart, SyllablePosition, write_syllables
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

if __name__ == "__main__":
    unittest.main()
