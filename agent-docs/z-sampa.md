# Z-SAMPA typing shortcuts

The IPA fields' typing shortcuts are X-SAMPA, plus Z-SAMPA's codes for symbols X-SAMPA doesn't have (#352).
The codes are in `src/ipa_symbols.py`: `CODES` has the one the tooltip shows for each symbol, and `OTHER_CODES` has the other ways to type it.
The full Z-SAMPA page is copied in a comment on #352, from
[the archived wiki page](https://web.archive.org/web/20190918081528/http://www.kneequickie.com/kq/Z-SAMPA).

## Rules for the codes

- A shortcut is a backslash and the code. A code with backslashes of its own loses them and gets two in front instead (`escape_for`), so `b\` is typed `\\b`.
- X-SAMPA wins. A Z-SAMPA code that means something else in X-SAMPA keeps X-SAMPA's meaning.
- A code has to give one symbol or diacritic, typed where it goes in the text. We don't add codes that would need a guess at the symbol.
- Two codes can't make the same shortcut. `test_ipa_symbols.py` checks this over both tables, and types every shortcut one character at a time.

## Codes that changed

| Symbol | Before | Now | Shortcut |
| --- | --- | --- | --- |
| ⱱ | `V\` (ours) | `b\` | `\\b` |
| ˥ ˦ ˧ ˨ ˩ | `_5` to `_1` (ours) | `<5>` to `<1>` | `\<5>` to `\<1>` |
| ◌͡ | `__` (ours) | `_`, and `__` still works | `\_` |

`V\` is Z-SAMPA's voiced velar lateral fricative, and `_1` to `_6` are kept for a language's own tone contours, so the old codes aren't aliases.

### The tie bar

`\_` is also the start of every `\_x` diacritic. It turns into a tie bar straight away, and the next character can swap it for a diacritic:

- `t\_s` is t͡s, since `_s` isn't a code. `t\_\S` is t͡ʃ, since a backslash starts a new shortcut.
- `t\_h` is tʰ, as it always was.
- `p\_f` is p͎ (whistled), not p͡f. When the second sound is a plain letter that's also a diacritic's code, type the second underscore: `p\__f` is p͡f.

The letters this matters for are a, c, d, e, f, h, j, k, l, m, n, o, q, r, t, v, w, x and y.
`\__` always works, whatever comes next. It's our own old code, kept because plain Z-SAMPA can't tell these apart with a single `_` either.

We didn't use Z-SAMPA's other way, a `)` after the two sounds.
It has to go back over the last sound to put the bar in, and to know how much text that sound is, with its diacritics.
It would also be the only shortcut that changes text you typed before it.

### Longer shortcuts

A shortcut that starts a longer one gives its symbol first, and swaps when the longer one is done.
If that takes more than one character, the ones in between stay in the field as they are: `` \t` `` is ʈ, `` \t`_ `` is ʈ_, and `` \t`_! `` is ǃ.
Before, the field went back to showing the raw shortcut, which broke typing ʈ_ or ɟ_ in a Sound Change's environment.

A shortcut also isn't swapped in while a longer one that starts earlier is still being typed, so the `\_` in `\\_?` doesn't become a tie bar.

## Codes from Z-SAMPA

New symbols:

| Code | Symbol | | Code | Symbol |
| --- | --- | --- | --- | --- |
| `` K` `` | ꞎ | | `_a\` | ◌͇ alveolar |
| `` K`\ `` | 𝼅 | | `_d\` | ◌͆ dentolabial |
| `C\` | 𝼆 | | `_C` | ◌͍ labial spreading |
| `F\` | 𝼄 | | `_f` | ◌͎ whistled |
| `` l\` `` | 𝼈 | | `_f\` | ◌͌ velopharyngeal friction |
| `S\` | ʪ | | `_;` | ◌͋ nasal escape |
| `Z\` | ʫ | | `_~\` | ◌͊ denasal |
| `f\` | ʩ | | `_Y` | ◌͈ strong articulation |
| `w\` | ʬ | | `_y` | ◌͉ weak articulation |
| `t\` | ʭ | | `_=\` | ˭ unaspirated |
| `;` | ¡ | | `_V\` | ˬ post-voicing |
| `k\` | ʞ | | `_<\` | ↓ ingressive airflow |
| `I\` | ᵻ | | `_>\` | ↑ egressive airflow |
| `U\` | ᵿ | | `_?` | ˀ glottalized |
| `$` | ◌͢ sliding articulation | | `_P` | ᶹ labiodentalized |

The symbols are the ones the Extended IPA chart or Unicode's names list gives that meaning.
ʞ was the IPA's letter for the velar click until it was withdrawn, and ᵻ and ᵿ aren't on the IPA chart, but `ipa3` knows all three.

Other ways to type a symbol that has a shortcut already:

| Code | Symbol |
| --- | --- |
| `v\` | ʋ |
| `i\`, `u\` | ɨ, ʉ |
| `p_!`, `t_!`, `` t`_! ``, `c_!`, `k_!` | ʘ, ǀ, ǃ, ǂ, ʞ |
| `t_l_!`, `t_7` | ǁ |
| `_=`, `_~`, `` _` ``, `_'`, `_:`, `_:\` | the same without the underscore |
| `_j` | ʲ |
| `_/` | ◌̌ rising |
| `,` | ˌ |

