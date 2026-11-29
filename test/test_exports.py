# test/test_exports.py

import tempfile
import unittest
import uuid
import xml.etree.ElementTree as ET

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue]  lxml has no type stubs.

from exports import export_lift, lift_writing_system
from lexicon import AffixType, MorphemeRole
from wordweaver_project import Project

SCHEMA = path.join(path.dirname(__file__), "fixtures", "lift", "lift-0.13.rng")

def senses(entry: ET.Element) -> list[list[str]]:
    # Each sense's Glosses, in order.
    return [[text(gloss) for gloss in sense.findall("gloss")] for sense in entry.findall("sense")]

def text(element: ET.Element | None) -> str:
    # The text of a LIFT form-content element, like a gloss or a form.
    assert element is not None
    found = element.find("text")
    assert found is not None
    return found.text or ""

def forms(element: ET.Element | None) -> dict[str, str]:
    # A multitext element's forms, by writing system.
    assert element is not None
    return {form.get("lang", ""): text(form) for form in element.findall("form")}

class TestLiftExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = etree.RelaxNG(etree.parse(SCHEMA))

    def setUp(self):
        self.project, self.proto, self.language, self.latin = self.make_project()
        self.lexicon = self.language.lexicon

    def make_project(self):
        project = Project("Test Project")
        project.gloss_language = "fr"
        proto = project.add_language("Proto-Test")
        proto.inventory.set_symbols(["t", "s", "a", "i", "k", "ʃ"])
        language = project.add_daughter(proto, "Testish")
        latin = project.scripts.add_from_preset("Latin")
        orthography = language.orthographies.add("Romanization", latin)
        for phonemes, spelled in (("ʃ", "sh"), ("s", "s"), ("t", "t"), ("a", "a"), ("i", "i"), ("k", "k")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(spelled))
        return project, proto, language, latin

    def export(self) -> ET.Element:
        data = export_lift(self.project, self.language)
        # Every export has to pass the LIFT 0.13 schema, or FieldWorks won't open it.
        document = etree.fromstring(data)
        self.assertTrue(self.schema.validate(document), self.schema.error_log)
        return ET.fromstring(data)

    def entries(self) -> list[ET.Element]:
        return self.export().findall("entry")

    def test_schema_catches_bad_lift(self):
        # So a passing export means something: an element LIFT doesn't have fails.
        self.assertFalse(self.schema.validate(etree.fromstring(b'<lift version="0.13"><entry><headword/></entry></lift>')))
        self.assertFalse(self.schema.validate(etree.fromstring(b'<lift version="0.15"/>')))

    def test_empty_lexicon(self):
        root = self.export()
        self.assertEqual(root.tag, "lift")
        self.assertEqual(root.get("version"), "0.13")
        self.assertTrue((root.get("producer") or "").startswith("Wordweaver"))
        self.assertEqual(root.findall("entry"), [])

    def test_entry_has_spelling_form_and_glosses(self):
        noun = self.language.grammar.add_part_of_speech("noun")
        water = self.lexicon.add("sasa", ["eau", "rivière"], description="De l'eau douce.")
        self.language.grammar.set_part_of_speech(water, noun)
        [entry] = self.entries()
        self.assertEqual(forms(entry.find("lexical-unit")), {"qaa-x-testish": "sasa"})
        self.assertEqual(forms(entry.find("pronunciation")), {"qaa-fonipa-x-testish": "sasa"})
        [sense] = entry.findall("sense")
        self.assertEqual([(gloss.get("lang"), text(gloss)) for gloss in sense.findall("gloss")], [("fr", "eau"), ("fr", "rivière")])
        self.assertEqual(forms(sense.find("definition")), {"fr": "De l'eau douce."})
        grammatical_info = sense.find("grammatical-info")
        assert grammatical_info is not None
        self.assertEqual(grammatical_info.get("value"), "noun")

    def test_spelling_uses_the_primary_orthography(self):
        other = self.language.orthographies.add("Other", self.latin)
        other.add_rule("ʃ", other.parse_graphemes("x"))
        other.add_rule("i", other.parse_graphemes("y"))
        self.lexicon.add("ʃi", ["poisson"])
        self.assertEqual(forms(self.entries()[0].find("lexical-unit")), {"qaa-x-testish": "shi"})
        self.language.orthographies.primary = other
        self.assertEqual(forms(self.entries()[0].find("lexical-unit")), {"qaa-x-testish": "xy"})

    def test_form_stands_in_for_a_spelling_with_gaps(self):
        # No rule spells /ə/, and the second Language has no Orthography at all.
        self.language.inventory.set_symbols(["t", "s", "a", "i", "k", "ʃ", "ə"])
        self.lexicon.add("tə", ["toi"])
        self.assertEqual(forms(self.entries()[0].find("lexical-unit")), {"qaa-fonipa-x-testish": "tə"})
        self.proto.lexicon.add("ka", ["main"])
        [entry] = ET.fromstring(export_lift(self.project, self.proto)).findall("entry")
        self.assertEqual(forms(entry.find("lexical-unit")), {"qaa-fonipa-x-prototes": "ka"})

    def test_unfinished_entry_has_no_lexical_unit(self):
        self.lexicon.add("", ["voir"])
        [entry] = self.entries()
        self.assertIsNone(entry.find("lexical-unit"))
        self.assertIsNone(entry.find("pronunciation"))
        self.assertEqual(senses(entry), [["voir"]])

    def test_polysemy_gives_senses_on_one_entry(self):
        path_entry = self.lexicon.add("sati", ["chemin"])
        self.lexicon.add_definition(path_entry, ["voyage"], description="Un long chemin.")
        self.lexicon.add_definition(path_entry, ["route", "piste"])
        [entry] = self.entries()
        self.assertEqual(senses(entry), [["chemin"], ["voyage"], ["route", "piste"]])
        self.assertEqual([forms(sense.find("definition")) if sense.find("definition") is not None else {} for sense in entry.findall("sense")],
                         [{}, {"fr": "Un long chemin."}, {}])
        sense_ids = [sense.get("id") for sense in entry.findall("sense")]
        self.assertEqual(len(set(sense_ids)), 3)

    def test_part_of_speech_is_on_every_sense(self):
        verb = self.language.grammar.add_part_of_speech("verb")
        go = self.lexicon.add("ki", ["aller"])
        self.lexicon.add_definition(go, ["partir"])
        self.language.grammar.set_part_of_speech(go, verb)
        [entry] = self.entries()
        self.assertEqual([info.get("value") for info in entry.iter("grammatical-info")], ["verb", "verb"])

    def test_homophones_stay_separate_entries(self):
        shore = self.lexicon.add("sat", ["rive"])
        vault = self.lexicon.add("sat", ["banque"])
        self.lexicon.add("tak", ["toit"])
        entries = self.entries()
        self.assertEqual([entry.get("guid") for entry in entries[:2]], [str(e) for e in (self._guid(shore.id), self._guid(vault.id))])
        self.assertEqual([senses(entry) for entry in entries], [[["rive"]], [["banque"]], [["toit"]]])
        # They're numbered as homographs, like FieldWorks does, and a word on its own isn't.
        self.assertEqual([entry.get("order") for entry in entries], ["1", "2", None])

    def test_etymons(self):
        cat = self.proto.lexicon.add("kata", ["chat"])
        self.proto.lexicon.add_definition(cat, ["félin"])
        self.project.recalculate(self.language)
        lender = self.project.add_language("Lender")
        lender.inventory.set_symbols(["t", "a", "i", "k"])
        tea = lender.lexicon.add("tiki", ["thé"])
        self.project.borrow(tea, self.language)
        sun = self.lexicon.add("sa", ["soleil"])
        self.lexicon.set_morpheme_role(sun, MorphemeRole.ROOT)
        flower = lender.lexicon.add("taka", ["tournesol"])
        self.project.calque(flower, self.language, [sun])
        entries = {senses(entry)[0][0]: entry for entry in self.entries()}
        etymologies = {gloss: [(e.get("type"), e.get("source"), forms(e), [text(g) for g in e.findall("gloss")]) for e in entry.findall("etymology")]
                       for gloss, entry in entries.items()}
        self.assertEqual(etymologies["chat"], [("proto", "Proto-Test", {"qaa-fonipa-x-prototes": "kata"}, ["chat"])])
        self.assertEqual(etymologies["thé"], [("borrowed", "Lender", {"qaa-fonipa-x-lender": "tiki"}, ["thé"])])
        self.assertEqual(etymologies["tournesol"], [("calque", "Lender", {"qaa-fonipa-x-lender": "taka"}, ["tournesol"])])
        self.assertEqual(etymologies["soleil"], [])

    def test_removed_earlier_entry_leaves_out_its_etymology(self):
        lender = self.project.add_language("Lender")
        tea = lender.lexicon.add("tiki", ["thé"])
        self.project.borrow(tea, self.language)
        lender.lexicon.remove(tea)
        [entry] = self.entries()
        self.assertEqual(entry.findall("etymology"), [])
        self.assertEqual(senses(entry), [["thé"]])

    def test_morph_types(self):
        root = self.lexicon.add("sat", ["racine"])
        self.lexicon.set_morpheme_role(root, MorphemeRole.ROOT)
        suffix = self.lexicon.add("i", ["PL"])
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        prefix = self.lexicon.add("ka", ["NEG"])
        self.lexicon.set_morpheme_role(prefix, MorphemeRole.AFFIX, AffixType.PREFIX)
        self.lexicon.add("tasi", ["mot"])
        types = [[trait.get("value") for trait in entry.findall("trait") if trait.get("name") == "morph-type"] for entry in self.entries()]
        self.assertEqual(types, [["root"], ["suffix"], ["prefix"], ["stem"]])

    def _guid(self, entry_id: int) -> uuid.UUID:
        return uuid.uuid5(self.language.uuid, f"entry/{entry_id}")

    def test_re_export_gives_the_same_ids(self):
        water = self.lexicon.add("sasa", ["eau"])
        self.lexicon.add_definition(water, ["pluie"])
        self.lexicon.add("ki", ["aller"])

        def ids(root: ET.Element) -> list[tuple[str | None, str | None, list[str | None]]]:
            return [(entry.get("id"), entry.get("guid"), [sense.get("id") for sense in entry.findall("sense")]) for entry in root.findall("entry")]
        first = ids(self.export())
        # Edits to the Entry don't change its IDs.
        self.lexicon.edit(water, form="sati")
        self.assertEqual(ids(self.export()), first)
        # Nor does saving and loading the Project.
        with tempfile.TemporaryDirectory() as temp_dir:
            file = path.join(temp_dir, "test.wwproj")
            self.project.save(file)
            loaded = Project.load(file)
        language = next(language for language in loaded.languages if language.id == self.language.id)
        self.assertEqual(language.uuid, self.language.uuid)
        self.assertEqual(ids(ET.fromstring(export_lift(loaded, language))), first)
        # Guids are real UUIDs, and the entry ID is the record ID and guid.
        for entry_id, guid, sense_ids in first:
            assert guid is not None
            self.assertEqual(str(uuid.UUID(guid)), guid)
            self.assertTrue((entry_id or "").endswith(f"_{guid}"))
            for sense_id in sense_ids:
                uuid.UUID(sense_id)

    def test_other_projects_get_other_guids(self):
        # Record IDs repeat between Projects, but guids mustn't, or importing both into one FieldWorks project would mix them up.
        other, _, other_language, _ = self.make_project()
        self.assertEqual(other_language.id, self.language.id)
        first = self.lexicon.add("sa", ["soleil"])
        second = other_language.lexicon.add("sa", ["soleil"])
        self.assertEqual(first.id, second.id)
        [mine] = self.entries()
        [theirs] = ET.fromstring(export_lift(other, other_language)).findall("entry")
        self.assertNotEqual(mine.get("guid"), theirs.get("guid"))

    def test_writing_systems(self):
        self.assertEqual(lift_writing_system(self.project, self.language), "qaa-x-testish")
        self.assertEqual(lift_writing_system(self.project, self.language, ipa=True), "qaa-fonipa-x-testish")
        # Accents come off, other letters go, and the name is cut to 8.
        self.language.name = "Ŋárë Tóngue"
        self.assertEqual(lift_writing_system(self.project, self.language), "qaa-x-aretongu")
        # A name with no plain letters falls back to its ID.
        self.language.name = "ŋŋ"
        self.assertTrue(lift_writing_system(self.project, self.language).startswith("qaa-x-lang"))
        # Two Languages that would get the same tag add their IDs, so an etymology can tell them apart.
        self.language.name = "Proto-Test 2"
        tags = {lift_writing_system(self.project, language) for language in (self.proto, self.language)}
        self.assertEqual(len(tags), 2)
        self.assertTrue(all(tag.startswith("qaa-x-prototes-") for tag in tags))

    def test_writes_the_file(self):
        self.lexicon.add("sa", ["soleil"])
        with tempfile.TemporaryDirectory() as temp_dir:
            file = path.join(temp_dir, "Testish.lift")
            data = export_lift(self.project, self.language, file)
            with open(file, "rb") as f:
                self.assertEqual(f.read(), data)
        self.assertTrue(data.startswith(b"<?xml version='1.0' encoding='utf-8'?>"))

    def test_only_exports_one_language(self):
        self.proto.lexicon.add("ka", ["main"])
        self.lexicon.add("sa", ["soleil"])
        self.assertEqual([senses(entry) for entry in self.entries()], [[["soleil"]]])

    def test_language_not_in_project(self):
        other = Project("Other").add_language("Other")
        with self.assertRaises(ValueError):
            export_lift(self.project, other)

if __name__ == "__main__":
    unittest.main()
