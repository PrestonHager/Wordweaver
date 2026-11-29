import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtWidgets import QApplication

from composition_card import UNUSED
from lexicon import Form
from main import App
from orthography import WritingSystemType
from theme import theme
from wordweaver_project import Project
from writing import Component, ComponentPlacement

app = QApplication.instance() or QApplication([])

LEFT, RIGHT, ABOVE, BELOW = ComponentPlacement.LEFT, ComponentPlacement.RIGHT, ComponentPlacement.ABOVE, ComponentPlacement.BELOW

class TestCompositionCard(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["k", "n", "s", "a", "o"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        self.kan = self.language.lexicon.add(Form(["k", "a", "n"]), ["dog"])
        self.sako = self.language.lexicon.add(Form(["s", "a", "k", "o"]), ["cat"])
        self.script = self.project.scripts.add("Hangul")
        jamo = {text: self.script.add_grapheme(text) for text in ("ㄱ", "ㄴ", "ㅅ", "ㅏ", "ㅗ")}
        for text, parts in (("간", (("ㄱ", LEFT), ("ㅏ", RIGHT), ("ㄴ", BELOW))), ("고", (("ㄱ", ABOVE), ("ㅗ", BELOW)))):
            block = self.script.add_grapheme(text)
            self.script.set_components(block, [Component(jamo[part].id, placement=placement) for part, placement in parts])
        self.jamo = jamo
        self.orthography = self.language.orthographies.add("Hangul", self.script, WritingSystemType.FEATURAL)
        for phoneme, letter in (("k", "ㄱ"), ("n", "ㄴ"), ("s", "ㅅ"), ("a", "ㅏ"), ("o", "ㅗ")):
            self.orthography.add_rule(phoneme, [jamo[letter]])
        self.window = App(self.project)
        self.page = self.window.orthography_page
        self.card = self.page.composition_card
        self.window.nav_buttons["orthographies"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def pick_layout(self, *placements):
        for index, slot in enumerate(self.card.slots):
            data = int(placements[index]) if index < len(placements) else None
            slot.setCurrentIndex(slot.findData(data))

    def lexicon_texts(self) -> list[str]:
        lexicon = self.window.lexicon_page.lexicon_list
        return [lexicon.item(row).text() for row in range(lexicon.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def gap_texts(self) -> list[str]:
        return [self.page.gap_card.list.item(row).text() for row in range(self.page.gap_card.list.count())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_card_shows_with_the_orthography(self):
        self.assertFalse(self.card.isHidden())
        self.assertIs(self.card.orthography, self.orthography)
        self.assertEqual(self.card.count.text(), "0")
        # The first two slots are needed, and the rest start unused.
        self.assertEqual([slot.currentText() for slot in self.card.slots], ["Left", "Right", UNUSED, UNUSED])
        self.assertEqual(self.card.slots[0].findText(UNUSED), -1)
        self.assertFalse(self.card.update_button.isEnabled())

    def test_add_update_move_and_remove_rules(self):
        self.pick_layout(LEFT, RIGHT, BELOW)
        self.card.add_button.click()
        self.assertEqual(self.card.count.text(), "1")
        self.assertEqual(self.card.table.item(0, 0).text(), "Left + Right + Below")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(self.card.table.item(0, 1).text(), "3")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(self.card.table.item(0, 2).text(), "1")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertEqual(self.orthography.spell(self.kan).text(), "간")
        # /sa/ has no block, and /ko/ has no rule for its layout yet, so /sako/ is a gap that asks for blocks, not rules.
        self.assertEqual(self.page.gap_card.count.text(), "1")
        self.assertIn("no block for /sa/ (ㅅ + ㅏ), /ko/ (ㄱ + ㅗ)", self.gap_texts()[0])
        self.assertIn("Build 2 blocks", self.page.gap_card.summary.text())
        # The same layout twice is refused.
        self.card.add_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.assertEqual(self.card.count.text(), "1")
        # Add Above + Below, which finds 고.
        self.pick_layout(ABOVE, BELOW)
        self.card.add_button.click()
        self.assertTrue(self.card.error.isHidden())
        self.assertEqual(self.orthography.spell(self.sako).text(), "?고")
        # Picking a rule fills the slots, and Update changes it.
        self.card.table.selectRow(0)
        self.assertEqual([slot.currentText() for slot in self.card.slots], ["Left", "Right", "Below", UNUSED])
        self.assertFalse(self.card.up_button.isEnabled())
        self.pick_layout(LEFT, RIGHT)
        self.card.update_button.click()
        self.assertEqual(self.orthography.composition_rules[0].placements, (LEFT, RIGHT))
        self.assertEqual(self.card.table.item(0, 2).text(), "0")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Move it down, then remove it.
        self.card.down_button.click()
        self.assertEqual([r.placements for r in self.orthography.composition_rules], [(ABOVE, BELOW), (LEFT, RIGHT)])
        self.assertIs(self.card.picked(), self.orthography.composition_rules[1])
        self.card.remove_button.click()
        self.assertEqual(self.card.count.text(), "1")
        self.assertTrue(self.project.is_dirty)

    def test_use_the_scripts_layouts(self):
        self.card.from_script_button.click()
        self.assertEqual([r.placements for r in self.orthography.composition_rules], [(LEFT, RIGHT, BELOW), (ABOVE, BELOW)])
        self.assertEqual(self.orthography.spell(self.kan).text(), "간")
        self.assertTrue(self.card.error.isHidden())
        # Again, there's nothing left to add.
        self.card.from_script_button.click()
        self.assertFalse(self.card.error.isHidden())
        self.assertEqual(self.card.count.text(), "2")

    def test_lexicon_shows_blocks(self):
        self.card.from_script_button.click()
        self.window.nav_buttons["lexicon"].click()
        self.assertTrue(any("간" in text for text in self.lexicon_texts()))

    def test_new_blocks_reach_the_card_and_gaps(self):
        self.card.from_script_button.click()
        self.assertEqual(self.page.gap_card.count.text(), "1")
        block = self.script.add_grapheme("사")
        self.script.set_components(block, [Component(self.jamo["ㅅ"].id, placement=LEFT), Component(self.jamo["ㅏ"].id, placement=RIGHT)])
        self.pick_layout(LEFT, RIGHT)
        self.card.add_button.click()
        self.assertEqual(self.page.gap_card.count.text(), "0")
        self.assertEqual(self.orthography.spell(self.sako).text(), "사고")

    def test_saved_rules_show_after_opening(self):
        self.orthography.add_composition_rule([LEFT, RIGHT, BELOW])
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            window = App(Project.load(file))
            try:
                window.nav_buttons["orthographies"].click()
                card = window.orthography_page.composition_card
                self.assertEqual(card.table.rowCount(), 1)
                self.assertEqual(card.table.item(0, 0).text(), "Left + Right + Below")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
            finally:
                window.project = None
                window.deleteLater()

if __name__ == "__main__":
    unittest.main()
