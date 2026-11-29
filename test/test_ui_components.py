import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtWidgets import QApplication, QMessageBox

from glyphs import Contour, Outline, Point

from main import App
from theme import theme
from wordweaver_project import Project
from writing import ComponentPlacement, ComponentRole

app = QApplication.instance() or QApplication([])

class TestComponentsCard(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.project.add_language("Testish")
        self.script = self.project.scripts.add("Hanzi")
        self.tree, self.grove, self.forest, self.big = self.script.add_graphemes([ord(c) for c in "木林森大"])
        self.window = App(self.project)
        self.page = self.window.scripts_page
        self.script_card = self.page.script_card
        self.card = self.page.components_card
        self.window.nav_buttons["scripts"].click()

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def pick_grapheme(self, grapheme):
        self.script_card.table.selectRow(self.script.graphemes.index(grapheme))

    def add(self, part, role=ComponentRole.SHAPE, placement=ComponentPlacement.LEFT):
        self.card.part_picker.setCurrentIndex(self.card.part_picker.findData(part.id))
        self.card.role_picker.setCurrentIndex(self.card.role_picker.findData(int(role)))
        self.card.placement_picker.setCurrentIndex(self.card.placement_picker.findData(int(placement)))
        self.card.add_button.click()

    def parts(self) -> list[str]:
        return [self.card.table.item(row, 1).text() for row in range(self.card.table.rowCount())]  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.

    def test_card_shows_for_the_picked_grapheme(self):
        self.assertTrue(self.card.isHidden())
        self.pick_grapheme(self.grove)
        self.assertFalse(self.card.isHidden())
        self.assertIs(self.card.grapheme, self.grove)
        self.assertIn(self.grove.name.upper(), self.card.title.text())
        # It can't be built from itself.
        self.assertEqual(self.card.part_picker.findData(self.grove.id), -1)
        self.assertNotEqual(self.card.part_picker.findData(self.tree.id), -1)
        self.script_card.table.clearSelection()
        self.assertTrue(self.card.isHidden())

    def test_add_reorder_change_and_remove_components(self):
        self.pick_grapheme(self.forest)
        self.add(self.tree, ComponentRole.SEMANTIC, ComponentPlacement.ABOVE)
        self.add(self.grove, ComponentRole.PHONETIC, ComponentPlacement.BELOW)
        self.assertEqual(self.script.component_graphemes(self.forest), [self.tree, self.grove])
        self.assertEqual(self.forest.components[1].role, ComponentRole.PHONETIC)
        self.assertEqual(self.card.count.text(), "2")
        self.assertEqual(self.card.table.item(0, 2).text(), "Semantic Component")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # The Grapheme table says what it's built from.
        row = self.script.graphemes.index(self.forest)
        self.assertEqual(self.script_card.table.item(row, 3).text(), "木 + 林")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Moving.
        self.card.table.selectRow(1)
        self.assertFalse(self.card.down_button.isEnabled())
        self.card.up_button.click()
        self.assertEqual(self.script.component_graphemes(self.forest), [self.grove, self.tree])
        self.assertEqual(self.card.picked_index(), 0)
        self.card.down_button.click()
        self.assertEqual(self.script.component_graphemes(self.forest), [self.tree, self.grove])
        # Changing the role and placement.
        self.card.table.selectRow(0)
        self.assertEqual(self.card.role_picker.currentData(), int(ComponentRole.SEMANTIC))
        self.card.placement_picker.setCurrentIndex(self.card.placement_picker.findData(int(ComponentPlacement.OVER)))
        self.card.update_button.click()
        self.assertEqual(self.forest.components[0].placement, ComponentPlacement.OVER)
        self.assertEqual(self.card.table.item(0, 3).text(), "Over")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        # Removing.
        self.card.table.selectRow(0)
        self.card.remove_button.click()
        self.assertEqual(self.parts(), [self.grove.name])
        self.assertIn(self.tree, self.script.graphemes)

    def test_loops_cant_be_picked(self):
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.forest, self.grove)
        self.pick_grapheme(self.tree)
        # 木 can't be built from 林 or 森, since they're built from it.
        self.assertEqual(self.card.part_picker.findData(self.grove.id), -1)
        self.assertEqual(self.card.part_picker.findData(self.forest.id), -1)
        self.assertNotEqual(self.card.part_picker.findData(self.big.id), -1)

    def test_shows_where_a_grapheme_is_used(self):
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.forest, self.tree)
        self.pick_grapheme(self.tree)
        self.assertIn("林", self.card.used_in.text())
        self.assertIn("森", self.card.used_in.text())
        # Each one is listed once.
        self.assertEqual(self.card.used_in.text().count("林"), 1)
        self.pick_grapheme(self.big)
        self.assertIn("Not a Component", self.card.used_in.text())

    def test_removing_a_grapheme_used_as_a_component_warns_first(self):
        self.script.add_component(self.grove, self.tree)
        self.script.add_component(self.forest, self.tree)
        self.script_card.refresh()
        self.pick_grapheme(self.tree)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as question:
            self.script_card.remove_button.click()
        message = question.call_args.args[2]
        self.assertIn("林", message)
        self.assertIn("森", message)
        self.assertIn(self.tree, self.script.graphemes)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.script_card.remove_button.click()
        self.assertNotIn(self.tree, self.script.graphemes)
        self.assertFalse(self.grove.is_composed)
        # One that isn't used anywhere goes without asking.
        self.pick_grapheme(self.big)
        with mock.patch.object(QMessageBox, "question") as question:
            self.script_card.remove_button.click()
        question.assert_not_called()
        self.assertNotIn(self.big, self.script.graphemes)

    def test_saved_components_show_after_opening(self):
        self.script.add_component(self.grove, self.tree, ComponentRole.SEMANTIC)
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "test.wwproj")
            self.project.save(file)
            loaded = Project.load(file)
            window = App(loaded)
            try:
                script = loaded.scripts.get(self.script.id)
                assert script is not None
                row = script.graphemes.index(script.get_grapheme(self.grove.id))  # pyright: ignore[reportArgumentType]  None would fail the test anyway.
                self.assertEqual(window.scripts_page.script_card.table.item(row, 3).text(), "木")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
                window.scripts_page.script_card.table.selectRow(row)
                card = window.scripts_page.components_card
                self.assertEqual(card.table.item(0, 1).text(), self.tree.name)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
                self.assertEqual(card.table.item(0, 2).text(), "Semantic Component")  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
            finally:
                window.project = None
                window.deleteLater()

