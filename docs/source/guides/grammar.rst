Grammar in depth
================

This guide covers every card on the **Grammar** page, with worked examples.
For the short version, see :ref:`Grammar` in the User Guide.

The cards build on each other, so it's easiest to fill them in from the top down:
the Parts of Speech, then what they mark, then the rules that mark it.
The Lexicon then works out each Entry's inflected forms from those rules.

.. contents:: In this guide
   :local:
   :depth: 2

Parts of Speech
---------------

Add the Parts of Speech your Language has, like *noun* or *verb*. You don't have to use the English ones.
Type a name and click **Add**. Pick one to **Rename** or **Remove** it.
The list shows how many Entries have each one, and removing one that Entries use asks first, then clears it from them.
Pick an Entry's Part of Speech in the Entry editor.

Grammatical Categories and Values
---------------------------------

A :term:`Grammatical Category` is something your Language marks on its words, like tense, number, or case.
Each one has Values, like *past* and *present*, or *singular* and *plural*.

1. Type a name, like *tense*, and click **Add**.
2. With the Category picked, tick the Parts of Speech it **Applies to**, like *verb*.
3. Under **Values**, type a Value, like *past*, and click **Add**.
   The **Abbr.** box is the gloss abbreviation, like *PST*. Leave it blank to use the standard Leipzig one, which it suggests as you type.

Pick a Category to **Rename** it, or move it up or down with the arrows. Paradigms list Categories in this order.
Pick a Value to change its name or abbreviation and click **Save**, move it with its arrows, or remove it with its trash button.
Removing a Category takes its Values with it, and removing a Value takes the Inflection rules and Irregular Forms that use it, so Wordweaver asks first.

.. _affixes:

Affixes
-------

An :term:`Affix` is a :term:`Morpheme`, a small piece with a meaning, that attaches to a Root, like English *-s* for plural.
Affixes are Entries in the Lexicon, so make one there first: in the Entry editor, set **Morpheme** to **Affix**, and pick how it attaches.

- A :term:`Prefix` goes before the Form, like *un-*.
- A :term:`Suffix` goes after it, like *-s*. New Affixes start as suffixes.
- An :term:`Infix` goes into the Root. Pick where after **Goes**, like *after the first* Consonant for Tagalog *-um-*. A Root with no sound in that Class has nowhere to put it, so it's skipped.
- A circumfix wraps around the Form, like German *ge-…-t* in *gespielt*. Pick where its Form splits after **Splits as**, like *ge-…-t*.
  Each part needs at least one sound, and a rule can't attach a circumfix until it's split.

The Lexicon writes Affixes with hyphens where they attach, like *un-*, *-s*, *<um>*, or *ge-…-t*.

Inflection Classes
------------------

An :term:`Inflection Class` is a group of words that inflect the same way, like English strong verbs (*sing, sang, sung*) and weak verbs (*walk, walked*).
Each Part of Speech starts with one Class, **Default**, which every Entry with that Part of Speech uses unless you pick another.

Pick a **Part of Speech**, type a name, like *strong*, and click **Add**. Pick a Class to **Rename** or **Remove** it.
The Default Class can't be removed. Removing another one removes its rules and moves its Entries back to Default, so Wordweaver asks first.
Pick an Entry's Inflection Class in the Entry editor, under its Part of Speech.
Picking a Class here also shows its rules in the **Inflection Rules** card.

Inflection rules and conditions
-------------------------------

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

.. _paradigms:

Paradigms
---------

A :term:`Paradigm` is the table of a word's inflected forms, with a cell for each mix of Values.
Pick an Entry on the Lexicon page to see its Paradigm under the list. The last Category's Values go across the top, and the mixes of the others go down the side.
Paradigms aren't saved. They're worked out from the rules each time, so changing a rule changes every word's Paradigm at once.

Each cell shows its Form, and its spelling in the primary Orthography.
A cell that breaks the Phonotactics gets a warning icon, with the reasons when you hover over it.

Irregular Forms
~~~~~~~~~~~~~~~

Double-click a cell, or right-click it and pick **Set Irregular Form…**, to give it a Form of its own, like English *went* instead of *goed*.
The window says what the rules make, and you type the Form you want, like *wɛnt*.
Tick **Suppletion from another Root** to take the Form from a different Root, like *went* from *wend*.
Click **Clear**, or **Clear Irregular Form** on the right-click menu, to go back to what the rules make.
Irregular cells are highlighted, and they're kept on the Entry when the rules change.

Derivation
----------

Derivation makes a new Entry from an existing one, like *kindness* from *kind*.
In the **Derivation Rules** card, pick the Part of Speech it takes under **From** and the one it makes under **To**,
then pick what it does and when, the same way as an Inflection rule, and click **Add**.
For example, *adjective → noun* attaching *-ness*, or *verb → noun* changing *i → o* for *sing* and *song*.

Then, on the Lexicon page, pick an Entry and click **Derive…**.
Pick a rule, check the new Entry it would make, type its Glosses if you like, and click **Derive**.
The new Entry says which Entry it was derived from, and **Show Source** jumps to it. The source lists what was derived from it.
After that it's a normal Entry, so changing the rule later doesn't change it.

Word Order and the Morphological Type
-------------------------------------

The last card describes the Language as a whole:

- :term:`Word Order` is the basic order of subject, object, and verb in a sentence: **SOV**, **SVO**, **VSO**, **VOS**, **OVS**, **OSV**, or **Free**.
- The :term:`Morphological Type` is how the Language builds words:
  **Isolating** (one morpheme per word), **Agglutinative** (affixes stack, one meaning each), **Fusional** (one affix, many meanings), or **Polysynthetic** (whole sentences in one word).

These describe the Language, for you and for the Grammar Sketch. They don't change how words are built,
but the Translator puts its Sentences in the Word Order, and a Word Order Shift changes it in a daughter (see :ref:`word-order-shifts`).
The Morphological Type is your label, so Wordweaver never changes it, but it shows a hint when the rules look like another type,
with a button to use that one (see `When the Morphological Type no longer fits`_).

When the Morphological Type no longer fits
------------------------------------------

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
  Only rules that attach a prefix or suffix, or change the Root, count as Inflection rules here. Ones that attach an infix or circumfix aren't looked at.

Then:

- 3.5 Morphemes per word or more looks **polysynthetic**.
- Otherwise, if at least half the Inflection rules are fused, it looks **fusional**.
- Otherwise, under 1.25 Morphemes per word looks **isolating**. That includes a Grammar with Categories but no Inflection rules.
- Anything else looks **agglutinative**.

Irregular Forms aren't counted, since they're single words. A Language with no Categories, Inflection rules, or words built from Morphemes yet gets no note.

Where the Grammar shows up
--------------------------

- **Lexicon**: each Entry's Paradigm, and the Part of Speech and Inflection Class filters.
- **Texts**: a word you type in a Sentence can be any form from an Entry's Paradigm, like the plural of */ʃat/*, and the **Words** table shows its Values, like *PL* (see :ref:`writing-sentences`).
- **Interlinear Glosses**: each word is split into its Morphemes, with the Root's Gloss and the Values' abbreviations, like *ʃat-i* over *cat-PL* (see :ref:`interlinear-gloss`).
- **Grammar Sketch**: the Parts of Speech, Categories and Values, Word Order and Morphological Type, and a sample Paradigm for each Inflection Class (see :ref:`grammar-sketch`).
- **Daughter Languages** inherit the Grammar when you Recalculate (see :ref:`inherited-grammar`).
