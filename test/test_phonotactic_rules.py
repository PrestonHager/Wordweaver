# test/test_phonotactic_rules.py
#
# Phonotactic rules from #363: a cluster only at the end of a word, doubled consonants, limited pairs, rare structures,
# and generating Forms when a sequence ban leaves a cluster nowhere to go but the end.

import os
import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from phonotactics import ConstraintAtom, ConstraintMode, IPAFeature, SyllablePart, SyllablePosition
from phonotactics_page import ConstraintsCard, StructuresCard
from promote import copy_sounds
from wordweaver_project import Project
from wwformat import ChunkType, FileContents

def C(label: str) -> ConstraintAtom:
    return ConstraintAtom(label, True)

def P(symbol: str) -> ConstraintAtom:
    return ConstraintAtom(symbol, False)

class RulesCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Test")
        self.language.inventory.set_symbols(["p", "t", "d", "k", "s", "n", "l", "a", "e", "o", "i", "u", "i̯", "u̯"])
        self.phonotactics = self.language.phonotactics

    def add_class(self, name: str, label: str, symbols: str):
        phoneme_class = self.language.add_class(name, label)
        for symbol in symbols.split():
            phoneme_class.add(symbol)

    def passes(self, form: str) -> bool:
        return self.phonotactics.check(form) == []

    def assert_forms(self, passing: str, failing: str):
        for form in passing.split():
            self.assertTrue(self.passes(form), f"{form} should pass")
        for form in failing.split():
            self.assertFalse(self.passes(form), f"{form} should break")

    def add_final_cluster(self):
        self.add_class("Cluster start", "Xa", "l")
        self.add_class("Cluster end", "Xb", "k")
        self.phonotactics.add_syllable_structure("(C)V(C)")
        self.phonotactics.add_syllable_structure("(C)VXaXb")

    def add_diphthongs(self, structure: str = "(C)Vs(G)(C)"):
        self.add_class("Full vowel", "Vs", "a e o i u")
        self.add_class("Glide", "G", "i̯ u̯")
        self.phonotactics.add_syllable_structure(structure)
        return self.phonotactics.add_limit_constraint(
            [C("Vs"), C("G")], [[P("a"), P("i̯")], [P("e"), P("i̯")], [P("o"), P("i̯")]])

    def reload(self):
        self.project.save(self.file)
        return Project.load(self.file).languages[0].phonotactics

class TestPositions(RulesCase):
    def test_a_cluster_only_at_the_end_of_a_word(self):
        self.add_final_cluster()
        constraint = self.phonotactics.add_constraint([P("l"), P("k")], SyllablePart.CODA, SyllablePosition.NON_LAST)
        self.assert_forms("talk tatalk tata", "talkta tatalkta")
        self.assertEqual(str(constraint), "ban l k in coda of any syllable except the last")
        for form in self.phonotactics.generate_forms(100, seed=1):
            self.assertTrue(self.passes("".join(form.phonemes)))

    def test_every_position(self):
        included = {position: [position.includes(i, 3) for i in range(3)] for position in SyllablePosition}
        self.assertEqual(included, {
            SyllablePosition.ANY: [True, True, True], SyllablePosition.FIRST: [True, False, False],
            SyllablePosition.MIDDLE: [False, True, False], SyllablePosition.LAST: [False, False, True],
            SyllablePosition.ONLY: [False, False, False], SyllablePosition.NON_FIRST: [False, True, True],
            SyllablePosition.NON_LAST: [True, True, False]})
        self.assertEqual([p for p in SyllablePosition if p.includes(0, 1)],
                         [SyllablePosition.ANY, SyllablePosition.FIRST, SyllablePosition.LAST, SyllablePosition.ONLY])

    def test_a_sequence_across_syllables_has_to_start_at_the_position(self):
        self.phonotactics.add_syllable_structure("(C)V(C)")
        self.phonotactics.add_constraint([P("p")], position=SyllablePosition.NON_LAST)
        self.assert_forms("ta tapa pa", "pata tapata")
        self.phonotactics.remove_constraint(self.phonotactics.constraints[0])
        self.phonotactics.add_constraint([P("p")], position=SyllablePosition.FIRST)
        self.assert_forms("tapa", "pa pata")

    def test_generating_with_a_rule_about_the_last_syllable(self):
        # The rule is about the last syllable only, so the others still have to get Codas.
        self.phonotactics.add_syllable_structure("CV(C)")
        self.phonotactics.add_constraint([C("C")], SyllablePart.CODA, SyllablePosition.LAST)
        words = self.phonotactics.generate_syllables(40, (2, 2), seed=1)
        self.assertTrue(any(word[0].coda for word in words))
        self.assertFalse(any(word[1].coda for word in words))

