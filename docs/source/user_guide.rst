.. _User Guide:

User Guide
==========

This page has the basics of every page in the app: what it's for, and how to do the common tasks.
When you want more, like worked examples and edge cases, follow the **More** link at the end of a section to its guide.

New to Wordweaver? Start with :doc:`getting_started`, which walks you through making your first Language.
If a word is new to you, look it up in the :doc:`glossary`.

If something here is missing or wrong, please tell us on `GitHub Issues <https://github.com/PrestonHager/Wordweaver/issues>`_.

.. contents:: On this page
   :local:
   :depth: 1

Projects
--------

A :term:`Project` is one file on your computer, ending in ``.wwproj``, with all your Languages and Scripts in it.

- **Make one**: click **New Project** on the welcome page, or pick **File › New Project** (**Ctrl+N**). Save the Project you have open first, since this one doesn't ask.
- **Open one**: **File › Open Project** (**Ctrl+O**). The Project you had open when you quit opens by itself next time.
- **Save**: **File › Save Project** (**Ctrl+S**), or **Save Project As** (**Ctrl+Shift+S**) to save it to another file. If you quit with unsaved changes, Wordweaver asks first.
- **Rename it**: click **Rename** at the top of the Overview.
- **Make the file smaller**: **File › Compact Project File** saves it without the history of small edits that quick saves add to it.

**Project Settings…**, in the sidebar and the **File** menu, sets the :term:`Gloss Language`, the language you write meanings in, like English.
It picks which dictionary is searched when you link a word to an exact sense, and what the Translator reads.

The sidebar
-----------

The sidebar's sections follow what a page belongs to, so you can tell what a change reaches:

- **Project** has the pages every Language shares: the **Overview**, the **Scripts**, and **Project Settings…**.
- **Language** starts with the Language picker, and a **+** button to add a Language.
  Its pages edit only the picked Language: **Phonology**, **Phonotactics**, **Lexicon**, **Grammar**, **Orthographies**, **Texts**, and the **Translator**.
- **Family** only shows for a Language with parents or daughters.
  A daughter gets its **Sound Changes** page, **Intermediate Stages…**, and an *Out of date* badge when it needs Recalculating. Hover over the badge to see which parents changed.
  A parent gets a **Changes into** button for each daughter, which switches to that daughter's Sound Changes.

When you pick another Language, you stay on the same page. (From Sound Changes, you go to the Overview if the new Language has no parents.)
The **View** menu opens the pages too, with **Ctrl+1** to **Ctrl+9** in the sidebar's order, and **Ctrl+0** for the tenth.

The buttons at the bottom switch between light and dark mode (**Ctrl+Shift+L**) and open **About**, which has your version number.
**Help › Check for Updates** looks for a newer version. See :doc:`installation` for how updates work.

Overview
--------

The **Overview** shows every Language in the Project as a card, and how they're related.

- **Add a Language**: click **Add Language**, or the **+** in the sidebar, and type a name. To add one that descends from another, see `Language families`_.
- **Rename or remove one**: click the pencil or the trash button on its card. Removing a Language removes everything in it, and a Project always keeps at least one.
- **Say what kind it is**: pick **Language**, **Proto-Language**, **Dialect**, or **Creole** on its card. It's only a label.

A Language's details
~~~~~~~~~~~~~~~~~~~~

Click the ⓘ button on a Language's card to write its **Description**, a few lines about who speaks it and where, and its **Descriptors**.

Descriptors are your own details, each with a name and a value, like *Era: Bronze Age* or *Region: The river valley*.
Type a name and a value and click **Add**. Pick one to change it with **Update**, move it with the arrows, or take it off with **Remove**.
Any name will do, even *Description*, but two Descriptors can't have the same name.
Click **OK** to keep your changes, or **Cancel** to leave the Language as it was.

