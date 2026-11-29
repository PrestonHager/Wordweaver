.. _User Guide:

User Guide
==========

This section is work in progress. Changes are expected and current documentation is not stable.
If you would like to help us improve this documentation, see the `Contributing <contributing>`_ section for more.

Scripts
-------

A Script is a set of Graphemes, the written symbols a Language uses, plus the direction its text runs.
Scripts belong to the whole Project, so related Languages can share one, the way the Romance languages share the Latin alphabet.
Open the **Scripts** page from the sidebar to see and edit them.

Making a Script
^^^^^^^^^^^^^^^

Type a name and click **Add** to make an empty Script.
To set up a romanization quickly, pick a Unicode script under **Start from**, like Latin, Cyrillic, Greek, Hebrew, or Arabic, and click **Add from Preset**.
That fills in the script's basic letters and its writing direction. If you type a name first, the new Script gets that name.

Each Script has a **Direction**: left to right, right to left, or top to bottom.
The preview under it shows every Grapheme laid out that way.

Adding Graphemes
^^^^^^^^^^^^^^^^

Add a Grapheme by its Unicode code point, written like ``U+0283``, ``0x283``, or just the character itself, like ``ʃ``.
The name is optional. Without one, the Grapheme takes its Unicode name, like "latin small letter esh".
Pick a Grapheme in the table to change its name or code point with **Update**, or take it out with **Remove**.

Invented scripts
^^^^^^^^^^^^^^^^

For a script of your own, use code points in a Unicode Private Use Area, like ``U+E000`` to ``U+F8FF``, and pick a **Font** that has your characters in it.
The Script's Graphemes are always shown in that font. A font that isn't installed on the computer is kept, and shows as "not installed".

You can also add a Grapheme with a name and no code point, for a symbol you'll draw later.
It's shown as not displayable until it has a code point or a Glyph.

Removing a Script also removes every Orthography that writes with it. Wordweaver asks first and names them.

Orthographies
-------------

An Orthography is how one Language writes its Forms in one of the Project's Scripts.
A Language can have several, like a native script and a romanization, and one of them is marked as primary.
Two Languages can write with the same Script and still spell things their own way.
Open the **Orthographies** page from the sidebar to edit the picked Language's Orthographies.

Making an Orthography
^^^^^^^^^^^^^^^^^^^^^

Type a name, pick the Script it writes with, and click **Add**. Add a Script on the **Scripts** page first if there isn't one yet.
The first Orthography is the primary one. Pick another and click **Make Primary** to change that.
The primary Orthography's spelling is shown first everywhere.

Each Orthography has a **Writing System Type**: alphabet, abjad, abugida, syllabary, logography, or featural.
It's only a label that says how the Orthography uses its Script, and it doesn't change how anything is spelled.

Spelling Rules
^^^^^^^^^^^^^^

A Spelling Rule says how to write a Phoneme, or a sequence of Phonemes, with Graphemes.
Type the Phonemes in IPA, like ``ʃ`` or ``ts``, and the Graphemes to write them with, like ``sh`` or ``c``, and click **Add**.
Type Graphemes as the characters themselves, or as code points like ``U+E000`` for an invented script.
Leave the Graphemes empty for Phonemes that aren't written at all.

To spell a Form, Wordweaver goes through its Phonemes and uses the longest rule that fits at each point.
That's how digraphs work: with rules for ``t``, ``s``, and ``ts``, the Form /tsa/ is spelled with the ``ts`` rule, not ``t`` then ``s``.
If two rules spell the same Phonemes, the higher one in the table wins. Use the arrow buttons to move a rule up or down.

If you remove a Grapheme from its Script, the rules that write it are kept but shown in red, and they spell nothing until you fix them.

Conventions
^^^^^^^^^^^

Under the rules, **Conventions** says how Texts are written in the Orthography.
They don't change how a Form is spelled, only how a Sentence is written out on the **Texts** page.

- **Capitalization** is **Off**, or **Start of a Sentence** to give the first word a capital, like *Shati mira.*
  Only the word's first Grapheme changes, so ⟨sh⟩ becomes ⟨Sh⟩.
  A letter is capitalized only if its capital is in the Script too, so Scripts without case, like Hebrew, Arabic,
  or an invented script in Private Use code points, are left as they are. The card says so.
- **Between words** is a **Space**, a **Separator**, or **Nothing**.
  For a separator, type its Grapheme, like ``·``, and click **Set**. It goes between two words,
  but not next to punctuation, since the mark already splits the words. Pick **Nothing** for scripts written without breaks.
- **Punctuation** lists the marks written with Graphemes of their own. Type the mark as you type it in Sentences, like ``?``,
  and the Graphemes to write it with, like ``;`` for Greek, and click **Set**. Leave the Graphemes empty to leave the mark out.
  Marks that aren't in the table are written as typed.

Under the table, the first Sentence of the Language's Texts is written out with the conventions, so you can check them.
You still type Sentences with spaces between words and the marks as you usually type them.
If you remove a Grapheme the conventions use, the separator falls back to a space and the mark is written as typed until you fix it.

Gaps
^^^^

Under the rules, **Gaps** lists every Form in the Lexicon that the Orthography can't fully spell, and the Phonemes that had no rule.
In a spelling, a ``?`` marks each Phoneme that couldn't be spelled.
Add rules for those Phonemes to fill the gaps.

The **Lexicon** shows each Entry's spelling in every Orthography next to its Form, written like ⟨shala⟩, with the primary one first.
Hover over an Entry to see which Orthography each spelling is from.

Texts
-----

A Text is a story, a poem, or a set of examples written in one Language.
Open the **Texts** page from the sidebar to write Texts in the picked Language.
Type a name and click **Add** to start one. You can rename or remove it, and removing a Text with Sentences asks first.

Writing Sentences
^^^^^^^^^^^^^^^^^

Type a Sentence's words in the first box, and what it means in the **Free translation** box, then click **Add** or press Enter.
Type each word in IPA, like ``ʃati``, or spelled in the Orthography you're viewing, like ``shati``.
Wordweaver links each word to an Entry in the Lexicon, or to one of its inflected forms from its Paradigm.
So ``ʃati`` can be the plural of the Entry /ʃat/, and the Sentence shows it as a plural even if you later change the Grammar's rules.
Punctuation, like ``.``, ``,``, ``¿``, or ``«``, is kept as it is.

Pick a Sentence to change it. Its words and translation go back in the boxes, and **Update** saves your changes.
Use the arrow buttons to move it up or down, and **Remove** to take it out.
**New Sentence** clears the boxes so you can type another.

Under the boxes, **Words** shows each word of the picked Sentence, with its Form, its Entry's Glosses, and the Values of the inflected form, like ``PL``.
If a word could be more than one Entry, like two Homophones, pick it in the table and choose which one it is.

Words that aren't in the Lexicon
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A word that doesn't match any Entry is marked with ⚠ and "Not in the Lexicon".
Pick it in the **Words** table, check its Form, type a Gloss, and click **Coin Entry** to add it to the Lexicon.
Every place you typed that word, in any Text, then uses the new Entry.

If you remove an Entry that a Text uses, the Lexicon warns you first.
Its words stay in the Text, marked as not in the Lexicon, so you can coin them again.

Reading a Text in an Orthography
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Use **Show in** to read the Text in IPA or in any of the Language's Orthographies. It starts on the primary one.
Each word is spelled from its inflected Form, and a ``?`` marks each Phoneme with no Spelling Rule.
Sentences with gaps or unknown words are shown in red, with a ⚠ line saying what's wrong.
