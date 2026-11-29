# test/test_leveling.py

import sys
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_fingerprint import link_inputs
from grammar import IrregularOrigin
from grammar_draft import parent_key
from language_change import ChangeKind, Scope
from leveling import DESCRIPTION, NAME, Leveling, stage_paradigm
from lexicon import AffixType, Form, MorphemeRole
from sound_change_catalog import LEVELING, catalog
from test.test_inherited_paradigms import InheritedParadigmTestCase  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from wordweaver_project import LanguageKind, Project

class LevelingTestCase(InheritedParadigmTestCase):
    """The foot and feet Proto-Language, with a second noun, *tot "tooth", whose plural comes out *tøt* the same way.

    Leveling makes those plurals regular, *fot* and *tot*, like feet becoming foots. The daughter's own plural rule attaches
    the inherited -i, which final i loss made empty, so a regular plural is just the stem.
    """

    def setUp(self):
        super().setUp()
        self.tooth = self.root(self.proto, "tot", "tooth")
        self.project.recalculate(self.daughter)

    def plural_of(self, earlier) -> str:
        entry = self.inherited(earlier)
        cell = self.daughter.grammar.paradigm(entry)[[self.daughter_value("plural")]]
        return "".join(cell.form.phonemes)

    def origin_of(self, earlier, value: str="plural") -> IrregularOrigin | None:
        entry = self.inherited(earlier)
        cell = self.daughter.grammar.paradigm(entry)[[self.daughter_value(value)]]
        return cell.irregular.origin if cell.irregular is not None else None

class TestLeveling(LevelingTestCase):
    def test_feet_becomes_foots(self):
        self.assertEqual((self.plural_of(self.foot), self.origin_of(self.foot)), ("føt", IrregularOrigin.RECALCULATION))
        leveling = self.descents.add_leveling(self.link)
        self.assertEqual((leveling.kind, leveling.name, leveling.description, leveling.notation), (ChangeKind.LEVELING, NAME, DESCRIPTION, "level"))
        report = self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.origin_of(self.foot)), ("fot", None))
        self.assertEqual((self.plural_of(self.tooth), self.origin_of(self.tooth)), ("tot", None))
        self.assertEqual(sorted("".join(f.form.phonemes) for f in report.irregular_removed), ["føt", "tøt"])
        self.assertEqual((report.irregular_added, report.irregular_changed), ((), ()))
        # The Forms themselves don't change, and cat never had one to take off.
        self.assertEqual("".join(self.inherited(self.foot).form.phonemes), "fot")
        self.assertEqual(self.plural_of(self.cat), "kat")
        # Recalculating again changes nothing.
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

    def test_it_only_levels_what_the_changes_before_it_made(self):
        # Before the Sound Changes there's nothing irregular yet, so the plural still comes out føt.
        leveling = self.descents.add_leveling(self.link, index=0)
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.origin_of(self.foot)), ("føt", IrregularOrigin.RECALCULATION))
        # After the fronting, the plural is levelled back to the stem plus -i, *foti*, and the later Changes make that fot.
        self.descents.move_change(leveling, 2)
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.origin_of(self.foot)), ("fot", None))
        # Right after t > c, nothing has fronted yet either, so the plural is regular *foti* there, and stays regular.
        self.descents.move_change(leveling, 1)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.plural_of(self.foot), "fot")

    def test_a_sound_change_after_it_can_make_a_new_irregular_form(self):
        # Levelled before final i loss, the plurals are the stem plus -i again: *foti*, *kati*.
        self.descents.add_leveling(self.link, index=3)
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.plural_of(self.cat)), ("fot", "kat"))
        # A Change after the Leveling that only hits the plural makes it irregular again: *kati* becomes *kaki*, then kak.
        self.descents.add_sound_change(self.link, "t > k / _i", index=4)
        report = self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.cat), self.origin_of(self.cat)), ("kak", IrregularOrigin.RECALCULATION))
        self.assertEqual(sorted("".join(f.form.phonemes) for f in report.irregular_added), ["fok", "kak", "tok"])

    def test_turning_it_off_or_removing_it_brings_them_back(self):
        leveling = self.descents.add_leveling(self.link)
        self.project.recalculate(self.daughter)
        leveling.enabled = False
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.plural_of(self.foot), "føt")
        self.assertEqual(len(report.irregular_added), 2)
        leveling.enabled = True
        self.project.recalculate(self.daughter)
        self.descents.remove_change(leveling)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.origin_of(self.tooth), IrregularOrigin.RECALCULATION)

    def test_adding_one_marks_the_daughter_out_of_date(self):
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.descents.add_leveling(self.link)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_another_link_with_one_reads_the_parents_grammar(self):
        # Leveling inflects by the parent's rules, which only the Grammar link's fingerprint has on its own.
        other = self.project.add_language("Other", LanguageKind.PROTO_LANGUAGE)
        link = self.descents.link(other, self.daughter)
        self.assertNotIn(("leveling",), list(link_inputs(self.descents, link)))
        self.descents.add_leveling(link)
        self.assertIn(("leveling",), list(link_inputs(self.descents, link)))
        self.project.recalculate(self.daughter)
        other.grammar.add_part_of_speech("Verb")
        self.assertTrue(self.descents.is_link_out_of_date(link))

    def test_the_parents_own_irregular_forms_are_levelled_too(self):
        # The parent's hand-made plural evolves like any cell, so it comes down as one from Recalculation, and Leveling takes it off.
        self.proto.grammar.set_irregular_form(self.cat, [self.plural], "kiti")
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.cat), self.origin_of(self.cat)), ("kit", IrregularOrigin.RECALCULATION))
        self.descents.add_leveling(self.link)
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.cat), self.origin_of(self.cat)), ("kat", None))

