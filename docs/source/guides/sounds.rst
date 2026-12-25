Sounds and Phonotactics in depth
================================

This guide covers every card on the **Phonology** and **Phonotactics** pages.
For the short version, see :ref:`Phonology` and :ref:`Phonotactics` in the User Guide.

.. contents:: In this guide
   :local:
   :depth: 2

The Phonology page
------------------

From the top, the page has the **Phoneme Inventory** card, then **Phoneme Classes**, **Allophone Rules**, **Phoneme Frequency**, and **Suprasegmentals**,
and at the bottom the **Pulmonic Consonants** and **Vowels** charts.

Adding Phonemes
~~~~~~~~~~~~~~~

Click a sound on a chart to add it to the inventory, and click it again to take it out.
Hover over a sound to see its IPA name, like */p/ voiceless bilabial plosive*.

- On the **Pulmonic Consonants** chart, the rows are the manners and the columns are the places, with voiceless sounds on the left of each cell and voiced on the right.
  The chart is wide, so it scrolls sideways on its own.
- On the **Vowels** chart, the vowels sit on the IPA trapezoid, from front to back and close to open, with unrounded vowels on the left of each point and rounded on the right.

The **Phoneme Inventory** card lists each Phoneme as a chip, with a count next to the title.
Click a chip's **×** to remove it, the same as clicking it on a chart.
Hover over a chip to see the Phoneme's name and the Phoneme Classes it's in.
A Phoneme with :term:`Allophones <Allophone>` shows them next to it, like *t [ɾ ʔ]*.

Off-chart Phonemes and diacritics
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Sounds that aren't on the two charts, like the click *ǀ*, the affricate *t͡s*, or a sound with a diacritic like *pʰ*, *ã*, or *e̯*,
go in the box under the chips. Type the symbol, or use the **Ω** button (see :doc:`typing_ipa`), and click **Add** or press Enter.

The symbol has to be one IPA consonant or vowel, maybe with IPA diacritics after it.
The box warns you as you type if it isn't, like *x2 isn't an IPA consonant or vowel.*, or if the Phoneme is already in the inventory, and **Add** stays off until it's fixed.
A Phoneme with diacritics has its letter's features, so */pʰ/* is still a stop and goes in the same default Classes as */p/*.
Its chip's tooltip says *Off-chart Phoneme* when the charts don't have it.

You can also add a Phoneme from the Entry editor, when a Form uses a sound the inventory doesn't have (see :ref:`adding-and-editing-entries`).

Phoneme Classes
~~~~~~~~~~~~~~~

A :term:`Phoneme Class` is a named group of Phonemes, like consonants, vowels, or nasals.
Classes can overlap, so one Phoneme can be in many.
Syllable Structures, Phonotactic Constraints, Allophone Rules, Inflection conditions, and Sound Changes all use them, so one rule can cover a whole group of sounds.

The **Phoneme Classes** card has the Classes on the left and the picked Class on the right.
Each one in the list shows its label, its name, and how many Phonemes are in it, like *N · Nasal (3)*.

- The **default Classes**, like Consonant, Vowel, Nasal, Stop, Fricative, and Lateral, fill in by themselves from IPA features as you add Phonemes.
  Once you change which Phonemes are in one, it's marked *edited* and stops filling in by itself.
  Default Classes can't be deleted.
- Most Languages leave lots of the default Classes empty, so empty ones are hidden. Tick **Show empty Classes** to see them all.
- **New Class** asks for a name and adds a Class of your own, marked *yours*. Click the trash button to delete one of your own Classes.

Pick a Class to edit it. Click the Phonemes under it to put them in the Class or take them out.
Change its name, or its **Label**, and click **Save** or press Enter.
The label is the short name Syllable Structures use, like *C*, *V*, or *N*, so give one to any Class you want to use in a Syllable Structure.
Consonant starts as *C*, Vowel as *V*, Nasal as *N*, Stop as *S*, Fricative as *F*, and Lateral as *L*.

Allophone Rules
~~~~~~~~~~~~~~~

An Allophone is one of the ways a Phoneme is actually said, like the flapped *t* in English *butter*.
An Allophone Rule says which Allophone a Phoneme becomes in a context, like */t/ → [ɾ] / Vowel _ Vowel*.

