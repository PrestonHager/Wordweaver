# test/test_ipa_symbols.py

import sys
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from ipa_symbols import CODES, ESCAPES, OTHER_CODES, SECTIONS, SYMBOLS, EscapeTyper, convert, describe, escape_for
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

    def test_tooltip_shows_one_shortcut_when_there_are_more(self):
        self.assertEqual(describe("ʋ"), "ʋ  voiced labiodental approximant\nShortcut: \\P")
        self.assertEqual(describe("ⱱ"), "ⱱ  voiced labiodental tap or flap\nShortcut: \\\\b")
        self.assertEqual(describe("˥"), "˥  extra high tone\nShortcut: \\<5>")
        self.assertEqual(describe("͡"), "◌͡  tie bar, for affricates like t͡s\nShortcut: \\_")

    def test_no_two_codes_make_the_same_shortcut(self):
        # escape_for moves the backslashes, so two different codes could end up the same.
        shortcuts: dict[str, str] = {}
        for code, symbol in [*((code, symbol) for symbol, code in CODES.items()), *OTHER_CODES.items()]:
            shortcut = escape_for(code)
            self.assertNotIn(shortcut, shortcuts, code)
            shortcuts[shortcut] = symbol
        self.assertEqual(shortcuts, ESCAPES)
        self.assertNotEqual(escape_for("|\\|\\"), escape_for("||"))

    def test_every_shortcut_is_for_a_symbol_in_the_palette(self):
        for symbol in ESCAPES.values():
            self.assertIn(symbol, SYMBOLS)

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

    def test_every_shortcut_works_one_character_at_a_time(self):
        for shortcut, symbol in ESCAPES.items():
            self.assertEqual(convert(shortcut), symbol, shortcut)
            # And between other sounds, and right after another shortcut.
            self.assertEqual(convert(f"a{shortcut}\\?"), f"a{symbol}ʔ", shortcut)
            self.assertEqual(convert(f"\\@{shortcut} "), f"ə{symbol} ", shortcut)

    def test_xsampa_shortcuts_keep_their_meaning(self):
        # Z-SAMPA's page swaps the dental and palatal clicks, but these stay X-SAMPA's.
        self.assertEqual(convert(r"\\| \\= \\|| \\! \\O"), "ǀ ǂ ǁ ǃ ʘ")
        self.assertEqual(convert(r"\|| \! \^ \<R> \<F> \% \\-"), "‖ ꜜ ꜛ ↗ ↘ ˌ ‿")
        self.assertEqual(convert(r"a\_T\_R\_0\_e"), "a\u030b\u030c\u0325\u0334")

    def test_zsampa_codes_for_what_xsampa_lacks(self):
        self.assertEqual(convert(r"\\b"), "ⱱ")
        self.assertEqual(convert(r"a\<5>\<4>\<3>\<2>\<1>"), "a˥˦˧˨˩")
        self.assertEqual(convert(r"\K`\\K`\\C\\F\\l`"), "ꞎ𝼅𝼆𝼄𝼈")
        self.assertEqual(convert(r"\\S\\Z\\f\\w\\t\;"), "ʪʫʩʬʭ¡")
        self.assertEqual(convert(r"t\_?p\\_=s\_fs\$\T"), "tˀp˭s\u034es\u0362θ")

    def test_zsampa_second_ways_to_type_a_symbol(self):
        self.assertEqual(convert(r"\\i\\u\\v\,"), "ɨʉʋˌ")
        self.assertEqual(convert(r"\p_!\t_!\t`_!\c_!\t_l_!\t_7\k_!"), "ʘǀǃǂǁǁʞ")
        self.assertEqual(convert(r"n\_=a\_~t\_'a\_:a\\_:"), "n\u0329a\u0303tʲaːaˑ")

    def test_old_shortcuts_of_our_own_are_gone(self):
        # \\V isn't a shortcut any more, but \V still is.
        self.assertEqual(convert(r"\\V"), "\\ʌ")
        self.assertEqual(convert(r"a\_5"), "a\u03615")

    def test_tie_bar_and_the_diacritics_that_start_like_it(self):
        self.assertEqual(convert(r"t\_s"), "t͡s")
        self.assertEqual(convert(r"t\_\S"), "t͡ʃ")
        self.assertEqual(convert(r"t\_\\s"), "t͡ɕ")
        self.assertEqual(convert(r"t\_h"), "tʰ")
        # A second _ finishes the tie bar, so a letter that's also a diacritic's code can follow.
        self.assertEqual(convert(r"p\__f"), "p͡f")
        self.assertEqual(convert(r"k\__x"), "k͡x")
        # \\_? has a \_ in it too, which mustn't turn into a tie bar on the way.
        self.assertEqual(convert(r"t\\_?"), "tˤ")

    def test_start_of_a_longer_shortcut_keeps_the_symbol(self):
        # \t` is ʈ and \t`_! is ǃ, but the _ after a ʈ can also be a Sound Change's environment.
        self.assertEqual(convert(r"a > e / \t`_"), "a > e / ʈ_")
        self.assertEqual(convert(r"a > e / \t`_#"), "a > e / ʈ_#")
        self.assertEqual(convert(r"\\J_\?"), "ɟ_ʔ")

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
