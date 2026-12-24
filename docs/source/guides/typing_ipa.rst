Typing IPA
==========

This guide covers the IPA palette and the typing shortcuts. For the short version, see :ref:`Typing IPA` in the User Guide.

Every field that takes :term:`IPA`, like an Entry's Form, an Allophone, a Sound Change, or an Irregular Form, has an **Ω** button at its right end.
It opens the **IPA palette** under the field:

- First come the Language's own Phonemes, so the sounds you use most are one click away.
- Then the symbols you used last, under **Recent**. They're remembered between runs.
- Then the whole IPA chart in tabs: Consonants, Non-pulmonic, Other, Vowels, Diacritics, Suprasegmentals, and Tones.
  Diacritics are drawn on a dotted circle, like ◌̃, and go on the sound before the cursor.

Hover over a symbol to see its IPA name, like *voiceless glottal plosive*, and its typing shortcut.
Clicking a symbol puts it in the field at the cursor, replacing any selected text, and you carry on typing in the field.
The palette closes after one symbol. To add a few in a row, click the pin button to keep it open; it then follows you to the next IPA field you click into.
Press Escape or click the close button to put it away.

Typing shortcuts
----------------

You can also type IPA from the keyboard. Tick **Typing shortcuts** at the bottom of the palette to turn them on; the setting is kept for the app, not the Project.
A shortcut is a backslash followed by the symbol's `X-SAMPA <https://en.wikipedia.org/wiki/X-SAMPA>`_ or Z-SAMPA code, and it turns into the symbol as soon as you finish typing it.
A plain ``?`` or ``@`` without the backslash stays itself, and shortcuts are off until you turn them on.
Undo turns a symbol back into the shortcut you typed.