The Printable Dictionary and the Grammar Sketch show the description on the title page, then the Descriptors in your order, leaving out ones without a value.
Scripts have Descriptors too, on the **Scripts** page under the picked Script.

.. _Typing IPA:

Typing IPA
----------

Wordweaver writes sounds in :term:`IPA`, the International Phonetic Alphabet, which has one symbol for each sound.
Every field that takes IPA has an **Ω** button at its right end, which opens the IPA palette:

- Click a symbol to put it in the field. Your Language's own Phonemes come first, then the ones you used last, then the whole IPA chart in tabs.
- Hover over a symbol to see its name.
- Click the pin to keep the palette open, and press Escape to close it.

You can also type symbols with a backslash and a short code, like ``\S`` for ʃ, ``\@`` for ə, and ``\N`` for ŋ.
Tick **Typing shortcuts** at the bottom of the palette to turn that on. Each symbol's tooltip has its shortcut.

More: :doc:`guides/typing_ipa`, with a table of shortcuts.

.. _Phonology:

Phonology
---------

.. image:: _static/screenshots/phonology.png
   :alt: The Phonology page, with the Phoneme Inventory at the top and the IPA consonant chart below it.

The **Phonology** page holds the sounds of the picked Language.
Each sound is a :term:`Phoneme`, and together they make the :term:`Phoneme Inventory`.
Every other page builds on it: the Lexicon checks words against it, the Phonotactics group it into syllables, and the Orthographies spell it.

- **Add a Phoneme**: click it on the **Pulmonic Consonants** or **Vowels** chart at the bottom. Hover over a sound to see its name.
- **Take one out**: click it on the chart again, or click the **×** next to it in the inventory.
- **Add a sound that isn't on the charts**, like *ǀ*, *t͡s*, or *pʰ*: type it in the box under the inventory, or use the **Ω** button, and click **Add**.
- **Copy the inventory** as text: click **Copy** at the top of the page.

The other cards are optional:

- **Phoneme Classes** are named groups of Phonemes that rules can use, like *Consonant* (**C**), *Vowel* (**V**), and *Nasal* (**N**).
  The default ones fill in by themselves. Click **New Class** to make your own, then click the Phonemes that go in it, and give it a label to use it in Syllable Structures.
- **Allophone Rules** say when a Phoneme is pronounced differently, like */t/ → [ɾ] / Vowel _ Vowel* for a flapped *t* between vowels.
  Pick the Phoneme, type what it becomes, pick what comes before and after it, and click **Add Rule**.
- **Phoneme Frequency** makes some sounds come up more in generated words. Blank counts as 1, so *3* is three times as common as a blank one.
- **Suprasegmentals** turns on Stress and Length for the Language, and lists its tones, like *high, mid, low*.

More: :doc:`guides/sounds`.

.. _Phonotactics:

Phonotactics
------------

.. image:: _static/screenshots/phonotactics.png
   :alt: The Phonotactics page, with the Syllable Structures and their builder at the top.

A Language's :term:`Phonotactics` are its rules for how sounds combine into syllables.
Breaking them is only ever a warning, so you can always save a word that doesn't fit.

**Add a Syllable Structure**, an allowed shape of a syllable:

1. Type it in the notation box, like ``(C)V(C)``, or click the label buttons under **Builder**.
   Each letter is a Phoneme Class label, and parentheses make a position optional, so ``(C)V(C)`` is a vowel with a consonant before or after it, or both, or neither.
2. Click **Add Structure**. A Language can have several, and each syllable of a word has to fit one of them.

**Ban a sound from a place**, with a :term:`Phonotactic Constraint`:

1. Under **Add Phoneme or Class**, click the sound or Class, like *ŋ*. Click several in a row to ban a sequence.
2. Pick where: the part of the syllable, like **Onset** (its start) or **Coda** (its end), and which syllables of the word.
3. Leave it on **Ban sequence** and click **Add Constraint**. Untick a constraint in the list to switch it off for a while.

