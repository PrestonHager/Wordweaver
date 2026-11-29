# test/test_derivation.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, MorphemeRole
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents

class TestDerivation(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        self.adjective = self.grammar.add_part_of_speech("adjective")
        self.noun = self.grammar.add_part_of_speech("noun")
        self.verb = self.grammar.add_part_of_speech("verb")
        # "kind" is a Root adjective, and -nes turns adjectives into nouns.
        self.kind = self.lexicon.add("kajnd", ["kind"])
        self.lexicon.set_morpheme_role(self.kind, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(self.kind, self.adjective)
        self.ness = self.affix("nes", "NMLZ")
        self.rule = self.grammar.add_derivation_rule(self.adjective, self.noun, self.ness)

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def test_add_edit_and_remove_rules(self):
        self.assertEqual(self.grammar.derivation_rules, [self.rule])
        self.assertIs(self.grammar.source_of(self.rule), self.adjective)
        self.assertIs(self.grammar.target_of(self.rule), self.noun)
        self.assertIs(self.grammar.affix_of(self.rule), self.ness)
        self.assertEqual(self.grammar.derivation_rules_for(self.adjective), [self.rule])
        self.assertEqual(self.grammar.derivation_rules_for(self.noun), [])
        self.assertEqual(self.grammar.derivation_rules_attaching(self.ness), [self.rule])
        # Editing keeps the ID.
        er = self.affix("er", "AGT")
        self.grammar.edit_derivation_rule(self.rule, source=self.verb, affix=er)
        self.assertIs(self.grammar.get_derivation_rule(self.rule.id), self.rule)
        self.assertIs(self.grammar.source_of(self.rule), self.verb)
        self.assertIs(self.grammar.affix_of(self.rule), er)
        self.grammar.remove_derivation_rule(self.rule)
        self.assertEqual(self.grammar.derivation_rules, [])
        with self.assertRaises(KeyError):
            self.grammar.remove_derivation_rule(self.rule)

    def test_rules_only_attach_affixes_that_have_a_place(self):
        with self.assertRaises(ValueError):
            self.grammar.add_derivation_rule(self.adjective, self.noun, self.kind)
        with self.assertRaises(ValueError):
            self.grammar.add_derivation_rule(self.adjective, self.noun, self.affix("ge", "X", AffixType.CIRCUMFIX))
        # A bad edit leaves the rule as it was.
        with self.assertRaises(ValueError):
            self.grammar.edit_derivation_rule(self.rule, target=self.verb, affix=self.kind)
        self.assertIs(self.grammar.target_of(self.rule), self.noun)

    def test_derivation_creates_a_linked_entry(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.assertIn(kindness, self.lexicon)
        self.assertEqual(str(kindness.form), "kajndnes")
        self.assertEqual(kindness.glosses, ("kindness",))
        self.assertIs(self.grammar.part_of_speech_of(kindness), self.noun)
        self.assertEqual(self.lexicon.morphemes_of(kindness), [self.kind, self.ness])
        self.assertIs(self.grammar.derived_from(kindness), self.kind)
        self.assertIs(self.grammar.derivation_rule_of(kindness), self.rule)
        self.assertEqual(self.grammar.derivatives_of(self.kind), [kindness])
        self.assertEqual(self.grammar.derived_with(self.rule), [kindness])
        self.assertEqual(self.grammar.derived_form(self.kind, self.rule), kindness.form)
        # The source doesn't get a link.
        self.assertIsNone(self.grammar.derived_from(self.kind))

    def test_prefix_goes_first_in_form_and_morphemes(self):
        un = self.affix("un", "NEG", AffixType.PREFIX)
        rule = self.grammar.add_derivation_rule(self.adjective, self.adjective, un)
        unkind = self.grammar.derive(self.kind, rule)
        self.assertEqual(str(unkind.form), "unkajnd")
        self.assertEqual(self.lexicon.morphemes_of(unkind), [un, self.kind])
        # Without Glosses, it gets a blank Definition to fill in.
        self.assertEqual(unkind.glosses, ())
        # A derived word can be derived from again, and keeps its Morphemes.
        unkindness = self.grammar.derive(unkind, self.rule, ["unkindness"])
        self.assertEqual(str(unkindness.form), "unkajndnes")
        self.assertEqual(self.lexicon.morphemes_of(unkindness), [un, self.kind, self.ness])
        self.assertIs(self.grammar.derived_from(unkindness), unkind)

    def test_plain_word_source_has_no_breakdown(self):
        # A word with no Morphemes can't be a Morpheme, so the new Entry only gets the link.
        good = self.lexicon.add("gud", ["good"])
        self.grammar.set_part_of_speech(good, self.adjective)
        goodness = self.grammar.derive(good, self.rule, ["goodness"])
        self.assertEqual(str(goodness.form), "gudnes")
        self.assertEqual(goodness.morpheme_ids, ())
        self.assertIs(self.grammar.derived_from(goodness), good)

    def test_source_must_fit_the_rule(self):
        run = self.lexicon.add("ran", ["run"])
        self.grammar.set_part_of_speech(run, self.verb)
        count = len(self.lexicon)
        with self.assertRaises(ValueError):
            self.grammar.derive(run, self.rule)
        unfinished = self.lexicon.add("", ["blank"])
        self.grammar.set_part_of_speech(unfinished, self.adjective)
        with self.assertRaises(ValueError):
            self.grammar.derive(unfinished, self.rule)
        with self.assertRaises(ValueError):
            self.grammar.derive(self.kind, self.rule, [" "])
        # The Affix was made a Root after the rule was added.
        self.lexicon.set_morpheme_role(self.ness, MorphemeRole.ROOT)
        with self.assertRaises(ValueError):
            self.grammar.derive(self.kind, self.rule)
        # Nothing was added by any of those.
        self.assertEqual(len(self.lexicon), count + 1)

    def test_editing_the_derived_entry_leaves_the_source_alone(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.lexicon.edit(kindness, form="kajnnes", glosses=["goodwill"])
        self.grammar.set_part_of_speech(kindness, self.verb)
        self.lexicon.set_morphemes(kindness, [self.kind])
        self.assertEqual(str(self.kind.form), "kajnd")
        self.assertEqual(self.kind.glosses, ("kind",))
        self.assertIs(self.grammar.part_of_speech_of(self.kind), self.adjective)
        self.assertTrue(self.kind.is_root)
        # Editing the rule doesn't change what it already made.
        self.grammar.edit_derivation_rule(self.rule, affix=self.affix("ful", "ADJ"))
        self.assertEqual(str(kindness.form), "kajnnes")
        self.assertIs(self.grammar.derivation_rule_of(kindness), self.rule)

    def test_removing_the_source_keeps_the_derived_entry(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.lexicon.remove(self.kind, unlink=True)
        self.assertIn(kindness, self.lexicon)
        self.assertIsNone(kindness.derived_from_id)
        self.assertIsNone(self.grammar.derived_from(kindness))
        self.assertIs(self.grammar.derivation_rule_of(kindness), self.rule)
        self.assertEqual(self.lexicon.morphemes_of(kindness), [self.ness])

    def test_removing_the_rule_keeps_the_source_link(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.grammar.remove_derivation_rule(self.rule)
        self.assertIsNone(kindness.derivation_rule_id)
        self.assertIs(self.grammar.derived_from(kindness), self.kind)

    def test_removing_the_affix_removes_the_rule(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.lexicon.remove(self.ness, unlink=True)
        self.assertEqual(self.grammar.derivation_rules, [])
        self.assertIsNone(kindness.derivation_rule_id)
        self.assertIs(self.grammar.derived_from(kindness), self.kind)
        self.assertEqual(self.lexicon.morphemes_of(kindness), [self.kind])

    def test_removing_a_part_of_speech_removes_its_rules(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.grammar.remove_part_of_speech(self.noun)
        self.assertEqual(self.grammar.derivation_rules, [])
        self.assertIsNone(kindness.derivation_rule_id)

    def test_rules_and_links_round_trip(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        grammar = self.round_trip().languages[0].grammar
        rule = grammar.get_derivation_rule(self.rule.id)
        assert rule is not None
        self.assertEqual((rule.source_part_of_speech_id, rule.target_part_of_speech_id, rule.affix_id),
                         (self.adjective.id, self.noun.id, self.ness.id))
        loaded = grammar._lexicon.get(kindness.id)
        assert loaded is not None
        self.assertEqual(loaded.derived_from_id, self.kind.id)
        self.assertIs(grammar.derivation_rule_of(loaded), rule)
        self.assertEqual(loaded.morpheme_ids, (self.kind.id, self.ness.id))

    def test_cleared_links_round_trip_through_patches(self):
        kindness = self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.project.save(self.file)
        self.grammar.remove_derivation_rule(self.rule)
        self.lexicon.remove(self.kind, unlink=True)
        self.project.save(self.file)
        grammar = Project.load(self.file).languages[0].grammar
        self.assertEqual(grammar.derivation_rules, [])
        loaded = grammar._lexicon.get(kindness.id)
        assert loaded is not None
        self.assertIsNone(loaded.derived_from_id)
        self.assertIsNone(loaded.derivation_rule_id)

    def assert_corrupt_without(self, table: ChunkType, id: int):
        # Take one record out of the file by hand, leaving whatever points at it dangling.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        del contents._records[table][id]
        # A Part of Speech's Inflection Classes go with it too.
        if table is ChunkType.PARTS_OF_SPEECH:
            classes = contents._records[ChunkType.INFLECTION_CLASSES]
            for class_id in [c for c, record in classes.items() if getattr(record, "part_of_speech_id") == id]:
                del classes[class_id]
        if table is ChunkType.ENTRIES:
            definitions = contents._records[ChunkType.DEFINITIONS]
            for definition_id in [d for d, record in definitions.items() if getattr(record, "entry_id") == id]:
                del definitions[definition_id]
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_rule_with_missing_affix_is_corrupt(self):
        self.assert_corrupt_without(ChunkType.ENTRIES, self.ness.id)

    def test_rule_with_missing_part_of_speech_is_corrupt(self):
        self.assert_corrupt_without(ChunkType.PARTS_OF_SPEECH, self.noun.id)

    def test_entry_with_missing_rule_is_corrupt(self):
        self.grammar.derive(self.kind, self.rule, ["kindness"])
        self.assert_corrupt_without(ChunkType.DERIVATION_RULES, self.rule.id)

    def test_entry_with_missing_source_is_corrupt(self):
        # A plain word source, so nothing else points at it.
        good = self.lexicon.add("gud", ["good"])
        self.grammar.set_part_of_speech(good, self.adjective)
        self.grammar.derive(good, self.rule, ["goodness"])
        self.assert_corrupt_without(ChunkType.ENTRIES, good.id)

if __name__ == "__main__":
    unittest.main()
