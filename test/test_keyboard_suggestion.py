# test/test_keyboard_suggestion.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from keyboard import Layer, key
from keyboard_suggestion import EASY_LETTER_KEYS, closest_keys, fill_suggested, grapheme_counts, grapheme_hints, suggest_layout
from lexicon import Form
from wordweaver_project import Project

def typed(layout, layer: Layer) -> dict[str, str]:
    # What each mapped key types on one layer, by its US label, like {"A": "a"}.
    return {m.key.label: m.grapheme.text for m in layout.mappings(layer)}

def plan(suggestion) -> list:
    return [(m.key.name, m.layer, m.grapheme.id) for m in suggestion.mappings]

class TestClosestKeys(unittest.TestCase):
    def test_letters_ipa_and_punctuation(self):
        cases = {"a": ["A"], "Q": ["Q"], "š": ["S"], "é": ["E"], "ŋ": ["N"], "ʃ": ["S"], "θ": ["T"], "æ": ["A", "E"],
                 "ʔ": ["'"], "tʃ": ["T", "S"], "aː": ["A"], "ʰ": [], "5": ["5"], "а": []}
        for text, labels in cases.items():
            with self.subTest(text=text):
                self.assertEqual([k.label for k in closest_keys(text)], labels)

class TestSuggestedLayout(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")

    def tearDown(self):
        self.temp_dir.cleanup()

    def latin_alphabet(self):
        # Small letters only, with š for /ʃ/ and c for /ts/.
        script = self.project.scripts.add("Roman")
        for text in "aceiknostuš":
            script.add_grapheme(text)
        orthography = self.language.orthographies.add("Romanization", script)
        for phonemes, text in ((["ʃ"], "š"), (["t", "s"], "c"), (["s"], "s"), (["t"], "t"), (["a"], "a"), (["i"], "i"),
                               (["k"], "k"), (["n"], "n"), (["o"], "o"), (["u"], "u"), (["e"], "e")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        return script, orthography

    def invented(self):
        # An invented script: Private Use Graphemes, named by the user, read only through the Spelling Rules.
        script = self.project.scripts.add("Tengwar")
        sounds = {"tinco": "t", "parma": "p", "calma": "k", "thule": "θ", "silme": "s", "harma": "x", "numen": "n",
                  "malta": "m", "lambe": "l", "romen": "r", "anna": "a", "yanta": "i"}
        graphemes = {name: script.add_grapheme(name=name) for name in sounds}
        orthography = self.language.orthographies.add("Tengwar", script)
        for name, phoneme in sounds.items():
            orthography.add_rule([phoneme], [graphemes[name]])
        return script, orthography, graphemes

    def test_latin_letters_go_on_their_own_keys(self):
        script, orthography = self.latin_alphabet()
        self.language.lexicon.add(Form(["ʃ", "a", "t", "s", "i"]), ["hello"])
        suggestion = self.language.suggest_keyboard_layout(orthography)
        self.assertEqual(suggestion.unplaced, ())
        base = typed(script.keyboard_layout, Layer.BASE)
        self.assertEqual({label: text for label, text in base.items() if text != "š"},
                         {letter.upper(): letter for letter in "aceiknostu"})
        # š sounds like s, but s has the base key, so it goes on Shift+S.
        self.assertEqual(typed(script.keyboard_layout, Layer.SHIFT), {"S": "š"})

    def test_capitals_go_above_their_small_letters(self):
        script = self.project.scripts.add_from_preset("Latin")
        fill_suggested(script.keyboard_layout)
        self.assertEqual(typed(script.keyboard_layout, Layer.BASE), {c.upper(): c for c in "abcdefghijklmnopqrstuvwxyz"})
        self.assertEqual(typed(script.keyboard_layout, Layer.SHIFT), {c: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})
        # An extra letter and its capital stay together, on AltGr then Shift+AltGr.
        script.add_grapheme("š")
        script.add_grapheme("Š")
        fill_suggested(script.keyboard_layout)
        self.assertEqual(typed(script.keyboard_layout, Layer.ALTGR), {"S": "š"})
        self.assertEqual(typed(script.keyboard_layout, Layer.SHIFT_ALTGR), {"S": "Š"})

    def test_non_latin_script_goes_by_letter_names(self):
        script = self.project.scripts.add_from_preset("Cyrillic")
        suggestion = fill_suggested(script.keyboard_layout)
        self.assertEqual(len(suggestion), 66)
        self.assertEqual(suggestion.unplaced, ())
        base = typed(script.keyboard_layout, Layer.BASE)
        for label, text in {"A": "а", "B": "б", "V": "в", "G": "г", "D": "д", "E": "е", "Z": "ж", "I": "и", "J": "й",
                            "K": "к", "L": "л", "M": "м", "N": "н", "O": "о", "P": "п", "R": "р", "S": "с", "T": "т"}.items():
            with self.subTest(label=label):
                self.assertEqual(base[label], text)
        self.assertEqual(typed(script.keyboard_layout, Layer.SHIFT)["Z"], "Ж")
        # ё reads like e, which е already has, so it's on AltGr+E, with Ё above it.
        self.assertEqual(typed(script.keyboard_layout, Layer.ALTGR)["E"], "ё")
        self.assertEqual(typed(script.keyboard_layout, Layer.SHIFT_ALTGR)["E"], "Ё")

    def test_invented_script_goes_by_its_spelling_rules(self):
        script, orthography, graphemes = self.invented()
        self.language.suggest_keyboard_layout(orthography)
        layout = script.keyboard_layout
        for name, label in {"tinco": "T", "parma": "P", "calma": "K", "silme": "S", "harma": "X", "numen": "N",
                            "malta": "M", "lambe": "L", "romen": "R", "anna": "A", "yanta": "I"}.items():
            with self.subTest(name=name):
                self.assertEqual([(m.key.label, m.layer) for m in layout.keys_for(graphemes[name])], [(label, Layer.BASE)])
        # /θ/ sounds like t, which tinco has, so thule goes on Shift+T.
        self.assertEqual([(m.key.label, m.layer) for m in layout.keys_for(graphemes["thule"])], [("T", Layer.SHIFT)])

    def test_common_graphemes_win_their_key(self):
        script, orthography, graphemes = self.invented()
        # Thule is far more common than tinco, so it gets the base T key, and tinco moves up to Shift.
        for form in (["θ", "a"], ["θ", "i"], ["a", "θ", "a"], ["t", "a"]):
            self.language.lexicon.add(Form(form), ["word"])
        counts = grapheme_counts(orthography, self.language.lexicon)
        self.assertEqual(counts[graphemes["thule"].id], 3)
        self.language.suggest_keyboard_layout(orthography)
        self.assertIs(script.keyboard_layout.grapheme_at("AD05", Layer.BASE), graphemes["thule"])
        self.assertIs(script.keyboard_layout.grapheme_at("AD05", Layer.SHIFT), graphemes["tinco"])

    def test_graphemes_with_no_hint_fill_the_home_row_first(self):
        script = self.project.scripts.add("Glyphs")
        graphemes = [script.add_grapheme(name=f"U+{0xE100 + n:04X}") for n in range(30)]
        self.assertEqual(grapheme_hints(graphemes[0]), [])
        orthography = self.language.orthographies.add("Glyphs", script)
        orthography.add_rule(["ŋ"], [graphemes[-1]])
        self.language.lexicon.add(Form(["ŋ"]), ["word"])
        self.language.suggest_keyboard_layout(orthography)
        layout = script.keyboard_layout
        # /ŋ/ reads as n, so the common one is on N, and the others fill the home row from F and J outwards.
        self.assertIs(layout.grapheme_at("AB06", Layer.BASE), graphemes[-1])
        home_row = [layout.grapheme_at(name, Layer.BASE) for name in EASY_LETTER_KEYS[:9]]
        self.assertEqual(home_row, graphemes[:9])
        # The 26 letter keys on the base layer come first, then Shift.
        self.assertEqual(len(layout.mappings(Layer.BASE)), 26)
        self.assertEqual(len(layout.mappings(Layer.SHIFT)), 4)
        self.assertIsNone(layout.grapheme_at("AC10", Layer.BASE))

    def test_every_grapheme_gets_a_key_when_theres_room(self):
        script = self.project.scripts.add("Big")
        for n in range(150):
            script.add_grapheme(name=f"U+{0xE000 + n:04X}")
        suggestion = fill_suggested(script.keyboard_layout)
        # 26 letters on Base and Shift, and every key but Space on the AltGr layers.
        self.assertEqual(len(suggestion), 148)
        self.assertEqual([g.name for g in suggestion.unplaced], [g.name for g in script.graphemes[-2:]])
        self.assertIsNone(script.keyboard_layout.grapheme_at("SPCE", Layer.ALTGR))
        self.assertEqual(len({m.grapheme.id for m in script.keyboard_layout}), 148)

    def test_it_is_deterministic(self):
        script, orthography, _ = self.invented()
        for form in (["t", "a"], ["s", "i", "l"], ["m", "a", "n"]):
            self.language.lexicon.add(Form(form), ["word"])
        first = plan(suggest_layout(script.keyboard_layout, orthography, self.language.lexicon))
        self.assertEqual(plan(suggest_layout(script.keyboard_layout, orthography, self.language.lexicon)), first)
        # And it's the same after a save and load, which keeps every ID.
        self.project.save(self.file)
        loaded = Project.load(self.file)
        language = loaded.languages[0]
        orthography = language.orthographies.find("Tengwar")
        assert orthography is not None
        self.assertEqual(plan(suggest_layout(orthography.script.keyboard_layout, orthography, language.lexicon)), first)

    def test_keys_the_user_mapped_are_kept(self):
        script, orthography = self.latin_alphabet()
        layout = script.keyboard_layout
        a, s = script.grapheme_for(ord("a")), script.grapheme_for(ord("s"))
        assert a is not None and s is not None
        # The user put s on A, and made ; a dead key.
        layout.map("AC01", Layer.BASE, s)
        layout.set_dead("AC10", Layer.BASE)
        layout.name = "Mine"
        suggestion = self.language.suggest_keyboard_layout(orthography)
        self.assertIs(layout.grapheme_at("AC01", Layer.BASE), s)
        self.assertTrue(layout.is_dead("AC10", Layer.BASE))
        # s already has a key, so it doesn't get another, and a goes on Shift+A.
        self.assertEqual(layout.keys_for(s)[0].key.name, "AC01")
        self.assertEqual(len(layout.keys_for(s)), 1)
        self.assertEqual([(m.key.name, m.layer) for m in layout.keys_for(a)], [("AC01", Layer.SHIFT)])
        self.assertNotIn(s, [m.grapheme for m in suggestion.mappings])
        self.assertEqual(layout.name, "Mine")

    def test_replace_clears_every_key_first(self):
        script, orthography = self.latin_alphabet()
        layout = script.keyboard_layout
        s = script.grapheme_for(ord("s"))
        assert s is not None
        layout.map("AC01", Layer.BASE, s)
        layout.set_dead("AC10", Layer.BASE)
        layout.name = "Mine"
        self.language.suggest_keyboard_layout(orthography, replace=True)
        self.assertEqual(layout.grapheme_at("AC01", Layer.BASE), script.grapheme_for(ord("a")))
        self.assertEqual([m.key.name for m in layout.keys_for(s)], ["AC02"])
        self.assertEqual(layout.dead_keys(), [])
        self.assertEqual(layout.name, "Mine")

    def test_suggesting_changes_nothing_until_its_applied(self):
        script, orthography = self.latin_alphabet()
        suggestion = suggest_layout(script.keyboard_layout, orthography)
        self.assertGreater(len(suggestion), 0)
        self.assertEqual(len(script.keyboard_layout), 0)

    def test_suggestion_saves_like_any_layout(self):
        script, orthography = self.latin_alphabet()
        self.language.suggest_keyboard_layout(orthography)
        before = [(m.key.name, m.layer, m.grapheme.id) for m in script.keyboard_layout]
        self.project.save(self.file)
        loaded = Project.load(self.file).scripts.find("Roman")
        assert loaded is not None
        self.assertEqual([(m.key.name, m.layer, m.grapheme.id) for m in loaded.keyboard_layout], before)

    def test_orthography_must_write_with_the_layout_script(self):
        script, orthography = self.latin_alphabet()
        other = self.project.scripts.add("Other")
        with self.assertRaises(ValueError):
            suggest_layout(other.keyboard_layout, orthography)
        elsewhere = self.project.add_language("Elsewhere")
        with self.assertRaises(KeyError):
            elsewhere.suggest_keyboard_layout(orthography)

    def test_hints_list_character_then_sounds_then_name(self):
        script, orthography = self.latin_alphabet()
        c = script.grapheme_for(ord("c"))
        assert c is not None
        # c is written for /ts/, so after its own key come T and S.
        self.assertEqual([k.label for k in grapheme_hints(c, orthography)], ["C", "T", "S"])
        self.assertEqual(key("AB03").label, "C")

if __name__ == "__main__":
    unittest.main()
