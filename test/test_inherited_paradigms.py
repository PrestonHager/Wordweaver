# test/test_inherited_paradigms.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import IrregularOrigin, MorphologicalType, WordOrder
from lexicon import AffixType, Form, InfixEdge, MorphemeRole
from wordweaver_project import LanguageKind, Project
from wwformat import ChunkType, FileContents

class InheritedParadigmTestCase(unittest.TestCase):
    """A Proto-Language whose nouns take a plural -i, like Proto-Germanic's *-iz, and a daughter with i-umlaut.

    *fot, plural *foti, becomes føt: t palatalizes before i, o fronts before the palatal, the palatal goes back to t,
    and final i is lost. So the plural cell comes out *føt*, which the daughter's own rules can't make. That's foot and feet.
    *kat, plural *kati, has no o to front, so its plural comes out *kat*, just what the rules make.
    """

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["f", "k", "t", "o", "a", "i"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("Noun")
        self.number = grammar.add_category("Number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular")
        self.plural = grammar.add_value(self.number, "plural")
        self.plural_suffix = self.affix(self.proto, "i", "PL")
        grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [self.plural], self.plural_suffix)
        self.foot = self.root(self.proto, "fot", "foot")
        self.cat = self.root(self.proto, "kat", "cat")
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        changes = [self.descents.add_sound_change(self.link, n) for n in ("t > c / _i", "o > ø / _c", "c > t", "i > ∅ / _#")]
        self.fronting = changes[1]

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, language, form: str, gloss: str):
        entry = language.lexicon.add(form, [gloss])
        language.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return entry

    def root(self, language, form: str, gloss: str):
        entry = language.lexicon.add(form, [gloss])
        language.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        language.grammar.set_part_of_speech(entry, self.noun if language is self.proto else language.grammar.find_part_of_speech("Noun"))
        return entry

    def inherited(self, earlier):
        return next(e for e in self.daughter.lexicon if any(t.earlier_entry_id == earlier.id for t in e.etymons))

    def daughter_value(self, name: str):
        category = self.daughter.grammar.find_category("Number")
        assert category is not None
        return next(v for v in category.values if v.name == name)

    def give_the_daughter_its_plural_rule(self):
        # The daughter's plural suffix is the inherited -i, which final i loss made empty. Its rule attaches that.
        report = self.project.recalculate(self.daughter)
        grammar = self.daughter.grammar
        noun = grammar.find_part_of_speech("Noun")
        assert noun is not None
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [self.daughter_value("plural")], self.inherited(self.plural_suffix))
        return report

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestGrammarOutline(InheritedParadigmTestCase):
    def test_a_daughter_starts_with_the_parents_grammar_outline(self):
        grammar = self.proto.grammar
        verb = grammar.add_part_of_speech("Verb")
        strong = grammar.add_inflection_class(verb, "Strong")
        grammar.rename_inflection_class(grammar.default_inflection_class(verb), "Weak")
        tense = grammar.add_category("Tense", [verb, self.noun])
        grammar.add_value(tense, "past", "PST")
        grammar.word_order = WordOrder.VSO
        grammar.morphological_type = MorphologicalType.FUSIONAL
        daughter = self.project.add_daughter(self.proto, "Later").grammar
        self.assertEqual([p.name for p in daughter.parts_of_speech], ["Noun", "Verb"])
        later_verb = daughter.find_part_of_speech("Verb")
        assert later_verb is not None
        self.assertEqual([(c.name, c.is_default) for c in daughter.inflection_classes_for(later_verb)], [("Weak", True), (strong.name, False)])
        self.assertEqual([c.name for c in daughter.categories], ["Number", "Tense"])
        later_tense = daughter.find_category("Tense")
        assert later_tense is not None
        self.assertEqual([p.name for p in daughter.parts_of_speech_of_category(later_tense)], ["Noun", "Verb"])
        self.assertEqual([(v.name, v.abbreviation) for v in later_tense.values], [("past", "PST")])
        self.assertEqual((daughter.word_order, daughter.morphological_type), (WordOrder.VSO, MorphologicalType.FUSIONAL))
        # It's the daughter's own: new records, and no Inflection rules, since those attach Affixes it doesn't have yet.
        self.assertNotEqual(later_verb.id, verb.id)
        self.assertEqual(daughter.inflection_rules, [])

    def test_recalculation_carries_the_morpheme_role_part_of_speech_and_class_by_name(self):
        grammar = self.proto.grammar
        irregular = grammar.add_inflection_class(self.noun, "Irregular")
        # The daughter was made before this Class, so it only has one because we add it by hand.
        daughter_noun = self.daughter.grammar.find_part_of_speech("Noun")
        assert daughter_noun is not None
        self.daughter.grammar.add_inflection_class(daughter_noun, "Irregular")
        grammar.set_inflection_class(self.foot, irregular)
        report = self.project.recalculate(self.daughter)
        foot, suffix = self.inherited(self.foot), self.inherited(self.plural_suffix)
        daughter_grammar = self.daughter.grammar
        self.assertEqual((foot.morpheme_role, suffix.morpheme_role, suffix.affix_type), (MorphemeRole.ROOT, MorphemeRole.AFFIX, AffixType.SUFFIX))
        noun = daughter_grammar.part_of_speech_of(foot)
        assert noun is not None
        self.assertEqual(noun.name, "Noun")
        self.assertNotEqual(noun.id, self.noun.id)
        foot_class = daughter_grammar.inflection_class_of(foot)
        assert foot_class is not None
        self.assertEqual(foot_class.name, "Irregular")
        self.assertIn(foot, report.added)
        # A change of Part of Speech in the parent reaches the daughter on the next Recalculation, and counts as a change.
        grammar.set_part_of_speech(self.foot, None)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.changed, (foot,))
        self.assertIsNone(foot.part_of_speech_id)

    def test_names_the_daughter_lacks_are_left_off(self):
        grammar = self.proto.grammar
        verb = grammar.add_part_of_speech("Verb")
        go = self.proto.lexicon.add("ka", ["go"])
        grammar.set_part_of_speech(go, verb)
        strong = grammar.add_inflection_class(self.noun, "Strong")
        grammar.set_inflection_class(self.cat, strong)
        self.project.recalculate(self.daughter)
        self.assertIsNone(self.inherited(go).part_of_speech_id)
        cat = self.inherited(self.cat)
        daughter_class = self.daughter.grammar.inflection_class_of(cat)
        assert daughter_class is not None
        self.assertTrue(daughter_class.is_default)

    def test_infixes_keep_their_position_by_class_name(self):
        lexicon, grammar = self.proto.lexicon, self.proto.grammar
        infix = lexicon.add("a", ["INF"])
        lexicon.set_morpheme_role(infix, MorphemeRole.AFFIX, AffixType.INFIX)
        vowels = self.proto.get_class("Vowel")
        assert vowels is not None
        grammar.set_infix_position(infix, InfixEdge.BEFORE_FIRST, vowels)
        self.project.recalculate(self.daughter)
        inherited = self.inherited(infix)
        daughter_class = self.daughter.grammar.infix_class_of(inherited)
        assert daughter_class is not None
        self.assertEqual((inherited.affix_type, inherited.infix_position.edge, daughter_class.name),  # type: ignore[union-attr]
                         (AffixType.INFIX, InfixEdge.BEFORE_FIRST, "Vowel"))
        self.assertIs(daughter_class, self.daughter.get_class("Vowel"))
        # A Class the daughter has no name for leaves the position off.
        odd = self.proto.add_class("Odd")
        grammar.set_infix_position(infix, InfixEdge.AFTER_LAST, odd)
        report = self.project.recalculate(self.daughter)
        self.assertIn(inherited, report.changed)
        self.assertIsNone(inherited.infix_position)

    def test_circumfixes_are_split_again_after_the_changes(self):
        lexicon = self.proto.lexicon
        circumfix = lexicon.add("kati", ["CIRC"])
        lexicon.set_morpheme_role(circumfix, MorphemeRole.AFFIX, AffixType.CIRCUMFIX)
        lexicon.set_circumfix_split(circumfix, 2)
        self.project.recalculate(self.daughter)
        # ka-…-ti evolves part by part into ka-…-t, the same as the whole /kati/ into /kat/, so the split stays after ka.
        inherited = self.inherited(circumfix)
        self.assertEqual(str(inherited.form), "kat")
        self.assertEqual([str(p) for p in inherited.circumfix_parts], ["ka", "t"])  # type: ignore[union-attr]
        # Split as kat-…-i, the back part is lost to final i loss on its own, so there's nowhere left to split it.
        lexicon.set_circumfix_split(circumfix, 3)
        self.project.recalculate(self.daughter)
        self.assertIsNone(inherited.circumfix_split)

