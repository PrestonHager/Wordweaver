# test/test_promote.py

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_exception import DefinitionContent
from grammar import IrregularOrigin
from language_change import Scope
from lexicon import AffixType, Entry, EtymonKind, Form, MorphemeRole
from promote import promotion_plan, split_link
from sound_change import SoundChange
from wordweaver_project import LanguageKind, Project

class PromotionTestCase(unittest.TestCase):
    """Proto-Test nouns take a plural -i, and the link into Test runs, in order:

    0. t > c / _i         (i-umlaut, like foot and feet)
    1. o > ø / _c
       [Early Test]
    2. c > t
       [Middle Test]
    3. a > e               (turned off)
    4. s > h               (Sporadic: only pisu)
    5. P > b / V_V         (P is a hand-made Class of p and k, only Verbs)
       [Late Test]
    6. u > o               (only Entries tagged old)
    7. i > ∅ / _#
    8. k > x / {Coda}      (needs the parent's Syllable Structures)

    Exceptions: dog keeps /kita/ at Early Test, fish keeps /pusu/ at Middle Test, and a new Definition there too,
    water keeps /tapa/ at Late Test, and foot keeps /fyt/ at the end.
    """

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        proto = self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        proto.inventory.set_symbols(["f", "k", "t", "p", "s", "h", "b", "o", "a", "i", "u", "e"])
        stop = proto.add_class("Plosive", "P")
        stop.add("p")
        stop.add("k")
        proto.phonotactics.add_syllable_structure("(C)V(C)")
        grammar = proto.grammar
        self.noun = grammar.add_part_of_speech("Noun")
        self.verb = grammar.add_part_of_speech("Verb")
        number = grammar.add_category("Number", [self.noun])
        grammar.add_value(number, "singular")
        self.plural = grammar.add_value(number, "plural")
        suffix = proto.lexicon.add("i", ["PL"])
        proto.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.suffix = suffix
        grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [self.plural], suffix)
        self.old = self.project.tags.add("old")
        self.foot = self.noun_root("fot", "foot")
        self.dog = self.noun_root("kat", "dog")
        self.pot = self.noun_root("pot", "pot")
        self.fish = proto.lexicon.add("pisu", ["fish"])
        self.water = proto.lexicon.add("tapa", ["water"])
        self.go = proto.lexicon.add("tuku", ["go"])
        grammar.set_part_of_speech(self.go, self.verb)
        self.sun = proto.lexicon.add("sulu", ["sun"])
        proto.lexicon.add("sak", ["sand"])
        proto.lexicon.tag(self.sun, self.old)

        self.daughter = self.project.add_daughter(proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        add = lambda notation: self.descents.add_sound_change(self.link, notation)
        self.changes = [add(n) for n in ("t > c / _i", "o > ø / _c", "c > t", "a > e", "s > h", "P > b / V_V", "u > o", "i > ∅ / _#",
                                         "k > x / {Coda}")]
        self.changes[3].enabled = False
        self.descents.set_scope(self.changes[4], Scope.sporadic([self.fish]))
        self.descents.set_scope(self.changes[5], Scope.regular(parts_of_speech=[self.verb]))
        self.descents.set_scope(self.changes[6], Scope.regular(tags=[self.old]))
        self.early = self.descents.add_stage(self.link, "Early Test", 2)
        self.stage = self.descents.add_stage(self.link, "Middle Test", 3)
        self.late = self.descents.add_stage(self.link, "Late Test", 6)
        self.project.recalculate(self.daughter)
        # The daughter has a plural suffix -e of its own, so a cell the Changes make differently is an Irregular Form.
        dgrammar = self.daughter.grammar
        dnoun = dgrammar.find_part_of_speech("Noun")
        category = dgrammar.find_category("Number")
        assert dnoun is not None and category is not None
        dplural = next(v for v in category.values if v.name == "plural")
        plural = self.daughter.lexicon.add("e", ["PL"])
        self.daughter.lexicon.set_morpheme_role(plural, MorphemeRole.AFFIX, AffixType.SUFFIX)
        dgrammar.add_inflection_rule(dgrammar.default_inflection_class(dnoun), [dplural], plural)

        self.descents.add_exception(self.inherited(self.dog), form=self.form("kita"), stage=self.early)
        self.descents.add_exception(self.inherited(self.fish), form=self.form("pusu"), stage=self.stage)
        self.descents.add_exception(self.inherited(self.fish), definitions=[*self.content(self.inherited(self.fish)), self.definition("trout")])
        self.descents.add_exception(self.inherited(self.water), form=self.form("tapa"), stage=self.late)
        self.descents.add_exception(self.inherited(self.foot), form=self.form("fyt"))
        self.project.recalculate(self.daughter)

    def tearDown(self):
        self.temp_dir.cleanup()

    def noun_root(self, form: str, gloss: str) -> Entry:
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.proto.grammar.set_part_of_speech(entry, self.noun)
        return entry

    def form(self, text: str) -> Form:
        return Form.parse(text, [*self.proto.inventory.symbols, "ø", "c", "y", "x"])

    def content(self, entry: Entry) -> list[DefinitionContent]:
        return [DefinitionContent.of(d) for d in entry.definitions]

    def definition(self, gloss: str) -> DefinitionContent:
        return DefinitionContent((gloss,))

    def inherited(self, earlier: Entry, language=None) -> Entry:
        language = language or self.daughter
        return next(e for e in language.lexicon if any(t.kind is EtymonKind.INHERITED and t.earlier_entry_id == earlier.id for t in e.etymons))

    def snapshot(self, project: Project | None=None, daughter=None):
        # Every daughter Entry by ID: its Form, Definitions, Paradigm cells, and Irregular Forms with their origins.
        daughter = daughter or self.daughter
        result = {}
        for entry in daughter.lexicon:
            cells = tuple((tuple(sorted(c.value_ids)), str(c.form)) for c in daughter.grammar.paradigm(entry))
            irregular = tuple(sorted((tuple(sorted(f.value_ids)), str(f.form), int(f.origin)) for f in daughter.grammar.irregular_forms_of(entry)))
            result[entry.id] = (str(entry.form), tuple(tuple(d.glosses) for d in entry.definitions), cells, irregular)
        return result

    def grammar_snapshot(self, daughter=None):
        # The daughter's whole Grammar by record ID: names, Values, Classes, rules, and its settings (#115).
        grammar = (daughter or self.daughter).grammar
        return (tuple((p.id, p.name) for p in grammar.parts_of_speech),
                tuple((c.id, c.name, tuple((v.id, v.name, v.abbreviation) for v in c.values)) for c in grammar.categories),
                tuple((c.id, c.name) for c in grammar.inflection_classes),
                tuple((r.id, r.inflection_class_id, tuple(sorted(r.value_ids)), r.affix_id) for r in grammar.inflection_rules),
                grammar.word_order, grammar.morphological_type)

class TestPromotion(PromotionTestCase):
    def test_the_daughter_starts_where_the_test_expects(self):
        forms = {str(e.form): e.glosses[0] for e in self.daughter.lexicon}
        self.assertEqual({v: k for k, v in forms.items()}, {"PL": "e", "foot": "fyt", "dog": "kita", "pot": "pot", "sand": "sax", "fish": "puhu", "water": "tapa", "go": "tubu",
                                 "sun": "solo"})
        # pot's plural cell comes out pøt, which the daughter's rules can't make, like foot and feet.
        irregular = self.daughter.grammar.irregular_forms_of(self.inherited(self.pot))
        self.assertEqual([(str(f.form), f.origin) for f in irregular], [("pøt", IrregularOrigin.RECALCULATION)])
        # foot keeps its Form at the end, and dog at a Stage, so neither has any.
        self.assertEqual(self.daughter.grammar.irregular_forms_of(self.inherited(self.foot)), [])
        self.assertEqual(self.daughter.grammar.irregular_forms_of(self.inherited(self.dog)), [])

    def test_every_daughter_form_is_the_same_after_promotion_and_recalculation(self):
        before = self.snapshot()
        grammar_before = self.grammar_snapshot()
        middle = self.project.promote_stage(self.stage)
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.snapshot(), before)
        # The daughter's Inherited Grammar keeps every record and ID, and its Paradigms (in the snapshot) stay the same (#115).
        self.assertEqual(self.grammar_snapshot(), grammar_before)
        self.assertEqual((report.grammar_added, report.grammar_changed, report.grammar_removed, report.grammar_settings_changed), ((), (), (), ()))
        self.assertEqual(report.changed, ())
        self.assertEqual(report.added, ())
        self.assertEqual(report.removed, ())
        self.assertEqual((report.irregular_added, report.irregular_changed, report.irregular_removed), ((), (), ()))
        self.assertEqual(report.problems, ())
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        self.assertFalse(self.descents.is_out_of_date(middle))

    def test_a_language_goes_between_the_parent_and_the_daughter(self):
        middle = self.project.promote_stage(self.stage)
        self.assertEqual(middle.name, "Middle Test")
        self.assertIs(middle.kind, LanguageKind.PROTO_LANGUAGE)
        self.assertIn(middle, self.project.languages)
        self.assertEqual(self.descents.parents(self.daughter), [middle])
        self.assertEqual(self.descents.parents(middle), [self.proto])
        self.assertEqual(self.descents.daughters(self.proto), [middle])
        # The daughter's link keeps its ID, and the link into the new Language is new.
        self.assertIs(self.descents.links_into(self.daughter)[0], self.link)
        self.assertNotEqual(self.descents.links_into(middle)[0].id, self.link.id)

    def test_the_changes_on_each_side_stay_in_order(self):
        middle = self.project.promote_stage(self.stage)
        first = self.descents.links_into(middle)[0]
        self.assertEqual([c.id for c in self.descents.changes(first)], [c.id for c in self.changes[:3]])
        self.assertEqual([c.id for c in self.descents.changes(self.link)], [c.id for c in self.changes[3:]])
        self.assertEqual([c.notation for c in self.descents.changes(self.link)], [c.notation for c in self.changes[3:]])
        self.assertFalse(self.descents.changes(self.link)[0].enabled)

    def test_the_later_changes_point_at_the_new_language(self):
        middle = self.project.promote_stage(self.stage)
        sporadic, verbs, tagged = self.descents.changes(self.link)[1:4]
        self.assertEqual(sporadic.scope.entry_ids, frozenset({self.inherited(self.fish, middle).id}))
        self.assertEqual(verbs.scope.parts_of_speech, frozenset({middle.grammar.find_part_of_speech("Verb")}))
        self.assertEqual(tagged.scope.tags, frozenset({self.old}))
        self.assertIn(self.old.id, self.inherited(self.sun, middle).tag_ids)
        assert isinstance(verbs, SoundChange)
        classes = verbs.rule.classes
        self.assertTrue(classes and all(any(c is k for k in middle.classes) for c in classes))
        self.assertEqual(middle.get_class("Plosive").symbols, ["k", "p"])
        self.assertEqual([s.notation for s in middle.phonotactics.syllable_structures], ["(C)V(C)"])

    def test_stages_go_to_their_side(self):
        middle = self.project.promote_stage(self.stage)
        first = self.descents.links_into(middle)[0]
        self.assertEqual(self.descents.stages(first), [self.early])
        self.assertEqual(self.descents.stages(self.link), [self.late])
        self.assertEqual(self.early.position, 2)
        self.assertEqual(self.late.position, 3)
        with self.assertRaises(ValueError):
            self.descents.descent_of_stage(self.stage)

    def test_exceptions_at_or_before_the_stage_move_into_the_new_language(self):
        plan = promotion_plan(self.descents, self.stage)
        self.assertEqual((plan.before, plan.after, plan.moved, plan.stays), (3, 6, 2, 2))
        middle = self.project.promote_stage(self.stage)
        first = self.descents.links_into(middle)[0]
        moved = {self.descents.entry_of(e).glosses[0]: e for e in self.descents.exceptions(first)}
        self.assertEqual(set(moved), {"dog", "fish"})
        self.assertIs(self.descents.exception_stage(moved["dog"]), self.early)
        self.assertIsNone(self.descents.exception_stage(moved["fish"]))
        stays = {self.descents.entry_of(e).glosses[0] for e in self.descents.exceptions(self.link)}
        self.assertEqual(stays, {"water", "foot"})
        # They're hand edits in the new Language now, so its Entries have them.
        self.assertEqual(str(self.inherited(self.fish, middle).form), "pusu")
        self.assertEqual([d.glosses for d in self.inherited(self.fish, middle).definitions], [("fish",), ("trout",)])
        self.assertEqual(str(self.inherited(self.dog, middle).form), "kita")

    def test_the_new_lexicon_is_the_stage_lexicon(self):
        stage_forms = {d.earlier.id: str(d.form) for d in self.descents.stage_lexicon(self.stage)}
        middle = self.project.promote_stage(self.stage)
        forms = {self.inherited_from(e): str(e.form) for e in middle.lexicon}
        stage_forms[self.fish.id] = "pusu"
        self.assertEqual(forms, stage_forms)

    def inherited_from(self, entry: Entry) -> int:
        return next(e.earlier_entry_id for e in entry.etymons if e.kind is EtymonKind.INHERITED)

    def test_the_daughters_etymons_point_at_the_new_language(self):
        middle = self.project.promote_stage(self.stage)
        for entry in (e for e in self.daughter.lexicon if e.etymons):
            found = self.descents.earlier_entry(entry.etymons[0])
            assert found is not None
            self.assertIs(found[0], middle)
        self.assertEqual(len(self.daughter.lexicon), len(self.proto.lexicon) + 1)

    def test_the_daughter_is_out_of_date_until_recalculated(self):
        self.project.promote_stage(self.stage)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_promoting_the_first_and_last_stages(self):
        before = self.snapshot()
        self.project.promote_stage(self.late)
        self.project.promote_stage(self.early)
        # Middle Test is on the link between the two new Languages now.
        self.project.promote_stage(self.stage)
        for language in self.project.languages[2:]:
            self.project.recalculate(language)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual([language.name for language in self.descents.ancestors(self.daughter)],
                         ["Late Test", "Middle Test", "Early Test", "Proto-Test"])

    def test_a_stage_at_the_start_or_the_end(self):
        start = self.descents.add_stage(self.link, "Start", 0)
        end = self.descents.add_stage(self.link, "End")
        before = self.snapshot()
        first = self.project.promote_stage(start, name="Copy")
        self.assertEqual(self.descents.changes(self.descents.links_into(first)[0]), [])
        last = self.project.promote_stage(end)
        self.assertEqual(self.descents.changes(self.descents.links_into(self.daughter)[0]), [])
        for language in (first, last, self.daughter):
            self.project.recalculate(language)
        self.assertEqual(self.snapshot(), before)

    def test_round_trip(self):
        before = self.snapshot()
        middle = self.project.promote_stage(self.stage)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        daughter = next(l for l in loaded.languages if l.id == self.daughter.id)
        middle_loaded = next(l for l in loaded.languages if l.id == middle.id)
        self.assertEqual(loaded.descents.parents(daughter), [middle_loaded])
        self.assertEqual(len(loaded.descents.exceptions_into(middle_loaded)), 2)
        loaded.recalculate(daughter)
        self.assertEqual(self.snapshot(daughter=daughter), before)

