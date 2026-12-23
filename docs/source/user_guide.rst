.. _User Guide:

User Guide
==========

New to Wordweaver? Start with :doc:`getting_started`, which walks you through making your first Language.

If something here is missing or wrong, please tell us on `GitHub Issues <https://github.com/PrestonHager/Wordweaver/issues>`_.

The sidebar
-----------

The sidebar on the left of the window has a section for each thing a page can belong to, so you can tell what a change reaches:

- **Project** has the pages every Language shares: the **Overview**, with every Language and the family graph, the **Scripts** and their Glyphs,
  which any Language can write with, and **Project Settings…**, like the Gloss Language.
- **Language** is headed by the Language picker, with a **+** button to add a Language.
  Its pages edit only the picked Language: **Phonology**, **Phonotactics**, **Lexicon**, **Grammar**, **Orthographies**, **Texts**, and the **Translator**.
- **Family** only shows for a Language with parents or daughters, since it's about the links between them.
  A daughter gets its **Sound Changes** page and **Intermediate Stages…**, with which Languages it descends from,
  and an *Out of date* badge when it needs Recalculating (hover over it to see which parents changed).
  A parent gets a **Changes into** button for each daughter, which switches to that daughter and opens its Sound Changes.

When you pick another Language, you stay on the same page. If it's the Sound Changes page and the new Language has no parents, you go to the Overview instead.
The **View** menu opens the pages too, with **Ctrl+1** to **Ctrl+9** in the sidebar's order, and **Ctrl+0** for the tenth.

Typing IPA
----------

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
~~~~~~~~~~~~~~~~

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

A Language's details
--------------------

Each Language card on the Overview has a **Details** button, with an ⓘ icon. It opens the Language's **Description**, a few lines about who speaks it and where,
which goes on the title page of its exports, and its **Descriptors**.

Descriptors are your own details about the Language, each with a name and a value, like *Era: Bronze Age* or *Region: The river valley*.
Type a name and a value and click **Add**. Pick one to change it with **Update**, move it with the arrows, or take it off with **Remove**.
Names can be anything, even *Description*, but two Descriptors can't have the same name.
They're kept in your order, and the Printable Dictionary and the Grammar Sketch list them on the title page, after the description.
A Descriptor without a value isn't shown there.
Nothing changes until you click **OK**, so **Cancel** leaves the Language as it was.

Scripts have Descriptors too, like *Era* for when they were used. They're on the Scripts page, under the picked Script.

.. _Phonology:

Phonology
---------

.. image:: _static/screenshots/phonology.png
   :alt: The Phonology page, with the Phoneme Inventory at the top and the IPA consonant chart below it.

The **Phonology** page holds the sounds of the Language you picked.
Each sound is a :term:`Phoneme`, written as an :term:`IPA` symbol, and together they make the Language's :term:`Phoneme Inventory`.
Every other page builds on it: the Lexicon checks Forms against it, the Phonotactics group it into syllables, and the Orthographies spell it.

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
go in the box under the chips. Type the symbol, or use the **Ω** button (see `Typing IPA`_), and click **Add** or press Enter.

The symbol has to be one IPA consonant or vowel, maybe with IPA diacritics after it.
The box warns you as you type if it isn't, like *x2 isn't an IPA consonant or vowel.*, or if the Phoneme is already in the inventory, and **Add** stays off until it's fixed.
A Phoneme with diacritics has its letter's features, so */pʰ/* is still a stop and goes in the same default Classes as */p/*.
Its chip's tooltip says *Off-chart Phoneme* when the charts don't have it.

You can also add a Phoneme from the Entry editor, when a Form uses a sound the inventory doesn't have (see `Adding and editing Entries`_).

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

Phoneme Frequency
~~~~~~~~~~~~~~~~~

The **Phoneme Frequency** card has a box for each Phoneme, for how common it is, as a weight.
Leave a box blank and that Phoneme counts as 1, so leaving them all blank makes every Phoneme equally common.
Type *3* for a Phoneme you want three times as often as a blank one, or *0.5* for half as often. A Frequency has to be a positive number.

The Word Generator uses these weights to pick sounds, so its Forms sound more like your Language (see `The Word Generator`_).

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
or make it a daughter, which starts with a copy of its parent's inventory (see `Language families`_).

.. _Phonotactics:

Phonotactics
------------

.. image:: _static/screenshots/phonotactics.png
   :alt: The Phonotactics page, with the Syllable Structures and their builder at the top.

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
4. Click **Add Structure**.

A Language can have several structures, like *CV* and *CVC*, and a Form fits if each of its syllables fits one of them.
The list shows each structure with its parts and Length, like *(C)V(C)    Onset: (C)  ·  Nucleus: V  ·  Coda: (C)*.
Pick one to load it into the builder, change it, and click **Save Changes**, or click **Remove** to take it out.

If a structure names a Class that's been removed or relabeled, or its Nucleus Class no longer holds vowels, the list marks it with ⚠ and why.
It's skipped until you fix it, on this page or on the Phonology page.

Phonotactic Constraints
~~~~~~~~~~~~~~~~~~~~~~~

A :term:`Phonotactic Constraint` bans or limits which Phonemes can go where, like *no /ŋ/ in an Onset*.
Under **Add Phoneme or Class**, there's a button for every Phoneme Class and every Phoneme.
Each one you click is an atom, and the atoms you've picked show under the buttons. **Clear Sequence** starts again.

Then pick where the constraint applies:

- The Syllable Part: **Anywhere**, **Onset**, **Nucleus**, or **Coda**.
- Which syllables: **Any syllable**, **First syllable**, **Middle syllable**, **Last syllable**, **Only syllable** (in a one-syllable word), or **Non-first syllables**.
- What it does: **Ban sequence**, **Only allow sequence**, or **Match a feature**.
- **Across syllable boundaries**, which lets a sequence run from one syllable into the next, like a Coda */n/* and the next Onset */k/*.

Then click **Add Constraint**. It goes in the list written out, like *ban ŋ in onset of any syllable*. To take one out, pick it and click **Remove**.

Position bans
^^^^^^^^^^^^^

Pick one atom to ban a Phoneme or Class from a place.
For example, pick *ŋ*, **Onset**, **Any syllable**, and **Ban sequence** for *no /ŋ/ at the start of a syllable*,
or pick *S* (Stop), **Coda**, **Last syllable** for *no stops at the end of a word*.

Sequence bans and requirements
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Pick several atoms in order to ban a sequence, like *S S* to ban two stops in a row, or *s r* to ban */sr/*.
With **Anywhere** and **Across syllable boundaries** ticked, the sequence is banned even when it's split between two syllables.

**Only allow sequence** works the other way round: in the syllables and part you picked, the sounds there have to be exactly that sequence.
For example, *N* in the **Coda** of the **Last syllable** means a word can only end in a nasal.

The nasal place rule
^^^^^^^^^^^^^^^^^^^^

**Match a feature** makes one spot share an IPA feature with a later one, like a Coda nasal taking the place of the consonant after it, as in *imbo* and *anto*, but not *inbo*.
When you pick it, a **Matches** row shows up:

1. Pick one atom for the first spot, like *N*, and the part it's in, like **Coda**.
2. Pick the feature. **Place** is the one there is for now.
3. Pick the second spot: **Any Phoneme**, a Class, or a single Phoneme, and its part, which starts on **Onset**.
4. Leave **In the next syllable** ticked to compare with the next syllable, or untick it to compare inside the same syllable.

This one reads like *Coda Nasal matches place of next Onset*.
Places count only when they're the same IPA place, so a dental and an alveolar don't match.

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

Entries that break the Phonotactics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When you change a rule, older Entries might stop fitting.
On the Lexicon page, tick **Breaks the Phonotactics** to list only the Entries whose Form breaks the current rules, with what each one breaks under it.
Hover over any Entry to see the same reasons. Entries with no Form yet are left out.
The list is worked out fresh each time, so it always matches the rules as they are now.

Paradigm cells are checked too: an inflected form that breaks the Phonotactics gets a warning icon in the Paradigm table (see `Paradigms`_).

The **Word Generator** is at the bottom of this page. See `The Word Generator`_.

.. _Lexicon:

Lexicon
-------

.. image:: _static/screenshots/lexicon.png
   :alt: The Lexicon page, with the search box, filters, and a list of Entries.

The :term:`Lexicon` is a Language's dictionary.
Each word in it is an :term:`Entry`, with one :term:`Form`, how it's said, in IPA, and one or more :term:`Definitions <Definition>`, what it means.

Along the top of the **Lexicon** page are **Manage Tags**, **Borrow**, **Calque**, **Seed…**, and **Add Entry**.
Under them is the list of Entries, with a search box and filters, and **Edit**, **Remove**, and **Derive…** for the picked Entry.
Under the list is the picked Entry's **Paradigm**.
An empty Lexicon shows *No Entries yet* instead.

Each Entry in the list shows its Form, its spelling in each Orthography, its Part of Speech, its Glosses, and its Tags, like
*/ʃat/ ⟨shat⟩ (noun)  cat  [animals]*.
A Root says *(Root)*, an Affix says what kind it is, like *(Suffix: -i)*, and a word built from Morphemes shows them, like *= ʃat + -i*.
Hover over an Entry to see its spellings, its Concept References, and anything it breaks in the Phonotactics.

Adding and editing Entries
~~~~~~~~~~~~~~~~~~~~~~~~~~

Click **Add Entry** to open the Entry editor. Double-click an Entry, or pick it and click **Edit**, to change it.
Nothing changes until you click **OK**, so **Cancel** leaves the Lexicon as it was.

- **Form**: the word in IPA, like *kata*. It's checked against the Phoneme Inventory as you type.
  A sound the inventory doesn't have gets a warning, like */q/ isn't in the Phoneme Inventory.*, with an **Add to Inventory** button that adds it on the spot.
  Phonemes you add this way stay even if you cancel the editor. Text that isn't IPA gets a warning too.
  The warnings never stop you saving, and you can leave the Form empty for now (see `Filling unfinished Entries`_).
- **Part of Speech** and **Inflection Class**: pick them from the ones on the Grammar page. **(none)** leaves the Entry without one.
- **Tags**: tick the Tags for this Entry, or click **New Tag** to make one (see `Tags`_).
- **Morpheme**: whether the Entry is a **Word**, a **Root**, or an **Affix**, and for an Affix, how it attaches (see `Affixes`_).
  A Word can be built from Morphemes: click **Add Morpheme…** to pick a Root or Affix, and use **Remove**, **Move Up**, and **Move Down** to put them in order.
  The breakdown shows under them, like *un- + sun + -s* over *not-sun-PL*.
- **Etymons**: where the Entry came from. An Entry with none is a Coinage, a word you made up yourself (see `Coinages`_).

Glosses and Definitions
^^^^^^^^^^^^^^^^^^^^^^^

A :term:`Gloss` is a short word or phrase in your own language that says what a Definition means, like *cat*.
The Entry editor has a list of the Entry's Definitions, and the fields for the picked one:

- **Glosses**: one per line. Every Definition needs at least one.
- **Technical terms**: optional, one per line, like *ablative*.
- **Description**: optional, the meaning in your own words.
- **Concept Reference**: an optional link to an exact sense in an open dictionary (see `Concept References and the sense picker`_).

Polysemy
^^^^^^^^

An Entry can have several related meanings, like one word for both *river* and *road*. That's called Polysemy.
Click **Add Definition** to give the Entry another meaning, and **Move Up** and **Move Down** to put the main one first.
**Remove Definition** takes the picked one out, but an Entry always keeps at least one.
In the Lexicon, an Entry with several Definitions numbers them, like *1. river  2. road*.

Words that only sound the same but mean unrelated things should be separate Entries. Those are Homophones (see `Homophone warnings`_).

Concept References and the sense picker
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A :term:`Concept Reference` links a Definition to one exact sense in an open dictionary, so *bank* can mean the river bank and not the money one.
It's optional, but it helps the Translator pick the right word, and it's how seeded Entries know which concept they're for.

Pick a Definition in the Entry editor, then:

- **Link Sense…** searches the wordnet for your :term:`Gloss Language`, like the Open English WordNet for English.
- **Link Concept…** searches Concepticon, which has the concepts in lists like the Swadesh 100, and works in any Gloss Language.
- **Unlink** takes the link off.

Both open the sense picker, which searches for the Definition's first Gloss straight away.
Type another word and click **Search** to look again, then pick the sense you mean and click **Link Sense**, or double-click it.
The first time you search a dictionary, Wordweaver asks before downloading it. A wordnet is about 100 MB, and the download only happens once.
If there's no wordnet for your Gloss Language, the editor says so, and you can still link a Concepticon concept or leave the Definition unlinked.
See `Concept Lists and Concept References`_ for more.

Homophone warnings
^^^^^^^^^^^^^^^^^^

When you click **OK** on an Entry whose Form another Entry already has, a **Homophone** window lists those Entries.

- **Open Entry** opens the picked one, so you can add your meaning to it as another Definition instead. Then you're back in your editor to decide again.
- **Save Anyway** saves a separate Entry with the same Form.
- **Cancel** takes you back to the editor.

It only asks when the Form is new, so editing the Glosses of a known Homophone doesn't ask every time.

Removing Entries
^^^^^^^^^^^^^^^^

Pick an Entry and click **Remove**. Wordweaver asks first, and says what else goes with it:
the words built from it lose it from their Morphemes, the Inflection and Derivation rules that attach it are removed,
Entries derived from it stay but no longer link back to it, and words in Texts that use it are marked as not in the Lexicon.

Tags
~~~~

A :term:`Tag` is a label of your own for Entries, like *animals* or *sacred words*, for anything the Grammar doesn't cover.
Tags belong to the Project, so every Language can use the same ones.

- In the Entry editor, tick the Tags for the Entry under **Tags**. **New Tag** makes one and ticks it.
- **Manage Tags** at the top of the page lists every Tag with how many Entries have it, in every Language.
  Click **Add** to make one, **Rename** (or double-click it) to rename it, and **Remove** to delete it. Removing a Tag takes it off its Entries in every Language, so Wordweaver asks first.

Searching and sorting
~~~~~~~~~~~~~~~~~~~~~

Type in **Search** to find Entries, and pick what it searches in the box next to it:

- **Gloss**, the default, finds Entries with a matching Gloss in any Definition, whatever its case.
- **Form** finds Entries by their Form in IPA, ignoring spaces.
- **Description** searches the Definitions' descriptions.

**Tag** shows only the Entries with one Tag, or **All Entries**.
**Sort** puts them in order: **Best match** puts exact matches first, then ones that start with what you typed, then ones that only contain it.
**Form** sorts by Form, with Entries with no Form last, and **Gloss** sorts by the first Gloss.

The filters under the search box narrow the list down more:

- **Unfinished only** shows only the Entries with no Form yet.
- **Breaks the Phonotactics** shows only the Entries whose Form breaks the Phonotactics, with what they break (see `Entries that break the Phonotactics`_).
- **Part of Speech** shows only one Part of Speech, like all the verbs. Once you pick one, a second box shows only one of its Inflection Classes.
- A daughter Language also gets **Exceptions only** (see `Exceptions`_), and one with two parents gets **Competing Forms** (see `Competing Forms`_).

Seeding from a Concept List
~~~~~~~~~~~~~~~~~~~~~~~~~~~

A :term:`Concept List` is a published list of basic meanings, like the :term:`Swadesh List`, that most languages have words for.
Click **Seed…**, or pick **File › Seed from Concept List…**, and pick a list. Each one says how many concepts it has.
Wordweaver adds an unfinished Entry for each concept, with a Gloss and a Concept Reference to the concept, and shows just the new Entries with **Unfinished only** ticked.
Concepts the Language already has an Entry for are skipped, so you can seed twice, or seed two lists that share concepts, without getting duplicates.
A window then says how many it added and skipped, and credits Concepticon, where the lists come from.

Then fill in the Forms, by hand in the Entry editor or with the Word Generator (see `Filling unfinished Entries`_).

The Word Generator
~~~~~~~~~~~~~~~~~~

The :term:`Word Generator` invents new Forms that fit the Language's Syllable Structures and Phonotactic Constraints.
It's at the bottom of the **Phonotactics** page.

1. Pick how many **Forms** to make, and the **Min syllables** and **Max syllables** for each.
2. Type a number in **Seed** to get the same Forms each time you generate with it, or leave it blank for new ones each time.
3. Click **Generate**.

It picks sounds by their Phoneme Frequency, so common Phonemes come up more (see `Phoneme Frequency`_), and skips Forms that are already in the Lexicon.
Each Form shows its syllable breaks, Stress, Tone, and Length, like *ˈka.ta*.
If it can't make a Form, like when there are no Syllable Structures yet, it says why.

Pick some Forms in the list (hold **Ctrl** or **Shift** to pick several), then:

- **Add Selected** adds each one to the Lexicon as a new Entry, with an empty Definition for you to fill in.
- **Add All** adds every Form in the list.
- **Fill Unfinished** gives the Forms to unfinished Entries (see below).

Forms you add leave the list, so you can go on picking from the rest.
Only the sounds and Length go in the Lexicon. Stress and Tone stay on the generated list.

Filling unfinished Entries
^^^^^^^^^^^^^^^^^^^^^^^^^^

An Entry with no Form yet is unfinished, like the ones seeded from a Concept List. The Lexicon shows *(no Form yet)* for it.
On the Word Generator, **Fill Unfinished** gives the Forms you picked, or every Form in the list if you didn't pick any, to the unfinished Entries, in Lexicon order, one each.
So seed the Swadesh 100, generate 100 Forms, and click **Fill Unfinished** to give each of them a word.
Forms left over stay in the list. To pick a Form for one Entry yourself, type it in the Entry editor instead.