class TestSamePhoneme(RulesCase):
    def test_a_coda_with_two_consonants_has_to_double_one(self):
        self.phonotactics.add_syllable_structure("(C)V(C)(C)")
        constraint = self.phonotactics.add_match_constraint(
            C("C"), SyllablePart.CODA, target_part=SyllablePart.CODA, feature=IPAFeature.PHONEME, across_boundaries=False)
        self.assert_forms("tatt tat ta", "tatd tatn tasl tatk")
        self.assertEqual(str(constraint), "Coda Consonant is the same Phoneme as Coda of the same syllable")
        loaded = self.reload().constraints[0]
        self.assertEqual((loaded.feature, loaded.enabled), (IPAFeature.PHONEME, True))

class TestLimit(RulesCase):
    def test_only_the_listed_diphthongs(self):
        constraint = self.add_diphthongs()
        self.assert_forms("ta tai̯ tei̯ toi̯ tai̯n", "tii̯ tui̯ tiu̯ tau̯ tatau̯")
        self.assertEqual(str(constraint), "only allow Vs G as a i̯, e i̯, o i̯ in anywhere of any syllable")
        diphthongs = {"".join(s.nucleus) for word in self.phonotactics.generate_syllables(200, seed=1) for s in word if len(s.nucleus) == 2}
        self.assertEqual(diphthongs, {"ai̯", "ei̯", "oi̯"})

    def test_mistakes(self):
        self.add_diphthongs()
        sequence = [C("Vs"), C("G")]
        for allowed, message in (([], "at least one"), ([[P("a")]], "has 1 sounds, but Vs G has 2"),
                                 ([[P("p"), P("i̯")]], "p i̯ isn't a kind of Vs G"), ([[P("ʒ"), P("i̯")]], "isn't a Phoneme")):
            with self.assertRaisesRegex(ValueError, message):
                self.phonotactics.add_limit_constraint(sequence, allowed)
        with self.assertRaisesRegex(ValueError, "add_limit_constraint"):
            self.phonotactics.add_constraint(sequence, mode=ConstraintMode.LIMIT)
        self.assertEqual(len(self.phonotactics.constraints), 1)

    def test_it_is_saved_and_copied(self):
        constraint = self.add_diphthongs()
        constraint.enabled = False
        self.phonotactics.syllable_structures[0].frequency = 2
        other = self.project.add_language("Other")
        other.inventory.set_symbols(self.language.inventory.symbols)
        copy_sounds(self.language, other, iter(range(1000, 2000)).__next__)
        for copy in (self.reload(), other.phonotactics):
            self.assertEqual(str(copy.constraints[0]), str(constraint))
            self.assertFalse(copy.constraints[0].enabled)
            self.assertEqual(copy.syllable_structures[0].frequency, 2)

class TestFrequency(RulesCase):
    def share(self, notation: str) -> float:
        used = [s.structure.notation for word in self.phonotactics.generate_syllables(500, seed=1) for s in word]
        return used.count(notation) / len(used)

    def test_a_rare_structure(self):
        self.add_final_cluster()
        self.assertAlmostEqual(self.share("(C)VXaXb"), 0.5, delta=0.1)
        rare = self.phonotactics.syllable_structures[1]
        rare.frequency = 0.05
        self.assertAlmostEqual(self.share("(C)VXaXb"), 0.05, delta=0.03)
        self.assertTrue(self.passes("talk"))
        self.assertEqual([s.frequency for s in self.reload().syllable_structures], [None, 0.05])

    def test_a_frequency_has_to_be_positive(self):
        structure = self.phonotactics.add_syllable_structure("CV")
        for bad in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                structure.frequency = bad
        self.assertIsNone(structure.frequency)