class TestSplitLink(PromotionTestCase):
    def test_splitting_at_a_position_keeps_every_form(self):
        before = self.snapshot()
        middle = split_link(self.project, self.link, 3, "Split", LanguageKind.LANGUAGE)
        self.assertIs(middle.kind, LanguageKind.LANGUAGE)
        # Without a Stage, the ones at the split stay with the daughter, at the start of its link, and their Exceptions stay too.
        self.assertEqual(self.descents.stages(self.link), [self.stage, self.late])
        self.assertEqual(self.stage.position, 0)
        self.assertEqual({self.descents.entry_of(e).glosses[0] for e in self.descents.exceptions_into(middle)}, {"dog"})
        self.project.recalculate(self.daughter)
        self.assertEqual(self.snapshot(), before)

    def test_a_change_that_cannot_be_read_changes_nothing(self):
        before = self.snapshot()
        languages = list(self.project.languages)
        # The new Language's Classes are copies, so a Class only the parent has makes the later Change unreadable.
        from unittest import mock
        with mock.patch("promote.copy_sounds"), self.assertRaises(ValueError):
            split_link(self.project, self.link, 3, "Split")
        self.assertEqual(self.project.languages, languages)
        self.assertEqual(len(self.descents.changes(self.link)), 9)
        self.assertEqual(self.descents.parents(self.daughter), [self.proto])
        self.assertEqual(self.snapshot(), before)

    def test_competing_forms_keep_sensible_etymons(self):
        # A second parent that also inherited the Proto-Test words, so Test's Entries have two inherited Etymons.
        other = self.project.add_daughter(self.proto, "Sister")
        self.project.recalculate(other)
        self.descents.link(other, self.daughter)
        self.project.recalculate(self.daughter)
        entry = self.inherited(self.go)
        self.assertEqual(sum(1 for e in entry.etymons if e.kind is EtymonKind.INHERITED), 2)
        self.assertTrue(self.descents.is_unpicked(entry))
        self.descents.pick_form(entry, self.form("tuku"))
        self.project.recalculate(self.daughter)
        before = self.snapshot()
        middle = self.project.promote_stage(self.stage)
        languages = [self.descents.earlier_entry(e)[0].name for e in entry.etymons if e.kind is EtymonKind.INHERITED]  # type: ignore[index]
        self.assertEqual(languages, [middle.name, "Sister"])
        self.project.recalculate(self.daughter)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.descents.is_unpicked(entry))

    def test_a_followed_loanword_stays(self):
        lender = self.project.add_language("Lender")
        lender.inventory.set_symbols(["m", "a"])
        word = lender.lexicon.add("ma", ["mother"])
        loan = self.descents.borrow(word, self.daughter, follows_source=True)
        form = str(loan.form)
        self.project.promote_stage(self.stage)
        self.assertIn(loan, self.daughter.lexicon)
        self.assertIsNone(loan.etymons[0].descent_id)
        self.project.recalculate(self.daughter)
        self.assertEqual(str(loan.form), form)