Coinages
~~~~~~~~

A word you make up from scratch, with no Etymon, is a Coinage. Every Entry you add yourself and every Form from the Word Generator is one.
The Entry editor's **Etymons** says *None, so it's a Coinage.*
Other Entries come from somewhere: inherited from a parent Language when you :term:`Recalculate`, or borrowed with **Borrow** or **Calque** (see `Loanwords`_ and `Calques`_).
**Add Etymon…** in the Entry editor says a Coinage also came from a word in another Language, like each half of a compound.

You can coin words from the **Texts** page too: type a word that isn't in the Lexicon in a Sentence, and click **Coin Entry** (see `Words that aren't in the Lexicon`_).

.. _Grammar:

Grammar
-------

.. image:: _static/screenshots/grammar.png
   :alt: The Grammar page, with the Parts of Speech and Grammatical Categories cards.

A Language's :term:`Grammar` is its rules for building and changing words.
The **Grammar** page has, from the top, **Parts of Speech**, **Grammatical Categories**, **Inflection Classes**, **Inflection Rules**, **Derivation Rules**,
and **Word Order and Morphological Type**. A daughter Language also has an **Inherited Grammar** card at the top (see `Inherited Grammar`_).

The cards build on each other, so it's easiest to fill them in from the top down:
the Parts of Speech, then what they mark, then the rules that mark it.
The Lexicon then works out each Entry's inflected forms from those rules.

Parts of Speech
~~~~~~~~~~~~~~~

Add the Parts of Speech your Language has, like *noun* or *verb*. You don't have to use the English ones.
Type a name and click **Add**. Pick one to **Rename** or **Remove** it.
The list shows how many Entries have each one, and removing one that Entries use asks first, then clears it from them.
Pick an Entry's Part of Speech in the Entry editor.

Grammatical Categories and Values
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A :term:`Grammatical Category` is something your Language marks on its words, like tense, number, or case.
Each one has Values, like *past* and *present*, or *singular* and *plural*.

1. Type a name, like *tense*, and click **Add**.
2. With the Category picked, tick the Parts of Speech it **Applies to**, like *verb*.
3. Under **Values**, type a Value, like *past*, and click **Add**.
   The **Abbr.** box is the gloss abbreviation, like *PST*. Leave it blank to use the standard Leipzig one, which it suggests as you type.

Pick a Category to **Rename** it, or move it up or down with the arrows. Paradigms list Categories in this order.
Pick a Value to change its name or abbreviation and click **Save**, move it with its arrows, or remove it with its trash button.
Removing a Category takes its Values with it, and removing a Value takes the Inflection rules and Irregular Forms that use it, so Wordweaver asks first.

Affixes
~~~~~~~

An :term:`Affix` is a :term:`Morpheme`, a small piece with a meaning, that attaches to a Root, like English *-s* for plural.
Affixes are Entries in the Lexicon, so make one there first: in the Entry editor, set **Morpheme** to **Affix**, and pick how it attaches.

- A :term:`Prefix` goes before the Form, like *un-*.
- A :term:`Suffix` goes after it, like *-s*. New Affixes start as suffixes.
- An :term:`Infix` goes into the Root. Pick where after **Goes**, like *after the first* Consonant for Tagalog *-um-*. A Root with no sound in that Class has nowhere to put it, so it's skipped.
- A circumfix wraps around the Form, like German *ge-…-t* in *gespielt*. Pick where its Form splits after **Splits as**, like *ge-…-t*.
  Each part needs at least one sound, and a rule can't attach a circumfix until it's split.

The Lexicon writes Affixes with hyphens where they attach, like *un-*, *-s*, *<um>*, or *ge-…-t*.

Inflection Classes
~~~~~~~~~~~~~~~~~~

An :term:`Inflection Class` is a group of words that inflect the same way, like English strong verbs (*sing, sang, sung*) and weak verbs (*walk, walked*).
Each Part of Speech starts with one Class, **Default**, which every Entry with that Part of Speech uses unless you pick another.

Pick a **Part of Speech**, type a name, like *strong*, and click **Add**. Pick a Class to **Rename** or **Remove** it.
The Default Class can't be removed. Removing another one removes its rules and moves its Entries back to Default, so Wordweaver asks first.
Pick an Entry's Inflection Class in the Entry editor, under its Part of Speech.
Picking a Class here also shows its rules in the **Inflection Rules** card.

Inflection rules and conditions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:term:`Inflection` makes the different forms of a word, like *dog* and *dogs*. An Inflection rule says how to make one.
Pick the **Part of Speech** and **Class** at the top of the **Inflection Rules** card, then:

1. Under **Marks**, tick the Values the rule marks, like *number: plural*. Tick two, like *past* and *plural*, for one Affix that marks both at once.
2. Under **Does**, pick **Attach an Affix** and pick the Affix under **Attaches**,
   or pick **Change a sound in the Root** and pick the sound and what it turns into under **Changes**, like *i → a* for *sing* and *sang*. Pick **∅ nothing** to drop the sound.
3. Under **When**, pick what has to come right before and after the **_**, if anything. The **_** is where the Affix goes, or the sound that changes.
   For example, *Vowel _* uses the rule only after a vowel. Leave both on **anything** to always use it.
4. Click **Add**.

Pick a rule to change it and click **Save**, or remove it with the trash button.
Rules run from the top down, so suffixes stack in the order of the list. Move a rule with the arrows to run it earlier or later.
Rules that mark the same Values are alternatives, and the first one whose condition fits is used. That's how an Affix gets different shapes,
like *-n* after a vowel and *-en* everywhere else: put the *Vowel _* rule first, and the one with no condition after it.

A rule whose Category no longer applies to the Part of Speech, or whose Affix or sounds are gone, is marked *(not used)*.

Paradigms
~~~~~~~~~

A :term:`Paradigm` is the table of a word's inflected forms, with a cell for each mix of Values.
Pick an Entry on the Lexicon page to see its Paradigm under the list. The last Category's Values go across the top, and the mixes of the others go down the side.
Paradigms aren't saved. They're worked out from the rules each time, so changing a rule changes every word's Paradigm at once.

Each cell shows its Form, and its spelling in the primary Orthography.
A cell that breaks the Phonotactics gets a warning icon, with the reasons when you hover over it.

Irregular Forms
^^^^^^^^^^^^^^^

Double-click a cell, or right-click it and pick **Set Irregular Form…**, to give it a Form of its own, like English *went* instead of *goed*.
The window says what the rules make, and you type the Form you want, like *wɛnt*.
Tick **Suppletion from another Root** to take the Form from a different Root, like *went* from *wend*.
Click **Clear**, or **Clear Irregular Form** on the right-click menu, to go back to what the rules make.
Irregular cells are highlighted, and they're kept on the Entry when the rules change.

Derivation
~~~~~~~~~~

Derivation makes a new Entry from an existing one, like *kindness* from *kind*.
In the **Derivation Rules** card, pick the Part of Speech it takes under **From** and the one it makes under **To**,
then pick what it does and when, the same way as an Inflection rule, and click **Add**.
For example, *adjective → noun* attaching *-ness*, or *verb → noun* changing *i → o* for *sing* and *song*.

Then, on the Lexicon page, pick an Entry and click **Derive…**.
Pick a rule, check the new Entry it would make, type its Glosses if you like, and click **Derive**.
The new Entry says which Entry it was derived from, and **Show Source** jumps to it. The source lists what was derived from it.
After that it's a normal Entry, so changing the rule later doesn't change it.

Word Order and the Morphological Type
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The last card describes the Language as a whole:

- :term:`Word Order` is the basic order of subject, object, and verb in a sentence: **SOV**, **SVO**, **VSO**, **VOS**, **OVS**, **OSV**, or **Free**.
- The :term:`Morphological Type` is how the Language builds words:
  **Isolating** (one morpheme per word), **Agglutinative** (affixes stack, one meaning each), **Fusional** (one affix, many meanings), or **Polysynthetic** (whole sentences in one word).

These describe the Language, for you and for the Grammar Sketch. They don't change how words are built.
The Morphological Type is your label, so Wordweaver never changes it, but it shows a hint when the rules look like another type,
with a button to use that one (see `When the Morphological Type no longer fits`_).

Where the Grammar shows up
~~~~~~~~~~~~~~~~~~~~~~~~~~

- **Lexicon**: each Entry's Paradigm, and the Part of Speech and Inflection Class filters.
- **Texts**: a word you type in a Sentence can be any form from an Entry's Paradigm, like the plural of */ʃat/*, and the **Words** table shows its Values, like *PL* (see `Writing Sentences`_).
- **Interlinear Glosses**: each word is split into its Morphemes, with the Root's Gloss and the Values' abbreviations, like *ʃat-i* over *cat-PL* (see `Interlinear Gloss`_).
- **Grammar Sketch**: the Parts of Speech, Categories and Values, Word Order and Morphological Type, and a sample Paradigm for each Inflection Class (see `Grammar Sketch`_).
- **Daughter Languages** inherit the Grammar when you Recalculate (see `Inherited Grammar`_).

Language families
-----------------

Languages in a Project can be linked by :term:`Descent`, so a :term:`daughter Language <Daughter Language>` evolves from a parent.
A Language can have any number of parents and daughters, like a creole with two parents.

- On the Overview, each Language card has a **Daughter** button, which adds a new Language that descends from it.
  The new Language starts with a copy of its parent's Phoneme Inventory, and an empty Lexicon.
  It inherits its parent's Grammar straight away (see `Inherited Grammar`_), except the Inflection rules that attach Affixes,
  since the daughter only gets those Affixes when you Recalculate.
- The **Parent** button links a Language to another parent.
  Only Languages that wouldn't make a loop, like a Language descending from its own daughter, are offered.
- A daughter's card says which Languages it descends from, and has a **Recalculate** button and a **Changes** button, which opens its Sound Changes page.
  Its unlink button detaches it from a parent (see `Detaching a daughter`_).

Once one Language descends from another, the Overview also shows a **Family** graph under the cards.
It has a box for every Language in the Project, with its name and Language Kind, and an arrow from each parent to each daughter.
Parents are drawn above their daughters, and a Language with several parents, like a creole, appears once, below all of them.
The Language you're editing is filled in, and hovering over a box says which Languages it descends from.
Clicking a box scrolls up to that Language's card and flashes it, and outlines the box and its links until you click another box or empty space.
Double-clicking a box opens that Language's Lexicon.
The boxes narrow to fit the window, and only when it's too narrow even then does the graph scroll sideways, inside its own card.

Recalculating a daughter fills its Lexicon with inherited Entries, one for each Entry in its parents, with the same Definitions.
Their Forms are the parent's Forms after the Sound Changes on the link run on them (see below).
It only happens when you press Recalculate, so editing a parent never changes a daughter behind your back.
Recalculating again updates the inherited Entries from their parents, adds new ones, and removes the ones whose parent Entry is gone.
Words you add to the daughter yourself are left alone.
Hand edits to an inherited Entry are kept as an Exception (see below).

An inherited Entry is a Root, an Affix, or a word, like the parent Entry.
It gets the daughter's Part of Speech and Inflection Class that came from the parent Entry's ones, or none if the daughter left that one out.
From a second parent, it gets the ones with the same names in the daughter's Grammar instead.

Each inherited Entry lists its Etymon, the parent Entry it came from, under the Lexicon list and in the Entry editor, like *Inherited from Proto-Test: /kata/ 'dog'*.

Out-of-date daughters
~~~~~~~~~~~~~~~~~~~~~

A daughter is **out of date** when something it inherits from has changed since you last Recalculated it.
Its card on the Overview shows an *Out of date* badge, and its **Recalculate** button stands out.
Hover over the badge to see which parents changed.

These make a daughter out of date:

- adding, removing, or editing an Entry in a parent: its Form, its Definitions, its Part of Speech, Inflection Class, or Morpheme role;
- changing a parent's Grammar, since the daughter inherits it, or the daughter's in a way that changes what its rules make of its inherited Entries;
- editing the daughter's inherited Grammar, which keeps a Grammar Exception;
- adding, editing, moving, removing, or turning off a Sound Change on a link into it, or changing its Scope;
- changing the parent's Syllable Structures, Stress, or tones, when one of those Sound Changes uses syllables or Suprasegmentals;
- changing which Phonemes are in a Phoneme Class that one of those Sound Changes uses;
- adding or removing an Exception, so the daughter shows out of date after you edit an inherited Entry, until you Recalculate it;
- moving an Exception to another Stage, or moving a Stage that has Exceptions attached at it;
- changing a parent Text that's carried into the daughter, ticking or unticking **Carry into daughter Languages**,
  or removing or editing the daughter's copy of a carried Text (see `Carrying a Text into daughters`_).

Things Recalculation doesn't use, like a Sound Change's name, a Stage's name, a Stage without Exceptions, or a parent Entry's Tags when no Change's Scope filters by Tags, don't count.
A new daughter is out of date until it's first Recalculated, and so is one in a Project saved by an older version of Wordweaver.
Recalculating a daughter can make its own daughters out of date in turn.

After you Recalculate, a report lists the Entries that were added, changed, and removed, with each one's Form before and after,
and the parts of the inherited Grammar that were added, changed, and removed, like *Value dual (DU)* or *Word Order, now SVO*.
Entries that mean something new, like after a Semantic Change, are listed under **Meaning changed**, with their Glosses before and after.
If nothing changed, the status bar just says the daughter was already up to date.

Exceptions
~~~~~~~~~~

When you edit an inherited Entry's Form or Definitions in the Entry editor, the edit is kept as an Exception, so Recalculating doesn't undo it.
Recalculating runs the link's Sound Changes as usual and then puts the Exception back on top, at the end of the link.
An Exception only keeps what you edited: if you only changed the Form, the Definitions still follow the parent Entry, and the other way round.
Edit something back to what the Changes make, and the Exception stops keeping it.

- On the Lexicon page, Entries with an Exception are marked **✎ Exception**, and **Exceptions only** lists just those.
- Under the list, a picked Entry says what its Exception keeps and what the Changes would make instead, like *Exception: keeps the Form /gada/ (the Changes make /kada/)*.
- **Remove Exception** takes it off. The Entry goes back to what the Changes make the next time you Recalculate.

An Exception goes with its Entry, so it's dropped if you remove the Entry or the parent Entry it came from.
Only edits made in the Entry editor are kept this way. Other changes to a daughter's Forms, like filling in unfinished Entries, are still overwritten.

Exceptions at a Stage
^^^^^^^^^^^^^^^^^^^^^

If the link has Intermediate Stages (see below), the Entry editor has a **Keep it at** list, so you can attach the Exception at a Stage instead of the end of the link.
Then the Form you type is the Form *at that Stage*: Recalculating runs the Changes above the Stage, puts your Form on in place of what they made, and then runs the Changes below the Stage on it.
So if *kata* became *kete* by Middle Test and *t > d / V_V* comes after it, keeping *kita* at Middle Test gives the daughter *kida*.
An Exception at the end isn't changed by any Sound Change.

- The Lexicon page marks it **✎ Exception at Middle Test**, and says what the Changes make at the Stage, like *keeps the Form /kita/ at Middle Test (the Changes make /kete/ there)*.
- Pick **The end of the link** in the editor to move it back to the end.
- An Exception moves with its Stage, so moving the Stage moves where the Form goes on.
- The Stage's Lexicon shows the kept Form, marked **✎**, at that Stage and at the Stages after it.
- A Trace shows a **✎ Exception** row where the Exception goes on, at its Stage or at the end, so the Form it ends on is what Recalculating gives.
  A Preview runs the Changes below a Stage on the Forms kept there too. Exceptions at the end don't show in a Preview, since no Change touches them.

Competing Forms
^^^^^^^^^^^^^^^

When a daughter has two parents that both inherited the same word, like a creole of two Languages that come from one Proto-Language, it gets one Entry for that word, with an Etymon from each parent.
Words are only joined this way when they come from the same earlier Entry. Two parents' words that just mean the same thing stay separate Entries.
If the parents' Sound Changes give the word different Forms, Wordweaver doesn't guess which one the daughter keeps.

- Until you pick, the Entry has the first parent's Form, and it's marked **⚠ Competing Forms** on the Lexicon page. **Competing Forms** lists just those.
- Under the list, a picked Entry says what each parent gives it, like *Competing Forms: /kada/ from West; /gata/ from East*.
- **Pick Form…** lets you choose one. The pick is kept as an Exception at the end of the link, so Recalculating keeps it, and the Entry is no longer marked.
  If the Entry's Exception was at a Stage, it moves to the end, and the pick replaces the Form it kept.
- Editing the Form yourself in the Entry editor counts as a pick too.
- **Remove Exception** unpicks it, and the Entry goes back to the first parent's Form the next time you Recalculate.
- After you Recalculate, the status bar says how many Entries still have Competing Forms to pick from.

The Definitions, Part of Speech, and Inflection Class still come from the first parent. If you pick a parent's Form, the Entry's Irregular Forms come from that parent's Paradigm.
Like any Exception, a pick keeps its Form when the parents change, so look again after a big change upstream.

Inherited Grammar
~~~~~~~~~~~~~~~~~

A daughter's Grammar is inherited from its parent too, the same way its Entries are.
Recalculating carries the parent's Parts of Speech, Grammatical Categories and Values, Inflection Classes, Inflection rules, Word Order, and Morphological Type down into the daughter,
so an edit to the parent's Grammar, like a new Value or a renamed Category, shows up in the daughter the next time you Recalculate it.
The inherited Inflection rules attach the daughter's own inherited Affixes, so its Paradigms work right away: if the parent's plural is *-i*, the daughter's is whatever its Sound Changes made of *-i*.

- On the Grammar page, a daughter has an **Inherited Grammar** card at the top saying where its Grammar comes from, and the inherited parts are marked *inherited* in the lists.
- You can still add your own Parts of Speech, Categories, Values, Classes, and rules. Recalculating leaves those alone, and keeps each one right after the inherited one it came after.
  The inherited ones follow the parent's order.
- Derivation rules aren't inherited. Each Language has its own.

With two parents, the Grammar comes from the first one, since a Language has one Grammar. Words from the other parent get the Parts of Speech and Inflection Classes with the same names.

Grammar Exceptions
^^^^^^^^^^^^^^^^^^

When you edit an inherited part of a daughter's Grammar on the Grammar page, like renaming a Value, changing its abbreviation, linking a Category to another Part of Speech,
changing what a rule attaches, or picking a different Word Order, the edit is kept as a **Grammar Exception**, so Recalculating doesn't undo it.
Like an Exception on an Entry, it only keeps what you edited: rename a Value, and its abbreviation still follows the parent.
Edit something back to what the parent has, and the Grammar Exception stops keeping it.

Removing an inherited part keeps it removed, so Recalculating doesn't bring it back. Removing a Category doesn't need a Grammar Exception for each of its Values too.

- The **Inherited Grammar** card says how many Grammar Exceptions the daughter has.
- **Undo Kept Edits** drops them all. The next time you Recalculate, the inherited Grammar goes back to what the parent's makes.

A Grammar Exception goes with its part when the parent no longer has it.

Daughters from older versions
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Before Wordweaver inherited the Grammar, a new daughter got a one-time copy of its parent's Parts of Speech, Classes, Categories and Values, and you made its Inflection rules yourself.
When you open such a Project, its daughters show as out of date. The first time you Recalculate one:

- The parts it has with the same names as its parent's become inherited, and keep their IDs. Anything you'd changed about them is kept as a Grammar Exception, so nothing changes.
- Your own Inflection rules stay. A parent rule for cells you already have your own rule for is left out (kept as a removed Grammar Exception), so the daughter's Paradigms don't change.
  The parent's other rules, and anything the parent has that the daughter doesn't, come down.

The same happens when you link an existing Language to a new parent with **Parent**, and it's the Language's first parent.

When the Morphological Type no longer fits
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The **Morphological Type** on the Grammar page is a label you pick, and Wordweaver never changes it for you.
But a Language's Grammar can drift away from it, most often in a daughter after a Grammatical Change like a Fusion.
So when the Grammar looks like another type, a note under the label says so and why, like
"This Grammar looks fusional, but it's labelled agglutinative. All 3 of its Inflection rules mark more than one Value at once, or change the Root, like -tapi for past and plural."
Press **Use Fusional** (or whichever type it names) to pick that type, or leave the label as it is. In a daughter, picking it is kept as a Grammar Exception like any other edit.
After a Recalculation, the report says so too.

It's a rough guess from two things:

- **Morphemes per word.** Each form in the Paradigm of every Entry that inflects, and each word built from Morphemes, counts its Morphemes:
  the Root (or the word's Morphemes) and each Affix its rules attach. Affixes, and words with no Paradigm and no Morphemes, aren't counted.
  Only the first 300 such Entries are read, to keep the page quick.
- **Fused rules.** An Inflection rule that marks Values from more than one Category with one Affix, like a past plural *-tapi*, or that changes the Root, like *sing* → *sang*.

Then:

- 3.5 Morphemes per word or more looks **polysynthetic**.
- Otherwise, if at least half the Inflection rules are fused, it looks **fusional**.
- Otherwise, under 1.25 Morphemes per word looks **isolating**. That includes a Grammar with Categories but no Inflection rules.
- Anything else looks **agglutinative**.

Irregular Forms aren't counted, since they're single words. A Language with no Categories, Inflection rules, or words built from Morphemes yet gets no note.

Detaching a daughter
~~~~~~~~~~~~~~~~~~~~

When you want to take a daughter's words over by hand for good, detach it from its parent with the unlink button on its card.
Wordweaver asks first, and says what will happen. With more than one parent, pick which one to detach from.

- The link goes, with its Sound Changes and Intermediate Stages.
- The Entries inherited through it become ordinary Entries, with the Forms and Definitions they have now. Recalculating the daughter won't change them, so later edits to the parent don't flow down.
- Each one's Exception is folded into it, so it keeps what the Exception kept, even if you hadn't Recalculated since.
  A Form kept at a Stage gets the Changes after the Stage, as Recalculating would give it.
- Irregular Forms that came from Recalculation become hand-made ones, so they stay too.
- If the daughter's Grammar came down that link, it stays as it is, and becomes the daughter's own. Its Grammar Exceptions go, since what they kept is in the Grammar already.
  If the daughter has another parent, its Grammar comes from that one from then on, fitting in around what the daughter has, like a daughter from an older version.
- Their Etymons stay, marked *(detached)*, like *Inherited from Proto-Test: /kata/ 'dog' (detached)*, so you can still see where they came from.
  Nothing would put a detached Etymon back, so you can remove it in the Entry editor.
- The daughter's copies of the parent's carried Texts become Texts of its own, with the Sentences they have now.

A daughter with other parents keeps those links, and their Entries stay inherited.
An Entry that came down both links stays inherited from the other one, and its Exception moves there.
A Form it kept at a Stage moves as the Form it gives at the end of the link that's gone. A Form it kept at the end goes, since that was a pick between the two parents' Competing Forms.
Detaching can't be undone, but you can add the parent again with **Parent** and Recalculate, which adds new inherited Entries next to the old ones.

Removing a parent Language detaches its daughters from it the same way, except that their Etymons now point at Entries that are gone.

Sound Changes
~~~~~~~~~~~~~

The **Sound Changes** page, in the sidebar's Family section, lists the :term:`Sound Changes <Sound Change>` on the link from each of the picked Language's parents.
The **Changes** button on a daughter's card opens it too. With two parents, pick the link at the top of the page.
Your edits are kept as soon as you make them, like on every page, but the daughter's words only change when you press **Recalculate** at the top of the page,
or on its card. Until then, the sidebar shows it as *Out of date*.
The arrows next to the list move the picked Change earlier or later, and the bin removes it.
Write each one in the usual notation, ``target > replacement / before_after``:

- ``p > b / V_V``: /p/ becomes /b/ between vowels.
- ``k > tʃ / _i``: /k/ becomes /tʃ/ before /i/.
- ``e > ∅ / _#``: /e/ is dropped at the end of a word.
- ``∅ > e / #_s``: /e/ is added before /s/ at the start of a word.
- ``mp > m``: /mp/ becomes /m/ everywhere.

The parts are:

- The sounds that change, before the ``>``. They can be several sounds, and Phoneme Classes count, like ``VC``.
- What they become, after the ``>``. Write ``∅`` (or ``0``) to drop them.
- The context, after the ``/``, which is optional. ``_`` is where the changing sounds go.
  Each side of the ``_`` can be one sound, one Phoneme Class, ``#`` for the edge of a word, or nothing.

Phoneme Classes are the parent's, written by their label, like ``V`` or ``C``, or by their name, like ``Vowel``.
Write a name with spaces in square brackets, like ``[Front vowel]``.
A sound an earlier Change made still counts as a vowel or a stop for the default Classes, even if the parent doesn't have it.
A Change whose Phoneme Class you remove from the parent stops counting and is dropped.

Changes can also look at syllables and Suprasegmentals, written in braces:

- ``k > x / {Coda}``: /k/ becomes /x/ at the end of a syllable, but not at the start of one.
- ``V > ə / {unstressed}``: vowels in unstressed syllables reduce to /ə/.
- ``p > f / V_V {Onset}``: braces after the context are for the sounds that change.
- ``V > {long} / _s{Coda}``: braces right after a side of the context are for that side, so this lengthens a vowel before an /s/ that ends its syllable.
  Follow it with ``s > ∅ / {Coda}`` for compensatory lengthening.
- ``V > {tone ˩} / _b``: braces after the ``>`` are what the sounds get. With no sounds before them, the sounds stay as they are,
  so this gives a vowel before /b/ a low tone. Follow it with ``b > p`` for tonogenesis.
- ``a > e {long}``: /a/ becomes a long /eː/.

In the braces you can write a syllable position, ``Onset``, ``Nucleus``, or ``Coda``,
and Suprasegmentals: ``stressed`` or ``unstressed``, ``long`` or ``short``, ``tone ˥`` (any tone, written like ``˥``, ``55``, or ``high``),
``not tone ˥``, and ``toneless``. Put several in one pair of braces with commas, like ``{Coda, unstressed}``.
After the ``>``, ``stressed`` moves the word's Stress onto the syllable, ``unstressed`` takes a written ``ˈ`` off it,
and ``tone ˥`` or ``toneless`` gives the syllable a tone or takes it away.

To find syllables, Forms are split with the parent's Syllable Structures, the same way the Phonotactics check splits them.
Stress is where a ``ˈ`` in the Form puts it, or else where the parent's stress rule puts it.
With free stress and no ``ˈ``, the Stress can't be known, so neither ``stressed`` nor ``unstressed`` matches.
A tone is a tone letter after the syllable, like *pak˥*, or a tone mark on its vowel, like *pák*.
Stress and tone marks aren't sounds, so other Changes step over them, and a vowel keeps its tone mark when it changes.
Length is part of the sound, so ``long`` and ``short`` work without syllables.

If a Change needs syllables and a Form can't be split into them, the Change skips that Form and Recalculate lists it,
so you can fix the Form or the Syllable Structures.

If the notation can't be read, the page says what's wrong as you type.

You don't have to know the notation. The **Build** button opens a builder that asks a few plain questions:

- **What changes?** Pick sounds or Phoneme Classes from the list and press **Add**. Leave it empty to add a new sound.
- **What does it become?** Pick the sounds it becomes. Leave it empty to drop it.
- **What comes before?** and **What comes after?** Pick *anything*, *# edge of a word*, a Phoneme Class, or a sound.
- **Only where it's…** and **What else does it get?**, and a second list next to each side, add syllable positions and Suprasegmentals,
  like *Coda*, *unstressed*, or *tone ˩*, which go in braces in the notation (see above). Type several with commas, like *Coda, unstressed*.

You can also type an IPA sound into a list, like ``ɛ``, even if the parent doesn't have it, and press **Add**.
Remove a piece with its **×**.
As you go, the builder shows the notation it's writing, like ``p > b / V_V``, and says what it does in words, like *"/p/ becomes /b/ after a Vowel and before a Vowel"*, so you can learn the notation from it.
Press **OK** to save it.
If a Change is picked, the builder opens with its parts and saving updates it. Otherwise it adds a new Change.
Each Change can also have a technical name, like *Lenition*, and a plain description, like *a sound softens between vowels*.

Changes run from top to bottom, each one on what the ones before it made, so their order matters.
One Change can feed another, by making the sounds it needs, or bleed it, by taking them away.
For example, with ``a > e`` and then ``k > s / _e``, /ka/ becomes /se/. In the other order, it becomes /ke/.
Each Change changes every place it matches at once, so it can't feed itself.

Editing the Changes doesn't change the daughter until you Recalculate it.

To try a different order, drag a Change up or down the list, or pick it and use the up and down arrows.
To see what a Change does, untick it to turn it off without removing it.
A Change that's off is greyed out and marked *(off)*. It keeps its place in the order, but Recalculation skips it until you tick it again.
The order and the on/off switches are saved with the Project.

The Sound Change catalog
^^^^^^^^^^^^^^^^^^^^^^^^

If you don't know where to start, press **From Catalog** on the Sound Changes page.
It lists common kinds of sound change, with the technical name next to a plain description, like *Lenition: a sound softens*,
so you can learn the terms as you go.
Pick one to see its template, an example, and anything the template can't do yet, then press **Add**.

The catalog covers assimilation, dissimilation, lenition, fortition, elision (with apocope, syncope, and aphaeresis), epenthesis,
metathesis, palatalization, merger, split, chain shift, monophthongization, diphthongization, compensatory lengthening, and tonogenesis.
It also has Grammatical Changes: Leveling, which makes irregular forms regular again (see *Leveling*, below),
Analogy and Inflection Class Merge, which move words between Inflection Classes (see *Moving words between Inflection Classes*),
the Category Changes, Fusion, which merges Affixes (see `Fusion: Affixes that merge`_), and Reanalysis (see `Reanalysis`_).

Adding one puts its template Changes on the end of the link, like ``p > b / V_V`` for lenition, with the catalog's name and description,
and picks the first one so you can adjust it to your Language right away.
A chain shift adds several Changes, in the order that keeps the sounds from merging.
Templates use the default Class labels, like ``V`` and ``C``.
If the parent has no Class with that label, nothing is added. The template goes in the form with what's wrong, so you can fix it and press **Add Change**.

Dissimilation is simpler than the real thing for now: it only looks at the sound right next to it.
Syncope, compensatory lengthening, and tonogenesis use syllables and Suprasegmentals (see above),
so they need the parent to have Syllable Structures, and syncope also needs it to use Stress.

The catalog also has the Category Changes (see `Gaining or losing a Category or Value`_): *Category innovation*, *Category loss*, *Value innovation*, and *Value loss*.
Their templates name a Category like *Number* or *Case*. If the parent has no Category by that name, nothing is added, and the template goes in the form so you can fix the names.
It also has *Grammaticalization* (see `Turning a word into an Affix`_), which names one of the parent's words, so picking it opens its builder.

Fusion: Affixes that merge
^^^^^^^^^^^^^^^^^^^^^^^^^^

Not every change is to sounds. A **Fusion** is a Grammatical Change: two Affixes that are used together merge into one,
which is how an agglutinative language, with one Affix per meaning, becomes fusional.
Say the parent's verbs take a past suffix *-ta* and then a plural suffix *-pi*, so *kata-ta-pi* is "cut" in the past plural.
After a Fusion, the daughter has one Affix, *-tapi*, that marks past and plural at once, glossed *PST.PL*, so the word is *kata-tapi*.

To add one, press **From Catalog**, pick **Fusion**, and press **Add**.
Pick the two Affixes, in the order they're written in a word. **Used together** lists the pairs the parent's Inflection rules already stack,
so the usual pick is one click. Only two prefixes or two suffixes can fuse.
Leave **Fused Form** blank to join the two Forms, as the Changes before the Fusion left them, or type the Form the Affix should have.
Leave **Gloss** blank to use the Values' abbreviations, like *PST.PL*.
The Fusion shows in the list like ``-ta + -pi > -tapi``. Pick it and press **Edit** (or double-click it) to change its Affixes.
**Scope** picks which Inflection Classes it fuses in, by Part of Speech or Inflection Class.

When you Recalculate:

- The daughter gets a new Affix Entry, *-tapi*, which says which Fusion made it. It belongs to the Fusion, so Recalculating makes it again each time:
  change its Form or Gloss on the Fusion (**Edit**), not in the Entry editor.
- In each Inflection Class that uses both, the cell with both Values gets one rule that attaches *-tapi*. The two old Affixes still come down,
  but each one only marks the cells without the other's Value: *-ta* marks past singular and *-pi* present plural.
  So every Affix in the Paradigm now marks a tense and a number together.
- A word built from *-ta* right before *-pi*, like *kat-ta-pi*, is built from *-tapi* instead.
- Changes after the Fusion run on the fused Affix like on any other Entry.
- The Morphological Type label isn't changed for you, since it's yours to set. The Grammar page points out that the Grammar now looks fusional, though.

A Fusion changes the Grammar, not any Entry's Form, so **Preview** shows the daughter's Grammar before and after it, with how many Inflection rules it adds and drops.
If no Inflection Class uses the two Affixes together, nothing fuses. If you remove one of the Affixes from the parent, or it stops being a prefix or suffix, the Fusion is dropped.

Reanalysis
^^^^^^^^^^

Sometimes speakers cut a word into different pieces than it was built from.
English *a napron* became *an apron*, and *hamburger*, from *Hamburg* + *-er*, came apart as *ham* + *burger*.
That's **Reanalysis**: the word sounds the same, but its Morpheme breakdown is redrawn.

Daughters inherit each word's breakdown, made of the daughter's own copies of the parent's Roots and Affixes.
To redraw one, press **From Catalog** on the Sound Changes page and pick **Reanalysis**. It opens its own editor:

- **Word** picks one of the parent's words. **Now** shows its breakdown and its Form at this point on the link, after the Changes above it.
- **New breakdown** is the Form with ``+`` where each boundary goes. Move a ``+`` to move a boundary, like ``a+napron`` to ``an+apron``,
  add one to split a Morpheme, like ``ham+burger``, or take one out to join two. Only the ``+`` marks can change, not the sounds.
- Each part then gets a row. A part can keep one of the parent's Roots or Affixes, or be a **New Root**, **New prefix**, or **New suffix** with a Gloss.
  The rows start with a guess: a part that lines up with an old Morpheme keeps it, and a new one takes the role and Gloss of the old Morpheme it overlaps most,
  so *an* starts as a prefix glossed *INDEF* and *apron* as a Root glossed *apron*. Change them to what you mean.

After you Recalculate, the daughter's word is built from the new parts. Its Form and Definitions don't change.
Each new part is a new Root or Affix in the daughter, marked *made by Reanalysis* in the Lexicon.
Recalculating remakes its Form, Gloss, and role from the Change, so edit the Change to change those. A Part of Speech or Tags you give it stay.
The Changes after the Reanalysis run on the new parts too, so a later ``p > b`` makes *abron*.
The old Morphemes stay in the daughter, since other words may still use them.

The boundaries are drawn on the word's Form where the Change sits. If you later add a Change before it that makes the Form longer or shorter,
the boundaries no longer fit: the Reanalysis skips the word, Recalculating says so, and **Preview** lists it. Pick the Change and press **Edit** to draw them again.
Turning the Change off or removing it puts the parent's breakdown back and removes the new parts the next time you Recalculate.
An Exception on the word, keeping its Form or Definitions, still works, and the breakdown stays redrawn.
If you detach the daughter, the new parts become its own Entries.

Previewing and tracing
^^^^^^^^^^^^^^^^^^^^^^

Before you keep a Change, press **Preview** to see what it would do.
It lists every Entry whose Form would come out differently in the daughter, with its Form *before* (from the other Changes) and *after* (with this one too).
The after Forms are what Recalculating then gives the daughter.
With a Change picked in the list, Preview shows what it does where it is, including any edit you've typed into the form, even if it's turned off.
With nothing picked, it shows what the notation would do as a new Change on the end.
A Change that a later one undoes, like ``u > o`` followed by ``o > u / _#``, only shows the Entries where its effect lasts.

Press **Trace** to follow one Entry along the link.
Pick a parent Entry at the top, and it shows its Form to start with, then its Form after each Change that's turned on, from top to bottom.
Changes that didn't touch it are greyed out, and the last Form is what Recalculating gives the daughter.

Neither one saves anything or changes the daughter.

Gaining or losing a Category or Value
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A daughter can gain or lose grammatical distinctions too, like a dual next to singular and plural, or the loss of case.
These are **Category Changes**, a kind of Grammatical Change, and they go in the same list as the Sound Changes, in the same order,
so you can say the dual appeared after a sound change and before another one.
Type one in the notation box like a Sound Change:

- ``+Value Number: dual (DU)`` adds the Value *dual*, abbreviated *DU*, at the end of the Category *Number*. The abbreviation is optional.
- ``-Value Number: dual`` removes the Value *dual* from *Number*.
- ``+Category Aspect [Verb]: perfective (PFV), imperfective (IPFV)`` adds the Category *Aspect* for verbs, with two Values.
  The Parts of Speech in brackets and the Values after the colon are optional.
- ``-Category Case`` removes the Category *Case* and all its Values.

Or press **Add** next to the notation box, then **Category Change**, pick what happens, and pick or type the rest. It shows the notation it writes as you go.
With a Category Change picked, **Edit** opens it with its parts, and saving updates it.

The names are the parent's, as the Changes above this one left them, ignoring case. So a Change can remove a Value that a Change above it added.
New names can't use ``: , [ ] ( )``, since the notation uses them.
A Change follows its Category or Value even if you rename it in the parent later. If the parent removes it, the Change stops counting, and isn't saved.

When you Recalculate:

- **Adding a Value** gives the daughter's Paradigms a cell for it in every row, since a Paradigm has a cell for every combination of Values.
  No Inflection rule marks it yet, so its cells are the bare Form until you give the daughter a rule for it, using the Affixes it has.
- **Removing a Value** drops its Paradigm cells, and every Inflection rule that marks it.
  That includes a fused rule that marks it along with other Values, like a past-plural rule when the plural goes, since keeping the rest of the rule would mark more cells than before.
  The daughter's own rules that mark it go too, and so do Irregular Forms in its cells, like *feet* when the plural goes, even ones you made by hand.
- **Removing a Category** removes all its Values that way.
- **Adding a Category** gives the Parts of Speech it's for a cell for each of its Values, times the cells they had.
- In a carried Text, a word keeps the Values the daughter still has. Losing a whole Category leaves the word bare, but losing one Value leaves it without one,
  and it's marked as not fitting its Paradigm, since nothing says which Value takes the lost one's place. Pick its cell again in the daughter's copy.
  The same goes for a word whose Part of Speech gains a Category.

The daughter's new Category or Value is marked *inherited*, keeps its ID from one Recalculation to the next, and you can rename it on the Grammar page like any inherited part,
which keeps a Grammar Exception. Turning the Change off takes it away again the next time you Recalculate.
Only a daughter's first link carries its Grammar, so on another link a Category Change does nothing, and the Sound Changes page says so.

Category Changes don't change any Entry's Form, so they have no Scope and don't show in a Trace.
**Preview** shows the parent's Grammar just before the Change next to the Grammar just after it, and says what it adds and removes, like
*Removes the Value plural from Number. Drops 1 Inflection rule that marked it.*
To see it in context, put an Intermediate Stage before and after it: the Stages dialog's **Grammar** tab shows the Grammar with and without the Value.

Turning a word into an Affix
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Over time, full words wear down into grammar markers, like English *going to* becoming the future *gonna*.
This is **Grammaticalization**, another Grammatical Change in the same list. Type one in the notation box:

- ``Grammaticalize ɡoɪŋ > suffix = Tense: future`` makes a suffix out of the parent's word *ɡoɪŋ*, marking the Value *future* the Grammar already has.
- ``Grammaticalize ɡoɪŋ ‘go’ > suffix /nə/ = Tense: +future (FUT)`` adds the gloss to pick between two words that sound the same,
  gives the Affix its own shape *nə*, and adds a new Value *future*, abbreviated *FUT*, to *Tense*. Plain ``'go'`` quotes work too.
- ``Grammaticalize ba > prefix = Tense: past, Aspect: perfective`` makes a prefix that marks two Values together, one from each Category.

Or pick **Add ▾ › Grammaticalization…** (or *Grammaticalization* in the catalog), pick the word, how it attaches, an optional shape,
and the Value it marks (or **New Value…**), and it writes the notation for you.
With a Grammaticalization picked, **Edit** (or a double-click) opens the builder with its parts. Values after the first one are kept as they are.

When you Recalculate:

- The word stays in the daughter, the way *going* lives on next to *gonna*.
- The daughter also gets a new Affix Entry, glossed with the Value it marks, like *future*. Its Form is the word's, as the Changes above this one left it, or the shape you gave.
  The Changes below it run on the Affix too, so a later Sound Change can wear it down. That's why its place matters: a Sound Change above it shapes the word it came from,
  and one below shapes the Affix.
- Each Inflection Class whose Part of Speech has the Categories it marks gets a rule that attaches the Affix for those Values, so the daughter's Paradigms use it.
  If a Class already has a rule for exactly those Values, the new one goes just before it and takes its place, like a new future replacing an old one.
  The parent's cells for those Values aren't kept as Irregular Forms, since the new rule makes them now.
- The Affix, a new Value, and the rules keep their IDs from one Recalculation to the next. Rename the Value or edit or remove the rule on the Grammar page
  and it's kept as a Grammar Exception. The Affix Entry itself is remade from the Change each time, so change its shape in the Change, not in the Lexicon.
- Turning the Change off, removing it, or removing the word from the parent takes the Affix, its rule, and any new Value away again.

Only a daughter's first link carries its Grammar, so on another link a Grammaticalization makes the Affix but no rule, and the Sound Changes page says so.
It has no Scope. For the Changes after it, the Affix is an Affix with no Part of Speech, so only a Regular Change with no filters reaches it.
**Preview** shows the Grammar before and after it with a line like *Makes the suffix /nə/ ‘future’ from the word ɡoɪŋ ‘go’, which stays too.*
The Stages dialog's **Grammar** tab shows the rule with the Affix's Form at each Stage.
If you Detach the daughter, the Affix becomes its own Entry.
In carried Texts, the word joins the word next to it, which takes the Affix (see `Carrying a Text into daughters`_).

Which words a Change hits
^^^^^^^^^^^^^^^^^^^^^^^^^

A new Change is **Regular**: like a sound law, it hits every Entry its notation matches.
To pick which Entries it hits, choose the Change in the list and press **Scope**.

- **Sporadic** makes the Change hit only the parent Entries you tick, for one-offs like *brid* becoming *bird*.
  The search box finds Entries by Form or Gloss.
- **Parts of Speech**, **Inflection Classes**, and **Tags** narrow down a Change of either kind, so it can hit only verbs, or only strong verbs.
  Tick more than one in a list to take any of them, like nouns or verbs.
  A Change with ticks in more than one list only hits Entries that pass every list, like verbs tagged *old*.
  Leave a list unticked to not filter by it.

The Scope is checked on the parent's Entry, with the parent's Parts of Speech and Inflection Classes.
Changes with a Scope other than plain Regular show it in the list, like *[Sporadic: 2 Entries · verb]*.
If you remove a ticked Entry from the parent, it just drops out.
If you remove every Part of Speech, Inflection Class, or Tag ticked in one of a Change's lists, the Change could no longer hit anything, so it's dropped,
like a Change whose Phoneme Class you remove.

Moving words between Inflection Classes
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Words don't only change their sounds. They can also start inflecting like other words.
Two kinds of Grammatical Change do this. Press **Add** next to the notation box on the Sound Changes page, or **From Catalog**, and pick one: they're listed with their technical name and a plain description like every other kind.
Before it's added, it asks for the parent's Inflection Classes it works on, and its name and description, which start as the catalog's.
They go in the same list as the Sound Changes and run in the same order.

- **Analogy: words take on the pattern of another Inflection Class.**
  Pick the parent's *model* Class, then pick the Change in the list and press **Scope** to choose which words move, like a Sporadic Scope with just *dive*.
  After Recalculating, those words are in the model Class in the daughter and inflect by its rules.
  So if *drive, drove* is Strong and *dive, dived* is regular, an Analogy into Strong gives *dive, dove*.
  It works the other way too: an Analogy into the regular Class makes Strong verbs regular.
  Only words of the model Class's Part of Speech move, whatever the Scope says.
- **Inflection Class Merge: two Inflection Classes fall together into one.**
  Pick the Class that goes and the one it merges into, of the same Part of Speech.
  Every word in the first Class moves into the second, and the first Class and its rules are gone from the daughter.
  It takes the whole Class, so it has no Scope.
  A Part of Speech's default Class can't go, but you can merge other Classes into it.

Double-click one in the list, or pick it and press **Edit**, to pick other Classes, or edit its name and description in the form and press **Save Changes**.
Preview only shows Forms and meanings, which these don't change, so Recalculate to see what they do.

A word that moved has its Paradigm worked out as if it had always been in its new Class, and the Sound Changes run on that.
So Irregular Forms that came from Recalculating its old pattern go away, and new ones only come where the Sound Changes make the new pattern irregular.
Irregular Forms the parent word itself has still come down.

Analogy and Leveling both make words inflect more alike, but differently.
Leveling keeps a word in its own Inflection Class and makes its Paradigm regular by that Class's rules.
Analogy moves it into another Class, so it follows that Class's pattern, and the pattern can be irregular, like *dove*.
A Leveling after an Analogy levels the word to the Class it moved into.

Order matters here too. An Analogy into a Class that a merge before it already took away does nothing,
and words moved into a Class that later merges move on into the Class that survives.
An Analogy or merge whose Class you remove from the parent is dropped, like a Change whose Phoneme Class you remove.

Semantic Changes
~~~~~~~~~~~~~~~~

Meanings drift too: English *nice* once meant "foolish", and *dog* once meant one strong breed of dog.
A **Semantic Change** gives words a new meaning in the daughter. It sits in the same list as the Sound Changes,
runs in the same order, and works with Scopes, Intermediate Stages, and Exceptions the same way.

Press **Add** next to the notation box, then **Semantic Change**, and pick a kind. Each one shows its technical name next to a plain description:

- **Broadening**: a word's meaning gets wider, and **Narrowing**: it gets narrower.
- **Amelioration**: a word's meaning gets nicer, and **Pejoration**: it gets worse.
- **Metaphor**: a word gains a meaning by likeness, like *the foot of a hill*, and **Metonymy**: by association, like *the crown* for the monarch.

The kinds are also in the catalog (**From Catalog**), after the Sound Changes, with an example of each.

Then write the new Definition in your own words: its Glosses (separated by ``;``), and any technical terms and description.
The kind is the label that teaches the term. What the daughter's Entry ends up meaning is exactly what you write, whatever the kind.
**Changes** picks which of each Entry's Definitions it replaces, the first by default. The others stay as they are.
An Entry that doesn't have that Definition is skipped, and Recalculating says so.

A changed meaning usually doesn't match its dictionary sense any more, so the Definition's Concept Reference is cleared.
Pick **Keep it** to keep the old one, or **Link to** and type a new one, like ``oewn:oewn-02084071-n``.

A new Semantic Change hits every Entry, so pick it in the list and press **Scope** to make it Sporadic for one word, or narrow it to a Tag.
To change its kind or Definition later, pick it and press **Edit**, or double-click it.
**Preview** and **Trace** show the meanings next to the Forms, and so does an Intermediate Stage, so a Stage before the Change shows the old meaning and one after it the new one.

If you edit an inherited Entry's Definitions by hand, the edit is kept as an Exception and wins over every Semantic Change, wherever the Exception is attached.

Splitting and merging meanings
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A word with several meanings can come apart: English *flour* and *flower* were once one word.
Two more kinds, at the bottom of **Add** → **Semantic Change** and in the catalog, work on a Polysemous Entry's Definitions:

- **Semantic split**: a word with several meanings becomes separate words.
  Pick the Entry, then, for each of its Definitions, whether it **Stays** or goes to **New Entry 1**, **New Entry 2**, and so on.
  Only Entries with two Definitions or more where the split goes are listed. The Entry keeps the Definitions that stay, and has to keep at least one.
  After Recalculating, each new Entry has the same Form and is inherited from the same parent Entry, so its history shows,
  and the Changes after the split run on each one on its own: a later Semantic Change on *Definition 2* only reaches an Entry that still has one.
  You can edit a new Entry by hand like any inherited Entry, and the edit is kept as an Exception. Carried Texts keep using the Entry that was split.
- **Semantic merger**: two of a word's meanings become one. Pick the two Definitions by number.
  The merged Definition has both of their Glosses. Entries with fewer Definitions are left alone, so press **Scope** to narrow it, or leave it for every word.

If a Change before a split leaves the Entry too few Definitions, the split is skipped, Recalculating says so, and its new Entries are removed.

Word Order Shifts
~~~~~~~~~~~~~~~~~

A **Word Order Shift** is a *Syntactic Change*: the usual order of subject, verb, and object changes, like SOV to SVO.
Press **Add** next to the notation box on the Sound Changes page, then **Word Order Shift…**, pick the order it shifts from and to, and press **Add**.
It's in the catalog (**From Catalog**) too, as *Word Order Shift: the usual order of subject, verb, and object changes*.
It shows in the list like ``SOV > SVO``, and runs in its place in the order like any other Change.

- When you Recalculate, the daughter's Word Order becomes the new one. An Intermediate Stage before the Shift still shows the old one.
- It only runs if the Word Order is the one it shifts from by the time it's reached, like a Sound Change whose sound isn't there.
  The dialog says what the Word Order is at that point. So ``SOV > SVO`` then ``SVO > VSO`` makes a VSO daughter, and turning off the first stops both.
- It changes the whole Language, so it has no Scope, and it doesn't change any Forms, so there's nothing to Preview.
- To change it, pick it and press **Edit**, or double-click it. Its name and description save from the form like any Change's.
- If you set the daughter's Word Order by hand, that's kept as a Grammar Exception, like any edit to its Grammar.

Carried Texts follow the Shift (see `Carrying a Text into daughters`_). Words don't say yet whether they're the subject or the object,
so it works them out from their Parts of Speech, which you tick in the Shift's dialog: the **Verbs**, and the **Nouns and pronouns** that head the subject and object.
It starts with the parent's Parts of Speech named *verb*, and *noun* or *pronoun*. In each carried Sentence:

- The verb is the run of words whose Part of Speech is a verb, like *will eat*.
- If the old order has the subject and object on different sides of the verb, like SVO, each side is one of them, whatever words it has.
- If both are on one side, like SOV, that side is split between its two nouns. Other words stay with their noun:
  after it if the side starts with a noun, and before it if the side ends with one. So *the dog the bread eats* becomes *the dog eats the bread*.
  With just one noun, that side is the subject, as in *the dog sleeps*.
- Punctuation at the start and end stays put, so the full stop stays last.

A Sentence where that doesn't work keeps the parent's order: one with no verb, with two verbs apart, with a comma or other punctuation in the middle,
with three nouns or none where it needs two, or with words where the old order has none, like after the verb in SOV.
The Recalculation report says how many Sentences kept the old order and lists them, so you can edit them by hand.
A Sentence of one word, or one you edited by hand in the copy, is left alone.

Irregular Forms from history
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Recalculating runs the Changes on every cell of each parent Entry's Paradigm, not just its Form.
Each evolved cell is compared with what the daughter's own Inflection rules make,
and the cells that differ are kept as Irregular Forms, so irregular words come out of history the way they do in real languages.

For example, say Proto-Test marks the plural with *-i*, so *fot* "foot" has the plural *foti*.
The daughter has i-umlaut, ``o > ø`` before a sound that came from *t* before *i*, and then loses final *i*.
The singular stays *fot*, but the plural becomes *føt*.
The daughter's own plural rule attaches its inherited plural suffix, which is now empty, so it makes *fot*.
The two don't match, so *føt* is kept as an Irregular Form, like English *foot* and *feet*.
A word like *kat*, *kati* has no *o* to change, so its plural comes out *kat*, just what the rules make, and nothing is stored.

- Cells are matched by the names of their Categories and Values, so renaming one in the daughter's Grammar loses the match.
- The status bar says how many Irregular Forms were added, changed, and removed.
- In the Paradigm table, hover over an irregular cell to see whether it's *from Recalculating* or *made by hand*, and what it replaces.
- Recalculating again replaces the Irregular Forms it made before. Ones you made yourself, and Suppletion, are never touched,
  unless a Sporadic Leveling picks the Entry (see *Leveling*).
  Editing one that came from Recalculating makes it yours, so it's kept from then on.
- Until you give the daughter its own Inflection rules, it has nothing to inflect with, so every inflected cell is kept as an Irregular Form.
  Add the rules, using the inherited Affixes, then Recalculate, and only the real irregulars are left.
- A cell that evolves into nothing is left regular.
- An Entry whose Form you've edited, so an Exception keeps it, inflects by the daughter's rules, and Recalculating keeps no Irregular Forms for it.
  The ones you made by hand stay. Remove the Exception and Recalculate to get the Irregular Forms back.
  Picking one of two parents' Competing Forms is different: the Entry takes that parent's Irregular Forms (see Competing Forms).

Leveling
^^^^^^^^

Over time, languages often get rid of irregular forms, like English *foots* for *feet* in children's speech, or *helped* for the old *holp*.
A **Leveling** Change does this. (To make a word follow another Inflection Class's pattern instead, use Analogy: see *Moving words between Inflection Classes*.)
Press **From Catalog** on the Sound Changes page and pick **Leveling**, or Analogical leveling, *irregular forms in a Paradigm become regular*.
It goes on the end of the link, shown as ``level``, and you can rename it, give it a Scope, move it, and turn it off like any other Change.
Its notation can't be rewritten, and Preview has nothing to show for it, since it doesn't change any Entry's Form.

Where it goes in the list matters, just like with Sound Changes.
At its place, every cell of each Entry's Paradigm goes back to what the rules make at that point, and the Changes after it run on that.

- After the Changes that made *føt*, it takes *føt* away, so the plural is *fot*, just what the daughter's rules make.
- Before them, there's nothing irregular yet, so it does nothing, and *føt* still comes out.
- A Change after it can make a new irregular plural, which is kept as usual.

Give it a Scope to level only some words, like one Inflection Class or the Entries with a Tag.
Irregular Forms you made yourself and Suppletion are left alone,
unless the Scope is **Sporadic** and picks that Entry: then they're taken off too, for as long as the Change is there.
An Entry whose Form you've edited is left alone, since it already inflects by the daughter's rules.
The status bar counts the Irregular Forms a Leveling takes off as removed. Turn it off and Recalculate to get them back.

Intermediate Stages
~~~~~~~~~~~~~~~~~~~

An Intermediate Stage is a named point partway through a link's Sound Changes, like *Middle Proto-Test*.
It lets you look at the middle of a history without making a whole Language for it.

The **Stages** button on a daughter's card, or **Intermediate Stages…** in the sidebar's Family section, lists the link's Changes from top to bottom, with its Stages between them.
With two parents, pick the link at the top.

- To add a Stage, type its name and press **Add Stage**. It goes right after the Change you've picked, or at the end if you haven't picked one.
- To rename a Stage, pick it, type the new name, and press **Rename**.
- The up and down arrows move the picked Stage past one Change.
- **Remove** takes the Stage off. The Changes around it stay as they are.
  If Exceptions are attached at the Stage, you're asked whether to **Move to the End** of the link, where the Changes below the Stage no longer run on them, or remove them too.

Pick a Stage to see its parent's whole Lexicon as it was there: each Entry's Form in the parent, next to its Form after the Changes above the Stage.
The **Grammar** tab next to it shows the Grammar as it was there too: the Word Order and Morphological Type, Parts of Speech, Categories and their Values,
and each Inflection Class's rules, with each Affix as the Changes above the Stage left it, like *plural +/e/*.
A Stage at the very top shows the parent's own Forms, and one at the very bottom shows what Recalculating gives the daughter, before any Exceptions at the end.
Changes that are turned off are skipped, the same as when you Recalculate.

A Stage keeps only its name and its place, so it always shows the Changes as they are now, and you don't have to Recalculate to see it.
It has no Lexicon, Grammar, or Texts of its own. Its Grammar names the parent's records, since the daughter's are only made when you Recalculate.
Moving Changes around doesn't move a Stage, so it stays after the same number of Changes.
Adding or removing a Change above a Stage moves the Stage along with it, so the Changes above it stay the same.

Promoting a Stage
^^^^^^^^^^^^^^^^^

When a Stage needs to be a Language of its own, with its own Lexicon you can edit and its own daughters, pick it and press **Promote**.
Wordweaver says what will happen and asks first. Promoting *Middle Test* on the link from Proto-Test to Test:

- Makes a new Language called *Middle Test*, between Proto-Test and Test. Rename it like any other Language.
  It starts with copies of Proto-Test's sounds (its Phonemes, Phoneme Classes, Syllable Structures, Phonotactic Constraints, and Suprasegmentals)
  and inherits Proto-Test's Grammar, the same as a new daughter.
- Splits the link in two at the Stage. The Changes above the Stage go on the link from Proto-Test to Middle Test, and the ones below it
  on the link from Middle Test to Test, in the same order. Turned-off Changes stay turned off, and Scopes pick the same words.
- Gives Middle Test the Stage's Lexicon: each of Proto-Test's words as the Changes above the Stage made it.
- Moves the Exceptions attached at the Stage, or at a Stage above it, into Middle Test, where they're hand edits on its words.
  The ones at the end of the link, or at a Stage below it, stay with Test.
- Keeps the other Stages on their side of the split. The Stage you promoted goes, since Middle Test takes its place.

Test's words now come from Middle Test's, so Test shows **Out of date**. Recalculating it gives every word the same Form as before.
Loanwords that follow their source aren't on the link, so they're left as they are.

Middle Test inherits Proto-Test's Grammar, Inflection rules included, the same as a new daughter, and Test's Grammar now comes from Middle Test's,
keeping every record, so its Paradigms and Irregular Forms stay the same too.

Suggesting a shared ancestor
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

When two or more daughters of the same Language start with the same Sound Changes, those Changes could have happened once,
in a Language they both come from. Wordweaver spots this and shows a fork icon on the parent's card.
Hover over it to see which daughters share how many Changes, and click it to see the shared Changes.

Two Changes count as the same when they have the same notation and Scope, and are both on or both off.
Their names and descriptions don't have to match.
If you've attached an Exception at a Stage partway through the shared Changes, they stop at that Stage, since the hand edit is for that daughter only.

Nothing changes until you press **Add ancestor**. Type a name for the new Language first, or keep the suggested one, like *Proto-Alpha-Beta*.
Adding it works like promoting a Stage:

- The new Language goes between the parent and the daughters, with copies of the parent's sounds, and it inherits the parent's Grammar.
  The daughters' Grammar now comes from the new Language's.
- The link from the parent to the new Language gets the shared Changes. Each daughter's link keeps the Changes after them, in the same order.
- Stages within the shared Changes move to the link into the new Language. A Stage with the same name in the same place on two daughters is kept once.
- Exceptions stay with their daughters.

The daughters then show **Out of date**. Recalculating them gives every word the same Form as before.
With three daughters, where two share more Changes than all three, there's a suggestion for each. Pick the one you want at the top of the dialog.

Loanwords
~~~~~~~~~

Any Language can borrow a word from any other Language in the Project as a Loanword, even one it's not related to.
On the Lexicon page, press **Borrow**, pick the Language to borrow from, and pick the word.

The word's Form is adapted to fit the borrowing Language:

- Sounds it doesn't have become the closest ones it does, so /θ/ might become /s/ and /y/ might become /i/.
  A consonant stays a consonant and a vowel stays a vowel.
- If the Form doesn't fit its Syllable Structures, the fewest sounds are added or dropped to make it fit, adding before dropping.
  With only ``CV`` syllables, /kat/ becomes /kati/.
  The added vowel is the Language's most common one, going by its Phoneme Frequencies.
- A long sound where the Language can't have one is made short.
- Sounds are dropped, added, or swapped one at a time to clear the Phonotactic Constraints it breaks.

The dialog shows the adapted Form and what was done to it, and you can change the Form before you borrow it.
It's checked against the Phonotactics as you type.
When the Form can't be made to fit, the dialog says so and shows what it still breaks, and you can fix it by hand or borrow it anyway.

The Loanword gets the source word's Definitions, and its Etymon says where it came from, like *Borrowed as a Loanword from Lender: /kat/ 'cat'*.
Recalculating doesn't change Loanwords, even when a daughter borrows from its own parent, unless they follow their source.

Following the source
^^^^^^^^^^^^^^^^^^^^

Tick **Follow source** in the Borrow dialog to keep a Loanword in step with the word it came from.
Each time you Recalculate the borrowing Language, the Loanword gets the source word's Definitions again, and its Form is adapted again from the source word's Form as it is then.
A Loanword that doesn't follow its source keeps its Form.
While **Follow source** is ticked, the dialog keeps the adapted Form, since that's what Recalculating would put back.

You can turn it on or off later in the Entry editor: pick the Loanword's Etymon in the **Etymons** row and tick or untick **Follow source**, then press OK.
Its Etymon then ends in *(follows its source)*.
An Entry can follow only one source, and only a Loanword can follow one: a Calque is built from your own Morphemes, and an inherited Entry already comes from its parent.
If you edit a followed Loanword's Form or Definitions by hand, it stops following its source, so Recalculating doesn't undo your edit.

When a followed source word changes, the borrowing Language is out of date, like a daughter whose parent changed.
Its card on the Overview shows the *Out of date* badge, and hovering over it names the Languages the changed words came from.
A Language with followed Loanwords has a **Recalculate** button even if it has no parents.
Changing the borrowing Language's own sounds or Phonotactics in a way that adapts the Form differently counts too.
After Recalculating, the report lists each updated Loanword under *Changed*.

Calques
~~~~~~~

A Calque, or loan translation, borrows a word's meaning but builds it from the borrowing Language's own Morphemes, the way English *skyscraper* became French *gratte-ciel* ("scrapes-sky").
On the Lexicon page, press **Calque**, pick the Language and the word, then press **Add Morpheme…** to pick each of your Language's Roots and Affixes in order.
Only Entries whose Morpheme role is Root or Affix can be picked, so set that in the Entry editor first.

The Form starts as the Morphemes' Forms joined together, and you can change it before you make the Calque, for example to add a linking vowel.
It's checked against the Phonotactics as you type.
The Calque gets the source word's Definitions, the Morphemes as its Morpheme breakdown, and an Etymon like *Borrowed as a Calque from Lender: /skaiskreipa/ 'skyscraper'*.
Like Loanwords, Recalculating doesn't change Calques.

Several Etymons
~~~~~~~~~~~~~~~

An Entry can have more than one Etymon, for compounds and blends that came from several words, like a *television* built from a word for "far" in one Language and a word for "sight" in another.
In the Entry editor, the **Etymons** row lists where the Entry came from.
Press **Add Etymon…**, pick whether it came as a Loanword or a Calque, and pick the word.
Press **Remove** to take one off. An Entry with no Etymons left is a Coinage.
The changes are saved when you press OK, and new Etymons go after the ones already there.

Inherited Etymons come from Recalculating, so they can't be added or removed by hand.
You can still add a borrowed Etymon to an inherited Entry, and Recalculating keeps it.

Scripts
-------

A Script is a set of Graphemes, the written symbols a Language uses, plus the direction its text runs.
Scripts belong to the whole Project, so related Languages can share one, the way the Romance languages share the Latin alphabet.
Open the **Scripts** page from the sidebar to see and edit them.

Making a Script
~~~~~~~~~~~~~~~

Type a name and click **Add** to make an empty Script.
To set up a romanization quickly, pick a Unicode script under **Start from**, like Latin, Cyrillic, Greek, Hebrew, or Arabic, and click **Add from Preset**.
That fills in the script's basic letters and its writing direction. If you type a name first, the new Script gets that name.

Each Script has a **Direction**: left to right, right to left, or top to bottom.
The preview under it shows every Grapheme laid out that way.

Removing a Script also removes every Orthography that writes with it. Wordweaver asks first and names them.

Adding Graphemes
~~~~~~~~~~~~~~~~

Add a Grapheme by its Unicode code point, written like ``U+0283``, ``0x283``, or just the character itself, like ``ʃ``.
The name is optional. Without one, the Grapheme takes its Unicode name, like "latin small letter esh".
Pick a Grapheme in the table to change its name or code point with **Update**, or take it out with **Remove**.
A Script with more than 40 Graphemes, like a logography, has a search box over the table: type part of a name, like a Logogram's Gloss,
a code point, like ``U+E01``, or the character itself, and the table shows only the Graphemes that fit, with how many it found.

Invented scripts
~~~~~~~~~~~~~~~~

For a script of your own, use code points in a Unicode Private Use Area, like ``U+E000`` to ``U+F8FF``, and pick a **Font** that has your characters in it.
The Script's Graphemes are always shown in that font. A font that isn't installed on the computer is kept, and shows as "not installed".

You don't have to manage those code points yourself.
Add a Grapheme with a name and no code point, and it gets the next free one, starting at ``U+E000``.
When that area is full, it carries on in the Supplementary Private Use Area, from ``U+F0000``.

Once a Grapheme has a code point, it keeps it through every save and export, so text you've already typed keeps working with a newer font.
A removed Grapheme's code point isn't given to a new Grapheme, and two Scripts in a Project never get the same one, so their fonts can be installed side by side.
Code points you type yourself are never changed. Clearing the code point of a Private Use Grapheme keeps the one it has, and clearing any other gives it the next free one.

Drawing Glyphs
~~~~~~~~~~~~~~

A Glyph is the drawn shape of a Grapheme.
Pick a Grapheme in the table and click **Draw Glyph**, or double-click it, to open the Glyph editor.
Once a Grapheme has a Glyph, the table shows it drawn from the Glyph instead of from its code point in the Script's font.

The editor shows the Script's guide lines across the canvas, with the baseline as a solid line.
Draw each shape as a closed outline:

- With the **Pen**, click to add a corner point. Click and drag to add a smooth point, pulling out its handles.
  Click the first point again, or press Enter, to close the shape.
- With **Select**, drag a point to move it, or drag a handle to bend the curve.
  Square points are on the outline, round points are cubic handles, and diamonds are quadratic control points.
- Pick a point and click **Line**, **Quadratic**, or **Cubic** to change the segment that starts there.
  A quadratic curve has one control point, and a cubic curve has two handles.
- Press Delete to remove the picked point, or click **Clear** to start over.

Shapes inside other shapes are cut out as holes, like the middle of an "o".
Click **Save** to keep the Glyph. Saving an empty drawing takes the Glyph away.

Made a mistake? Click **Undo** in the toolbar, or press Ctrl+Z, to take back the last change, and **Redo**, Ctrl+Shift+Z or Ctrl+Y, to put it back.
Every change is a step: adding, moving, or removing points, changing a segment, drawing a freehand shape or stroke,
turning a dial, and changing the spacing or guide lines. A whole drag is one step, so one wrong drag is one undo.
Undoing while the Pen is partway through a shape takes off its last point.
The history lasts until you close the editor. **Cancel** still throws away every change, and **Save** keeps the drawing as it is now.

Drawing freehand
^^^^^^^^^^^^^^^^

You can also draw a Glyph by hand, with a mouse or a pen tablet, and the app fits it to smooth curves for you.
Pick **Freehand** and draw a closed shape on the em square. When you let go, the shape is closed and fitted to curves.
Sharp turns stay as corners, and everything between them is smoothed.
Draw more shapes the same way. A shape inside another is cut out as a hole, just like with the Pen.

The **Smoothness** dial under the canvas sets how much small wobble in your drawing is ignored.
Turn it up for cleaner shapes with fewer curves, or down to follow your hand more closely.
The fitted shapes change as you turn it, so you can pick the amount that looks right.

Wordweaver keeps your original drawing with the Glyph, so you can open it later and turn the dial again without redrawing.
To fix one spot, use **Select** and the segment buttons on the fitted shapes, like any other Glyph.
Turning the dial again fits the drawing from scratch, which replaces fixes like these, but it leaves shapes drawn with the Pen alone.

Drawing pen strokes
^^^^^^^^^^^^^^^^^^^

For scripts that look handwritten, pick **Stroke** and draw each line the way you'd write it with a pen.
When you let go, the line is fitted to smooth curves and drawn as wide as the **Width** dial says, with round ends and round corners.
Tap without moving to make a dot.

Strokes that cross or touch are joined into one shape, so where they overlap stays filled.
A stroke that goes all the way round, like an "o", leaves a hole in the middle.

Turn **Width** before you draw to pick how wide your strokes are, or turn it afterwards to make every stroke thicker or thinner.
**Smoothness** works on strokes just like on closed shapes.
Both dials refit your strokes from what you drew, so you never have to redraw them.

You can mix strokes with closed shapes and the Pen. A closed shape or Pen shape that overlaps a stroke cuts a hole in it, like any overlapping shapes.
Fixing a stroke's outline with **Select** works too, but turning a dial or drawing another stroke fits the strokes again and replaces those fixes.
Removing every point of a stroke's outline removes the strokes that made it.

Guide lines and spacing
~~~~~~~~~~~~~~~~~~~~~~~

Guide lines help your Glyphs line up with each other.
There are five: the **ascender** (the top of the tallest Glyphs), the **cap height**, the **x-height**,
the **baseline** that every Glyph sits on, and the **descender** (the bottom of Glyphs that hang below the baseline).
Each Script has its own, and you change them under **Guide lines** beside the canvas.
The heights are in em units above the baseline, which is always at 0.
A new Script starts with an ascender of 800, a cap height of 700, an x-height of 500, and a descender of -200.

Each Glyph also has spacing, set under **Spacing**:

- The **Glyph width** is how far along the next Glyph starts. A new Glyph is 1000 units wide. (The **Width** dial for pen strokes is a different thing: it sets how thick the strokes are.)
- The **left side** is the gap before the shape. Changing it moves the shape sideways, and the width changes to keep the right side the same.
- The **right side** is the gap after the shape. Changing it changes the width.

The two solid lines on the canvas are where the Glyph starts and where the next one starts, and the dotted lines are the edges of the shape,
so the gaps between them are the side bearings. A side can be less than 0, so a shape can reach into the Glyph next to it.
The preview under them shows the Script's Glyphs next to each other with your changes, and the Script's preview on the Scripts page shows them the same way.
Guide lines and spacing are only kept when you click **Save**.

Building Graphemes from Components
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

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

Composed Glyphs
^^^^^^^^^^^^^^^

A Grapheme built from Components gets its Glyph from theirs, so you draw each radical or jamo once and every Grapheme that uses it is drawn for you.
Once every Component has a Glyph, the table shows the composed Grapheme drawn from them. Until then, it shows from its code point,
and the **Components** card says which Components are still to draw.
When you change a Component's Glyph, every Grapheme built from it changes too, even through other Components, like 木 in 林 in 森.

Each Component's placement gives it a spot in the composed Glyph, in the em square from the descender to the ascender:

- **Left**, **Inside**, and **Right** Components share a row, side by side, with the left ones first.
- Each **Above** Component gets its own row over them, and each **Below** Component its own row under them, so a Hangul block like 한 is ㅎ left, ㅏ right, and ㄴ below.
- An **Around** Component fills the whole square, and the others go in the middle of it.
- An **Over** Component stays just where it was drawn, on top of the others, which suits marks drawn in place.

Each Component's Glyph is stretched to fill its spot.
To adjust it, pick the composed Grapheme and click **Compose Glyph**, or double-click it.
Pick a Component in the list or on the canvas, then drag it, or change **Move right**, **Move up**, **Width**, and **Height**.
The dotted box is the spot its placement gives it, and **Reset** puts it back.
**Glyph width** sets how far along the next Glyph starts.
**Undo** and **Redo** work here too, with the same keys as in the Glyph editor, and a whole drag is one step.

If a composed Glyph needs a touch that moving and scaling can't give it, click **Draw by hand**.
The Glyph editor opens with the composed Glyph to start from, and once you save, that drawing is used instead.
It doesn't follow its Components any more until you open **Compose Glyph** again and click **Follow Components**.
Saving an empty drawing in the Glyph editor does the same.

Components that overlap are each filled on their own in the composed Glyph editor and in an exported font, but elsewhere in the app overlaps are cut out as holes, like overlapping shapes in one Glyph.

Script descent
~~~~~~~~~~~~~~

Scripts evolve too: a picture of a road wears down into a sign, which becomes a letter in another Script.
Pick a Grapheme, and the **Source Grapheme** card says which Grapheme it evolved from, its source, and the chain back from there,
like *Evolved from ka (Runes) ← road (Pictures)*. It also lists the Graphemes that evolved from the picked one.

To give it a source, pick the Script it's in, which can be this Script or any other, pick the Grapheme, and click **Set Source**.
**Clear Source** takes it away. A Grapheme can't evolve from itself, even through others, so Wordweaver says so if you try.
If you remove a Grapheme, the ones that evolved from it no longer have a source.

.. _Deriving a Glyph:

Deriving a Glyph
^^^^^^^^^^^^^^^^

Once the source has a Glyph, click **Derive Glyph** to redraw the picked Grapheme's Glyph from it, the way its shape changed over time.
Write the steps one per line, in order, and the dialog shows the source and what the steps make of it:

- ``drop_strokes 2`` takes out the 2nd piece. Pieces are the drawn shapes and pen strokes, then any Bézier contours, counted from 1.
- ``simplify 20`` takes out drawn points within 20 em units of a straight line, so a wobbly line gets straighter.
- ``angular`` turns every curve into a straight line. After it, the Glyph is drawn with Bézier tools, not freehand.
- ``round 30`` fits the drawing 30 Smoothness smoother, so it has fewer, rounder curves.
- ``rotate 90`` turns it 90 degrees anticlockwise, about its middle.
- ``mirror`` flips it left to right, and ``mirror vertical`` upside down.
- ``scale 0.8`` makes it smaller, and ``scale 1 0.8`` only shorter.

``simplify`` and ``round`` need a Glyph drawn by hand. If a step doesn't fit, the dialog says why and **Derive** stays off.
Deriving replaces the picked Grapheme's Glyph, and its source stays as it was. A derived freehand Glyph can be drawn over and refitted like any other.

Exporting a font
~~~~~~~~~~~~~~~~

Once you've drawn some Glyphs, you can export the Script as a font, so you can install it and write with your script in other apps.
Pick the Script and click **Export Font**. The button is ready as soon as one Grapheme has a Glyph.

- **Font name** is the name apps list the font by. Leave it empty to name the font after the Script.
- **Version** is a number like ``1.000``. Raise it each time you export, like ``1.001``, so you can tell the fonts apart.
  ``1.2`` means ``1.200``.

Wordweaver keeps both with the Script, so they're filled in next time.
Click **Export…** and pick where to save the font. A short "How to install" text file is saved next to it, and the dialog shows the same steps:

- **Windows**: right-click the ``.ttf`` file and click **Install**.
- **macOS**: double-click the file, then click **Install** in Font Book.
- **Linux**: copy the file into ``~/.local/share/fonts``, then run ``fc-cache -f``.

What goes in the font:

- Every Grapheme with a Glyph, on its code point, with its width and side spacing. Graphemes without a Glyph are left out, and the dialog lists them.
- Composed Graphemes, as their own glyphs with their composed shape, so they look right in any app.
  In the font, Components that overlap are filled where they cross, the way the composed Glyph editor shows them.
- The Script's guide lines, which set the font's x-height, cap height, and line spacing.
- A space, unless you've drawn one yourself.

Each glyph is named after its Grapheme, in plain letters, like ``water``. A name that apps would read as a different character,
like ``sun`` (☼) or ``one`` (1) for a Logogram named after its Gloss, gets its code point in front, like ``uniE000.sun``,
so text copied out of a PDF made with the font comes out as the Logogram, not as something else.

Holes and overlaps in a Glyph look the same in the font as in Wordweaver.
A Grapheme keeps its code point in every export, so text you've already typed keeps working with a newer font. Uninstall the old version before you install a new one.

The font is a TrueType font (``.ttf``), which works on every system, in browsers, and in PDFs.
Curves are turned into the kind TrueType uses, so they can move by up to one unit.
For a right-to-left Script, set the text direction to right to left in the app you type in, since Private Use Area characters run left to right on their own.
A top-to-bottom Script's font has vertical spacing for apps with vertical text layout.

Seeing your Glyphs
~~~~~~~~~~~~~~~~~~

Once a Grapheme has a Glyph, Wordweaver draws it from the Glyph everywhere it writes with the Script, so you don't have to install a font to see your script:

- the spellings next to each Entry in the **Lexicon**, and in the Paradigm table, which spells each cell in the primary Orthography,
- the **Spelling** column of an Orthography's rules and Entry Rules, its written punctuation marks and the preview under them, the Gaps list, and the words you read back,
- the Sentences on the **Texts** page, the **Word** column, and the first line of the Interlinear Gloss.

Graphemes without a Glyph are shown from their code point in the Script's font, as before, and a composed Grapheme shows once every Component has a Glyph.
Glyphs are as tall as the text around them, spaced by their widths, and follow the light and dark themes.
A right to left Script reads right to left, and a top to bottom Script is written across, since a line in a list or table only goes one way.
When you change a Glyph, every page shows the new one straight away.

Boxes you type a Script's Graphemes in, like **Read Back** and the word separator, and the Grapheme pickers on the **Scripts** page,
can only show text, so Wordweaver loads your Glyphs as a font while it runs (the same font **Export Font** makes) and shows them in it.
It's made again whenever your Glyphs change. Tooltips still show the Graphemes' code points in the Script's font.

Keyboard Layouts
~~~~~~~~~~~~~~~~

A Keyboard Layout lets you type a Script in any app on your computer, not just in Wordweaver.
Each Script has one, on the **Scripts** page under its Graphemes.

Pick a layer at the top: **Base** for keys on their own, **Shift**, **AltGr**, or **Shift+AltGr**.
On a Mac, AltGr is the Option key.
Then click a key on the keyboard and pick the Grapheme it types from the list under it.
Keys with a Grapheme are outlined. **Clear Key** puts a key back the way it was.

Keys you don't map keep typing what they do on a US keyboard, so numbers, punctuation, and the space bar still work.
On the AltGr layers, keys you don't map type nothing.
The key labeled **ISO**, between left Shift and Z, is only on ISO keyboards, like most European ones.
Removing a Grapheme takes it off every key it was on.

The **Name** is what the layout is called once it's installed. Leave it empty to use the Script's name.

A Keyboard Layout has 196 spots, 49 keys on each of the 4 layers, so it can't type every Logogram of a logography with hundreds of them.
For a Script a logography writes with, or one with more Graphemes than that, the card says so: a logography is typed with an input method,
which finds a Logogram by its reading. Use the Keyboard Layout for what you type often, like punctuation, and export the font so the Logograms show.

Suggested layouts
^^^^^^^^^^^^^^^^^

You don't have to start from an empty keyboard. Pick an Orthography under **Suggest from** and click **Suggest Layout**.
Wordweaver spells your Lexicon in that Orthography to see which Graphemes are most common, then puts each Grapheme on the key it looks or sounds most like:

* A Grapheme that's a Latin letter goes on its own key, and one with an accent goes on the key of its plain letter, so ``š`` goes on S.
* Otherwise it goes by the Phonemes the Orthography's Spelling Rules write with it, so a Grapheme for /θ/ goes on T and one for /ʃ/ on S.
* Otherwise it goes by its name: Cyrillic ``ж`` ("zhe") goes on Z, and an invented Grapheme named "tinco" on T.
* When two Graphemes want the same key, the more common one gets the base layer, and the other gets Shift, then AltGr, then Shift+AltGr.
  A capital goes on Shift above its small letter, like on a US keyboard.
* Graphemes that aren't like any key fill the free letter keys, the home row first, then the top and bottom rows, then the same on Shift.
  The AltGr layers can use every key but the space bar.

On Base and Shift, only the letter keys are filled, so numbers and punctuation keep working, unless a Grapheme is like one, like a glottal stop on the apostrophe key.
The same Orthography and Lexicon always give the same layout. If there's no Orthography for the Script, pick **The Graphemes alone**, and it goes by their characters and names.

If the layout already has keys, Wordweaver asks first. **Keep My Keys** leaves every key and dead key you've set alone and only fills the free keys, and Graphemes that already have a key don't get another.
**Replace All** clears every key and dead key first. The layout's name is kept either way.
The suggestion is a normal layout, so you can change any key afterwards.

Dead keys
^^^^^^^^^

A dead key types nothing when you press it. Instead it changes what the next key types, so you can type a mark, like an abugida vowel sign, before the Grapheme it goes with.

1. Pick a key and a layer, and give the key a Grapheme if you like. It doesn't need one: an unmapped key can be dead too, as long as it types something on that layer.
2. Click **Dead Key**. The key gets a dot in its corner.
3. Click **Following Keys**. The keyboard now shows what each key types right after the dead key.
4. Pick a key, on any layer, and pick the Grapheme it should type after the dead key. **Clear Key** takes it away again.
5. Click **Done** to go back.

A key you don't set types the dead key's own Grapheme and then its own, the same as without the dead key, and the space bar types just the dead key's own Grapheme.
Click **Dead Key** again to make it a normal key. That forgets what its following keys type.
Taking a dead key's Grapheme away, with **Clear Key** or **Nothing**, makes it a normal key too.

Each system handles dead keys a little differently:

* **macOS** can do everything.
* **Windows** dead keys can only use characters up to U+FFFF, so a dead key, a following key, or a result in Supplementary Private Use Area-A (U+F0000 and up) is left out.
  Windows also goes by what a following key types, not which key it is, so two keys that type the same Grapheme get the same result.
* **Linux** has no dead keys for any character, so they're saved in a second file, an XCompose file, next to the XKB file. It has the same "same Grapheme, same result" rule as Windows.

When an export has to leave something out, Wordweaver says what after you save it.

Exporting for macOS
^^^^^^^^^^^^^^^^^^^

Click **Export for macOS (.keylayout)** and pick where to save the file. Wordweaver then shows how to install it:

1. Copy the ``.keylayout`` file into ``~/Library/Keyboard Layouts``. In Finder, pick **Go ▸ Go to Folder** and type that path.
   Use ``/Library/Keyboard Layouts`` instead to install it for everyone on the Mac.
2. Log out and back in.
3. Open **System Settings ▸ Keyboard ▸ Text Input**, click **Edit**, then **+**, and add your layout. It's usually under **Others**.
4. Pick it from the input menu in the menu bar to type with it.

Install your Script's font too, so the characters show up.
While you hold Command or Control, keys type the usual US letters, so shortcuts like Command-C keep working.
Apple's own ISO keyboards send each other's codes for the key left of 1 and the ISO key, so on those keyboards what you put on those two keys comes out swapped.

Exporting for Windows (.klc)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Click **Export for Windows (.klc)** and pick where to save the file.
It's a source file for Microsoft Keyboard Layout Creator (MSKLC), a free tool from Microsoft that turns it into an installer:

1. Install Microsoft Keyboard Layout Creator.
2. Open the ``.klc`` file in it with **File ▸ Load Source File**.
3. Pick **Project ▸ Build DLL and Setup Package**. It makes a folder with ``setup.exe`` in it.
4. Run ``setup.exe``, then sign out and back in.
5. Your layout shows up under **English (United States)** in **Settings ▸ Time & Language ▸ Language & Region**. Switch to it with **Windows+Space**.

AltGr is the right Alt key, or Ctrl+Alt.
While you hold Ctrl, keys still work as shortcuts, like Ctrl+C.
A Script has no Windows language of its own, so the layout is installed as an English (United States) one.

Exporting for Linux (XKB)
^^^^^^^^^^^^^^^^^^^^^^^^^

Click **Export for Linux (XKB)** and pick where to save the file.
It's an XKB symbols file, named after the layout in lowercase, like ``tengwar``, with no extension:

1. Copy it into ``/usr/share/X11/xkb/symbols/``, for example with ``sudo cp tengwar /usr/share/X11/xkb/symbols/``.
   On Wayland you can copy it into ``~/.config/xkb/symbols/`` instead, which doesn't need ``sudo``.
2. To type with it right away on X11, run ``setxkbmap tengwar``. Run ``setxkbmap us`` to go back.
3. On GNOME, add it to your input sources with
   ``gsettings set org.gnome.desktop.input-sources sources "[('xkb', 'us'), ('xkb', 'tengwar')]"``,
   then log out and back in. Switch layouts with **Super+Space**.

AltGr is the right Alt key. The layout won't show up in your desktop's list of layouts, since that list only has the ones Linux ships with.

If the layout has dead keys, Wordweaver saves them next to the XKB file as an XCompose file, like ``tengwar.XCompose``:

4. Copy it to ``~/.XCompose``, or add its lines to the end of the one you have, then log out and back in.

Most apps read ``~/.XCompose``, on both X11 and Wayland. An app that doesn't types a dead key's own Grapheme straight away.
The file starts with ``include "%L"``, so the compose sequences your language already has keep working.

Orthographies
-------------

An Orthography is how one Language writes its Forms in one of the Project's Scripts.
A Language can have several, like a native script and a romanization, and one of them is marked as primary.
Two Languages can write with the same Script and still spell things their own way.
Open the **Orthographies** page from the sidebar to edit the picked Language's Orthographies.

Making an Orthography
~~~~~~~~~~~~~~~~~~~~~

Type a name, pick the Script it writes with, and click **Add**. Add a Script on the **Scripts** page first if there isn't one yet.
The first Orthography is the primary one. Pick another and click **Make Primary** to change that.
The primary Orthography's spelling is shown first everywhere, and it's the one the Paradigm table spells each cell in.

Each Orthography has a **Writing System Type**: alphabet, abjad, abugida, syllabary, logography, or featural.
It's only a label that says how the Orthography uses its Script, and it doesn't change how anything is spelled.

Moving an Orthography to another Script
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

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
~~~~~~~~~~~~~~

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
~~~~~~

An abjad writes consonants and leaves most vowels out.
Set the Writing System Type to abjad, and click **Leave Out Vowels** to add a rule that writes nothing for each vowel that doesn't have a rule yet.
You can also add one by hand: type the Phoneme and leave the Graphemes empty.
Phonemes left out like this aren't gaps. They're spelled, just with nothing.
Add rules with a context for the places where a vowel is written after all, like /a/ → ``ا`` where # _ for a vowel at the start of a word.

Syllabaries and abugidas
~~~~~~~~~~~~~~~~~~~~~~~~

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
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A logography writes whole words, not sounds. Under the Spelling Rules, **Entry Rules** lets you give an Entry its own Graphemes, like a logogram.
Pick the Entry (type to find it), type its Graphemes, like ``U+E000``, and click **Add**.
An Entry Rule always wins over the Spelling Rules, so an Entry with its own logogram is spelled with it, even when the Spelling Rules could spell its Form.
Each Entry can have one Entry Rule per Orthography. Pick a row to change its Graphemes with **Update**, or click **Remove** to spell the Entry by its sound again.

A word built from Morphemes, with no Entry Rule of its own, is written with its Morphemes' Entry Rules in order, as long as every one of them has one.
Otherwise it's spelled by its sound.

An Entry without an Entry Rule falls back to the Spelling Rules. In a logography with no Spelling Rules at all, it's listed under **Gaps**, so you can see which words still need a logogram.
Removing an Entry from the Lexicon also removes its Entry Rules. If you remove a Grapheme an Entry Rule writes, the rule is shown in red and the Entry is spelled by its sound until you fix it.

Seeding a logography from the Lexicon
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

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

Typing a logography
^^^^^^^^^^^^^^^^^^^

A logography has hundreds of Logograms, too many for a key each, so it's typed the way Chinese is typed with pinyin:
type a **reading** of the word, then pick its Logogram from a list of candidates.

Every Logogram gets readings of its own, from its Entry:

* its **Form**, written in plain letters, like /ʔəˈŋa/ as ``qenga``;
* its **spelling** in another Orthography of the Language, like a Latin romanization, if you pick one;
* its **first Gloss**, like ``sun``. A leading "to" or article, and what's in brackets, are left out, so "to eat (food)" is ``eat``.

The **Input Method** card on the Orthographies page, under Entry Rules, lists every Logogram with its readings.
Tick or untick **Form** and **First Gloss**, and pick an Orthography under **Spelling in**, to choose which readings every Logogram gets.
To add your own, like an alternative spelling, pick a Logogram, type its readings separated by commas, and click **Set Readings**.
Readings are saved with the Project, and older Projects get the readings from the Form and the first Gloss.

A reading is typed with the letters a to z only, since the digits pick a candidate. Capitals, accents, spaces and punctuation are left out,
so ``Šárka`` is ``sarka``. IPA is written in letters with this table, and everything else, like length, stress and tone, is left out:

.. list-table::
   :header-rows: 1

   * - Typed as
     - IPA
   * - ``a``
     - ʌ, æ, ɐ, ɑ
   * - ``b``
     - ʙ, ɓ
   * - ``c``
     - ǀ, ǂ
   * - ``ch``
     - t͡ʃ, tʃ, t͡ɕ, tɕ
   * - ``d``
     - ɖ, ɗ
   * - ``dh``
     - ð
   * - ``dz``
     - d͡z
   * - ``e``
     - ɘ, ə, ɛ, ɜ
   * - ``er``
     - ɚ, ɝ
   * - ``f``
     - ɸ
   * - ``g``
     - ɡ, ɢ, ɠ, ʛ
   * - ``gh``
     - ɣ
   * - ``h``
     - ħ, ʕ, ɦ, ʜ, ʢ, ʰ
   * - ``hl``
     - ɬ
   * - ``hy``
     - ç
   * - ``i``
     - ɨ, ɪ
   * - ``j``
     - d͡ʒ, dʒ, d͡ʑ, dʑ, ɟ, ʄ
   * - ``kh``
     - χ
   * - ``l``
     - ɺ, ɮ, ɭ, ʟ, ɫ, ˡ
   * - ``ly``
     - ʎ
   * - ``m``
     - ɱ
   * - ``n``
     - ɳ, ɴ, ⁿ
   * - ``ng``
     - ŋ
   * - ``ny``
     - ɲ
   * - ``o``
     - ø, ɵ, ɤ, œ, ɞ, ɔ, ɶ, ɒ
   * - ``p``
     - ʘ
   * - ``q``
     - ʔ, ʡ, ǃ
   * - ``r``
     - ʀ, ɾ, ɽ, ʁ, ɹ, ɻ
   * - ``sh``
     - ʃ, ʂ, ɕ, ɧ
   * - ``t``
     - ʈ
   * - ``th``
     - θ
   * - ``ts``
     - t͡s
   * - ``u``
     - y, ʉ, ɯ, ʏ, ʊ
   * - ``v``
     - ⱱ, β, ʋ
   * - ``w``
     - ɰ, ɥ, ʷ
   * - ``wh``
     - ʍ
   * - ``x``
     - ǁ
   * - ``y``
     - ʝ, j, ʲ
   * - ``zh``
     - ʒ, ʐ, ʑ

Other letters keep their usual reading, except that a Gloss or a Latin spelling isn't IPA, so its ``y`` and ``j`` stay as they are.

In a text box written in the logography, like the words box on the Texts page with the logography picked, the **Read Back** box,
or the **Try it** box on the Input Method card, typing a reading shows its candidates under the cursor:

* Ones whose reading is exactly what you typed come first, then ones whose reading starts with it.
  Among those, the ones you've picked most often come first, then the ones with the shorter reading.
* **Space** picks the first candidate, and **1** to **9** pick that one. **↓** and **↑** move to another, and to the next page.
* **Enter** keeps the letters you typed, and **Escape** takes them out.
* **Backspace** takes a letter off the reading.

The Logogram goes in as its Private Use character, so it shows in the Script's font, and the Texts page reads it back as its Entry.
The button at the end of the box turns the input method off, to type plain letters, and on again.

Typing a logography in other apps
"""""""""""""""""""""""""""""""""

The Input Method card exports the readings for your system's own input methods, so you can type the Logograms anywhere with the Script's exported font.
Each export has its install steps, which Wordweaver shows after you save it. The candidates start in the same order as in Wordweaver.

* **Linux (fcitx5)** saves a table for fcitx5 and its ``.conf`` next to it. Turn the table into fcitx5's format with
  ``libime_tabledict name.fcitx5.txt name.main.dict`` (from the libime package, ``libime-bin`` on Debian and Ubuntu),
  copy ``name.main.dict`` into ``~/.local/share/fcitx5/table/`` and ``name.conf`` into ``~/.local/share/fcitx5/inputmethod/``,
  restart fcitx5 with ``fcitx5 -r``, and add it in Fcitx Configuration, with **Only Show Current Language** unticked.
* **Linux (IBus)** saves an ibus-table source. Turn it into a table with ``ibus-table-createdb -n name.db -s name.txt``,
  copy ``name.db`` into ``~/.local/share/ibus-table/byo-tables/``, run ``ibus restart``, and add it in IBus Preferences,
  or on GNOME in **Settings ▸ Keyboard ▸ Input Sources**, where it's under **Other**.
* **macOS (.inputplugin)** saves the table format macOS installs on its own, with no app to build.
  Double-click it, or copy it into ``~/Library/Input Methods``, log out and back in,
  then add it in **System Settings ▸ Keyboard ▸ Text Input**, with **Edit**, then **+**.
* **Windows (Rime)**: Windows' own input methods can't load a table of readings. Microsoft Pinyin and the Japanese IME's user dictionaries
  only take pinyin or kana readings, and a new input method would be a program you'd have to build and sign.
  So Windows gets the two plain-text files of Rime, a free input method that installs like any app (Weasel, from rime.im).
  Copy ``name.schema.yaml`` and ``name.dict.yaml`` into Weasel's User Folder, add ``name`` to the ``schema_list`` in ``default.custom.yaml``,
  and pick **Deploy**. The same files work with Rime on a Mac (Squirrel) and on Linux (ibus-rime or fcitx5-rime).

On the Scripts page, the Keyboard Layout card of a Script that a logography writes with says so, and **Open Input Method** goes to this card.

Blocks and featural scripts
~~~~~~~~~~~~~~~~~~~~~~~~~~~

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
~~~~~~~~~~~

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

Collation Order
~~~~~~~~~~~~~~~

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
~~~~

Under the rules, **Gaps** lists every Form in the Lexicon that the Orthography can't fully spell, and the Phonemes, or syllables, that had no rule.
In a spelling, a ``?`` marks each Phoneme, or syllable, that couldn't be spelled.
Add rules for those Phonemes to fill the gaps.

The **Lexicon** shows each Entry's spelling in every Orthography next to its Form, written like ⟨shala⟩, with the primary one first.
Hover over an Entry to see which Orthography each spelling is from.

Reading Text Back
~~~~~~~~~~~~~~~~~

**Read Back** turns text written in the Orthography back into the Forms it spells.
Type or paste the text and click **Read**. Each word is read on its own, and words are split at spaces and at punctuation the Script doesn't have.
The Orthography's **Conventions** are undone too: its separator and the Graphemes it writes punctuation with split words, and with capitals on, a capital at the start of a word is read as its small letter. A Grapheme a Spelling Rule writes is always read as itself.
A block written by a **Blocks** rule is split into its Components and read as one syllable. A block whose layout has no rule is only read if a Spelling Rule writes it.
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

Texts
-----

A Text is a story, a poem, or a set of examples written in one Language.
Open the **Texts** page from the sidebar to write Texts in the picked Language.
Type a name and click **Add** to start one. You can rename or remove it, and removing a Text with Sentences asks first.

Starting from a seed text
~~~~~~~~~~~~~~~~~~~~~~~~~

If you'd rather not make up a text, click **New Text from Seed…** next to **Add** and pick one of the passages that come with Wordweaver.
Each one shows how many Sentences it has, and the dialog says where it's from and why it's free to use:

- **First Sentences**: ten short everyday sentences, like "I see a dog.", for a brand new language. Written for Wordweaver, and released under CC0.
- **The North Wind and the Sun**: Aesop's fable in the English that the International Phonetic Association has used since 1912. Public domain.
- **The Sheep and the Horses**: Schleicher's fable from 1868, translated into English from his German. Public domain.
- **The Tower of Babel**: Genesis 11:1–9 in the King James Version, one Sentence per verse. Public domain, outside the United Kingdom.

Click **Add Text** to add a Text with that name, or with a number after it if you already have one.
Each Sentence starts with its English as the free translation and no words yet, so it shows as "(no words yet)".
Pick a Sentence, type its words in your Language, and click **Update**.

Then **Words You Need** lists the content words of the passage, like ``wind`` or ``cloak``, that no Entry has a Gloss for yet.
A Gloss matches whatever its case, and ignoring a note in brackets, so an Entry glossed ``warm (hot)`` from the Swadesh 100 counts for ``warm``.
Untick any you don't want, and click **Add** to add the rest as unfinished Entries, the same way seeding from a Concept List does,
then fill in their Forms on the **Lexicon** page. Click **Skip** to leave the Lexicon as it is.

Writing Sentences
~~~~~~~~~~~~~~~~~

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
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A word that doesn't match any Entry is marked with ⚠ and "Not in the Lexicon".
Pick it in the **Words** table, check its Form, type a Gloss, and click **Coin Entry** to add it to the Lexicon.
Every place you typed that word, in any Text, then uses the new Entry.

If you remove an Entry that a Text uses, the Lexicon warns you first.
Its words stay in the Text, marked as not in the Lexicon, so you can coin them again.

Reading a Text in an Orthography
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use **Show in** to read the Text in IPA or in any of the Language's Orthographies. It starts on the primary one.
Each word is spelled from its inflected Form, and a ``?`` marks each Phoneme with no Spelling Rule.
Sentences with gaps or unknown words are shown in red, with a ⚠ line saying what's wrong.

Carrying a Text into daughters
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To read the same story told centuries later, tick **Carry into daughter Languages** under a Text's name.
The next time you Recalculate a daughter, it gets a copy of the Text, with the same name, or with the parent's name added if the daughter already has a Text by that name.

- Each word of the copy is the daughter's Entry inherited from the word's Entry, so it's spelled with the daughter's Form after the Sound Changes.
- An inflected word keeps its Paradigm cell, matched in the daughter's Grammar by the names of its Grammatical Categories and Values, like *Number: plural*.
  If the daughter has no Value by that name, the word goes without it. If what's left isn't a cell of the word's Paradigm, it's marked with ⚠.
- A word with no inherited Entry in the daughter is marked with ⚠ as not in the Lexicon, written with its Form after the Sound Changes.
  Unknown words and punctuation are copied as they are.
- The free translation is copied.
- Orthographies aren't carried, so the copy is shown in the daughter's own Orthographies, or in IPA.

The copy says which Text it was carried from. Each time you Recalculate the daughter, its Sentences are rebuilt from the parent's, so editing the parent's Text reaches the copy.

- If you edit a Sentence in the copy, it's marked ✎ *Edited by hand*, and Recalculating keeps your edit, like an Exception.
  Pick it and click **Rebuild** to drop your edit, so the next Recalculation rebuilds it from the parent's.
  If the parent's Sentence is removed, your edited copy of it goes too.
- Sentences you add to the copy stay, after the carried Sentence they followed.
  A carried Sentence you remove or move comes back where the parent's Text has it, and removing the whole copy brings it back too.
  Rename the copy as you like: Recalculating keeps the name.
- The copy is carried too, so the story goes on into the daughter's own daughters. Untick it in the daughter to stop it there.
- A Word Order Shift on the link puts each carried Sentence's words in the daughter's order, like *the dog eats the bread* from *the dog the bread eats*
  (see `Word Order Shifts`_). Each link's Texts follow that link's Shifts.
- Carried words follow Grammatical Changes too:

  - After a Reanalysis, a word shows its new Morpheme breakdown in the Interlinear Gloss, like *am-fo* for a word that was one Root.
  - After a Fusion, a word whose cell used both Affixes uses the fused one, like *ed-tapi* for *ed-ta-pi*.
  - After a Grammaticalization, the word that became an Affix joins the word next to it, which takes the Affix:
    *ed kot* 'eat go' becomes *ed-kot* 'eat-FUT'. A suffix joins the word before it, and a prefix the word after it,
    or the other side if that word can't take it, like a noun when the Affix marks a Tense.
    With no word next to it that can take it, the word stays as it is, since it lives on in the daughter.
    If the word next to it already has an Affix for that Category, like a past *ed-ta*, or has no cell for it, the app can't tell what the word meant there.
    It's marked with ⚠ as not in the Lexicon, written the way the daughter says it, and the Recalculation report lists its Sentence
    under *Sentences with a word to fix* each time, until you fix it by hand.
- If you untick **Carry into daughter Languages** in the parent, remove the parent's Text, or detach the daughter, the copy becomes the daughter's own Text, with the Sentences it has then.
  Recalculating doesn't change it after that. Ticking the box again makes a new copy.

Interlinear Gloss
~~~~~~~~~~~~~~~~~

Pick a Sentence to see it as an **Interlinear Gloss**, the layout linguists use for examples.
Each word gets a column with three lines, and the free translation goes underneath in quotes:

.. code-block:: text

    shati   miranu.
    ʃat-i   mira-nu
    cat-PL  see-PST.PL
    ‘The cats saw.’

- The first line is the Sentence spelled in the Orthography picked in **Show in**, or in IPA, with that Orthography's **Conventions**:
  its capitals and punctuation show in the word columns too, and its word break goes between them in the first line.
- The second line splits each word into its Morphemes, in IPA, with a hyphen between them.
- The third line glosses each Morpheme. A Root uses its first Definition's first Gloss, and an inflectional Affix uses the
  abbreviations of the Values it marks, like ``PL``. When one Affix marks several Values, they're joined with a period, like ``PST.PL``.
  You can change a Value's abbreviation on the **Grammar** page.
- A Value with no Affix of its own, like an unmarked singular, goes on the Root's Gloss with a period, like ``cat.SG``.
  An Irregular Form isn't split, so all its Values go there too, like ``go.PST``.
- A Value made by a Root change goes on with a backslash, like ``sing\PST``, and an infix goes in angle brackets, like ``s<um>ulat`` over ``write<AV>``.
- A circumfix is glossed on both sides of what it wraps, like ``ge-spil-t`` over ``PTCP-play-PTCP``. One that isn't split into its two parts yet leaves the word whole.
- A word built from Morphemes is split into them, like ``u-sol`` over ``not-sun``, as long as their Forms still add up to the word's Form.
- A word that isn't in the Lexicon shows as typed, with ``?`` for its Gloss, in red.

Click **Copy** to copy the Interlinear Gloss as plain text, with the columns lined up for a fixed-width font.

Interlinear Glosses as LaTeX
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

To put examples in a paper, click **Copy as LaTeX** to copy the Sentence, or **Save .tex…** to save every Sentence of the Text,
spelled the way the view shows them. Each Sentence is one numbered example for the ``expex`` package:

.. code-block:: latex

    \ex
    \begingl
    \gla shati miranu. //
    \glb ʃat-i mira-nu //
    \glc cat-\textsc{pl} see-\textsc{pst}.\textsc{pl} //
    \glft ‘The cats saw.’ //
    \endgl
    \xe

- Put ``\usepackage{expex}`` in your preamble, and compile with XeLaTeX or LuaLaTeX, since the IPA line needs a Unicode engine
  and a font with IPA, like Charis SIL or Doulos SIL.
- Abbreviations like ``PST`` are in small caps, the way the Leipzig Glossing Rules print them. A person number in front, like the 3 in ``3SG``, isn't.
- Characters LaTeX treats specially, like ``%``, ``&``, and ``_``, are escaped, so they print as they are.
- A Script you made up has its Graphemes at Private Use code points, which LaTeX writes as ``\symbol{"E000}``.
  A comment at the top of the file says how to load the Script's font for the first line. Export the font first with **Export Font** on the **Scripts** page, and install it.

Wordweaver uses ``expex`` rather than ``gb4e``, the other common glossing package, because ``expex`` takes any number of lines with the free translation inside the same example,
and ``gb4e`` changes how ``^`` and ``_`` work, which can break other packages and IPA typed into the file.

Interlinear Glosses as PDF
^^^^^^^^^^^^^^^^^^^^^^^^^^

To print or share examples, click **Save PDF…**. Every Sentence of the Text is ticked; untick the ones to leave out,
or click **None** and tick the few you want, then click **Export…** and pick where to save the PDF.
It's spelled the way the view shows the Sentences. Each Sentence is one numbered example:

.. code-block:: text

    (1)  shati    miranu.
         /ʃati/   /miranu/
         ʃat-i    mira-nu
         cat-PL   see-PST.PL
    ‘The cats saw.’

- The lines are the spelling, the word's whole Form in IPA, its Morphemes, and their Glosses, lined up word by word, with the free translation under them.
  When the Sentences are shown in IPA, the spelling already is the Form, so that line is left out.
- Abbreviations like ``PST`` are in small caps, by the same rule as the LaTeX export.
- Examples keep their number in the Text, so if you only export Sentences 1 and 3, they're still (1) and (3).
- A long Sentence wraps onto more rows, keeping each word's lines together.
- The PDF is set in Charis SIL, saved inside the PDF, like the printable dictionary.
  A first line in a Script you made up is set in the Script's own font, made from its Glyphs the way **Export Font** makes it, and saved inside the PDF too.

Translator
----------

The **Translator** page turns text in your Gloss Language, a sentence or a whole paragraph, into Sentences in the picked Language.
It works offline, and it doesn't learn from your Language: it matches each word's exact sense to one of your Definitions,
and puts the words in the Language's Word Order.

It finds a word through the sense linked to its Definition (see `Concept Lists and Concept References`_), so link senses with **Link Sense…** in the Entry editor first.
That's how *bank* the river side and *bank* the business can be two different words.

Installing the Analyzer
~~~~~~~~~~~~~~~~~~~~~~~

The Translator reads your text in the Project's Gloss Language with an Analyzer: `spaCy <https://spacy.io>`_ and its small pipeline
for that language find each word's lemma and its role in the sentence, and the wordnet your Concept References come from gives its likely senses.
It reads these Gloss Languages:

