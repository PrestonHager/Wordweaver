# test/test_inflection.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import DEFAULT_CLASS_NAME
from lexicon import AffixType, MorphemeRole
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

class TestInflection(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        # Nouns mark number and case, and verbs mark tense.
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        self.number = self.grammar.add_category("number", [self.noun, self.verb])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.case = self.grammar.add_category("case", [self.noun])
        self.nominative = self.grammar.add_value(self.case, "nominative")
        self.accusative = self.grammar.add_value(self.case, "accusative")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.house = self.lexicon.add("ev", ["house"])
        self.grammar.set_part_of_speech(self.house, self.noun)
        self.walk = self.lexicon.add("gel", ["walk"])
        self.grammar.set_part_of_speech(self.walk, self.verb)

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def forms(self, paradigm) -> dict[tuple[str, ...], str]:
        # Key each cell by its Value names, which reads easier in the tests.
        return {tuple(v.name for v in cell.values): str(cell.form) for cell in paradigm}

    def test_each_part_of_speech_has_a_default_class(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        self.assertTrue(noun_class.is_default)
        self.assertEqual(noun_class.name, DEFAULT_CLASS_NAME)
        self.assertEqual(noun_class.part_of_speech_id, self.noun.id)
        self.assertEqual(self.grammar.inflection_classes_for(self.noun), [noun_class])
        self.assertIsNot(self.grammar.default_inflection_class(self.verb), noun_class)
        self.assertIs(self.grammar.inflection_class_of(self.house), noun_class)
        self.assertIs(self.grammar.get_inflection_class(noun_class.id), noun_class)
        # An Entry without a Part of Speech has no Class.
        self.assertIsNone(self.grammar.inflection_class_of(self.lexicon.add("ja", ["yes"])))
        # Removing the Part of Speech takes its Class with it.
        self.grammar.remove_part_of_speech(self.noun)
        self.assertIsNone(self.grammar.get_inflection_class(noun_class.id))

    def test_paradigm_cells_are_the_cross_product_in_order(self):
        paradigm = self.grammar.paradigm(self.house)
        self.assertEqual(paradigm.entry, self.house)
        self.assertEqual(paradigm.categories, (self.number, self.case))
        self.assertEqual([cell.value_ids for cell in paradigm], [
            (self.singular.id, self.nominative.id), (self.singular.id, self.accusative.id),
            (self.plural.id, self.nominative.id), (self.plural.id, self.accusative.id)])
        # With no rules, every cell is just the Form.
        self.assertEqual({str(cell.form) for cell in paradigm}, {"ev"})
        # Cells can be looked up by their Values or IDs, in any order.
        cell = paradigm.cell([self.accusative, self.plural])
        self.assertEqual(cell.values, (self.plural, self.accusative))
        self.assertIs(paradigm[[self.plural.id, self.accusative.id]], cell)
        with self.assertRaises(KeyError):
            paradigm.cell([self.plural])

    def test_entry_without_categories_gets_one_cell(self):
        # No Part of Speech at all, and a Part of Speech with no Categories, both give one cell with the bare Form.
        yes = self.lexicon.add("ja", ["yes"])
        particle = self.grammar.add_part_of_speech("particle")
        so = self.lexicon.add("so", ["so"])
        self.grammar.set_part_of_speech(so, particle)
        for entry in (yes, so):
            paradigm = self.grammar.paradigm(entry)
            self.assertEqual(len(paradigm), 1)
            self.assertEqual(paradigm.cells[0].values, ())
            self.assertEqual(paradigm.cells[0].form, entry.form)
            self.assertIs(paradigm.cell([]), paradigm.cells[0])
        # A Category with no Values yet is left out, rather than making the Paradigm empty.
        self.grammar.add_category("mood", [particle])
        self.assertEqual(len(self.grammar.paradigm(so)), 1)

    def test_agglutinative_suffixes_stack_in_order(self):
        # One suffix per Category, like Turkish ev-ler-i, stacked in rule order.
        noun_class = self.grammar.default_inflection_class(self.noun)
        plural_rule = self.grammar.add_inflection_rule(noun_class, [self.plural], self.affix("ler", "PL"))
        self.grammar.add_inflection_rule(noun_class, [self.accusative], self.affix("i", "ACC"))
        paradigm = self.grammar.paradigm(self.house)
        self.assertEqual(self.forms(paradigm), {
            ("singular", "nominative"): "ev",
            ("singular", "accusative"): "evi",
            ("plural", "nominative"): "evler",
            ("plural", "accusative"): "evleri",
        })
        self.assertEqual(paradigm.cell([self.plural, self.accusative]).rules, tuple(noun_class.rules))
        # Moving the plural rule after the case rule swaps the stacking order.
        self.grammar.move_inflection_rule(plural_rule, 1)
        self.assertEqual(str(self.grammar.paradigm(self.house).cell([self.plural, self.accusative]).form), "eviler")

    def test_prefixes_go_on_the_front(self):
        verb_class = self.grammar.default_inflection_class(self.verb)
        self.grammar.add_inflection_rule(verb_class, [self.past], self.affix("e", "PST", AffixType.PREFIX))
        self.grammar.add_inflection_rule(verb_class, [self.plural], self.affix("ma", "PL", AffixType.PREFIX))
        self.assertEqual(str(self.grammar.paradigm(self.walk).cell([self.plural, self.past]).form), "maegel")

    def test_fusional_affix_marks_two_values(self):
        # One ending means "past plural" together, and only goes on cells with both.
        verb_class = self.grammar.default_inflection_class(self.verb)
        rule = self.grammar.add_inflection_rule(verb_class, [self.past, self.plural], self.affix("tum", "PST.PL"))
        self.assertEqual(self.grammar.values_of_rule(rule), [self.plural, self.past])
        self.assertEqual(self.forms(self.grammar.paradigm(self.walk)), {
            ("singular", "present"): "gel",
            ("singular", "past"): "gel",
            ("plural", "present"): "gel",
            ("plural", "past"): "geltum",
        })
        self.assertEqual(self.grammar.rules_marking(self.past), [rule])

    def test_rules_must_mark_values_that_apply(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        suffix = self.affix("ler", "PL")
        with self.assertRaises(ValueError):
            self.grammar.add_inflection_rule(noun_class, [], suffix)
        # Two Values of one Category can't both be in a cell.
        with self.assertRaises(ValueError):
            self.grammar.add_inflection_rule(noun_class, [self.singular, self.plural], suffix)
        # Tense doesn't apply to nouns.
        with self.assertRaises(ValueError):
            self.grammar.add_inflection_rule(noun_class, [self.past], suffix)
        self.assertEqual(noun_class.rules, ())

    def test_rules_only_attach_affixes(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        root = self.lexicon.add("ler", ["PL"])
        self.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        for entry in (self.house, root):
            with self.assertRaises(ValueError):
                self.grammar.add_inflection_rule(noun_class, [self.plural], entry)
        self.assertEqual(noun_class.rules, ())
        # Every Affix type can be attached, circumfixes included.
        for affix_type in AffixType:
            self.assertTrue(self.grammar.can_attach(self.affix("ge", "X", affix_type)))

    def test_edit_and_remove_rules(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        ler = self.affix("ler", "PL")
        rule = self.grammar.add_inflection_rule(noun_class, [self.plural], ler)
        self.assertIs(self.grammar.get_inflection_rule(rule.id), rule)
        self.assertIs(self.grammar.affix_of(rule), ler)
        self.grammar.edit_inflection_rule(rule, values=[self.accusative], affix=self.affix("i", "ACC"))
        self.assertEqual(self.forms(self.grammar.paradigm(self.house))[("singular", "accusative")], "evi")
        # A bad edit leaves the rule as it was.
        with self.assertRaises(ValueError):
            self.grammar.edit_inflection_rule(rule, values=[self.plural], affix=self.house)
        self.assertEqual(rule.value_ids, (self.accusative.id,))
        self.grammar.remove_inflection_rule(rule)
        self.assertEqual(noun_class.rules, ())
        self.assertIsNone(self.grammar.get_inflection_rule(rule.id))
        with self.assertRaises(KeyError):
            self.grammar.remove_inflection_rule(rule)

    def test_removing_a_value_removes_rules_that_mark_it(self):
        verb_class = self.grammar.default_inflection_class(self.verb)
        fused = self.grammar.add_inflection_rule(verb_class, [self.past, self.plural], self.affix("tum", "PST.PL"))
        plural = self.grammar.add_inflection_rule(verb_class, [self.plural], self.affix("ler", "PL"))
        # The fused rule goes whole, rather than turning into a plural rule.
        self.grammar.remove_value(self.past)
        self.assertEqual(verb_class.rules, (plural,))
        self.assertIsNone(self.grammar.get_inflection_rule(fused.id))
        # Removing a Category does the same for all its Values.
        self.grammar.remove_category(self.number)
        self.assertEqual(verb_class.rules, ())

    def test_removing_an_affix_removes_its_rules(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        ler = self.affix("ler", "PL")
        self.grammar.add_inflection_rule(noun_class, [self.plural], ler)
        self.assertEqual(len(self.grammar.rules_attaching(ler)), 1)
        self.lexicon.remove(ler)
        self.assertEqual(noun_class.rules, ())
        self.assertEqual(self.forms(self.grammar.paradigm(self.house))[("plural", "nominative")], "ev")

    def test_affix_made_into_a_root_is_skipped(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        ler = self.affix("ler", "PL")
        self.grammar.add_inflection_rule(noun_class, [self.plural], ler)
        self.lexicon.set_morpheme_role(ler, MorphemeRole.ROOT)
        self.assertEqual(self.grammar.paradigm(self.house).cell([self.plural, self.nominative]).rules, ())

    def test_unlinked_category_rules_stay_but_dont_apply(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        rule = self.grammar.add_inflection_rule(noun_class, [self.accusative], self.affix("i", "ACC"))
        self.grammar.unlink_category(self.case, self.noun)
        self.assertEqual(self.forms(self.grammar.paradigm(self.house)), {("singular",): "ev", ("plural",): "ev"})
        # Linking it back brings the rule back too.
        self.grammar.link_category(self.case, self.noun)
        self.assertEqual(noun_class.rules, (rule,))
        self.assertEqual(self.forms(self.grammar.paradigm(self.house))[("singular", "accusative")], "evi")

    def test_regular_cells_are_not_saved_and_come_back_the_same(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        plural_rule = self.grammar.add_inflection_rule(noun_class, [self.plural], self.affix("ler", "PL"))
        case_rule = self.grammar.add_inflection_rule(noun_class, [self.accusative], self.affix("i", "ACC"))
        verb_class = self.grammar.default_inflection_class(self.verb)
        self.grammar.add_inflection_rule(verb_class, [self.past, self.plural], self.affix("tum", "PST.PL"))
        before = {entry.id: self.grammar.paradigm(entry).forms() for entry in self.lexicon}
        self.project.save(self.file)
        # First, check no inflected Form made it into the file. Only the Entries' own Forms and the rules are there.
        contents = FileContents.read(self.file)
        saved_forms = {"".join(contents.strings[i] for i in record.form) for record in contents.records(ChunkType.ENTRIES)}
        self.assertEqual(saved_forms, {"ev", "gel", "ler", "i", "tum"})
        self.assertEqual(len(list(contents.records(ChunkType.INFLECTION_RULES))), 3)
        # Then load it, and check every Paradigm comes back the same, with the same rule IDs and order.
        loaded = Project.load(self.file)
        grammar = loaded.languages[0].grammar
        after = {entry.id: grammar.paradigm(entry).forms() for entry in loaded.languages[0].lexicon}
        self.assertEqual(after, before)
        loaded_class = grammar.get_inflection_class(noun_class.id)
        assert loaded_class is not None
        self.assertTrue(loaded_class.is_default)
        self.assertEqual([r.id for r in loaded_class.rules], [plural_rule.id, case_rule.id])
        self.assertFalse(loaded.is_dirty)

    def test_rule_order_round_trips_through_patches(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        plural_rule = self.grammar.add_inflection_rule(noun_class, [self.plural], self.affix("ler", "PL"))
        case_rule = self.grammar.add_inflection_rule(noun_class, [self.accusative], self.affix("i", "ACC"))
        self.project.save(self.file)
        self.grammar.move_inflection_rule(case_rule, 0)
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        loaded = Project.load(self.file).languages[0].grammar
        loaded_class = loaded.get_inflection_class(noun_class.id)
        assert loaded_class is not None
        self.assertEqual([r.id for r in loaded_class.rules], [case_rule.id, plural_rule.id])

    def test_old_files_get_default_classes(self):
        # Take the Classes out by hand, like a file saved before Inflection Classes.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.INFLECTION_CLASSES].clear()
        contents.write(self.file)
        grammar = Project.load(self.file).languages[0].grammar
        noun = grammar.get_part_of_speech(self.noun.id)
        assert noun is not None
        self.assertTrue(grammar.default_inflection_class(noun).is_default)

    def assert_corrupt_without(self, table: ChunkType, id: int):
        # Take one record out of the file by hand, leaving whatever points at it dangling.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        del contents._records[table][id]
        # An Entry's Definitions go with it, so the only thing left dangling is the rule.
        if table is ChunkType.ENTRIES:
            definitions = contents._records[ChunkType.DEFINITIONS]
            for definition_id in [d for d, record in definitions.items() if getattr(record, "entry_id") == id]:
                del definitions[definition_id]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_rule_with_missing_value_is_corrupt(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        self.grammar.add_inflection_rule(noun_class, [self.plural], self.affix("ler", "PL"))
        self.assert_corrupt_without(ChunkType.CATEGORY_VALUES, self.plural.id)

    def test_rule_with_missing_affix_is_corrupt(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        ler = self.affix("ler", "PL")
        self.grammar.add_inflection_rule(noun_class, [self.plural], ler)
        self.assert_corrupt_without(ChunkType.ENTRIES, ler.id)

    def test_rule_with_missing_class_is_corrupt(self):
        noun_class = self.grammar.default_inflection_class(self.noun)
        self.grammar.add_inflection_rule(noun_class, [self.plural], self.affix("ler", "PL"))
        self.assert_corrupt_without(ChunkType.INFLECTION_CLASSES, noun_class.id)

if __name__ == "__main__":
    unittest.main()
