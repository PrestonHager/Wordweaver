# test/test_competing_forms.py
#
# Competing Forms (#89): a daughter with two parents that inherited the same word gets one Entry for it, with an inherited Etymon
# down each link. When the links give it different Forms, it's flagged until you pick one, and the pick is kept as an Exception.

import sys
import tempfile
import unittest
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from descent_fingerprint import link_inputs
from lexicon import Entry, EtymonKind, Form
from recalculation_report_dialog import report_summary
from test.test_inherited_paradigms import InheritedParadigmTestCase  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from wordweaver_project import LanguageKind, Project

class CompetingFormsTestCase(unittest.TestCase):
    """Proto-Test *kata "dog" and *pisu "fish". West voices t between vowels (kada), East voices k (gata).
    The Creole descends from both, so its dog has Competing Forms, /kada/ and /gata/, and its fish doesn't (pisu both ways).
    """

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["p", "t", "k", "g", "d", "s", "m", "a", "i", "u"])
        self.dog = self.proto.lexicon.add("kata", ["dog"])
        self.fish = self.proto.lexicon.add("pisu", ["fish"])
        self.descents = self.project.descents
        self.west = self.project.add_daughter(self.proto, "West")
        self.descents.add_sound_change(self.descents.links_into(self.west)[0], "t > d / V_V")
        self.east = self.project.add_daughter(self.proto, "East")
        self.descents.add_sound_change(self.descents.links_into(self.east)[0], "k > g")
        self.project.recalculate(self.west)
        self.project.recalculate(self.east)
        # East also has a word of its own, which nothing in West shares.
        self.mother = self.east.lexicon.add("mama", ["mother"])
        self.creole = self.project.add_daughter(self.west, "Creole")
        self.west_link = self.descents.links_into(self.creole)[0]
        self.east_link = self.descents.link(self.east, self.creole)

    def tearDown(self):
        self.temp_dir.cleanup()

    def entry(self, gloss: str, language=None) -> Entry:
        return next(e for e in (language or self.creole).lexicon if e.glosses == (gloss,))

    def forms(self) -> list[str]:
        return [str(entry.form) for entry in self.creole.lexicon]

    def form(self, text: str) -> Form:
        return Form.parse(text, self.creole.inventory.symbols)

