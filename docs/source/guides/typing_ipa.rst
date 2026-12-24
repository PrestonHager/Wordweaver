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
A shortcut is a backslash followed by the symbol's `X-SAMPA <https://en.wikipedia.org/wiki/X-SAMPA>`_ code, and it turns into the symbol as soon as you finish typing it.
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
==============  ======  ==============  ======

Some X-SAMPA codes have a backslash of their own, like ``?\`` for ʕ.
For those, leave that backslash out and type two at the front instead: ``\\?`` is ʕ, ``\\r`` is ɹ, and ``\\:`` is ˑ.
That way a backslash always starts a new shortcut, so ``\?\@`` gives ʔə.
When a longer shortcut starts with a shorter one, you get the short one's symbol first, and it changes when you type the rest:
``\@`` gives ə, and a backtick right after it makes it ɚ.

X-SAMPA has no codes for a few symbols, so Wordweaver adds its own: ``\\V`` for the labiodental flap ⱱ, ``\__`` for the tie bar ◌͡ (as in t͡s),
and ``\_5``, ``\_4``, ``\_3``, ``\_2``, and ``\_1`` for the tone letters ˥ ˦ ˧ ˨ ˩.
The palette's tooltips list the shortcut for every symbol.