- **English** (``en``), with ``en_core_web_sm`` and Open English WordNet.
- **French** (``fr``), with ``fr_core_news_sm`` and Open Multilingual Wordnet's French wordnet.
- **Spanish** (``es``), with ``es_core_news_sm`` and Open Multilingual Wordnet's Spanish wordnet.

For any other Gloss Language, the page says it can't read it yet, rather than guessing.
Open Multilingual Wordnet doesn't know which sense of a word is the most common, so in French and Spanish the first sense picked is more often wrong
than in English. Check each word's sense, and pick another where it guessed wrong.

They're an optional part of Wordweaver, so the rest of the app runs without them. Install them once, and then translating works offline.

From Wordweaver's folder, with `uv <https://docs.astral.sh/uv/>`_:

.. code-block:: bash

    uv sync --extra translator

Or with pip:

.. code-block:: bash

    python -m pip install spacy
    python -m spacy download en_core_web_sm

With pip, download your Gloss Language's pipeline in place of ``en_core_web_sm``, like ``es_core_news_sm``. uv installs all three.

The wordnet is the same download the Lexicon uses for Concept References. If it isn't downloaded yet, the Translator page has a
button to download it, like **Download Open English WordNet**, or you can download it from **Link Sense…** in the Entry editor. It needs the internet once.

