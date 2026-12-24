# test/test_irregular_forms.py

import tempfile
import unittest
from typing import Any

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import IrregularOrigin
from lexicon import AffixType, MorphemeRole
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

class TestIrregularForms(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        # Nouns mark number, and verbs mark tense, each with a suffix.
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        self.number = self.grammar.add_category("number", [self.noun])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.noun), [self.plural], self.affix("z", "PL"))
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [self.past], self.affix("d", "PST"))
        self.child = self.root("tʃaɪld", "child", self.noun)
        self.go = self.root("goʊ", "go", self.verb)
        self.wend = self.root("wɛn", "wend", self.verb)

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return entry

    def root(self, form: str, gloss: str, part_of_speech):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_irregular_form_overrides_and_resets(self):
        # First, the regular plural is built from the rules.
        self.assertEqual(str(self.grammar.paradigm(self.child)[[self.plural]].form), "tʃaɪldz")
        # Now give it an Irregular Form, and the Paradigm shows that instead.
        irregular = self.grammar.set_irregular_form(self.child, [self.plural], "tʃɪldrən")
        self.assertEqual(irregular.origin, IrregularOrigin.HAND_MADE)
        self.assertIsNone(irregular.suppletion_root_id)
        cell = self.grammar.paradigm(self.child)[[self.plural]]
        self.assertEqual(str(cell.form), "tʃɪldrən")
        self.assertTrue(cell.is_irregular)
        self.assertIs(cell.irregular, irregular)
        self.assertEqual(str(cell.regular_form), "tʃaɪldz")
        self.assertEqual(cell.rules, ())
        # The other cell stays regular.
        singular = self.grammar.paradigm(self.child)[[self.singular]]
        self.assertFalse(singular.is_irregular)
        self.assertIsNone(singular.regular_form)
        self.assertEqual(self.grammar.irregular_forms_of(self.child), [irregular])
        self.assertIs(self.grammar.get_irregular_form(self.child, [self.plural.id]), irregular)
        # Setting it again changes the same one.
        again = self.grammar.set_irregular_form(self.child, [self.plural], "tʃɪldɚ")
        self.assertIs(again, irregular)
        self.assertEqual(str(self.grammar.paradigm(self.child)[[self.plural]].form), "tʃɪldɚ")
        # Finally, clearing it brings back the regular form, and clearing again does nothing.
        self.grammar.clear_irregular_form(self.child, [self.plural])
        cell = self.grammar.paradigm(self.child)[[self.plural]]
        self.assertEqual(str(cell.form), "tʃaɪldz")
        self.assertFalse(cell.is_irregular)
        self.assertEqual(len(cell.rules), 1)
        self.grammar.clear_irregular_form(self.child, [self.plural])
        self.assertEqual(self.grammar.irregular_forms, [])

    def test_suppletion_overrides_and_resets(self):
        # Mark the past of "go" as Suppletion from the Root "wend".
        irregular = self.grammar.set_irregular_form(self.go, [self.past], "wɛnt", suppletion_root=self.wend)
        self.assertTrue(irregular.is_suppletion)
        self.assertEqual(irregular.origin, IrregularOrigin.SUPPLETION)
        cell = self.grammar.paradigm(self.go)[[self.past]]
        self.assertEqual(str(cell.form), "wɛnt")
        self.assertEqual(cell.suppletion_root_id, self.wend.id)
        self.assertEqual(self.grammar.irregular_forms_from(self.wend), [irregular])
        # Setting it without a Root turns it hand-made.
        self.grammar.set_irregular_form(self.go, [self.past], "wɛnt")
        self.assertEqual(irregular.origin, IrregularOrigin.HAND_MADE)
        self.assertIsNone(self.grammar.paradigm(self.go)[[self.past]].suppletion_root_id)
        # Then clearing it puts the regular past back.
        self.grammar.clear_irregular_form(self.go, [self.past])
        self.assertEqual(str(self.grammar.paradigm(self.go)[[self.past]].form), "goʊd")

    def test_bad_irregular_forms_are_refused(self):
        # The Values have to make a cell of the Entry's Paradigm.
        with self.assertRaises(KeyError):
            self.grammar.set_irregular_form(self.go, [self.plural], "x")
        with self.assertRaises(KeyError):
            self.grammar.set_irregular_form(self.go, [], "x")
        # The Form can't be empty.
        with self.assertRaises(ValueError):
            self.grammar.set_irregular_form(self.go, [self.past], " ")
        # Suppletion has to come from another Root.
        with self.assertRaises(ValueError):
            self.grammar.set_irregular_form(self.go, [self.past], "wɛnt", suppletion_root=self.go)
        word = self.lexicon.add("wɛnd", ["wend"])
        with self.assertRaises(ValueError):
            self.grammar.set_irregular_form(self.go, [self.past], "wɛnt", suppletion_root=word)
        self.assertEqual(self.grammar.irregular_forms, [])
        # The Roots offered for Suppletion leave out the Entry itself.
        self.assertEqual(self.grammar.suppletion_roots_for(self.go), [self.child, self.wend])

    def test_one_cell_paradigm_can_be_irregular(self):
        # An Entry with no Categories has one cell, keyed by no Values.
        entry = self.lexicon.add("ja", ["yes"])
        self.grammar.set_irregular_form(entry, [], "jɛs")
        self.assertEqual(str(self.grammar.paradigm(entry)[[]].form), "jɛs")

    def test_orphaned_irregular_forms_are_kept(self):
        # First, give the plural an Irregular Form, then link tense to nouns too, so the cells have two Values.
        irregular = self.grammar.set_irregular_form(self.child, [self.plural], "tʃɪldrən")
        self.grammar.link_category(self.tense, self.noun)
        paradigm = self.grammar.paradigm(self.child)
        self.assertFalse(any(cell.is_irregular for cell in paradigm))
        self.assertEqual(self.grammar.orphaned_irregular_forms(self.child), [irregular])
        # It still saves and loads without a fuss.
        loaded = self.round_trip()
        loaded_grammar = loaded.languages[0].grammar
        loaded_child = loaded.languages[0].lexicon.get(self.child.id)
        assert loaded_child is not None
        self.assertEqual([f.id for f in loaded_grammar.orphaned_irregular_forms(loaded_child)], [irregular.id])
        # Then unlinking tense again makes it show once more.
        self.grammar.unlink_category(self.tense, self.noun)
        self.assertEqual(str(self.grammar.paradigm(self.child)[[self.plural]].form), "tʃɪldrən")
        self.assertEqual(self.grammar.orphaned_irregular_forms(self.child), [])
        # Same for losing and getting back the Part of Speech.
        self.grammar.set_part_of_speech(self.child, None)
        self.assertEqual(self.grammar.orphaned_irregular_forms(self.child), [irregular])
        self.grammar.set_part_of_speech(self.child, self.noun)
        self.assertTrue(self.grammar.paradigm(self.child)[[self.plural]].is_irregular)

    def test_removing_a_value_removes_its_irregular_forms(self):
        # The Value's ID is never used again, so the Irregular Form could never show, and it goes with it.
        self.grammar.set_irregular_form(self.child, [self.plural], "tʃɪldrən")
        self.grammar.set_irregular_form(self.go, [self.past], "wɛnt", suppletion_root=self.wend)
        self.assertEqual(len(self.grammar.irregular_forms_with(self.plural)), 1)
        self.grammar.remove_value(self.plural)
        self.assertEqual([f.entry_id for f in self.grammar.irregular_forms], [self.go.id])
        # Removing a whole Category does the same.
        self.grammar.remove_category(self.tense)
        self.assertEqual(self.grammar.irregular_forms, [])

    def test_removing_entries(self):
        # Removing the Suppletion's Root keeps the Form, but it turns hand-made.
        irregular = self.grammar.set_irregular_form(self.go, [self.past], "wɛnt", suppletion_root=self.wend)
        self.lexicon.remove(self.wend)
        self.assertEqual(irregular.origin, IrregularOrigin.HAND_MADE)
        self.assertIsNone(irregular.suppletion_root_id)
        self.assertEqual(str(self.grammar.paradigm(self.go)[[self.past]].form), "wɛnt")
        # Removing the Entry itself takes its Irregular Forms with it.
        self.lexicon.remove(self.go)
        self.assertEqual(self.grammar.irregular_forms, [])

    def test_irregular_forms_round_trip_and_regular_cells_are_not_saved(self):
        child = self.grammar.set_irregular_form(self.child, [self.plural], "tʃɪldrən")
        went = self.grammar.set_irregular_form(self.go, [self.past], "wɛnt", suppletion_root=self.wend)
        self.project.save(self.file)
        # Only the two Irregular Forms are in the file, not the regular cells.
        records = list(FileContents.read(self.file).records(ChunkType.IRREGULAR_FORMS))
        self.assertEqual(sorted(r.id for r in records), sorted([child.id, went.id]))
        loaded = Project.load(self.file)
        grammar = loaded.languages[0].grammar
        lexicon = loaded.languages[0].lexicon
        loaded_child = lexicon.get(self.child.id)
        loaded_go = lexicon.get(self.go.id)
        assert loaded_child is not None and loaded_go is not None
        self.assertEqual(grammar.paradigm(loaded_child).forms(), self.grammar.paradigm(self.child).forms())
        cell = grammar.paradigm(loaded_go)[[self.past.id]]
        self.assertEqual(str(cell.form), "wɛnt")
        self.assertEqual(cell.suppletion_root_id, self.wend.id)
        assert cell.irregular is not None
        self.assertEqual(cell.irregular.id, went.id)
        self.assertEqual(str(cell.regular_form), "goʊd")
        self.assertFalse(grammar.paradigm(loaded_go)[[self.present.id]].is_irregular)
        # Clearing one and saving again goes through a patch.
        grammar.clear_irregular_form(loaded_child, [self.plural.id])
        loaded.save(self.file)
        again = Project.load(self.file)
        self.assertEqual([f.id for f in again.languages[0].grammar.irregular_forms], [went.id])

    def save_with_irregular_record(self, **fields) -> str:
        # Save a good file, then add one Irregular Form record by hand.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record: dict[str, Any] = dict(id=999_999, entry_id=self.go.id, value_ids=[self.past.id], form=[contents.strings.index("w")])
        record.update(fields)
        contents.add_record(ChunkType.IRREGULAR_FORMS, pb.IrregularForm(**record))
        bad = path.join(self.temp_dir.name, "bad.wwproj")
        contents.write(bad)
        return bad

    def test_irregular_form_with_missing_entry_or_value_is_corrupt(self):
        with self.assertRaises(CorruptFileError):
            Project.load(self.save_with_irregular_record(entry_id=123_456))
        with self.assertRaises(CorruptFileError):
            Project.load(self.save_with_irregular_record(value_ids=[123_456]))

    def test_unknown_origin_or_missing_root_loads_as_hand_made(self):
        # A Suppletion whose Root is gone, or an origin from a newer version, still loads, as hand-made.
        for fields in ({"origin": 1, "suppletion_root_id": 123_456}, {"origin": 7}):
            loaded = Project.load(self.save_with_irregular_record(**fields))
            irregular = loaded.languages[0].grammar.irregular_forms[0]
            self.assertEqual(irregular.origin, IrregularOrigin.HAND_MADE)
            self.assertIsNone(irregular.suppletion_root_id)

if __name__ == "__main__":
    unittest.main()