The **Allophone Rules** card lists the rules, and under it a form that reads like the rule:

1. Pick the Phoneme.
2. Type the Allophone after the **→**, like *ɾ*.
3. Pick what comes before and after the **_**. Each side can be **anything**, **# word edge**, a Phoneme Class, or a single Phoneme.
4. Click **Add Rule**.

Pick a rule in the list to load it into the form, change it, and click **Save Changes**, or click **Remove** to take it out.
**Add Rule** stays off until the inventory has at least one Phoneme.
The rules show next to their Phonemes in the inventory, and in the Grammar Sketch.

.. _phoneme-frequency:

Phoneme Frequency
~~~~~~~~~~~~~~~~~

The **Phoneme Frequency** card has a box for each Phoneme, for how common it is, as a weight.
Leave a box blank and that Phoneme counts as 1, so leaving them all blank makes every Phoneme equally common.
Type *3* for a Phoneme you want three times as often as a blank one, or *0.5* for half as often. A Frequency has to be a positive number.

The Word Generator uses these weights to pick sounds, so its Forms sound more like your Language (see :ref:`the-word-generator`).

Suprasegmentals and Tone
~~~~~~~~~~~~~~~~~~~~~~~~

A :term:`Suprasegmental` belongs to a whole syllable instead of one Phoneme: :term:`Stress`, :term:`Tone`, or Length.
The **Suprasegmentals** card turns them on for the whole Language:

- **Uses Stress** lets the Language stress one syllable of each word. Pick where it goes on the Phonotactics page (see `Stress, Tone, and Length`_).
- **Uses Length** lets Phonemes be long, like *aː*. Pick the positions they can go in on the Phonotactics page.
- **Tones** lists the Language's tones, split by commas, like *high, mid, low*, or tone letters like *˥, ˧, ˩*. Click **Save Tones** or press Enter. Leave it blank for no tones.

These settings decide what the Word Generator marks on the Forms it makes, and what the Grammar Sketch says about the sound system.

Copying the inventory
~~~~~~~~~~~~~~~~~~~~~

Click **Copy** at the top of the page, or pick **Edit › Copy Phoneme Inventory** (**Ctrl+Shift+C**), to copy the Phonemes to the clipboard as a list, like *p, t, k, a, i, u*.
The status bar says when it's copied.
You can paste the list into any other app, like a notes file or a forum post.
**Edit › Paste** doesn't fill an inventory from the clipboard yet, so to give another Language the same sounds, click them on its charts,
or make it a daughter, which starts with a copy of its parent's inventory (see :doc:`language_families`).

The Phonotactics page
---------------------

A Language's :term:`Phonotactics` are its rules for how Phonemes combine.
The **Phonotactics** page has the **Syllable Structures**, the **Phonotactic Constraints**, the **Stress** rule, a box to **Check a Form**, and the **Word Generator**.

Wordweaver checks Forms against these rules all over the app: in the Lexicon, in each Paradigm cell, in the Word Generator, and when it adapts a Loanword.
Breaking them is only ever a warning, so you can always save a Form that doesn't fit.

Syllable Structures
~~~~~~~~~~~~~~~~~~~

A :term:`Syllable Structure` is an allowed shape of a :term:`Syllable`, like *(C)V(C)*.
Each letter is a Phoneme Class label, parentheses make a position optional, and positions next to each other make a cluster, like *(C)(C)V*.
So *(C)V(C)* means an optional consonant, a vowel, and another optional consonant.