Until everything's installed, the page says what's missing, like *spaCy isn't installed*, and the **Translate** button is off.
After installing spaCy, restart Wordweaver. **Check Again** looks again without restarting, like after downloading the wordnet another way.
The first translation after starting loads the pipeline, which can take a little while. The window stays responsive while it does.
Translating Sentences back doesn't need any of this.

Translating
~~~~~~~~~~~

Type your text and click **Translate**, or press **Ctrl+Enter**. Each sentence gets a card:

- The native sentence, and under it the translation laid out like an Interlinear Gloss, spelled in the primary Orthography, or in IPA.
- **Words** lists each content word, the sense picked for it, and the Entry it became, like */riba/ 'bank'*. If several Entries have that sense, like synonyms, the first in the Lexicon is used, and the rest are named when you hover over it.
- A word is inflected for what the native word marks, like a plural or a past tense, where the Language's Grammar has a Value for it.
  If the word marks something the Language can't express on it, like a dual where nouns only have singular and plural, a red line under the word says so, and which Value it uses instead.
- Words with no sense of their own, like *the*, are left out, and the card says which.

The sense picked for a word is the one the Analyzer thought most likely, or the LLM's pick if you turned it on (see `Using an LLM to pick senses`_). If it guessed wrong, pick another in the word's list, and the translation updates straight away, without reading the text again.