class TestRecalculatingParadigms(InheritedParadigmTestCase):
    def test_foot_and_feet(self):
        first = self.give_the_daughter_its_plural_rule()
        report = self.project.recalculate(self.daughter)
        foot, cat = self.inherited(self.foot), self.inherited(self.cat)
        grammar = self.daughter.grammar
        plural = self.daughter_value("plural")
        self.assertEqual((str(foot.form), str(cat.form)), ("fot", "kat"))
        # The plural cell evolved into føt, but the daughter's rules make fot, so it's kept as an Irregular Form.
        [irregular] = grammar.irregular_forms_of(foot)
        self.assertEqual(irregular.origin, IrregularOrigin.RECALCULATION)
        self.assertEqual(str(irregular.form), "føt")
        self.assertEqual(irregular.value_ids, (plural.id,))
        cell = grammar.paradigm(foot)[[plural]]
        self.assertIs(cell.irregular, irregular)
        self.assertEqual(str(cell.regular_form), "fot")
        # The first Recalculation, before the daughter had its plural rule, made it already, so this one only kept it.
        self.assertEqual(first.irregular_added, (irregular,))
        self.assertTrue(report.is_empty)
        # The cat's plural, and every singular, come out just as the rules make them, so they aren't stored.
        self.assertEqual(grammar.irregular_forms_of(cat), [])
        self.assertEqual(str(grammar.paradigm(cat)[[plural]].form), "kat")
        # Doing it again changes nothing.
        again = self.project.recalculate(self.daughter)
        self.assertTrue(again.is_empty)
        self.assertEqual(grammar.irregular_forms_of(foot), [irregular])

    def test_every_cell_is_evolved_from_the_parents_paradigm(self):
        # The parent's own Irregular Forms are cells like any other, so they evolve too.
        self.proto.grammar.set_irregular_form(self.cat, [self.plural], "kiti")
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        cat = self.inherited(self.cat)
        self.assertEqual(str(self.daughter.grammar.paradigm(cat)[[self.daughter_value("plural")]].form), "kit")

    def test_without_daughter_rules_every_changed_cell_is_irregular(self):
        # The daughter's Grammar has no plural rule yet, so its plural is the bare stem, and any plural that evolved differently is kept.
        self.proto.grammar.set_irregular_form(self.cat, [self.plural], "kato")
        report = self.project.recalculate(self.daughter)
        self.assertEqual(sorted(str(f.form) for f in report.irregular_added), ["føt", "kato"])

    def test_recalculating_again_replaces_its_own_and_keeps_hand_made_ones(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        foot, cat = self.inherited(self.foot), self.inherited(self.cat)
        grammar = self.daughter.grammar
        plural = self.daughter_value("plural")
        [irregular] = grammar.irregular_forms_of(foot)
        hand_made = grammar.set_irregular_form(cat, [plural], "kætsə")
        # Turning the fronting off makes feet regular again, so its Recalculation Irregular Form goes.
        fronting = self.fronting
        fronting.enabled = False
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.irregular_removed, (irregular,))
        self.assertEqual(grammar.irregular_forms_of(foot), [])
        self.assertEqual(grammar.irregular_forms_of(cat), [hand_made])
        # Turned back on, it comes back as a new one, and a change to what it evolves into keeps the ID.
        fronting.enabled = True
        report = self.project.recalculate(self.daughter)
        [again] = report.irregular_added
        self.descents.set_notation(fronting, "o > e / _c")
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.irregular_changed, (again,))
        self.assertEqual(str(again.form), "fet")
        self.assertEqual(grammar.irregular_forms_of(foot), [again])
        # A hand edit of a Recalculation one makes it hand-made, so it's kept from then on.
        edited = grammar.set_irregular_form(foot, [plural], "fiːt")
        self.assertIs(edited, again)
        self.assertEqual(edited.origin, IrregularOrigin.HAND_MADE)
        self.descents.remove_change(fronting)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.irregular_removed, ())
        self.assertEqual(str(grammar.paradigm(foot)[[plural]].form), "fiːt")

    def test_cells_the_parent_does_not_have_get_no_irregular_form(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        foot = self.inherited(self.foot)
        grammar = self.daughter.grammar
        # The daughter's own new Value has no cell in the parent to evolve from.
        dual = grammar.add_value(grammar.get_category(self.daughter_value("plural").category_id), "dual")  # type: ignore[arg-type]
        self.project.recalculate(self.daughter)
        self.assertIsNone(grammar.get_irregular_form(foot, [dual]))
        # And renaming the daughter's plural loses the match, so the Irregular Form goes.
        grammar.rename_value(self.daughter_value("plural"), "many")
        report = self.project.recalculate(self.daughter)
        self.assertEqual(len(report.irregular_removed), 1)
        self.assertEqual(grammar.irregular_forms_of(foot), [])

    def test_removing_the_part_of_speech_in_the_parent_removes_them(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        self.proto.grammar.set_part_of_speech(self.foot, None)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(len(report.irregular_removed), 1)
        self.assertEqual(self.daughter.grammar.irregular_forms, [])

    def test_a_cell_that_evolves_into_nothing_stays_regular(self):
        self.give_the_daughter_its_plural_rule()
        self.descents.add_sound_change(self.link, "f > ∅")
        self.descents.add_sound_change(self.link, "ø > ∅")
        self.descents.add_sound_change(self.link, "t > ∅")
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.irregular_added, ())

class TestSaving(InheritedParadigmTestCase):
    def test_round_trip(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        [irregular] = self.daughter.grammar.irregular_forms
        loaded = self.round_trip()
        daughter = loaded.languages[1]
        [again] = daughter.grammar.irregular_forms
        self.assertEqual((again.id, again.entry_id, again.value_ids, again.form, again.origin),
                         (irregular.id, irregular.entry_id, irregular.value_ids, irregular.form, IrregularOrigin.RECALCULATION))
        # The loaded Project is up to date, and Recalculating it keeps the same Irregular Form.
        self.assertTrue(loaded.recalculate(daughter).is_empty)
        self.assertEqual(daughter.grammar.irregular_forms[0].id, irregular.id)
        # The daughter's Grammar outline and its Entries' Parts of Speech were saved too.
        foot = next(e for e in daughter.lexicon if e.id == irregular.entry_id)
        noun = daughter.grammar.part_of_speech_of(foot)
        assert noun is not None
        self.assertEqual(noun.name, "Noun")

    def test_saves_go_through_patches(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        self.project.save(self.file)
        size = path.getsize(self.file)
        self.descents.set_notation(self.fronting, "o > e / _c")
        self.project.recalculate(self.daughter)
        self.project.save(self.file)
        self.assertGreater(path.getsize(self.file), size)
        self.assertLess(path.getsize(self.file) - size, 300)
        [irregular] = Project.load(self.file).languages[1].grammar.irregular_forms
        self.assertEqual(str(irregular.form), "fet")
        self.assertFalse(self.project.is_dirty)

    def test_the_origin_is_saved(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        [record] = contents.records(ChunkType.IRREGULAR_FORMS)
        self.assertEqual(record.origin, int(IrregularOrigin.RECALCULATION))
        self.assertEqual(record.suppletion_root_id, 0)

    def test_old_files_load_with_hand_made_forms(self):
        # Files from before Recalculation have no such origin, so their Irregular Forms are all still hand-made or Suppletion.
        self.proto.grammar.set_irregular_form(self.foot, [self.plural], "fet")
        self.project.save(self.file)
        [irregular] = Project.load(self.file).languages[0].grammar.irregular_forms
        self.assertEqual(irregular.origin, IrregularOrigin.HAND_MADE)

    def test_an_origin_from_a_newer_version_reads_as_hand_made(self):
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents.records(ChunkType.IRREGULAR_FORMS)[0].origin = 99  # type: ignore[assignment]
        bad = path.join(self.temp_dir.name, "newer.wwproj")
        contents.write(bad)
        [irregular] = Project.load(bad).languages[1].grammar.irregular_forms
        self.assertEqual(irregular.origin, IrregularOrigin.HAND_MADE)

if __name__ == "__main__":
    unittest.main()
