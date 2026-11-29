import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from unittest import mock

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QMessageBox

from concepticon import ConcepticonSenses, concept_lists
from derive_dialog import DeriveDialog
from main import App
from lexicon import AffixType, ConceptReference, ConceptSource, Form, MorphemeRole
from paradigm_table import IrregularFormDialog
from phonotactics import STRESS_MARK, ConstraintAtom, ConstraintMode, StressRule, SyllablePart
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestApp(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["p", "a"])
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def test_welcome_without_project(self):
        window = App(None)
        self.assertIs(window.root.currentWidget(), window.welcome)
        self.assertFalse(window.menu_actions["save"].isEnabled())
        window.deleteLater()

    def test_workspace_with_project(self):
        self.assertIs(self.window.root.currentWidget(), self.window.workspace)
        self.assertIs(self.window.pages.currentWidget(), self.window.overview_page)
        self.assertEqual(self.window.language_picker.currentText(), "Testish")
        self.assertTrue(self.project.is_dirty)

    def test_chart_toggles_inventory(self):
        page = self.window.phonology_page
        self.assertTrue(page.buttons["p"].isChecked())
        # Clicking a chart button adds the sound, and clicking again removes it.
        page.buttons["t"].click()
        self.assertIn("t", self.language.inventory)
        page.buttons["t"].click()
        self.assertNotIn("t", self.language.inventory)
        self.assertEqual(page.count.text(), "2")

    def test_typed_symbol(self):
        page = self.window.phonology_page
        # A mark that isn't a sound shows an error and can't be added.
        page.symbol_input.setText("ʰ")
        self.assertTrue(page.error.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertFalse(page.add_button.isEnabled())
        page.add_symbol()
        self.assertNotIn("ʰ", self.language.inventory)
        # An off-chart sound is added.
        page.symbol_input.setText("ǀ")
        page.add_symbol()
        self.assertIn("ǀ", self.language.inventory)
        self.assertEqual(page.symbol_input.text(), "")

    def test_chip_removes_phoneme(self):
        page = self.window.phonology_page
        chip = page.chips.itemAt(0).widget()
        chip.removed.emit(chip.text)
        self.assertNotIn("p", self.language.inventory)
        self.assertFalse(page.buttons["p"].isChecked())

    def test_card_opens_phonology_for_its_language(self):
        other = self.project.add_language("Other")
        self.window._update_project_view()
        self.window.overview_page.phonology_requested.emit(other)
        self.assertIs(self.window.language, other)
        self.assertIs(self.window.pages.currentWidget(), self.window.phonology_page)
        self.assertTrue(self.window.nav_buttons["phonology"].isChecked())

    def test_lexicon_inventory_change_redraws_phonology(self):
        # A Phoneme added from the Entry editor shows up on the chart without switching Language.
        self.language.inventory.add("t")
        self.window.lexicon_page.inventory_changed.emit()
        self.assertTrue(self.window.phonology_page.buttons["t"].isChecked())
        self.assertEqual(self.window.phonology_page.count.text(), "3")

    def test_dark_theme_applies(self):
        theme.mode = "dark"
        theme.apply(app)
        self.assertTrue(theme.is_dark)
        self.assertEqual(self.window.theme_button.toolTip(), "Switch to light mode")

    def test_phonotactics_page_builds_and_checks(self):
        self.window.nav_buttons["phonotactics"].click()
        page = self.window.phonotactics_page
        self.assertIs(self.window.pages.currentWidget(), page)
        card = page.structures_card
        # First, build (C)V(C) with the label buttons, then add it.
        buttons = {card.labels.itemAt(i).widget().text(): card.labels.itemAt(i).widget() for i in range(card.labels.count())}
        self.assertTrue({"C", "V", "N", "S"} <= buttons.keys())
        card.optional.setChecked(True)
        buttons["C"].click()
        card.optional.setChecked(False)
        buttons["V"].click()
        card.optional.setChecked(True)
        buttons["C"].click()
        self.assertEqual(card.notation_input.text(), "(C)V(C)")
        self.assertEqual(card.preview.parts, {SyllablePart.ONSET: ["(C)"], SyllablePart.NUCLEUS: ["V"], SyllablePart.CODA: ["(C)"]})
        card.add_button.click()
        self.assertEqual([s.notation for s in self.language.phonotactics.syllable_structures], ["(C)V(C)"])
        self.assertEqual(card.count.text(), "1")
        # Then check a Form that fits and one that doesn't.
        page.check_card.form_input.setText("papa")
        self.assertEqual(page.check_card.syllables.text(), "/pa.pa/")
        page.check_card.form_input.setText("ppa")
        self.assertIn("can't be split", page.check_card.result.text())
        # A bad structure shows an error and isn't added.
        card.notation_input.setText("CC")
        card.add_structure()
        self.assertTrue(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(len(self.language.phonotactics.syllable_structures), 1)

    def test_stress_rule_and_generated_marks(self):
        self.language.phonotactics.add_syllable_structure("CV")
        # The Phonotactics page looks at Stress again when it's shown, so the window has to be up.
        self.window.show()
        # First, turn on Stress the way you would on the Phonology page.
        self.window.phonology_page.suprasegmentals_card.stress.setChecked(True)
        self.assertTrue(self.language.suprasegmentals.stress)
        self.window.nav_buttons["phonotactics"].click()
        page = self.window.phonotactics_page
        card = page.stress_card
        self.assertNotIn("doesn't use Stress", card.note.text())
        # Then pick final stress, and check that a typed Form shows it.
        card.rule.setCurrentIndex(card.rule.findData(StressRule.FINAL))
        self.assertEqual(self.language.phonotactics.stress_rule, StressRule.FINAL)
        page.check_card.form_input.setText("papa")
        self.assertEqual(page.check_card.syllables.text(), "/paˈpa/")
        # Now generate a batch, and every Form should be marked on its last syllable.
        generator = page.generator_card
        generator.count.setValue(1)
        generator.minimum.setValue(2)
        generator.maximum.setValue(2)
        generator.seed.setText("1")
        generator.generate_button.click()
        self.assertFalse(generator.error.isVisibleTo(generator))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(generator.forms.count(), 1)
        item = generator.forms.item(0)
        self.assertEqual(item.text(), "paˈpa")
        # The Lexicon gets the plain Form, without the mark.
        generator.add_all()
        self.assertEqual([str(entry.form) for entry in self.language.lexicon], ["papa"])
        # Finally, with Stress off there are no marks.
        self.window.phonology_page.suprasegmentals_card.stress.setChecked(False)
        self.window.nav_buttons["overview"].click()
        self.window.nav_buttons["phonotactics"].click()
        self.assertIn("doesn't use Stress", card.note.text())
        page.check_card.form_input.setText("pa")
        self.assertNotIn(STRESS_MARK, page.check_card.syllables.text())

    def test_tone_and_length_marks(self):
        self.window.show()
        # First, turn on Length and list some tones, the way you would on the Phonology page.
        settings = self.window.phonology_page.suprasegmentals_card
        settings.length.setChecked(True)
        settings.tones.setText("˥, ˩")
        settings.save_tones()
        self.assertEqual(self.language.suprasegmentals.tones, ["˥", "˩"])
        self.window.nav_buttons["phonotactics"].click()
        page = self.window.phonotactics_page
        card = page.structures_card
        self.assertTrue(card.length_box.isEnabled())
        # Then build CV and allow Length on its V.
        card.notation_input.setText("CV")
        boxes = [card.length_checks.itemAt(i).widget() for i in range(card.length_checks.count())]
        self.assertEqual([box.text() for box in boxes], ["C Onset", "V Nucleus"])
        boxes[1].setChecked(True)
        card.add_button.click()
        structure = self.language.phonotactics.syllable_structures[0]
        self.assertEqual(structure.long_positions, {1})
        self.assertIn("Length: V", card.list.item(0).text())
        # The Form check shows Length and flags it where it isn't allowed.
        page.check_card.form_input.setText("paː")
        self.assertEqual(page.check_card.syllables.text(), "/paː/")
        self.assertNotIn("doesn't allow Length", page.check_card.result.text())
        page.check_card.form_input.setText("pːa")
        self.assertIn("doesn't allow Length", page.check_card.result.text())
        # Now generate a batch, and every syllable should end in a tone letter.
        generator = page.generator_card
        generator.count.setValue(3)
        generator.minimum.setValue(2)
        generator.maximum.setValue(2)
        generator.seed.setText("1")
        generator.generate_button.click()
        self.assertFalse(generator.error.isVisibleTo(generator))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(generator.forms.count(), 3)
        for i in range(generator.forms.count()):
            for syllable in generator.forms.item(i).text().split("."):
                self.assertIn(syllable[-1], "˥˩")
        # The Lexicon gets the Forms with their ː, but without tone marks.
        generator.add_all()
        for entry in self.language.lexicon:
            self.assertNotIn("˥", str(entry.form))
            self.assertNotIn("˩", str(entry.form))
            self.assertEqual(self.language.phonotactics.check(entry.form), [])

    def test_class_label_from_classes_card(self):
        card = self.window.phonology_page.classes_card
        stop = self.language.get_class("Stop")
        card.selected = stop
        card.refresh()
        card.label_input.setText("P")
        card.rename()
        self.assertEqual(stop.label, "P")
        # A label that's taken leaves both the name and label as they were.
        card.name_input.setText("Plosive")
        card.label_input.setText("V")
        card.rename()
        self.assertEqual((stop.name, stop.label), ("Stop", "P"))
        self.assertTrue(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.

    def test_lexicon_shows_morphemes_and_warns_before_removing_one(self):
        lexicon = self.language.lexicon
        root = lexicon.add("pa", ["fish"])
        suffix = lexicon.add("a", ["PL"])
        lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        word = lexicon.add("paa", ["fishes"])
        lexicon.set_morphemes(word, [root, suffix])
        self.window.nav_buttons["lexicon"].click()
        page = self.window.lexicon_page
        page.refresh(self.project, self.language)
        texts = [page.lexicon_list.item(row).text() for row in range(page.lexicon_list.count())]
        self.assertIn("(Root)", texts[0])
        self.assertIn("(Suffix: -a)", texts[1])
        self.assertIn("= pa + -a", texts[2])
        # Removing the Root warns that a word is built from it, then takes it out of that word.
        page.lexicon_list.setCurrentRow(0)
        with mock.patch("lexicon_page.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes) as question:
            page.remove_entry()
        self.assertIn("/paa/", question.call_args.args[2])
        self.assertNotIn(root, lexicon)
        self.assertEqual(lexicon.morphemes_of(word), [suffix])

    def test_seeding_links_concepts_the_lexicon_shows_by_name(self):
        # A new user hasn't downloaded the Concepticon table, but the seeded Entries still show what they link to.
        with tempfile.TemporaryDirectory() as folder:
            page = self.window.lexicon_page
            page.concepts = ConcepticonSenses(Path(folder) / "concepticon.tsv")
            # Baroni's list has TABLE twice, as "desk" and "table", which used to count as already linked.
            pick = lambda parent, title, text, names, *args: (next(name for name in names if name.startswith("Concrete Nouns")), True)
            # The File menu seeds through the Lexicon page, and opens it.
            with mock.patch("lexicon_page.QInputDialog.getItem", side_effect=pick), mock.patch("lexicon_page.QMessageBox.information") as information:
                self.window.menu_actions["seed"].trigger()
            self.assertIs(self.window.pages.currentWidget(), page)
            message = information.call_args.args[2]
            self.assertTrue(message.startswith("Added 148 Entries from Concrete Nouns 200."))
            self.assertNotIn("Skipped", message)
            self.assertIn("1 concept is in the list twice", message)
            texts = {page.lexicon_list.item(row).text(): page.lexicon_list.item(row).toolTip() for row in range(page.lexicon_list.count())}
            self.assertEqual(len(texts), 148)
            self.assertEqual(texts["(no Form yet)  alligator  ⇢ ALLIGATOR"], "Concept Reference: ALLIGATOR (concepticon:1581)")
            self.assertIn("(no Form yet)  desk; table  ⇢ TABLE", texts)
            # A concept that isn't in any list says why it only shows the ID, and Polysemy numbers each link.
            lexicon = self.language.lexicon
            entry = lexicon.add("pa", ["water"])
            lexicon.add_definition(entry, ["boiled water"])
            lexicon.set_concept_reference(entry, entry.definitions[1], ConceptReference(ConceptSource.CONCEPTICON, "3362"))
            page.unfinished_filter.setChecked(False)
            item = next(page.lexicon_list.item(row) for row in range(page.lexicon_list.count()) if "/pa/" in page.lexicon_list.item(row).text())
            self.assertIn("1. water  2. boiled water  ⇢ concepticon:3362", item.text())
            self.assertIn("Definition 2's Concept Reference: concepticon:3362. Concepticon isn't downloaded, so only the ID is shown.", item.toolTip())

    def test_seed_button_on_the_lexicon_page_links_every_definition(self):
        # The whole flow from the Lexicon page: seed the Swadesh 100 without the Concepticon table, then check the page and the editor.
        concept_list = next(c for c in concept_lists() if c.id == "Swadesh-1955-100")
        with tempfile.TemporaryDirectory() as folder:
            self.window.nav_buttons["lexicon"].click()
            page = self.window.lexicon_page
            page.concepts = ConcepticonSenses(Path(folder) / "concepticon.tsv")
            self.assertEqual((page.seed_button.text(), page.seed_button.accessibleName()), ("Seed…", "Seed from Concept List…"))
            self.assertTrue(page.seed_button.toolTip().startswith("Seed from Concept List"))
            # Cancelling the list picker adds nothing.
            with mock.patch("lexicon_page.QInputDialog.getItem", return_value=("", False)), mock.patch("lexicon_page.QMessageBox.information") as information:
                page.seed_button.click()
            self.assertEqual((len(self.language.lexicon), information.called), (0, False))
            pick = lambda parent, title, text, names, *args: (next(name for name in names if name.startswith("Swadesh 100")), True)
            with mock.patch("lexicon_page.QInputDialog.getItem", side_effect=pick) as get_item, mock.patch("lexicon_page.QMessageBox.information") as information:
                page.seed_button.click()
            self.assertIn("Testish", get_item.call_args.args[2])
            self.assertTrue(information.call_args.args[2].startswith("Added 100 Entries from Swadesh 100 (1955)."))
            self.assertTrue(page.unfinished_filter.isChecked())
            # Every Entry on the page names the concept its Definition links to.
            self.assertEqual([page.lexicon_list.item(row).text() for row in range(page.lexicon_list.count())],
                             [f"(no Form yet)  {concept.seed_gloss}  ⇢ {concept.gloss}" for concept in concept_list])
            # And the Entry editor shows the same concept on each one's Definition, with its definition and ID.
            shown = []
            with mock.patch("lexicon_page.EntryEditor.exec", new=lambda editor: shown.append(editor.reference_label.text()) or 0):
                for row in range(page.lexicon_list.count()):
                    page.lexicon_list.setCurrentRow(row)
                    page.edit_entry()
            self.assertEqual(shown, [f"{concept.gloss}: {concept.definition}\nconcepticon:{concept.id}" for concept in concept_list])
            # Seeding again from the button finds them all linked.
            with mock.patch("lexicon_page.QInputDialog.getItem", side_effect=pick), mock.patch("lexicon_page.QMessageBox.information") as information:
                page.seed_button.click()
            self.assertTrue(information.call_args.args[2].startswith("Every concept in Swadesh 100 (1955) is already linked"))
            self.assertEqual(len(self.language.lexicon), 100)

    def test_lexicon_lists_entries_that_break_the_phonotactics(self):
        self.language.inventory.set_symbols(["p", "t", "a"])
        self.language.phonotactics.add_syllable_structure("CV(C)")
        self.language.lexicon.add(Form.parse("pa"), ["fish"])
        broken = self.language.lexicon.add(Form.parse("pat"), ["bird"])
        self.window.nav_buttons["lexicon"].click()
        page = self.window.lexicon_page
        page.breaking_filter.setChecked(True)
        self.assertEqual(page.lexicon_list.count(), 0)
        # First, ban stops in the Coda from the Phonotactics page, and the Lexicon picks it up.
        constraints = self.window.phonotactics_page.constraints_card
        constraints.add_atom("S", True)
        constraints.part.setCurrentIndex(constraints.part.findData(SyllablePart.CODA))
        constraints.add_constraint()
        self.assertEqual(page.lexicon_list.count(), 1)
        item = page.lexicon_list.item(0)
        self.assertIn("/pat/", item.text())
        self.assertIn("⚠", item.text())
        self.assertIn("syllable 1", item.toolTip())
        # Then open it in the Entry editor, without showing the dialog.
        page.lexicon_list.setCurrentItem(item)
        with mock.patch("lexicon_page.EntryEditor") as editor:
            editor.return_value.added_phonemes = []
            page.edit_entry()
        self.assertIs(editor.call_args.args[1], broken)
        # Finally, removing the constraint clears the list again.
        constraints.list.setCurrentRow(0)
        constraints.remove_constraint()
        self.assertEqual(page.lexicon_list.count(), 0)

    def test_switch_a_constraint_off_from_the_card(self):
        self.language.inventory.set_symbols(["p", "t", "a"])
        self.language.phonotactics.add_syllable_structure("CV(C)")
        self.language.lexicon.add(Form.parse("pat"), ["bird"])
        self.project.save(os.path.join(self.temp_dir(), "test.wwproj"))
        self.window.nav_buttons["lexicon"].click()
        lexicon = self.window.lexicon_page
        lexicon.breaking_filter.setChecked(True)
        phonotactics_page = self.window.phonotactics_page
        changes = []
        phonotactics_page.rules_changed.connect(lambda: changes.append(True))
        # First, ban stops in the Coda, which starts on.
        constraints = phonotactics_page.constraints_card
        constraints.add_atom("S", True)
        constraints.part.setCurrentIndex(constraints.part.findData(SyllablePart.CODA))
        constraints.add_constraint()
        constraint = self.language.phonotactics.constraints[0]
        item = constraints.list.item(0)
        assert item is not None
        self.assertEqual(item.checkState(), Qt.CheckState.Checked)
        self.assertNotIn("(off)", item.text())
        self.assertEqual(lexicon.lexicon_list.count(), 1)
        check = phonotactics_page.check_card
        check.form_input.setText("pat")
        check.check()
        self.assertIn("breaks", check.result.text())
        # Now untick it. It stays listed, greyed out, and the Form passes.
        changes.clear()
        item.setCheckState(Qt.CheckState.Unchecked)
        self.assertFalse(constraint.enabled)
        self.assertEqual(constraints.list.count(), 1)
        self.assertIn("(off)", constraints.list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(changes, [True])
        self.assertTrue(self.project.is_dirty)
        self.assertEqual(self.language.phonotactics.check("pat"), [])
        self.assertEqual(check.result.text(), "Fits the Phonotactics.")
        self.assertEqual(lexicon.lexicon_list.count(), 0)
        # Then tick it again, and it's back on.
        constraints.list.item(0).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertTrue(constraint.enabled)
        self.assertEqual(lexicon.lexicon_list.count(), 1)

    def test_add_a_place_match_from_the_card(self):
        self.language.inventory.set_symbols(["p", "t", "m", "n", "a"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        self.window.nav_buttons["phonotactics"].click()
        page = self.window.phonotactics_page
        constraints = page.constraints_card
        # The match row only shows once you pick that mode.
        self.assertFalse(constraints.match_box.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        constraints.mode.setCurrentIndex(constraints.mode.findData(ConstraintMode.MATCH))
        self.assertTrue(constraints.match_box.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(constraints.across.text(), "In the next syllable")
        # First, a match needs exactly one first spot.
        constraints.add_constraint()
        self.assertTrue(constraints.error.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(self.language.phonotactics.constraints, [])
        # Now add a Coda Nasal that matches the place of the next Onset.
        constraints.add_atom("N", True)
        constraints.part.setCurrentIndex(constraints.part.findData(SyllablePart.CODA))
        self.assertEqual(constraints.target_part.currentData(), SyllablePart.ONSET)
        self.assertEqual(constraints.target.currentText(), "Any Phoneme")
        constraints.add_constraint()
        self.assertFalse(constraints.error.isVisibleTo(constraints))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(constraints.list.item(0).text(), "Coda Nasal matches place of next Onset")  # pyright: ignore[reportOptionalMemberAccess]
        # Then the Form check flags /anpa/ and passes /ampa/.
        check = page.check_card
        check.form_input.setText("anpa")
        check.check()
        self.assertIn("Coda Nasal matches place of next Onset, in syllable 1, /an/", check.result.text())
        check.form_input.setText("ampa")
        check.check()
        self.assertEqual(check.result.text(), "Fits the Phonotactics.")
        # A target from the list goes on the rule too.
        constraints.add_atom("m", False)
        constraints.target.setCurrentIndex(constraints.target.findText("Stop"))
        constraints.add_constraint()
        self.assertEqual(constraints.list.item(1).text(), "Coda m matches place of Stop in next Onset")  # pyright: ignore[reportOptionalMemberAccess]
        # Finally, removing it takes it out of the list.
        constraints.list.setCurrentRow(0)
        constraints.remove_constraint()
        self.assertEqual(len(self.language.phonotactics.constraints), 1)
        self.assertEqual(self.language.phonotactics.check("anpa"), [])

    def test_grammar_page_manages_parts_of_speech(self):
        self.window.nav_buttons["grammar"].click()
        self.assertIs(self.window.pages.currentWidget(), self.window.grammar_page)
        card = self.window.grammar_page.parts_of_speech_card
        grammar = self.language.grammar
        # First, add two Parts of Speech, and a blank one shows an error.
        card.add_part_of_speech()
        self.assertTrue(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        for name in ("noun", "verb"):
            card.name_input.setText(name)
            card.add_part_of_speech()
        self.assertFalse(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual([p.name for p in grammar.parts_of_speech], ["noun", "verb"])
        self.assertEqual(card.count.text(), "2")
        # Now rename the picked one.
        card.list.setCurrentRow(1)
        self.assertEqual(card.name_input.text(), "verb")
        card.name_input.setText("action")
        card.rename_part_of_speech()
        self.assertEqual(grammar.parts_of_speech[1].name, "action")
        # The Lexicon can filter by them, and shows each Entry's.
        noun = grammar.parts_of_speech[0]
        dog = self.language.lexicon.add("pa", ["dog"])
        self.language.lexicon.add("apa", ["run"])
        grammar.set_part_of_speech(dog, noun)
        lexicon = self.window.lexicon_page
        lexicon.refresh(self.project, self.language)
        lexicon.part_of_speech_filter.setCurrentIndex(lexicon.part_of_speech_filter.findData(noun.id))
        self.assertEqual(lexicon.lexicon_list.count(), 1)
        self.assertIn("(noun)", lexicon.lexicon_list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]
        # Finally, removing one that an Entry has asks first, then clears it.
        card.refresh()
        card.list.setCurrentRow(0)
        with mock.patch("grammar_page.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            card.remove_part_of_speech()
        self.assertEqual([p.name for p in grammar.parts_of_speech], ["action"])
        self.assertIsNone(dog.part_of_speech_id)
        # The Lexicon filter falls back to any, so both Entries show again.
        self.assertEqual(lexicon.part_of_speech_filter.currentData(), None)
        self.assertEqual(lexicon.lexicon_list.count(), 2)

    def test_grammar_page_manages_categories(self):
        self.window.nav_buttons["grammar"].click()
        page = self.window.grammar_page
        card = page.categories_card
        grammar = self.language.grammar
        # First, a Part of Speech added on the page shows up to link to.
        page.parts_of_speech_card.name_input.setText("verb")
        page.parts_of_speech_card.add_part_of_speech()
        verb = grammar.parts_of_speech[0]
        # Now add two Categories, which picks each new one.
        for name in ("number", "tense"):
            card.name_input.setText(name)
            card.add_category()
        self.assertEqual([c.name for c in grammar.categories], ["number", "tense"])
        self.assertEqual(card.count.text(), "2")
        tense = grammar.categories[1]
        self.assertIs(card.picked(), tense)
        self.assertEqual(card.parts_list.count(), 1)
        # Then tick verb, and give it Values, which get their Leipzig abbreviations.
        card.parts_list.item(0).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(grammar.categories_for(verb), [tense])
        for name in ("past", "present"):
            card.value_input.setText(name)
            card.add_value()
        card.value_input.setText("remote past")
        card.abbreviation_input.setText("REM")
        card.add_value()
        self.assertEqual([(v.name, v.abbreviation) for v in tense.values], [("past", "PST"), ("present", "PRS"), ("remote past", "REM")])
        card.value_input.setText("Past")
        card.add_value()
        self.assertTrue(card.value_error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        # Edit one's abbreviation, and move it to the top.
        card.values_list.setCurrentRow(1)
        self.assertEqual(card.abbreviation_input.text(), "PRS")
        card.abbreviation_input.setText("NPST")
        card.save_value()
        card.move_value(-1)
        self.assertEqual([(v.name, v.abbreviation) for v in tense.values], [("present", "NPST"), ("past", "PST"), ("remote past", "REM")])
        # Move the Category up too.
        card.move_category(-1)
        self.assertEqual([c.name for c in grammar.categories], ["tense", "number"])
        self.assertIs(card.picked(), tense)
        # Finally, removing one with Values asks first.
        with mock.patch("grammar_page.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            card.remove_category()
        self.assertEqual([c.name for c in grammar.categories], ["number"])

    def test_inflection_rules_card_and_paradigm_table(self):
        # First, set up nouns with number, an Entry, and a plural suffix.
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        singular = grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        house = lexicon.add("pa", ["house"])
        grammar.set_part_of_speech(house, noun)
        suffix = lexicon.add("a", ["PL"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        # Now pick the Entry on the Lexicon page, so its Paradigm shows with the bare Form in both cells.
        self.window.nav_buttons["lexicon"].click()
        lexicon_page = self.window.lexicon_page
        lexicon_page.refresh(self.project, self.language)
        lexicon_page.lexicon_list.setCurrentRow(0)
        table = lexicon_page.paradigm_table
        self.assertTrue(lexicon_page.paradigm_card.isVisibleTo(lexicon_page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual([table.horizontalHeaderItem(c).text() for c in range(table.columnCount())], ["singular", "plural"])  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(table.item(0, 1).text(), "/pa/")  # pyright: ignore[reportOptionalMemberAccess]
        # Then add a rule on the Grammar page that marks plural with the suffix.
        self.window.nav_buttons["grammar"].click()
        card = self.window.grammar_page.rules_card
        # The window isn't shown, so the page's showEvent doesn't refresh it for us.
        card.refresh()
        self.assertEqual(card.part_of_speech_picker.currentData(), noun.id)
        self.assertEqual(card.affix_picker.currentData(), suffix.id)
        card.add_rule()
        self.assertTrue(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        card.values_list.item(1).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        card.add_rule()
        rules = grammar.default_inflection_class(noun).rules
        self.assertEqual([(r.value_ids, r.affix_id) for r in rules], [((plural.id,), suffix.id)])
        self.assertEqual(card.count.text(), "1")
        # The Lexicon page's table shows the new Form straight away, with the same Entry still picked.
        self.assertIs(lexicon_page._picked_entry(), house)
        self.assertEqual(table.item(0, 0).text(), "/pa/")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(table.item(0, 1).text(), "/paa/")  # pyright: ignore[reportOptionalMemberAccess]
        # Editing the rule to mark singular instead moves the suffix over.
        card.values_list.item(0).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        card.values_list.item(1).setCheckState(Qt.CheckState.Unchecked)  # pyright: ignore[reportOptionalMemberAccess]
        card.save_rule()
        self.assertEqual(rules[0].value_ids, (singular.id,))
        self.assertEqual(table.item(0, 0).text(), "/paa/")  # pyright: ignore[reportOptionalMemberAccess]
        # Finally, removing it puts the bare Form back.
        card.remove_rule()
        self.assertEqual(grammar.default_inflection_class(noun).rules, ())
        self.assertEqual(table.item(0, 0).text(), "/pa/")  # pyright: ignore[reportOptionalMemberAccess]

    def test_derivation_rules_card_and_derive(self):
        # First, set up a Root adjective and a suffix Affix.
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        adjective = grammar.add_part_of_speech("adjective")
        noun = grammar.add_part_of_speech("noun")
        big = lexicon.add("pa", ["big"])
        lexicon.set_morpheme_role(big, MorphemeRole.ROOT)
        grammar.set_part_of_speech(big, adjective)
        suffix = lexicon.add("ap", ["NMLZ"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        # Now add an adjective to noun rule on the Grammar page.
        self.window.nav_buttons["grammar"].click()
        card = self.window.grammar_page.derivation_card
        card.refresh()
        card.source_picker.setCurrentIndex(card.source_picker.findData(adjective.id))
        card.target_picker.setCurrentIndex(card.target_picker.findData(noun.id))
        self.assertEqual(card.affix_picker.currentData(), suffix.id)
        card.add_rule()
        self.assertEqual(len(grammar.derivation_rules), 1)
        rule = grammar.derivation_rules[0]
        self.assertIs(grammar.target_of(rule), noun)
        self.assertEqual(card.count.text(), "1")
        # Then derive from the adjective on the Lexicon page.
        self.window.nav_buttons["lexicon"].click()
        page = self.window.lexicon_page
        page.refresh(self.project, self.language)
        page.lexicon_list.setCurrentRow(0)
        self.assertIs(page._picked_entry(), big)
        self.assertTrue(page.derive_button.isEnabled())

        test = self

        class FakeDeriveDialog(DeriveDialog):
            def exec(self):
                # The dialog shows the new Form and its breakdown before it's made.
                test.assertIn("/paap/", self.preview.text())
                test.assertIn("pa + -ap", self.preview.text())
                self.glosses_input.setText("bigness")
                self.accept()
                return self.result()
        with mock.patch("lexicon_page.DeriveDialog", FakeDeriveDialog):
            page.derive_entry()
        # The new Entry is picked, and says where it came from.
        derived = page._picked_entry()
        assert derived is not None
        self.assertIsNot(derived, big)
        self.assertEqual(derived.glosses, ("bigness",))
        self.assertIs(grammar.derived_from(derived), big)
        self.assertIn("Derived from /pa/", page.derivation_label.text())
        self.assertTrue(page.source_button.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        # Show Source jumps back, and the source lists what came from it.
        page.show_source()
        self.assertIs(page._picked_entry(), big)
        self.assertIn("Derived into /paap/", page.derivation_label.text())
        self.assertFalse(page.source_button.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.

    def test_paradigm_table_irregular_forms(self):
        # First, set up nouns with number, a plural suffix, and two Roots.
        # The Forms all fit (C)V(C) syllables, so none of the cells get a Phonotactics warning over the irregular highlight.
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        suffix = lexicon.add("a", ["PL"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [plural], suffix)
        house = lexicon.add("pa", ["house"])
        grammar.set_part_of_speech(house, noun)
        other = lexicon.add("ap", ["home"])
        lexicon.set_morpheme_role(other, MorphemeRole.ROOT)
        # Now pick the house Entry, whose plural is regular.
        self.window.nav_buttons["lexicon"].click()
        lexicon_page = self.window.lexicon_page
        lexicon_page.refresh(self.project, self.language)
        row = next(r for r in range(lexicon_page.lexicon_list.count())
                   if lexicon_page.lexicon_list.item(r).data(Qt.ItemDataRole.UserRole) == house.id)  # pyright: ignore[reportOptionalMemberAccess]
        lexicon_page.lexicon_list.setCurrentRow(row)
        table = lexicon_page.paradigm_table
        self.assertEqual(table.item(0, 1).text(), "/paa/")  # pyright: ignore[reportOptionalMemberAccess]
        regular_background = table.item(0, 1).background().color()  # pyright: ignore[reportOptionalMemberAccess]

        # Then edit the plural cell, type an empty Form, which is refused, then a real one as Suppletion.
        def fill(dialog: IrregularFormDialog):
            self.assertEqual(dialog.root_picker.count(), 1)
            self.assertFalse(dialog.clear_button.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
            dialog.save()
            self.assertTrue(dialog.error.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
            dialog.form_input.setText("pap")
            dialog.suppletion_box.setChecked(True)
            dialog.save()
            return dialog.result()
        with mock.patch.object(IrregularFormDialog, "exec", new=fill):
            table.edit_cell(0, 1)
        cell = grammar.paradigm(house)[[plural]]
        self.assertEqual(str(cell.form), "pap")
        self.assertEqual(cell.suppletion_root_id, other.id)
        # The table shows it straight away, highlighted with the theme's soft accent.
        item = table.item(0, 1)
        assert item is not None
        self.assertEqual(item.text(), "/pap/")
        self.assertEqual(item.background().color().name(), theme.color("accent_soft"))
        self.assertNotEqual(item.background().color(), regular_background)
        self.assertIn("Suppletion from /ap/", item.toolTip())
        self.assertIn("/paa/", item.toolTip())

        # Editing it again shows the Clear button, which brings back the regular form.
        def clear(dialog: IrregularFormDialog):
            self.assertTrue(dialog.clear_button.isVisibleTo(dialog))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
            self.assertEqual(dialog.form_input.text(), "pap")
            self.assertTrue(dialog.suppletion_box.isChecked())
            dialog.clear()
            return dialog.result()
        with mock.patch.object(IrregularFormDialog, "exec", new=clear):
            table.edit_cell(0, 1)
        self.assertEqual(table.item(0, 1).text(), "/paa/")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(grammar.irregular_forms, [])
        # Clearing from the menu works the same, for a hand-made one.
        grammar.set_irregular_form(house, [plural], "pe")
        lexicon_page._update_paradigm()
        self.assertEqual(table.item(0, 1).text(), "/pe/")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIn("made by hand", table.item(0, 1).toolTip())  # pyright: ignore[reportOptionalMemberAccess]
        table.clear_cell(0, 1)
        self.assertEqual(table.item(0, 1).text(), "/paa/")  # pyright: ignore[reportOptionalMemberAccess]

    def test_grammar_page_manages_inflection_classes(self):
        grammar = self.language.grammar
        verb = grammar.add_part_of_speech("verb")
        sing = self.language.lexicon.add("pa", ["sing"])
        grammar.set_part_of_speech(sing, verb)
        self.window.nav_buttons["grammar"].click()
        page = self.window.grammar_page
        card = page.classes_card
        rules_card = page.rules_card
        # The window isn't shown, so the page's showEvent doesn't refresh it for us.
        card.refresh()
        rules_card.refresh()
        self.assertEqual(card.list.count(), 1)
        # First, add a strong Class, which shows up in the rules card's Class picker too.
        card.name_input.setText("strong")
        card.add_class()
        strong = grammar.find_inflection_class(verb, "strong")
        assert strong is not None
        self.assertEqual(card.count.text(), "2")
        self.assertEqual(rules_card.class_picker.count(), 2)
        # Picking it shows its rules on the rules card.
        card.list.setCurrentRow(1)
        self.assertIs(rules_card.inflection_class(), strong)
        # Then rename it, and say a name can't be used twice.
        card.name_input.setText("irregular")
        card.rename_class()
        self.assertEqual(strong.name, "irregular")
        card.name_input.setText("default")
        card.rename_class()
        self.assertTrue(card.error.isVisibleTo(card))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        # The default can't be removed.
        card.list.setCurrentRow(0)
        self.assertFalse(card.remove_button.isEnabled())
        # Finally, removing the other one asks first, and moves its Entry back to the default.
        grammar.set_inflection_class(sing, strong)
        card.list.setCurrentRow(1)
        with mock.patch("grammar_page.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            card.remove_class()
        self.assertEqual(grammar.inflection_classes_for(verb), [grammar.default_inflection_class(verb)])
        self.assertIs(grammar.inflection_class_of(sing), grammar.default_inflection_class(verb))
        self.assertEqual(rules_card.class_picker.count(), 1)

    def test_lexicon_filters_by_inflection_class(self):
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        verb = grammar.add_part_of_speech("verb")
        strong = grammar.add_inflection_class(verb, "strong")
        walk = lexicon.add("pa", ["walk"])
        sing = lexicon.add("apa", ["sing"])
        lexicon.add("papa", ["house"])
        grammar.set_part_of_speech(walk, verb)
        grammar.set_part_of_speech(sing, verb)
        grammar.set_inflection_class(sing, strong)
        page = self.window.lexicon_page
        page.refresh(self.project, self.language)
        class_filter = page.inflection_class_filter
        # First, the Class filter stays hidden until a Part of Speech is picked.
        self.assertFalse(class_filter.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        page.part_of_speech_filter.setCurrentIndex(page.part_of_speech_filter.findData(verb.id))
        self.assertTrue(class_filter.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual([class_filter.itemText(i) for i in range(class_filter.count())], ["Any Class", "Default", "strong"])
        self.assertEqual(page.lexicon_list.count(), 2)
        # Then each Class shows just its Entries, and the default has the ones that didn't pick one.
        class_filter.setCurrentIndex(class_filter.findData(strong.id))
        self.assertEqual(page.lexicon_list.count(), 1)
        self.assertIn("sing", page.lexicon_list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]
        class_filter.setCurrentIndex(class_filter.findData(grammar.default_inflection_class(verb).id))
        self.assertEqual(page.lexicon_list.count(), 1)
        self.assertIn("walk", page.lexicon_list.item(0).text())  # pyright: ignore[reportOptionalMemberAccess]
        # Finally, going back to any Part of Speech hides it and clears it.
        page.part_of_speech_filter.setCurrentIndex(0)
        self.assertFalse(class_filter.isVisibleTo(page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertEqual(page.lexicon_list.count(), 3)

    def test_paradigm_table_warns_on_cells_that_break_phonotactics(self):
        # First, make plurals end in /kt/, which (C)V(C) syllables can't hold.
        self.language.inventory.set_symbols(["p", "t", "k", "a"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        house = lexicon.add("pa", ["house"])
        grammar.set_part_of_speech(house, noun)
        suffix = lexicon.add("kt", ["PL"])
        lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [plural], suffix)
        # Now pick the Entry, and check only the plural cell gets the warning colors and the reason.
        self.window.nav_buttons["lexicon"].click()
        lexicon_page = self.window.lexicon_page
        lexicon_page.refresh(self.project, self.language)
        entry_list = lexicon_page.lexicon_list
        rows = [row for row in range(entry_list.count()) if entry_list.item(row).data(Qt.ItemDataRole.UserRole) == house.id]  # pyright: ignore[reportOptionalMemberAccess]
        entry_list.setCurrentRow(rows[0])
        table = lexicon_page.paradigm_table
        good, bad = table.item(0, 0), table.item(0, 1)
        assert good is not None and bad is not None
        self.assertEqual(bad.text(), "/pakt/")
        self.assertEqual(bad.background().color().name(), theme.color("warning_soft"))
        self.assertEqual(bad.foreground().color().name(), theme.color("warning"))
        self.assertIn("Built with", bad.toolTip())
        self.assertIn("can't be split into syllables", bad.toolTip())
        self.assertNotIn("can't be split", good.toolTip())
        self.assertNotEqual(good.background().color().name(), theme.color("warning_soft"))
        # An Irregular Form gets checked too, and the table keeps checking after it changes one itself.
        grammar.set_irregular_form(house, [plural], "pa")
        lexicon_page._update_paradigm()
        bad = table.item(0, 1)
        assert bad is not None
        self.assertNotIn("can't be split", bad.toolTip())
        table.clear_cell(0, 1)
        bad = table.item(0, 1)
        assert bad is not None
        self.assertEqual(bad.text(), "/pakt/")
        self.assertIn("can't be split into syllables", bad.toolTip())

    def test_paradigm_table_irregular_cell_with_a_warning(self):
        # First, set up a plural whose Irregular Form, /pakt/, can't fit (C)V(C) syllables.
        self.language.inventory.set_symbols(["p", "t", "k", "a"])
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        house = lexicon.add("pa", ["house"])
        grammar.set_part_of_speech(house, noun)
        grammar.set_irregular_form(house, [plural], "pakt")
        # Now pick the Entry.
        self.window.nav_buttons["lexicon"].click()
        lexicon_page = self.window.lexicon_page
        lexicon_page.refresh(self.project, self.language)
        entry_list = lexicon_page.lexicon_list
        rows = [row for row in range(entry_list.count()) if entry_list.item(row).data(Qt.ItemDataRole.UserRole) == house.id]  # pyright: ignore[reportOptionalMemberAccess]
        entry_list.setCurrentRow(rows[0])
        table = lexicon_page.paradigm_table
        self.assertFalse(table.notice.isVisibleTo(lexicon_page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        # The irregular cell keeps its highlight and gets the warning icon, and its tooltip says both things.
        bad = table.item(0, 1)
        assert bad is not None
        self.assertEqual(bad.text(), "/pakt/")
        self.assertEqual(bad.background().color().name(), theme.color("accent_soft"))
        self.assertEqual(bad.foreground().color().name(), theme.color("accent"))
        self.assertTrue(bad.font().italic())
        self.assertFalse(bad.icon().isNull())
        self.assertIn("made by hand", bad.toolTip())
        self.assertIn("can't be split into syllables", bad.toolTip())
        # The regular cell that fits has no icon.
        good = table.item(0, 0)
        assert good is not None
        self.assertTrue(good.icon().isNull())
        # Finally, it still holds up in the dark theme. setUp puts light back for the next test.
        light = theme.color("accent_soft")
        theme.mode = "dark"
        theme.apply(app)
        bad = table.item(0, 1)
        assert bad is not None
        self.assertEqual(bad.background().color().name(), theme.color("accent_soft"))
        self.assertNotEqual(bad.background().color().name(), light)
        self.assertFalse(bad.icon().isNull())

    def test_paradigm_table_shows_one_notice_without_syllable_structures(self):
        # First, a Language with no Syllable Structures, so every Form breaks the Phonotactics.
        self.language.inventory.set_symbols(["p", "a"])
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        noun = grammar.add_part_of_speech("noun")
        number = grammar.add_category("number", [noun])
        grammar.add_value(number, "singular")
        plural = grammar.add_value(number, "plural")
        house = lexicon.add("pa", ["house"])
        grammar.set_part_of_speech(house, noun)
        grammar.set_irregular_form(house, [plural], "pap")
        self.assertTrue(self.language.paradigm(house)[[plural]].violations)
        # Now pick the Entry, and the table shows the notice instead of warning every cell.
        self.window.nav_buttons["lexicon"].click()
        lexicon_page = self.window.lexicon_page
        lexicon_page.refresh(self.project, self.language)
        entry_list = lexicon_page.lexicon_list
        rows = [row for row in range(entry_list.count()) if entry_list.item(row).data(Qt.ItemDataRole.UserRole) == house.id]  # pyright: ignore[reportOptionalMemberAccess]
        entry_list.setCurrentRow(rows[0])
        table = lexicon_page.paradigm_table
        self.assertTrue(table.notice.isVisibleTo(lexicon_page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.
        self.assertIn("Syllable Structures", table.notice.text.text())
        regular, irregular = table.item(0, 0), table.item(0, 1)
        assert regular is not None and irregular is not None
        self.assertNotEqual(regular.background().color().name(), theme.color("warning_soft"))
        self.assertTrue(regular.icon().isNull())
        self.assertNotIn("can't be split", regular.toolTip())
        # The irregular cell still stands out, without a warning.
        self.assertEqual(irregular.background().color().name(), theme.color("accent_soft"))
        self.assertTrue(irregular.icon().isNull())
        # The Lexicon's filter still lists the Entry as breaking the Phonotactics.
        lexicon_page.breaking_filter.setChecked(True)
        self.assertEqual(entry_list.count(), 1)
        self.assertIn("can't be split into syllables", entry_list.item(0).toolTip())  # pyright: ignore[reportOptionalMemberAccess]
        lexicon_page.breaking_filter.setChecked(False)
        # Finally, adding a Syllable Structure takes the notice away.
        self.language.phonotactics.add_syllable_structure("(C)V(C)")
        entry_list.setCurrentRow(rows[0])
        lexicon_page._update_paradigm()
        self.assertFalse(table.notice.isVisibleTo(lexicon_page))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug.

    def temp_dir(self) -> str:
        # Save somewhere that goes away after the test, so we can check the Project gets marked dirty.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return folder.name

if __name__ == "__main__":
    unittest.main()