class TestCompetingForms(CompetingFormsTestCase):
    def test_entries_that_share_an_ancestor_are_joined(self):
        report = self.project.recalculate(self.creole)
        # One Entry each for dog and fish, which both parents inherited from Proto-Test, and one for East's own mother.
        self.assertEqual(self.forms(), ["kada", "pisu", "mama"])
        self.assertEqual(len(report.added), 3)
        dog = self.entry("dog")
        self.assertEqual([(e.kind, e.descent_id) for e in dog.etymons],
                         [(EtymonKind.INHERITED, self.west_link.id), (EtymonKind.INHERITED, self.east_link.id)])
        self.assertEqual([self.descents.earlier_entry(e) for e in dog.etymons],
                         [(self.west, self.entry("dog", self.west)), (self.east, self.entry("dog", self.east))])
        self.assertEqual(len(self.entry("mother").etymons), 1)

    def test_different_forms_are_flagged(self):
        report = self.project.recalculate(self.creole)
        dog, fish = self.entry("dog"), self.entry("fish")
        self.assertEqual([(c.descent, str(c.form)) for c in self.descents.competing_forms(dog)],
                         [(self.west_link, "kada"), (self.east_link, "gata")])
        self.assertTrue(self.descents.is_unpicked(dog))
        # Fish comes from both parents too, but they agree.
        self.assertEqual(len(self.descents.competing_forms(fish)), 2)
        self.assertFalse(self.descents.has_competing_forms(fish))
        self.assertEqual(self.descents.unpicked_entries(self.creole), [dog])
        self.assertEqual(report.competing, (dog,))
        # Until you pick, it has the first parent's Form, and nothing is kept for it.
        self.assertEqual(str(dog.form), "kada")
        self.assertIsNone(self.descents.exception_of(dog))
        self.assertIn("1 Entry has Competing Forms to pick from.", report_summary(self.creole, report))

    def test_a_pick_is_an_exception_that_survives_recalculation(self):
        self.project.recalculate(self.creole)
        dog = self.entry("dog")
        exception = self.descents.pick_form(dog, self.form("gata"))
        self.assertEqual(str(dog.form), "gata")
        self.assertIs(self.descents.exception_of(dog), exception)
        self.assertEqual((exception.descent_id, str(exception.form), exception.definitions), (self.west_link.id, "gata", None))
        self.assertFalse(self.descents.is_unpicked(dog))
        self.assertTrue(self.descents.has_competing_forms(dog))
        self.assertEqual(self.descents.unpicked_entries(self.creole), [])
        # Picking marks the Creole out of date, and Recalculating keeps the pick and clears it.
        self.assertTrue(self.descents.is_out_of_date(self.creole))
        report = self.project.recalculate(self.creole)
        self.assertEqual(report.competing, ())
        self.assertEqual(str(dog.form), "gata")
        self.assertFalse(self.descents.is_out_of_date(self.creole))
        self.assertTrue(self.project.recalculate(self.creole).is_empty)
        # The parents changing doesn't undo it, and the Definitions still come from the first parent.
        self.proto.lexicon.edit(self.dog, glosses=["hound"])
        self.project.recalculate(self.west)
        self.project.recalculate(self.east)
        self.project.recalculate(self.creole)
        self.assertEqual((str(dog.form), dog.glosses), ("gata", ("hound",)))

    def test_removing_the_pick_flags_it_again(self):
        self.project.recalculate(self.creole)
        dog = self.entry("dog")
        exception = self.descents.pick_form(dog, self.form("gata"))
        self.project.recalculate(self.creole)
        self.descents.remove_exception(exception)
        self.assertTrue(self.descents.is_unpicked(dog))
        report = self.project.recalculate(self.creole)
        self.assertEqual(str(dog.form), "kada")
        self.assertEqual(report.competing, (dog,))

    def test_a_hand_edited_form_counts_as_the_pick(self):
        self.project.recalculate(self.creole)
        dog = self.entry("dog")
        self.descents.pick_form(dog, self.form("kaga"))
        self.assertFalse(self.descents.is_unpicked(dog))
        self.project.recalculate(self.creole)
        self.assertEqual(str(dog.form), "kaga")

    def test_recalculating_again_keeps_the_joined_entry(self):
        self.project.recalculate(self.creole)
        ids = [entry.id for entry in self.creole.lexicon]
        report = self.project.recalculate(self.creole)
        self.assertTrue(report.is_empty)
        self.assertEqual(report.competing, (self.entry("dog"),))
        self.assertEqual([entry.id for entry in self.creole.lexicon], ids)
        self.assertEqual(len(self.entry("dog").etymons), 2)

    def test_linking_a_second_parent_later_joins_the_entries_already_there(self):
        project = Project("Later")
        proto = project.add_language("Proto-Test")
        proto.inventory.set_symbols(self.proto.inventory.symbols)
        proto.lexicon.add("kata", ["dog"])
        west = project.add_daughter(proto, "West")
        east = project.add_daughter(proto, "East")
        project.descents.add_sound_change(project.descents.links_into(east)[0], "k > g")
        project.recalculate(west)
        project.recalculate(east)
        creole = project.add_daughter(west, "Creole")
        project.recalculate(creole)
        dog = next(iter(creole.lexicon))
        project.descents.link(east, creole)
        report = project.recalculate(creole)
        self.assertEqual(report.added, ())
        self.assertEqual(report.changed, (dog,))
        self.assertEqual(list(creole.lexicon), [dog])
        self.assertEqual(len(dog.etymons), 2)
        self.assertEqual(report.competing, (dog,))

    def test_a_parent_and_its_own_parent(self):
        # The Creole descends from Proto-Test directly and through West, so both give it the dog.
        creole = self.project.add_daughter(self.proto, "Mixed")
        self.descents.link(self.west, creole)
        self.project.recalculate(creole)
        self.assertEqual([str(e.form) for e in creole.lexicon], ["kata", "pisu"])
        dog = self.entry("dog", creole)
        self.assertEqual([str(c.form) for c in self.descents.competing_forms(dog)], ["kata", "kada"])
        self.assertEqual(self.descents.unpicked_entries(creole), [dog])

    def test_one_parent_never_competes(self):
        self.project.recalculate(self.west)
        self.assertEqual(self.descents.unpicked_entries(self.west), [])
        self.assertFalse(self.descents.has_competing_forms(self.entry("dog", self.west)))

    def test_losing_the_first_parent_entry_takes_the_other(self):
        self.project.recalculate(self.creole)
        dog = self.entry("dog")
        self.west.lexicon.remove(self.entry("dog", self.west))
        report = self.project.recalculate(self.creole)
        self.assertIn(dog, report.changed)
        self.assertEqual(str(dog.form), "gata")
        self.assertEqual([e.descent_id for e in dog.etymons], [self.east_link.id])
        self.assertFalse(self.descents.is_unpicked(dog))
        self.assertTrue(self.project.recalculate(self.creole).is_empty)

    def test_the_fingerprint_reads_the_parents_ancestors(self):
        # Which Entries join depends on what the parents' Entries were inherited from, so that's in each link's fingerprint.
        inputs = list(link_inputs(self.descents, self.east_link))
        east_dog = self.entry("dog", self.east)
        self.assertIn(("ancestors", east_dog.id, (self.dog.id,)), inputs)
        # A daughter with one parent never joins anything, so its fingerprint doesn't have them.
        self.assertFalse(any(part[0] == "ancestors" for part in link_inputs(self.descents, self.descents.links_into(self.west)[0])))  # pyright: ignore[reportIndexIssue]

    def test_round_trip(self):
        self.project.recalculate(self.creole)
        self.descents.pick_form(self.entry("dog"), self.form("gata"))
        self.project.recalculate(self.creole)
        self.project.save(self.file)
        loaded = Project.load(self.file)
        creole = next(language for language in loaded.languages if language.name == "Creole")
        dog = next(e for e in creole.lexicon if e.glosses == ("dog",))
        self.assertEqual(dog.etymons, self.entry("dog").etymons)
        self.assertEqual(str(dog.form), "gata")
        self.assertEqual(str(loaded.descents.exception_of(dog).form), "gata")  # pyright: ignore[reportOptionalMemberAccess]
        self.assertTrue(loaded.descents.has_competing_forms(dog))
        self.assertEqual(loaded.descents.unpicked_entries(creole), [])
        self.assertFalse(loaded.descents.is_out_of_date(creole))
        self.assertTrue(loaded.recalculate(creole).is_empty)