class TestScope(LevelingTestCase):
    def test_a_sporadic_one_only_levels_the_entries_it_picks(self):
        self.descents.add_leveling(self.link, scope=Scope.sporadic([self.tooth]))
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.plural_of(self.tooth)), ("føt", "tot"))

    def test_filters(self):
        tags = self.project.tags
        assert tags is not None
        rare = tags.add("rare")
        self.proto.lexicon.tag(self.foot, rare)
        leveling = self.descents.add_leveling(self.link, scope=Scope.regular(tags=[rare]))
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.plural_of(self.tooth)), ("fot", "tøt"))
        # By Inflection Class: tooth goes in a Class of its own, with the same plural rule, and only that Class is levelled.
        grammar = self.proto.grammar
        strong = grammar.add_inflection_class(self.noun, "Strong")
        grammar.add_inflection_rule(strong, [self.plural], self.plural_suffix)
        grammar.set_inflection_class(self.tooth, strong)
        self.descents.set_scope(leveling, Scope.regular(inflection_classes=[strong]))
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.plural_of(self.tooth)), ("føt", "tot"))
        # By Part of Speech: every noun.
        self.descents.set_scope(leveling, Scope.regular(parts_of_speech=[self.noun]))
        self.project.recalculate(self.daughter)
        self.assertEqual((self.plural_of(self.foot), self.plural_of(self.tooth)), ("fot", "tot"))

    def test_a_scope_that_is_not_the_parents_adds_nothing(self):
        other = Project("Other").add_language("Other").lexicon.add("pa", ["x"])
        with self.assertRaises(ValueError):
            self.descents.add_leveling(self.link, scope=Scope.sporadic([other.id + 1000]))
        self.assertEqual([c.notation for c in self.descents.changes(self.link)], ["t > c / _i", "o > ø / _c", "c > t", "i > ∅ / _#"])

class TestHandMade(LevelingTestCase):
    def setUp(self):
        super().setUp()
        grammar = self.daughter.grammar
        foot = self.inherited(self.foot)
        self.hand_made = grammar.set_irregular_form(foot, [self.daughter_value("singular")], "fut")
        root = self.daughter.lexicon.add("ka", ["tooth"])
        self.daughter.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        self.suppletion = grammar.set_irregular_form(self.inherited(self.tooth), [self.daughter_value("singular")], "ka", suppletion_root=root)

    def test_a_regular_scope_leaves_hand_made_ones_and_suppletion(self):
        self.descents.add_leveling(self.link)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.origin_of(self.foot, "singular"), IrregularOrigin.HAND_MADE)
        self.assertEqual(self.origin_of(self.tooth, "singular"), IrregularOrigin.SUPPLETION)
        self.assertEqual((self.origin_of(self.foot), self.origin_of(self.tooth)), (None, None))
        self.assertNotIn(self.hand_made, report.irregular_removed)
        self.assertNotIn(self.suppletion, report.irregular_removed)

    def test_a_sporadic_scope_that_names_the_entry_takes_them_off_too(self):
        self.descents.add_leveling(self.link, scope=Scope.sporadic([self.foot, self.tooth]))
        report = self.project.recalculate(self.daughter)
        self.assertEqual([self.origin_of(e, v) for e in (self.foot, self.tooth) for v in ("singular", "plural")], [None] * 4)
        self.assertIn(self.hand_made, report.irregular_removed)
        self.assertIn(self.suppletion, report.irregular_removed)
        self.assertEqual(self.plural_of(self.foot), "fot")

    def test_one_that_names_another_entry_leaves_them(self):
        self.descents.add_leveling(self.link, scope=Scope.sporadic([self.cat]))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.origin_of(self.foot, "singular"), IrregularOrigin.HAND_MADE)
        self.assertEqual(self.origin_of(self.foot), IrregularOrigin.RECALCULATION)

    def test_a_regular_one_after_a_sporadic_one_still_takes_them_off(self):
        self.descents.add_leveling(self.link, scope=Scope.sporadic([self.foot]))
        self.descents.add_leveling(self.link)
        self.project.recalculate(self.daughter)
        self.assertIsNone(self.origin_of(self.foot, "singular"))
        self.assertEqual(self.origin_of(self.tooth, "singular"), IrregularOrigin.SUPPLETION)

    def test_an_entry_whose_exception_keeps_its_form_is_left_alone(self):
        # Its Form is a hand edit, so it inflects by the daughter's rules already, and its hand-made ones are the user's.
        foot = self.inherited(self.foot)
        self.descents.add_exception(foot, form=Form(("f", "a", "t")))
        self.descents.add_leveling(self.link, scope=Scope.sporadic([self.foot]))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.origin_of(self.foot, "singular"), IrregularOrigin.HAND_MADE)

