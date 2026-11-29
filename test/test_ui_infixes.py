import os
import sys
import tempfile
import unittest
from pathlib import Path

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from entry_editor import EntryEditor, breakdown_text
from lexicon import AffixType, InfixEdge, InfixPosition, MorphemeRole
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestInfixesUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Tagalogish")
        self.language.inventory.set_symbols(["s", "l", "t", "m", "n", "u", "a"])
        self.consonant = self.language.get_class("Consonant")
        self.vowel = self.language.get_class("Vowel")
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        self.verb = grammar.add_part_of_speech("verb")
        self.noun = grammar.add_part_of_speech("noun")
        self.sulat = lexicon.add("sulat", ["write"])
        lexicon.set_morpheme_role(self.sulat, MorphemeRole.ROOT)
        grammar.set_part_of_speech(self.sulat, self.verb)
        self.um = lexicon.add("um", ["AV"])
        lexicon.set_morpheme_role(self.um, MorphemeRole.AFFIX, AffixType.INFIX)
        grammar.set_infix_position(self.um, InfixEdge.AFTER_FIRST, self.consonant)
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        self.temp_dir.cleanup()

    def test_set_infix_position_in_the_entry_editor(self):
        editor = EntryEditor(self.language)
        editor.form_input.setText("in")
        editor.glosses_input.setPlainText("PFV")
        fields = editor.morpheme_fields
        # The position only shows for an infix.
        self.assertFalse(fields.infix_row.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        fields.role_picker.setCurrentIndex(fields.role_picker.findData(MorphemeRole.AFFIX))
        self.assertFalse(fields.infix_row.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        fields.affix_type_picker.setCurrentIndex(fields.affix_type_picker.findData(AffixType.INFIX))
        self.assertTrue(fields.infix_row.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        # A new one starts after the first Consonant. Change it to before the last Vowel.
        self.assertEqual(fields.infix_edge_picker.currentData(), InfixEdge.AFTER_FIRST)
        self.assertEqual(fields.infix_class_picker.currentData(), self.consonant.id)
        fields.infix_edge_picker.setCurrentIndex(fields.infix_edge_picker.findData(InfixEdge.BEFORE_LAST))
        fields.infix_class_picker.setCurrentIndex(fields.infix_class_picker.findData(self.vowel.id))
        editor.accept()
        entry = editor.entry
        assert entry is not None
        self.assertEqual(entry.infix_position, InfixPosition(InfixEdge.BEFORE_LAST, self.vowel.id))
        # Opening it again shows the position, and it survives a save and load.
        self.project.save(self.file)
        language = Project.load(self.file).languages[0]
        reopened = EntryEditor(language, language.lexicon.get(entry.id)).morpheme_fields
        self.assertEqual(reopened.infix_edge_picker.currentData(), InfixEdge.BEFORE_LAST)
        self.assertEqual(reopened.infix_class_picker.currentData(), self.vowel.id)
        # Making it a suffix drops the position.
        editor = EntryEditor(self.language, entry)
        editor.morpheme_fields.affix_type_picker.setCurrentIndex(editor.morpheme_fields.affix_type_picker.findData(AffixType.SUFFIX))
        editor.accept()
        self.assertIsNone(entry.infix_position)

    def test_inflection_rule_attaches_an_infix_and_the_paradigm_shows_it(self):
        grammar = self.language.grammar
        aspect = grammar.add_category("aspect", [self.verb])
        grammar.add_value(aspect, "plain")
        grammar.add_value(aspect, "actor focus")
        card = self.window.grammar_page.rules_card
        card.refresh()
        # The infix is in the shared Affix picker, with where it goes.
        fields = card.action_fields
        index = fields.affix_picker.findData(self.um.id)
        self.assertGreaterEqual(index, 0)
        self.assertEqual(fields.affix_picker.itemText(index), "<um>  ‘AV’  after the first Consonant")
        card.values_list.item(1).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        fields.affix_picker.setCurrentIndex(index)
        card.add_rule()
        (rule,) = grammar.default_inflection_class(self.verb).rules
        self.assertEqual(rule.affix_id, self.um.id)
        # The Lexicon page's table shows the infixed Form.
        lexicon_page = self.window.lexicon_page
        lexicon_page.refresh(self.project, self.language)
        lexicon_page.lexicon_list.setCurrentRow(0)
        self.assertIs(lexicon_page._picked_entry(), self.sulat)
        table = lexicon_page.paradigm_table
        self.assertEqual(table.item(0, 0).text(), "/sulat/")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(table.item(0, 1).text(), "/sumulat/")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertTrue(table.item(0, 1).toolTip().startswith("Built with <um>"))  # pyright: ignore[reportOptionalMemberAccess]

    def test_derivation_card_attaches_an_infix(self):
        grammar = self.language.grammar
        card = self.window.grammar_page.derivation_card
        card.refresh()
        card.source_picker.setCurrentIndex(card.source_picker.findData(self.verb.id))
        card.target_picker.setCurrentIndex(card.target_picker.findData(self.noun.id))
        card.action_fields.affix_picker.setCurrentIndex(card.action_fields.affix_picker.findData(self.um.id))
        card.add_rule()
        (rule,) = grammar.derivation_rules
        self.assertEqual(str(grammar.derived_form(self.sulat, rule)), "sumulat")

    def test_breakdown_shows_an_infix(self):
        suffix = self.language.lexicon.add("an", ["LOC"])
        self.language.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.assertEqual(breakdown_text([self.sulat, self.um]), "sulat + <um>\nwrite<AV>")
        self.assertEqual(breakdown_text([self.sulat, self.um, suffix]), "sulat + <um> + -an\nwrite<AV>-LOC")
        self.assertEqual(breakdown_text([self.um, self.sulat]), "<um> + sulat\n<AV>write")

if __name__ == "__main__":
    unittest.main()