**Place the Stress**: pick a rule on the **Stress** card, like **Penultimate** for the second-to-last syllable. Turn on **Uses Stress** on the Phonology page first.

**Check a word**: type it in **Check a Form**. You see its syllables, and anything it breaks.
To find older words that break a new rule, tick **Breaks the Phonotactics** on the Lexicon page.

More: :doc:`guides/sounds`.

The Word Generator
~~~~~~~~~~~~~~~~~~

The :term:`Word Generator`, at the bottom of the **Phonotactics** page, makes up words that fit your rules.

1. Pick how many **Forms** you want, and the fewest and most syllables for each.
2. Click **Generate**. Type a number in **Seed** if you want the same words again next time.
3. Pick the ones you like, and click **Add Selected** to add them to the Lexicon as new Entries.
   Or click **Fill Unfinished** to give them to Entries that have a meaning but no word yet.

More: :ref:`the-word-generator`.

.. _Lexicon:

Lexicon
-------

.. image:: _static/screenshots/lexicon.png
   :alt: The Lexicon page, with the search box, filters, and a list of Entries.

The :term:`Lexicon` is your Language's dictionary.
Each word in it is an :term:`Entry`, with a :term:`Form`, how it's said, in IPA, and one or more :term:`Definitions <Definition>`, what it means.

**Add a word**:

1. Click **Add Entry**.
2. Type its **Form**, like *kata*. A sound your Language doesn't have gets a warning, with a button to add it to the inventory. You can leave the Form empty for now.
3. Under **Glosses**, type a short meaning, like *cat*, one per line. Every Definition needs at least one.
4. Pick its **Part of Speech** if you like, and click **OK**.

**Change a word** by double-clicking it, and **remove** it with **Remove**. Wordweaver tells you what else uses it first.

**Give a word another meaning**: in the Entry editor, click **Add Definition**.
Words that sound the same but mean unrelated things should be separate Entries. Wordweaver warns you when a new word sounds like one you have.

**Find words**: type in **Search**, and pick whether it looks in the Gloss, the Form, or the Description.
**Sort** sets the order, and the filters under the box narrow the list by Tag, by Part of Speech, or to words with no Form yet (**Unfinished only**).

**Group words your own way** with Tags, like *animals*. Tick them in the Entry editor, and click **Manage Tags** to add, rename, or remove them.
Every Language in the Project shares the same Tags.

**Start from a list of meanings**: click **Seed…** and pick a :term:`Concept List`, like the Swadesh 100.
It adds an Entry for each basic meaning, like *water* and *eat*, and skips the ones you already have. Then fill in their Forms by hand, or with the Word Generator.

**Take a word from another Language** in the Project:

- **Borrow** makes a :term:`Loanword`, and adapts its sounds to fit your Language. Tick **Follow source** to keep it in step with the original.
- **Calque** copies only the meaning, and builds the word from your own Roots and Affixes, the way French built *gratte-ciel* ("scrapes-sky") for *skyscraper*.

**Say exactly which sense a word has**: pick a Definition in the Entry editor and click **Link Sense…** or **Link Concept…**.
That tells *bank* the river side apart from *bank* the business, and the Translator needs it.
The first time, Wordweaver asks before it downloads the dictionary.

More: :doc:`guides/lexicon`.

.. _Grammar:

Grammar
-------

.. image:: _static/screenshots/grammar.png
   :alt: The Grammar page, with the Parts of Speech and Grammatical Categories cards.

A Language's :term:`Grammar` is its rules for building and changing words.
The cards build on each other, so fill them in from the top down.

1. **Parts of Speech**: type a name, like *noun*, and click **Add**. Then pick it for each word in the Entry editor.
2. **Grammatical Categories** are what your words change for, like number or tense.
   Add one, tick the Parts of Speech it **Applies to**, and add its **Values**, like *singular* and *plural*.
3. **Inflection Rules** make the changed forms.

**Make plurals with an ending**, for example:

