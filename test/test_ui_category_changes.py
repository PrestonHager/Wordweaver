# test/test_ui_category_changes.py
#
# Category Changes (#118) on the Sound Changes page: typed as notation, built by picking, previewed as Grammar, and added from the catalog.

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QWidget

from category_change import CategoryChange
from category_change_dialog import CategoryChangeBuilder, GrammarPreviewDialog, grammar_difference
from language_change import ChangeKind
from lexicon import AffixType, MorphemeRole
from sound_change_catalog import catalog
from sound_changes_page import SoundChangesPage
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class CategoryChangesUITestCase(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["f", "o", "t", "i"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("Noun")
        self.verb = grammar.add_part_of_speech("Verb")
        self.number = grammar.add_category("Number", [self.noun])
        grammar.add_value(self.number, "singular", "SG")
        self.plural = grammar.add_value(self.number, "plural", "PL")
        suffix = self.proto.lexicon.add("i", ["PL"])
        self.proto.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [self.plural], suffix)
        foot = self.proto.lexicon.add("fot", ["foot"])
        grammar.set_part_of_speech(foot, self.noun)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.widgets: list[QWidget] = []

    def tearDown(self):
        for widget in self.widgets:
            widget.deleteLater()

    def keep[T: QWidget](self, widget: T) -> T:
        self.widgets.append(widget)
        return widget

    def dialog(self) -> SoundChangesPage:
        return self.keep(SoundChangesPage(self.project, self.daughter))

class TestTypingCategoryChanges(CategoryChangesUITestCase):
    def test_adding_one_from_the_notation_box(self):
        dialog = self.dialog()
        dialog.notation_input.setText("+Value Number: dual (DU)")
        self.assertTrue(dialog.error.isHidden())
        dialog.name_input.setText("Value innovation")
        dialog.add_button.click()
        [change] = self.descents.changes(self.link)
        assert isinstance(change, CategoryChange)
        self.assertEqual((change.kind, change.name), (ChangeKind.VALUE, "Value innovation"))
        self.assertEqual(dialog.list.item(0).text(), "+Value Number: dual (DU)   Value innovation")  # pyright: ignore[reportOptionalMemberAccess]
        # It's picked, so it can be saved, but it has no Scope to pick.
        self.assertIs(dialog.selected, change)
        self.assertTrue(dialog.save_button.isEnabled())
        self.assertFalse(dialog.scope_button.isEnabled())
        self.assertIn("whole Grammar", dialog.scope_label.text())
        dialog.notation_input.setText("+Value Number: trial")
        dialog.save_button.click()
        self.assertEqual(change.notation, "+Value Number: trial")

    def test_bad_category_notation_is_reported_as_you_type(self):
        dialog = self.dialog()
        dialog.notation_input.setText("-Value Number: dual")
        self.assertFalse(dialog.error.isHidden())
        self.assertIn("no Value called dual", dialog.error.text())

    def test_a_change_keeps_its_kind(self):
        dialog = self.dialog()
        dialog.notation_input.setText("-Category Number")
        dialog.add_button.click()
        dialog.notation_input.setText("t > d")
        dialog.save_button.click()
        self.assertIn("keeps its kind", dialog.error.text())
        self.assertEqual(self.descents.changes(self.link)[0].notation, "-Category Number")

    def test_preview_shows_the_grammar_before_and_after(self):
        dialog = self.dialog()
        dialog.notation_input.setText("-Value Number: plural")
        with mock.patch.object(GrammarPreviewDialog, "exec") as shown:
            dialog.preview()
        shown.assert_called_once()
        self.assertTrue(dialog.error.isHidden())

class TestBuilder(CategoryChangesUITestCase):
    def builder(self, notation: str="", index=None) -> CategoryChangeBuilder:
        return self.keep(CategoryChangeBuilder(self.project, self.link, index, notation))

    def test_it_builds_each_kind(self):
        builder = self.builder()
        builder.pick_operation(ChangeKind.VALUE, False)
        builder.name_input.setText("dual")
        builder.abbreviation_input.setText("DU")
        self.assertEqual(builder.notation(), "+Value Number: dual (DU)")
        self.assertEqual(builder.problem(), "")
        builder.pick_operation(ChangeKind.VALUE, True)
        builder.value.setCurrentText("plural")
        self.assertEqual(builder.notation(), "-Value Number: plural")
        builder.pick_operation(ChangeKind.CATEGORY, True)
        self.assertEqual(builder.notation(), "-Category Number")
        builder.pick_operation(ChangeKind.CATEGORY, False)
        builder.name_input.setText("Aspect")
        builder.parts_of_speech.item(1).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        builder.values_input.setText("perfective (PFV), imperfective")
        self.assertEqual(builder.notation(), "+Category Aspect [Verb]: perfective (PFV), imperfective")

    def test_it_says_whats_wrong_and_wont_accept(self):
        builder = self.builder()
        builder.pick_operation(ChangeKind.VALUE, False)
        builder.name_input.setText("plural")
        self.assertIn("already has a Value", builder.error.text())
        self.assertFalse(builder.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled())  # pyright: ignore[reportOptionalMemberAccess]

    def test_it_starts_from_a_change(self):
        builder = self.builder("+Category Aspect [Verb]: perfective (PFV)")
        self.assertEqual((builder.kind, builder.removes), (ChangeKind.CATEGORY, False))
        self.assertEqual(builder.notation(), "+Category Aspect [Verb]: perfective (PFV)")
        builder = self.builder("-Value Number: plural")
        self.assertEqual(builder.notation(), "-Value Number: plural")

    def test_the_add_menus_category_item_adds_what_it_builds(self):
        dialog = self.dialog()

        def build(builder: CategoryChangeBuilder):
            builder.pick_operation(ChangeKind.VALUE, False)
            builder.name_input.setText("dual")
            return QDialog.DialogCode.Accepted
        with mock.patch.object(CategoryChangeBuilder, "exec", new=build):
            assert dialog.category_action is not None
            dialog.category_action.trigger()
        self.assertEqual([c.notation for c in self.descents.changes(self.link)], ["+Value Number: dual"])

class TestRecalculating(CategoryChangesUITestCase):
    def test_the_daughter_gets_the_new_value_and_its_cell(self):
        self.descents.add_category_change(self.link, "+Value Number: dual (DU)")
        self.project.recalculate(self.daughter)
        entry = next(e for e in self.daughter.lexicon if str(e.form) == "fot")
        cells = [" ".join(v.name for v in cell.values) for cell in self.daughter.grammar.paradigm(entry)]
        self.assertEqual(cells, ["singular", "plural", "dual"])

    def test_grammar_difference(self):
        before = self.descents.evolve_language(self.link).grammar
        change = self.descents.add_category_change(self.link, "-Value Number: plural")
        _, after = self.descents.preview_grammar(self.link, change, 0)
        self.assertEqual(grammar_difference(before, after.grammar),
                         "Removes the Value plural from Number. Drops 1 Inflection rule that marked it.")
        self.assertEqual(grammar_difference(before, before), "It doesn't change the Grammar here.")

class TestCatalog(CategoryChangesUITestCase):
    def test_adding_a_value_from_the_catalog(self):
        dialog = self.dialog()
        entry = next(e for e in catalog(None) if e.name == "Value innovation")
        dialog.add_from_catalog(entry)
        [change] = self.descents.changes(self.link)
        self.assertEqual((change.notation, change.name), ("+Value Number: dual (DU)", "Value innovation"))

    def test_a_template_that_cant_be_read_goes_in_the_form(self):
        dialog = self.dialog()
        entry = next(e for e in catalog(None) if e.name == "Category loss")
        dialog.add_from_catalog(entry)
        self.assertEqual(self.descents.changes(self.link), [])
        self.assertEqual(dialog.notation_input.text(), "-Category Case")
        self.assertIn("no Category called Case", dialog.error.text())

if __name__ == "__main__":
    unittest.main()
