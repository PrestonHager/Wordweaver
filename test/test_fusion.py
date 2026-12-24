# test/test_fusion.py
#
# Fusion merges two Affixes used together into one portmanteau Affix, so agglutinative grammar becomes fusional (#123).

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from fusion import FusionChange, affix_text, fusion_candidates
from grammar import MorphologicalType
from grammar_exception import GrammarContent
from descent_exception import EntryContent
from language_change import ChangeKind, Scope
from lexicon import AffixType, Form, MorphemeRole
from sound_change_catalog import FUSION, catalog
from sound_context import Context
from wordweaver_project import CorruptFileError, LanguageKind, Project
from wwformat import ChunkType, FileContents

class FusionTestCase(unittest.TestCase):
    """A Proto-Language whose verbs take a past suffix -ta and then a plural suffix -pi, like kata-ta-pi, and a daughter that fuses them."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["k", "t", "p", "f", "b", "a", "e", "i"])
        grammar = self.proto.grammar
        grammar.morphological_type = MorphologicalType.AGGLUTINATIVE
        self.verb = grammar.add_part_of_speech("Verb")
        self.tense = grammar.add_category("Tense", [self.verb])
        self.present = grammar.add_value(self.tense, "present")
        self.past = grammar.add_value(self.tense, "past")
        self.number = grammar.add_category("Number", [self.verb])
        self.singular = grammar.add_value(self.number, "singular")
        self.plural = grammar.add_value(self.number, "plural")
        self.ta = self.affix("ta", "PST")
        self.pi = self.affix("pi", "PL")
        self.verbs = grammar.default_inflection_class(self.verb)
        self.past_rule = grammar.add_inflection_rule(self.verbs, [self.past], self.ta)
        self.plural_rule = grammar.add_inflection_rule(self.verbs, [self.plural], self.pi)
        self.kata = self.proto.lexicon.add("kata", ["cut"])
        grammar.set_part_of_speech(self.kata, self.verb)
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]

    def tearDown(self):
        self.temp_dir.cleanup()

    def affix(self, form: str, gloss: str, affix_type: AffixType=AffixType.SUFFIX):
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, affix_type)
        return entry

    def fuse(self, **kwargs) -> FusionChange:
        return self.descents.add_fusion(self.link, self.ta, self.pi, "Fusion", "two Affixes merge into one", **kwargs)

    def inherited(self, earlier):
        return next(e for e in self.daughter.lexicon if any(t.earlier_entry_id == earlier.id for t in e.etymons))

    def fused_affix(self, change: FusionChange):
        # The daughter's Affix the Fusion made, found by its key (see Entry.made_by).
        return next(e for e in self.daughter.lexicon if e.made_by == change.made_by)

    def cells(self, entry):
        # Each cell by its Values' abbreviations, with its Form and the Forms of the Affixes its rules attached.
        grammar = self.daughter.grammar
        return {".".join(v.abbreviation for v in cell.values): (str(cell.form), [str(grammar.affix_of(r).form) for r in cell.rules])
                for cell in grammar.paradigm(entry)}

    def rule_values(self):
        # Each daughter rule as its Values' abbreviations and its Affix's Form, in order.
        grammar = self.daughter.grammar
        return [(tuple(v.abbreviation for v in grammar.values_of_rule(r)), str(grammar.affix_of(r).form)) for r in grammar.inflection_rules]

    def ids(self):
        grammar = self.daughter.grammar
        return [e.id for e in self.daughter.lexicon], [r.id for r in grammar.inflection_rules], [v.id for c in grammar.categories for v in c.values]

    def reload(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestFusion(FusionTestCase):
    def test_two_suffixes_fuse_into_one_affix_and_rule(self):
        change = self.fuse()
        self.assertIs(change.kind, ChangeKind.FUSION)
        self.assertEqual(change.notation, "-ta + -pi > -tapi")
        self.assertEqual(self.descents.changes(self.link), [change])
        report = self.descents.recalculate(self.daughter)
        fused = self.fused_affix(change)
        self.assertIn(fused, report.added)
        self.assertEqual(str(fused.form), "tapi")
        self.assertEqual((fused.morpheme_role, fused.affix_type), (MorphemeRole.AFFIX, AffixType.SUFFIX))
        self.assertEqual(fused.glosses, ("PST.PL",))
        # It's made by the Change, like a Morpheme a Reanalysis splits off, so it has no Etymon of its own.
        self.assertEqual((fused.made_by, fused.etymons), ((change.id, 1), ()))
        self.assertIs(self.descents.made_by(fused), change)
        # One rule marks past and plural together with the fused Affix. -ta and -pi only mark the cells without the other's Value.
        self.assertEqual(self.rule_values(), [(("PST", "PL"), "tapi"), (("PST", "SG"), "ta"), (("PRS", "PL"), "pi")])
        # The two Affixes still come down, since the cells with only one of the Values use them.
        self.assertEqual(str(self.inherited(self.ta).form), "ta")
        self.assertEqual(str(self.inherited(self.pi).form), "pi")

    def test_the_fused_affixes_say_what_they_stand_for(self):
        self.assertEqual(self.descents.fused_affixes(self.daughter), [])
        change = self.fuse()
        self.descents.recalculate(self.daughter)
        [fused] = self.descents.fused_affixes(self.daughter)
        grammar = self.daughter.grammar
        values = {v.abbreviation: v.id for c in grammar.categories for v in c.values}
        self.assertEqual((fused.change, fused.affix, fused.value_ids), (change, self.fused_affix(change), (frozenset({values["PST"], values["PL"]}),)))
        self.assertEqual((fused.change.first, fused.change.second), (self.ta, self.pi))

    def test_fusion_turns_an_agglutinative_paradigm_fusional(self):
        self.descents.recalculate(self.daughter)
        kata = self.inherited(self.kata)
        # Before, past plural stacks two Affixes, one per Value.
        self.assertEqual(self.cells(kata)["PST.PL"], ("katatapi", ["ta", "pi"]))
        self.fuse()
        self.descents.recalculate(self.daughter)
        # After, every marked cell has one Affix that marks a tense and a number at once, and the Forms are what they were.
        self.assertEqual(self.cells(kata), {"PRS.SG": ("kata", []), "PRS.PL": ("katapi", ["pi"]), "PST.SG": ("katata", ["ta"]),
                                            "PST.PL": ("katatapi", ["tapi"])})
        self.assertEqual(self.daughter.grammar.irregular_forms_of(kata), [])
        # The Morphological Type is the user's label, so it isn't set (#126 points out when it doesn't fit).
        self.assertIs(self.daughter.grammar.morphological_type, MorphologicalType.AGGLUTINATIVE)

    def test_the_form_joins_the_evolved_forms_and_later_changes_run_on_it(self):
        self.descents.add_sound_change(self.link, "p > f")
        change = self.fuse()
        self.descents.add_sound_change(self.link, "i > e")
        self.descents.recalculate(self.daughter)
        self.assertEqual(str(self.fused_affix(change).form), "tafe")
        kata = self.inherited(self.kata)
        self.assertEqual(self.cells(kata)["PST.PL"], ("katatafe", ["tafe"]))
        self.assertEqual(self.daughter.grammar.irregular_forms_of(kata), [])

    def test_a_given_form_and_gloss(self):
        change = self.fuse(form="tep", gloss="PST.PL.ACT")
        self.assertEqual(change.notation, "-ta + -pi > -tep")
        self.descents.recalculate(self.daughter)
        fused = self.fused_affix(change)
        self.assertEqual((str(fused.form), fused.glosses), ("tep", ("PST.PL.ACT",)))
        # The parent's past plural cell evolves to katatapi, which the daughter's rules no longer make, so it's an Irregular Form (ADR 0002).
        kata = self.inherited(self.kata)
        [irregular] = self.daughter.grammar.irregular_forms_of(kata)
        self.assertEqual(str(irregular.form), "katatapi")
        self.descents.set_fusion(change, self.ta, self.pi)
        self.assertEqual((change.form, change.gloss), (None, ""))
        self.descents.recalculate(self.daughter)
        self.assertEqual((str(fused.form), fused.glosses), ("tapi", ("PST.PL",)))
        self.assertEqual(self.daughter.grammar.irregular_forms_of(kata), [])

    def test_prefixes_fuse_in_written_order(self):
        grammar = self.proto.grammar
        noun = grammar.add_part_of_speech("Noun")
        grammar.link_category(self.number, noun)
        case = grammar.add_category("Case", [noun])
        grammar.add_value(case, "nominative")
        accusative = grammar.add_value(case, "accusative")
        plural_prefix, accusative_prefix = self.affix("ki", "PL", AffixType.PREFIX), self.affix("e", "ACC", AffixType.PREFIX)
        nouns = grammar.default_inflection_class(noun)
        grammar.add_inflection_rule(nouns, [self.plural], plural_prefix)
        grammar.add_inflection_rule(nouns, [accusative], accusative_prefix)
        word = self.proto.lexicon.add("pat", ["stone"])
        grammar.set_part_of_speech(word, noun)
        # The plural goes on first, so the accusative is outside it: e-ki-pat.
        self.assertIn((accusative_prefix, plural_prefix), fusion_candidates(self.proto))
        change = self.descents.add_fusion(self.link, accusative_prefix, plural_prefix)
        self.assertEqual(change.notation, "e- + ki- > eki-")
        self.descents.recalculate(self.daughter)
        self.assertEqual(str(self.fused_affix(change).form), "eki")
        self.assertEqual(self.fused_affix(change).glosses, ("ACC.PL",))
        pat = self.inherited(word)
        self.assertEqual(self.cells(pat)["PL.ACC"], ("ekipat", ["eki"]))
        self.assertEqual(self.cells(pat)["PL.NOM"], ("kipat", ["ki"]))
        self.assertEqual(self.daughter.grammar.irregular_forms_of(pat), [])

    def test_a_three_value_category_narrows_to_each_other_value(self):
        dual = self.proto.grammar.add_value(self.number, "dual")
        self.proto.grammar.move_value(dual, 1)
        self.fuse()
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.rule_values(), [(("PST", "PL"), "tapi"), (("PST", "SG"), "ta"), (("PST", "DU"), "ta"), (("PRS", "PL"), "pi")])
        kata = self.inherited(self.kata)
        self.assertEqual(self.cells(kata)["PST.DU"], ("katata", ["ta"]))

    def test_other_rules_are_left_alone(self):
        grammar = self.proto.grammar
        mood = grammar.add_category("Mood", [self.verb])
        grammar.add_value(mood, "indicative")
        subjunctive = grammar.add_value(mood, "subjunctive")
        grammar.add_inflection_rule(self.verbs, [subjunctive], self.affix("e", "SBJV"))
        self.fuse()
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.rule_values()[-1], (("SBJV",), "e"))
        kata = self.inherited(self.kata)
        self.assertEqual(self.cells(kata)["PST.PL.SBJV"], ("katatapie", ["tapi", "e"]))

    def test_affixes_never_used_together_change_nothing(self):
        other = self.affix("ki", "DIM")
        change = self.descents.add_fusion(self.link, self.ta, other)
        self.descents.recalculate(self.daughter)
        self.assertFalse(any(e.made_by is not None for e in self.daughter.lexicon))
        self.assertEqual(self.rule_values(), [(("PST",), "ta"), (("PL",), "pi")])

    def test_ids_stay_the_same_over_two_recalculations(self):
        self.fuse()
        self.descents.recalculate(self.daughter)
        ids = self.ids()
        report = self.descents.recalculate(self.daughter)
        self.assertTrue(report.is_empty, report)
        self.assertEqual(self.ids(), ids)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_turning_it_off_or_removing_it_undoes_it(self):
        change = self.fuse()
        self.descents.recalculate(self.daughter)
        fused = self.fused_affix(change)
        change.enabled = False
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.descents.recalculate(self.daughter)
        self.assertIn(fused, report.removed)
        self.assertNotIn(fused, self.daughter.lexicon)
        self.assertEqual(self.rule_values(), [(("PST",), "ta"), (("PL",), "pi")])
        change.enabled = True
        self.descents.recalculate(self.daughter)
        self.descents.remove_change(change)
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.rule_values(), [(("PST",), "ta"), (("PL",), "pi")])
        self.assertEqual(len(self.daughter.lexicon), 3)

    def test_it_stops_counting_when_an_affix_is_gone_or_no_longer_fits(self):
        change = self.fuse()
        self.proto.lexicon.set_morpheme_role(self.pi, MorphemeRole.AFFIX, AffixType.PREFIX)
        self.assertEqual(self.descents.changes(self.link), [])
        self.proto.lexicon.set_morpheme_role(self.pi, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.assertEqual(self.descents.changes(self.link), [change])
        self.proto.lexicon.remove(self.pi)
        self.assertEqual(self.descents.changes(self.link), [])

    def test_only_two_different_prefixes_or_suffixes_fuse(self):
        prefix = self.affix("ki", "DIM", AffixType.PREFIX)
        for first, second in ((self.ta, self.ta), (self.ta, prefix), (self.ta, self.kata)):
            with self.subTest(first=str(first.form), second=str(second.form)):
                with self.assertRaises(ValueError):
                    self.descents.add_fusion(self.link, first, second)
        daughter_affix = self.daughter.lexicon.add("su", ["X"])
        with self.assertRaises(ValueError):
            self.descents.add_fusion(self.link, self.ta, daughter_affix)
        change = self.fuse()
        with self.assertRaises(ValueError):
            self.descents.set_fusion(change, self.ta, prefix)
        self.assertEqual((change.first, change.second), (self.ta, self.pi))
        self.assertEqual(self.descents.changes(self.link), [change])

    def test_candidates_are_affixes_used_together(self):
        self.affix("ki", "DIM")
        self.assertEqual(fusion_candidates(self.proto), [(self.ta, self.pi)])
        self.assertEqual(self.descents.fusion_candidates(self.link), [(self.ta, self.pi)])
        self.assertEqual((affix_text("ta", AffixType.SUFFIX), affix_text(Form(["k", "i"]), AffixType.PREFIX)), ("-ta", "ki-"))

    def test_scope_picks_the_inflection_classes(self):
        grammar = self.proto.grammar
        strong = grammar.add_inflection_class(self.verb, "Strong")
        grammar.add_inflection_rule(strong, [self.past], self.ta)
        grammar.add_inflection_rule(strong, [self.plural], self.pi)
        change = self.fuse()
        self.descents.set_scope(change, Scope.regular(inflection_classes=[strong]))
        self.descents.recalculate(self.daughter)
        daughter = self.daughter.grammar
        classes = {c.name: [(tuple(v.abbreviation for v in daughter.values_of_rule(r)), str(daughter.affix_of(r).form)) for r in c.rules]
                   for c in daughter.inflection_classes}
        self.assertEqual(classes["Default"], [(("PST",), "ta"), (("PL",), "pi")])
        self.assertEqual(classes["Strong"], [(("PST", "PL"), "tapi"), (("PST", "SG"), "ta"), (("PRS", "PL"), "pi")])

    def test_grammar_exceptions_on_the_fused_rule_survive(self):
        self.fuse()
        self.descents.recalculate(self.daughter)
        grammar = self.daughter.grammar
        fused_rule = grammar.inflection_rules[0]
        before = GrammarContent.of(grammar)
        vowel = next(c for c in self.daughter.classes if c.name.casefold().startswith("vowel"))
        grammar.set_inflection_condition(fused_rule, Context(vowel, None))
        [exception] = self.descents.keep_grammar_edits(self.daughter, before)
        ids = self.ids()
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.ids(), ids)
        self.assertEqual(str(grammar.inflection_rules[0].condition), str(Context(vowel, None)))
        self.assertIn(exception, self.descents.grammar_exceptions(self.link))
        # Removing the fused rule stays removed too.
        before = GrammarContent.of(grammar)
        grammar.remove_inflection_rule(grammar.inflection_rules[0])
        self.descents.keep_grammar_edits(self.daughter, before)
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.rule_values(), [(("PST", "SG"), "ta"), (("PRS", "PL"), "pi")])

    def test_the_fused_affix_follows_its_change(self):
        change = self.fuse()
        self.descents.recalculate(self.daughter)
        fused = self.fused_affix(change)
        # Like any Entry a Change makes, it isn't inherited from a parent Entry, so it has no Exception.
        # Recalculating makes it again from the Change, which is where its Form and Gloss are edited.
        self.assertIsNone(self.descents.computed(fused))
        before = EntryContent.of(fused)
        self.daughter.lexicon.edit(fused, form=Form.parse("tapu"))
        self.assertIsNone(self.descents.keep_edits(fused, before))
        self.descents.recalculate(self.daughter)
        self.assertEqual(str(fused.form), "tapi")
        self.descents.set_fusion(change, self.ta, self.pi, "tapu", "PST.PL")
        self.descents.recalculate(self.daughter)
        self.assertIs(self.fused_affix(change), fused)
        self.assertEqual(str(fused.form), "tapu")

    def test_words_built_from_both_affixes_are_built_from_the_fused_one(self):
        # A Root and a word built from it with both Affixes in written order, and another with only one of them, or the other way round.
        lexicon = self.proto.lexicon
        root = lexicon.add("kat", ["cut"])
        lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        both = lexicon.add("kattapi", ["cuts"])
        lexicon.set_morphemes(both, [root, self.ta, self.pi])
        reversed_ = lexicon.add("katpita", ["cut off"])
        lexicon.set_morphemes(reversed_, [root, self.pi, self.ta])
        self.descents.recalculate(self.daughter)
        change = self.fuse()
        report = self.descents.recalculate(self.daughter)
        fused = self.fused_affix(change)
        root_down, ta_down, pi_down = self.inherited(root), self.inherited(self.ta), self.inherited(self.pi)
        self.assertEqual(self.inherited(both).morpheme_ids, (root_down.id, fused.id))
        self.assertEqual(self.inherited(reversed_).morpheme_ids, (root_down.id, pi_down.id, ta_down.id))
        # The report has the parent's breakdown for each word whose breakdown isn't the parent's any more (#125 uses it).
        self.assertEqual(report.old_breakdown(self.inherited(both)), (root_down.id, ta_down.id, pi_down.id))
        # Turning the Fusion off puts the old breakdown back.
        change.enabled = False
        self.descents.recalculate(self.daughter)
        self.assertEqual(self.inherited(both).morpheme_ids, (root_down.id, ta_down.id, pi_down.id))

    def test_a_stage_after_it_has_the_fused_affix(self):
        self.descents.add_sound_change(self.link, "p > f")
        early = self.descents.add_stage(self.link, "Early", 1)
        self.fuse()
        late = self.descents.add_stage(self.link, "Late")
        self.assertIsNone(next((d for d in self.descents.stage_lexicon(early) if d.made_by is not None), None))
        [made] = [d for d in self.descents.stage_lexicon(late) if d.made_by is not None]
        self.assertEqual(str(made.form), "tafi")
        stage_grammar = self.descents.stage_grammar(late)
        self.assertEqual([len(r.value_keys) for r in stage_grammar.rules], [2, 2, 2])

    def test_a_changed_form_or_gloss_puts_the_daughter_out_of_date(self):
        change = self.fuse()
        self.descents.recalculate(self.daughter)
        self.descents.set_fusion(change, self.ta, self.pi, gloss="X")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.descents.recalculate(self.daughter)
        self.descents.set_fusion(change, self.ta, self.pi, form="tep", gloss="X")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))

    def test_it_round_trips(self):
        change = self.fuse(form="tep", gloss="PST.PL.ACT")
        change.enabled = False
        plain = self.descents.add_fusion(self.link, self.ta, self.pi)
        self.descents.set_scope(plain, Scope.regular(parts_of_speech=[self.verb]))
        self.descents.recalculate(self.daughter)
        loaded = self.reload()
        link = loaded.descents.links_into(loaded.languages[1])[0]
        first, second = loaded.descents.changes(link)
        self.assertIsInstance(first, FusionChange)
        assert isinstance(first, FusionChange) and isinstance(second, FusionChange)
        self.assertEqual((first.id, first.first.id, first.second.id, str(first.form), first.gloss, first.enabled, first.name, first.description),
                         (change.id, self.ta.id, self.pi.id, "tep", "PST.PL.ACT", False, "Fusion", "two Affixes merge into one"))
        self.assertEqual((second.form, second.gloss, second.enabled, [p.id for p in second.scope.parts_of_speech]), (None, "", True, [self.verb.id]))
        self.assertFalse(loaded.descents.is_out_of_date(loaded.languages[1]))
        # The fused Affix's Etymon names the Change, which loads fine, and Recalculating the loaded Project changes nothing.
        self.assertTrue(loaded.descents.recalculate(loaded.languages[1]).is_empty)

    def test_corrupt_fusions(self):
        self.fuse()
        self.project.save(self.file)
        cases = {"missing": lambda r: setattr(r, "fusion_second_affix_id", 999999), "same": lambda r: setattr(r, "fusion_second_affix_id", self.ta.id),
                 "blank form": lambda r: setattr(r, "fusion_keeps_form", True)}
        for name, corrupt in cases.items():
            with self.subTest(name):
                contents = FileContents.read(self.file)
                for record in contents.records(ChunkType.LANGUAGE_CHANGES):
                    corrupt(record)
                broken = path.join(self.temp_dir.name, f"{name}.wwproj")
                contents.write(broken)
                with self.assertRaises(CorruptFileError):
                    Project.load(broken)

    def test_it_is_in_the_catalog(self):
        [entry] = [e for e in catalog(None) if e.name == "Fusion"]
        self.assertEqual(entry.kind, FUSION)
        self.assertTrue(entry.description)
        self.assertEqual(entry.template, "-ta + -pi > -tapi")
        self.assertNotIn(entry, catalog())

if __name__ == '__main__':
    unittest.main()