1. On the Lexicon page, add an Entry for the ending, like *i*. Set its **Morpheme** to **Affix**, and pick how it attaches: before the word, after it, inside it, or around it.
2. On the Grammar page, pick the Part of Speech on the **Inflection Rules** card.
3. Under **Marks**, tick *plural*. Under **Does**, pick **Attach an Affix** and your ending.
4. Click **Add**.

A rule can also change a sound inside the word, like *sing* to *sang*, or work only in some places, like after a vowel.
Rules run from the top down, and when two mark the same Values, the first one that fits is used.

**See all of a word's forms**: pick it on the Lexicon page. Its :term:`Paradigm`, the table of its forms, is under the list.
Double-click a cell to give it an Irregular Form, like *went* for *go*.

**Make words that inflect differently**, like strong and weak verbs, by adding an Inflection Class, giving it its own rules, and picking it in the Entry editor.

**Make a new word from another**, like *kindness* from *kind*: add a rule on the **Derivation Rules** card.
Then pick a word on the Lexicon page and click **Derive…**.

**Describe the whole Language** on the last card: its :term:`Word Order`, like **SOV**, and its :term:`Morphological Type`, how it builds words.
They don't change how words are built, but the Translator and the Grammar Sketch use the Word Order.
A note under the Morphological Type tells you when your rules look like another type.

A daughter Language gets its Grammar from its parent, and has an **Inherited Grammar** card at the top that says so.

More: :doc:`guides/grammar`.

.. _Scripts:

Scripts
-------

A :term:`Script` is a set of written symbols, called :term:`Graphemes <Grapheme>`, and the direction they run.
Every Language in the Project can write with it. How a Language spells its words with it is an :term:`Orthography`.

- **Use an alphabet that exists**: pick it under **Start from**, like Latin, Greek, or Arabic, and click **Add from Preset**.
- **Make your own**: type a name and click **Add**. Then type a name for each symbol and add it. Leave the code point empty, and Wordweaver picks one for you.
- **Draw a symbol**: pick its Grapheme and click **Draw Glyph**.
  Draw with **Freehand** or **Stroke** and let the app smooth your lines, or place points with the **Pen**. Click **Save** when you're done.
  Your drawing then shows everywhere the app writes with the Script.
- **Build a symbol from others**, like a Chinese character or a Hangul block: pick it, and add its parts on the **Components** card.
- **Say what a symbol evolved from**: pick it, and set its source on the **Source Grapheme** card. **Derive Glyph** redraws it from the source.
- **Use your Script in other apps**: click **Export Font**, save the font, and install it on your computer.

Removing a Script also removes the Orthographies that write with it. Wordweaver asks first.

More: :doc:`guides/scripts`.

.. _Keyboard Layouts:

Keyboard Layouts
~~~~~~~~~~~~~~~~

A Keyboard Layout lets you type your Script in any app. It's on the **Scripts** page, under the picked Script.

1. Click **Suggest Layout** to have Wordweaver put each Grapheme on the key it's most like, or click a key and pick what it types.
   **Shift**, **AltGr**, and **Shift+AltGr** at the top have more room.
2. Click the export button for **macOS**, **Windows**, or **Linux**, save the file, and follow the steps Wordweaver shows you.
3. Export and install the Script's font too, so the symbols show up.

More: :doc:`guides/keyboards`.

.. _Orthographies:

Orthographies
-------------

An :term:`Orthography` is how one Language writes its words in one of the Project's Scripts.
A Language can have several, like its own Script and a version in Latin letters.

**Make one**:

1. Add a Script on the **Scripts** page first, if there isn't one yet.
2. Type a name, like *Romanization*, pick the Script, and click **Add**. The first one is the primary one, which is shown first everywhere. **Make Primary** changes that.
3. Under **Spelling Rules**, type a sound and the letters that write it, like ``ʃ`` and ``sh``, and click **Add**. Do that for each sound.

