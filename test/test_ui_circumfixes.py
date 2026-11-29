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

from entry_editor import EntryEditor, breakdown_text, morpheme_notation
from lexicon import AffixType, MorphemeRole
from main import App
from theme import theme
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

class TestCircumfixesUI(unittest.TestCase):
    def setUp(self):
        # Use a fixed mode so the test doesn't read or write the saved theme.
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Germanish")
        self.language.inventory.set_symbols(["s", "p", "l", "g", "t", "i", "e"])
        grammar = self.language.grammar
        lexicon = self.language.lexicon
        self.verb = grammar.add_part_of_speech("verb")
        self.noun = grammar.add_part_of_speech("noun")
        self.spil = lexicon.add("spil", ["play"])
        lexicon.set_morpheme_role(self.spil, MorphemeRole.ROOT)
        grammar.set_part_of_speech(self.spil, self.verb)
        self.get = lexicon.add("get", ["PTCP"])
        lexicon.set_morpheme_role(self.get, MorphemeRole.AFFIX, AffixType.CIRCUMFIX)
        lexicon.set_circumfix_split(self.get, 2)
        self.window = App(self.project)

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()
        self.temp_dir.cleanup()

    def test_notation(self):
        self.assertEqual(morpheme_notation(self.get), "ge-…-t")
        self.language.lexicon.set_circumfix_split(self.get, None)
        self.assertEqual(morpheme_notation(self.get), "get (not split)")

    def test_split_a_circumfix_in_the_entry_editor(self):
        editor = EntryEditor(self.language)
        editor.form_input.setText("gen")
        editor.glosses_input.setPlainText("NMLZ")
        fields = editor.morpheme_fields
        # The split only shows for a circumfix.
        self.assertFalse(fields.circumfix_row.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        fields.role_picker.setCurrentIndex(fields.role_picker.findData(MorphemeRole.AFFIX))
        fields.affix_type_picker.setCurrentIndex(fields.affix_type_picker.findData(AffixType.CIRCUMFIX))
        self.assertTrue(fields.circumfix_row.isVisibleTo(editor))  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        # It offers every split that leaves a sound in each part, and starts flagged as not split.
        picker = fields.circumfix_split_picker
        self.assertEqual([picker.itemText(i) for i in range(picker.count())], ["(not split)", "g-…-en", "ge-…-n"])
        self.assertIsNone(fields.circumfix_split())
        self.assertIn("Pick where the Form splits", fields.circumfix_hint.text())
        # The splits follow the Form as it's typed, keeping the pick if it still fits.
        picker.setCurrentIndex(picker.findData(2))
        editor.form_input.setText("gent")
        self.assertEqual([picker.itemText(i) for i in range(picker.count())], ["(not split)", "g-…-ent", "ge-…-nt", "gen-…-t"])
        self.assertEqual(fields.circumfix_split(), 2)
        editor.form_input.setText("gen")
        editor.accept()
        entry = editor.entry
        assert entry is not None
        parts = entry.circumfix_parts
        assert parts is not None
        self.assertEqual((str(parts[0]), str(parts[1])), ("ge", "n"))
        # Opening it again shows the split, and it survives a save and load.
        self.project.save(self.file)
        language = Project.load(self.file).languages[0]
        reopened = EntryEditor(language, language.lexicon.get(entry.id)).morpheme_fields
        self.assertEqual(reopened.circumfix_split(), 2)
        # Picking (not split) takes it off, and making it a suffix drops it too.
        editor = EntryEditor(self.language, entry)
        editor.morpheme_fields.circumfix_split_picker.setCurrentIndex(1)
        editor.accept()
        self.assertEqual(entry.circumfix_split, 1)
        editor = EntryEditor(self.language, entry)
        editor.morpheme_fields.affix_type_picker.setCurrentIndex(editor.morpheme_fields.affix_type_picker.findData(AffixType.SUFFIX))
        editor.accept()
        self.assertIsNone(entry.circumfix_split)

    def test_unsplit_circumfix_is_flagged(self):
        self.language.lexicon.set_circumfix_split(self.get, None)
        fields = EntryEditor(self.language, self.get).morpheme_fields
        self.assertIsNone(fields.circumfix_split())
        self.assertIn("Rules can't attach a circumfix until it's split", fields.circumfix_hint.text())
        # The Affix picker says so too.
        card = self.window.grammar_page.derivation_card
        card.refresh()
        index = card.action_fields.affix_picker.findData(self.get.id)
        self.assertEqual(card.action_fields.affix_picker.itemText(index), "get (not split)  ‘PTCP’")

    def test_inflection_rule_attaches_a_circumfix_and_the_paradigm_shows_it(self):
        grammar = self.language.grammar
        form = grammar.add_category("form", [self.verb])
        grammar.add_value(form, "plain")
        grammar.add_value(form, "participle")
        card = self.window.grammar_page.rules_card
        card.refresh()
        # The circumfix is in the shared Affix picker, written with both parts.
        fields = card.action_fields
        index = fields.affix_picker.findData(self.get.id)
        self.assertGreaterEqual(index, 0)
        self.assertEqual(fields.affix_picker.itemText(index), "ge-…-t  ‘PTCP’")
        card.values_list.item(1).setCheckState(Qt.CheckState.Checked)  # pyright: ignore[reportOptionalMemberAccess]
        fields.affix_picker.setCurrentIndex(index)
        card.add_rule()
        (rule,) = grammar.default_inflection_class(self.verb).rules
        self.assertEqual(rule.affix_id, self.get.id)
        # The Lexicon page's table shows the wrapped Form.
        lexicon_page = self.window.lexicon_page
        lexicon_page.refresh(self.project, self.language)
        lexicon_page.lexicon_list.setCurrentRow(0)
        self.assertIs(lexicon_page._picked_entry(), self.spil)
        table = lexicon_page.paradigm_table
        self.assertEqual(table.item(0, 0).text(), "/spil/")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(table.item(0, 1).text(), "/gespilt/")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertTrue(table.item(0, 1).toolTip().startswith("Built with ge-…-t"))  # pyright: ignore[reportOptionalMemberAccess]

    def test_derivation_card_attaches_a_circumfix(self):
        grammar = self.language.grammar
        card = self.window.grammar_page.derivation_card
        card.refresh()
        card.source_picker.setCurrentIndex(card.source_picker.findData(self.verb.id))
        card.target_picker.setCurrentIndex(card.target_picker.findData(self.noun.id))
        card.action_fields.affix_picker.setCurrentIndex(card.action_fields.affix_picker.findData(self.get.id))
        card.add_rule()
        (rule,) = grammar.derivation_rules
        self.assertEqual(str(grammar.derived_form(self.spil, rule)), "gespilt")

    def test_breakdown_shows_a_circumfix(self):
        # A circumfix's Gloss goes on both sides of the Morphemes it wraps.
        prefix = self.language.lexicon.add("ti", ["NEG"])
        self.language.lexicon.set_morpheme_role(prefix, MorphemeRole.AFFIX, AffixType.PREFIX)
        self.assertEqual(breakdown_text([self.spil, self.get]), "spil + ge-…-t\nPTCP-play-PTCP")
        self.assertEqual(breakdown_text([prefix, self.spil, self.get]), "ti- + spil + ge-…-t\nPTCP-NEG-play-PTCP")
        self.assertEqual(breakdown_text([self.get]), "ge-…-t\nPTCP")

if __name__ == "__main__":
    unittest.main()
