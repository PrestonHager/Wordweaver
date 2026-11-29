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

Building Graphemes from Components
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A Grapheme can be built from other Graphemes in the same Script, called its Components.
That's how a Chinese character is built from radicals, a Hangul block from jamo, or an abugida syllable from a consonant and a vowel mark.

Pick a Grapheme in the table, and its Components show in the **Components** card below.
To add one, pick the Grapheme to use, its role, and its placement, and click **Add**.

- The **role** says what the Component hints at. A **Semantic Component** hints at meaning, a **Phonetic Component** hints at sound, and **Shape** is just part of how the Grapheme looks.
- The **placement** says where it sits: left, right, above, below, inside, around, or over the other Components.

Components are kept in order. Pick one to change its role and placement with **Update**, move it with the arrows, or take it off with **Remove**.
The same Component can be used more than once, like 木 twice in 林.
A Grapheme can't be built from itself, even through other Components, so those aren't offered.

The card also lists every Grapheme the picked one is a Component of, so you can see its family.
The **Built from** column in the Grapheme table shows each Grapheme's Components.
If you remove a Grapheme that's a Component of others, Wordweaver lists them and asks first, then takes it off them.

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

Syllabaries and abugidas
^^^^^^^^^^^^^^^^^^^^^^^^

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

Entry Rules and logographies
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A logography writes whole words, not sounds. Under the Spelling Rules, **Entry Rules** lets you give an Entry its own Graphemes, like a logogram.
Pick the Entry (type to find it), type its Graphemes, like ``U+E000``, and click **Add**.
An Entry Rule always wins over the Spelling Rules, so an Entry with its own logogram is spelled with it, even when the Spelling Rules could spell its Form.
Each Entry can have one Entry Rule per Orthography. Pick a row to change its Graphemes with **Update**, or click **Remove** to spell the Entry by its sound again.

A word built from Morphemes, with no Entry Rule of its own, is written with its Morphemes' Entry Rules in order, as long as every one of them has one.
Otherwise it's spelled by its sound.

An Entry without an Entry Rule falls back to the Spelling Rules. In a logography with no Spelling Rules at all, it's listed under **Gaps**, so you can see which words still need a logogram.
Removing an Entry from the Lexicon also removes its Entry Rules. If you remove a Grapheme an Entry Rule writes, the rule is shown in red and the Entry is spelled by its sound until you fix it.

Blocks and featural scripts
^^^^^^^^^^^^^^^^^^^^^^^^^^^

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

- A syllable with no matching block, or whose block has no code point, is a gap, and **Gaps** says "no block for /sa/ (ㅅ + ㅏ)". Build the block, or add a rule for its layout, to fill it.
- A syllable written with one Grapheme isn't composed, so a Syllable rule can still write a whole block itself, like a syllable with no Onset written ``a`` → ㅇ + ㅏ, which then becomes 아.
- A Form that doesn't fit the Syllable Structures is composed as one block.
- Entry Rules still win, and their Graphemes aren't composed.

Gaps
^^^^

Under the rules, **Gaps** lists every Form in the Lexicon that the Orthography can't fully spell, and the Phonemes, or syllables, that had no rule.
In a spelling, a ``?`` marks each Phoneme, or syllable, that couldn't be spelled.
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