==============  ======  ==============  ======
Type            Gets    Type            Gets
==============  ======  ==============  ======
``\?``          ʔ       ``\@``          ə
``\E``          ɛ       ``\O``          ɔ
``\{``          æ       ``\A``          ɑ
``\1``          ɨ       ``\M``          ɯ
``\I``          ɪ       ``\U``          ʊ
``\S``          ʃ       ``\Z``          ʒ
``\T``          θ       ``\D``          ð
``\N``          ŋ       ``\J``          ɲ
``\4``          ɾ       ``\G``          ɣ
``\:``          ː       ``\"``          ˈ
``\%``          ˌ       ``\_h``         ʰ
``\~``          ◌̃       ``\'``          ʲ
``\_``          ◌͡       ``\<5>``        ˥
==============  ======  ==============  ======

Some codes have a backslash of their own, like ``?\`` for ʕ.
For those, leave that backslash out and type two at the front instead: ``\\?`` is ʕ, ``\\r`` is ɹ, and ``\\:`` is ˑ.

For an affricate, type ``\_`` between the two sounds: ``t\_s`` gives t͡s.
If the second sound is a plain letter and you get a diacritic instead, type two underscores: ``p\__f`` gives p͡f.

Hover over a symbol in the palette to see its shortcut, or look it up in `All the shortcuts`_.

How shortcuts work
~~~~~~~~~~~~~~~~~~

The shortcuts are `X-SAMPA <https://en.wikipedia.org/wiki/X-SAMPA>`_ codes, and `Z-SAMPA <https://web.archive.org/web/20190918081528/http://www.kneequickie.com/kq/Z-SAMPA>`_ codes for symbols X-SAMPA doesn't have, with a backslash in front.
Where the two disagree, like on ``|\`` and ``=\`` for clicks, Wordweaver follows X-SAMPA.

- If the code has a backslash of its own, leave it out and type two at the front: ``?\`` is typed ``\\?``.
- A backslash always starts a new shortcut, so ``\?\@`` gives ʔə.
- When a longer shortcut starts with a shorter one, you get the short one's symbol first, and it changes when you type the rest:
  ``\@`` gives ə, and a backtick right after it makes it ɚ.
- Some symbols have a second shortcut, under **Or type** in the tables. The palette's tooltips show the first one.

The tie bar and diacritics
~~~~~~~~~~~~~~~~~~~~~~~~~~

``\_`` gives the tie bar ◌͡, and it's also how most diacritics start.
So ``t\_s`` gives t͡s, but ``t\_h`` gives tʰ, and ``p\_f`` gives a whistled p͎.
To put a tie bar before a letter that's also a diacritic's code, type a second underscore: ``p\__f`` gives p͡f, and ``k\__x`` gives k͡x.
Those letters are a, c, d, e, f, h, j, k, l, m, n, o, q, r, t, v, w, x, and y.
A sound you type with a shortcut never needs it: ``t\_\S`` gives t͡ʃ.

Symbols the Phoneme Inventory doesn't take
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

You can type every symbol here in any IPA field, but a few can't be Phonemes:
𝼅, 𝼆, 𝼄, 𝼈, ʪ, ʫ, ʩ, ʬ, ʭ, and ¡, and sounds with ◌͢, ᶹ, or a diacritic from the Extended IPA (alveolar to egressive airflow in the table).

All the shortcuts
-----------------

There's one table for each tab of the palette.

Consonants
~~~~~~~~~~

========  ====  ====================================  =======
Type      Gets  Name                                  Or type
========  ====  ====================================  =======
``\t```   ʈ     voiceless retroflex plosive
``\d```   ɖ     voiced retroflex plosive
``\\J``   ɟ     voiced palatal plosive
``\g``    ɡ     voiced velar plosive
``\\G``   ɢ     voiced uvular plosive
``\?``    ʔ     voiceless glottal plosive
``\F``    ɱ     voiced labiodental nasal
``\n```   ɳ     voiced retroflex nasal
``\J``    ɲ     voiced palatal nasal
``\N``    ŋ     voiced velar nasal
``\\N``   ɴ     voiced uvular nasal
``\\B``   ʙ     voiced bilabial trill
``\\R``   ʀ     voiced uvular trill
``\\b``   ⱱ     voiced labiodental tap or flap
``\4``    ɾ     voiced alveolar tap or flap
``\r```   ɽ     voiced retroflex tap or flap
``\\p``   ɸ     voiceless bilabial fricative
``\B``    β     voiced bilabial fricative
``\T``    θ     voiceless dental fricative
``\D``    ð     voiced dental fricative
``\S``    ʃ     voiceless postalveolar fricative
``\Z``    ʒ     voiced postalveolar fricative
``\s```   ʂ     voiceless retroflex fricative
``\z```   ʐ     voiced retroflex fricative
``\C``    ç     voiceless palatal fricative
``\\j``   ʝ     voiced palatal fricative
``\G``    ɣ     voiced velar fricative
``\X``    χ     voiceless uvular fricative
``\R``    ʁ     voiced uvular fricative
``\\X``   ħ     voiceless pharyngeal fricative
``\\?``   ʕ     voiced pharyngeal fricative
``\\h``   ɦ     voiced glottal fricative
``\K``    ɬ     voiceless alveolar lateral fricative
``\\K``   ɮ     voiced alveolar lateral fricative
``\P``    ʋ     voiced labiodental approximant        ``\\v``
``\\r``   ɹ     voiced alveolar approximant
``\\r```  ɻ     voiced retroflex approximant
``\\M``   ɰ     voiced velar approximant
``\l```   ɭ     voiced retroflex lateral approximant
``\L``    ʎ     voiced palatal lateral approximant
``\\L``   ʟ     voiced velar lateral approximant
========  ====  ====================================  =======

Non-pulmonic
~~~~~~~~~~~~

=========  ====  =====================================  ====================
Type       Gets  Name                                   Or type
=========  ====  =====================================  ====================
``\\O``    ʘ     voiceless bilabial click               ``\p_!``
``\\|``    ǀ     voiceless dental click                 ``\t_!``
``\\!``    ǃ     voiceless alveolar click               ``\t`_!``
``\\=``    ǂ     voiceless palatoalveolar click         ``\c_!``
``\\||``   ǁ     voiceless alveolar lateral click       ``\t_l_!``, ``\t_7``
``\b_<``   ɓ     voiced bilabial implosive
``\d_<``   ɗ     voiced alveolar implosive
``\\J_<``  ʄ     voiced palatal implosive
``\g_<``   ɠ     voiced velar implosive
``\\G_<``  ʛ     voiced uvular implosive
``\p_>``   pʼ    voiceless bilabial ejective
``\t_>``   tʼ    voiceless alveolar ejective
``\k_>``   kʼ    voiceless velar ejective
``\s_>``   sʼ    voiceless alveolar ejective fricative
=========  ====  =====================================  ====================

Other
~~~~~

========  ====  ========================================================  ========
Type      Gets  Name                                                      Or type
========  ====  ========================================================  ========
``\W``    ʍ     voiceless labial-velar fricative
``\H``    ɥ     voiced labial-palatal approximant
``\\H``   ʜ     voiceless epiglottal fricative
``\\<``   ʢ     voiced epiglottal fricative
``\\>``   ʡ     epiglottal plosive
``\\s``   ɕ     voiceless alveolo-palatal fricative
``\\z``   ʑ     voiced alveolo-palatal fricative
``\\l``   ɺ     voiced alveolar lateral flap
``\\x``   ɧ     simultaneous ʃ and x
``\5``    ɫ     velarized alveolar lateral approximant
``\K```   ꞎ     voiceless retroflex lateral fricative
``\\K```  𝼅     voiced retroflex lateral fricative
``\\C``   𝼆     voiceless palatal lateral fricative
``\\F``   𝼄     voiceless velar lateral fricative
``\\l```  𝼈     voiced retroflex lateral flap
``\\S``   ʪ     voiceless alveolar lateral and central fricative
``\\Z``   ʫ     voiced alveolar lateral and central fricative
``\\f``   ʩ     velopharyngeal fricative
``\\w``   ʬ     bilabial percussive
``\\t``   ʭ     bidental percussive
``\;``    ¡     sublaminal lower alveolar percussive click
``\\k``   ʞ     velar click                                               ``\k_!``
``\\I``   ᵻ     near-close central unrounded vowel
``\\U``   ᵿ     near-close central rounded vowel
``\@```   ɚ     rhotic mid central vowel
``\3```   ɝ     rhotic open-mid central vowel
``\_``    ◌͡     tie bar, for affricates like t͡s                           ``\__``
``\$``    ◌͢     sliding articulation, from one sound to the next like s͢θ
========  ====  ========================================================  ========

Vowels
~~~~~~

=======  ====  =================================  =======
Type     Gets  Name                               Or type
=======  ====  =================================  =======
``\1``   ɨ     close central unrounded vowel      ``\\i``
``\}``   ʉ     close central rounded vowel        ``\\u``
``\M``   ɯ     close back unrounded vowel
``\I``   ɪ     near-close front unrounded vowel
``\Y``   ʏ     near-close front rounded vowel
``\U``   ʊ     near-close back rounded vowel
``\2``   ø     close-mid front rounded vowel
``\\@``  ɘ     close-mid central unrounded vowel
``\8``   ɵ     close-mid central rounded vowel
``\7``   ɤ     close-mid back unrounded vowel
``\@``   ə     mid central unrounded vowel
``\E``   ɛ     open-mid front unrounded vowel
``\9``   œ     open-mid front rounded vowel
``\3``   ɜ     open-mid central unrounded vowel
``\\3``  ɞ     open-mid central rounded vowel
``\V``   ʌ     open-mid back unrounded vowel
``\O``   ɔ     open-mid back rounded vowel
``\{``   æ     near-open front unrounded vowel
``\6``   ɐ     near-open central unrounded vowel
``\&``   ɶ     open front rounded vowel
``\A``   ɑ     open back unrounded vowel
``\Q``   ɒ     open back rounded vowel
=======  ====  =================================  =======

Diacritics
~~~~~~~~~~

========  ====  ===========================  ================
Type      Gets  Name                         Or type
========  ====  ===========================  ================
``\_0``   ◌̥     voiceless
``\_v``   ◌̬     voiced
``\_h``   ʰ     aspirated
``\_t``   ◌̤     breathy voiced
``\_k``   ◌̰     creaky voiced
``\_w``   ʷ     labialized
``\'``    ʲ     palatalized                  ``\_'``, ``\_j``
``\_G``   ˠ     velarized
``\\_?``  ˤ     pharyngealized
``\_e``   ◌̴     velarized or pharyngealized
``\_>``   ʼ     ejective
``\_?``   ˀ     glottalized
``\_P``   ᶹ     labiodentalized
``\_d``   ◌̪     dental
``\_a``   ◌̺     apical
``\_m``   ◌̻     laminal
``\_N``   ◌̼     linguolabial
``\_+``   ◌̟     advanced
``\_-``   ◌̠     retracted
``\_"``   ◌̈     centralized
``\_x``   ◌̽     mid-centralized
``\_r``   ◌̝     raised
``\_o``   ◌̞     lowered
``\_A``   ◌̘     advanced tongue root
``\_q``   ◌̙     retracted tongue root
``\_O``   ◌̹     more rounded
``\_c``   ◌̜     less rounded
``\~``    ◌̃     nasalized                    ``\_~``
``\```    ˞     rhoticity                    ``\_```
``\=``    ◌̩     syllabic                     ``\_=``
``\_^``   ◌̯     non-syllabic
``\_n``   ⁿ     nasal release
``\_l``   ˡ     lateral release
``\_}``   ◌̚     no audible release
``\\_a``  ◌͇     alveolar
``\\_d``  ◌͆     dentolabial
``\_C``   ◌͍     labial spreading
``\_f``   ◌͎     whistled
``\\_f``  ◌͌     velopharyngeal friction
``\_;``   ◌͋     nasal escape
``\\_~``  ◌͊     denasal
``\_Y``   ◌͈     strong articulation
``\_y``   ◌͉     weak articulation
``\\_=``  ˭     unaspirated
``\\_V``  ˬ     post-voicing
``\\_<``  ↓     ingressive airflow
``\\_>``  ↑     egressive airflow
========  ====  ===========================  ================

