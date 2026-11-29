# test/test_ui_fusion.py
#
# Adding and editing a Fusion in the Sound Changes dialog, and how a fused Affix shows in the Entry editor (#123).

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QApplication, QDialog

from category_change_dialog import GrammarPreviewDialog
from reanalysis import made_by_text
from fusion import FusionChange
from fusion_dialog import FusionDialog
from lexicon import AffixType, MorphemeRole
from sound_change_catalog_dialog import SoundChangeCatalogDialog
from sound_changes_dialog import SoundChangesDialog
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestFusionUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test")
        self.proto.inventory.set_symbols(["k", "a", "t", "p", "i"])
        grammar = self.proto.grammar
        verb = grammar.add_part_of_speech("Verb")
        tense = grammar.add_category("Tense", [verb])
        grammar.add_value(tense, "present")
        past = grammar.add_value(tense, "past")
        number = grammar.add_category("Number", [verb])
        grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        self.ta, self.pi, self.ki = self.affix("ta", "PST"), self.affix("pi", "PL"), self.affix("ki", "DIM", AffixType.PREFIX)
        verbs = grammar.default_inflection_class(verb)
        grammar.add_inflection_rule(verbs, [past], self.ta)
        grammar.add_inflection_rule(verbs, [plural], self.pi)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.link = self.project.descents.links_into(self.daughter)[0]
        self.dialogs: list[QDialog] = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.deleteLater()

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def changes_dialog(self) -> SoundChangesDialog:
        dialog = SoundChangesDialog(self.project, self.daughter, available=QSize(100000, 100000))
        self.dialogs.append(dialog)
        return dialog

    def fusion_dialog(self, change: FusionChange | None=None) -> FusionDialog:
        dialog = FusionDialog(self.project, self.link, change, available=QSize(100000, 100000))
        self.dialogs.append(dialog)
        return dialog

    def test_the_dialog_starts_from_affixes_used_together(self):
        dialog = self.fusion_dialog()
        self.assertEqual([dialog.pair_picker.itemText(i) for i in range(dialog.pair_picker.count())], ["-ta + -pi", "Other Affixes"])
        self.assertEqual((dialog.first, dialog.second), (self.ta, self.pi))
        self.assertEqual([dialog.first_picker.itemText(i) for i in range(dialog.first_picker.count())], ["-ta  PST", "-pi  PL", "ki-  DIM"])
        self.assertTrue(dialog.ok_button.isEnabled())
        self.assertTrue(dialog.hint.isHidden())

    def test_the_dialog_says_what_cannot_fuse(self):
        dialog = self.fusion_dialog()
        dialog.second_picker.setCurrentIndex(2)
        self.assertIn("prefix", dialog.error.text())
        self.assertFalse(dialog.ok_button.isEnabled())
        self.assertEqual(dialog.pair_picker.currentText(), "Other Affixes")
        dialog.accept()
        self.assertEqual(dialog.result(), 0)
        # The other way round is allowed, but it's pointed out.
        dialog.pick(self.pi, self.ta)
        self.assertTrue(dialog.ok_button.isEnabled())
        self.assertIn("other way round", dialog.hint.text())
        dialog.pair_picker.setCurrentIndex(0)
        self.assertEqual((dialog.first, dialog.second), (self.ta, self.pi))

    def test_adding_one_from_the_catalog(self):
        dialog = self.changes_dialog()

        def pick_fusion(catalog_dialog: SoundChangeCatalogDialog):
            catalog_dialog.pick("Fusion")
            self.assertEqual(catalog_dialog.details.text().splitlines()[:2], ["Fusion: two Affixes used together merge into one", "-ta + -pi > -tapi"])
            catalog_dialog.add_button.click()
            return catalog_dialog.result()

        def fill_in(fusion_dialog: FusionDialog):
            fusion_dialog.gloss_input.setText("PST.PL")
            fusion_dialog.ok_button.click()
            return fusion_dialog.result()

        with mock.patch.object(SoundChangeCatalogDialog, "exec", pick_fusion), mock.patch.object(FusionDialog, "exec", fill_in):
            dialog.catalog_button.click()
        [change] = self.project.descents.changes(self.link)
        assert isinstance(change, FusionChange)
        self.assertEqual((change.first, change.second, change.gloss, change.name), (self.ta, self.pi, "PST.PL", "Fusion"))
        self.assertEqual(dialog.list.item(0).text(), "-ta + -pi > -tapi   Fusion: two Affixes used together merge into one")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIs(dialog.selected, change)
        # Its notation can't be typed, and Build becomes Edit.
        self.assertTrue(dialog.notation_input.isReadOnly())
        self.assertEqual(dialog.builder_button.text(), "Edit")
        dialog.name_input.setText("Portmanteau")
        dialog.save_button.click()
        self.assertEqual(change.name, "Portmanteau")
        # It only changes the Grammar, so Preview shows the Grammar before and after it.
        shown = []
        with mock.patch.object(GrammarPreviewDialog, "exec", lambda d: shown.append(d.summary.text()) or 0):
            dialog.preview_button.click()
        self.assertEqual(len(shown), 1)
        self.assertIn("Adds 3 Inflection rules.", shown[0])
        # Picking nothing puts the form back for Sound Changes.
        dialog._refresh(None)
        self.assertFalse(dialog.notation_input.isReadOnly())
        self.assertEqual(dialog.builder_button.text(), "Build")

    def test_editing_one(self):
        change = self.project.descents.add_fusion(self.link, self.ta, self.pi)
        dialog = self.changes_dialog()
        dialog._refresh(change)

        def give_form(fusion_dialog: FusionDialog):
            self.assertEqual((fusion_dialog.first, fusion_dialog.second, fusion_dialog.ok_button.text()), (self.ta, self.pi, "Save"))
            fusion_dialog.form_input.setText("tep")
            fusion_dialog.ok_button.click()
            return fusion_dialog.result()

        with mock.patch.object(FusionDialog, "exec", give_form):
            dialog.builder_button.click()
        self.assertEqual(change.notation, "-ta + -pi > -tep")
        self.assertEqual(self.fusion_dialog(change).form_input.text(), "tep")
        # Cancelling changes nothing.
        with mock.patch.object(FusionDialog, "exec", lambda d: QDialog.DialogCode.Rejected):
            dialog._on_double_clicked(dialog.list.item(0))  # pyright: ignore[reportArgumentType]
        self.assertEqual(change.notation, "-ta + -pi > -tep")

    def test_the_fused_affix_says_where_it_came_from(self):
        change = self.project.descents.add_fusion(self.link, self.ta, self.pi)
        self.project.descents.recalculate(self.daughter)
        fused = next(e for e in self.daughter.lexicon if str(e.form) == "tapi")
        self.assertEqual(made_by_text(self.project.descents, fused), "made by Fusion from Proto-Test")
        self.assertIs(self.project.descents.made_by(fused), change)

if __name__ == '__main__':
    unittest.main()
