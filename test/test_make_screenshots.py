# test/test_make_screenshots.py
# The sample Project the Getting Started screenshots are made from (#344).

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
sys.path.append(str(ROOT / "scripts"))

from make_screenshots import LANGUAGE_NAME, PHONEMES, TRANSLATED_SENTENCE, build_sample_project  # pyright: ignore[reportMissingImports]  scripts/ is only on the path at runtime.
from wordweaver_project import Project

class TestSampleProject(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = build_sample_project()
        cls.language = cls.project.languages[0]

    def test_it_has_one_language_with_about_a_dozen_phonemes(self):
        self.assertEqual([language.name for language in self.project.languages], [LANGUAGE_NAME])
        self.assertEqual(self.language.inventory.symbols, PHONEMES)

    def test_every_entry_has_a_form_that_fits_the_phonotactics(self):
        self.assertEqual([structure.notation for structure in self.language.phonotactics.syllable_structures], ["CV", "CVC"])
        self.assertGreaterEqual(len(self.language.lexicon), 100)
        self.assertEqual(self.language.lexicon.unfinished(), [])
        self.assertEqual(self.language.entries_breaking_phonotactics(), [])

    def test_the_romanization_spells_every_entry(self):
        romanization = self.language.orthographies.primary
        assert romanization is not None
        for entry in self.language.lexicon:
            with self.subTest(entry=entry.glosses):
                self.assertFalse(romanization.spell(entry).gaps)

    def test_a_first_sentence_is_translated(self):
        text = next(iter(self.language.texts))
        sentence = next(sentence for sentence in text.sentences if sentence.translation == TRANSLATED_SENTENCE)
        self.assertEqual(len(sentence.entry_ids), 3)

    def test_it_is_the_same_every_time(self):
        again = build_sample_project().languages[0]
        self.assertEqual([str(entry.form) for entry in again.lexicon], [str(entry.form) for entry in self.language.lexicon])

    def test_it_saves_and_loads(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "sample.wwproj"
            self.project.save(file)
            loaded = Project.load(file).languages[0]
        self.assertEqual(len(loaded.lexicon), len(self.language.lexicon))
        self.assertEqual(len(next(iter(loaded.texts)).sentences), 10)

if __name__ == "__main__":
    unittest.main()