class TestPickingAndIrregularForms(InheritedParadigmTestCase):
    """The foot Creole: Test fronts *fot's plural to føt (foot and feet), and Kin turns f into k, so its foot is kot, plural koti.
    The Creole's own plural rule attaches the suffix it got from Test, which is empty, so it makes fot and kot.

    The Creole descends from both, so foot has Competing Forms, /fot/ and /kot/.
    """

    def setUp(self):
        super().setUp()
        self.give_the_daughter_its_plural_rule()
        self.project.recalculate(self.daughter)
        self.kin = self.project.add_daughter(self.proto, "Kin")
        self.descents.add_sound_change(self.descents.links_into(self.kin)[0], "f > k")
        self.project.recalculate(self.kin)
        self.creole = self.project.add_daughter(self.daughter, "Creole")
        self.descents.link(self.kin, self.creole)
        self.project.recalculate(self.creole)
        # The Creole's plural rule attaches its inherited plural suffix, which is empty, the same as Test's.
        grammar = self.creole.grammar
        noun = grammar.find_part_of_speech("Noun")
        assert noun is not None
        category = grammar.find_category("Number")
        assert category is not None
        plural = next(v for v in category.values if v.name == "plural")
        suffix = next(e for e in self.creole.lexicon if e.glosses == ("PL",))
        grammar.add_inflection_rule(grammar.default_inflection_class(noun), [plural], suffix)
        self.plural_cell = (plural,)
        self.project.recalculate(self.creole)
        self.foot_entry = next(e for e in self.creole.lexicon if e.glosses == ("foot",))

    def plural_form(self) -> str:
        cell = next(c for c in self.creole.grammar.paradigm(self.foot_entry) if c.values == self.plural_cell)
        return str(cell.form)

    def test_unpicked_it_takes_the_first_parents_paradigm(self):
        self.assertEqual([str(c.form) for c in self.descents.competing_forms(self.foot_entry)], ["fot", "kot"])
        self.assertEqual(str(self.foot_entry.form), "fot")
        self.assertEqual(self.plural_form(), "føt")

    def test_picking_a_parents_form_takes_that_parents_paradigm(self):
        self.descents.pick_form(self.foot_entry, Form.parse("kot"))
        report = self.project.recalculate(self.creole)
        self.assertEqual(str(self.foot_entry.form), "kot")
        # Kin's plural is koti, which the Creole's own rule (with its empty suffix) can't make, so the Irregular Form follows Kin's.
        self.assertEqual(len(report.irregular_changed), 1)
        self.assertEqual(self.plural_form(), "koti")
        # Picking Test's Form brings feet back, unlike a hand-edited Form.
        self.descents.pick_form(self.foot_entry, Form.parse("fot"))
        self.project.recalculate(self.creole)
        self.assertEqual(self.plural_form(), "føt")
        self.assertTrue(self.project.recalculate(self.creole).is_empty)

    def test_a_form_neither_parent_gives_inflects_by_the_daughters_rules(self):
        self.descents.pick_form(self.foot_entry, Form.parse("fit"))
        self.project.recalculate(self.creole)
        self.assertEqual(self.plural_form(), "fit")

if __name__ == "__main__":
    unittest.main()