class TestStages(LevelingTestCase):
    def test_a_stage_after_it_has_the_levelled_paradigm(self):
        leveling = self.descents.add_leveling(self.link, index=2)
        before = self.descents.add_stage(self.link, "Before", 2)
        after = self.descents.add_stage(self.link, "After", 3)
        self.assertEqual(self.descents.changes_after(before)[0], leveling)
        foot_before = self.descents.stage_language(before).entry(self.foot)
        foot_after = self.descents.stage_language(after).entry(self.foot)
        assert foot_before is not None and foot_after is not None
        self.assertIsNone(foot_before.leveled)
        assert foot_after.leveled is not None
        cell = self.proto.grammar.paradigm(self.foot)[[self.plural]]
        # At the Stage, the plural is the stem plus -i again. The Forms of the Entries themselves don't change.
        self.assertEqual(foot_after.leveled.form(cell), Form(("f", "o", "t", "i")))
        self.assertEqual(foot_after.form, foot_before.form)

    def test_stage_paradigm(self):
        # A prefix, a suffix, and a Root change, each by the Forms at that point along the link.
        grammar = self.proto.grammar
        case = grammar.add_category("Case", [self.noun])
        nominative = grammar.add_value(case, "nominative")
        genitive = grammar.add_value(case, "genitive")
        prefix = self.proto.lexicon.add("ka", ["GEN"])
        self.proto.lexicon.set_morpheme_role(prefix, MorphemeRole.AFFIX, AffixType.PREFIX)
        noun_class = grammar.default_inflection_class(self.noun)
        grammar.add_inflection_rule(noun_class, [genitive], prefix)
        grammar.add_root_change_rule(noun_class, [self.plural], "o", "i", index=0)
        draft = self.descents.evolve_language(self.link, until=1)
        cells = stage_paradigm(draft, self.foot)
        key = lambda *values: frozenset(parent_key(v.id) for v in values)
        self.assertEqual("".join(cells[key(self.singular, nominative)].phonemes), "fot")
        self.assertEqual("".join(cells[key(self.plural, nominative)].phonemes), "fit")
        self.assertEqual("".join(cells[key(self.singular, genitive)].phonemes), "kafot")
        self.assertEqual("".join(cells[key(self.plural, genitive)].phonemes), "kafit")
        # An Entry with no Part of Speech has no cells.
        self.assertEqual(stage_paradigm(draft, self.plural_suffix), {})

class TestSaving(LevelingTestCase):
    def test_round_trip(self):
        leveling = self.descents.add_leveling(self.link, "Analogical leveling", "plurals go regular", index=1,
                                              scope=Scope.sporadic([self.foot], parts_of_speech=[self.noun]))
        leveling.enabled = False
        self.descents.add_leveling(self.link)
        self.project.recalculate(self.daughter)
        loaded = self.round_trip()
        link = loaded.descents.links_into(next(l for l in loaded.languages if l.id == self.daughter.id))[0]
        changes = loaded.descents.changes(link)
        self.assertEqual([c.notation for c in changes], ["t > c / _i", "level", "o > ø / _c", "c > t", "i > ∅ / _#", "level"])
        first = changes[1]
        assert isinstance(first, Leveling)
        self.assertEqual((first.id, first.name, first.description, first.enabled), (leveling.id, "Analogical leveling", "plurals go regular", False))
        self.assertEqual(first.scope.entry_ids, frozenset({self.foot.id}))
        self.assertEqual([p.name for p in first.scope.parts_of_speech], ["Noun"])
        self.assertTrue(changes[5].enabled)
        # The loaded Project is up to date, and Recalculating it changes nothing.
        daughter = next(l for l in loaded.languages if l.id == self.daughter.id)
        self.assertFalse(loaded.descents.is_out_of_date(daughter))
        self.assertTrue(loaded.recalculate(daughter).is_empty)

    def test_saves_go_through_patches(self):
        self.project.save(self.file)
        self.descents.add_leveling(self.link)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        link = loaded.descents.links_into(next(l for l in loaded.languages if l.id == self.daughter.id))[0]
        self.assertIsInstance(loaded.descents.changes(link)[-1], Leveling)

class TestCatalog(LevelingTestCase):
    def test_it_is_in_the_catalog_and_adds_a_leveling(self):
        entry = next(e for e in catalog(None) if e.name == "Leveling")
        self.assertEqual((entry.kind, entry.description, entry.template), (LEVELING, DESCRIPTION, "level"))
        self.assertTrue(entry.note)
        self.assertEqual(entry.read(self.descents, self.link), [])
        [added] = entry.add_to(self.descents, self.link, 0)
        assert isinstance(added, Leveling)
        self.assertEqual((added.name, added.description), ("Leveling", DESCRIPTION))
        self.assertIs(self.descents.changes(self.link)[0], added)

if __name__ == "__main__":
    unittest.main()
