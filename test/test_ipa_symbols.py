# test/test_ipa_symbols.py

import sys
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from ipa_symbols import ESCAPES, SECTIONS, SYMBOLS, EscapeTyper, convert, describe, escape_for
from phonology_const import NON_PULMONIC_CONSONANTS, PULMONIC_CONSONANTS, VOWELS

def chart_symbols(chart: dict) -> set[str]:
    return {symbol for places in chart.values() for cell in places.values() for symbol in cell.values()}

class TestPaletteSymbols(unittest.TestCase):
    def test_tabs_follow_the_ipa_chart(self):
        self.assertEqual([title for title, _ in SECTIONS],
                         ["Consonants", "Non-pulmonic", "Other", "Vowels", "Diacritics", "Suprasegmentals", "Tones"])

    def test_every_chart_symbol_is_in_the_palette(self):
        for chart in (PULMONIC_CONSONANTS, NON_PULMONIC_CONSONANTS, VOWELS):
            for symbol in chart_symbols(chart):
                self.assertIn(symbol, SYMBOLS)

    def test_names_read_like_the_chart(self):
        self.assertEqual(SYMBOLS["ʔ"].name, "voiceless glottal plosive")
        self.assertEqual(SYMBOLS["ɱ"].name, "voiced labiodental nasal")
        self.assertEqual(SYMBOLS["ə"].name, "mid central unrounded vowel")
        self.assertEqual(SYMBOLS["ǂ"].name, "voiceless palatoalveolar click")
        self.assertEqual(SYMBOLS["ː"].name, "long")

    def test_diacritics_sit_on_a_dotted_circle(self):
        self.assertEqual(SYMBOLS["̃"].label, "◌̃")
        self.assertEqual(SYMBOLS["ʰ"].label, "ʰ")
        self.assertEqual(SYMBOLS["ʔ"].label, "ʔ")

    def test_tooltip_has_the_name_and_shortcut(self):
        self.assertEqual(describe("ʔ"), "ʔ  voiceless glottal plosive\nShortcut: \\?")
        # A letter on the keyboard has no shortcut.
        self.assertEqual(describe("p"), "p  voiceless bilabial plosive")
        self.assertEqual(describe("t͡s"), "/t͡s/")

    def test_every_symbol_off_the_keyboard_has_its_own_shortcut(self):
        for item in SYMBOLS.values():
            if not item.symbol.isascii():
                self.assertTrue(item.escape, item.symbol)
        escapes = [item.escape for item in SYMBOLS.values() if item.escape]
        self.assertEqual(len(escapes), len(set(escapes)))
        self.assertTrue(all(escape.startswith("\\") for escape in escapes))

    def test_xsampa_backslashes_move_to_the_front(self):
        self.assertEqual(escape_for("?"), "\\?")
        self.assertEqual(escape_for("?\\"), "\\\\?")
        self.assertEqual(escape_for("r\\`"), "\\\\r`")
        self.assertEqual(ESCAPES["\\\\?"], "ʕ")

class TestTypingShortcuts(unittest.TestCase):
    def test_common_shortcuts(self):
        self.assertEqual(convert("\\?"), "ʔ")
        self.assertEqual(convert("\\@"), "ə")
        self.assertEqual(convert("\\E\\O\\S\\N\\1\\M"), "ɛɔʃŋɨɯ")
        self.assertEqual(convert("\\\"ka\\:t"), "ˈkaːt")

    def test_plain_characters_stay_themselves(self):
        self.assertEqual(convert("?@:E"), "?@:E")
        # A backslash that doesn't start a shortcut stays too.
        self.assertEqual(convert("\\x"), "\\x")

    def test_two_backslashes_for_xsampa_codes_with_one(self):
        self.assertEqual(convert("\\\\?"), "ʕ")
        self.assertEqual(convert("\\?\\\\?"), "ʔʕ")
        self.assertEqual(convert("\\N\\\\N"), "ŋɴ")

    def test_longer_shortcut_swaps_the_symbol(self):
        # \@ is ə, and the ` after it makes \@` (ɚ).
        self.assertEqual(convert("\\@`"), "ɚ")
        self.assertEqual(convert("\\\\r`"), "ɻ")
        self.assertEqual(convert("\\\\||"), "ǁ")
        self.assertEqual(convert("\\\\|a"), "ǀa")

    def test_multi_character_shortcuts(self):
        self.assertEqual(convert("\\_h"), "ʰ")
        self.assertEqual(convert("\\b_<"), "ɓ")
        # \\J is ɟ, and \\J_< carries on to ʄ.
        self.assertEqual(convert("\\\\J_<"), "ʄ")
        self.assertEqual(convert("\\<R>"), "↗")

    def test_a_new_shortcut_starts_after_a_symbol(self):
        self.assertEqual(convert("\\?\\@"), "ʔə")

    def test_typing_elsewhere_forgets_the_last_shortcut(self):
        typer = EscapeTyper()
        self.assertEqual(typer.typed("\\@", 2), (0, 2, "ə"))
        # The ` goes in front of the ə, not after it, so it isn't part of the shortcut.
        self.assertIsNone(typer.typed("`ə", 1))

    def test_insert_in_the_middle(self):
        typer = EscapeTyper()
        self.assertEqual(typer.typed("ka\\?a", 4), (2, 4, "ʔ"))

if __name__ == "__main__":
    unittest.main()
