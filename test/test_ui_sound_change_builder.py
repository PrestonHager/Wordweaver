# test/test_ui_sound_change_builder.py
#
# Building a Sound Change in plain language, without typing the notation (#79).

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox

from sound_change import parse_notation
from sound_change_builder import SoundChangeBuilder, describe_rule, side_options
from sound_changes_dialog import SoundChangesDialog
from sound_context import WORD_BOUNDARY, Sound
from suprasegmentals import Suprasegmentals
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class BuilderTestCase(unittest.TestCase):
    def setUp(self):
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["p", "t", "k", "s", "m", "a", "e", "i", "t͡ʃ"])
        self.proto.lexicon.add("apa", ["water"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.vowel = next(c for c in self.proto.classes if c.label == "V")
        self.consonant = next(c for c in self.proto.classes if c.label == "C")
        self.widgets: list[QDialog] = []

    def tearDown(self):
        for widget in self.widgets:
            widget.deleteLater()

    def builder(self, notation: str="") -> SoundChangeBuilder:
        builder = SoundChangeBuilder(self.project, self.link, notation)
        self.widgets.append(builder)
        return builder

    def parse(self, notation: str):
        return parse_notation(notation, self.proto.inventory.symbols, self.proto.classes, self.proto.name)

    def ok(self, builder: SoundChangeBuilder) -> bool:
        button = builder.buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert button is not None
        return button.isEnabled()

class TestBuilding(BuilderTestCase):
    def test_picking_the_parts_writes_the_notation(self):
        builder = self.builder()
        builder.target_input.add(Sound("p"))
        builder.replacement_input.picker.setCurrentText("b")
        builder.replacement_input.add_picked()
        builder.before_picker.set_piece(self.vowel)
        builder.after_picker.set_piece(self.vowel)
        self.assertEqual(builder.notation(), "p > b / V_V")
        self.assertEqual(builder.notation_label.text(), "p > b / V_V")
        self.assertEqual(builder.description_label.text(), "/p/ becomes /b/ after a Vowel and before a Vowel.")
        # What it made parses to the same rule as typing it.
        self.assertEqual(builder.rule(), self.parse("p > b / V_V"))
        self.assertTrue(self.ok(builder))

    def test_the_notation_shows_as_you_go(self):
        builder = self.builder()
        self.assertFalse(self.ok(builder))
        self.assertFalse(builder.error.isHidden())
        builder.target_input.add(Sound("e"))
        # Dropping a sound anywhere already makes a Change.
        self.assertEqual(builder.notation_label.text(), "e > ∅")
        self.assertEqual(builder.description_label.text(), "/e/ is dropped everywhere.")
        self.assertTrue(self.ok(builder))
        builder.after_picker.set_piece(WORD_BOUNDARY)
        self.assertEqual(builder.notation_label.text(), "e > ∅ / _#")
        self.assertEqual(builder.description_label.text(), "/e/ is dropped at the end of a word.")

    def test_builder_output_parses_like_typed_notation(self):
        cases = ["p > b / V_V", "k > t͡ʃ / _i", "e > ∅ / _#", "∅ > e / #_s", "mp > m", "V > ∅ / _#", "VC > ∅ / _#",
                 "a > e / C_", "t > s / _ɛ"]
        for notation in cases:
            with self.subTest(notation=notation):
                rule = self.parse(notation)
                builder = self.builder()
                # Build it up piece by piece, the way you would by picking.
                for piece in rule.target:
                    builder.target_input.add(piece)
                for sound in rule.replacement:
                    builder.replacement_input.add(Sound(sound))
                builder.before_picker.set_piece(rule.context.before)
                builder.after_picker.set_piece(rule.context.after)
                self.assertEqual(builder.rule(), rule)
                self.assertEqual(self.parse(builder.notation()), rule)

    def test_adding_a_sound_needs_somewhere_to_add_it(self):
        builder = self.builder()
        builder.replacement_input.add(Sound("e"))
        self.assertIsNone(builder.rule())
        self.assertFalse(self.ok(builder))
        self.assertIn("context", builder.error.text())
        builder.before_picker.set_piece(WORD_BOUNDARY)
        self.assertEqual(builder.notation(), "∅ > e / #_")
        self.assertEqual(builder.description_label.text(), "/e/ is added at the start of a word.")
        self.assertTrue(self.ok(builder))

    def test_a_change_that_changes_nothing_is_not_ok(self):
        builder = self.builder()
        builder.target_input.add(Sound("a"))
        builder.replacement_input.add(Sound("a"))
        self.assertFalse(self.ok(builder))
        self.assertIn("doesn't change anything", builder.error.text())

    def test_typing_sounds_and_classes(self):
        builder = self.builder()
        # Several sounds at once, split the way the notation splits them, and a Class by its label.
        builder.target_input.picker.setCurrentText("mp")
        builder.target_input.add_picked()
        builder.target_input.picker.setCurrentText("V")
        builder.target_input.add_picked()
        self.assertEqual(builder.target_input.pieces(), [Sound("m"), Sound("p"), self.vowel])
        # A sound none of the parent's Phonemes is, like one an earlier Change made.
        builder.replacement_input.picker.setCurrentText("/ɛ/")
        builder.replacement_input.add_picked()
        self.assertEqual(builder.replacement_input.pieces(), [Sound("ɛ")])
        # Typing in a context picker reads it the same way.
        builder.after_picker.setCurrentText("#")
        self.assertEqual(builder.notation(), "mpV > ɛ / _#")

    def test_typing_something_wrong_says_so(self):
        builder = self.builder()
        builder.target_input.picker.setCurrentText("Q")
        builder.target_input.add_picked()
        self.assertEqual(builder.target_input.pieces(), [])
        self.assertIn("no Phoneme Class", builder.error.text())
        builder.target_input.picker.setCurrentText("#")
        builder.target_input.add_picked()
        self.assertIn("# only goes", builder.error.text())
        # What it becomes can't be a Class.
        builder.replacement_input.picker.setCurrentText("V")
        builder.replacement_input.add_picked()
        self.assertEqual(builder.replacement_input.pieces(), [])
        self.assertIn("can't become a Phoneme Class", builder.error.text())
        # A context side is one piece.
        builder.target_input.add(Sound("p"))
        builder.after_picker.setCurrentText("ka")
        self.assertIsNone(builder.rule())
        self.assertIn("one sound or Phoneme Class", builder.error.text())

    def test_the_replacement_offers_no_classes(self):
        builder = self.builder()
        picker = builder.replacement_input.picker
        texts = [picker.itemText(i) for i in range(picker.count())]
        self.assertIn("/p/", texts)
        self.assertFalse(any("(V)" in text for text in texts))
        target = builder.target_input.picker
        self.assertIn("Vowel (V)", [target.itemText(i) for i in range(target.count())])

    def test_removing_and_clearing_pieces(self):
        builder = self.builder()
        for sound in "mpa":
            builder.target_input.add(Sound(sound))
        builder.target_input.remove(1)
        self.assertEqual(builder.target_input.pieces(), [Sound("m"), Sound("a")])
        builder.target_input.clear_button.click()
        self.assertEqual(builder.target_input.pieces(), [])
        self.assertEqual(builder.notation_label.text(), "∅ > ∅")

    def test_context_options(self):
        options = side_options(self.proto)
        self.assertEqual(options[0], ("anything", None))
        self.assertEqual(options[1], ("# edge of a word", WORD_BOUNDARY))
        self.assertIn(("Vowel (V)", self.vowel), options)
        self.assertIn(("/t͡ʃ/", Sound("t͡ʃ")), options)

    def test_describing_rules(self):
        cases = {
            "p > b / V_V": "/p/ becomes /b/ after a Vowel and before a Vowel.",
            "∅ > e / #_s": "/e/ is added at the start of a word and before /s/.",
            "V > ∅ / _#": "Any Vowel is dropped at the end of a word.",
            "VC > ∅": "A Vowel then a Consonant is dropped everywhere.",
            "mp > m / a_": "/mp/ becomes /m/ after /a/.",
        }
        for notation, text in cases.items():
            with self.subTest(notation=notation):
                self.assertEqual(describe_rule(self.parse(notation)), text)

class TestOpening(BuilderTestCase):
    def test_opening_a_change_shows_its_parts(self):
        builder = self.builder("k > t͡ʃ / V_i")
        self.assertEqual(builder.target_input.pieces(), [Sound("k")])
        self.assertEqual(builder.replacement_input.pieces(), [Sound("t͡ʃ")])
        self.assertIs(builder.before_picker.piece(), self.vowel)
        self.assertEqual(builder.after_picker.piece(), Sound("i"))
        self.assertEqual(builder.before_picker.currentText(), "Vowel (V)")
        self.assertEqual(builder.after_picker.currentText(), "/i/")

    def test_saving_an_opened_change_gives_back_the_same_rule(self):
        front = self.proto.add_class("Front vowel")
        front.add("e")
        front.add("i")
        cases = ["p > b / V_V", "k > t͡ʃ / _i", "e > ∅ / _#", "∅ > e / #_s", "mp > m", "VC > ∅ / _#", "e > ɛ / _ɔ",
                 "[Front vowel] > a / C_", "Vowel > e"]
        for notation in cases:
            with self.subTest(notation=notation):
                rule = self.parse(notation)
                builder = self.builder(notation)
                self.assertEqual(builder.rule(), rule)
                self.assertEqual(self.parse(builder.notation()), rule)

    def test_sounds_that_are_not_phonemes_are_kept(self):
        # ɛ and ɔ aren't the parent's Phonemes, but an earlier Change could have made them.
        builder = self.builder("e > ɛ / _ɔ")
        self.assertEqual(builder.after_picker.currentText(), "/ɔ/")
        self.assertEqual(builder.notation(), "e > ɛ / _ɔ")

    def test_notation_that_cant_be_read_starts_empty(self):
        builder = self.builder("p > ")
        self.assertEqual(builder.target_input.pieces(), [])
        self.assertIsNone(builder.before_picker.piece())

class TestFromTheDialog(BuilderTestCase):
    def dialog(self) -> SoundChangesDialog:
        dialog = SoundChangesDialog(self.project, self.daughter)
        self.widgets.append(dialog)
        return dialog

    def build(self, dialog: SoundChangesDialog, notation: str | None):
        # Stand in for the user: answer the builder's questions with `notation`'s parts and press OK, or Cancel for None.
        opened: list[str] = []

        def exec_(builder: SoundChangeBuilder) -> int:
            opened.append(builder.notation())
            if notation is None:
                return QDialog.DialogCode.Rejected.value
            builder.set_rule(self.parse(notation))
            return QDialog.DialogCode.Accepted.value

        with mock.patch.object(SoundChangeBuilder, "exec", exec_):
            dialog.open_builder()
        return opened[0]

    def test_the_dialog_has_a_builder_button(self):
        dialog = self.dialog()
        self.assertEqual(dialog.builder_button.text(), "Build")
        self.assertTrue(dialog.builder_button.isEnabled())

    def test_building_adds_a_change_without_typing_notation(self):
        dialog = self.dialog()
        self.assertEqual(self.build(dialog, "p > b / V_V"), "∅ > ∅")
        changes = self.project.descents.changes(self.link)
        self.assertEqual([c.notation for c in changes], ["p > b / V_V"])
        self.project.recalculate(self.daughter)
        self.assertEqual([str(e.form) for e in self.daughter.lexicon], ["aba"])

    def test_building_edits_the_picked_change(self):
        change = self.project.descents.add_sound_change(self.link, "p > b / V_V", "Lenition", "a sound softens")
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        # It opens with the picked Change's parts.
        self.assertEqual(self.build(dialog, "p > f / V_V"), "p > b / V_V")
        self.assertEqual(self.project.descents.changes(self.link), [change])
        self.assertEqual(change.notation, "p > f / V_V")
        self.assertEqual(change.name, "Lenition")

    def test_cancelling_changes_nothing(self):
        change = self.project.descents.add_sound_change(self.link, "p > b / V_V")
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        self.build(dialog, None)
        self.assertEqual(change.notation, "p > b / V_V")
        self.assertEqual(dialog.notation_input.text(), "p > b / V_V")

class TestSyllablesAndSuprasegmentals(BuilderTestCase):
    """#77's braces: the builder offers them and keeps them when it opens a Change."""

    def setUp(self):
        super().setUp()
        self.proto.inventory.set_symbols(["p", "t", "k", "b", "s", "x", "a", "e", "i", "ə"])
        self.proto.phonotactics.add_syllable_structure("(C)V(C)")
        self.proto.suprasegmentals = Suprasegmentals(stress=True, tones=["˥", "˩"], length=True)

    def test_opening_a_brace_change_gives_back_the_same_rule(self):
        for notation in ("k > x / {Coda}", "V > ə / {unstressed}", "p > f / V_V {Onset}", "V > {long} / _s{Coda}",
                         "V > {tone ˩} / _b{Onset}", "a > e {long}", "t > b / V{stressed}_V", "a > e / {Coda, not tone ˥}"):
            with self.subTest(notation=notation):
                builder = self.builder(notation)
                rule = self.project.descents.read_notation(self.link, notation)
                self.assertEqual(builder.rule(), rule)
                self.assertEqual(builder.notation(), notation)

    def test_picking_braces_writes_them(self):
        builder = self.builder("k > x")
        builder.conditions_picker.setCurrentText("Coda")
        self.assertEqual(builder.notation(), "k > x / {Coda}")
        self.assertIn("in a Coda", builder.description_label.text())
        builder.edit_picker.setCurrentText("long")
        # Braces on a side need the side first.
        builder.after_conditions_picker.setCurrentText("unstressed")
        self.assertFalse(self.ok(builder))
        self.assertIn("Pick what comes after first", builder.error.text())
        builder.after_picker.setCurrentText("/a/")
        self.assertEqual(builder.notation(), "k > x {long} / _a{unstressed} {Coda}")
        self.assertTrue(self.ok(builder))

    def test_the_options_include_the_parents_tones(self):
        builder = self.builder()
        options = [builder.conditions_picker.itemText(i) for i in range(builder.conditions_picker.count())]
        self.assertIn("Coda", options)
        self.assertIn("tone ˥", options)
        edits = [builder.edit_picker.itemText(i) for i in range(builder.edit_picker.count())]
        self.assertIn("tone ˩", edits)
        self.assertNotIn("Coda", edits)

    def test_bad_braces_say_so(self):
        builder = self.builder("k > x")
        builder.conditions_picker.setCurrentText("Coda, Onset")
        self.assertFalse(self.ok(builder))
        self.assertTrue(builder.error.text())

    def test_describes_a_tone_change(self):
        rule = self.project.descents.read_notation(self.link, "V > {tone ˩} / _b{Onset}")
        self.assertEqual(describe_rule(rule), "Any Vowel gets tone ˩ before /b/ (in an Onset).")

class TestBraces(BuilderTestCase):
    def test_editing_keeps_syllable_positions_and_suprasegmentals(self):
        # The builder doesn't ask about them, so editing a Change with braces keeps its braces.
        builder = self.builder("k > x / {Coda}")
        self.assertEqual(builder.notation(), "k > x / {Coda}")
        builder.replacement_input.set_pieces([Sound("h")])
        self.assertEqual(builder.notation(), "k > h / {Coda}")
        builder = self.builder("V > {long} / _s{Coda}")
        self.assertEqual(builder.notation(), "V > {long} / _s{Coda}")
        self.assertTrue(self.ok(builder))

if __name__ == "__main__":
    unittest.main()