Lexical Gaps
~~~~~~~~~~~~

A sense with no Definition in the Language is a Lexical Gap. It shows in red in the translation, and the **Lexical Gaps** card lists each one once, with two ways to fill it:

- **Coin Word…** makes a new Entry with that sense. Its Form starts as one from the Word Generator, which you can change or **Generate** again,
  and its Part of Speech starts as the one named like the sense's, like *noun*. Leave the Form blank to add it unfinished and give it a Form later on the Lexicon page.
- **Use Entry…** gives an Entry you already have another Definition with that sense. Affixes aren't listed, since they can't be words on their own.

Either way, the translation updates to use the word.

Adding the result to a Text
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pick a Text, or **New Text…**, and click **Add Sentences**. Each sentence becomes a real Sentence at the end of the Text, with the native sentence as its free translation,
so it edits like any other on the Texts page. A Lexical Gap you didn't fill goes in as a word that isn't in the Lexicon, to coin there.
**Open in Texts** shows the Text.

Translating Sentences back
~~~~~~~~~~~~~~~~~~~~~~~~~~

Click **Back from** *your Language* at the top of the page to read a Sentence in your Gloss Language. This doesn't need the Analyzer.
Pick a Text and one of its Sentences, and the page shows:

- **Word by word**: each word's Gloss, with its Values' abbreviations, like *dog-PL see-PST*, from its Interlinear Gloss.
  If a word isn't in the Lexicon or doesn't fit its Paradigm, a red line says so.
