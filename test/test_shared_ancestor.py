# test/test_shared_ancestor.py

import sys
import tempfile
import unittest
from os import path
from unittest import mock

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent import Descent
from grammar import IrregularOrigin
from language_change import Scope
from lexicon import AffixType, Entry, EtymonKind, Form, MorphemeRole
from shared_ancestor import add_shared_ancestor, same_change, shareable, shared_ancestors, suggested_name, suggestion_text
from sound_change import SoundChange
from wordweaver_project import Language, LanguageKind, Project

SHARED = ("t > c / _i", "a > e", "s > h", "P > b / V_V", "u > o")

class SharedAncestorTestCase(unittest.TestCase):
    """Proto-Test nouns take a plural -i. Its daughters Alpha and Beta both start with the same five Changes:

    0. t > c / _i         (i-umlaut, like foot and feet)
    1. a > e               (turned off)
       [Early]             (on both links, so only one is kept)
    2. s > h               (Sporadic: only pisu)
    3. P > b / V_V         (P is a hand-made Class of p and k, only Verbs)
    4. u > o               (only Entries tagged old)

    Then Alpha has c > t, i > ∅ / _#, [Late Alpha], k > x / {Coda}, and Beta has [Beta], o > ø / _c, P > f (Sporadic: pot), c > t.
    Beta also has a Stage "Pre-Beta" after the first Change.
    Exceptions: Alpha's water keeps /tepa/ at Late Alpha and foot keeps /fyt/ at the end. Beta's dog keeps /kapa/ at Beta,
    and foot keeps /fut/ at the end. Each daughter has a plural suffix of its own, so a cell the Changes make differently is an Irregular Form.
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
        self.descents = self.project.descents

        self.alpha, self.alpha_link, self.alpha_changes = self.daughter("Alpha", ("c > t", "i > ∅ / _#", "k > x / {Coda}"))
        self.beta, self.beta_link, self.beta_changes = self.daughter("Beta", ("o > ø / _c", "P > f", "c > t"))
        self.descents.set_scope(self.beta_changes[6], Scope.sporadic([self.pot]))
        # The names don't have to match, only what the Changes do.
        self.beta_changes[0].name = "i-umlaut"
        self.alpha_early = self.descents.add_stage(self.alpha_link, "Early", 2)
        self.beta_early = self.descents.add_stage(self.beta_link, "Early", 2)
        self.pre_beta = self.descents.add_stage(self.beta_link, "Pre-Beta", 1)
        self.late_alpha = self.descents.add_stage(self.alpha_link, "Late Alpha", 7)
        self.beta_stage = self.descents.add_stage(self.beta_link, "Beta", 5)
        for language in (self.alpha, self.beta):
            self.project.recalculate(language)
            self.own_plural(language)
        self.descents.add_exception(self.inherited(self.water, self.alpha), form=self.form("tepa"), stage=self.late_alpha)
        self.descents.add_exception(self.inherited(self.foot, self.alpha), form=self.form("fyt"))
        self.descents.add_exception(self.inherited(self.dog, self.beta), form=self.form("kapa"), stage=self.beta_stage)
        self.descents.add_exception(self.inherited(self.foot, self.beta), form=self.form("fut"))
        for language in (self.alpha, self.beta):
            self.project.recalculate(language)

    def tearDown(self):
        self.temp_dir.cleanup()

    def daughter(self, name: str, own: tuple[str, ...], shared: tuple[str, ...]=SHARED) -> tuple[Language, Descent, list[SoundChange]]:
        language = self.project.add_daughter(self.proto, name)
        link = self.descents.links_into(language)[0]
        changes = [self.descents.add_sound_change(link, notation) for notation in (*shared, *own)]
        if shared == SHARED:
            changes[1].enabled = False
            self.descents.set_scope(changes[2], Scope.sporadic([self.fish]))
            self.descents.set_scope(changes[3], Scope.regular(parts_of_speech=[self.verb]))
            self.descents.set_scope(changes[4], Scope.regular(tags=[self.old]))
        return language, link, changes

    def own_plural(self, language: Language):
        # A plural suffix -e of the daughter's own.
        dgrammar = language.grammar
        dnoun = dgrammar.find_part_of_speech("Noun")
        category = dgrammar.find_category("Number")
        assert dnoun is not None and category is not None
        dplural = next(v for v in category.values if v.name == "plural")
        plural = language.lexicon.add("e", ["PL"])
        language.lexicon.set_morpheme_role(plural, MorphemeRole.AFFIX, AffixType.SUFFIX)
        dgrammar.add_inflection_rule(dgrammar.default_inflection_class(dnoun), [dplural], plural)

    def noun_root(self, form: str, gloss: str) -> Entry:
        entry = self.proto.lexicon.add(form, [gloss])
        self.proto.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.proto.grammar.set_part_of_speech(entry, self.noun)
        return entry

    def form(self, text: str) -> Form:
        return Form.parse(text, [*self.proto.inventory.symbols, "ø", "c", "y", "x"])

    def inherited(self, earlier: Entry, language: Language) -> Entry:
        return next(e for e in language.lexicon if any(t.kind is EtymonKind.INHERITED and t.earlier_entry_id == earlier.id for t in e.etymons))

    def snapshot(self, language: Language):
        # Every Entry by ID: its Form, Definitions, Paradigm cells, and Irregular Forms with their origins.
        result = {}
        for entry in language.lexicon:
            cells = tuple((tuple(sorted(c.value_ids)), str(c.form)) for c in language.grammar.paradigm(entry))
            irregular = tuple(sorted((tuple(sorted(f.value_ids)), str(f.form), int(f.origin)) for f in language.grammar.irregular_forms_of(entry)))
            result[entry.id] = (str(entry.form), tuple(tuple(d.glosses) for d in entry.definitions), cells, irregular)
        return result

    def snapshots(self, *languages: Language):
        return [self.snapshot(language) for language in languages]

    def grammar_snapshot(self, language: Language):
        # A Language's whole Grammar by record ID: names, Values, Classes, rules, and its settings (#115).
        grammar = language.grammar
        return (tuple((p.id, p.name) for p in grammar.parts_of_speech),
                tuple((c.id, c.name, tuple((v.id, v.name, v.abbreviation) for v in c.values)) for c in grammar.categories),
                tuple((c.id, c.name) for c in grammar.inflection_classes),
                tuple((r.id, r.inflection_class_id, tuple(sorted(r.value_ids)), r.affix_id) for r in grammar.inflection_rules),
                grammar.word_order, grammar.morphological_type)

    def accept(self, name: str="Proto-Alpha-Beta") -> Language:
        [suggestion] = shared_ancestors(self.descents, self.proto)
        return self.project.add_shared_ancestor(suggestion, name)

class TestSuggestion(SharedAncestorTestCase):
    def test_the_daughters_start_where_the_test_expects(self):
        forms = {e.glosses[0]: str(e.form) for e in self.alpha.lexicon}
        self.assertEqual(forms, {"PL": "e", "foot": "fyt", "dog": "kat", "pot": "pot", "sand": "sax", "fish": "pihu", "water": "tepa", "go": "tubu",
                                 "sun": "solo"})
        forms = {e.glosses[0]: str(e.form) for e in self.beta.lexicon}
        self.assertEqual(forms, {"PL": "e", "foot": "fut", "dog": "kapa", "pot": "fot", "sand": "sak", "fish": "pihu", "water": "tapa", "go": "tubu",
                                 "sun": "solo"})
        # In Beta, pot's plural cell comes out føti, which its rules can't make, like foot and feet.
        irregular = self.beta.grammar.irregular_forms_of(self.inherited(self.pot, self.beta))
        self.assertEqual([(str(f.form), f.origin) for f in irregular], [("føti", IrregularOrigin.RECALCULATION)])

    def test_it_finds_the_daughters_that_start_with_the_same_changes(self):
        [suggestion] = shared_ancestors(self.descents)
        self.assertIs(suggestion.parent, self.proto)
        self.assertEqual(suggestion.links, (self.alpha_link, self.beta_link))
        self.assertEqual(suggestion.count, 5)
        # The suggestion shows which Changes are shared, as they are on the first link.
        self.assertEqual(list(suggestion.changes), self.alpha_changes[:5])
        self.assertEqual([c.notation for c in suggestion.changes], list(SHARED))
        self.assertEqual(suggestion_text(self.descents, suggestion), "Alpha and Beta start with the same 5 Changes")
        self.assertEqual(suggested_name(self.descents, suggestion), "Proto-Alpha-Beta")
        self.assertEqual(self.project.shared_ancestors(self.proto), [suggestion])
        self.assertEqual(self.project.shared_ancestors(self.alpha), [])

    def test_nothing_changes_until_it_is_accepted(self):
        before = self.snapshots(self.alpha, self.beta)
        shared_ancestors(self.descents)
        self.assertEqual(len(self.project.languages), 3)
        self.assertEqual(self.snapshots(self.alpha, self.beta), before)
        self.assertFalse(self.descents.is_out_of_date(self.alpha))

    def test_what_counts_as_the_same_change(self):
        a, b = self.alpha_changes, self.beta_changes
        self.assertTrue(all(same_change(x, y) for x, y in zip(a[:5], b[:5])))
        # On and off have to match.
        b[1].enabled = True
        self.assertFalse(same_change(a[1], b[1]))
        self.assertEqual(shared_ancestors(self.descents)[0].count, 1)
        b[1].enabled = False
        # So does the Scope: a Sporadic Change has to pick the same Entries.
        self.descents.set_scope(b[2], Scope.sporadic([self.fish, self.pot]))
        self.assertEqual(shared_ancestors(self.descents)[0].count, 2)
        self.descents.set_scope(b[2], Scope.sporadic([self.fish]))
        # And the notation.
        self.descents.set_notation(b[3], "P > b / V_")
        self.assertEqual(shared_ancestors(self.descents)[0].count, 3)

    def test_no_suggestion_when_nothing_is_shared(self):
        self.descents.set_notation(self.beta_changes[0], "t > s / _i")
        self.assertEqual(shared_ancestors(self.descents), [])
        # Nor for a Language with one daughter, or none.
        self.assertEqual(shared_ancestors(self.descents, self.alpha), [])
        project = Project("Alone")
        project.add_language("Lonely")
        self.assertEqual(project.shared_ancestors(), [])

    def test_an_exception_at_a_stage_stops_the_shared_changes(self):
        # A hand edit at Early is for Alpha only, so the shared Changes stop there and it stays with Alpha.
        go = self.inherited(self.go, self.alpha)
        self.descents.add_exception(go, form=self.form("tuku"), stage=self.alpha_early)
        self.assertEqual(shareable(self.descents, self.alpha_link), 2)
        [suggestion] = shared_ancestors(self.descents)
        self.assertEqual(suggestion.count, 2)
        before = self.snapshots(self.alpha, self.beta)
        middle = self.project.add_shared_ancestor(suggestion, "Middle")
        self.assertEqual(self.descents.exceptions_into(middle), [])
        exception = self.descents.exception_of(go)
        assert exception is not None
        self.assertIs(self.descents.exception_stage(exception), self.alpha_early)
        for language in (self.alpha, self.beta):
            self.project.recalculate(language)
        self.assertEqual(self.snapshots(self.alpha, self.beta), before)

class TestAccepting(SharedAncestorTestCase):
    def test_both_daughters_forms_are_the_same_after_accepting(self):
        before = self.snapshots(self.alpha, self.beta)
        grammar_before = [self.grammar_snapshot(language) for language in (self.alpha, self.beta)]
        middle = self.accept()
        self.assertFalse(self.descents.is_out_of_date(middle))
        for language in (self.alpha, self.beta):
            self.assertTrue(self.descents.is_out_of_date(language))
            report = self.project.recalculate(language)
            self.assertEqual((report.changed, report.added, report.removed), ((), (), ()))
            # Each daughter's Inherited Grammar keeps every record and ID (#115).
            self.assertEqual((report.grammar_added, report.grammar_changed, report.grammar_removed, report.grammar_settings_changed),
                             ((), (), (), ()))
            self.assertEqual((report.irregular_added, report.irregular_changed, report.irregular_removed), ((), (), ()))
            self.assertEqual(report.problems, ())
            self.assertFalse(self.descents.is_out_of_date(language))
        self.assertEqual(self.snapshots(self.alpha, self.beta), before)
        self.assertEqual([self.grammar_snapshot(language) for language in (self.alpha, self.beta)], grammar_before)

    def test_a_language_goes_between_the_parent_and_both_daughters(self):
        middle = self.accept()
        self.assertEqual(middle.name, "Proto-Alpha-Beta")
        self.assertIs(middle.kind, LanguageKind.PROTO_LANGUAGE)
        self.assertEqual(self.descents.daughters(self.proto), [middle])
        self.assertEqual(self.descents.daughters(middle), [self.alpha, self.beta])
        # Both daughters' links keep their IDs.
        self.assertEqual(self.descents.links_into(self.alpha), [self.alpha_link])
        self.assertEqual(self.descents.links_into(self.beta), [self.beta_link])
        # Once accepted, there's nothing left to suggest.
        self.assertEqual(shared_ancestors(self.descents), [])

    def test_the_shared_changes_move_onto_its_link(self):
        middle = self.accept()
        first = self.descents.links_into(middle)[0]
        self.assertEqual(self.descents.changes(first), self.alpha_changes[:5])
        self.assertEqual(self.descents.changes(self.alpha_link), self.alpha_changes[5:])
        self.assertEqual(self.descents.changes(self.beta_link), self.beta_changes[5:])
        # Beta's copies of the shared Changes are gone.
        for change in self.beta_changes[:5]:
            with self.assertRaises(ValueError):
                self.descents.descent_of(change)
        # Beta's later Changes point at the new Language.
        sporadic = self.beta_changes[6]
        self.assertEqual(sporadic.scope.entry_ids, frozenset({self.inherited(self.pot, middle).id}))
        self.assertTrue(all(c.is_live_in(middle) for c in self.descents.changes(self.beta_link)))

    def test_stages_and_exceptions_go_to_their_side(self):
        middle = self.accept()
        first = self.descents.links_into(middle)[0]
        # Beta's Early is the same as Alpha's, so only one is kept.
        self.assertEqual(self.descents.stages(first), [self.pre_beta, self.alpha_early])
        self.assertEqual([s.position for s in self.descents.stages(first)], [1, 2])
        self.assertEqual(self.descents.stages(self.alpha_link), [self.late_alpha])
        self.assertEqual(self.late_alpha.position, 2)
        self.assertEqual(self.descents.stages(self.beta_link), [self.beta_stage])
        self.assertEqual(self.beta_stage.position, 0)
        self.assertEqual(self.descents.exceptions_into(middle), [])
        self.assertEqual({self.descents.entry_of(e).glosses[0] for e in self.descents.exceptions(self.alpha_link)}, {"water", "foot"})
        self.assertEqual({self.descents.entry_of(e).glosses[0] for e in self.descents.exceptions(self.beta_link)}, {"dog", "foot"})
        dog = self.descents.exception_of(self.beta_entry(self.dog))
        assert dog is not None
        self.assertIs(self.descents.exception_stage(dog), self.beta_stage)

    def beta_entry(self, earlier: Entry) -> Entry:
        # Beta's Entry for a Proto-Test Entry, through the new Language now.
        return next(e for e in self.beta.lexicon if any(t.kind is EtymonKind.INHERITED and self.descents.earlier_entry(t) is not None
                                                        and self.inherited_from(self.descents.earlier_entry(t)[1]) == earlier.id for t in e.etymons))  # type: ignore[index]

    def inherited_from(self, entry: Entry) -> int:
        return next(e.earlier_entry_id for e in entry.etymons if e.kind is EtymonKind.INHERITED)

    def test_both_daughters_etymons_point_at_the_new_language(self):
        middle = self.accept()
        for language in (self.alpha, self.beta):
            for entry in (e for e in language.lexicon if e.etymons):
                found = self.descents.earlier_entry(entry.etymons[0])
                assert found is not None
                self.assertIs(found[0], middle)

    def test_a_stale_suggestion_changes_nothing(self):
        [suggestion] = shared_ancestors(self.descents)
        self.descents.set_notation(self.beta_changes[4], "u > a")
        with self.assertRaises(ValueError):
            self.project.add_shared_ancestor(suggestion, "Middle")
        self.assertEqual(len(self.project.languages), 3)
        self.assertEqual(len(self.descents.changes(self.beta_link)), 8)
        with self.assertRaises(ValueError):
            add_shared_ancestor(self.project, type(suggestion)(self.proto, (self.alpha_link,), suggestion.changes), "Middle")

    def test_a_change_that_cannot_be_read_changes_nothing(self):
        before = self.snapshots(self.alpha, self.beta)
        languages = list(self.project.languages)
        # The new Language's Classes are copies, so without them P can't be read in it.
        with mock.patch("promote.copy_sounds"), self.assertRaises(ValueError):
            self.accept()
        self.assertEqual(self.project.languages, languages)
        self.assertEqual(len(self.descents.changes(self.alpha_link)), 8)
        self.assertEqual(len(self.descents.changes(self.beta_link)), 8)
        self.assertEqual(self.descents.parents(self.beta), [self.proto])
        self.assertEqual(self.snapshots(self.alpha, self.beta), before)

    def test_round_trip(self):
        before = self.snapshots(self.alpha, self.beta)
        middle = self.accept()
        self.project.save(self.file)
        loaded = Project.load(self.file)
        by_id = {language.id: language for language in loaded.languages}
        alpha, beta, middle_loaded = by_id[self.alpha.id], by_id[self.beta.id], by_id[middle.id]
        self.assertEqual(loaded.descents.parents(alpha), [middle_loaded])
        self.assertEqual(loaded.descents.parents(beta), [middle_loaded])
        self.assertEqual([c.notation for c in loaded.descents.changes(loaded.descents.links_into(middle_loaded)[0])], list(SHARED))
        self.assertEqual([s.name for s in loaded.descents.stages(loaded.descents.links_into(beta)[0])], ["Beta"])
        for language in (alpha, beta):
            loaded.recalculate(language)
        self.assertEqual(self.snapshots(alpha, beta), before)

class TestThreeDaughters(SharedAncestorTestCase):
    """Alpha and Beta share five Changes, and Gamma shares only the first two with them."""

    def setUp(self):
        super().setUp()
        self.gamma, self.gamma_link, self.gamma_changes = self.daughter("Gamma", ("u > y",), shared=SHARED[:2])
        self.gamma_changes[1].enabled = False
        self.project.recalculate(self.gamma)

    def test_each_shared_run_is_a_suggestion(self):
        suggestions = shared_ancestors(self.descents)
        self.assertEqual([(s.count, [self.descents.daughter_of(l).name for l in s.links]) for s in suggestions],
                         [(5, ["Alpha", "Beta"]), (2, ["Alpha", "Beta", "Gamma"])])
        self.assertEqual(suggestion_text(self.descents, suggestions[1]), "Alpha, Beta and Gamma start with the same 2 Changes")

    def test_accepting_one_then_the_next(self):
        before = self.snapshots(self.alpha, self.beta, self.gamma)
        first = self.project.add_shared_ancestor(shared_ancestors(self.descents)[0], "Alpha-Beta")
        self.assertEqual(self.descents.daughters(self.proto), [self.gamma, first])
        # Now the new Language and Gamma start with the same two Changes, so that's the next suggestion.
        [suggestion] = shared_ancestors(self.descents)
        self.assertEqual(suggestion.links, (self.gamma_link, self.descents.links_into(first)[0]))
        self.assertEqual(suggestion.count, 2)
        top = self.project.add_shared_ancestor(suggestion, "Top")
        self.assertEqual(self.descents.daughters(self.proto), [top])
        self.assertEqual(self.descents.daughters(top), [self.gamma, first])
        self.assertEqual([c.notation for c in self.descents.changes(self.descents.links_into(top)[0])], list(SHARED[:2]))
        self.assertEqual([c.notation for c in self.descents.changes(self.descents.links_into(first)[0])], list(SHARED[2:]))
        for language in (first, self.alpha, self.beta, self.gamma):
            self.project.recalculate(language)
        self.assertEqual(self.snapshots(self.alpha, self.beta, self.gamma), before)
        self.assertEqual([l.name for l in self.descents.ancestors(self.alpha)], ["Alpha-Beta", "Top", "Proto-Test"])

    def test_accepting_all_three_at_once(self):
        before = self.snapshots(self.alpha, self.beta, self.gamma)
        middle = self.project.add_shared_ancestor(shared_ancestors(self.descents)[1], "Common")
        self.assertEqual(self.descents.daughters(middle), [self.alpha, self.beta, self.gamma])
        self.assertEqual(len(self.descents.changes(self.gamma_link)), 1)
        # Alpha and Beta still share three more, so that's suggested next, under the new Language.
        [suggestion] = shared_ancestors(self.descents)
        self.assertIs(suggestion.parent, middle)
        self.assertEqual((suggestion.count, suggestion.links), (3, (self.alpha_link, self.beta_link)))
        for language in (self.alpha, self.beta, self.gamma):
            self.project.recalculate(language)
        self.assertEqual(self.snapshots(self.alpha, self.beta, self.gamma), before)

if __name__ == "__main__":
    unittest.main()