class TestStall(RulesCase):
    def steps_for(self, one_ban: bool, clusters: int):
        self.add_class("Onset", "O", "p t d k s n l")
        self.add_class("Full vowel", "Vs", "a e o i u")
        self.phonotactics.add_syllable_structure("(O)Vs(O)")
        for i, (first, second) in enumerate([("l", "k"), ("n", "d"), ("s", "p")][:clusters]):
            self.add_class(f"First {i}", f"X{i}", first)
            self.add_class(f"Second {i}", f"Y{i}", second)
            self.phonotactics.add_syllable_structure(f"(O)VsX{i}Y{i}")
            for third in ([C("O")] if one_ban else [P(s) for s in "ptdksnl"]):
                self.phonotactics.add_constraint([C(f"X{i}"), C(f"Y{i}"), third])
        # Count checks of whole Forms, not seconds, so a slow computer can't fail this.
        checks = 0
        check = self.phonotactics.check
        def counted(form):
            nonlocal checks
            checks += 1
            return check(form)
        self.phonotactics.check = counted
        words = [word for seed in range(3) for word in self.phonotactics.generate_syllables(20, seed=seed)]
        self.assertEqual(len(words), 60)
        self.assertTrue(any("X" in s.structure.notation for word in words for s in word))
        self.assertLess(checks, 2000)

    def test_a_cluster_banned_before_an_onset(self):
        self.steps_for(one_ban=True, clusters=3)

    def test_the_same_ban_one_phoneme_at_a_time(self):
        self.steps_for(one_ban=False, clusters=3)

    def test_impossible_rules_end_in_an_error(self):
        self.phonotactics.add_syllable_structure("(C)V(C)")
        for symbol in ("a", "e", "o", "i", "u"):
            self.phonotactics.add_constraint([P(symbol)])
        with self.assertRaisesRegex(ValueError, "Couldn't generate"):
            self.phonotactics.generate_forms(5, seed=1, attempt_limit=50)

class TestOldVersions(RulesCase):
    def records(self):
        self.project.save(self.file)
        with open(self.file, "rb") as f:
            return list(FileContents.decode(f.read()).records(ChunkType.PHONOTACTIC_CONSTRAINTS))

    def test_0_2_0_gets_newer_constraints_switched_off(self):
        # 0.2.0 only knows positions up to 5, modes up to 2, and feature 0, and says a file with any other is damaged.
        self.add_diphthongs()
        self.phonotactics.add_constraint([P("l")], position=SyllablePosition.NON_LAST)
        self.phonotactics.add_match_constraint(C("C"), SyllablePart.CODA, feature=IPAFeature.PHONEME)
        for record in self.records():
            self.assertLessEqual(record.position, 5)
            self.assertLessEqual(record.mode, 2)
            self.assertEqual(record.feature, 0)
            self.assertTrue(record.disabled)
        loaded = self.reload().constraints
        self.assertEqual([str(c) for c in loaded], [str(c) for c in self.phonotactics.constraints])
        self.assertTrue(all(c.enabled for c in loaded))

    def test_constraints_0_2_0_knows_are_saved_as_before(self):
        self.phonotactics.add_constraint([P("l")], position=SyllablePosition.NON_FIRST)
        record, = self.records()
        self.assertFalse(record.HasField("newer"))
        self.assertFalse(record.disabled)

class TestCards(RulesCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_building_a_limit(self):
        self.add_diphthongs()
        self.phonotactics.remove_constraint(self.phonotactics.constraints[0])
        card = ConstraintsCard()
        card.set_language(self.language)
        card.mode.setCurrentIndex(card.mode.findData(ConstraintMode.LIMIT))
        card.add_constraint()
        self.assertIn("Set the sequence first", card.error.text())
        card.add_atom("Vs", True)
        card.add_atom("G", True)
        card.limit_button.click()
        for vowel in "ae":
            card.add_atom(vowel, False)
            card.add_atom("i̯", False)
            # The last one doesn't need adding to the list first.
            if vowel == "a":
                card.limit_button.click()
        self.assertEqual(card.sequence.text(), "Vs G only as a i̯, e i̯")
        card.add_constraint()
        self.assertEqual(str(self.phonotactics.constraints[0]), "only allow Vs G as a i̯, e i̯ in anywhere of any syllable")
        self.assertEqual(card.sequence.text(), "No atoms selected")

    def test_leaving_the_limit_mode_keeps_the_sequence(self):
        self.phonotactics.add_syllable_structure("CV")
        card = ConstraintsCard()
        card.set_language(self.language)
        card.mode.setCurrentIndex(card.mode.findData(ConstraintMode.LIMIT))
        card.add_atom("C", True)
        card.limit_button.click()
        card.mode.setCurrentIndex(card.mode.findData(ConstraintMode.BAN))
        self.assertEqual(card.sequence.text(), "C")

    def test_setting_a_frequency(self):
        structure = self.phonotactics.add_syllable_structure("CV")
        card = StructuresCard()
        card.set_language(self.language)
        card.list.setCurrentRow(0)
        card.notation_input.setText("(C)V")
        card.frequency_input.setText("none")
        card.save_structure()
        self.assertIn("positive number", card.error.text())
        self.assertEqual(structure.notation, "CV")
        card.frequency_input.setText("0.05")
        card.save_structure()
        self.assertEqual((structure.notation, structure.frequency), ("(C)V", 0.05))
        self.assertIn("Frequency: 0.05", card.list.item(0).text())
        card.frequency_input.clear()
        card.save_structure()
        self.assertIsNone(structure.frequency)

if __name__ == "__main__":
    unittest.main()