- **Free translation**: a smooth sentence made from those Glosses, like *The dogs saw.* English gets a proper sentence.
  Other Gloss Languages, set in **Project Settings…**, get the word-by-word line for now.

Click **Fill Translation** to put it in the Sentence's free translation, replacing the one it has. The button is off when they're already the same.

Using an LLM to pick senses
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Picking each word's sense is the hardest step, and the built-in picker only goes by which words a sense's definition shares with the sentence.
You can turn on an LLM, Anthropic's Claude, to pick the senses instead and say why. It's off until you turn it on, and the Translator works fully without it.

.. warning::

   Turning it on sends text to an outside service, Anthropic. Each sentence you translate goes there, with the candidate senses of its words that have more than one.
   When you click **Smooth with LLM**, the Sentence's word-by-word gloss and its free translation go there too.
   Nothing else from your Project is sent: not its name, your Language's name, its words, or its other Texts.
   What Anthropic does with it is up to its own terms, so leave it off for anything you want to keep private.

To turn it on, scroll to **Pick senses with an LLM** at the bottom of the Translator page and tick the box. It's an app setting, like the theme,
so it's the same for every Project you open, and it's never saved in a Project file.

It needs:

- The ``anthropic`` package, which ``uv sync --extra translator`` installs. With pip, ``python -m pip install anthropic``.
- An Anthropic API key. Set the ``ANTHROPIC_API_KEY`` environment variable before starting Wordweaver, or click **Save Key…** to keep it in your
  system's keyring, which needs the ``keyring`` package (``uv sync --extra translator`` installs that too). The key is never saved in the Project or in the app's settings file.
