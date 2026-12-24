.. _Getting Started:

Getting Started
===============

This guide walks you through making your first constructed language, or :term:`Conlang`, from an empty window to a printed dictionary.
You don't need to know any linguistics: each idea is explained in a sentence or two the first time it comes up.
Following along takes about 20 to 30 minutes.

By the end you'll have a saved Project with a Language of about a hundred words, a translated sentence, and a PDF dictionary.
The screenshots follow a sample Language called *Kelvari*.
Your words will come out different, and that's fine.

If you haven't installed Wordweaver yet, see :doc:`installation`.

1. Make a new Project
---------------------

Everything you make in Wordweaver lives in a :term:`Project`, which is one file on your computer.
A Project holds one or more :term:`Languages <Language>`, so you can later build a family of related languages in the same file.

When you open Wordweaver with no Project, you see the welcome page.

.. image:: _static/screenshots/welcome.png
   :alt: The welcome page, with the New Project and Open Project buttons.

1. Click **New Project**.
2. Type a name for the Project, like *My First Conlang*, and click **OK**.

The Overview opens, with one Language card called *Untitled Language*.
Give your Language a name:

3. Click the pencil button on the card (**Rename Language**), type a name like *Kelvari*, and click **OK**.

.. image:: _static/screenshots/overview.png
   :alt: The Overview, with one Language card called Kelvari.

The sidebar on the left has a page for each part of the Language.
You'll go down it from **Phonology** to **Texts** in this guide.

2. Pick your sounds
-------------------

Every language uses a small set of sounds, and the words are made from them.
Each of those sounds is a :term:`Phoneme`, and all of them together are the Language's :term:`Phoneme Inventory`.
Picking them first gives your Language its own sound, and every later step builds on them.

