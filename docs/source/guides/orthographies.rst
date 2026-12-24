Orthographies in depth
======================

This guide covers every kind of writing system, from alphabets to logographies, and how Forms are spelled and read back.
For the short version, see :ref:`Orthographies` in the User Guide.

An Orthography is how one Language writes its Forms in one of the Project's Scripts.
A Language can have several, like a native script and a romanization, and one of them is marked as primary.
Two Languages can write with the same Script and still spell things their own way.

.. contents:: In this guide
   :local:
   :depth: 2

Making an Orthography
---------------------

Type a name, pick the Script it writes with, and click **Add**. Add a Script on the **Scripts** page first if there isn't one yet.
The first Orthography is the primary one. Pick another and click **Make Primary** to change that.
The primary Orthography's spelling is shown first everywhere, and it's the one the Paradigm table spells each cell in.

Each Orthography has a **Writing System Type**: alphabet, abjad, abugida, syllabary, logography, or featural.
It's only a label that says how the Orthography uses its Script, and it doesn't change how anything is spelled.

Moving an Orthography to another Script
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Click **Move to Script…** next to the Script an Orthography writes with to make it write with another one, or with a new Script of its own.
That's how a logography started on a shared Script, like Latin, gets a font and a Keyboard Layout of its own.
The Graphemes it writes with come along, with their Glyphs, code points, and Components, and its Entry Rules, Spelling Rules, punctuation, and Collation Order keep writing them,
so text you've typed keeps working. The dialog says what it will do before you click **Move**:

- A Grapheme only this Orthography writes with is **moved**. It's taken off the old Script's keyboard.
- A Grapheme another Orthography still writes with, or that something staying behind is built from, is **copied**, and the copy keeps its Glyph and code point.
  Tick **Copy them** to copy every Grapheme and leave the old Script as it was.
  A copy of a Private Use Grapheme keeps its code point, so text typed with it still means the same, and both Scripts have that code point then.
- A letter the other Script already has, like ``a`` in both, isn't brought along: the Orthography writes the other Script's own.

Spelling Rules
--------------

A Spelling Rule says how to write a Phoneme, or a sequence of Phonemes, with Graphemes.
Type the Phonemes in IPA, like ``ʃ`` or ``ts``, and the Graphemes to write them with, like ``sh`` or ``c``, and click **Add**.
Type Graphemes as the characters themselves, or as code points like ``U+E000`` for an invented script.
Leave the Graphemes empty for Phonemes that aren't written at all.

To spell a Form, Wordweaver goes through its Phonemes and uses the longest rule that fits at each point.
That's how digraphs work: with rules for ``t``, ``s``, and ``ts``, the Form /tsa/ is spelled with the ``ts`` rule, not ``t`` then ``s``.
If two rules spell the same Phonemes, the higher one in the table wins. Use the arrow buttons to move a rule up or down.