Wordweaver splits each structure into its :term:`Onset`, :term:`Nucleus`, and :term:`Coda`, the start, core, and end of the syllable.
The Nucleus needs at least one vowel that can carry a syllable.
A non-syllabic vowel, like */e̯/*, fills a vowel position, but only next to a syllabic one, as in the diphthong */ae̯/*.

To add a structure:

1. Under **Builder**, click a label button to add that position. Tick **Optional** first to add it in parentheses.
   There's a button for every Phoneme Class with a label. Hover over one to see the Class and its Phonemes.
   You can also type the notation straight into the box, like *(C)V(C)*, and the **×** button takes off the last position.
2. Check the preview under the box. It draws the positions grouped under **Onset**, **Nucleus**, and **Coda**, with optional ones dashed.
3. Under **Length**, tick the positions that can hold a long Phoneme, like *aː*. These are only on when **Uses Length** is ticked on the Phonology page.
4. Under **Frequency**, type how common the structure is in generated Forms, or leave it blank (see `Rare structures`_).
5. Click **Add Structure**.

A Language can have several structures, like *CV* and *CVC*, and a Form fits if each of its syllables fits one of them.
The list shows each structure with its parts, Length, and Frequency, like *(C)V(C)    Onset: (C)  ·  Nucleus: V  ·  Coda: (C)*.
Pick one to load it into the builder, change it, and click **Save Changes**, or click **Remove** to take it out.

If a structure names a Class that's been removed or relabeled, or its Nucleus Class no longer holds vowels, the list marks it with ⚠ and why.
It's skipped until you fix it, on this page or on the Phonology page.

Rare structures
^^^^^^^^^^^^^^^

The Word Generator picks each structure equally often, unless you give it a **Frequency**, a weight like a Phoneme's.
A blank one counts as 1, so with *(C)V(C)* left blank and *(C)VCC* at *0.05*, about one syllable in twenty is a *(C)VCC*.
It only changes what gets generated. A Form that uses a rare structure still fits the Phonotactics.

Phonotactic Constraints
~~~~~~~~~~~~~~~~~~~~~~~

A :term:`Phonotactic Constraint` bans or limits which Phonemes can go where, like *no /ŋ/ in an Onset*.
Under **Add Phoneme or Class**, there's a button for every Phoneme Class and every Phoneme.
Each one you click is an atom, and the atoms you've picked show under the buttons. **Clear Sequence** starts again.

Then pick where the constraint applies:

- The Syllable Part: **Anywhere**, **Onset**, **Nucleus**, or **Coda**.
- Which syllables: **Any syllable**, **First syllable**, **Middle syllable**, **Last syllable**, **Only syllable** (in a one-syllable word), **Non-first syllables**, or **Non-last syllables**.
  The syllable of a one-syllable word is both the first and the last. A sequence that runs across syllables goes by the one it starts in.
- What it does: **Ban sequence**, **Only allow sequence**, **Match a feature**, or **Limit sequence to a list**.
- **Across syllable boundaries**, which lets a sequence run from one syllable into the next, like a Coda */n/* and the next Onset */k/*.

Then click **Add Constraint**. It goes in the list written out, like *ban ŋ in onset of any syllable*. To take one out, pick it and click **Remove**.

Position bans
^^^^^^^^^^^^^

Pick one atom to ban a Phoneme or Class from a place.
For example, pick *ŋ*, **Onset**, **Any syllable**, and **Ban sequence** for *no /ŋ/ at the start of a syllable*,
or pick *S* (Stop), **Coda**, **Last syllable** for *no stops at the end of a word*.

To allow something only at the end of a word, ban it in the **Non-last syllables**.
For example, *l k* in the **Coda** of the **Non-last syllables** lets */lk/* end a word, as in *talk* and *tatalk*, but not a syllable inside one, as in *talkta*.

Sequence bans and requirements
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Pick several atoms in order to ban a sequence, like *S S* to ban two stops in a row, or *s r* to ban */sr/*.
With **Anywhere** and **Across syllable boundaries** ticked, the sequence is banned even when it's split between two syllables.

**Only allow sequence** works the other way round: in the syllables and part you picked, the sounds there have to be exactly that sequence.
For example, *N* in the **Coda** of the **Last syllable** means a word can only end in a nasal.

Only certain pairs
^^^^^^^^^^^^^^^^^^

**Limit sequence to a list** says that wherever a sequence turns up, it has to be one of the ones you list.
Use it for a Language with the diphthongs */ai̯/*, */ei̯/*, and */oi̯/*, and no others:

1. Pick **Limit sequence to a list**.
2. Pick the sequence, like a Class of full vowels then a Class of glides, and click **Set Sequence**.
3. Pick each pair to allow, like *a i̯*, and click **Allow This** after each one.
4. Click **Add Constraint**.

A vowel without a glide still passes, since the rule is only about the two together.

The nasal place rule
^^^^^^^^^^^^^^^^^^^^

**Match a feature** makes one spot share an IPA feature with a later one, like a Coda nasal taking the place of the consonant after it, as in *imbo* and *anto*, but not *inbo*.
When you pick it, a **Matches** row shows up:

1. Pick one atom for the first spot, like *N*, and the part it's in, like **Coda**.
2. Pick the feature: **Place**, or **Whole Phoneme** when both have to be the same Phoneme (see `Doubled consonants`_).
3. Pick the second spot: **Any Phoneme**, a Class, or a single Phoneme, and its part, which starts on **Onset**.
4. Leave **In the next syllable** ticked to compare with the next syllable, or untick it to compare inside the same syllable.

This one reads like *Coda Nasal matches place of next Onset*.
Places count only when they're the same IPA place, so a dental and an alveolar don't match.

Doubled consonants
^^^^^^^^^^^^^^^^^^

To let a Coda hold two consonants only when they're the same one, as in *tatt* but not *tatd*:
pick *C* in the **Coda**, **Match a feature**, **Whole Phoneme**, and **Any Phoneme** in the **Coda**, and untick **In the next syllable**.
It reads *Coda Consonant is the same Phoneme as Coda of the same syllable*.

Switching constraints on and off
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Each constraint in the list has a box. Untick it to switch the constraint off without removing it, and tick it again to switch it back on.
An off constraint is greyed out and says *(off)*, and the Form check, the Word Generator, the Lexicon, and the Grammar Sketch all ignore it until it's back on.
This is handy for trying out a rule, or for seeing which older Entries a new rule would catch.

Stress, Tone, and Length
~~~~~~~~~~~~~~~~~~~~~~~~

The **Stress** card picks which syllable of each word gets the stress:
**Initial** (first syllable), **Final** (last syllable), **Penultimate** (second to last), **Antepenultimate** (third to last), or **Free** (any one syllable).
Each generated Form gets one stressed syllable, marked with ˈ, and a Form too short for the rule is stressed on the syllable nearest to it.
If the Language doesn't use Stress, the card says so, and generated Forms get no stress marks. Turn on **Uses Stress** on the Phonology page to use it.

Tone and Length come from the Phonology page too:

- With tones listed, each syllable of a generated Form gets one of them.
  Tone letters, like *˥*, and tone diacritics, like the acute accent, are written as they are. A diacritic goes on the syllable's last vowel.
  Tone numbers, like *55*, are written raised after the syllable, like *⁵⁵*, and any other name is a raised tag, like *⁽ʰⁱᵍʰ⁾*.
- With **Uses Length** on, the positions you ticked under **Length** can hold long Phonemes, like *aː*.

Length is part of a Form, so its ː is kept when you add a generated Form to the Lexicon.
Stress and Tone aren't stored in the Form. They show on generated Forms and in the Form check.

Checking a Form
~~~~~~~~~~~~~~~

Type a Form in IPA in **Check a Form**, like *stata*, to see how the Phonotactics read it.
It splits the Form into syllables, like */ˈsta.ta/*, with the stress mark where the Stress rule puts it,
and then says *Fits the Phonotactics.*, or lists what the Form breaks, like a syllable that doesn't fit any Syllable Structure, or a banned sequence.
Wordweaver splits syllables by giving each Onset as many consonants as it can take.
The check runs again whenever you change a structure, a constraint, or the Stress rule.
Free stress and Tone can't be known from a Form, so they're left off here.

.. _entries-that-break-the-phonotactics:

Entries that break the Phonotactics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When you change a rule, older Entries might stop fitting.
On the Lexicon page, tick **Breaks the Phonotactics** to list only the Entries whose Form breaks the current rules, with what each one breaks under it.
Hover over any Entry to see the same reasons. Entries with no Form yet are left out.
The list is worked out fresh each time, so it always matches the rules as they are now.

Paradigm cells are checked too: an inflected form that breaks the Phonotactics gets a warning icon in the Paradigm table (see :ref:`paradigms`).

The **Word Generator** is at the bottom of this page. See :ref:`the-word-generator`.