Sounds are written in the :term:`IPA`, the International Phonetic Alphabet, which has one symbol for each sound.
Most symbols look like the English letters, so */p/* is the *p* in *pin*.
A few are new, like */ʃ/* for the *sh* in *ship*.

Click **Phonology** in the sidebar.
A new Project starts with 14 common sounds, shown at the top under **Phoneme Inventory**.
Below are two charts with every sound: **Pulmonic Consonants** and **Vowels**.
Hover over a sound on either chart to see its name, like *voiceless bilabial plosive*.

.. image:: _static/screenshots/phonology.png
   :alt: The Phonology page, with 13 Phonemes in the inventory.

For Kelvari:

1. Take out *b*, *d*, *f* and *ɾ* by clicking the **×** on each one in the Phoneme Inventory.
2. Put in *t* and *m* by clicking them on the Pulmonic Consonants chart.
3. Put in *ʃ* by clicking it on the chart too.
   Or click the **Ω** button at the right end of the box under the inventory, which opens the IPA palette, click **ʃ**, and click **Add**.

You now have 13 sounds: 8 consonants and the 5 vowels *a e i o u*.
The **Phoneme Classes** card below groups the sounds by what they have in common, like *Consonant* (**C**) and *Vowel* (**V**).
Wordweaver fills them in for you, and you'll use them in the next step.

For everything on this page, see :ref:`Phonology`.

3. Shape your syllables
-----------------------

A :term:`Syllable` is a beat of a word, like the two in *wa-ter*.
A :term:`Syllable Structure` says which sounds a syllable can have, written with the Class labels: *CV* is a consonant then a vowel, like *ka*.
The rules for how sounds may combine are the Language's :term:`Phonotactics`.
They're what make Japanese words sound Japanese and Polish words sound Polish, and they let Wordweaver make up words that fit your Language.

Click **Phonotactics** in the sidebar.

1. In the **Syllable Structures** card, type ``CV`` in the box that says *Notation, like (C)V(C)*, and click **Add Structure**.
   You can also build it by clicking the **C** and **V** buttons under **Builder**.
2. Type ``CVC`` and click **Add Structure** again.

.. image:: _static/screenshots/phonotactics.png
   :alt: The Phonotactics page, with the CV and CVC Syllable Structures.

Each structure is listed with its parts.
In *CVC* the first C is the :term:`Onset`, the V is the :term:`Nucleus`, and the last C is the :term:`Coda`.
Kelvari words will now be made of syllables like *ka*, *sun*, and *lip*.

For more, like banning some combinations of sounds or adding Stress, see :ref:`Phonotactics`.

4. Fill your Lexicon
--------------------

The :term:`Lexicon` is your Language's word list.
Each word is an :term:`Entry`, with a :term:`Form`, which is how it sounds, and a :term:`Gloss`, which is a short meaning in English, like *dog*.

Coming up with a hundred meanings is slow, so Wordweaver can start you from a :term:`Concept List`.
The :term:`Swadesh List` is a well-known one, with about a hundred basic meanings every language has, like *water*, *eat*, and *I*.

First, add the meanings:

1. Click **Lexicon** in the sidebar.
2. Click **Seed…** at the top of the page.
   (**File › Seed from Concept List…** does the same.)
3. Pick the list that starts with **Swadesh 100 (1955)** and click **OK**.
4. A message says it added 100 Entries. Click **OK**.

The new Entries have a Gloss but no Form yet, so they're *unfinished*, and **Unfinished only** is ticked to show just them.

Now let the :term:`Word Generator` make up words that fit your Syllable Structures:

5. Click **Phonotactics** in the sidebar and scroll down to the **Word Generator** card.
6. Set **Forms** to 100 and **Max syllables** to 2, so the words stay short.
   You can type a number like 7 in **Seed (optional)** to get the same words each time you click **Generate**.
7. Click **Generate**. A list of made-up words appears.
   Click it again if you don't like them.
8. Click **Fill Unfinished**. Each unfinished Entry gets the next word from the list.

Click **Lexicon** in the sidebar again, and untick **Unfinished only** to see every Entry.

.. image:: _static/screenshots/lexicon.png
   :alt: The Lexicon page, with Entries like /san/ for all and /na/ for belly.

Each row shows the Form between slashes, then the Gloss, then the concept it's linked to.
This screenshot is from the end of the guide, so it also shows each word's spelling, which you'll add in step 6.
Double-click an Entry to edit it, for example to change a word you don't like.

For more about Entries, see :ref:`Lexicon`.

5. Make some grammar choices
----------------------------

A Language's :term:`Grammar` is how it puts words together into sentences.
You can go a long way with only a few choices, and add more later.

Click **Grammar** in the sidebar.

First, the kinds of words.
In the **Parts of Speech** card, type ``noun`` in the box that says *Name, like noun* and click **Add**.
Then do the same for ``verb``.

Next, something nouns can show.
A :term:`Grammatical Category` is something a word can change for, like English nouns changing for *number*: *dog*, *dogs*.

1. In the **Grammatical Categories** card, type ``number`` in the box that says *Name, like tense*, and click **Add**.
2. Under **Applies To**, tick **noun**.
3. With **number** picked, type ``singular`` in the *Value, like past* box and ``SG`` in the *Abbr.* box, then click **Add**.
4. Do the same for ``plural`` and ``PL``.

.. image:: _static/screenshots/grammar.png
   :alt: The Grammar page, with the noun and verb Parts of Speech and the number Category with singular and plural.

Last, the :term:`Word Order`, which is the usual order of the subject, the object, and the verb in a sentence.
English is *SVO*: *I* (subject) *see* (verb) *a dog* (object).
Scroll down to the **Word Order and Morphological Type** card and pick **SOV (subject, object, verb)** under **Word Order**, like Japanese and Turkish.

To make plurals actually change a word's Form, you add Inflection Rules on the same page. See :ref:`Grammar`.

6. Spell your words
-------------------

Forms are written in IPA, but most people want to read your Language in ordinary letters.
An :term:`Orthography` is a way of writing it: a rule for each sound saying which letters, or :term:`Graphemes <Grapheme>`, spell it.
An Orthography writes with a :term:`Script`, a set of letters the whole Project shares.

First, add the Latin alphabet as a Script:

1. Click **Scripts** in the sidebar, under **Project**.
2. Next to **Start from**, pick **Latin**, and click **Add from Preset**.

Then make an Orthography that writes with it:

3. Click **Orthographies** in the sidebar.
4. Type ``Romanization`` in the box that says *Name, like Romanization*, make sure **Latin** is picked next to it, and click **Add**.
   As your first Orthography, it's marked *primary*.
5. In the **Spelling Rules** card, type a sound in the *Phonemes* box, its letters in the *Graphemes* box, and click **Add**.
   Do this for each of your sounds: ``p`` → ``p``, ``t`` → ``t``, and so on, and ``ʃ`` → ``sh``.

.. image:: _static/screenshots/orthographies.png
   :alt: The Romanization Orthography, with a Spelling Rule for each Phoneme.

Back on the Lexicon page, each Entry now shows its spelling next to its Form, like */ʃoso/* ⟨shoso⟩.
For more, like other alphabets or making your own letters, see the Orthographies and Scripts sections of the :doc:`user_guide`.

7. Translate a sentence
-----------------------

A :term:`Text` is a passage written in your Language, like a story or a few example sentences.
Translating something is the best test of a Language, and it shows you which words you're still missing.

1. Click **Texts** in the sidebar.
2. Click **New Text from Seed…**, pick **First Sentences**, and click **Add Text**.
   This adds ten short English sentences, ready for you to translate.
3. The **Words You Need** dialog lists the words in them that your Lexicon doesn't have yet, like *morning* and *river*.
   Leave them all ticked and click **Add 11 Entries**.
4. These new Entries have no Form yet, so go back to the **Word Generator** on the Phonotactics page, click **Generate**, then **Fill Unfinished**.

Now translate *I see a dog.*:

5. Click **Texts** in the sidebar, and click the third Sentence, *I see a dog.*, in the **Sentences** list.
6. Find the words for *I*, *see*, and *dog* on the Lexicon page (type each one in the **Search** box there).
7. Back on the Texts page, type them into the box above the translation, by their spelling or their IPA, with a space between each, like *shonsep ko lokil*.
8. Click **Update**.

.. image:: _static/screenshots/texts.png
   :alt: The First Sentences Text, with I see a dog translated and its Interlinear Gloss.

Under the Sentence, the :term:`Interlinear Gloss` shows each word with its spelling, its Form, and its meaning.
A word that isn't in the Lexicon is flagged, and you can add it right there with **Coin Entry**.
See the Texts section of the :doc:`user_guide` for more.

8. Print a dictionary
---------------------

Wordweaver can turn your Lexicon into a printable dictionary, sorted by spelling, with an English index at the back.

1. Choose **File › Export Dictionary as PDF…**.
2. Type a sentence about your Language under **Description for the title page**, like who speaks it.
3. Leave both **Directions** ticked and click **Export…**.
4. Pick where to save it and click **Save**.

.. image:: _static/screenshots/dictionary_pdf.png
   :alt: The first two pages of the Kelvari dictionary: a title page, then words from k to m.

The Exports section of the :doc:`user_guide` has the other exports, like a Grammar Sketch PDF.

9. Save your Project
--------------------

Choose **File › Save Project** or press **Ctrl+S**.
The first time, Wordweaver asks where to save it. Give it a name and click **Save**: it saves as a ``.wwproj`` file.
After that, **Ctrl+S** saves to the same file.
Next time, click **Open Project** on the welcome page to pick up where you left off.

Where next
----------

You now have a Language with sounds, syllables, about a hundred words, a little grammar, a spelling, a translated sentence, and a dictionary.
Here are some places to go from here, all in the :doc:`user_guide`:

- **Language families**: add a :term:`Daughter Language` that descends from Kelvari, and give it :term:`Sound Changes <Sound Change>` to see how its words drift over time.
- **Scripts**: design your own letters, or :term:`Glyphs <Glyph>`, instead of using the Latin alphabet.
- **Translator**: translate longer English text with help from your Lexicon and Grammar.

If a word in this guide is new to you, the :doc:`glossary` explains it.