Suprasegmentals
~~~~~~~~~~~~~~~

=======  ====  ============================  ========
Type     Gets  Name                          Or type
=======  ====  ============================  ========
``\"``   ˈ     primary stress
``\%``   ˌ     secondary stress              ``\,``
``\:``   ː     long                          ``\_:``
``\\:``  ˑ     half-long                     ``\\_:``
``\_X``  ◌̆     extra-short
``\||``  ‖     major (intonation) group
``\\-``  ‿     linking (absence of a break)
=======  ====  ============================  ========

Tones
~~~~~

========  ====  ===============  =======
Type      Gets  Name             Or type
========  ====  ===============  =======
``\<5>``  ˥     extra high tone
``\<4>``  ˦     high tone
``\<3>``  ˧     mid tone
``\<2>``  ˨     low tone
``\<1>``  ˩     extra low tone
``\_T``   ◌̋     extra high tone
``\_H``   ◌́     high tone
``\_M``   ◌̄     mid tone
``\_L``   ◌̀     low tone
``\_B``   ◌̏     extra low tone
``\_R``   ◌̌     rising tone      ``\_/``
``\_F``   ◌̂     falling tone
``\!``    ꜜ     downstep
``\^``    ꜛ     upstep
``\<R>``  ↗     global rise
``\<F>``  ↘     global fall
========  ====  ===============  =======