- The internet, each time you translate.

**Model** is the Claude model it asks, ``claude-sonnet-5-5`` unless you pick another. Leave it blank to go back to that one.

With it on, **Translate** asks the LLM once a sentence, after reading the text, and the window stays responsive while it waits.
Words with only one sense aren't asked about. Each word the LLM picked says why under its sense, like *✦ Picked by the LLM: a dog is more likely to see a river bank.*
You can still pick another sense, and picking the LLM's again brings its explanation back, without asking it again.

If it can't be used, like with no internet or no API key, the senses come from the built-in picker instead, and the page says why next to the
translation and on the setting. Translating still works.

Translating back, **Smooth with LLM** asks it to make the free translation read naturally. Check that it still says what the gloss does,
then **Fill Translation** as usual. If it fails, the built-in free translation stays.

Concept Lists and Concept References
------------------------------------

A Definition can link to one exact sense in an open dictionary, called its Concept Reference.
In the Entry editor, pick a Definition and use **Link Sense…** to search the wordnet for your Gloss Language, or **Link Concept…** to search Concepticon.
**Unlink** takes the link off the Definition you picked, and every Definition of an Entry has its own link.

**Seed…** on the Lexicon page, or **File › Seed from Concept List…**, adds an unfinished Entry for each concept in a list like the Swadesh 100, with a Gloss and a link to the concept, so you only need to fill in the Forms.
Concepts that a Definition in the Language already links to are skipped, so seeding twice, or seeding two lists that share concepts, doesn't make duplicates.
When a list has the same concept twice under different words, like *desk* and *table*, both words go on one Entry as Glosses.