class TestComponentsWithGlyphs(unittest.TestCase):
    """The Scripts page with Glyphs (#128, #129), Components (#101), and automatic code points (#134) together."""

    def setUp(self):
        self.project = Project("Test Project")
        self.script = self.project.scripts.add("Runes")
        # Neither has a code point typed in, so both get automatic Private Use ones.
        self.stem = self.script.add_grapheme(name="stem")
        self.rune = self.script.add_grapheme(name="rune")
        self.script.add_component(self.rune, self.stem)
        square = Outline((Contour((Point(100, 0), Point(400, 0), Point(400, 300), Point(100, 300))),))
        self.project.glyphs.set_outline(self.stem, square)
        self.project.glyphs.set_advance_width(self.stem, 500)

    def test_page_shows_glyphs_components_and_code_points(self):
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                theme.mode = mode
                theme.apply(app)
                window = App(self.project)
                window.nav_buttons["scripts"].click()
                card = window.scripts_page.script_card
                table = card.table
                # The drawn Grapheme is drawn from its Glyph, and keeps its automatic code point.
                self.assertFalse(table.item(0, 0).icon().isNull())  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                self.assertEqual(table.item(0, 2).text(), "U+E000  Private Use")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                # The one built from it is drawn from its composed Glyph too (#132), and Built from shows its Component by name.
                self.assertEqual(table.item(1, 0).text(), "")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                self.assertFalse(table.item(1, 0).icon().isNull())  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                self.assertEqual(table.item(1, 2).text(), "U+E001  Private Use")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                self.assertEqual(table.item(1, 3).text(), "stem")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                # The Glyph preview has both, spaced by their widths, so there's no text preview left to show.
                self.assertFalse(card.glyph_preview.isHidden())
                self.assertEqual(len(card.glyph_preview._glyphs), 2)
                self.assertEqual([glyph[1] for glyph in card.glyph_preview._glyphs], [500, 1000])
                self.assertTrue(card.preview.isHidden())
                # The Components card draws the drawn Component from its Glyph, not as its Private Use code point.
                table.selectRow(1)
                components = window.scripts_page.components_card
                self.assertEqual(components.table.item(0, 0).text(), "")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                self.assertFalse(components.table.item(0, 0).icon().isNull())  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                self.assertEqual(components.table.item(0, 1).text(), "stem")  # pyright: ignore[reportOptionalMemberAccess]  The row is there.
                table.selectRow(0)
                self.assertEqual(components.used_in.text(), "Used in rune.")
                window.project = None
                window.deleteLater()

if __name__ == "__main__":
    unittest.main()
