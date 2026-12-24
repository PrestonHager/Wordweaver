# test/test_entry_editor.py

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QDialog

from concepticon import ConceptList, ConcepticonSenses
from entry_editor import EntryEditor, HomophoneWarning, MorphemeFields, MorphemePicker
from lexicon import AffixType, ConceptReference, ConceptSource, Form, MorphemeRole
from sense_picker import SensePicker
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

FIXTURES = Path(__file__).parent / "fixtures"

def concepticon(id: str) -> ConceptReference:
    return ConceptReference(ConceptSource.CONCEPTICON, id)

def pick_first(picker: SensePicker) -> QDialog.DialogCode:
    # Stands in for the picker's exec, picking the first sense the search found.
    picker.accept()
    return QDialog.DialogCode.Accepted

class TestEntryEditorFormCheck(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["t", "a", "i"])
        self.tag = self.project.tags.add("animals")

    def tearDown(self):
        self.temp_dir.cleanup()

    def editor(self, form: str, gloss: str="dog", entry=None) -> EntryEditor:
        editor = EntryEditor(self.language, entry)
        editor.form_input.setText(form)
        editor.glosses_input.setPlainText(gloss)
        return editor

    def test_form_in_inventory_shows_no_warning(self):
        editor = self.editor("tati")
        self.assertFalse(editor.form_warnings.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertEqual(editor.form_warnings.add_buttons, {})

    def test_unknown_phoneme_is_flagged_as_you_type(self):
        editor = self.editor("ta")
        editor.form_input.setText("taki")
        self.assertTrue(editor.form_warnings.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertEqual(list(editor.form_warnings.add_buttons), ["k"])

    def test_add_to_inventory_clears_the_flag_and_round_trips(self):
        editor = self.editor("kati")
        editor.form_warnings.add_buttons["k"].click()
        self.assertIn("k", self.language.inventory)
        self.assertEqual(editor.added_phonemes, ["k"])
        self.assertFalse(editor.form_warnings.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        editor.accept()
        self.assertEqual(editor.result(), QDialog.DialogCode.Accepted)
        # The new Phoneme and the Entry both come back after a save and load.
        self.project.save(self.file)
        loaded = Project.load(self.file).languages[0]
        self.assertEqual(loaded.inventory.get("k"), self.language.inventory.get("k"))
        self.assertEqual(str(loaded.lexicon.get(editor.entry.id).form), "kati")

    def test_invalid_ipa_is_reported_and_cant_be_added(self):
        editor = self.editor("taːː")
        self.assertTrue(editor.form_warnings.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertEqual(editor.form_warnings.check.invalid, ("ː",))
        self.assertEqual(editor.form_warnings.add_buttons, {})

    def test_long_phoneme_shows_no_warning(self):
        editor = self.editor("taːti")
        self.assertFalse(editor.form_warnings.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        # A long Phoneme with an unknown base offers to add just the base.
        editor.form_input.setText("kːa")
        self.assertEqual(list(editor.form_warnings.add_buttons), ["k"])

    def test_generated_long_form_shows_no_warning(self):
        # First, set up a Language whose Word Generator makes long vowels.
        self.language.inventory.set_symbols(["p", "t", "a", "i"])
        self.language.suprasegmentals.length = True
        structure = self.language.phonotactics.add_syllable_structure("(C)V(C)")
        structure.long_positions = {1}
        # Then save a long Form to the Lexicon the way the Word Generator card does.
        batch = self.project.generate_syllables(self.language, 40, (1, 3), seed=7)
        form = next(form for syllables in batch
                    if "ː" in str(form := Form(s for syllable in syllables for s in syllable.symbols)))
        entry = self.language.lexicon.add(form, ["thing"])
        # Now opening it in the Entry editor shows no warning.
        editor = EntryEditor(self.language, entry)
        self.assertEqual(editor.form_input.text(), str(form))
        self.assertFalse(editor.form_warnings.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertTrue(editor.form_warnings.check.ok)

    def test_warnings_never_block_saving(self):
        editor = self.editor("kaː")
        editor.accept()
        self.assertEqual(editor.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(str(editor.entry.form), "kaː")
        self.assertNotIn("k", self.language.inventory)

    def test_editing_an_entry_checks_its_form(self):
        entry = self.language.lexicon.add("kat", ["cat"])
        editor = EntryEditor(self.language, entry)
        self.assertEqual(list(editor.form_warnings.add_buttons), ["k"])

    def test_homophone_check_and_tags_still_work(self):
        self.language.lexicon.add("tata", ["father"])
        editor = self.editor("tata", "dad")
        editor.tag_picker.tag_list.item(0).setCheckState(Qt.CheckState.Checked)
        # The Homophone warning still comes up, and saving anyway keeps the Tag.
        with mock.patch.object(HomophoneWarning, "exec", return_value=QDialog.DialogCode.Accepted) as warning:
            editor.accept()
        warning.assert_called_once()
        self.assertEqual(editor.entry.tag_ids, (self.tag.id,))
        self.assertEqual(len(self.language.lexicon.homophones_of("tata")), 2)

    def test_pick_and_clear_a_part_of_speech(self):
        noun = self.language.grammar.add_part_of_speech("noun")
        self.language.grammar.add_part_of_speech("verb")
        # First, a new Entry starts with none, and picking one saves it.
        editor = self.editor("tati")
        picker = editor.part_of_speech_picker
        self.assertEqual([picker.itemText(i) for i in range(picker.count())], ["(none)", "noun", "verb"])
        self.assertIsNone(picker.currentData())
        picker.setCurrentIndex(picker.findData(noun.id))
        editor.accept()
        entry = editor.entry
        assert entry is not None
        self.assertEqual(entry.part_of_speech_id, noun.id)
        # Then editing it again shows the one it has, and picking none clears it.
        editor = EntryEditor(self.language, entry)
        self.assertEqual(editor.part_of_speech_picker.currentText(), "noun")
        editor.part_of_speech_picker.setCurrentIndex(0)
        editor.accept()
        self.assertIsNone(entry.part_of_speech_id)

    def test_pick_an_inflection_class(self):
        grammar = self.language.grammar
        noun = grammar.add_part_of_speech("noun")
        verb = grammar.add_part_of_speech("verb")
        strong = grammar.add_inflection_class(verb, "strong")
        # First, with no Part of Speech there's nothing to pick.
        editor = self.editor("tati")
        classes = editor.inflection_class_picker
        self.assertFalse(classes.isEnabled())
        # Nouns only have their default Class, so it's still not worth picking.
        editor.part_of_speech_picker.setCurrentIndex(editor.part_of_speech_picker.findData(noun.id))
        self.assertEqual(classes.currentData(), grammar.default_inflection_class(noun).id)
        self.assertFalse(classes.isEnabled())
        # Verbs have two, default first, and picking strong saves it.
        editor.part_of_speech_picker.setCurrentIndex(editor.part_of_speech_picker.findData(verb.id))
        self.assertEqual([classes.itemText(i) for i in range(classes.count())], ["Default", "strong"])
        self.assertTrue(classes.isEnabled())
        classes.setCurrentIndex(classes.findData(strong.id))
        editor.accept()
        entry = editor.entry
        assert entry is not None
        self.assertIs(grammar.inflection_class_of(entry), strong)
        # Then editing it again shows its Class, and changing the Part of Speech puts it on that one's default.
        editor = EntryEditor(self.language, entry)
        self.assertEqual(editor.inflection_class_picker.currentText(), "strong")
        editor.part_of_speech_picker.setCurrentIndex(editor.part_of_speech_picker.findData(noun.id))
        editor.accept()
        self.assertIs(grammar.inflection_class_of(entry), grammar.default_inflection_class(noun))
        self.assertIsNone(entry.inflection_class_id)

class TestEntryEditorMorphemes(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.language.inventory.set_symbols(["s", "u", "n", "f", "l", "a", "w"])
        self.lexicon = self.language.lexicon
        self.sun = self.lexicon.add("sun", ["sun"])
        self.flower = self.lexicon.add("flawa", ["flower"])
        self.plural = self.lexicon.add("s", ["PL"])
        self.lexicon.set_morpheme_role(self.sun, MorphemeRole.ROOT)
        self.lexicon.set_morpheme_role(self.flower, MorphemeRole.ROOT)
        self.lexicon.set_morpheme_role(self.plural, MorphemeRole.AFFIX, AffixType.SUFFIX)

    def tearDown(self):
        self.temp_dir.cleanup()

    def pick(self, fields: MorphemeFields, morpheme):
        # Stand in for the user picking a Morpheme in the picker dialog.
        def choose(picker):
            picker.choice_list.setCurrentRow(picker.choices.index(morpheme))
            picker.accept()
            return QDialog.DialogCode.Accepted
        with mock.patch.object(MorphemePicker, "exec", new=choose):
            fields.add_morpheme()

    def test_set_affix_role_and_type(self):
        editor = EntryEditor(self.language)
        editor.form_input.setText("an")
        editor.glosses_input.setPlainText("not")
        fields = editor.morpheme_fields
        # The Affix Type only shows for an Affix, and the Morpheme list only for a word.
        self.assertFalse(fields.affix_type_picker.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertTrue(fields.built_from.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        fields.role_picker.setCurrentIndex(fields.role_picker.findData(MorphemeRole.AFFIX))
        self.assertTrue(fields.affix_type_picker.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.assertFalse(fields.built_from.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        fields.affix_type_picker.setCurrentIndex(fields.affix_type_picker.findData(AffixType.PREFIX))
        editor.accept()
        self.assertEqual(editor.entry.morpheme_role, MorphemeRole.AFFIX)
        self.assertEqual(editor.entry.affix_type, AffixType.PREFIX)

    def test_build_a_compound_and_show_the_breakdown(self):
        editor = EntryEditor(self.language)
        editor.form_input.setText("sunflawas")
        editor.glosses_input.setPlainText("sunflowers")
        fields = editor.morpheme_fields
        # The picker only offers Roots and Affixes.
        self.assertEqual(fields.choices(), [self.sun, self.flower, self.plural])
        for morpheme in (self.flower, self.sun, self.plural):
            self.pick(fields, morpheme)
        # Put the sun first, then check the breakdown.
        fields.morpheme_list.setCurrentRow(1)
        fields.move_morpheme(-1)
        self.assertEqual(fields.breakdown_label.text(), "sun + flawa + -s\nsun-flower-PL")
        editor.accept()
        assert editor.entry is not None
        self.assertEqual(self.lexicon.morphemes_of(editor.entry), [self.sun, self.flower, self.plural])
        # The breakdown comes back when it's opened again after a save and load.
        self.project.save(self.file)
        language = Project.load(self.file).languages[0]
        reopened = EntryEditor(language, language.lexicon.get(editor.entry.id))
        self.assertEqual(reopened.morpheme_fields.morpheme_list.count(), 3)
        self.assertEqual(reopened.morpheme_fields.breakdown_label.text(), "sun + flawa + -s\nsun-flower-PL")

    def test_cancel_leaves_the_entry_alone(self):
        word = self.lexicon.add("suns", ["suns"])
        editor = EntryEditor(self.language, word)
        self.pick(editor.morpheme_fields, self.sun)
        editor.reject()
        self.assertEqual(word.morpheme_ids, ())

    def test_word_becoming_a_root_drops_its_morphemes(self):
        word = self.lexicon.add("suns", ["suns"])
        self.lexicon.set_morphemes(word, [self.sun, self.plural])
        editor = EntryEditor(self.language, word)
        fields = editor.morpheme_fields
        fields.role_picker.setCurrentIndex(fields.role_picker.findData(MorphemeRole.ROOT))
        editor.accept()
        self.assertTrue(word.is_root)
        self.assertEqual(word.morpheme_ids, ())

    def test_root_in_use_cant_become_a_word(self):
        word = self.lexicon.add("suns", ["suns"])
        self.lexicon.set_morphemes(word, [self.sun, self.plural])
        editor = EntryEditor(self.language, self.sun)
        fields = editor.morpheme_fields
        fields.role_picker.setCurrentIndex(fields.role_picker.findData(MorphemeRole.WORD))
        with mock.patch("entry_editor.QMessageBox.warning") as warning:
            editor.accept()
        warning.assert_called_once()
        self.assertNotEqual(editor.result(), QDialog.DialogCode.Accepted)
        self.assertTrue(self.sun.is_root)

class TestEntryEditorConceptReferences(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        # A new user hasn't downloaded the Concepticon table, so this one has no file yet.
        self.not_downloaded = ConcepticonSenses(Path(self.temp_dir.name) / "concepticon.tsv")
        self.table = ConcepticonSenses(FIXTURES / "concepticon_concepts.tsv")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_seeded_definition_names_its_concept_without_the_table(self):
        self.lexicon.seed_from_concept_list(ConceptList.load(FIXTURES / "concept_list.json"))
        water = self.lexicon.unfinished()[-1]
        editor = EntryEditor(self.language, water, concepts=self.not_downloaded)
        self.assertEqual(editor.reference_label.text().splitlines()[1:], ["concepticon:948"])
        self.assertTrue(editor.reference_label.text().startswith("WATER: Common liquid"))
        self.assertFalse(self.not_downloaded.is_downloaded())
        # Once the table is there, it names the concept from that, with its category.
        editor = EntryEditor(self.language, water, concepts=self.table)
        self.assertTrue(editor.reference_label.text().startswith("WATER (person/thing): Common liquid"))

    def test_unknown_concept_shows_its_id_and_says_why(self):
        entry = self.lexicon.add("ta", ["boiled water"])
        self.lexicon.set_concept_reference(entry, entry.definitions[0], concepticon("3362"))
        editor = EntryEditor(self.language, entry, concepts=self.not_downloaded)
        self.assertEqual(editor.reference_label.text(), "concepticon:3362\nConcepticon isn't downloaded, so only the ID is shown.")
        self.assertTrue(editor.unlink_button.isEnabled())

    def test_retired_concept_says_what_replaces_it(self):
        entry = self.lexicon.add("ta", ["thigh"])
        self.lexicon.set_concept_reference(entry, entry.definitions[0], concepticon("800"))
        editor = EntryEditor(self.language, entry, concepts=self.table)
        self.assertIn("THIGH (person/thing)", editor.reference_label.text())
        self.assertIn("replaced it with UPPER LEG (THIGH)", editor.reference_label.text())

    def test_link_and_unlink_by_hand_on_any_definition(self):
        entry = self.lexicon.add("ta", ["water"])
        self.lexicon.set_concept_reference(entry, entry.definitions[0], concepticon("948"))
        self.lexicon.add_definition(entry, ["thigh"])
        editor = EntryEditor(self.language, entry, concepts=self.table)
        # Link the second Definition. The search starts from its Gloss and finds the concept that replaces THIGH.
        editor.definition_list.setCurrentRow(1)
        with mock.patch.object(SensePicker, "exec", pick_first):
            editor.link_concept()
        self.assertTrue(editor.reference_label.text().startswith("UPPER LEG (THIGH) (person/thing)"))
        # Then unlink the first, and the second keeps its link.
        editor.definition_list.setCurrentRow(0)
        self.assertIn("concepticon:948", editor.reference_label.text())
        editor.unlink_sense()
        self.assertEqual(editor.reference_label.text(), "None linked")
        editor.definition_list.setCurrentRow(1)
        self.assertIn("concepticon:471", editor.reference_label.text())
        editor.accept()
        self.assertEqual([d.concept_reference for d in entry.definitions], [None, concepticon("471")])
        # The links come back after a save and load, on the same Definitions.
        file = Path(self.temp_dir.name) / "linked.wwproj"
        self.project.save(file)
        loaded = Project.load(file).languages[0]
        self.assertEqual([(d.glosses, d.concept_reference) for d in loaded.lexicon.get(entry.id).definitions],
                         [(("water",), None), (("thigh",), concepticon("471"))])
        editor = EntryEditor(loaded, loaded.lexicon.get(entry.id), concepts=self.not_downloaded)
        editor.definition_list.setCurrentRow(1)
        self.assertTrue(editor.reference_label.text().startswith("UPPER LEG (THIGH): The part of the leg"))

if __name__ == "__main__":
    unittest.main()