The longest rule that fits wins, so a rule for ``ts`` beats the ones for ``t`` and ``s``.
Pick something under **Where** to spell a sound differently in some places, like between vowels.

**Check your spellings**: **Gaps** lists the words it can't fully spell, and the sounds that have no rule.
The Lexicon shows each word's spelling next to its Form.

**Write another kind of writing system**: set the **Writing System Type**, then

- for an **abjad**, which leaves vowels out, click **Leave Out Vowels**;
- for a **syllabary**, with a symbol for each syllable, add **Syllable** rules, like ``ka`` → か;
- for an **abugida**, where vowels are marks on consonants, add **Vowel mark** rules;
- for a **logography**, with a symbol for each word, use **Entry Rules**. **Seed from Unused Words…** makes a symbol for each word, and **Draw Logograms** goes through them so you can draw them.
  To type one, type its sound or its meaning and pick it from the list. See :ref:`typing-a-logography`.
- for a **featural** script like Hangul, which packs letters into blocks, add layouts under **Blocks**.

**Set capitals, word breaks, and punctuation** under **Conventions**, and the alphabetical order of your dictionary under **Collation Order**.

**Read a spelling back**: paste text into **Read Back** and click **Read** to see which words it could be.

More: :doc:`guides/orthographies`.

.. _Texts:

Texts
-----

.. image:: _static/screenshots/texts.png
   :alt: The Texts page, with a Sentence translated and its Interlinear Gloss.

A :term:`Text` is a story, a poem, or a set of examples written in your Language.

**Start one**: type a name and click **Add**.
Or click **New Text from Seed…** to start from a passage that's ready to translate, like *The North Wind and the Sun*, and add the words you're missing to the Lexicon.

**Write a Sentence**:

1. Type its words in the first box, in IPA or spelled in the Orthography picked under **Show in**. Inflected forms work too, like a plural.
2. Type what it means in the **Free translation** box, and click **Add**.

Pick a Sentence to change it, then click **Update**.

**Add a missing word**: a word that isn't in the Lexicon is marked with ⚠. Pick it in the **Words** table, type a Gloss, and click **Coin Entry**.
If a word could be more than one Entry, pick it there and choose which one it is.

**See how a Sentence is built**: pick it to see its :term:`Interlinear Gloss`, each word split into its pieces with their meanings under them.
Copy it with **Copy** or **Copy as LaTeX**, or save the Text's examples with **Save .tex…** or **Save PDF…**.

**Follow a story through a family**: tick **Carry into daughter Languages**, and each daughter gets a copy in its own words the next time you Recalculate it.

More: :doc:`guides/texts`.

.. _Translator:

Translator
----------

The **Translator** page turns text in your Gloss Language into Sentences in your Language. It works offline, by matching each word's sense to your Definitions.
It reads English, French, and Spanish.

It needs two things first:

- **The Analyzer**, an optional extra that you can only add when you run Wordweaver from source for now. The page says what's missing. See :ref:`installing-the-analyzer`.
- **Senses on your words.** Link them with **Link Sense…** in the Entry editor.

**Translate**:

1. Type your text and click **Translate**, or press **Ctrl+Enter**.
2. Check the sense picked for each word under **Words**, and pick another where it guessed wrong.
3. Fill the **Lexical Gaps**, the meanings you have no word for, with **Coin Word…** or **Use Entry…**.
4. Pick a Text and click **Add Sentences** to keep the result.

**Translate back**: click **Back from** *your Language* at the top and pick a Sentence. This works without the Analyzer.

An LLM can pick the senses instead. It's off unless you turn it on, since it sends your text to an outside service, Anthropic.

More: :doc:`guides/translator`.

.. _Language families:

Language families
-----------------

A Language can descend from another, the way Spanish and French descend from Latin.
The older one is the parent, and the newer one is its :term:`daughter <Daughter Language>`.
The daughter's words are the parent's words, after the changes you put between them.

