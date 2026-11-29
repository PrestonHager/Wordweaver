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
^^^^^^

An abjad writes consonants and leaves most vowels out.
Set the Writing System Type to abjad, and click **Leave Out Vowels** to add a rule that writes nothing for each vowel that doesn't have a rule yet.
You can also add one by hand: type the Phoneme and leave the Graphemes empty.
Phonemes left out like this aren't gaps. They're spelled, just with nothing.
Add rules with a context for the places where a vowel is written after all, like /a/ → ``ا`` where # _ for a vowel at the start of a word.

Gaps
^^^^

Under the rules, **Gaps** lists every Form in the Lexicon that the Orthography can't fully spell, and the Phonemes that had no rule.
In a spelling, a ``?`` marks each Phoneme that couldn't be spelled.
Add rules for those Phonemes to fill the gaps.

The **Lexicon** shows each Entry's spelling in every Orthography next to its Form, written like ⟨shala⟩, with the primary one first.
Hover over an Entry to see which Orthography each spelling is from.

Reading Text Back
^^^^^^^^^^^^^^^^^

**Read Back** turns text written in the Orthography back into the Forms it spells.
Type or paste the text and click **Read**. Each word is read on its own, and words are split at spaces and at punctuation the Script doesn't have.
Type Graphemes as the characters themselves, or as code points like ``U+E000``.

Reading back isn't always one-to-one, so each word lists every Form that spells it:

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