The Lexicon shows each linked Definition's concept after its Glosses, like *water ⇢ WATER*, and the Entry editor shows the concept's gloss and definition.
The concepts in the lists that come with Wordweaver are always named.
Any other Concepticon concept is named once Concepticon is downloaded, which happens the first time you search it. Until then, only its ID shows, like ``concepticon:3362``, and the editor says why.
Concepticon has retired some concepts in favor of others, like *THIGH* in favor of *UPPER LEG (THIGH)*.
Searching gives the one that replaces it, and the editor tells you when a Definition still links to a retired one, so you can link it again.

Exports
-------

The **File** menu exports the Language you're editing to files other apps can read.

- **Export Lexicon to CSV…** saves a spreadsheet with one row for each Definition.
- **Export Lexicon to LIFT…** saves a LIFT file (``.lift``), see below.
- **Export Dictionary as PDF…** saves a printable dictionary, see below.
- **Export Grammar Sketch as PDF…** saves a readable write-up of the Language, see below.

Interlinear Glosses are exported from the **Texts** page instead, as LaTeX or PDF. See `Interlinear Glosses as LaTeX`_ and `Interlinear Glosses as PDF`_.

Exporting a Lexicon as LIFT
~~~~~~~~~~~~~~~~~~~~~~~~~~~

LIFT is the format SIL FieldWorks (FLEx), Lexique Pro, The Combine and other linguistics tools read.
Wordweaver writes LIFT 0.13, the version they all accept. In FieldWorks, use **File › Import › LIFT Lexicon**.

What goes in the file:

- Every Entry is one LIFT entry. Homophones stay separate entries, numbered as homographs, like *sat* 1 and *sat* 2.
- Its headword (the **lexical unit**) is its spelling in the primary Orthography.
  If the Language has no Orthography yet, or the Orthography can't spell the whole Form, the headword is the Form in IPA.
  An unfinished Entry has no headword.
- Its Form is its **pronunciation**, in IPA.
- Each Definition is a **sense**, so a word with Polysemy is one entry with several senses.
  Its Glosses are the sense's glosses, in the Project's Gloss Language, and its description is the sense's definition.
- The Part of Speech is on each sense, since that's where LIFT keeps it.
- Each Etymon is an **etymology**, with the Language it came from, the earlier Entry's Form, and its Glosses.
  Inherited words are marked ``proto``, Loanwords ``borrowed``, and Calques ``calque``.
  An Etymon whose earlier Entry has been removed is left out.
- Roots and Affixes are marked with their morph type, like ``root`` or ``suffix``, and words as ``stem``.

Text in your Language is tagged ``qaa-x-`` and the Language's name, like ``qaa-x-testish`` for spellings and ``qaa-fonipa-x-testish`` for IPA.
``qaa`` is the standard code for a language without one. FieldWorks asks which writing system each tag is when you import.
A spelling in a Script of your own is written with its Private Use code points, so install the Script's font (see `Exporting a font`_) to read it.

Each entry has an ID that stays the same every time you export, so importing a newer export into FieldWorks updates the entries you imported before, instead of adding them again.
The IDs come from the Language, so two different Projects never share them. A Project saved by an older version of Wordweaver gets its IDs the first time it's opened, so save it before you export.

Tags, technical terms, and Concept References aren't in the LIFT file yet. Use the CSV export for those.

Printable dictionary
~~~~~~~~~~~~~~~~~~~~

To print or share a Language's Lexicon, open the Language and click **File** → **Export Dictionary as PDF…**.
Write a short description of the Language for the title page, like who speaks it and where, pick what goes in, then click **Export…** and pick where to save the PDF.
Wordweaver keeps the description with the Language, so it's filled in next time.

The dictionary starts with a title page with the Language's name and description. It can have two directions, and each starts on a new page.
Under **Directions**, check either one or both:

- **Testish to English** lists every Entry by its spelling. Each one gets a paragraph like this one:

  .. code-block:: text

      shati /ʃati/ noun 1. cat. 2. small wild animal. From Proto-Testish /ʃata/ ‘cat’.

  - The headword is the Entry's spelling in the primary Orthography, in bold. Without an Orthography, it's the Form.
  - Then the Form in IPA, between slashes, and the Part of Speech in italics. An Affix without a Part of Speech shows its kind, like *suffix*.
  - Then the Definitions, numbered when there's more than one. Each has its Glosses, its technical terms in brackets, and its description.
  - Last, where the word came from: *From* a parent Language for an inherited Entry, or *Loanword from* and *Calque from* for a borrowed one.

  Entries are sorted by their spelling in the primary Orthography's Collation Order (see `Collation Order`_), or in the Script's
  Grapheme order when it doesn't set one, with a heading for each first letter. Homophones each get their own paragraph.

- **English to Testish** is the index, for looking up a word in your own language.
  Every Gloss is listed once, sorted alphabetically, ignoring capitals and accents, with the Entries it glosses after it:

  .. code-block:: text

      cat shati /ʃati/ noun; mau /mau/ noun

The sides are named after the Project's Gloss Language.

To make a themed word list, check Tags or Parts of Speech under the directions.
With Tags checked, only Entries with at least one of them go in. With Parts of Speech checked, only Entries with one of them go in.
With both, an Entry needs to pass both, like nouns tagged *animals*. The filters apply to both directions, and with nothing checked, every Entry goes in.
The dialog says how many Entries will go in.
Entries that don't have a Form yet, like ones seeded from a Concept List, are left out.

The PDF is set in Charis SIL, a font made for IPA, and the font is saved inside the PDF, so it looks the same on any computer and prints as it shows.

If the primary Orthography writes with a Script you drew Glyphs for, the headwords and letter headings show your Glyphs.
The Script's font, the same one **Export Font** makes, is saved inside the PDF too, so readers don't need to install it.
Graphemes you haven't drawn yet are set in Charis SIL, so a Grapheme with a code point like ``a`` still shows,
but one that only has a Private Use code point shows as an empty box until it has a Glyph.
Your font only has a regular style, so bold headwords in it look regular.

Grammar Sketch
~~~~~~~~~~~~~~

A Grammar Sketch is a readable write-up of a Language to share, like with a friend or on a blog.
Open the Language and click **File** → **Export Grammar Sketch as PDF…**.

- Write a short description for the title page, the same one the printable dictionary uses.
- The list on the left has every section. Untick the ones you don't want, to make a short or a long version.
- Click a section to write your own notes for it on the right. They go under the section's heading, before the tables.
  Leave a blank line between paragraphs.

Click **Export…** and pick where to save the PDF.
Wordweaver keeps the sections you picked and your notes with the Language, so they're there next time, and saves them with the Project.

The Sketch starts with a title page, then the **Sound System**:

- **Phoneme Inventory**: the consonants and vowels laid out as IPA charts, with only the rows and columns your Language uses.
  Sounds the charts don't have, like affricates and clicks, are listed under them with what each one is.
- **Phoneme Classes**: every Class with Phonemes in it, with its label, like *Nasal N m n*.
- **Allophone Rules**: each rule's Phoneme, its Allophone, and where it applies, like */t/ [ɾ] Vowel _ Vowel*.
- **Suprasegmentals**: whether the Language uses Stress, and where it falls, its tones, and whether Phonemes can be long.
- **Phonotactics**: the Syllable Structures, each with an example syllable, the Phonotactic Constraints that are turned on,
  and up to 8 example words from the Lexicon, split into syllables with their meanings.
  The examples cover every Syllable Structure first, and words that break the Phonotactics are skipped.
  If no word in the Lexicon fits yet, it shows a few words the Phonotactics would make instead.

Then the **Grammar**:

- **Grammatical Categories**: the Parts of Speech, then each Category with its Values and their abbreviations, like
  *number singular (SG), plural (PL)*, and the Parts of Speech it applies to.
- **Word Order and Morphological Type**: the Word Order and Morphological Type you picked on the Grammar page, each in a sentence.
- **Sample Paradigms**: one Paradigm for each Inflection Class, using the first finished word in the Lexicon in that Class,
  laid out like the Paradigm on the Lexicon page. Each cell has the Form, after its spelling in the primary Orthography if there is one.
  Irregular Forms are marked with \*. Parts of Speech without Categories don't inflect, so they're left out,
  and only the first 4 Inflection Classes of each Part of Speech are shown.

Then **Writing**:

- **Orthographies**: each Orthography, the primary one first, with what kind of writing system it is and its Script.
  Its spelling table lists every Spelling Rule in order, with the sounds, how they're written, and where, like
  */s/ ss Vowel _ Vowel*, plus a Unit column when a rule spells a Syllable or a Vowel Mark.
  Words written with an Entry-level rule, like Logograms, are listed under it, up to 20 of them.
  Then come its capitalization and word breaks, and any punctuation it writes with its own Graphemes.

Then the **History**:

- **Descent**: the Language's parents, and any older ancestors further back.
  For each parent there's a numbered list of the Changes on the link from it, in the order they run, each with its notation,
  its kind (Sound, Semantic, Grammatical, or Syntactic), and the name and description you gave it on the Sound Changes page.
  Intermediate Stages show where they fall between the Changes. Changes you've turned off are left out, since Recalculation skips them.
  A Language with no parents says it has no recorded history.
- **Borrowings**: every Loanword and Calque in the Lexicon, with the Language and the word it came from,
  and whether it follows its source.

A section with nothing in it yet says so, like "Testish has no Allophone Rules yet.", so readers know it isn't missing.
Like the dictionary, the PDF is set in Charis SIL, with the font saved inside it.
Spellings in a Script with drawn Glyphs are set in that Script's own font, which is saved in the PDF too.