A rule can also say **Where** it applies, so one Phoneme can be spelled differently in different places.
Pick what has to come right before the Phonemes and right after them: anything, the word edge (``#``), a Phoneme Class, or a Phoneme.
This is the same notation as Allophone Rules. For example, with a rule /s/ → ``s`` and a rule /s/ → ``ss`` where Vowel _ Vowel,
the Form /asa/ is spelled ``assa`` and /sat/ is spelled ``sat``.
The longest rule still wins first. Among rules for the same Phonemes that fit, the one that says more about where it applies wins,
so a rule with both sides set beats a rule with one side, which beats a rule for anywhere. Only then does the order in the table matter.
If no rule fits a Phoneme in some place, like when its only rule is for between vowels, that spot is a gap.

If you remove a Grapheme from its Script, the rules that write it are kept but shown in red, and they spell nothing until you fix them.
If you remove a Phoneme or Phoneme Class that a rule's context names, the rule is shown in red and spells nothing too.
Give it a new context before you save, since a rule whose context is gone isn't saved, just like an Allophone Rule.

Abjads
------

An abjad writes consonants and leaves most vowels out.
Set the Writing System Type to abjad, and click **Leave Out Vowels** to add a rule that writes nothing for each vowel that doesn't have a rule yet.
You can also add one by hand: type the Phoneme and leave the Graphemes empty.
Phonemes left out like this aren't gaps. They're spelled, just with nothing.
Add rules with a context for the places where a vowel is written after all, like /a/ → ``ا`` where # _ for a vowel at the start of a word.

Syllabaries and abugidas
------------------------

The box before the Phonemes picks what a rule matches. Most rules are **Phonemes** rules, which write their Phonemes wherever they are.

A **Syllable** rule writes a whole syllable, which is how you build a syllabary, like ``ka`` → か.
Wordweaver splits each Form into syllables with the Language's Syllable Structures from the **Phonotactics** page,
so add those first. Syllable rules are tried before Phonemes rules at the start of each syllable, and the longest one that fits wins.
A syllable rule can also write just the start of a syllable, and Phonemes rules write the rest, like ``ka`` → か and ``n`` → ん for /kan/.
In an Orthography with syllable rules, each syllable is spelled on its own, and a syllable nothing can spell shows up as one gap, like "no rule for /tu/".
New rules start as Syllable rules when the Orthography's Writing System Type is syllabary.

A **Vowel mark** rule is for an abugida like Devanagari, where each consonant letter carries a vowel and other vowels are marks on it.
Add Phonemes rules for the consonant letters, and for the vowels on their own, like ``i`` → इ. Then add a Vowel mark rule for each vowel's mark, like ``i`` → ि.
The mark is used when the vowel comes right after a consonant in the same syllable, so /ki/ is written कि. Anywhere else, like at the start of a word, the vowel's own letter is used.
For the inherent vowel, which the consonant letter already carries, add a Vowel mark rule with no Graphemes, like ``a`` → nothing, so /ka/ is just क.
A Form that doesn't fit the Syllable Structures is still spelled: syllable rules don't fit anywhere in it, and a vowel mark goes on any vowel right after a consonant.
Contexts (**Where**) work for Syllable and Vowel mark rules too. They look at the whole Form, so ``#`` is the edge of the word, not of the syllable.
When reading an abugida back, a bare consonant and one with the inherent vowel look the same, so both Forms are offered.

Entry Rules and logographies
----------------------------

A logography writes whole words, not sounds. Under the Spelling Rules, **Entry Rules** lets you give an Entry its own Graphemes, like a logogram.
Pick the Entry (type to find it), type its Graphemes, like ``U+E000``, and click **Add**.
An Entry Rule always wins over the Spelling Rules, so an Entry with its own logogram is spelled with it, even when the Spelling Rules could spell its Form.
Each Entry can have one Entry Rule per Orthography. Pick a row to change its Graphemes with **Update**, or click **Remove** to spell the Entry by its sound again.

A word built from Morphemes, with no Entry Rule of its own, is written with its Morphemes' Entry Rules in order, as long as every one of them has one.
Otherwise it's spelled by its sound.

An Entry without an Entry Rule falls back to the Spelling Rules. In a logography with no Spelling Rules at all, it's listed under **Gaps**, so you can see which words still need a logogram.
Removing an Entry from the Lexicon also removes its Entry Rules. If you remove a Grapheme an Entry Rule writes, the rule is shown in red and the Entry is spelled by its sound until you fix it.

Seeding a logography from the Lexicon
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Writing an Entry Rule for every word by hand is slow, so a logography can seed itself from the Lexicon.
Set the Orthography's Writing System Type to logography, then click **Seed from Unused Words…** under Entry Rules.
Each Entry that doesn't have an Entry Rule in this Orthography yet gets a new Grapheme in the Script, named after its first Gloss,
with an automatic Private Use code point, and an Entry Rule that writes the Entry with it. These are its **Logograms**.
The dialog says how many it will add and lists them. Pick a **Tag** or a **Part of Speech** to seed only those Entries.

**Add them to** picks the Script they go in: the Orthography's own, or **A new Script of its own**, named after the Orthography.
A new Script gives the Logograms a font and Keyboard Layout of their own, and the Orthography moves to it first, like **Move to Script…** does.
When the Orthography's Script is shared with another Orthography or has other Graphemes, like the letters of a Latin preset, the dialog says so
and picks a new Script for you.
Entries without a Form yet are left out, and seeding again only adds the Entries that are still missing, so it never adds the same word twice.

Next, click **Draw Logograms** to draw their Glyphs. The button says how many Logograms still have no Glyph.
The Glyph editor opens on the first one and shows the Entry's Gloss and Form above the canvas, so you know what you're drawing.
Draw it, then click **Next Undrawn**, or press Ctrl+Enter, to save it and go straight to the next one, in the order of the Entry Rules.
Click **Save** to save and stop, or **Cancel** to stop without saving. You never have to pick the Grapheme or the Entry Rule yourself: the link stays as it was.
Saving a Logogram empty skips it for now, and **Draw Logograms** comes back to it next time.

Seeding is one action, so if you seeded the wrong words, click **Undo Seed** to remove its Graphemes and their Entry Rules together.
A Logogram you've drawn, or that's used somewhere else by then, like as a Component, by a Spelling Rule, or on the keyboard, is kept.
**Undo Seed** is there until you pick another Orthography or close the app. It doesn't move the Orthography back to the Script it was on.

Once they're drawn, the Logograms are on the **Scripts** page under the Orthography's Script, drawn from their Glyphs and named after their Glosses,
and **Export Font** there makes a font with each one on its Private Use code point.
To type them, see :ref:`typing-a-logography`.

Blocks and featural scripts
---------------------------

A featural script like Hangul writes each sound with its own letter, then packs a syllable's letters into one block, so ㄱ + ㅏ + ㄴ is written 간.
To do that, first build the blocks on the **Scripts** page: add each block as a Grapheme with its code point, and give it the letters as Components,
in order, with their placements, like ㄱ on the left, ㅏ on the right, and ㄴ below.
Then add Spelling Rules for the letters in the Orthography, like ``k`` → ㄱ, as for an alphabet.

Under **Blocks**, each **Composition Rule** is one layout a block can have, like Left + Right + Below.
Pick a placement for each of the syllable's Graphemes (two to four of them) and click **Add**, or click **Use the Script's Layouts** to add a rule for every layout the Script's blocks are built in.
The table shows how many of the Script's blocks each layout has.

Once an Orthography has a Composition Rule, each syllable is spelled on its own with the Spelling Rules, then written as one block:
the block whose Components are the syllable's Graphemes, in order, with a rule's placements.
The roles of the Components don't matter, but the placements do, so for Hangul you'd add both Left + Right (가) and Above + Below (고).
If two rules both find a block for the same letters, the higher one in the table wins.

- A syllable with no matching block is a gap, and **Gaps** says "no block for /sa/ (ㅅ + ㅏ)". Build the block, or add a rule for its layout, to fill it.
- A syllable written with one Grapheme isn't composed, so a Syllable rule can still write a whole block itself, like a syllable with no Onset written ``a`` → ㅇ + ㅏ, which then becomes 아.
- A Form that doesn't fit the Syllable Structures is composed as one block.
- Entry Rules still win, and their Graphemes aren't composed.

Conventions
-----------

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

.. _collation-order:

Collation Order
---------------

**Collation Order** says the order the Orthography's spellings are sorted in, like in the printable dictionary.
Without one, spellings sort in the Script's Grapheme order, the order on the **Scripts** page.

Type the Graphemes in the order you want, with spaces between them, like ``a e i o u k t``, and click **Set**.
Type Private Use Graphemes as their code points, like ``U+E000``.

- Graphemes you leave out come after the ones you list, in the Script's order.
- A capital sorts with its small letter, so *Ka* and *ka* sit together, unless you list the capital too.
- Spellings are compared Grapheme by Grapheme, so a digraph like ⟨sh⟩ sorts as ⟨s⟩ then ⟨h⟩.
  To sort it as one letter, add it to the Script as a Grapheme of its own and spell with that.

Click **Use Script Order** to go back to the Script's order. A Grapheme you remove from the Script drops out of the order.

Gaps
----

Under the rules, **Gaps** lists every Form in the Lexicon that the Orthography can't fully spell, and the Phonemes, or syllables, that had no rule.
In a spelling, a ``?`` marks each Phoneme, or syllable, that couldn't be spelled.
Add rules for those Phonemes to fill the gaps.

The **Lexicon** shows each Entry's spelling in every Orthography next to its Form, written like ⟨shala⟩, with the primary one first.
Hover over an Entry to see which Orthography each spelling is from.

Reading Text Back
-----------------

**Read Back** turns text written in the Orthography back into the Forms it spells.
Type or paste the text and click **Read**. Each word is read on its own, and words are split at spaces and at punctuation the Script doesn't have.
The Orthography's **Conventions** are undone too: its separator and the Graphemes it writes punctuation with split words, and with capitals on, a capital at the start of a word is read as its small letter. A Grapheme a Spelling Rule writes is always read as itself.
A block written by a **Blocks** rule is split into its Components and read as one syllable. A block whose layout has no rule is only read if a Spelling Rule writes it.
Type Graphemes as the characters themselves, or as code points like ``U+E000``.

Reading back isn't always one-to-one, so each word lists the Forms that spell it, up to 12 of them, and says how many more there are:

- With rules /ʃ/ → ``sh``, /s/ → ``s``, and /h/ → ``h``, the word ``shak`` could be /ʃak/ or /shak/.
- In an abjad, the vowels aren't written, so ``kt`` could be /kt/, /kata/, /kit/, and many more.
- If two rules write the same Graphemes, either Phoneme could be behind them.

Under the Forms, Read Back says where the word is ambiguous, like "⟨sh⟩ can be read as /ʃ/ or /sh/".
Forms that an Entry in the Lexicon has come first, with the Entry's Gloss. Then come Forms that fit the Phonotactics,
if the Language has Syllable Structures, then the Forms that leave the fewest Phonemes unwritten.
A Form is only listed if spelling it gives back exactly the same text, so contexts are respected:
with a rule that writes /s/ as ``ss`` between vowels, ``assa`` reads as /asa/ (or /assa/), but ``asa`` can't be read.

An abjad word can have thousands of readings, so Read Back stops after the first 200, starting with the ones that leave the fewest Phonemes out.
Lexicon Entries are always found, however many readings there are.

When a word can't be read, Read Back says where it stopped: a character that isn't a Grapheme in the Script,
a Grapheme no Spelling Rule writes, or a spot where the rules that write it don't fit.