class TestRulesOnly(PromotionTestCase):
    """A kept Form that isn't a pick gives its own Entry no Recalculation Irregular Forms. Since #115 that doesn't reach down the family:
    the new Language inherits the parent's Inflection rules, so its cells for a kept Form are history its daughter can inherit."""

    def test_only_the_entry_with_the_kept_form_inflects_by_rules(self):
        middle = self.project.promote_stage(self.stage)
        dog = self.inherited(self.dog, middle)
        pot = self.inherited(self.pot, middle)
        self.assertTrue(self.descents.inflects_by_rules(dog))
        self.assertFalse(self.descents.inflects_by_rules(pot))
        self.assertFalse(self.descents.inflects_by_rules(self.inherited(dog)))
        self.assertEqual(middle.grammar.irregular_forms_of(dog), [])
        # The new Language has the parent's rules, so the daughter has the same Irregular Forms as before, and nothing to Recalculate.
        self.assertTrue(self.project.recalculate(self.daughter).is_empty)

    def test_the_fingerprint_has_no_rules_only_lines(self):
        from descent_fingerprint import link_inputs
        self.project.promote_stage(self.stage)
        self.assertFalse(any(isinstance(part, tuple) and part[0] == "rules only" for part in link_inputs(self.descents, self.link)))

if __name__ == "__main__":
    unittest.main()