`is_valid_phoneme` follows `ipa3`, which doesn't know every one of these.
ꞎ, ʞ, ᵻ, ᵿ and ˀ can be in a Phoneme Inventory. The rest can be typed in any IPA field, but the Inventory refuses them.

## Codes left out

### Different in X-SAMPA

The Z-SAMPA page gives `=\` as the dental click and `|\` as the palatal one. X-SAMPA has them the other way around, and so do we: `|\` is ǀ and `=\` is ǂ.

### Can't be told apart

- `_\` (falling tone) and `_\\` (reiterated articulation) would both be typed `\\_`, which is also the start of `\\_?` and the others. Use `_F` for falling.

### No single symbol

These need a letter with diacritics, or have no IPA at all.

- Consonants: `W\`, `d\`, `` d\` ``, `#\`, `` #\` ``, `` c\` ``, `c\`, `T\`, `D\`, `6\`, `P\`, `8\`, `$\`, `^\`, `4\`, `9\`, `V\`, `q\`, `Q\`, `Y\`, `y\`, `e\`, `g\`, `5\`, `*\`.
  The table's combinations, like `h_t\`, `T_a\`, `B\_d`, `H_r` and `n_;`, are a letter and diacritics, so type those one by one.
- `%\` (epiglottal trill): written ʜ or ʢ, depending on the voicing, and both have codes.
- Vowels: `m\`, `E\`, `2\`, `7\`, `o\`, `{\`, `A\`, `a\`, `&\`. The IPA writes these with a raised, lowered or centralized mark.
- Clicks: the voiced and nasalized ones (`b_!`, `n_!` and so on) and the palatal lateral `c_l_!` need more than one symbol, `;\` is two (ǃ¡), and `+\` has no symbol we could confirm.
  `_!` and `_7` on their own have no diacritic in the IPA, so only the clicks above have codes.
- `_<` (implosive) on its own: the IPA has a letter for each implosive instead, and those have X-SAMPA codes.
- Partial voicing and devoicing, `_v\`, `_(v`, `_v)`, `_0\`, `_(0`, `_0)`: the Extended IPA writes them with a mark and parentheses.
- `_t\` (interdental or bidental): two marks.

### Written before the sound

`_h\` (preaspirated), `_n\` (prenasalized), `_w\` (pre-labialized) and `_V` (pre-voicing) come after the letter in Z-SAMPA, but the IPA puts the mark before it.
The mark is the same as for `_h`, `_n`, `_w` and `_V\`, so type that before the letter.

### Symbol not clear

The page doesn't say what the IPA is, and there isn't one standard answer:
`_E`, `_H\`, `_l\`, `_N\`, `_P\`, `_W`, `_W\`, `_x\`, `_8`, `_9`, `_&`.
`_%\` (strident) has a Unicode mark, U+1DFD, but it's not in the IPA or the Extended IPA.

### Not symbols

- The 8-bit vowels, like ü for `y`: they're another way to write the codes, not ASCII ones.
- `+` superscripts, like `+h`: any code could follow, so it isn't one symbol.
- Tone numbers with more than one digit, like `<254>`: type `\<2>\<5>\<4>`.
- Connected speech marks, like `<.>`, `<ff>` and `<allegro>`.
- Parentheses for affricates and grouping. For affricates, see the tie bar above.
- `-` (separator), `*` (undefined escape), `#` (word break), `0` (no phoneme), and `<` and `>` around nonsegmental notation: they aren't IPA symbols.
- `|` and `.` are on the keyboard already, so they don't need a shortcut.
