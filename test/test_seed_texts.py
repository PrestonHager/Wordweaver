# test/test_seed_texts.py
# Seeding a Text from a bundled translation text (#288).

import json
import tempfile
import unittest
from pathlib import Path

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from interlinear import interlinear_gloss
from interlinear_latex import text_latex
from lexicon import Form
from seed_texts import SEED_TEXTS_DIR, SeedText, add_missing_words, missing_words, seed_text, seed_texts
from wordweaver_project import LanguageKind, Project

class TestShippedTexts(unittest.TestCase):
    def setUp(self):
        self.seeds = {seed.id: seed for seed in seed_texts()}

    def test_every_file_loads_with_its_source_and_license(self):
        files = sorted(SEED_TEXTS_DIR.glob("*.json"))
        self.assertGreaterEqual(len(files), 4)
        for file in files:
            with self.subTest(file=file.name):
                seed = SeedText.load(file)
                self.assertEqual(seed.id, file.stem)
                self.assertTrue(seed.name and seed.description and seed.source and seed.attribution)
                # Only texts that are clearly free to use, and the file says why.
                self.assertIn(seed.license, ("Public domain", "CC0-1.0"))
                self.assertTrue(seed.license_note)
                self.assertTrue(seed.sentences)
                self.assertTrue(seed.words)

    def test_the_four_texts_ship(self):
        self.assertEqual(sorted(self.seeds), ["first-sentences", "north-wind-and-the-sun", "schleicher-sheep-and-horses", "tower-of-babel"])
        self.assertEqual([seed.name for seed in seed_texts()],
                         ["First Sentences", "The North Wind and the Sun", "The Sheep and the Horses", "The Tower of Babel"])

    def test_north_wind_and_the_sun(self):
        seed = self.seeds["north-wind-and-the-sun"]
        self.assertEqual(len(seed), 5)
        self.assertTrue(seed.sentences[0].startswith("The North Wind and the Sun were disputing which was the stronger"))
        self.assertTrue(seed.sentences[-1].endswith("the Sun was the stronger of the two."))
        self.assertIn("1912", seed.source)

    def test_tower_of_babel_has_a_sentence_per_verse(self):
        seed = self.seeds["tower-of-babel"]
        self.assertEqual(len(seed), 9)
        self.assertEqual(seed.sentences[0], "And the whole earth was of one language, and of one speech.")
        self.assertIn("King James", seed.source)

    def test_schleicher_and_first_sentences(self):
        self.assertEqual(self.seeds["schleicher-sheep-and-horses"].sentences[0], "A sheep that had no wool saw horses.")
        self.assertEqual(self.seeds["first-sentences"].sentences[0], "Good morning.")
        self.assertEqual(self.seeds["first-sentences"].license, "CC0-1.0")

    def test_bad_files(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "bad.json"
            file.write_text(json.dumps({"name": "No ID", "sentences": ["Hi."]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                SeedText.load(file)
            file.write_text(json.dumps({"id": "blank", "sentences": ["Hi.", " "]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                SeedText.load(file)
            file.write_text(json.dumps({"id": "empty", "sentences": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                SeedText.load(file)
            # A folder of your own works too.
            file.write_text(json.dumps({"id": "mine", "name": "Mine", "sentences": ["Hi."], "words": ["hi"]}), encoding="utf-8")
            self.assertEqual([seed.name for seed in seed_texts(folder)], ["Mine"])

class SeedingCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish", LanguageKind.PROTO_LANGUAGE)
        self.language.inventory.set_symbols(["s", "u", "n", "a"])
        self.seed = SeedText("tiny", "Tiny Story", ("The sun is warm.", "The wind blew."), ("sun", "warm", "wind", "blow", "Sun"),
                             license="CC0-1.0", license_note="Written for the test.")

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestSeeding(SeedingCase):
    def test_seed_adds_a_text_of_translations_in_order(self):
        text = seed_text(self.language.texts, self.seed)
        self.assertEqual(list(self.language.texts), [text])
        self.assertEqual(text.name, "Tiny Story")
        self.assertEqual([s.translation for s in text], ["The sun is warm.", "The wind blew."])
        self.assertEqual([s.tokens for s in text], [(), ()])
        self.assertFalse(text.carried)

    def test_seeding_again_numbers_the_name(self):
        first = seed_text(self.language.texts, self.seed)
        second = seed_text(self.language.texts, self.seed)
        third = seed_text(self.language.texts, self.seed)
        self.assertEqual([first.name, second.name, third.name], ["Tiny Story", "Tiny Story 2", "Tiny Story 3"])

    def test_shipped_texts_seed(self):
        for seed in seed_texts():
            with self.subTest(seed=seed.id):
                text = seed_text(self.language.texts, seed)
                self.assertEqual([s.translation for s in text], list(seed.sentences))

class TestMissingWords(SeedingCase):
    def test_lists_words_with_no_matching_gloss_each_once(self):
        self.assertEqual(missing_words(self.language.lexicon, self.seed.words), ["sun", "warm", "wind", "blow"])

    def test_matches_glosses_ignoring_case_and_a_note_in_brackets(self):
        lexicon = self.language.lexicon
        lexicon.add("sun", ["Sun"])
        # Seeded from a Concept List, like the Swadesh 100's "warm (hot)", and still unfinished.
        lexicon.add(Form(), ["warm (hot)"])
        # Any Definition's Glosses count.
        wind = lexicon.add("na", ["air"])
        lexicon.add_definition(wind, ["wind", "breeze"])
        self.assertEqual(missing_words(lexicon, self.seed.words), ["blow"])

    def test_add_missing_words_makes_unfinished_entries_without_duplicates(self):
        lexicon = self.language.lexicon
        sun = lexicon.add("sun", ["sun"])
        added = add_missing_words(lexicon, self.seed.words)
        self.assertEqual([entry.glosses for entry in added], [("warm",), ("wind",), ("blow",)])
        self.assertTrue(all(entry.is_unfinished for entry in added))
        self.assertEqual(lexicon.unfinished(), added)
        # Adding them again finds nothing missing, so nothing is duplicated.
        self.assertEqual(add_missing_words(lexicon, self.seed.words), [])
        self.assertEqual(list(lexicon), [sun] + added)

    def test_add_some_of_them(self):
        added = add_missing_words(self.language.lexicon, ["wind"])
        self.assertEqual([entry.glosses for entry in added], [("wind",)])
        self.assertEqual(missing_words(self.language.lexicon, self.seed.words), ["sun", "warm", "blow"])

    def test_shipped_words_are_all_missing_from_an_empty_lexicon(self):
        for seed in seed_texts():
            with self.subTest(seed=seed.id):
                self.assertEqual(len(missing_words(self.language.lexicon, seed.words)), len({w.casefold() for w in seed.words}))

class TestTranslationOnlySentences(SeedingCase):
    def setUp(self):
        super().setUp()
        self.text = seed_text(self.language.texts, self.seed)
        self.added = add_missing_words(self.language.lexicon, self.seed.words)

    def test_round_trip(self):
        project = self.round_trip()
        [language] = project.languages
        text = language.texts.find("Tiny Story")
        assert text is not None
        self.assertEqual([(s.id, s.tokens, s.translation) for s in text], [(s.id, (), s.translation) for s in self.text])
        self.assertEqual([entry.glosses for entry in language.lexicon.unfinished()], [("sun",), ("warm",), ("wind",), ("blow",)])

    def test_spell_and_interlinear(self):
        sentence = self.text.sentences[0]
        spelled = self.language.texts.spell(sentence)
        self.assertEqual(spelled.text(), "")
        self.assertTrue(spelled.is_complete)
        gloss = interlinear_gloss(self.language, sentence)
        self.assertEqual(gloss.words, ())
        self.assertEqual(gloss.translation, "The sun is warm.")
        latex = text_latex(self.language, self.text)
        self.assertIn("\\ex ‘The sun is warm.’\n\\xe", latex)

    def test_carried_into_a_daughter(self):
        daughter = self.project.add_daughter(self.language, "Daughterish")
        self.language.texts.set_carried(self.text)
        self.project.recalculate(daughter)
        copy = daughter.texts.copy_of(self.text.id)
        assert copy is not None
        self.assertEqual([(s.tokens, s.translation, s.carried_from) for s in copy], [((), s.translation, s.id) for s in self.text])
        # Translating the parent's Sentence reaches the copy the next time it's Recalculated.
        sun = self.added[0]
        self.language.lexicon.edit(sun, "sun")
        self.text.set_tokens(self.text.sentences[0], self.language.texts.parse("sun"))
        self.project.recalculate(daughter)
        self.assertEqual(len(copy.sentences[0].tokens), 1)
        # And it all survives a save.
        project = self.round_trip()
        loaded = project.languages[1].texts.copy_of(self.text.id)
        assert loaded is not None
        self.assertEqual([s.translation for s in loaded], list(self.seed.sentences))

if __name__ == '__main__':
    unittest.main()