**Make a daughter**:

1. On the Overview, click **Daughter** on the parent's card and type a name. It starts with a copy of the parent's sounds, and its Grammar.
2. Open the daughter's **Sound Changes** page and add some changes (see `The Sound Changes page`_).
3. Click **Recalculate**. The daughter's Lexicon fills with the parent's words, changed.

**Keep it up to date**: a daughter that shows *Out of date* has a parent or changes that were edited since. Nothing changes until you click **Recalculate** again, and then a report lists what did.
Words you add to the daughter yourself are left alone.

**Change an inherited word by hand**: edit it in the Entry editor as usual. Your edit is kept as an Exception, so Recalculating doesn't undo it.
Click **Remove Exception** on the Lexicon page to drop it. Edits to inherited Grammar are kept the same way.

**Link Languages you already have**: click **Parent** on the daughter's card. A Language can have several parents, like a creole.
When two parents give a word different Forms, click **Pick Form…** on the Lexicon page to choose one.

**Cut the link**: click the unlink button on the daughter's card. It keeps its words as they are, and Recalculating no longer changes them. You can't undo this.

Once you have a family, the Overview shows it as a graph. Click a Language there to find its card, or double-click it to open its Lexicon.

More: :doc:`guides/language_families`.

.. _the-sound-changes-page:

The Sound Changes page
~~~~~~~~~~~~~~~~~~~~~~

This page, in the sidebar's **Family** section, lists the changes that turn the parent into the picked daughter, in the order they happened.
With two parents, pick which one at the top.

A :term:`Sound Change` is written ``target > replacement / before_after``:

- ``p > b / V_V``: *p* becomes *b* between vowels.
- ``e > ∅ / _#``: *e* is dropped at the end of a word.
- ``mp > m``: *mp* becomes *m* everywhere.

**Add one**: type it in the box and click **Add Change**.
If you'd rather not learn the notation, click **Build** to answer a few plain questions, or **From Catalog** to pick a common kind of change and adjust it.

**See what it does** before you keep it: **Preview** lists the words it changes, and **Trace** follows one word through every change.

**Change the order**: drag a change up or down, or use the arrows. Each one works on what the ones above it made, so the order matters. Untick a change to turn it off.

**Change only some words**: pick the change and click **Scope**.

**Change more than sounds**: **Add**, next to the notation box, and **From Catalog** also have changes to meaning, to Grammar, and to Word Order.

Then click **Recalculate** to update the daughter.

More: :doc:`guides/language_changes`.

Intermediate Stages
~~~~~~~~~~~~~~~~~~~

An :term:`Intermediate Stage` is a named point partway between a parent and its daughter, like *Middle Elvish*, so you can see what the words and Grammar were like then.

1. Click **Intermediate Stages…** in the sidebar, or **Stages** on the daughter's card.
2. Pick the change it comes after, type a name, and click **Add Stage**.
3. Pick the Stage to see its words, or click **Promote** to make it a Language of its own.

More: :ref:`Intermediate Stages in depth <intermediate-stages>`.

.. _Exports:

Exports
-------

The **File** menu exports the picked Language:

- **Export Lexicon to CSV…** saves a spreadsheet, with one row for each Definition.
- **Export Lexicon to LIFT…** saves a file for other dictionary tools, like SIL FieldWorks (FLEx).
- **Export Dictionary as PDF…** saves a dictionary to print or share, sorted by spelling, with an index in your Gloss Language. Tick Tags or Parts of Speech to make a themed word list.
- **Export Grammar Sketch as PDF…** saves a readable write-up of the Language: its sounds, Grammar, writing, and history. Untick the sections you don't want, and add your own notes to the others.

Some other exports are on their own pages: glossed Sentences on **Texts**, a font and a Keyboard Layout on **Scripts**, and an input method for a logography on **Orthographies**.

More: :doc:`guides/exports`.
